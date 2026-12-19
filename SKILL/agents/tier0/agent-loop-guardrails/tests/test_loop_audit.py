# -*- coding: utf-8 -*-
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, SCRIPTS)
import loop_audit  # noqa: E402


class TestAudit(unittest.TestCase):
    def test_default_spec_passes(self):
        rep = loop_audit.audit(loop_audit.default_spec())
        self.assertEqual(rep["verdict"], "PASS")
        self.assertEqual(rep["score"], 10.0)
        self.assertEqual(rep["failed_critical"], [])

    def test_missing_stage_is_critical(self):
        spec = loop_audit.default_spec()
        spec["stages"] = ["identify", "write", "resolve", "iterate"]
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("stages_complete", rep["failed_critical"])

    def test_missing_guardrail_fails(self):
        spec = loop_audit.default_spec()
        spec["guardrails"]["llm_judge"] = False
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertLess(rep["score"], 9.0)
        g = [c for c in rep["checks"] if c["id"] == "guardrails_present"][0]
        self.assertFalse(g["ok"])
        self.assertIn("llm_judge", g["detail"])

    def test_wrong_size_sign_fails_scoring(self):
        spec = loop_audit.default_spec()
        spec["scoring"]["size"]["weight"] = 0.3
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("scoring_signals", rep["failed_critical"])

    def test_missing_cooldown_filter_fails(self):
        spec = loop_audit.default_spec()
        spec["filters"]["cooldown_days"] = 0
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("filters_defined", rep["failed_critical"])

    def test_state_store_requires_cooldown_track(self):
        spec = loop_audit.default_spec()
        spec["state_store"]["tracks"] = ["prs"]
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("state_store_defined", rep["failed_critical"])

    def test_lifecycle_gap_is_critical(self):
        spec = loop_audit.default_spec()
        spec["lifecycle"]["rules"] = [r for r in spec["lifecycle"]["rules"] if r["action"] != "apply_pre_commit"]
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("lifecycle_coverage", rep["failed_critical"])


class TestDecide(unittest.TestCase):
    def setUp(self):
        self.spec = loop_audit.default_spec()

    def action(self, state):
        out = loop_audit.decide(self.spec, state)
        return out["action"] if out else None

    def test_merge_conflict_closes_without_cooldown(self):
        out = loop_audit.decide(self.spec, {"merge_conflict": True, "age_days": 30})
        self.assertEqual(out["action"], "close")
        self.assertNotIn("cooldown_days", out)

    def test_stale_closes_with_cooldown(self):
        out = loop_audit.decide(self.spec, {"age_days": 15})
        self.assertEqual(out["action"], "close")
        self.assertEqual(out["cooldown_days"], 30)

    def test_ci_pending_skips(self):
        self.assertEqual(self.action({"ci": "pending"}), "skip")

    def test_green_no_reviewer_assigns_and_automerges(self):
        out = loop_audit.decide(self.spec, {"ci": "green", "reviewer": None})
        self.assertEqual(out["action"], "assign_reviewer")
        self.assertTrue(out["auto_merge"])

    def test_green_with_reviewer_skips(self):
        self.assertEqual(self.action({"ci": "green", "reviewer": "alice"}), "skip")

    def test_red_under_limit_fixes_ci(self):
        self.assertEqual(self.action({"ci": "red", "retries": 4}), "fix_ci")

    def test_red_at_limit_closes_with_cooldown(self):
        out = loop_audit.decide(self.spec, {"ci": "red", "retries": 5})
        self.assertEqual(out["action"], "close")
        self.assertEqual(out["cooldown_days"], 30)

    def test_pre_commit_failure_applies_pre_commit(self):
        out = loop_audit.decide(self.spec, {"ci": "green", "reviewer": "alice", "pre_commit": "failed"})
        self.assertEqual(out["action"], "apply_pre_commit")

    def test_rejected_sets_cooldown(self):
        out = loop_audit.decide(self.spec, {"ci": "green", "reviewer": "alice", "reviewer_decision": "rejected"})
        self.assertEqual(out["action"], "cooldown")
        self.assertEqual(out["cooldown_days"], 30)

    def test_no_rule_returns_none(self):
        spec = loop_audit.default_spec()
        spec["lifecycle"]["rules"] = [{"when": {"ci": "green"}, "action": "skip"}]
        self.assertIsNone(loop_audit.decide(spec, {"ci": "red"}))


