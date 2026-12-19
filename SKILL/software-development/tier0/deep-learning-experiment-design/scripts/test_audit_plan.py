#!/usr/bin/env python3
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("audit_plan.py")
SPEC = importlib.util.spec_from_file_location("audit_plan", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
EXAMPLE = Path(__file__).parents[1] / "assets" / "experiment-plan.example.json"


class AuditPlanTest(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def errors(self):
        return MODULE.audit(self.plan)[0]

    def test_example_has_no_errors(self):
        errors, warnings = MODULE.audit(self.plan)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_train_test_overlap_is_blocked(self):
        self.plan["experiments"][0]["test_data"] = "train"
        self.assertTrue(any("must differ" in x or "role test" in x for x in self.errors()))

    def test_validation_as_test_is_blocked(self):
        self.plan["experiments"][0]["test_data"] = "validation"
        self.assertTrue(any("role test" in x or "validation split" in x for x in self.errors()))

    def test_baseline_different_test_is_blocked(self):
        self.plan["experiments"][1]["test_data"] = "heldout_eval"
        self.assertTrue(any("baseline uses a different test_data" in x for x in self.errors()))

    def test_baseline_metric_mismatch_is_blocked(self):
        self.plan["experiments"][1]["metric"] = "accuracy"
        self.assertTrue(any("baseline uses a different metric" in x for x in self.errors()))

    def test_baseline_seed_mismatch_is_blocked(self):
        self.plan["experiments"][1]["seeds"] = [1, 2, 3, 4, 5, 6, 7]
        self.assertTrue(any("baseline uses a different seed set" in x for x in self.errors()))

    def test_baseline_budget_mismatch_is_blocked(self):
        self.plan["experiments"][1]["budget"] = "4x"
        self.assertTrue(any("baseline uses a different training budget" in x for x in self.errors()))

    def test_efficiency_claim_requires_cost_metric(self):
        self.plan["experiments"][1]["cost_metric"] = "none"
        self.assertTrue(any("efficiency claim" in x for x in self.errors()))

    def test_obscure_efficiency_wording_is_caught(self):
        self.plan["protocol"]["claims"]["C1"] = "模型更小且训练成本更低"
        self.plan["experiments"][1]["cost_metric"] = "none"
        self.assertTrue(any("efficiency claim" in x for x in self.errors()))

    def test_integer_seeds_do_not_crash(self):
        self.plan["experiments"][0]["seeds"] = 3
        self.assertTrue(any("seeds must be" in x for x in self.errors()))

    def test_string_seeds_are_blocked(self):
        self.plan["experiments"][0]["seeds"] = "abc"
        self.assertTrue(any("seeds must be" in x for x in self.errors()))

    def test_duplicate_seeds_are_blocked(self):
        self.plan["experiments"][0]["seeds"] = [1, 1, 2, 3, 4, 5, 6]
        self.assertTrue(any("duplicate seeds" in x for x in self.errors()))

    def test_missing_baseline_reference_is_blocked(self):
        self.plan["experiments"][1]["baseline"] = "missing"
        self.assertTrue(any("does not reference" in x for x in self.errors()))

    def test_mixed_ablation_directions_are_blocked(self):
        extra = copy.deepcopy(self.plan["experiments"][2])
        extra["experiment_id"] = "ablate_A_cumulative"
        extra["ablation_direction"] = "cumulative"
        extra["change"] = ["add_module_A"]
        self.plan["experiments"].append(extra)
        self.assertTrue(any("ablations are mixed" in x for x in self.errors()))

    def test_ablation_freeze_uses_exact_factors(self):
        self.plan["experiments"][2]["frozen_factors"] = ["data_augmentation", "budget"]
        self.assertTrue(any("exact factors" in x for x in self.errors()))

    def test_generalization_target_information_is_blocked(self):
        self.plan["experiments"][5]["target_data_usage"] = "unlabeled"
        self.assertTrue(any("pure generalization" in x for x in self.errors()))

    def test_domain_adaptation_requires_usage(self):
        self.plan["experiments"][5]["type"] = "域适应实验"
        self.assertTrue(any("domain adaptation" in x for x in self.errors()))

    def test_domain_adaptation_with_recorded_usage_is_valid(self):
        for idx in (4, 5):
            self.plan["experiments"][idx]["type"] = "域适应实验"
            self.plan["experiments"][idx]["target_data_usage"] = "unlabeled"
            self.plan["experiments"][idx]["transfer_mode"] = "target_adaptation"
        errors, _ = MODULE.audit(self.plan)
        self.assertEqual(errors, [])

    def test_generalization_needs_pair(self):
        self.plan["experiments"] = [r for r in self.plan["experiments"] if r["experiment_id"] != "cross_domain_full"]
        self.assertTrue(any("lacks a baseline/changed pair" in x for x in self.errors()))

    def test_multi_factor_change_needs_joint_claim(self):
        self.plan["experiments"][1]["change"] = ["add_module_A", "add_loss_B"]
        self.assertTrue(any("joint claim" in x for x in self.errors()))

    def test_planned_result_must_be_not_run(self):
        self.plan["experiments"][0]["result"] = 0.91
        self.assertTrue(any("PLANNED must use" in x for x in self.errors()))

    def test_status_is_case_sensitive(self):
        self.plan["experiments"][0]["status"] = "planned"
        self.assertTrue(any("status must be uppercase" in x for x in self.errors()))

    def test_undefined_claim_is_blocked(self):
        self.plan["experiments"][0]["claim"] = "C99"
        self.assertTrue(any("not defined" in x for x in self.errors()))

    def test_full_paper_missing_type_is_warning(self):
        self.plan["experiments"] = [r for r in self.plan["experiments"] if r["type"] != "对比实验"]
        errors, warnings = MODULE.audit(self.plan)
        self.assertEqual(errors, [])
        self.assertTrue(any("does not cover" in x for x in warnings))

    def test_cli_malformed_json_returns_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{", encoding="utf-8")
            got = subprocess.run([sys.executable, str(SCRIPT), str(bad)], capture_output=True, text=True)
            self.assertEqual(got.returncode, 2)
            self.assertIn("INPUT ERROR", got.stdout)

    def test_protocol_train_equals_test_is_blocked(self):
        self.plan["protocol"]["test_split"] = "train"
        self.assertTrue(any("must point to a test split" in x for x in self.errors()))

    def test_normal_train_test_names_are_not_false_positive(self):
        self.plan["protocol"]["scope"] = "single_claim"
        self.plan["protocol"]["claims"] = {"C0": self.plan["protocol"]["claims"]["C0"]}
        self.plan["protocol"]["efficiency_claims"] = []
        self.plan["protocol"]["train_split"] = "imagenet_train"
        self.plan["protocol"]["test_split"] = "imagenet_test"
        self.plan["protocol"]["split_registry"]["imagenet_train"] = {"role": "train", "domain": "source"}
        self.plan["protocol"]["split_registry"]["imagenet_test"] = {"role": "test", "domain": "source"}
        base = copy.deepcopy(self.plan["experiments"][0])
        base["train_data"] = "imagenet_train"
        base["test_data"] = "imagenet_test"
        self.plan["experiments"] = [base]
        errors, _ = MODULE.audit(self.plan)
        self.assertEqual(errors, [])

    def test_cross_row_test_used_as_train_is_blocked(self):
        self.plan["experiments"][2]["train_data"] = "heldout_eval"
        self.assertTrue(any("used as train_data" in x for x in self.errors()))

    def test_external_result_needs_evidence_pointer(self):
        row = copy.deepcopy(self.plan["experiments"][3])
        row["experiment_id"] = "external_result"
        row["source_protocol"] = "external"
        row["comparability"] = "different_protocol"
        row["seeds"] = "not_reported"
        row["budget"] = "as_reported"
        row["result"] = 0.88
        row["status"] = "COMPLETED"
        row["evidence_ref"] = "https://doi.org/10.1000/example"
        del row["evidence_ref"]
        self.plan["experiments"].append(row)
        self.assertTrue(any("evidence_ref" in x for x in self.errors()))

    def test_permutation_with_too_few_seeds_is_blocked(self):
        self.plan["protocol"]["decision_rule"] = "paired_permutation_holm"
        self.plan["protocol"]["seeds"] = [1, 2, 3, 4, 5, 6, 7]
        for row in self.plan["experiments"]:
            if row["source_protocol"] == "reproduced":
                row["seeds"] = [1, 2, 3, 4, 5, 6, 7]
                row["decision_rule"] = "paired_permutation_holm"
        self.assertTrue(any("minimum p" in x for x in self.errors()))

    def test_evaluation_variance_enum(self):
        self.plan["protocol"]["evaluation_variance_control"] = "x"
        self.assertTrue(any("evaluation_variance_control" in x for x in self.errors()))

    def test_claim_text_must_be_falsifiable(self):
        self.plan["protocol"]["claims"]["C0"] = "好"
        self.assertTrue(any("too short" in x for x in self.errors()))

    def test_baseline_self_reference_is_blocked(self):
        self.plan["experiments"][0]["baseline"] = "base"
        self.assertTrue(any("cannot reference itself" in x for x in self.errors()))

    def test_baseline_cycle_is_blocked(self):
        self.plan["experiments"][1]["baseline"] = "ablate_A"
        self.assertTrue(any("contains a cycle" in x for x in self.errors()))

    def test_cumulative_cannot_reference_leave_one_out(self):
        extra = copy.deepcopy(self.plan["experiments"][2])
        extra["experiment_id"] = "ablate_A_forward"
        extra["ablation_direction"] = "cumulative"
        extra["change"] = ["add_module_A"]
        extra["baseline"] = "ablate_A"
        self.plan["experiments"].append(extra)
        self.assertTrue(any("cumulative cannot use" in x for x in self.errors()))

    def test_orphan_claim_warns(self):
        self.plan["protocol"]["claims"]["C9"] = "没有任何实验行支撑的可证伪主张"
        _, warnings = MODULE.audit(self.plan)
        self.assertTrue(any("claim C9 has no experiment row" in x for x in warnings))

    def test_excluded_baseline_is_blocked(self):
        base = self.plan["experiments"][0]
        base["status"] = "EXCLUDED"
        base["result"] = "failed_gate"
        base["exclusion_reason"] = "corrupt checkpoint"
        base["evidence_ref"] = "logs/base-exclusion.txt"
        self.assertTrue(any("baseline chain contains an EXCLUDED experiment" in x for x in self.errors()))



    def test_efficiency_claims_declaration_is_required(self):
        del self.plan["protocol"]["efficiency_claims"]
        self.plan["experiments"][1]["cost_metric"] = "none"
        self.assertTrue(any("efficiency_claims must be present" in x for x in self.errors()))

    def test_external_baseline_metric_is_unconditional(self):
        row = copy.deepcopy(self.plan["experiments"][3])
        row["experiment_id"] = "external_metric"
        row["source_protocol"] = "external"
        row["comparability"] = "different_protocol"
        row["seeds"] = "not_reported"
        row["budget"] = "as_reported"
        row["metric"] = "accuracy"
        row["result"] = 0.8
        row["status"] = "COMPLETED"
        row["evidence_ref"] = "https://doi.org/10.1000/example"
        self.plan["experiments"].append(row)
        self.assertTrue(any("baseline uses a different metric" in x for x in self.errors()))

    def test_pure_generalization_cannot_train_on_target(self):
        self.plan["protocol"]["split_registry"]["target_fit"] = {"role": "train", "domain": "target"}
        self.plan["experiments"][5]["train_data"] = "target_fit"
        self.assertTrue(any("cannot train on target-bearing" in x for x in self.errors()))

    def test_uda_source_baseline_and_adapted_model_pair_by_target(self):
        base = self.plan["experiments"][4]
        adapted = self.plan["experiments"][5]
        adapted["type"] = "域适应实验"
        adapted["transfer_mode"] = "target_adaptation"
        adapted["target_data_usage"] = "unlabeled"
        adapted["baseline"] = base["experiment_id"]
        errors, _ = MODULE.audit(self.plan)
        self.assertEqual(errors, [])

    def test_control_characters_are_absent_from_script(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertFalse(any(ord(ch) < 9 for ch in text))
        self.assertNotIn("\x08", text)

    def test_placeholder_evidence_is_blocked(self):
        row = copy.deepcopy(self.plan["experiments"][3])
        row["experiment_id"] = "placeholder_evidence"
        row["source_protocol"] = "external"
        row["comparability"] = "different_protocol"
        row["seeds"] = "not_reported"
        row["budget"] = "as_reported"
        row["result"] = 0.8
        row["status"] = "COMPLETED"
        row["evidence_ref"] = "TODO"
        self.plan["experiments"].append(row)
        self.assertTrue(any("concrete evidence_ref" in x for x in self.errors()))


    def test_split_domain_is_required_and_normalized(self):
        del self.plan["protocol"]["split_registry"]["train"]["domain"]
        self.assertTrue(any("domain must be" in x for x in self.errors()))
        self.plan["protocol"]["split_registry"]["train"]["domain"] = "SOURCE"
        errors, _ = MODULE.audit(self.plan)
        self.assertEqual(errors, [])

    def test_frozen_generalization_requires_domain_change(self):
        self.plan["protocol"]["split_registry"]["target_test_unseen"]["domain"] = "source"
        self.assertTrue(any("does not change the environment" in x for x in self.errors()))


    def test_improvement_cannot_be_external(self):
        self.plan["experiments"][1]["source_protocol"] = "external"
        self.plan["experiments"][1]["comparability"] = "different_protocol"
        self.assertTrue(any("must be locally reproduced" in x for x in self.errors()))

    def test_sign_flip_is_treated_as_permutation(self):
        self.plan["protocol"]["decision_rule"] = "paired_sign_flip_holm"
        self.plan["protocol"]["seeds"] = [1, 2, 3, 4, 5, 6, 7]
        for row in self.plan["experiments"]:
            if row["source_protocol"] == "reproduced":
                row["seeds"] = [1, 2, 3, 4, 5, 6, 7]
                row["decision_rule"] = "paired_sign_flip_holm"
        self.assertTrue(any("minimum p" in x for x in self.errors()))

    def test_alpha_changes_power_threshold(self):
        self.plan["protocol"]["alpha"] = 0.01
        self.assertTrue(any("minimum p" in x for x in self.errors()))


    def test_mixed_domain_cannot_train_pure_generalization(self):
        self.plan["protocol"]["split_registry"]["mixed_fit"] = {"role": "train", "domain": "mixed"}
        self.plan["experiments"][5]["train_data"] = "mixed_fit"
        self.assertTrue(any("target-bearing" in x for x in self.errors()))

    def test_bca_small_sample_warns(self):
        for row in self.plan["experiments"]:
            if row["source_protocol"] == "reproduced":
                row["decision_rule"] = "paired_bootstrap_bca_holm"
        _, warnings = MODULE.audit(self.plan)
        self.assertTrue(any("weak coverage" in x for x in warnings))


    def test_bca_protocol_level_warns_and_twenty_seeds_pass(self):
        self.plan["protocol"]["decision_rule"] = "paired_bootstrap_bca_holm"
        _, warnings = MODULE.audit(self.plan)
        self.assertTrue(any("BCa/bootstrap with fewer than 20" in x for x in warnings))
        seeds = list(range(1, 21))
        self.plan["protocol"]["seeds"] = seeds
        for row in self.plan["experiments"]:
            if row["source_protocol"] == "reproduced":
                row["seeds"] = seeds
        _, warnings = MODULE.audit(self.plan)
        self.assertFalse(any("BCa/bootstrap with fewer than 20" in x for x in warnings))

if __name__ == "__main__":
    unittest.main()
