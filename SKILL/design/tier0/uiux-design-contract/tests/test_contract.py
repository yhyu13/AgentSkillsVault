import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import catalog as cat  # noqa: E402
import contract as ct  # noqa: E402


def run_cli(args, timeout=60):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "contract.py")] + args,
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=timeout,
    )


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = cat.load_catalog()

    def _base(self, **overrides):
        kwargs = dict(product="Healthcare App", stack="react", data_keywords="trend over time", motion=3, project_name="CareLoop")
        kwargs.update(overrides)
        return ct.build_contract("healthcare booking for seniors, calm and trustworthy", self.catalog, **kwargs)

    def test_build_contract_basic_explicit(self):
        c = self._base()
        self.assertEqual(c["schema"], 1)
        self.assertEqual(c["product"]["product_type"], "Healthcare App")
        self.assertEqual(c["product"]["no"], 8)
        self.assertEqual(c["product"]["match"], "explicit")
        self.assertEqual(c["style"]["id"], "neumorphism")
        self.assertEqual([x["name"] for x in c["style_chain"]], ["Neumorphism", "Accessible & Ethical"])
        self.assertEqual(c["palette"]["primary"], "#0891B2")
        self.assertTrue(all(x["pass"] for x in c["palette"]["contrast"]))
        self.assertEqual(len(c["palette"]["contrast"]), 7)
        primary = next(x for x in c["palette"]["contrast"] if x["pair"] == "primary/on_primary")
        self.assertEqual(primary["text"], "#000000")
        self.assertEqual(primary["surface"], "#0891B2")
        self.assertIn("#0891B2", c["allowed_colors"])
        self.assertEqual(len(c["allowed_fonts"]), 2)
        self.assertEqual(c["chart"]["best_chart"], "Line Chart")
        self.assertEqual(c["motion"]["tier"], "Subtle")
        self.assertEqual(len(c["ux_guidelines"]), 5)
        self.assertGreaterEqual(len(c["stack_guidance"]), 1)
        self.assertIsNotNone(c["pattern"])
        self.assertNotIn("typography-fallback", c["warnings"])
        self.assertIn("style-boundary-conflict:accessibility", c["warnings"])
        elderly = ct.build_contract("elderly care", self.catalog, product="Senior Care/Elderly")
        self.assertFalse(any(w.startswith("style-boundary-conflict") for w in elderly["warnings"]))


    def test_refs_follow_csv_row_pattern(self):
        c = self._base()
        self.assertEqual(c["product"]["ref"], "products.csv#8")
        self.assertEqual(c["style"]["ref"], "styles.csv#2")
        self.assertEqual(c["palette"]["ref"], "colors.csv#8")
        self.assertTrue(c["typography"]["ref"].startswith("typography.csv#"))
        self.assertTrue(all(x["ref"].startswith("ux-guidelines.csv#") for x in c["ux_guidelines"]))
        self.assertTrue(all(x["ref"].startswith("stacks/react.csv#") for x in c["stack_guidance"]))

    def test_catalog_sha_recorded(self):
        c = self._base()
        self.assertEqual(c["catalog"]["catalog_sha256"], cat.sha256_file(cat.CATALOG_PATH))
        self.assertEqual(c["catalog"]["upstream_commit"], "4c3e245ba35b05be63768977a7e185acb95d77d4")

    def test_deterministic_output(self):
        a = self._base()
        b = self._base()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        outs = []
        for seed in ("1", "2"):
            e = dict(env)
            e["PYTHONHASHSEED"] = seed
            r = subprocess.run(
                [sys.executable, str(SCRIPTS / "contract.py"), "plan",
                 "healthcare booking for seniors, calm and trustworthy",
                 "--product", "Healthcare App", "--stack", "react",
                 "--data", "trend over time", "--motion", "3", "--project", "CareLoop",
                 "--format", "json"],
                capture_output=True, text=True, encoding="utf-8", env=e, timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            outs.append(r.stdout)
        self.assertEqual(outs[0], outs[1])
        committed = json.loads((ROOT / "examples" / "demo-slop" / "contract.json").read_text(encoding="utf-8"))
        self.assertEqual(json.dumps(committed, ensure_ascii=False, indent=2) + "\n", outs[0])

    def test_empty_brief_refused(self):
        with self.assertRaises(ct.ContractError):
            ct.build_contract("   ", self.catalog, product="Healthcare App")
        with self.assertRaises(ct.ContractError):
            ct.build_contract(None, self.catalog, product="Healthcare App")

    def test_ambiguous_product_refused(self):
        with self.assertRaises(cat.CatalogError) as ctx:
            ct.build_contract("healthcare booking", self.catalog)
        self.assertIn("ambiguous", str(ctx.exception))

    def test_unknown_product_refused(self):
        with self.assertRaises(cat.CatalogError) as ctx:
            ct.build_contract("x", self.catalog, product="Clinic")
        self.assertIn("unknown --product", str(ctx.exception))

    def test_unknown_stack_refused(self):
        with self.assertRaises(cat.CatalogError) as ctx:
            ct.build_contract("x", self.catalog, product="Healthcare App", stack="cordova")
        self.assertIn("unknown --stack", str(ctx.exception))

    def test_unknown_typography_and_chart_refused(self):
        with self.assertRaises(cat.CatalogError):
            self._base(typography="No Such Font")
        with self.assertRaises(cat.CatalogError):
            self._base(chart_type="Pie 3D")

    def test_chart_unmatched_data_refused(self):
        with self.assertRaises(cat.CatalogError):
            ct.build_contract("x", self.catalog, product="Healthcare App", data_keywords="zzqqxx")

    def test_chinese_alias_contract(self):
        c = ct.build_contract("远程医疗 视频问诊", self.catalog)
        self.assertEqual(c["product"]["product_type"], "Telemedicine Platform")
        self.assertEqual(c["product"]["match"], "scored")
        self.assertTrue(any("alias:" in e for e in c["product"]["evidence"]))

    def test_all_products_build_and_contrast_gate(self):
        for prod in self.catalog["products"]:
            c = ct.build_contract("relaxed", self.catalog, product=prod["product_type"])
            self.assertEqual(c["product"]["product_type"], prod["product_type"])
            self.assertEqual(len(c["palette"]["contrast"]), 7)
            self.assertTrue(all(x["pass"] for x in c["palette"]["contrast"]))
            self.assertTrue(all(col.startswith("#") for col in c["allowed_colors"]))
            self.assertGreaterEqual(len(c["allowed_fonts"]), 1)
            self.assertIn(c["typography"]["heading"], c["allowed_fonts"])
            self.assertIn(c["typography"]["body"], c["allowed_fonts"])
            self.assertIsNotNone(c["style"]["id"])
            self.assertGreaterEqual(len(c["style_chain"]), 1)

    def test_dashboard_pattern_is_none(self):
        c = ct.build_contract("dashboard", self.catalog, product="Analytics Dashboard")
        self.assertIsNone(c["pattern"])

    def test_healthcare_pattern_resolved(self):
        c = self._base()
        self.assertIn("pattern", c)
        self.assertEqual(c["pattern"]["requested"], "Social Proof-Focused")
        self.assertIn(c["pattern"]["selection"], ("exact", "token-match"))

    def test_contrast_gate_rejects_low_contrast(self):
        data = copy.deepcopy(self.catalog)
        pal = cat.find_palette("Healthcare App", data)
        pal["on_primary"] = pal["primary"]
        with self.assertRaises(ct.ContractError) as ctx:
            ct.build_contract("x", data, product="Healthcare App")
        self.assertIn("contrast gate", str(ctx.exception))

    def test_deprecated_style_produces_warning(self):
        data = copy.deepcopy(self.catalog)
        for s in data["styles"]:
            if s["id"] == "neumorphism":
                s["status"] = "deprecated"
        c = ct.build_contract("calm", data, product="Healthcare App")
        self.assertIn("style-not-active:neumorphism", c["warnings"])
        data2 = copy.deepcopy(self.catalog)
        chain_second = next(s for s in data2["styles"] if s["name"] == "Accessible & Ethical")
        chain_second["status"] = "supplemental"
        for p in data2["products"]:
            if p["product_type"] == "Healthcare App":
                p["secondary_styles"] = "Soft UI Evolution"
        sec = next(s for s in data2["styles"] if s["name"] == "Soft UI Evolution")
        sec["status"] = "supplemental"
        c2 = ct.build_contract("calm", data2, product="Healthcare App")
        self.assertIn("style-not-active:" + chain_second["id"], c2["warnings"])
        self.assertIn("secondary-style-not-active:" + sec["id"], c2["warnings"])
        self.assertEqual(next(x for x in c2["secondary_styles"] if x["id"] == sec["id"])["status"], "supplemental")

    def test_unresolved_secondary_style_produces_warning(self):
        data = copy.deepcopy(self.catalog)
        for p in data["products"]:
            if p["product_type"] == "Healthcare App":
                p["secondary_styles"] = "Nonexistent Style"
        c = ct.build_contract("calm", data, product="Healthcare App")
        self.assertIn("secondary-style-unresolved:Nonexistent Style", c["warnings"])

    def test_typography_override(self):
        c = self._base(typography="Classic Elegant")
        self.assertEqual(c["typography"]["heading"], "Playfair Display")
        self.assertEqual(c["typography"]["selection"], "explicit")

    def test_chart_override(self):
        c = self._base(chart_type="Line Chart")
        self.assertEqual(c["chart"]["data_type"], "Trend Over Time")
        self.assertEqual(c["chart"]["selection"], "explicit")

    def test_motion_tiers_through_contract(self):
        self.assertEqual(self._base(motion=1)["motion"]["tier"], "Subtle")
        self.assertEqual(self._base(motion=5)["motion"]["tier"], "Standard")
        self.assertEqual(self._base(motion=10)["motion"]["tier"], "Complex")
        with self.assertRaises(cat.CatalogError):
            self._base(motion=0)

    def test_no_chart_or_motion_sections_when_not_requested(self):
        c = ct.build_contract("calm", self.catalog, product="Healthcare App")
        self.assertIsNone(c["chart"])
        self.assertIsNone(c["motion"])
        self.assertEqual(c["stack"], None)

    def test_markdown_sections_and_refs(self):
        text = ct.render_markdown(self._base())
        for needle in ("# CareLoop — UI Design Contract", "## 1. Product profile", "## 2. Visual direction",
                       "## 3. Palette (contrast-gated)", "## 4. Typography", "## 5. Landing / flow pattern",
                       "## 6. Data & motion", "## 7. Top UX guardrails", "## 8. Stack guidance",
                       "## 9. Anti-patterns", "ux-guidelines.csv#", "stacks/react.csv#",
                       "Recommended style chain: Neumorphism + Accessible & Ethical"):
            self.assertIn(needle, text)

    def test_markdown_default_title(self):
        c = ct.build_contract("calm", self.catalog, product="Healthcare App")
        text = ct.render_markdown(c)
        self.assertTrue(text.startswith("# UI Design Contract"))

    def test_markdown_warnings_section(self):
        data = copy.deepcopy(self.catalog)
        for s in data["styles"]:
            if s["id"] == "neumorphism":
                s["status"] = "deprecated"
        text = ct.render_markdown(ct.build_contract("calm", data, product="Healthcare App"))
        self.assertIn("## Warnings", text)
        self.assertIn("style-not-active:neumorphism", text)

    def test_markdown_without_optional_sections(self):
        text = ct.render_markdown(ct.build_contract("dashboard", self.catalog, product="Analytics Dashboard"))
        self.assertNotIn("## 5. Landing / flow pattern", text)
        self.assertNotIn("## 6. Data & motion", text)
        self.assertIn("## 9. Anti-patterns", text)

    def test_write_text_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "nested" / "out.txt"
            ct.write_text_atomic(p, "one")
            self.assertEqual(p.read_text(encoding="utf-8"), "one")
            with self.assertRaises(ct.ContractError):
                ct.write_text_atomic(p, "two")
            ct.write_text_atomic(p, "two", force=True)
            self.assertEqual(p.read_text(encoding="utf-8"), "two")
            d = Path(td) / "adir"
            d.mkdir()
            with self.assertRaises(ct.ContractError):
                ct.write_text_atomic(d, "x", force=True)
            a = Path(td) / "a.json"
            b = Path(td) / "b.md"
            a.write_text("old-a", encoding="utf-8")
            b.write_text("old-b", encoding="utf-8")
            orig_replace = os.replace
            failed = {"done": False}
            def flaky(src, dst):
                if not failed["done"] and str(dst) == str(b):
                    failed["done"] = True
                    raise OSError("simulated disk full")
                return orig_replace(src, dst)
            from unittest import mock
            with mock.patch.object(ct.os, "replace", side_effect=flaky):
                with self.assertRaises(ct.ContractError):
                    ct.write_texts_atomic([(a, "new-a"), (b, "new-b")], force=True)
            self.assertEqual(a.read_text(encoding="utf-8"), "old-a")
            self.assertEqual(b.read_text(encoding="utf-8"), "old-b")
            self.assertEqual([p.name for p in Path(td).iterdir() if p.name.startswith(".contract-")], [])
            a.write_text("old-a2", encoding="utf-8")
            b.write_text("old-b2", encoding="utf-8")
            def double_fail(src, dst):
                name = os.path.basename(str(src))
                if str(dst) == str(b):
                    raise OSError("simulated second target failure")
                if str(dst) == str(a) and name.startswith(".contract-bak-"):
                    raise OSError("simulated restore failure")
                return orig_replace(src, dst)
            with mock.patch.object(ct.os, "replace", side_effect=double_fail):
                with self.assertRaises(ct.ContractError) as ctx2:
                    ct.write_texts_atomic([(a, "new-a2"), (b, "new-b2")], force=True)
            self.assertIn("backup kept", str(ctx2.exception))
            baks = [p for p in Path(td).iterdir() if p.name.startswith(".contract-bak-")]
            self.assertEqual(len(baks), 1)
            self.assertEqual(baks[0].read_text(encoding="utf-8"), "old-a2")

    def test_cli_stdout_markdown(self):
        r = run_cli(["plan", "calm clinic", "--product", "Healthcare App"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# UI Design Contract", r.stdout)
        self.assertIn("Healthcare App", r.stdout)

    def test_cli_stdout_json(self):
        r = run_cli(["plan", "calm clinic", "--product", "Healthcare App", "--format", "json"])
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["product"]["product_type"], "Healthcare App")
        self.assertEqual(data["schema"], 1)

    def test_cli_writes_files_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "contract.json"
            md = Path(td) / "contract.md"
            args = ["plan", "calm clinic for seniors", "--product", "Healthcare App", "--stack", "react",
                    "--out", str(out), "--md", str(md)]
            r1 = run_cli(args)
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertTrue(out.exists() and md.exists())
            first = out.read_text(encoding="utf-8")
            self.assertEqual(json.loads(first)["product"]["product_type"], "Healthcare App")
            r2 = run_cli(args)
            self.assertEqual(r2.returncode, 2)
            self.assertIn("already exists", r2.stderr)
            self.assertEqual(out.read_text(encoding="utf-8"), first)
            r3 = run_cli(args + ["--force"])
            self.assertEqual(r3.returncode, 0, r3.stderr)
            out.unlink()
            md_before = md.read_text(encoding="utf-8")
            r4 = run_cli(args)
            self.assertEqual(r4.returncode, 2)
            self.assertFalse(out.exists())
            self.assertEqual(md.read_text(encoding="utf-8"), md_before)

    def test_cli_errors_exit_2(self):
        r = run_cli(["plan", "", "--product", "Healthcare App"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("CONTRACT ERROR", r.stderr)
        r = run_cli(["plan", "x", "--product", "Clinic"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown --product", r.stderr)
        r = run_cli(["plan", "healthcare booking"])
        self.assertEqual(r.returncode, 2)
        self.assertIn("ambiguous", r.stderr)
        r = run_cli(["plan", "x", "--product", "Healthcare App", "--motion", "abc"])
        self.assertEqual(r.returncode, 2)

    def test_cli_same_out_and_md_refused(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "same.txt"
            r = run_cli(["plan", "calm", "--product", "Healthcare App", "--out", str(p), "--md", str(p)])
            self.assertEqual(r.returncode, 2)
            self.assertIn("must not be the same path", r.stderr)
            self.assertFalse(p.exists())

    def test_cli_parent_is_file_refused(self):
        with tempfile.TemporaryDirectory() as td:
            blocker = Path(td) / "blocker"
            blocker.write_text("x", encoding="utf-8")
            r = run_cli(["plan", "calm", "--product", "Healthcare App", "--out", str(blocker / "child.json")])
            self.assertEqual(r.returncode, 2)
            self.assertIn("not a directory", r.stderr)
            good = Path(td) / "new.json"
            r = run_cli(["plan", "calm", "--product", "Healthcare App", "--out", str(good), "--md", str(blocker / "child.md")])
            self.assertEqual(r.returncode, 2)
            self.assertFalse(good.exists())


if __name__ == "__main__":
    unittest.main()