class TestRank(unittest.TestCase):
    def setUp(self):
        self.spec = loop_audit.default_spec()

    def test_score_formula(self):
        cand = {"path": "A.swift", "file_type": "ViewModel", "uncovered_lines": 100, "size": 200, "module": "Feature"}
        sc = loop_audit.score_candidate(self.spec, cand)
        self.assertEqual(sc["file_type"], 2.5)
        self.assertEqual(sc["coverage_gap"], 50.0)
        self.assertEqual(sc["size"], -60.0)
        self.assertEqual(sc["module_priority"], 0.5)
        self.assertEqual(sc["total"], -7.0)

    def test_filters_and_deterministic_tie_break(self):
        cands = [
            {"path": "b.swift", "file_type": "ViewModel", "uncovered_lines": 10, "size": 10, "module": "Feature"},
            {"path": "a.swift", "file_type": "ViewModel", "uncovered_lines": 10, "size": 10, "module": "Feature"},
            {"path": "c.swift", "file_type": "ViewModel", "uncovered_lines": 10, "size": 10, "module": "Feature", "has_open_pr": True},
            {"path": "d.swift", "file_type": "ViewModel", "uncovered_lines": 10, "size": 10, "module": "Feature", "has_test_file": True},
            {"path": "e.swift", "file_type": "ViewModel", "uncovered_lines": 10, "size": 10, "module": "Feature", "cooldown_until": "2026-12-20"},
            {"path": "f.swift", "file_type": "ViewModel", "uncovered_lines": 10, "size": 10, "module": "Feature", "cooldown_until": "2026-12-01"},
        ]
        out = loop_audit.rank(self.spec, cands, today="2026-12-17")
        paths = [x["path"] for x in out["selected"]]
        self.assertEqual(paths, ["a.swift", "b.swift", "f.swift"])
        reasons = {s["path"]: s["reasons"] for s in out["skipped"]}
        self.assertEqual(reasons["c.swift"], ["open_pr"])
        self.assertEqual(reasons["d.swift"], ["existing_test"])
        self.assertEqual(reasons["e.swift"], ["cooldown"])

    def test_top_n_and_deferred(self):
        spec = loop_audit.default_spec()
        spec["filters"]["top_n"] = 2
        cands = [{"path": "f%d.swift" % i, "file_type": "Repository", "uncovered_lines": 100 - i, "size": 50, "module": "Feature"} for i in range(4)]
        out = loop_audit.rank(spec, cands, today="2026-12-17")
        self.assertEqual(len(out["selected"]), 2)
        self.assertEqual(len(out["deferred"]), 2)
        self.assertEqual(out["selected"][0]["path"], "f0.swift")

    def test_bad_cooldown_date_skipped(self):
        cands = [{"path": "x.swift", "file_type": "ViewModel", "uncovered_lines": 5, "size": 10, "module": "Feature", "cooldown_until": "not-a-date"}]
        out = loop_audit.rank(self.spec, cands, today="2026-12-17")
        self.assertEqual(out["skipped"][0]["reasons"], ["bad_cooldown_date"])


