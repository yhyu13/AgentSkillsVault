"""Regression cases for separate clocks, tool identities, samples and verifier counts."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from check_bakeoff import CONTROLS, validate


class LedgerTests(unittest.TestCase):
    def setUp(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "onetake-bilibili.json"
        self.record = json.loads(example.read_text(encoding="utf-8"))

    def test_reported_example(self):
        errors, report = validate(self.record)
        self.assertFalse(errors)
        self.assertEqual(report["scope"], "observations_only")
        sample = report["runs"][0]
        self.assertEqual(sample["tool_metric"]["value"], 1)
        self.assertEqual(sample["verifier_result"]["passed"], 8)
        self.assertEqual(sample["reviewed_boundaries"], 1)

    def rerun(self):
        doc = self.record
        doc["mode"] = "rerun"
        doc["controls"] = dict.fromkeys(CONTROLS, "same")
        doc["control_evidence"] = {key: "lab.log / " + key for key in CONTROLS}
        for i, run in enumerate(doc["runs"]):
            run["elapsed"].update(basis="measured", phase="first_acceptable", qualifier="exact")
            run.update(reel=f"sample-{i}.mp4", duration_s=133.55)
        return doc

    def test_distinct_measured_rerun(self):
        errors, report = validate(self.rerun())
        self.assertFalse(errors)
        self.assertEqual(report["scope"], "controlled_trials")

    def test_mixed_phases(self):
        doc = self.rerun()
        doc["runs"][1]["elapsed"]["phase"] = "render_only"
        errors, report = validate(doc)
        self.assertFalse(errors)
        self.assertIn("timing phase differs or is unspecified", report["scope_limits"])

    def test_placeholder_run_with_same_tool(self):
        doc = self.rerun()
        doc["runs"] = [{"tool": "No data", "run_id": f"run-{i}", "handoffs": []} for i in range(2)]
        errors, report = validate(doc)
        self.assertFalse(errors)
        self.assertEqual(report["scope"], "observations_only")
        self.assertIn("fewer than two distinct tools", report["scope_limits"])
        self.assertIn("missing exact measured timings or output references", report["scope_limits"])

    def test_first_acceptable_requires_an_accepted_outcome_if_attempts_are_logged(self):
        doc = self.rerun()
        doc["runs"][0]["attempts"] = [
            {"kind": "rebuild", "seconds": 12, "outcome": "failed", "locator": "run log"}
        ]
        errors, report = validate(doc)
        self.assertTrue(any("contradicts" in error for error in errors))
        self.assertEqual(report["scope"], "observations_only")

    def test_attempt_duration_unknown(self):
        self.record["runs"][0]["attempts"] = [
            {"kind": "rebuild", "seconds": None, "outcome": "failed", "locator": "author report"}
        ]
        errors, _ = validate(self.record)
        self.assertFalse(errors)

    def test_duplicate_boundary(self):
        handoffs = self.record["runs"][0]["handoffs"]
        handoffs.append(deepcopy(handoffs[0]))
        errors, report = validate(self.record)
        self.assertTrue(any("duplicate boundary" in error for error in errors))
        self.assertEqual(report["runs"][0]["reviewed_boundaries"], 1)

    def test_sample_at_eof(self):
        self.record["runs"][0]["handoffs"][0]["samples"][-1] = self.record["source_duration_s"]
        errors, _ = validate(self.record)
        self.assertTrue(any("reel EOF" in error for error in errors))

    def test_local_reel_duration(self):
        self.record["runs"][0].update(reel="different.mp4", duration_s=40)
        errors, _ = validate(self.record)
        self.assertTrue(any("reel EOF" in error for error in errors))

    def test_metric_counts_must_have_own_scope(self):
        self.record["runs"][0]["tool_metric"]["passed"] = 8
        errors, _ = validate(self.record)
        self.assertTrue(any("use verifier_result" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
