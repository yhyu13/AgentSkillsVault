from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CoarseImportTests(unittest.TestCase):
    def test_compile_from_coarse_dry_run_and_stage(self):
        export = Path(os.environ.get("COARSE_VAULT_ROOT", ROOT.parent / "AgentSkillsCoarseVault")) / "exports" / "export-offline.json"
        if not export.exists():
            self.skipTest("coarse vault export not present")
        with tempfile.TemporaryDirectory() as td:
            stage = Path(td) / "staging"
            plan = Path(td) / "plan.json"
            r = subprocess.run([sys.executable, "scripts/compile-from-coarse.py", "--export", str(export), "--stage-dir", str(stage), "--out", str(plan), "--apply"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(plan.read_text(encoding="utf-8"))
            self.assertGreaterEqual(data["count"], 1)
            self.assertTrue(all(item["action"] in {"staged", "skip-duplicate", "invalid"} for item in data["items"]))
            staged = [i for i in data["items"] if i["action"] == "staged"]
            self.assertGreaterEqual(len(staged), 1)
            self.assertTrue((stage / staged[0]["name"] / "SKILL.md").exists())


    def test_recommend_hub_for_staged_fixtures(self):
        plan = ROOT / "docs" / "coarse-vault" / "compile-plan.json"
        if not plan.exists():
            self.skipTest("fixture compile plan missing")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "rec.json"
            r = subprocess.run([sys.executable, "scripts/recommend-hub-for-import.py", "--compile-plan", str(plan), "--out", str(out)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            by_name = {x["name"]: x["recommended_hub"] for x in data["recommendations"]}
            self.assertEqual(by_name.get("code-to-video-skill"), "hub-video-code")
            self.assertEqual(by_name.get("phaser-game-skill"), "hub-game-h5")

if __name__ == "__main__":
    unittest.main()
