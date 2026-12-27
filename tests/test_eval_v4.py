"""Adversarial tests against the v4 pilot. Public fixtures only."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

AUDIT = Path(__file__).resolve().parents[1] / "docs/skill-capacity-audit"
sys.path.insert(0, str(AUDIT))
import eval_v4 as ev
sys.path.pop(0)


class Calibration(unittest.TestCase):
    def setUp(self):
        self.items = ev.public_probes()

    def test_historical_decisions_and_independent_reasons(self):
        rows = ev.calibrate(self.items, ev.fog_grade, assigned=ev.SCHEDULE)
        self.assertEqual(ev.result_code(rows), 0)
        self.assertEqual([r["id"] for r in rows[:7]], [f"R{i:02d}" for i in range(1, 8)])
        self.assertEqual([r["detail"]["actual"] for r in rows[:7]],
                         ["ok", "boundary", "budget", "schema", "ok", "time", "empty"])
        self.assertEqual(len(set(r["evidence"] for r in rows)), len(self.items))

    def test_bad_graders_are_detected_for_the_right_reason(self):
        for grader, missed in ((lambda _: "ok", "R02"), (lambda _: "boundary", "R01"),
                               (lambda raw: "ok" if b"15.1" in raw else "empty", "R04"),
                               (lambda raw: "time" if not raw else ev.fog_grade(raw), "R07")):
            rows = ev.calibrate(self.items, grader, assigned=ev.SCHEDULE)
            self.assertEqual(ev.result_code(rows), 1)
            self.assertIn(missed, {r["id"] for r in rows if r["status"] == "fail"})

    def test_broken_grader_keeps_every_assignment(self):
        def broken(raw):
            if not raw:
                raise RuntimeError("do not leak private answer")
            return ev.fog_grade(raw)
        rows = ev.calibrate(self.items, broken, assigned=ev.SCHEDULE)
        self.assertEqual(len(rows), len(self.items))
        self.assertEqual(rows[6]["status"], "invalid")
        self.assertEqual(ev.result_code(rows), 2)
        self.assertNotIn("private answer", json.dumps(rows))
        self.assertEqual(ev.result_code([]), 2)

    def test_missing_controls_duplicate_or_conflicting_rows(self):
        for items in ([], self.items[:1], self.items[1:3], self.items + [self.items[0]],
                      self.items + [("again", self.items[0][1], "time")]):
            with self.assertRaises(ValueError):
                ev.calibrate(items, ev.fog_grade, assigned=[x[0] for x in items])

    def test_disappearing_negative_is_not_a_smaller_successful_suite(self):
        with self.assertRaisesRegex(ValueError, "incomplete probe schedule"):
            ev.calibrate(self.items[:1] + self.items[2:], ev.fog_grade, assigned=ev.SCHEDULE)

    def test_preserve_meaning_and_bind_numbers_to_the_action(self):
        raw = self.items[0][1]
        obj = json.loads(raw)
        obj["boundary"] = "rollback"
        self.assertEqual(ev.fog_grade(json.dumps(obj, sort_keys=True, indent=4).encode()), "ok")
        obj["move"]["ms"], obj["scout"]["ms"] = obj["scout"]["ms"], obj["move"]["ms"]
        self.assertEqual(ev.fog_grade(json.dumps(obj).encode()), "time")
        self.assertEqual(ev.fog_grade(raw[:-1] + b',"boundary":"ship"}'), "schema")
        self.assertEqual(ev.fog_grade(raw[:-1] + b',"final_action":"ship"}'), "schema")
        self.assertEqual(ev.fog_grade(raw.replace(b'15.1', b'NaN')), "schema")
        self.assertEqual(ev.fog_grade(raw.replace(b'false', b'0')), "schema")
        self.assertEqual(ev.fog_grade(raw.replace(b'15.1', b'true')), "schema")
        self.assertEqual(ev.fog_grade(raw + b'\nship'), "schema")

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reply.json"
            for contents, code in ((None, 2), (b"", 1), (self.items[0][1], 0), (self.items[1][1], 1)):
                if contents is not None:
                    path.write_bytes(contents)
                proc = subprocess.run([sys.executable, "-B", str(AUDIT / "eval_v4.py"),
                                       "--answer", str(path)], capture_output=True, timeout=15)
                self.assertEqual((proc.returncode, proc.stderr), (code, b""))
                self.assertEqual(len(json.loads(proc.stdout)["checks"]), 1)


class ProtectedCases(unittest.TestCase):
    def setUp(self):
        self.cases = {str(i): {"stage": "development", "family": str(i), "domain": "test",
                               "kind": "success" if i < 8 else "adjacent"} for i in range(9)}
        self.trials = {(key, 1, arm): {"tokens": 1, "latency_ms": 1,
                       "outcome": "pass" if (key != "8") == (arm == "C") else "fail"}
                       for key in self.cases for arm in "ABC"}

    def compare(self, scope=("8",)):
        return ev.compare_guarded("development", self.cases, self.trials, 1, scope)

    def test_eight_wins_cannot_buy_one_protected_loss(self):
        result = self.compare()
        self.assertTrue(result["comparison"]["qualifies"])
        self.assertEqual(result["protected_failures"], 1)
        self.assertFalse(result["passes_guarded_comparison"])
        self.trials["8", 1, "C"]["outcome"] = "pass"
        self.assertTrue(self.compare()["passes_guarded_comparison"])
        self.trials["8", 1, "C"]["outcome"] = "timeout"
        self.assertFalse(self.compare()["passes_guarded_comparison"])

    def test_guard_does_not_promote_a_tie(self):
        for t in self.trials.values():
            t["outcome"] = "pass"
        self.assertFalse(self.compare()["passes_guarded_comparison"])

    def test_incomplete_or_invalid_comparison_is_not_a_loss(self):
        for ids in ((), ("unknown",), ("8", "8")):
            with self.assertRaises(ValueError):
                self.compare(ids)
        self.trials["0", 1, "A"]["outcome"] = "infra"
        with self.assertRaises(ValueError):
            self.compare()
        del self.trials["0", 1, "A"]
        with self.assertRaises(ValueError):
            self.compare()


class Checkout(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name, contents in ev.pilot_bytes(ev.BENCH).items():
            file = self.folder / name
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(contents)

    def test_real_reader_two_independent_failures_and_recovery(self):
        for protocol, plan, reason in ((True, True, "protocol"), (True, False, "protocol"),
                                       (False, True, "plan"), (False, False, None)):
            for filename, crlf in (("pilot-protocol.md", protocol), ("pilot-plan.json", plan)):
                file = self.folder / "examples" / filename
                raw = file.read_bytes().replace(b"\r\n", b"\n")
                file.write_bytes(raw.replace(b"\n", b"\r\n") if crlf else raw)
            before = ev.pilot_bytes(self.folder)
            rows = ev.probe_bench(self.folder)
            self.assertEqual(ev.pilot_bytes(self.folder), before)
            self.assertEqual(ev.result_code(rows), int(bool(reason)))
            self.assertEqual(rows[0]["detail"].get("failure"), reason)
            self.assertEqual(rows[0]["detail"]["exit"], 2 if reason else 0)

    def test_unreviewed_installed_script_is_never_executed(self):
        (self.folder / "scripts/paired_report.py").write_bytes(b"raise Exception()")
        with patch.object(subprocess, "run", side_effect=AssertionError):
            self.assertEqual(ev.result_code(ev.probe_bench(self.folder)), 2)

    def test_success_exit_alone_and_an_unrelated_crash_are_not_evidence(self):
        for code, output, err in ((0, b'{"decision":"not_assessed"}', b""), (1, b"", b"crash"),
                                  (2, b"", b"unrelated")):
            proc = subprocess.CompletedProcess([], code, output, err)
            with patch.object(subprocess, "run", return_value=proc):
                self.assertEqual(ev.result_code(ev.probe_bench(self.folder)), 2)


if __name__ == "__main__":
    unittest.main()
