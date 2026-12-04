import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "examples" / "pilot-plan.json"
PROTOCOL = ROOT / "examples" / "pilot-protocol.md"


class EvidenceReplayTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="paired-proof-test-")
        self.addCleanup(directory.cleanup)
        self.replay = Path(directory.name) / "demo"
        self.sealed = self.replay / "sealed"
        self.objects = self.replay / "objects"
        self.raw = self.replay / "runner-export.jsonl"
        result = self.run_tool("examples/replay_sources.py", self.replay)
        self.assertEqual(result.returncode, 0, result.stderr)

    def run_tool(self, script, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / script), *map(str, args)],
            capture_output=True, text=True,
        )

    def seal(self):
        return self.run_tool("scripts/seal_receipts.py", PLAN, self.raw,
                             "--protocol", PROTOCOL, "--objects", self.objects, "--out", self.sealed)

    def report(self):
        return self.run_tool("scripts/paired_report.py", PLAN, self.sealed / "trials.jsonl",
                             "--protocol", PROTOCOL, "--evidence", self.sealed / "evidence.json", "--objects", self.objects)

    def test_real_demo_bytes_are_checked_end_to_end(self):
        sealed = self.seal()
        self.assertEqual(sealed.returncode, 0, sealed.stderr)
        checked = self.report()
        self.assertEqual(checked.returncode, 0, checked.stderr)
        result = json.loads(checked.stdout)
        self.assertEqual(result["proof_objects_verified"], 48)
        self.assertEqual(result["verified_scope"], "bindings_and_proof_object_bytes")
        self.assertEqual(result["arms"]["B"]["outcomes"]["pass"], 4)
        self.assertEqual(result["decision"], "not_assessed")

    def test_changed_proof_bytes_block_even_with_consistent_receipts(self):
        self.assertEqual(self.seal().returncode, 0)
        target = next(self.objects.iterdir())
        target.write_bytes(target.read_bytes() + b" changed")
        checked = self.report()
        self.assertEqual(checked.returncode, 2)
        self.assertEqual(checked.stdout, "")
        self.assertIn("proof object fingerprint mismatch", checked.stderr)

    def test_raw_runner_plan_cannot_be_relabelled(self):
        rows = self.raw.read_text(encoding="utf-8").splitlines()
        trial = json.loads(rows[0])
        trial["plan_sha256"] = "0" * 64
        rows[0] = json.dumps(trial)
        self.raw.write_text("\n".join(rows), encoding="utf-8")
        result = self.seal()
        self.assertEqual(result.returncode, 2)
        self.assertIn("different frozen plan", result.stderr)
        self.assertFalse(self.sealed.exists())

    def test_sealing_never_overwrites_a_directory(self):
        first = self.seal()
        self.assertEqual(first.returncode, 0, first.stderr)
        trial_path = self.sealed / "trials.jsonl"
        before = trial_path.read_bytes()
        self.assertEqual(self.seal().returncode, 2)
        self.assertEqual(trial_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
