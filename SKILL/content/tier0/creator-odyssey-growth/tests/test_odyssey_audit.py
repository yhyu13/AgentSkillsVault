#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive test suite for Odyssey Lifecycle Engine."""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts"))

from verify_odyssey_audit import assess

class TestOdysseyAudit(unittest.TestCase):
    def test_golden_sample_matches_expected_output(self):
        sample_path = os.path.join(SKILL_ROOT, "examples", "sample-creator-audit.json")
        expected_path = os.path.join(SKILL_ROOT, "examples", "expected-output.json")
        
        with open(sample_path, "r", encoding="utf-8-sig") as f:
            sample_data = json.load(f)
        with open(expected_path, "r", encoding="utf-8-sig") as f:
            expected_data = json.load(f)
            
        actual = assess(sample_data)
        self.assertEqual(actual, expected_data)
        # Byte-level format check
        self.assertEqual(json.dumps(actual, ensure_ascii=False, indent=2) + "\n",
                         json.dumps(expected_data, ensure_ascii=False, indent=2) + "\n")

    def test_cli_exit_code_3_on_stage_3(self):
        sample_path = os.path.join(SKILL_ROOT, "examples", "sample-creator-audit.json")
        script = os.path.join(SKILL_ROOT, "scripts", "verify_odyssey_audit.py")
        p = subprocess.run([sys.executable, script, "--mode", "assess", "--input", sample_path],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 3, "STAGE-3 assessment must return exit code 3 for automated circuit breaker")

    def test_psychiatric_crisis_emergency_gate_exit_4(self):
        profile = {
            "creator_id": "c_crisis", "name": "Crisis Person", "age": 25, "fame_start_age": 14,
            "symptoms": ["suicidal_ideation"], "contracts": {"independent_label_formed": True}
        }
        res = assess(profile)
        self.assertEqual(res["assessed_stage"], "CRISIS-REFERRAL")
        self.assertTrue(res["emergency_circuit_breaker_triggered"])
        self.assertIn("12356", res["action_priorities"][1])

    def test_all_six_stages_reachable_and_prioritized(self):
        # STAGE-1
        s1 = assess({
            "creator_id": "c1", "name": "B1", "age": 16, "fame_start_age": 14,
            "contracts": {"long_term_manager_bound": True},
            "relational_status": "unattached", "symptoms": [], "past_crises": []
        })
        self.assertEqual(s1["assessed_stage"], "STAGE-1")
        self.assertTrue(any("自我觉察" in p for p in s1["action_priorities"]))
        
        # STAGE-2 (Dedicated crisis priority)
        s2 = assess({
            "creator_id": "c2", "name": "C2", "age": 21, "fame_start_age": 14,
            "contracts": {"long_term_manager_bound": True},
            "relational_status": "unattached", "symptoms": [], "active_crises": ["substance_crisis"]
        })
        self.assertEqual(s2["assessed_stage"], "STAGE-2")
        self.assertTrue(any("危机隔离" in p for p in s2["action_priorities"]))
        self.assertTrue(any("成瘾康复" in p for p in s2["action_priorities"]))
        
        # STAGE-3 (Somatic priority over marriage)
        s3 = assess({
            "creator_id": "c3", "name": "I3", "age": 25, "fame_start_age": 14,
            "contracts": {"long_term_manager_bound": False},
            "relational_status": "married_committed",
            "symptoms": ["facial_droop", "chronic_fatigue"]
        })
        self.assertEqual(s3["assessed_stage"], "STAGE-3")
        self.assertTrue(any("红色熔断" in p for p in s3["action_priorities"]))
        
        # STAGE-4
        s4 = assess({
            "creator_id": "c4", "name": "M4", "age": 26, "fame_start_age": 14,
            "contracts": {"long_term_manager_bound": True},
            "relational_status": "married_committed", "symptoms": []
        })
        self.assertEqual(s4["assessed_stage"], "STAGE-4")
        
        # STAGE-5
        s5 = assess({
            "creator_id": "c5", "name": "D5", "age": 28, "fame_start_age": 14,
            "contracts": {"long_term_manager_bound": False, "catalog_rights_retained": False, "independent_label_formed": False},
            "relational_status": "married_committed", "symptoms": [], "cash_buffer_verified": True
        })
        self.assertEqual(s5["assessed_stage"], "STAGE-5")
        
        # STAGE-6 (Strict threshold: all 4 dimensions >= 7.0 and composite >= 8.0)
        s6 = assess({
            "creator_id": "c6", "name": "A6", "age": 30, "fame_start_age": 14,
            "contracts": {"long_term_manager_bound": False, "catalog_rights_retained": False, "independent_label_formed": True},
            "relational_status": "committed_partner", "symptoms": [],
            "therapy_engaged": True, "medical_rest_adhered": True, "cash_buffer_verified": True,
            "artistic_orientation": "autonomous_mastery"
        })
        self.assertEqual(s6["assessed_stage"], "STAGE-6")

    def test_survivor_bias_blocks_stage_6(self):
        s = assess({
            "creator_id": "c_bias", "name": "Unverified", "age": 30, "fame_start_age": 14,
            "contracts": {"long_term_manager_bound": False, "catalog_rights_retained": False, "independent_label_formed": True},
            "relational_status": "married_committed", "symptoms": [],
            "therapy_engaged": True, "medical_rest_adhered": True,
            "artistic_orientation": "autonomous_mastery",
            "cash_buffer_verified": False  # Unverified cash buffer
        })
        self.assertNotEqual(s["assessed_stage"], "STAGE-6", "Must block STAGE-6 when catalog sold without cash buffer")
        self.assertEqual(s["assessed_stage"], "STAGE-5")
        self.assertTrue(any("幸存者陷阱" in f for f in s["critical_flags"]))

    def test_demo_mode_execution(self):
        script = os.path.join(SKILL_ROOT, "scripts", "verify_odyssey_audit.py")
        p = subprocess.run([sys.executable, script, "--mode", "demo"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn("STAGE-6", p.stdout)

    def test_input_validation_errors(self):
        with self.assertRaises(ValueError):
            assess({})
        with self.assertRaises(ValueError):
            assess({"creator_id": "1", "name": "A", "age": 20, "fame_start_age": 25})
        with self.assertRaises(ValueError):
            assess({"creator_id": "1", "name": "A", "age": True, "fame_start_age": 14})

if __name__ == "__main__":
    unittest.main()
