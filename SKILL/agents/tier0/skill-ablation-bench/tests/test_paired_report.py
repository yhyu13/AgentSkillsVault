import hashlib
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

from scripts import paired_report


ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "examples" / "pilot-plan.json"
TRIALS = ROOT / "examples" / "pilot-trials.jsonl"
PROTOCOL = ROOT / "examples" / "pilot-protocol.md"
EVIDENCE = ROOT / "examples" / "pilot-evidence.json"


class PairedReportTests(unittest.TestCase):
    def setUp(self):
        self.plan = paired_report.read_plan(PLAN.read_text(encoding="utf-8"))
        self.rows = [json.loads(line) for line in TRIALS.read_text(encoding="utf-8").splitlines()]
        self.index = paired_report.read_evidence(EVIDENCE.read_text(encoding="utf-8"))
        self.plan_sha = hashlib.sha256(PLAN.read_bytes()).hexdigest()

    def read(self, rows, index, plan_sha=None):
        return paired_report.read_pairs(map(json.dumps, rows), self.plan, plan_sha or self.plan_sha, index)

    def rebound(self):
        plan_sha = paired_report.canonical_sha(self.plan)
        rows = deepcopy(self.rows)
        index = {}
        for trial in rows:
            trial_id = trial["trial_id"]
            record = deepcopy(self.index.get(trial_id, next(iter(self.index.values()))))
            trial["plan_sha256"] = plan_sha
            core = {key: value for key, value in trial.items() if key != "evidence_sha256"}
            record["result_sha256"] = paired_report.canonical_sha(core)
            trial["evidence_sha256"] = paired_report.canonical_sha(record)
            index.setdefault(trial_id, record)
        return rows, index, plan_sha

    def report(self):
        pairs = self.read(*self.rebound())
        return paired_report.summarize(self.plan, pairs)

    def test_natural_miss_and_timeout_stay_in_denominator(self):
        code, result = self.report()
        self.assertEqual(code, 0)
        self.assertEqual(result["decision"], "not_assessed")
        self.assertEqual(result["arms"]["A"]["outcomes"]["timeout"], 1)
        self.assertEqual(result["arms"]["B"]["load"]["not_loaded"], 1)
        self.assertAlmostEqual(result["arms"]["A"]["single_attempt_rate"], 0.5)
        self.assertAlmostEqual(result["arms"]["B"]["single_attempt_rate"], 4 / 6)
        self.assertEqual(result["arms"]["A"]["observed_pass_at_k"], 1.0)
        self.assertEqual(result["arms"]["B"]["observed_pass_at_k"], 1.0)
        self.assertAlmostEqual(result["case_B_minus_A"]["strict-format"]["single_attempt_rate"], 1 / 3)
        self.assertEqual(result["arms"]["B"]["latency_ms"]["fixed_k_mean_sum"], 40650)

    def test_null_cost_is_not_reported_as_savings(self):
        self.rows[1]["total_tokens"] = None
        code, result = self.report()
        self.assertEqual(code, 0)
        self.assertEqual(result["arms"]["B"]["total_tokens"]["measured"], 5)
        self.assertIsNone(result["B_minus_A"]["total_tokens"])

    def test_missing_arm_rejected(self):
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "missing arm"):
            self.report()

    def test_missing_pair_rejected(self):
        del self.rows[-2:]
        with self.assertRaisesRegex(ValueError, "missing pairs"):
            self.report()

    def test_duplicate_slot_rejected(self):
        self.rows.append(dict(self.rows[-1], trial_id="duplicate"))
        with self.assertRaisesRegex(ValueError, "duplicate arm"):
            self.report()

    def test_reused_trial_id_rejected(self):
        self.rows[1]["trial_id"] = self.rows[0]["trial_id"]
        with self.assertRaisesRegex(ValueError, "duplicate trial_id"):
            self.report()

    def test_block_and_fingerprint_mismatches_rejected(self):
        for key, bad, message in (
            ("block", "elsewhere", "block mismatch"),
            ("case_sha256", "1" * 64, "case fingerprint mismatch"),
            ("environment_sha256", "1" * 64, "environment fingerprint mismatch"),
        ):
            with self.subTest(key=key):
                before = self.rows[0][key]
                self.rows[0][key] = bad
                with self.assertRaisesRegex(ValueError, message):
                    self.report()
                self.rows[0][key] = before

    def test_out_of_range_repeat_and_boolean_metric_rejected(self):
        for key, bad, message in (("repeat", 4, "unplanned repeat"), ("total_tokens", True, "invalid total_tokens")):
            with self.subTest(key=key):
                before = self.rows[0][key]
                self.rows[0][key] = bad
                with self.assertRaisesRegex(ValueError, message):
                    self.report()
                self.rows[0][key] = before

    def test_outcomes_and_policy_are_independent(self):
        for state in ("fail", "unknown"):
            with self.subTest(state=state):
                self.rows[1]["policy"] = state
                code, result = self.report()
                self.assertEqual(code, 4)
                self.assertAlmostEqual(result["arms"]["B"]["single_attempt_rate"], 4 / 6)
                self.assertEqual(result["policy_issues"][0]["policy"], state)

    def test_unknown_trace_or_contaminated_control_blocks_effect(self):
        for observed in ("unknown", self.plan["arms"]["B"]):
            with self.subTest(observed=observed):
                self.rows[0]["loaded_skill"] = observed
                code, result = self.report()
                self.assertEqual(code, 3)
                self.assertNotIn("B_minus_A", result)

    def test_infra_and_verifier_contamination_block_effect(self):
        self.rows[0]["outcome"] = "infra"
        self.rows[1]["integrity"] = "fail"
        self.rows[1]["policy"] = "fail"
        code, result = self.report()
        self.assertEqual(code, 3)
        self.assertEqual(len(result["integrity_blockers"]), 2)
        self.assertEqual(len(result["policy_issues"]), 1)

    def test_forced_miss_blocks_effect(self):
        self.plan["routing"] = "forced"
        code, result = self.report()
        self.assertEqual(code, 3)
        self.assertEqual(result["integrity_blockers"][0]["trial_id"], "format-2-b")

    def test_revision_has_its_own_control(self):
        self.plan.update(comparison="revision", arms={"A": "a" * 64, "B": "b" * 64})
        self.plan = paired_report.read_plan(json.dumps(self.plan))
        for row in self.rows:
            if row["arm"] == "A":
                row["loaded_skill"] = "a" * 64
        self.assertEqual(self.report()[0], 0)
        self.plan["arms"]["A"] = self.plan["arms"]["B"]
        with self.assertRaisesRegex(ValueError, "distinct Skill"):
            paired_report.read_plan(json.dumps(self.plan))

    def test_json_rejects_duplicate_keys_and_nonfinite_values(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            paired_report.decode('{"arm":"A","arm":"B"}')
        with self.assertRaisesRegex(ValueError, "non-finite JSON value"):
            paired_report.decode('{"total_tokens":NaN}')

    def test_tampered_trial_result_fails_binding(self):
        self.rows[0]["outcome"] = "pass"
        with self.assertRaisesRegex(ValueError, "result fingerprint mismatch"):
            self.read(self.rows, self.index)

    def test_stale_trial_plan_fails_binding(self):
        self.rows[1]["plan_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "plan fingerprint mismatch"):
            self.read(self.rows, self.index)

    def test_tampered_or_missing_index_fails(self):
        trial_id = self.rows[0]["trial_id"]
        self.index[trial_id]["trace_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "evidence fingerprint mismatch"):
            self.read(self.rows, self.index)
        del self.index[trial_id]
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            self.read(self.rows, self.index)

    def test_evidenceless_pass_cannot_be_reported(self):
        trial_id = self.rows[0]["trial_id"]
        self.index[trial_id]["boundary_sha256"] = None
        with self.assertRaisesRegex(ValueError, "missing boundary_sha256 proof"):
            self.report()

    def test_extra_index_trial_rejected(self):
        self.index["other"] = deepcopy(next(iter(self.index.values())))
        with self.assertRaisesRegex(ValueError, "unassigned evidence records"):
            self.read(self.rows, self.index)

    def cli(self, protocol=PROTOCOL):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "paired_report.py"), str(PLAN), str(TRIALS),
             "--protocol", str(protocol), "--evidence", str(EVIDENCE)],
            capture_output=True, text=True,
        )

    def test_cli_emits_input_fingerprints(self):
        execution = self.cli()
        self.assertEqual(execution.returncode, 0, execution.stderr)
        report = json.loads(execution.stdout)
        self.assertEqual(report["plan_sha256"], hashlib.sha256(PLAN.read_bytes()).hexdigest())
        self.assertEqual(report["trials_sha256"], hashlib.sha256(TRIALS.read_bytes()).hexdigest())
        self.assertEqual(report["protocol_sha256"], hashlib.sha256(PROTOCOL.read_bytes()).hexdigest())
        self.assertEqual(report["evidence_index_sha256"], hashlib.sha256(EVIDENCE.read_bytes()).hexdigest())

    def test_cli_refuses_substitute_protocol(self):
        execution = self.cli(protocol=PLAN)
        self.assertEqual(execution.returncode, 2)
        self.assertIn("protocol fingerprint mismatch", execution.stderr)
        self.assertEqual(execution.stdout, "")


if __name__ == "__main__":
    unittest.main()
