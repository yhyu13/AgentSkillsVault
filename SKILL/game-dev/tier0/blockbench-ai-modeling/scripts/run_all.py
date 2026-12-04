# -*- coding: utf-8 -*-
"""Run every self-test in this skill and print one line per gate."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable


def run(cmd, label, expect=0):
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = proc.returncode == expect
    print("%-22s %s" % (label, "PASS" if ok else "FAIL"))
    if not ok:
        print((proc.stdout or "") + (proc.stderr or ""))
    return ok


def main():
    results = []
    results.append(run([PY, os.path.join(HERE, "score_model.py"), "--selftest"], "score_model"))
    results.append(run([PY, os.path.join(HERE, "check_spec.py"), "--selftest"], "check_spec"))
    results.append(run([PY, os.path.join(HERE, "check_spec.py"), os.path.join(ROOT, "assets", "spec.template.json")], "check_spec/template"))
    results.append(run([PY, os.path.join(HERE, "verify_package.py"), "--selftest"], "verify_package/selftest"))
    example = os.path.join(ROOT, "examples", "lantern")
    if not os.path.isdir(example):
        print("build_example          FAIL (examples/lantern missing; run examples/build_example.py)")
        results.append(False)
    else:
        # copy first: the self-test must not rewrite the delivered fixture
        work = os.path.join(tempfile.mkdtemp(), "lantern")
        shutil.copytree(example, work)
        results.append(run([PY, os.path.join(HERE, "score_model.py"), os.path.join(work, "iron_lantern.bbmodel"),
                            "--spec", os.path.join(work, "spec.json"), "--identify", "8",
                            "--write", os.path.join(work, "scorecard.md")], "score_model/example"))
        results.append(run([PY, os.path.join(HERE, "verify_package.py"), work], "verify_package/example"))
    lib = os.path.join(tempfile.mkdtemp(), "library.md")
    results.append(run([PY, os.path.join(HERE, "library_add.py"), lib, "--family", "prop",
                        "--scope", "test", "--judgement", "test", "--guessed", "test"], "library_add"))
    results.append(run([PY, os.path.join(HERE, "library_add.py"), lib, "--family", "prop",
                        "--scope", "test", "--judgement", "test", "--guessed", " "],
                       "library_add/reject", expect=1))
    print("ALL %s (%d/%d)" % ("PASS" if all(results) else "FAIL", sum(1 for r in results if r), len(results)))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
