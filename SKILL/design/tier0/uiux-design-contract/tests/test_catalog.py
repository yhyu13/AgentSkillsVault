import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import catalog as cat  # noqa: E402
import fetch_upstream  # noqa: E402


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = cat.load_catalog()
        cls.manifest = cat.load_manifest()

    def test_manifest_counts_match_catalog(self):
        for coll in cat.REQUIRED_LIST_COLLECTIONS:
            self.assertEqual(len(self.catalog[coll]), self.manifest["counts"][coll], coll)
        self.assertEqual(len(self.catalog["stacks"]), self.manifest["counts"]["stacks"])
        self.assertEqual(
            sum(len(v) for v in self.catalog["stacks"].values()),
            self.manifest["counts"]["stack_guidelines"],
        )

    def test_snapshot_counts_exact(self):
        c = self.manifest["counts"]
        expected = {
            "styles": 89, "products": 194, "palettes": 194, "typography": 74,
            "charts": 25, "motion": 20, "ux": 141, "app_interface": 32,
            "landing": 34, "reasoning": 194, "stacks": 23, "stack_guidelines": 1346,
        }
        for key, value in expected.items():
            self.assertEqual(c[key], value, key)

    def test_style_status_counts(self):
        statuses = {}
        for row in self.catalog["styles"]:
            statuses[row["status"]] = statuses.get(row["status"], 0) + 1
        self.assertEqual(statuses, {"active": 51, "supplemental": 29, "deprecated": 9})

    def test_source_metadata(self):
        src = self.catalog["source"]
        self.assertEqual(src["license"], "MIT")
        self.assertEqual(src["upstream_version"], "2.15.0")
        self.assertEqual(src["snapshot_date"], "2026-12-16")
        self.assertTrue(src["commit"].startswith("4c3e245"))
        self.assertTrue(self.manifest["upstream_commit"].startswith("4c3e245"))

    def test_catalog_sha_matches_manifest(self):
        self.assertEqual(cat.sha256_file(cat.CATALOG_PATH), self.manifest["catalog_sha256"])

    def test_validate_catalog_shape_ok(self):
        self.assertTrue(cat.validate_catalog_shape(self.catalog, self.manifest))
        bad = copy.deepcopy(self.catalog)
        del bad["palettes"][0]["card"]
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(bad, None)
        bad2 = copy.deepcopy(self.catalog)
        del bad2["styles"][0]["type"]
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(bad2, None)
        bad3 = copy.deepcopy(self.catalog)
        bad3["palettes"][0]["on_primary"] = bad3["palettes"][0]["primary"]
        with self.assertRaises(cat.CatalogError):
            cat.validate_contrast_gate(bad3)
        import contextlib
        import io
        with mock.patch.object(cat, "load_catalog", return_value=bad3), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cat.main(["verify"]), 2)
        with mock.patch.object(cat, "load_catalog", return_value=copy.deepcopy(self.catalog)), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cat.main(["verify"]), 0)
        bad_row = copy.deepcopy(self.catalog)
        bad_row["styles"][0] = "oops"
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(bad_row, None)
        bad_src = copy.deepcopy(self.catalog)
        del bad_src["source"]
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(bad_src, None)
        bad_type = copy.deepcopy(self.catalog)
        bad_type["styles"][0]["name"] = None
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(bad_type, None)
        bad_type2 = copy.deepcopy(self.catalog)
        bad_type2["products"][0]["primary_style"] = ["x"]
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(bad_type2, None)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text(json.dumps(bad_row), encoding="utf-8")
            with self.assertRaises(cat.CatalogError):
                cat.load_catalog(path=p, check_sha=False)

    def test_duplicate_style_id_rejected(self):
        data = copy.deepcopy(self.catalog)
        data["styles"][1]["id"] = data["styles"][0]["id"]
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(data, None)

    def test_count_mismatch_rejected(self):
        data = copy.deepcopy(self.catalog)
        data["products"] = data["products"][:-1]
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(data, self.manifest)

    def test_missing_collection_rejected(self):
        data = copy.deepcopy(self.catalog)
        data["charts"] = []
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(data, self.manifest)

    def test_palettes_products_mismatch_rejected(self):
        data = copy.deepcopy(self.catalog)
        data["palettes"][0]["product_type"] = "No Such Product"
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(data, None)

    def test_missing_field_rejected(self):
        data = copy.deepcopy(self.catalog)
        del data["styles"][0]["best_for"]
        with self.assertRaises(cat.CatalogError):
            cat.validate_catalog_shape(data, None)

    def test_hash_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "catalog.json"
            data = json.loads(cat.CATALOG_PATH.read_text(encoding="utf-8"))
            data["styles"][0]["name"] = data["styles"][0]["name"] + " "
            p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(cat.CatalogError) as ctx:
                cat.load_catalog(path=p)
            self.assertIn("sha256", str(ctx.exception))

    def test_custom_path_can_skip_hash_but_still_validates_shape(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "catalog.json"
            p.write_text(cat.CATALOG_PATH.read_text(encoding="utf-8"), encoding="utf-8")
            loaded = cat.load_catalog(path=p, check_sha=False)
            self.assertEqual(len(loaded["products"]), 194)

    def test_corrupt_json_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text("{not json", encoding="utf-8")
            with self.assertRaises(cat.CatalogError):
                cat.load_catalog(path=p, check_sha=False)

    def test_bad_manifest_schema_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "manifest.json"
            p.write_text(json.dumps({"schema": 2}), encoding="utf-8")
            with self.assertRaises(cat.CatalogError):
                cat.load_manifest(p)
            for payload in ("[]", "null", "\"x\"", "123"):
                p.write_text(payload, encoding="utf-8")
                with self.assertRaises(cat.CatalogError):
                    cat.load_manifest(p)

    def test_aliases_valid(self):
        self.assertTrue(cat.validate_aliases(self.catalog))

    def test_alias_missing_target_raises(self):
        with mock.patch.dict(cat.ALIASES, {"测试": "No Such Product"}, clear=False):
            with self.assertRaises(cat.CatalogError):
                cat.validate_aliases(self.catalog)

    def test_contrast_known_values(self):
        self.assertAlmostEqual(cat.contrast_ratio("#000000", "#FFFFFF"), 21.0, places=2)
        self.assertAlmostEqual(cat.contrast_ratio("#777777", "#FFFFFF"), 4.48, places=1)

    def test_all_palettes_pass_4_5(self):
        for p in self.catalog["palettes"]:
            for check in cat.palette_contrast(p):
                self.assertTrue(check["pass"], "%s %s %.2f" % (p["product_type"], check["pair"], check["ratio"]))
                self.assertGreaterEqual(check["ratio"], 4.5)

    def test_contrast_has_seven_pairs(self):
        checks = cat.palette_contrast(self.catalog["palettes"][0])
        self.assertEqual(len(checks), 7)
        self.assertEqual(set(c["pair"] for c in checks), {
            "primary/on_primary", "secondary/on_secondary", "accent/on_accent",
            "background/foreground", "card/card_foreground", "muted/muted_foreground",
            "destructive/on_destructive",
        })
        pal = cat.find_palette("Healthcare App", self.catalog)
        by_pair = {c["pair"]: c for c in cat.palette_contrast(pal)}
        primary = by_pair["primary/on_primary"]
        self.assertEqual(primary["text"], "#000000")
        self.assertEqual(primary["surface"], "#0891B2")
        self.assertEqual(primary["fg"], "#000000")
        self.assertEqual(primary["bg"], "#0891B2")
        body = by_pair["background/foreground"]
        self.assertEqual(body["text"], "#164E63")
        self.assertEqual(body["surface"], "#ECFEFF")

    def test_invalid_hex_raises(self):
        with self.assertRaises(cat.CatalogError):
            cat.contrast_ratio("#12", "#FFFFFF")

    def test_normalize_nfkc_and_punctuation(self):
        self.assertEqual(cat.normalize("  Healthcare / Booking!\tApp "), "healthcare booking app")
        self.assertEqual(cat.normalize("ＡＢＣ　医疗"), "abc 医疗")

    def test_phrase_in_boundary(self):
        self.assertTrue(cat.phrase_in("saas analytics dashboard", "saas"))
        self.assertFalse(cat.phrase_in("saasy tools", "saas"))
        self.assertTrue(cat.phrase_in("we need a data heavy view", "data heavy"))

    def test_phrase_in_cjk(self):
        self.assertTrue(cat.phrase_in("远程医疗服务", "远程医疗"))
        self.assertFalse(cat.phrase_in("远程医疗服务", "电商"))

    def test_significant_tokens_and_bigrams(self):
        tokens = cat.significant_tokens("The calm booking and 医疗预约 flow")
        self.assertNotIn("the", tokens)
        self.assertNotIn("and", tokens)
        self.assertIn("booking", tokens)
        self.assertIn("医疗", tokens)
        self.assertIn("预约", tokens)

    def test_find_product_exact_name(self):
        res = cat.find_product("Medical Clinic", self.catalog)
        self.assertEqual(res["product"]["product_type"], "Medical Clinic")
        self.assertIn("name-exact", res["evidence"])

    def test_find_product_alias_chinese(self):
        res = cat.find_product("远程医疗", self.catalog)
        self.assertEqual(res["product"]["product_type"], "Telemedicine Platform")
        res = cat.find_product("电商", self.catalog)
        self.assertEqual(res["product"]["product_type"], "E-commerce")

    def test_find_product_design_system_alias(self):
        res = cat.find_product("design system", self.catalog)
        self.assertEqual(res["product"]["product_type"], "Design System/Component Library")

    def test_find_product_saas(self):
        res = cat.find_product("saas", self.catalog)
        self.assertEqual(res["product"]["product_type"], "SaaS (General)")

    def test_find_product_ambiguous_refused(self):
        with self.assertRaises(cat.CatalogError) as ctx:
            cat.find_product("healthcare booking", self.catalog)
        self.assertIn("ambiguous", str(ctx.exception))
        self.assertIn("Healthcare App", str(ctx.exception))

    def test_find_product_no_match_refused(self):
        with self.assertRaises(cat.CatalogError):
            cat.find_product("zzqqxx", self.catalog)

    def test_find_product_explicit_unknown_lists_candidates(self):
        with self.assertRaises(cat.CatalogError) as ctx:
            cat.find_product("x", self.catalog, explicit="Clinic")
        self.assertIn("unknown --product", str(ctx.exception))
        self.assertIn("Medical Clinic", str(ctx.exception))

    def test_find_product_explicit_exact(self):
        res = cat.find_product("ignored", self.catalog, explicit="Healthcare App")
        self.assertEqual(res["product"]["product_type"], "Healthcare App")
        self.assertEqual(res["score"], 100)
        self.assertEqual(res["evidence"], ["explicit --product"])

    def test_find_product_explicit_by_number(self):
        res = cat.find_product("ignored", self.catalog, explicit="8")
        self.assertEqual(res["product"]["product_type"], "Healthcare App")

    def test_all_primary_styles_resolve(self):
        for p in self.catalog["products"]:
            parts = cat.split_style_chain(p["primary_style"])
            self.assertTrue(parts, p["product_type"])
            for part in parts:
                self.assertIsNotNone(cat.resolve_style(part, self.catalog), "%s: %s" % (p["product_type"], part))

    def test_all_products_have_palette_and_reasoning(self):
        for p in self.catalog["products"]:
            pal = cat.find_palette(p["product_type"], self.catalog)
            self.assertEqual(pal["product_type"], p["product_type"])
            reason = cat.find_reasoning(p["product_type"], self.catalog)
            self.assertEqual(reason["category"], p["product_type"])

    def test_pick_typography_explicit(self):
        prod = cat.find_product("x", self.catalog, explicit="Healthcare App")["product"]
        style = cat.resolve_style(cat.split_style_chain(prod["primary_style"])[0], self.catalog)
        reason = cat.find_reasoning(prod["product_type"], self.catalog)
        row = cat.pick_typography("x", prod, style, reason, self.catalog, explicit="Classic Elegant")
        self.assertEqual(row["heading"], "Playfair Display")
        self.assertEqual(row["selection"], "explicit")

    def test_pick_typography_unknown_refused(self):
        prod = self.catalog["products"][0]
        style = cat.resolve_style(cat.split_style_chain(prod["primary_style"])[0], self.catalog)
        reason = cat.find_reasoning(prod["product_type"], self.catalog)
        with self.assertRaises(cat.CatalogError):
            cat.pick_typography("x", prod, style, reason, self.catalog, explicit="No Such Font")

    def test_pick_typography_fallback_warns(self):
        data = copy.deepcopy(self.catalog)
        for row in data["typography"]:
            row["mood"] = ""
            row["best_for"] = ""
        prod = data["products"][0]
        style = cat.resolve_style(cat.split_style_chain(prod["primary_style"])[0], data)
        reason = cat.find_reasoning(prod["product_type"], data)
        row = cat.pick_typography("zzqqxx", prod, style, reason, data)
        self.assertEqual(row["selection"], "fallback")
        self.assertIn("typography-fallback", row["warnings"])

    def test_pick_chart_scored(self):
        row = cat.pick_chart("trend over time", self.catalog)
        self.assertEqual(row["best_chart"], "Line Chart")
        self.assertEqual(row["selection"], "scored")

    def test_pick_chart_explicit(self):
        row = cat.pick_chart(None, self.catalog, explicit="Line Chart")
        self.assertEqual(row["data_type"], "Trend Over Time")
        self.assertEqual(row["selection"], "explicit")

    def test_pick_chart_unknown_and_unmatched_refused(self):
        with self.assertRaises(cat.CatalogError):
            cat.pick_chart(None, self.catalog, explicit="Pie 3D")
        with self.assertRaises(cat.CatalogError):
            cat.pick_chart("zzqqxx", self.catalog)

    def test_pick_motion_tiers(self):
        self.assertEqual(cat.pick_motion(1, "hover button", self.catalog)["tier"], "Subtle")
        self.assertEqual(cat.pick_motion(5, "scroll reveal", self.catalog)["tier"], "Standard")
        self.assertEqual(cat.pick_motion(10, "scroll storytelling", self.catalog)["tier"], "Complex")
        self.assertIsNone(cat.pick_motion(None, "hover", self.catalog))

    def test_pick_motion_invalid_intensity(self):
        for value in (0, 11, -1):
            with self.assertRaises(cat.CatalogError):
                cat.pick_motion(value, "hover", self.catalog)

    def test_pick_landing_exact_and_na(self):
        row = cat.pick_landing_reference("Hero + Features + CTA", self.catalog)
        self.assertEqual(row["name"], "Hero + Features + CTA")
        self.assertEqual(row["selection"], "exact")
        self.assertIsNone(cat.pick_landing_reference("N/A - Dashboard focused", self.catalog))

    def test_pick_landing_token_match(self):
        row = cat.pick_landing_reference("Social Proof-Focused", self.catalog)
        self.assertIsNotNone(row)
        self.assertEqual(row["selection"], "token-match")

    def test_pick_ux_budget_and_scores(self):
        prod = self.catalog["products"][7]
        style = cat.resolve_style(cat.split_style_chain(prod["primary_style"])[0], self.catalog)
        pattern = cat.pick_landing_reference(prod["landing_pattern"], self.catalog)
        rows = cat.pick_ux("healthcare calm accessibility", prod, style, pattern, self.catalog, budget=3)
        self.assertEqual(len(rows), 3)
        scores = [r["score"] for r in rows]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(all(s > 0 for s in scores))

    def test_pick_stack_rules(self):
        prod = self.catalog["products"][7]
        style = cat.resolve_style(cat.split_style_chain(prod["primary_style"])[0], self.catalog)
        rows = cat.pick_stack_rules("react", "healthcare booking accessibility", prod, style, self.catalog, budget=3)
        self.assertLessEqual(len(rows), 3)
        self.assertTrue(all(isinstance(r["no"], int) and r["guideline"] for r in rows))

    def test_pick_stack_rules_none_and_unknown(self):
        self.assertEqual(cat.pick_stack_rules(None, "x", {"product_type": ""}, {"keywords": ""}, self.catalog), [])
        with self.assertRaises(cat.CatalogError) as ctx:
            cat.pick_stack_rules("no-such-stack", "x", {"product_type": ""}, {"keywords": ""}, self.catalog)
        self.assertIn("unknown --stack", str(ctx.exception))


class FetchUpstreamTests(unittest.TestCase):
    def test_offline_failure_and_valid_cache(self):
        script = ROOT / "scripts" / "fetch_upstream.py"
        help_run = subprocess.run([sys.executable, str(script), "--help"],
                                  capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(help_run.returncode, 0)
        with tempfile.TemporaryDirectory() as td:
            offline = subprocess.run(
                [sys.executable, str(script), "--offline", "--dest", str(Path(td) / "missing")],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(offline.returncode, 2)
            self.assertIn("no valid cache", offline.stderr)

            dest = Path(td) / "cache"
            skill = dest / ".claude" / "skills" / "ui-ux-pro-max"
            (skill / "data").mkdir(parents=True)
            (skill / "SKILL.md").write_text("# skill\n", encoding="utf-8")
            (dest / "skill.json").write_text(
                json.dumps({"version": fetch_upstream.VERSION}), encoding="utf-8")
            for index in range(fetch_upstream.MIN_CSV):
                (skill / "data" / ("t%02d.csv" % index)).write_text("a,b\n1,2\n", encoding="utf-8")
            marker = {"repo": fetch_upstream.REPO, "commit": fetch_upstream.COMMIT}
            (dest / ".uiux-fetch.json").write_text(json.dumps(marker), encoding="utf-8")

            ok = subprocess.run(
                [sys.executable, str(script), "--offline", "--dest", str(dest), "--json"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)
            payload = json.loads(ok.stdout)
            self.assertTrue(payload["cached"])
            self.assertEqual(payload["version"], fetch_upstream.VERSION)
            self.assertEqual(payload["data_csv"], fetch_upstream.MIN_CSV)
            self.assertEqual(payload["skills"], ["ui-ux-pro-max"])


if __name__ == "__main__":
    unittest.main()

