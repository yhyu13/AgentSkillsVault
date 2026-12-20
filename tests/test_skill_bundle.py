from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
NL = chr(10)


def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)


def make_skill(root: Path, name: str):
    d = root / "SKILL" / "content" / "tier0" / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        "---" + NL + "name: " + name + NL + "description: test skill" + NL
        + "version: 1.0.0" + NL + "license: MIT" + NL + "---" + NL + NL + "Body" + NL,
        encoding="utf-8",
    )
    (d / "references").mkdir()
    (d / "references" / "note.md").write_text("hello" + NL, encoding="utf-8")


class SkillBundleTests(unittest.TestCase):
    def fixture(self, td):
        src = Path(td) / "src"
        src.mkdir()
        (src / "INSTRUCTION.md").write_text(
            "# INSTRUCTION" + NL + NL
            + "Note: alpha-skill was discussed here but has no table row." + NL
            + "| Skill | Source | Note |" + NL + "|---|---|---|" + NL,
            encoding="utf-8",
        )
        make_skill(src, "alpha-skill")
        make_skill(src, "beta-skill")
        return src

    def test_build_apply_verify_roundtrip_windows_eol_and_prose_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            src = self.fixture(td)
            out = Path(td) / "bundle"
            r = run([sys.executable, "scripts/skill-bundle.py", "build", "--source", str(src),
                     "--names", "alpha-skill,beta-skill", "--out", str(out)])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            target = Path(td) / "target"
            target.mkdir()
            shutil.copytree(src / "SKILL", target / "SKILL")
            (target / "INSTRUCTION.md").write_text(
                (src / "INSTRUCTION.md").read_text(encoding="utf-8"), encoding="utf-8")

            r = run([sys.executable, "scripts/skill-bundle.py", "apply", "--bundle", str(out),
                     "--target", str(target), "--force"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("instruction_lines_added=2", r.stdout)
            instr = (target / "INSTRUCTION.md").read_text(encoding="utf-8")
            self.assertIn("| alpha-skill |", instr)
            self.assertIn("| beta-skill |", instr)

            r = run([sys.executable, "scripts/skill-bundle.py", "apply", "--bundle", str(out),
                     "--target", str(target), "--force"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("instruction_lines_added=0", r.stdout)

            for p in (target / "SKILL").rglob("*.md"):
                p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            r = run([sys.executable, "scripts/skill-bundle.py", "verify", "--bundle", str(out),
                     "--target", str(target)])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            instr_path = target / "INSTRUCTION.md"
            instr_path.write_text(
                "\n".join(line for line in instr_path.read_text(encoding="utf-8").splitlines()
                          if not line.startswith("| beta-skill |")) + "\n",
                encoding="utf-8",
            )
            r = run([sys.executable, "scripts/skill-bundle.py", "verify", "--bundle", str(out),
                     "--target", str(target)])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("beta-skill", r.stdout)


if __name__ == "__main__":
    unittest.main()
