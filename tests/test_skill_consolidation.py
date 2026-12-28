from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
NL = chr(10)


def run(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def canonical_leaf_mds():
    gm = ROOT / ".gitmodules"
    subs = []
    if gm.exists():
        for line in gm.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("path") and "=" in s:
                subs.append(s.split("=", 1)[1].strip().replace("\\", "/").strip("/"))
    out = []
    for md in (ROOT / "SKILL").rglob("SKILL.md"):
        rel = md.relative_to(ROOT / "SKILL")
        if len(rel.parts) != 4:
            continue
        vpath = md.relative_to(ROOT).as_posix()
        if any(vpath == s or vpath.startswith(s + "/") for s in subs):
            continue
        out.append(md)
    return out


class SkillConsolidationTests(unittest.TestCase):
    def test_generator_is_reproducible_and_covers_all_leaves(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "docs"
            preview = Path(td) / "store"
            r = run([sys.executable, "scripts/build-skill-hubs.py", "--out-dir", str(out_dir), "--preview-store", str(preview), "--quiet"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            catalog = json.loads((out_dir / "hub-catalog.json").read_text(encoding="utf-8"))
            expected_leaves = len(canonical_leaf_mds())
            self.assertEqual(catalog["hub_count"], 22)
            self.assertEqual(catalog["leaf_count"], expected_leaves)
            self.assertEqual(catalog["assigned_leaf_count"], expected_leaves)
            paths = []
            mapping = {}
            for hub in catalog["hubs"]:
                self.assertGreater(hub["leaf_count"], 0)
                for leaf in hub["leaves"]:
                    p = ROOT / leaf["path"]
                    self.assertTrue(p.exists(), leaf["path"])
                    paths.append(leaf["path"])
                    mapping.setdefault(leaf["name"], []).append(hub["id"])
            self.assertEqual(len(paths), expected_leaves)
            self.assertEqual(len(set(paths)), expected_leaves)
            self.assertLessEqual(set(n for n, v in mapping.items() if len(v) > 1), {"prototype"})
            expected = {
                "make-interfaces-feel-better": "hub-design-ui",
                "aura-asset-images": "hub-content-media",
                "unsplash-asset-images": "hub-content-media",
                "ai-3d-scene-pipeline": "hub-game-cg",
                "ai-3d-character-pipeline": "hub-game-cg",
                "okr-planner": "hub-execution",
                "doubaofeishu_industry-analysis": "hub-strategy",
                "family-edu-gamified-skills": "hub-wellbeing",
                "ai-video-production": "hub-video-code",
                "anidoodle": "hub-video-code",
                "guizang-product-video-skill": "hub-video-code",
                "motion-showreel": "hub-video-code",
                "game-debug": "hub-game-h5",
            }
            for name, hub in expected.items():
                self.assertEqual(mapping[name], [hub], name)

    def test_listing_and_generated_frontmatter(self):
        catalog = json.loads((ROOT / "docs" / "skill-consolidation" / "hub-catalog.json").read_text(encoding="utf-8"))
        listing = (ROOT / "docs" / "skill-consolidation" / "hub-listing.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(listing), 22)
        chars = sum(len(line) + 1 for line in listing)
        self.assertEqual(chars, catalog["listing_chars"])
        self.assertLessEqual(chars, 7200)
        self.assertLessEqual(round(chars / 3.5), 2000)
        self.assertLessEqual(catalog["max_description_chars"], 280)
        for hub in catalog["hubs"]:
            md = (ROOT / "docs" / "skill-consolidation" / "hubs" / hub["id"] / "SKILL.md").read_text(encoding="utf-8")
            m = re.match(r"^---" + NL + r"name: (.+?)" + NL + r"description: (.+?)" + NL + r"version:", md)
            self.assertIsNotNone(m, hub["id"])
            self.assertEqual(m.group(1), hub["id"])
            self.assertEqual(m.group(2), hub["description"])
            self.assertIn("Not for", hub["description"])

    def test_preview_store_is_clean_and_verified(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "docs"
            store = Path(td) / "store"
            r = run([sys.executable, "scripts/build-skill-hubs.py", "--out-dir", str(out_dir), "--preview-store", str(store), "--quiet"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            dirs = sorted(p.name for p in store.iterdir() if p.is_dir())
            self.assertEqual(len(dirs), 22)
            self.assertTrue(all(name.startswith("hub-") for name in dirs))
            for name in dirs:
                src = out_dir / "hubs" / name / "SKILL.md"
                dst = store / name / "SKILL.md"
                self.assertEqual(src.read_bytes(), dst.read_bytes())
            r2 = run([sys.executable, "scripts/verify-skill-hubs.py", "--preview-store", str(store), "--catalog", str(out_dir / "hub-catalog.json"), "--strict"])
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)

    def test_audit_script_runs(self):
        r = run([sys.executable, "scripts/audit-skill-context.py"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        # audit counts every canonical leaf present on disk (includes initialized submodules)
        expected_leaves = sum(
            1
            for md in (ROOT / "SKILL").rglob("SKILL.md")
            if len(md.relative_to(ROOT / "SKILL").parts) == 4
        )
        self.assertEqual(data["vault_leaves"], expected_leaves)
        manifest = [
            line for line in (ROOT / "scripts" / "install-manifest.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        ]
        self.assertEqual(data["manifest_active"], len(manifest))
        if (Path.home() / ".agents" / "skills").is_dir():
            mode = json.loads((ROOT / "scripts" / "install-scope.json").read_text(encoding="utf-8")).get("mode", "skills")
            expected_min = 22 if mode == "hubs" else 200
            self.assertGreaterEqual(data["store_unique_names"], expected_min)
            self.assertGreater(data["store_unique_metadata"]["chars"], 0)
        self.assertLessEqual(data["store_unique_metadata"]["at_4_chars_per_token"], data["store_unique_metadata"]["at_3_5_chars_per_token"])
        self.assertEqual(data["ten_turn_math"]["uncached_total_input_tokens"], 200000)
        self.assertEqual(data["ten_turn_math"]["cached_illustrative_equivalent_tokens"], 43000)

    def test_lexical_routing_smoke(self):
        r = run([sys.executable, "scripts/eval-hub-routing.py"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = re.search(r"accuracy: (\d+)/(\d+) = ([0-9.]+)%", r.stdout)
        self.assertIsNotNone(m, r.stdout)
        self.assertGreaterEqual(int(m.group(1)) / int(m.group(2)), 0.85)
        self.assertIn("false_positives: 0", r.stdout)
        prompts = json.loads((ROOT / "docs" / "skill-consolidation" / "trigger-prompts.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(prompts), 50)
        self.assertTrue(any(re.search(r"[\u4e00-\u9fff]", p["prompt"]) for p in prompts))
        self.assertTrue(any(p["expected_hub"] == "__none__" for p in prompts))

    def test_installer_writes_vault_root_pointer(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--apply"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            hubs = sorted(p.name for p in store.iterdir() if p.is_dir())
            self.assertEqual(len(hubs), 22)
            for hub in hubs:
                self.assertTrue((store / hub / "SKILL.md").exists())
                self.assertEqual((store / hub / "vault-root.txt").read_text(encoding="utf-8").strip(), str(ROOT))

    def test_installer_set_hub_mode_with_temp_scope(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            scope = Path(td) / "scope.json"
            scope.write_text('{"mode": "skills"}', encoding="utf-8")
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--apply", "--set-hub-mode", "--scope-file", str(scope)])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(json.loads(scope.read_text(encoding="utf-8"))["mode"], "hubs")
            # Failure path: missing build script must restore the previous scope and return non-zero.
            scope2 = Path(td) / "scope2.json"
            scope2.write_text('{"mode": "skills"}', encoding="utf-8")
            r2 = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--apply", "--set-hub-mode", "--scope-file", str(scope2), "--build-script", str(Path(td) / "missing.ps1")])
            self.assertNotEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertEqual(json.loads(scope2.read_text(encoding="utf-8"))["mode"], "skills")

    def test_build_manifest_hub_mode_probe(self):
        powershell = shutil.which("powershell")
        if not powershell:
            self.skipTest("powershell unavailable")
        with tempfile.TemporaryDirectory() as td:
            manifest = Path(td) / "hub-manifest.txt"
            holdback = Path(td) / "hub-holdback.txt"
            r = run([powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "scripts/build-manifest.ps1", "-Mode", "hubs", "-OutFile", str(manifest), "-HoldbackOut", str(holdback), "-Quiet"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            active = [l for l in manifest.read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#")]
            self.assertEqual(len(active), 22)
            self.assertTrue(all(l.startswith("hub-") for l in active))
            held = [l for l in holdback.read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#")]
            self.assertGreaterEqual(len(held), 280)

    def test_installer_archive_and_rollback_transaction(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            (store / "old-skill").mkdir()
            (store / "old-skill" / "SKILL.md").write_text("---" + NL + "name: old-skill" + NL + "description: old" + NL + "---" + NL, encoding="utf-8")
            archive = Path(td) / "archive"
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--archive", str(archive), "--apply", "--archive-mode", "all", "--confirm-archive"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(len([p for p in store.iterdir() if p.is_dir()]), 22)
            self.assertTrue((archive / "cutover-manifest.json").exists())
            r2 = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--archive", str(archive), "--rollback", "--apply"])
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertEqual([p.name for p in store.iterdir() if p.is_dir()], ["old-skill"])

    def test_rollback_collision_is_preflight_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            for name in ("old-a", "old-b"):
                (store / name).mkdir()
                (store / name / "SKILL.md").write_text("---" + NL + "name: " + name + NL + "description: old" + NL + "---" + NL, encoding="utf-8")
            archive = Path(td) / "archive"
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--archive", str(archive), "--apply", "--archive-mode", "all", "--confirm-archive"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (store / "old-b").mkdir()
            r2 = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--archive", str(archive), "--rollback", "--apply"])
            self.assertEqual(r2.returncode, 2, r2.stdout + r2.stderr)
            self.assertFalse((store / "old-a").exists())
            self.assertTrue((archive / "old-a").exists())
            self.assertTrue((store / "old-b").exists())
            self.assertEqual(len([p for p in store.iterdir() if p.is_dir() and p.name.startswith("hub-")]), 22)

    def test_strict_verifier_rejects_broken_hub_payload(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--apply"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r2 = run([sys.executable, "scripts/verify-skill-hubs.py", "--store", str(store), "--strict"])
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            (store / "hub-video-code" / "SKILL.md").write_text("---" + NL + "name: wrong" + NL + "description: wrong" + NL + "---" + NL, encoding="utf-8")
            r3 = run([sys.executable, "scripts/verify-skill-hubs.py", "--store", str(store), "--strict"])
            self.assertEqual(r3.returncode, 1, r3.stdout + r3.stderr)
            data = json.loads(r3.stdout)
            self.assertTrue(any(item["hub"] == "hub-video-code" for item in data["invalid_hubs"]))

    def test_leaf_resolution_from_vault_root_pointer(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--apply"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            catalog = json.loads((ROOT / "docs" / "skill-consolidation" / "hub-catalog.json").read_text(encoding="utf-8"))
            for hub in catalog["hubs"]:
                vault_root = Path((store / hub["id"] / "vault-root.txt").read_text(encoding="utf-8").strip())
                self.assertTrue(vault_root.exists())
                md = (store / hub["id"] / "SKILL.md").read_text(encoding="utf-8")
                for leaf in hub["leaves"]:
                    self.assertIn(leaf["path"], md)
                    self.assertTrue((vault_root / leaf["path"]).exists(), leaf["path"])


    def test_rollback_missing_archive_payload_fails_without_removing_hubs(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / 'store'
            store.mkdir()
            (store / 'old-skill').mkdir()
            (store / 'old-skill' / 'SKILL.md').write_text('---' + NL + 'name: old-skill' + NL + 'description: old' + NL + '---' + NL, encoding='utf-8')
            archive = Path(td) / 'archive'
            r = run([sys.executable, 'scripts/install-skill-hubs.py', '--store', str(store), '--archive', str(archive), '--apply', '--archive-mode', 'all', '--confirm-archive'])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            shutil.rmtree(archive / 'old-skill')
            r2 = run([sys.executable, 'scripts/install-skill-hubs.py', '--store', str(store), '--archive', str(archive), '--rollback', '--apply'])
            self.assertEqual(r2.returncode, 2, r2.stdout + r2.stderr)
            self.assertIn('missing=', r2.stderr)
            self.assertEqual(len([p for p in store.iterdir() if p.is_dir() and p.name.startswith('hub-')]), 22)

    def test_hub_mode_manifest_passes_check_manifest(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import check_manifest
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            hub_dir = root / "docs/skill-consolidation/hubs/hub-agents"
            hub_dir.mkdir(parents=True)
            (hub_dir / "SKILL.md").write_text(
                "---" + NL + "name: hub-agents" + NL + "description: agents" + NL + "---" + NL,
                encoding="utf-8")
            leaf = root / "SKILL/content/tier0/leaf-a"
            leaf.mkdir(parents=True)
            (leaf / "SKILL.md").write_text(
                "---" + NL + "name: leaf-a" + NL + "description: leaf" + NL + "---" + NL,
                encoding="utf-8")
            scratch = root / ".scratch/bundle/SKILL/content/tier0/leaf-a"
            scratch.mkdir(parents=True)
            (scratch / "SKILL.md").write_text(
                "---" + NL + "name: leaf-a" + NL + "description: duplicate copy" + NL + "---" + NL,
                encoding="utf-8")
            (root / "scripts").mkdir()
            (root / "scripts/install-manifest.txt").write_text(
                "hub-agents|docs/skill-consolidation/hubs/hub-agents|A" + NL, encoding="utf-8")
            (root / "scripts/install-holdback.txt").write_text("leaf-a|tier0|content" + NL, encoding="utf-8")
            (root / "scripts/skill-tiers.txt").write_text(
                "hub-agents|A" + NL + "leaf-a|A" + NL, encoding="utf-8")
            self.assertEqual(check_manifest.check(root), [])
            (hub_dir / "SKILL.md").write_text(
                "---" + NL + "name: wrong" + NL + "description: x" + NL + "---" + NL,
                encoding="utf-8")
            errors = check_manifest.check(root)
            self.assertTrue(any("hub name mismatch" in e for e in errors), errors)

    def test_installer_rollback_restores_scope_mode(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            (store / "old-skill").mkdir()
            (store / "old-skill" / "SKILL.md").write_text(
                "---" + NL + "name: old-skill" + NL + "description: old" + NL + "---" + NL,
                encoding="utf-8")
            scope = Path(td) / "scope.json"
            scope.write_text('{"mode": "skills"}', encoding="utf-8")
            archive = Path(td) / "archive"
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store),
                     "--archive", str(archive), "--apply", "--archive-mode", "all",
                     "--confirm-archive", "--set-hub-mode", "--scope-file", str(scope)])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(json.loads(scope.read_text(encoding="utf-8"))["mode"], "hubs")
            r2 = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store),
                      "--archive", str(archive), "--rollback", "--apply"])
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertEqual(json.loads(scope.read_text(encoding="utf-8"))["mode"], "skills")
            self.assertEqual([p.name for p in store.iterdir() if p.is_dir()], ["old-skill"])

    def test_strict_verifier_honors_external_allowlist_and_blocks_rogue_dir(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "store"
            store.mkdir()
            r = run([sys.executable, "scripts/install-skill-hubs.py", "--store", str(store), "--apply"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (store / "debug-live").mkdir()
            (store / "debug-live" / "SKILL.md").write_text(
                "---" + NL + "name: debug-live" + NL + "description: host builtin" + NL + "---" + NL,
                encoding="utf-8",
            )
            # Without allowlist, strict must fail with exit 2.
            r_no_allow = run([sys.executable, "scripts/verify-skill-hubs.py", "--store", str(store), "--strict"])
            self.assertEqual(r_no_allow.returncode, 2, r_no_allow.stdout + r_no_allow.stderr)
            # With .external-allow.txt (matching skill_sync.py), allowlisted dir passes.
            (store / ".external-allow.txt").write_text(
                "# Intentional host built-in skills" + NL + "debug-live" + NL + "../bad" + NL,
                encoding="utf-8-sig",
            )
            r_allow = run([sys.executable, "scripts/verify-skill-hubs.py", "--store", str(store), "--strict"])
            self.assertEqual(r_allow.returncode, 0, r_allow.stdout + r_allow.stderr)
            data_ok = json.loads(r_allow.stdout)
            self.assertTrue(data_ok["strict_ok"])
            self.assertEqual(data_ok["allowlisted_dirs"], ["debug-live"])
            self.assertEqual(data_ok["non_hub_dirs"], 0)
            # Adding an un-allowlisted rogue dir must still fail closed with exit 2.
            (store / "rogue-skill").mkdir()
            (store / "rogue-skill" / "SKILL.md").write_text(
                "---" + NL + "name: rogue-skill" + NL + "description: rogue" + NL + "---" + NL,
                encoding="utf-8",
            )
            r_rogue = run([sys.executable, "scripts/verify-skill-hubs.py", "--store", str(store), "--strict"])
            self.assertEqual(r_rogue.returncode, 2, r_rogue.stdout + r_rogue.stderr)
            data_bad = json.loads(r_rogue.stdout)
            self.assertFalse(data_bad["strict_ok"])
            self.assertEqual(data_bad["non_hub_dirs"], 1)
            self.assertEqual(data_bad["non_hub_sample"], ["rogue-skill"])

    def test_build_manifest_holdback_out_in_skills_mode(self):
        powershell = shutil.which("powershell")
        if not powershell:
            self.skipTest("powershell unavailable")
        with tempfile.TemporaryDirectory() as td:
            manifest = Path(td) / "m.txt"
            holdback = Path(td) / "h.txt"
            r = run([powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                     "scripts/build-manifest.ps1", "-Mode", "skills", "-OutFile", str(manifest),
                     "-HoldbackOut", str(holdback), "-Quiet"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(holdback.exists())
            self.assertFalse((Path(td) / "install-holdback.txt").exists())


if __name__ == "__main__":
    unittest.main()