class TestCLI(unittest.TestCase):
    def test_audit_cli_exit_codes(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        with tempfile.TemporaryDirectory() as d:
            good = os.path.join(d, "good.json")
            bad = os.path.join(d, "bad.json")
            spec = loop_audit.default_spec()
            with open(good, "w", encoding="utf-8") as f:
                json.dump(spec, f)
            spec["stages"] = ["identify"]
            with open(bad, "w", encoding="utf-8") as f:
                json.dump(spec, f)
            r1 = subprocess.run([sys.executable, "-X", "utf8", script, "audit", good], capture_output=True, text=True, encoding="utf-8")
            r2 = subprocess.run([sys.executable, "-X", "utf8", script, "audit", bad], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r1.returncode, 0)
            self.assertEqual(r2.returncode, 1)

    def test_template_roundtrip(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        r = subprocess.run([sys.executable, "-X", "utf8", script, "template"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0)
        data = json.loads(r.stdout)
        self.assertEqual(data["stages"], loop_audit.REQUIRED_STAGES)



    def test_reviewer_sentinel_case_insensitive(self):
        spec = loop_audit.default_spec()
        out = loop_audit.decide(spec, {"ci": "green", "reviewer": "NONE"})
        self.assertEqual(out["action"], "assign_reviewer")
        out2 = loop_audit.decide(spec, {"ci": "green", "reviewer": " Unassigned "})
        self.assertEqual(out2["action"], "assign_reviewer")

    def test_malformed_weight_raises_input_error(self):
        spec = loop_audit.default_spec()
        spec["scoring"]["file_type"]["weight"] = "abc"
        with self.assertRaises(loop_audit.InputError):
            loop_audit.audit(spec)

    def test_cli_malformed_weight_exit_2(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.json")
            spec = loop_audit.default_spec()
            spec["scoring"]["file_type"]["weight"] = "abc"
            with open(p, "w", encoding="utf-8") as f:
                json.dump(spec, f)
            r = subprocess.run([sys.executable, "-X", "utf8", script, "audit", p], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)

    def test_cli_bad_json_exit_2(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.json")
            with open(p, "w", encoding="utf-8") as f:
                f.write("{not json")
            r = subprocess.run([sys.executable, "-X", "utf8", script, "audit", p], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)

    def test_bad_today_exit_2(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        with tempfile.TemporaryDirectory() as d:
            spec_p = os.path.join(d, "spec.json")
            cand_p = os.path.join(d, "c.json")
            with open(spec_p, "w", encoding="utf-8") as f:
                json.dump(loop_audit.default_spec(), f)
            with open(cand_p, "w", encoding="utf-8") as f:
                json.dump([], f)
            r = subprocess.run([sys.executable, "-X", "utf8", script, "rank", spec_p, cand_p, "--today", "nope"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)


    def test_malformed_nested_objects_raise_input_error(self):
        for mutate in (
            lambda sp: sp.__setitem__("trigger", "x"),
            lambda sp: sp["scoring"].__setitem__("file_type", "x"),
            lambda sp: sp.__setitem__("filters", "x"),
            lambda sp: sp["scoring"].__setitem__("module_priority", {"weight": 0.5, "priorities": "x"}),
        ):
            spec = loop_audit.default_spec()
            mutate(spec)
            with self.assertRaises(loop_audit.InputError):
                loop_audit.audit(spec)

    def test_merge_conflict_string_false_is_not_true(self):
        spec = loop_audit.default_spec()
        out = loop_audit.decide(spec, {"ci": "green", "reviewer": "none", "merge_conflict": "false"})
        self.assertEqual(out["action"], "assign_reviewer")
        out2 = loop_audit.decide(spec, {"ci": "green", "reviewer": "none", "merge_conflict": "true"})
        self.assertEqual(out2["action"], "close")

    def test_malformed_nested_cli_exit_2(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.json")
            spec = loop_audit.default_spec()
            spec["trigger"] = "x"
            with open(p, "w", encoding="utf-8") as f:
                json.dump(spec, f)
            r = subprocess.run([sys.executable, "-X", "utf8", script, "audit", p], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)


    def test_side_effect_checks_in_audit(self):
        spec = loop_audit.default_spec()
        for rule in spec["lifecycle"]["rules"]:
            if rule.get("when", {}).get("reviewer_decision") == "rejected":
                rule["cooldown"] = False
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        g = [c for c in rep["checks"] if c["id"] == "lifecycle_coverage"][0]
        self.assertIn("reviewer_rejected", g["detail"])

        spec2 = loop_audit.default_spec()
        for rule in spec2["lifecycle"]["rules"]:
            if rule.get("when", {}).get("merge_conflict") is True:
                rule["cooldown"] = True
        rep2 = loop_audit.audit(spec2)
        self.assertEqual(rep2["verdict"], "FAIL")

        spec3 = loop_audit.default_spec()
        for rule in spec3["lifecycle"]["rules"]:
            if rule.get("action") == "assign_reviewer":
                rule["auto_merge"] = False
        rep3 = loop_audit.audit(spec3)
        self.assertEqual(rep3["verdict"], "FAIL")

    def test_stale_gt_boundary(self):
        spec = loop_audit.default_spec()
        self.assertIsNone(loop_audit.decide(spec, {"age_days": 14, "ci": "pending"}).get("cooldown_days"))
        out = loop_audit.decide(spec, {"age_days": 15})
        self.assertEqual(out["action"], "close")
        self.assertEqual(out["cooldown_days"], 30)


    def test_malformed_boolean_side_effects_rejected(self):
        spec = loop_audit.default_spec()
        for rule in spec["lifecycle"]["rules"]:
            if rule.get("action") == "assign_reviewer":
                rule["auto_merge"] = "false"
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec, {"ci": "green", "reviewer": "none"})
        spec2 = loop_audit.default_spec()
        for rule in spec2["lifecycle"]["rules"]:
            if rule.get("action") == "close":
                rule["cooldown"] = "false"
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec2, {"merge_conflict": True})

    def test_string_false_guardrail_rejected(self):
        spec = loop_audit.default_spec()
        spec["guardrails"]["llm_judge"] = "false"
        with self.assertRaises(loop_audit.InputError):
            loop_audit.audit(spec)


    def test_extra_and_duplicate_stages_fail(self):
        spec = loop_audit.default_spec()
        spec["stages"] = ["identify", "write", "verify", "resolve", "iterate", "deploy"]
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("stages_complete", rep["failed_critical"])
        spec2 = loop_audit.default_spec()
        spec2["stages"] = ["identify", "write", "verify", "resolve", "iterate", "iterate"]
        rep2 = loop_audit.audit(spec2)
        self.assertEqual(rep2["verdict"], "FAIL")
        self.assertIn("stages_complete", rep2["failed_critical"])


    def test_reviewer_explicit_identifier_rule(self):
        spec = loop_audit.default_spec()
        spec["lifecycle"]["rules"].insert(0, {"when": {"reviewer": "alice"}, "action": "close"})
        self.assertEqual(loop_audit.decide(spec, {"ci": "green", "reviewer": "Alice"})["action"], "close")
        self.assertEqual(loop_audit.decide(spec, {"ci": "green", "reviewer": "bob"})["action"], "skip")
        self.assertEqual(loop_audit.decide(spec, {"ci": "green", "reviewer": None})["action"], "assign_reviewer")


    def test_non_integral_top_n_and_cooldown_rejected(self):
        spec = loop_audit.default_spec()
        spec["filters"]["top_n"] = 2.5
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec, [], today="2026-12-17")
        spec2 = loop_audit.default_spec()
        spec2["filters"]["cooldown_days"] = 30.5
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec2, [], today="2026-12-17")


    def test_rule_missing_when_or_action_rejected(self):
        spec = loop_audit.default_spec()
        spec["lifecycle"]["rules"] = [{"action": "close"}]
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec, {"ci": "green"})
        spec2 = loop_audit.default_spec()
        spec2["lifecycle"]["rules"] = [{"when": {"ci": "green"}}]
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec2, {"ci": "green"})
        spec3 = loop_audit.default_spec()
        spec3["lifecycle"]["rules"] = [{"when": {"ci": "green"}, "action": "explode"}]
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec3, {"ci": "green"})

    def test_unmatched_rule_malformed_fields_rejected(self):
        spec = loop_audit.default_spec()
        spec["lifecycle"]["rules"].append({"when": {"ci": "never"}, "action": "skip", "cooldown": "false"})
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec, {"ci": "green", "reviewer": "none"})

    def test_malformed_candidate_fields_rejected(self):
        spec = loop_audit.default_spec()
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec, [{"path": "a.swift", "module": []}], today="2026-12-17")
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec, [{"path": None}, {"path": "A"}], today="2026-12-17")
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec, [{"path": "a.swift", "file_type": []}], today="2026-12-17")
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec, [{"path": "a.swift", "cooldown_until": 123}], today="2026-12-17")

    def test_fractional_cooldown_rejected_everywhere(self):
        spec = loop_audit.default_spec()
        spec["filters"]["cooldown_days"] = 0.5
        with self.assertRaises(loop_audit.InputError):
            loop_audit.audit(spec)
        spec2 = loop_audit.default_spec()
        spec2["filters"]["cooldown_days"] = 0.5
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec2, [], today="2026-12-17")
        spec3 = loop_audit.default_spec()
        spec3["filters"]["cooldown_days"] = 0.5
        spec3["guardrails"]["cooldown_days"] = 0.5
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec3, {"age_days": 20})

    def test_stale_days_and_max_retries_mismatch_fail(self):
        spec = loop_audit.default_spec()
        spec["lifecycle"]["stale_days"] = 30
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        g = [c for c in rep["checks"] if c["id"] == "lifecycle_coverage"][0]
        self.assertIn("stale", g["detail"])
        spec2 = loop_audit.default_spec()
        spec2["lifecycle"]["max_retries"] = 7
        rep2 = loop_audit.audit(spec2)
        self.assertEqual(rep2["verdict"], "FAIL")

    def test_exclude_file_types_filter(self):
        spec = loop_audit.default_spec()
        cands = [{"path": "View.swift", "file_type": "View", "uncovered_lines": 300, "size": 400, "module": "Feature"},
                 {"path": "VM.swift", "file_type": "ViewModel", "uncovered_lines": 10, "size": 20, "module": "Feature"}]
        out = loop_audit.rank(spec, cands, today="2026-12-17")
        self.assertEqual([x["path"] for x in out["selected"]], ["VM.swift"])
        self.assertEqual(out["skipped"][0]["reasons"], ["excluded_file_type"])

    def test_trigger_safeguards_required(self):
        spec = loop_audit.default_spec()
        spec["trigger"]["draft_pr"] = False
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("trigger_defined", [c["id"] for c in rep["checks"] if not c["ok"]])
        spec2 = loop_audit.default_spec()
        spec2["trigger"]["pr_comment_links_source"] = False
        rep2 = loop_audit.audit(spec2)
        self.assertEqual(rep2["verdict"], "FAIL")


    def test_explicit_zero_cooldown_rejected_in_decide(self):
        spec = loop_audit.default_spec()
        spec["guardrails"]["cooldown_days"] = 0
        spec["filters"]["cooldown_days"] = 0
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec, {"age_days": 20})

    def test_template_missing_dir_exit_2(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "no-such-dir", "out.json")
            r = subprocess.run([sys.executable, "-X", "utf8", script, "template", bad], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)


    def test_zero_cooldown_rejected_in_rank_and_decide_non_cooldown_branch(self):
        spec = loop_audit.default_spec()
        spec["filters"]["cooldown_days"] = 0
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec, [], today="2026-12-17")
        spec2 = loop_audit.default_spec()
        spec2["filters"]["cooldown_days"] = 0
        spec2["guardrails"]["cooldown_days"] = 0
        with self.assertRaises(loop_audit.InputError):
            loop_audit.decide(spec2, {"ci": "pending"})

    def test_audit_validates_top_n_and_exclude_types(self):
        spec = loop_audit.default_spec()
        spec["filters"]["top_n"] = "abc"
        with self.assertRaises(loop_audit.InputError):
            loop_audit.audit(spec)
        spec2 = loop_audit.default_spec()
        spec2["filters"]["exclude_file_types"] = 123
        with self.assertRaises(loop_audit.InputError):
            loop_audit.audit(spec2)

    def test_rank_empty_candidates_validates_filter_bools(self):
        spec = loop_audit.default_spec()
        spec["filters"]["skip_open_pr"] = "false"
        with self.assertRaises(loop_audit.InputError):
            loop_audit.rank(spec, [], today="2026-12-17")

    def test_missing_exclude_types_defaults_to_view(self):
        spec = loop_audit.default_spec()
        del spec["filters"]["exclude_file_types"]
        cands = [{"path": "View.swift", "file_type": "View", "uncovered_lines": 300, "size": 400, "module": "Feature"}]
        out = loop_audit.rank(spec, cands, today="2026-12-17")
        self.assertEqual(out["selected"], [])
        self.assertEqual(out["skipped"][0]["reasons"], ["excluded_file_type"])

    def test_cooldown_consistency_between_filters_and_guardrails(self):
        spec = loop_audit.default_spec()
        spec["filters"]["cooldown_days"] = 1
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")

    def test_consistent_stale_days_and_retries_pass(self):
        spec = loop_audit.default_spec()
        spec["lifecycle"]["stale_days"] = 30
        spec["lifecycle"]["max_retries"] = 7
        spec["guardrails"]["max_retries"] = 7
        for rule in spec["lifecycle"]["rules"]:
            if rule.get("when", {}).get("age_days_gt") is not None:
                rule["when"]["age_days_gt"] = 30
            if rule.get("when", {}).get("retries_gte") is not None:
                rule["when"]["retries_gte"] = 7
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "PASS")

    def test_shipped_template_passes_audit(self):
        script = os.path.join(SCRIPTS, "loop_audit.py")
        tmpl = os.path.join(SCRIPTS, "..", "templates", "loop-spec.template.json")
        r = subprocess.run([sys.executable, "-X", "utf8", script, "audit", tmpl], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


    def test_max_retries_consistency_between_guardrails_and_lifecycle(self):
        spec = loop_audit.default_spec()
        spec["guardrails"]["max_retries"] = 99
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        g = [c for c in rep["checks"] if c["id"] == "guardrails_present"][0]
        self.assertIn("max_retries_mismatch", g["detail"])


    def test_wrong_stage_order_fails(self):
        spec = loop_audit.default_spec()
        spec["stages"] = ["identify", "verify", "write", "resolve", "iterate"]
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("stages_complete", rep["failed_critical"])


    def test_state_store_type_must_be_string(self):
        spec = loop_audit.default_spec()
        spec["state_store"]["type"] = {"kind": "s3"}
        rep = loop_audit.audit(spec)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("state_store_defined", rep["failed_critical"])

if __name__ == "__main__":
    unittest.main()
