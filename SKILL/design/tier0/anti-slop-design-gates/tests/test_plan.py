# -*- coding: utf-8 -*-
import json
import os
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
import plan as plan_mod  # noqa: E402

BRIEF = "clinic appointment booking for seniors, calm and trustworthy"


def run_cli(args, cwd=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, str(SCRIPTS / "plan.py")] + list(args),
                          capture_output=True, text=True, encoding="utf-8", env=env, cwd=cwd, timeout=60)


class PlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = cat.load_catalog(cat.ROOT)

    def test_build_plan_structure(self):
        result = plan_mod.build_plan(BRIEF, self.catalog)
        self.assertEqual(result["schema"], 1)
        self.assertEqual(result["tool"]["name"], "anti-slop-design-gates")
        self.assertEqual(result["job"]["slug"], "book")
        self.assertTrue(result["job"]["inferred"])
        self.assertEqual(result["job"]["ref"], "anatomy.md#book")
        direction = result["direction"]
        self.assertEqual(direction["mode"], "shortlist_awaiting_pick")
        self.assertEqual(len(direction["shortlist"]), 3)
        self.assertIsNone(direction["selected_theme"])
        self.assertEqual(len(result["gates"]["floor"]), 39)
        self.assertEqual(len(result["gates"]["reflex"]), 50)
        self.assertEqual(len(result["gates"]["ledger"]), 1)
        self.assertEqual(len(result["gates"]["finish_checks"]), 26)
        self.assertEqual(len(result["gates"]["critique_axes"]), 6)
        self.assertEqual(len(result["shape_reference"]["macrostructures"]), 21)
        self.assertEqual(result["shape_reference"]["macrostructures"][0]["ref"], "macrostructures/01-bento-grid.md")
        json.dumps(result, ensure_ascii=False)

    def test_shortlist_items_are_slim(self):
        result = plan_mod.build_plan(BRIEF, self.catalog)
        for item in result["direction"]["shortlist"]:
            self.assertIn("rank", item)
            self.assertIn("matched_keywords", item)
            self.assertIn("material", item)
            self.assertNotIn("tokens_css", item)
            self.assertTrue(item["ref"].startswith("themes/index.json#"))

    def test_explicit_job_and_errors(self):
        explicit = plan_mod.build_plan(BRIEF, self.catalog, job="visit")
        self.assertEqual(explicit["job"]["slug"], "visit")
        self.assertFalse(explicit["job"]["inferred"])
        with self.assertRaises(cat.CatalogError):
            plan_mod.build_plan(BRIEF, self.catalog, job="nope")
        with self.assertRaises(plan_mod.PlanError):
            plan_mod.build_plan("", self.catalog)
        with self.assertRaises(plan_mod.PlanError):
            plan_mod.build_plan("   ", self.catalog)
        with self.assertRaises(cat.CatalogError):
            plan_mod.build_plan("purple elephant", self.catalog)

    def test_pick_loads_full_theme(self):
        result = plan_mod.build_plan(BRIEF, self.catalog, pick="cobalt")
        self.assertEqual(result["direction"]["mode"], "selected")
        selected = result["direction"]["selected_theme"]
        self.assertEqual(selected["slug"], "cobalt")
        self.assertIn(":root", selected["tokens_css"])
        self.assertIn("--color-accent", selected["tokens_css"])
        self.assertTrue(selected["do_nots"])
        self.assertTrue(selected["build_hint"])
        self.assertIsNotNone(selected["score"])
        self.assertIsInstance(selected["matched_keywords"], list)

    def test_pick_outside_shortlist_warns(self):
        first = plan_mod.build_plan("developer api docs sdk cli", self.catalog, job="try")
        top = [item["slug"] for item in first["direction"]["shortlist"]]
        outside = next(t["slug"] for t in self.catalog["themes"] if t["slug"] not in top)
        picked = plan_mod.build_plan("developer api docs sdk cli", self.catalog, job="try", pick=outside)
        codes = [w["code"] for w in picked["warnings"]]
        self.assertIn("pick-outside-shortlist", codes)
        self.assertEqual(picked["direction"]["selected_theme"]["slug"], outside)

    def test_pick_custom(self):
        result = plan_mod.build_plan(BRIEF, self.catalog, pick="custom")
        self.assertEqual(result["direction"]["mode"], "custom")
        self.assertIsNone(result["direction"]["selected_theme"])
        self.assertTrue(result["direction"]["custom_allowed"])
        all_playful = [t["slug"] for t in self.catalog["themes"] if t["genre"] == "playful"]
        custom_filtered = plan_mod.build_plan(BRIEF, self.catalog, pick="custom", genre="playful", exclude=all_playful)
        self.assertEqual(custom_filtered["direction"]["mode"], "custom")
        self.assertEqual(custom_filtered["direction"]["shortlist"], [])
        with self.assertRaises(cat.CatalogError):
            plan_mod.build_plan(BRIEF, self.catalog, pick="custom", exclude=["not-a-theme"])
        with self.assertRaises(cat.CatalogError):
            plan_mod.build_plan(BRIEF, self.catalog, pick="custom", limit=0)

    def test_pick_conflicts(self):
        with self.assertRaises(cat.CatalogError):
            plan_mod.build_plan(BRIEF, self.catalog, pick="not-a-theme")
        with self.assertRaises(plan_mod.PlanError):
            plan_mod.build_plan(BRIEF, self.catalog, genre="playful", pick="cobalt")
        with self.assertRaises(plan_mod.PlanError):
            plan_mod.build_plan(BRIEF, self.catalog, exclude=["cobalt"], pick="cobalt")

    def test_genre_filter_and_exclude(self):
        result = plan_mod.build_plan("developer api docs sdk cli", self.catalog, job="try", genre="modern-minimal", exclude=["cobalt"])
        self.assertTrue(all(item["genre"] == "modern-minimal" for item in result["direction"]["shortlist"]))
        self.assertNotIn("cobalt", [item["slug"] for item in result["direction"]["shortlist"]])
        self.assertIn("cobalt", result["direction"]["excluded"])

    def test_seed_determinism_and_sensitivity(self):
        first = plan_mod.build_plan("xylophone quantum zebra", self.catalog, job="visit", seed="s1")
        second = plan_mod.build_plan("xylophone quantum zebra", self.catalog, job="visit", seed="s1")
        self.assertEqual(first, second)
        self.assertIn("themes-dealt-by-seed", [w["code"] for w in first["warnings"]])
        top_slugs = set()
        for seed in ("s1", "s2", "s3", "s4", "s5"):
            other = plan_mod.build_plan("xylophone quantum zebra", self.catalog, job="visit", seed=seed)
            top_slugs.add(other["direction"]["shortlist"][0]["slug"])
        self.assertGreater(len(top_slugs), 1)

    def test_warning_job_inferred(self):
        result = plan_mod.build_plan(BRIEF, self.catalog)
        self.assertIn("job-inferred", [w["code"] for w in result["warnings"]])
        explicit = plan_mod.build_plan(BRIEF, self.catalog, job="book")
        self.assertNotIn("job-inferred", [w["code"] for w in explicit["warnings"]])

    def test_ask_once_and_preflight(self):
        result = plan_mod.build_plan(BRIEF, self.catalog, audience="older adults", tone="calm")
        ask = {item["id"]: item for item in result["ask_once"]}
        self.assertEqual(sorted(ask), ["audience", "material", "tone", "use"])
        self.assertEqual(ask["audience"]["answer"], "older adults")
        self.assertEqual(ask["tone"]["answer"], "calm")
        self.assertEqual(ask["use"]["answer"], "job:book")
        self.assertIsNone(ask["material"]["answer"])
        self.assertEqual(len(result["preflight"]), 6)
        self.assertTrue(all(item["prompt"] for item in result["preflight"]))

    def test_gates_rows_and_stamp(self):
        result = plan_mod.build_plan(BRIEF, self.catalog)
        floor_ids = [g["id"] for g in result["gates"]["floor"]]
        self.assertEqual(len(floor_ids), len(set(floor_ids)))
        for gate in result["gates"]["floor"] + result["gates"]["reflex"]:
            self.assertEqual(gate["ref"], "gates.md#" + gate["id"])
            self.assertTrue(gate["tell"])
            self.assertTrue(gate["fix"])
        stamp = result["gates"]["stamp"]
        self.assertTrue(stamp["required"])
        self.assertTrue(stamp["first_non_empty_css_line"])
        self.assertTrue(stamp["charset_allowed_before"])
        self.assertIn("Hallmark", stamp["template"])
        self.assertIn("pre-emit critique", stamp["template"])
        self.assertIn("weakest", stamp["template"])
        self.assertEqual(len(stamp["rules"]), 4)
        self.assertIn("@charset", stamp["rules"][0])
        preflight = {item["id"]: item["prompt"] for item in result["preflight"]}
        self.assertIn("does not read or write .hallmark/log.json", preflight["repeat-memory"])

    def test_next_steps_and_limits(self):
        result = plan_mod.build_plan(BRIEF, self.catalog)
        self.assertGreaterEqual(len(result["next_steps"]), 5)
        self.assertIn("audit.py", result["audit_hint"])
        self.assertTrue(all(step.strip() for step in result["next_steps"]))
        self.assertTrue(all(limit.strip() for limit in result["limits"]))

    def test_invalid_limit_raises(self):
        with self.assertRaises(cat.CatalogError):
            plan_mod.build_plan(BRIEF, self.catalog, limit=0)
        with self.assertRaises(cat.CatalogError):
            plan_mod.build_plan(BRIEF, self.catalog, limit=99)

    def test_render_markdown_awaiting_and_selected(self):
        pending = plan_mod.build_plan(BRIEF, self.catalog, project="CareLoop")
        md_pending = plan_mod.render_markdown(pending)
        for needle in ("# Anti-Slop Design Plan", "## 1. The job", "## 2. Ask once", "## 4. Direction",
                       "Awaiting a pick", "## 5. Shape reference", "## 6. Gates", "### Floor",
                       "### Reflex", "### Finish checks", "## 7. Next steps"):
            self.assertIn(needle, md_pending)
        selected = plan_mod.build_plan(BRIEF, self.catalog, pick="cobalt")
        md_selected = plan_mod.render_markdown(selected)
        self.assertIn("### Selected theme: Cobalt", md_selected)
        self.assertIn("Tokens:", md_selected)
        self.assertIn("--color-accent", md_selected)
        self.assertIn("Do-nots:", md_selected)
        self.assertIn("Build hint:", md_selected)
        custom = plan_mod.render_markdown(plan_mod.build_plan(BRIEF, self.catalog, pick="custom"))
        self.assertIn("### Custom direction", custom)
        limited = plan_mod.build_plan(BRIEF, self.catalog, limit=2)
        md_limited = plan_mod.render_markdown(limited)
        self.assertIn("### Candidates (2)", md_limited)
        self.assertNotIn("Three candidates", md_limited)

    def test_deterministic_bytes(self):
        a = plan_mod.build_plan(BRIEF, self.catalog, pick="cobalt", project="P")
        b = plan_mod.build_plan(BRIEF, self.catalog, pick="cobalt", project="P")
        self.assertEqual(json.dumps(a, ensure_ascii=False, indent=2), json.dumps(b, ensure_ascii=False, indent=2))
        self.assertEqual(plan_mod.render_markdown(a), plan_mod.render_markdown(b))

    def test_cli_stdout_md_and_json(self):
        md = run_cli([BRIEF, "--job", "book", "--project", "CareLoop"])
        self.assertEqual(md.returncode, 0, md.stderr)
        self.assertTrue(md.stdout.startswith("# Anti-Slop Design Plan"))
        as_json = run_cli([BRIEF, "--job", "book", "--format", "json"])
        self.assertEqual(as_json.returncode, 0, as_json.stderr)
        data = json.loads(as_json.stdout)
        self.assertEqual(data["job"]["slug"], "book")
        self.assertEqual(data["project"], None)

    def test_cli_writes_files_and_requires_force(self):
        with tempfile.TemporaryDirectory() as td:
            out_json = Path(td) / "plan.json"
            out_md = Path(td) / "plan.md"
            first = run_cli([BRIEF, "--job", "book", "--pick", "cobalt", "--out", str(out_json), "--md", str(out_md)])
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("PLAN OK", first.stdout)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["direction"]["selected_theme"]["slug"], "cobalt")
            self.assertIn("Selected theme: Cobalt", out_md.read_text(encoding="utf-8"))
            out_md.write_text("keep me", encoding="utf-8")
            blocked = run_cli([BRIEF, "--job", "book", "--out", str(out_json), "--md", str(out_md)])
            self.assertEqual(blocked.returncode, 2)
            self.assertIn("pass --force", blocked.stderr)
            self.assertEqual(out_md.read_text(encoding="utf-8"), "keep me")
            forced = run_cli([BRIEF, "--job", "book", "--out", str(out_json), "--md", str(out_md), "--force"])
            self.assertEqual(forced.returncode, 0, forced.stderr)
            self.assertIn("# Anti-Slop Design Plan", out_md.read_text(encoding="utf-8"))

    def test_cli_prevalidates_all_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            existing = Path(td) / "existing.json"
            new_md = Path(td) / "new.md"
            existing.write_text("old", encoding="utf-8")
            proc = run_cli([BRIEF, "--job", "book", "--out", str(existing), "--md", str(new_md)])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(existing.read_text(encoding="utf-8"), "old")
            self.assertFalse(new_md.exists())
            self.assertEqual(list(Path(td).glob("*.tmp-*")), [])

    def test_cli_rejects_bad_inputs(self):
        cases = [
            (["--format", "md"], 2),
            (["purple elephant", "--format", "json"], 2),
            (["book tickets", "--format", "json"], 2),
            ([BRIEF, "--pick", "not-a-theme"], 2),
            ([BRIEF, "--job", "book", "--limit", "0"], 2),
            ([BRIEF, "--job", "book", "--genre", "nope"], 2),
        ]
        for args, code in cases:
            proc = run_cli(args)
            self.assertEqual(proc.returncode, code, args)

    def test_cli_rejects_directory_and_same_path(self):
        with tempfile.TemporaryDirectory() as td:
            proc = run_cli([BRIEF, "--job", "book", "--out", td])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("directory", proc.stderr)
            same = Path(td) / "same.out"
            proc = run_cli([BRIEF, "--job", "book", "--out", str(same), "--md", str(same)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("same path", proc.stderr)
            self.assertFalse(same.exists())

    def test_write_outputs_rolls_back_on_replace_failure(self):
        with tempfile.TemporaryDirectory() as td:
            first = Path(td) / "a.txt"
            second = Path(td) / "b.txt"
            first.write_text("old-a", encoding="utf-8")
            second.write_text("old-b", encoding="utf-8")
            real_replace = os.replace
            calls = {"n": 0}
            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("disk full")
                return real_replace(src, dst)
            with mock.patch.object(plan_mod.os, "replace", side_effect=flaky):
                with self.assertRaises(plan_mod.PlanError):
                    plan_mod._write_outputs({first: "new-a", second: "new-b"}, force=True)
            self.assertEqual(first.read_text(encoding="utf-8"), "old-a")
            self.assertEqual(second.read_text(encoding="utf-8"), "old-b")
            leftovers = [p.name for p in Path(td).iterdir() if ".tmp" in p.name or ".restore" in p.name]
            self.assertEqual(leftovers, [])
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
                with self.assertRaises(plan_mod.PlanError):
                    plan_mod._write_outputs({first: "new-a", second: "new-b"}, force=True)
            leftovers = [p.name for p in Path(td).iterdir() if ".tmp" in p.name or ".restore" in p.name]
            self.assertEqual(leftovers, [])
            self.assertEqual(first.read_text(encoding="utf-8"), "old-a")

    def test_write_outputs_removes_new_first_file_on_failure(self):
        with tempfile.TemporaryDirectory() as td:
            first = Path(td) / "newdir" / "deeper" / "a.txt"
            second = Path(td) / "b.txt"
            second.write_text("old-b", encoding="utf-8")
            real_replace = os.replace
            calls = {"n": 0}
            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("disk full")
                return real_replace(src, dst)
            with mock.patch.object(plan_mod.os, "replace", side_effect=flaky):
                with self.assertRaises(plan_mod.PlanError):
                    plan_mod._write_outputs({first: "new-a", second: "new-b"}, force=True)
            self.assertFalse(first.exists())
            self.assertFalse((Path(td) / "newdir").exists())
            self.assertEqual(second.read_text(encoding="utf-8"), "old-b")

    def test_write_outputs_same_path_and_parent_file_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "same.txt"
            alias = Path(td) / "sub" / ".." / "same.txt"
            self.assertNotEqual(target, alias)
            with self.assertRaises(plan_mod.PlanError):
                plan_mod._write_outputs({target: "a", alias: "b"})
            blocker = Path(td) / "file"
            blocker.write_text("x", encoding="utf-8")
            with self.assertRaises(plan_mod.PlanError):
                plan_mod._write_outputs({blocker / "child.txt": "a"})



    def test_write_outputs_reports_incomplete_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            first = Path(td) / "a.txt"
            second = Path(td) / "b.txt"
            first.write_text("old-a", encoding="utf-8")
            second.write_text("old-b", encoding="utf-8")
            real_replace = os.replace
            calls = {"n": 0}
            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] in (2, 3):
                    raise OSError("disk full")
                return real_replace(src, dst)
            with mock.patch.object(plan_mod.os, "replace", side_effect=flaky):
                with self.assertRaises(plan_mod.PlanError) as caught:
                    plan_mod._write_outputs({first: "new-a", second: "new-b"}, force=True)
            message = str(caught.exception)
            self.assertIn("rollback incomplete", message)
            self.assertIn(str(first), message)
            self.assertEqual(second.read_text(encoding="utf-8"), "old-b")
            leftovers = [p.name for p in Path(td).iterdir() if ".tmp" in p.name or ".restore" in p.name]
            self.assertEqual(leftovers, [])

if __name__ == "__main__":
    unittest.main()
