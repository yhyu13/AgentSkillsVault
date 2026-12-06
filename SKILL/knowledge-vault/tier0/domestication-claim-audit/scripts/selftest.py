"""Exercise the table guard with black-box positive and negative fixtures."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def expect(path, exit_code, marker):
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check.py"), str(path)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if run.returncode != exit_code or marker not in run.stdout:
        raise AssertionError((path.name, run.returncode, run.stdout, run.stderr))
    print(f"{path.name}: expected exit {exit_code}")


def main():
    sheep = ROOT / "examples" / "sheep.json"
    expect(sheep, 0, "PASS 6")
    expect(ROOT / "examples" / "pigs.json", 0, "PASS 2")
    good = json.loads(sheep.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp) / "test.json"
        for index, field, value, reason in [
            (1, "sources", [], "requires a direct source"),
            (0, "sources", [], "requires a source for the legend"),
            (2, "limit", " ", "missing evidence"),
            (2, "verdict", [], "unknown verdict"),
            (1, "id", "S01", "duplicate S01"),
        ]:
            broken = deepcopy(good)
            broken["claims"][index][field] = value
            out.write_text(json.dumps(broken), encoding="utf-8")
            expect(out, 2, reason)
        out.write_text('{"claims": [], "claims": []}', encoding="utf-8")
        expect(out, 2, "duplicate JSON fields")
    print("PASS 8 acceptance cases")


if __name__ == "__main__":
    main()
