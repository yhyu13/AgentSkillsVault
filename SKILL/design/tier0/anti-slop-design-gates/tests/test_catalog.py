# -*- coding: utf-8 -*-
import contextlib
import copy
import io
import json
import subprocess
import sys

sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import catalog as cat  # noqa: E402
import build_catalog as builder  # noqa: E402
import fetch_assets  # noqa: E402


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = cat.load_catalog(cat.ROOT)

    def test_catalog_verifies_and_counts(self):
        data = cat.stats(self.catalog)
        self.assertEqual(self.catalog["schema"], 1)
        self.assertEqual(data["gates"], 90)
        self.assertEqual(data["floor"], 39)
        self.assertEqual(data["reflex"], 50)
        self.assertEqual(data["ledger"], 1)
        self.assertEqual(data["finish_checks"], 26)
        self.assertEqual(data["critique_axes"], 6)
        self.assertEqual(data["themes"], 50)
        self.assertEqual(data["jobs"], 10)
        self.assertEqual(data["genres"], 4)
        self.assertEqual(data["macrostructures"], 21)
        self.assertEqual(data["photos"], 755)

    def test_manifest_sha_matches_file(self):
        manifest = cat.load_manifest(cat.ROOT)
        path = ROOT / "data" / "catalog.json"
        self.assertEqual(cat.sha256_file(path), manifest["catalog_sha256"])
        self.assertEqual(path.stat().st_size, manifest["catalog_bytes"])
        self.assertRegex(manifest["catalog_sha256"], r"^[0-9a-f]{64}$")

    def test_manifest_counts_match_catalog(self):
        manifest = cat.load_manifest(cat.ROOT)
        data = cat.stats(self.catalog)
        for key, value in manifest["counts"].items():
            self.assertEqual(data[key], value, key)
        self.assertEqual(manifest["upstream_commit"], self.catalog["source"]["commit"])
        self.assertEqual(manifest["snapshot_date"], "2026-12-16")

    def test_manifest_upstream_hashes(self):
        manifest = cat.load_manifest(cat.ROOT)
        hashes = manifest["upstream_file_sha256"]
        self.assertEqual(len(hashes), 7)
        for name, digest in hashes.items():
            self.assertRegex(digest, r"^[0-9a-f]{64}$", name)
            self.assertTrue(name.startswith("skills/hallmark/"), name)

    def test_source_metadata(self):
        source = self.catalog["source"]
        self.assertEqual(source["repository"], "https://github.com/Nutlope/hallmark")
        self.assertEqual(source["license"], "MIT")
        self.assertEqual(source["upstream_version"], "2.0.0")
        self.assertRegex(source["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(source["stars_at_snapshot"], 70752)

    def test_gates_unique_and_valid(self):
        gates = self.catalog["gates"]
        ids = [gate["id"] for gate in gates]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual({gate["tier"] for gate in gates}, {"Floor", "Reflex", "Ledger"})
        for gate in gates:
            self.assertRegex(gate["class"], r"^(?:M|R|J)(?:/(?:M|R|J))*$")
            self.assertTrue(gate["tell"])
            self.assertTrue(gate["fix"])
            self.assertTrue(gate["section"])

    def test_floor_and_reflex_membership(self):
        by_id = {gate["id"]: gate for gate in self.catalog["gates"]}
        for gate_id in ("2a", "7a", "10a", "19", "20", "24a", "26a", "27", "30a", "33", "34", "40", "48", "54", "58", "62", "63", "67", "70"):
            self.assertEqual(by_id[gate_id]["tier"], "Floor", gate_id)
        for gate_id in ("1", "2b", "3", "8", "25", "29", "37", "38iii", "74", "75", "78", "85"):
            self.assertEqual(by_id[gate_id]["tier"], "Reflex", gate_id)
        ledger = [gate for gate in self.catalog["gates"] if gate["tier"] == "Ledger"]
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0]["id"], "32")

    def test_audit_rule_citations_resolve_to_catalog_gates(self):
        import audit
        gate_ids = {gate["id"] for gate in self.catalog["gates"]}
        self.assertGreaterEqual(len(audit.RULE_META), 37)
        for rule_id, meta in audit.RULE_META.items():
            self.assertTrue(meta["cite"].startswith("gates.md#"), rule_id)
            gate_id = meta["cite"].split("#", 1)[1]
            self.assertIn(gate_id, gate_ids, rule_id)

    def test_critique_axes_order_and_names(self):
        axes = self.catalog["critique_axes"]
        self.assertEqual([a["id"] for a in axes], ["P", "H", "E", "S", "R", "V"])
        self.assertEqual([a["name"] for a in axes], ["Philosophy", "Hierarchy", "Execution", "Specificity", "Restraint", "Variety"])
        for axis in axes:
            self.assertTrue(axis["score3"])
            self.assertTrue(axis["score5"])

    def test_finish_checks_complete(self):
        checks = self.catalog["finish_checks"]
        self.assertEqual([c["id"] for c in checks], ["F%d" % i for i in range(1, 27)])
        for check in checks:
            self.assertGreater(len(check["text"]), 5)

    def test_themes_unique_complete_and_tokens(self):
        themes = self.catalog["themes"]
        self.assertEqual(len(themes), 50)
        slugs = [theme["slug"] for theme in themes]
        self.assertEqual(len(slugs), len(set(slugs)))
        for theme in themes:
            self.assertRegex(theme["slug"], r"^[a-z0-9][a-z0-9-]*$")
            self.assertIn(theme["genre"], cat.GENRE_SLUGS)
            self.assertGreaterEqual(len(theme["keywords"]), 5)
            self.assertIn(":root", theme["tokens_css"])
            self.assertIn("--color-", theme["tokens_css"])
            self.assertEqual(theme["tokens_css"].count("{"), theme["tokens_css"].count("}"))
            self.assertTrue(theme["material"])
            self.assertTrue(theme["do_nots"])
            self.assertTrue(theme["build_hint"])

    def test_cobalt_theme_spot_check(self):
        cobalt = cat.get_theme(self.catalog, "cobalt")
        self.assertEqual(cobalt["genre"], "modern-minimal")
        self.assertIn("Familjen Grotesk", cobalt["display"]["face"])
        self.assertIn("api", cobalt["keywords"])
        self.assertIn("--color-accent", cobalt["tokens_css"])

    def test_jobs_exact_slugs(self):
        self.assertEqual([job["slug"] for job in self.catalog["jobs"]], list(cat.JOB_SLUGS))
        for job in self.catalog["jobs"]:
            for key in ("title", "action", "sections", "ends", "text"):
                self.assertGreater(len(job[key]), 10, job["slug"])
        self.assertNotIn(" ", "".join(job["slug"] for job in self.catalog["jobs"]))

    def test_genres_four(self):
        self.assertEqual([genre["slug"] for genre in self.catalog["genres"]], sorted(cat.GENRE_SLUGS))
        for genre in self.catalog["genres"]:
            self.assertGreater(len(genre["text"]), 100)

    def test_macrostructures_sorted_and_full(self):
        macros = self.catalog["macrostructures"]
        self.assertEqual(len(macros), 21)
        slugs = [m["slug"] for m in macros]
        self.assertEqual(slugs, sorted(slugs))
        self.assertEqual(len(set(slugs)), 21)
        for macro in macros:
            self.assertTrue(macro["title"])
            self.assertGreater(len(macro["summary"]), 30)
            self.assertGreater(len(macro["text"]), 80)

    def test_photos_license_counts(self):
        photos = self.catalog["photos"]
        self.assertEqual(photos["total"], 755)
        self.assertEqual(photos["actual"], 755)
        self.assertEqual(sum(photos["licenses"].values()), 755)
        self.assertEqual(photos["licenses"]["CC BY-SA 4.0"], 405)
        self.assertEqual(photos["licenses"]["CC0"], 73)
        self.assertIn("Wikimedia Commons", photos["source"])

    def test_load_catalog_rejects_tampered_catalog(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            (data_dir / "catalog.json").write_text(json.dumps({"schema": 1}), encoding="utf-8")
            (data_dir / "manifest.json").write_bytes((ROOT / "data" / "manifest.json").read_bytes())
            with self.assertRaises(cat.CatalogError):
                cat.load_catalog(Path(td))
        for bad_licenses in ([], {"CC BY-SA 4.0": "405"}):
            catalog = json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))
            catalog["photos"]["licenses"] = bad_licenses
            with self.assertRaises(cat.CatalogError):
                cat.validate_catalog(catalog)

    def test_load_catalog_rejects_bad_manifest_counts(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            (data_dir / "catalog.json").write_bytes((ROOT / "data" / "catalog.json").read_bytes())
            manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
            manifest["counts"]["themes"] = 49
            (data_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(cat.CatalogError):
                cat.load_catalog(Path(td))

    def test_load_manifest_rejects_non_object_counts(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            for bad_counts in ([], {"gates": "90"}):
                manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
                manifest["counts"] = bad_counts
                (data_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaises(cat.CatalogError):
                    cat.load_manifest(Path(td))

    def test_validate_catalog_rejects_duplicate_gate(self):
        broken = copy.deepcopy(self.catalog)
        broken["gates"].append(dict(broken["gates"][0]))
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog(broken)

    def test_validate_catalog_rejects_missing_tokens(self):
        broken = copy.deepcopy(self.catalog)
        broken["themes"][0]["tokens_css"] = ""
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog(broken)

    def test_validate_catalog_rejects_bad_axes(self):
        broken = copy.deepcopy(self.catalog)
        broken["critique_axes"][0]["name"] = "hilosophy"
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog(broken)

    def test_load_manifest_missing_raises(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(cat.CatalogError):
                cat.load_manifest(Path(td))

    def test_normalize_and_phrase_matching(self):
        self.assertEqual(cat.normalize("  ＡＰＩ \n Docs "), "api docs")
        self.assertTrue(cat.phrase_in(cat.normalize("Developer API docs"), "api"))
        self.assertFalse(cat.phrase_in(cat.normalize("rapid application"), "api"))
        self.assertFalse(cat.phrase_in(cat.normalize("doctor"), "doc"))
        self.assertTrue(cat.phrase_in(cat.normalize("一个医疗预约页面"), "医疗"))
        self.assertFalse(cat.phrase_in("", "api"))

    def test_expand_brief_chinese_concepts(self):
        expanded = cat.expand_brief("给诊所做一个医疗预约页面")
        self.assertIn("health", expanded)
        self.assertIn("book", expanded)

    def test_infer_job_examples(self):
        cases = [
            ("clinic appointment booking for seniors", "book"),
            ("newsletter about weeknight recipes", "subscribe"),
            ("download the app and try it free", "try"),
            ("conference tickets for the design summit", "attend"),
            ("an online store to buy ceramic mugs", "buy"),
            ("create account for the beta", "sign-up"),
            ("hiring senior backend engineers", "hire"),
            ("join the community membership club", "join"),
            ("listen to the new podcast episode", "listen"),
            ("museum opening hours and address", "visit"),
            ("医疗预约页面", "book"),
        ]
        for brief, expected in cases:
            result = cat.infer_job(brief, self.catalog)
            self.assertEqual(result["job"]["slug"], expected, brief)
            self.assertTrue(result["inferred"])
            self.assertGreater(result["score"], 0)

    def test_infer_job_explicit_and_errors(self):
        explicit = cat.infer_job("anything", self.catalog, explicit="hire")
        self.assertEqual(explicit["job"]["slug"], "hire")
        self.assertFalse(explicit["inferred"])
        with self.assertRaises(cat.CatalogError):
            cat.infer_job("anything", self.catalog, explicit="nope")
        with self.assertRaises(cat.CatalogError):
            cat.infer_job("   ", self.catalog)
        with self.assertRaises(cat.CatalogError):
            cat.infer_job("purple elephant", self.catalog)
        with self.assertRaises(cat.CatalogError):
            cat.infer_job("book tickets", self.catalog)

    def test_score_themes_keyword_match_and_limit(self):
        result = cat.score_themes("developer api docs sdk cli", self.catalog)
        self.assertEqual(result["mode"], "matched")
        self.assertEqual(len(result["picks"]), 3)
        slugs = [pick["theme"]["slug"] for pick in result["picks"]]
        self.assertIn("cobalt", slugs)
        top = result["picks"][0]
        self.assertGreater(top["score"], 0)
        self.assertTrue(top["matched_keywords"])
        self.assertEqual([p["rank"] for p in result["picks"]], [1, 2, 3])

    def test_score_themes_deterministic_and_seed_sensitive(self):
        first = cat.score_themes("developer api docs", self.catalog, seed="alpha")
        second = cat.score_themes("developer api docs", self.catalog, seed="alpha")
        self.assertEqual(first, second)
        unmatched = "xylophone quantum zebra"
        dealt_a = cat.score_themes(unmatched, self.catalog, seed="0")
        self.assertEqual(dealt_a["mode"], "dealt_by_seed")
        self.assertEqual(dealt_a["picks"][0]["score"], 0)
        first_picks = set()
        for seed in ("0", "1", "2", "3", "4"):
            first_picks.add(cat.score_themes(unmatched, self.catalog, seed=seed)["picks"][0]["theme"]["slug"])
        self.assertGreater(len(first_picks), 1)

    def test_score_themes_genre_and_exclude(self):
        filtered = cat.score_themes("developer api docs", self.catalog, genre="modern-minimal")
        self.assertTrue(all(p["theme"]["genre"] == "modern-minimal" for p in filtered["picks"]))
        excluded = cat.score_themes("developer api docs sdk cli docs", self.catalog, exclude=["cobalt"])
        self.assertNotIn("cobalt", [p["theme"]["slug"] for p in excluded["picks"]])
        self.assertEqual(excluded["excluded"], ["cobalt"])
        modern = [t["slug"] for t in self.catalog["themes"] if t["genre"] == "modern-minimal"]
        with self.assertRaises(cat.CatalogError):
            cat.score_themes("developer api", self.catalog, genre="modern-minimal", exclude=modern)

    def test_score_themes_invalid_inputs(self):
        with self.assertRaises(cat.CatalogError):
            cat.score_themes("", self.catalog)
        with self.assertRaises(cat.CatalogError):
            cat.score_themes("api", self.catalog, genre="nope")
        with self.assertRaises(cat.CatalogError):
            cat.score_themes("api", self.catalog, limit=0)
        with self.assertRaises(cat.CatalogError):
            cat.score_themes("api", self.catalog, exclude=["not-a-theme"])

    def test_get_theme_unknown_raises(self):
        with self.assertRaises(cat.CatalogError):
            cat.get_theme(self.catalog, "missing")

    def test_cli_verify_stats_and_deal(self):
        env = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        verify = subprocess.run([sys.executable, str(SCRIPTS / "catalog.py"), "verify"],
                                capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, **env}, timeout=60)
        self.assertEqual(verify.returncode, 0, verify.stderr)
        self.assertIn("CATALOG OK", verify.stdout)
        actual_files = sum(1 for item in ROOT.rglob("*")
                           if item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc")
        self.assertIn("files=%d" % actual_files, verify.stdout)
        stats = subprocess.run([sys.executable, str(SCRIPTS / "catalog.py"), "stats", "--json"],
                               capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, **env}, timeout=60)
        self.assertEqual(stats.returncode, 0)
        data = json.loads(stats.stdout)
        self.assertEqual(data["themes"], 50)
        deal = subprocess.run([sys.executable, str(SCRIPTS / "catalog.py"), "deal", "developer api docs", "--json"],
                              capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, **env}, timeout=60)
        self.assertEqual(deal.returncode, 0, deal.stderr)
        self.assertEqual(len(json.loads(deal.stdout)["picks"]), 3)
        deal_ex = subprocess.run([sys.executable, str(SCRIPTS / "catalog.py"), "deal", "developer api docs", "--exclude", "almanac, arcade", "--json"],
                                 capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, **env}, timeout=60)
        self.assertEqual(deal_ex.returncode, 0, deal_ex.stderr)
        bad = subprocess.run([sys.executable, str(SCRIPTS / "catalog.py"), "deal", "", "--json"],
                             capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, **env}, timeout=60)
        self.assertEqual(bad.returncode, 2)



    def test_build_catalog_checkout_commit_resolution(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / ".git" / "refs" / "heads").mkdir(parents=True)
            (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (repo / ".git" / "refs" / "heads" / "main").write_text(builder.COMMIT + "\n", encoding="utf-8")
            self.assertEqual(builder.resolve_checkout_commit(repo), builder.COMMIT)
            (repo / ".git" / "refs" / "heads" / "main").write_text("0" * 40 + "\n", encoding="utf-8")
            self.assertEqual(builder.resolve_checkout_commit(repo), "0" * 40)
            (repo / ".git" / "HEAD").write_text("1" * 40 + "\n", encoding="utf-8")
            self.assertEqual(builder.resolve_checkout_commit(repo), "1" * 40)
            (repo / ".git" / "HEAD").write_text("ref: refs/heads/missing\n", encoding="utf-8")
            with self.assertRaises(builder.CatalogBuildError):
                builder.resolve_checkout_commit(repo)
        with tempfile.TemporaryDirectory() as td2:
            with self.assertRaises(builder.CatalogBuildError):
                builder.resolve_checkout_commit(Path(td2))

    def test_build_catalog_rejects_wrong_commit_without_writing(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            (repo / ".git").mkdir(parents=True)
            (repo / ".git" / "HEAD").write_text("0" * 40 + "\n", encoding="utf-8")
            out = Path(td) / "out"
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = builder.main(["--repo", str(repo), "--out-dir", str(out)])
            self.assertEqual(code, 2)
            self.assertIn("expected pinned commit", stderr.getvalue())
            self.assertFalse(out.exists())
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(builder.main(["--repo", str(Path(td) / "missing"), "--out-dir", str(out)]), 2)

    def test_build_catalog_rejects_dirty_checkout(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / ".git" / "refs" / "heads").mkdir(parents=True)
            (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (repo / ".git" / "refs" / "heads" / "main").write_text(builder.COMMIT + "\n", encoding="utf-8")
            fake_proc = type("Proc", (), {"returncode": 0, "stdout": " M skills/hallmark/SKILL.md\n", "stderr": ""})()
            with mock.patch.object(builder.shutil, "which", return_value="git"), \
                    mock.patch.object(builder.subprocess, "run", return_value=fake_proc):
                with self.assertRaises(builder.CatalogBuildError) as caught:
                    builder.validate_checkout(repo)
            self.assertIn("uncommitted", str(caught.exception))

    def test_build_catalog_atomic_write_rolls_back(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            catalog_path = out / "catalog.json"
            manifest_path = out / "manifest.json"
            catalog_path.write_text("old-catalog", encoding="utf-8")
            manifest_path.write_text("old-manifest", encoding="utf-8")
            real_replace = __import__("os").replace
            calls = {"n": 0}
            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("disk full")
                return real_replace(src, dst)
            with mock.patch.object(builder.os, "replace", side_effect=flaky):
                with self.assertRaises(builder.CatalogBuildError):
                    builder._write_atomic(out, {"catalog.json": "new-catalog", "manifest.json": "new-manifest"})
            self.assertEqual(catalog_path.read_text(encoding="utf-8"), "old-catalog")
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), "old-manifest")
            leftovers = [p.name for p in out.iterdir() if ".tmp" in p.name or ".restore" in p.name]
            self.assertEqual(leftovers, [])
            builder._write_atomic(out, {"catalog.json": "new-catalog", "manifest.json": "new-manifest"})
            self.assertEqual(catalog_path.read_text(encoding="utf-8"), "new-catalog")
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), "new-manifest")
            real_open = open
            opens = {"n": 0}
            def flaky_open(file, *args, **kwargs):
                if ".tmp" in str(file):
                    opens["n"] += 1
                    if opens["n"] == 2:
                        raise OSError("disk full")
                return real_open(file, *args, **kwargs)
            import builtins
            with mock.patch.object(builtins, "open", side_effect=flaky_open):
                with self.assertRaises(builder.CatalogBuildError):
                    builder._write_atomic(out, {"catalog.json": "x-catalog", "manifest.json": "x-manifest"})
            leftovers = [p.name for p in out.iterdir() if ".tmp" in p.name or ".restore" in p.name]
            self.assertEqual(leftovers, [])
            self.assertEqual(catalog_path.read_text(encoding="utf-8"), "new-catalog")


    def test_load_catalog_missing_file_is_catalog_error(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            (data_dir / "manifest.json").write_bytes((ROOT / "data" / "manifest.json").read_bytes())
            with self.assertRaises(cat.CatalogError) as caught:
                cat.load_catalog(Path(td))
            self.assertIn("cannot read", str(caught.exception))
            stderr = io.StringIO()
            old_root = cat.ROOT
            try:
                cat.ROOT = Path(td)
                with contextlib.redirect_stderr(stderr):
                    code = cat.main(["verify"])
            finally:
                cat.ROOT = old_root
            self.assertEqual(code, 2)
            self.assertIn("CATALOG ERROR", stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())

    def test_load_manifest_invalid_utf8_is_catalog_error(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            (data_dir / "manifest.json").write_bytes(b"\xff\xfe\x00broken")
            with self.assertRaises(cat.CatalogError):
                cat.load_manifest(Path(td))

    def test_build_catalog_atomic_write_reports_incomplete_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            catalog_path = out / "catalog.json"
            manifest_path = out / "manifest.json"
            catalog_path.write_text("old-catalog", encoding="utf-8")
            manifest_path.write_text("old-manifest", encoding="utf-8")
            real_replace = __import__("os").replace
            calls = {"n": 0}
            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] in (2, 3):
                    raise OSError("disk full")
                return real_replace(src, dst)
            with mock.patch.object(builder.os, "replace", side_effect=flaky):
                with self.assertRaises(builder.CatalogBuildError) as caught:
                    builder._write_atomic(out, {"catalog.json": "new-catalog", "manifest.json": "new-manifest"})
            message = str(caught.exception)
            self.assertIn("rollback incomplete", message)
            self.assertIn(str(catalog_path), message)
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), "old-manifest")
            leftovers = [p.name for p in out.iterdir() if ".tmp" in p.name or ".restore" in p.name]
            self.assertEqual(leftovers, [])

    def test_build_catalog_worktree_commondir_ref(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            wt = root / "wt"
            git_dir = root / "worktrees" / "wt"
            git_dir.mkdir(parents=True)
            wt.mkdir()
            (wt / ".git").write_text("gitdir: ../worktrees/wt\n", encoding="utf-8")
            (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (git_dir / "commondir").write_text("../..\n", encoding="utf-8")
            (root / "refs" / "heads").mkdir(parents=True)
            (root / "refs" / "heads" / "main").write_text(builder.COMMIT + "\n", encoding="utf-8")
            self.assertEqual(builder.resolve_checkout_commit(wt), builder.COMMIT)

    def test_build_catalog_gitless_pinned_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / ".git").mkdir()
            (repo / ".git" / "HEAD").write_text(builder.COMMIT + "\n", encoding="utf-8")
            skill = repo / "skills" / "hallmark"
            for rel in builder.PINNED_UPSTREAM_LF_SHA256:
                target = skill / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("not the pinned content\n", encoding="utf-8")
            with mock.patch.object(builder.shutil, "which", return_value=None):
                with self.assertRaises(builder.CatalogBuildError) as caught:
                    builder.validate_checkout(repo)
            self.assertIn("pinned upstream file hash mismatch", str(caught.exception))

class FetchAssetsTests(unittest.TestCase):
    def test_offline_failure_and_valid_cache(self):
        script = SCRIPTS / "fetch_assets.py"
        help_run = subprocess.run([sys.executable, str(script), "--help"],
                                  capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(help_run.returncode, 0)
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "missing"
            offline = subprocess.run([sys.executable, str(script), "--offline", "--dest", str(missing)],
                                     capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(offline.returncode, 2)
            self.assertIn("no valid cache", offline.stderr)

            dest = Path(td) / "cache"
            (dest / "themes").mkdir(parents=True)
            photos = (b'{"count": 1, "photos": [{"id": "demo.jpg", '
                      b'"file": "https://upload.wikimedia.org/demo.jpg"}]}\n')
            (dest / "photos.json").write_bytes(photos)
            (dest / "themes" / "demo.jpg").write_bytes(b"\xff\xd8\xff" + b"0" * 2048)
            commit = "a" * 40
            slug = "demo"
            sha = fetch_assets.lf_sha256(photos)
            marker = {"schema": 1, "commit": commit, "photos_sha256": sha, "themes": [slug]}
            (dest / ".hallmark-assets.json").write_text(json.dumps(marker), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(fetch_assets, "load_bundle", return_value=({}, {}, commit, sha, [slug])):
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = fetch_assets.main(["--offline", "--dest", str(dest), "--json"])
            self.assertEqual(code, 0, err.getvalue())
            payload = json.loads(out.getvalue())
            self.assertTrue(payload["cached"])
            self.assertEqual(payload["themes"], 1)
            self.assertEqual(payload["photos_count"], 1)


if __name__ == "__main__":
    unittest.main()
