#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-check: run all unit tests and smoke-test the shipped examples.

Usage: python scripts/selfcheck.py
Exit 0 only when every test and smoke probe passes.
"""
import json
import os
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
TESTS = os.path.join(ROOT, "tests")


def run(cmd, expect):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)
    ok = proc.returncode == expect
    print("[%s] %s (exit %d, expected %d)" % ("ok" if ok else "FAIL", " ".join(os.path.basename(c) if os.path.sep in c else c for c in cmd[-3:]), proc.returncode, expect))
    if not ok:
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:])
    return ok


def main():
    sys.path.insert(0, HERE)
    loader = unittest.TestLoader()
    suite = loader.discover(TESTS, pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful():
        print("SELFCHECK FAIL: unit tests")
        return 1
    py = [sys.executable, "-X", "utf8"]
    ok = True
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="alg-selfcheck-")
    try:
        for name, expect in (("skill-clean", 0), ("skill-risky", 1)):
            dst = os.path.join(tmp, name)
            shutil.copytree(os.path.join(ROOT, "examples", name), dst)
            os.replace(os.path.join(dst, "SKILL.example.md"), os.path.join(dst, "SKILL.md"))
            ok &= run(py + [os.path.join(HERE, "skill_vet.py"), dst], expect)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok &= run(py + [os.path.join(HERE, "loop_audit.py"), "audit", os.path.join(ROOT, "examples", "duolingo-ios-tests", "loop.json")], 0)
    ok &= run(py + [os.path.join(HERE, "loop_audit.py"), "rank", os.path.join(ROOT, "examples", "duolingo-ios-tests", "loop.json"), os.path.join(ROOT, "examples", "duolingo-ios-tests", "candidates.json"), "--today", "2026-12-17"], 0)
    ok &= run(py + [os.path.join(HERE, "loop_audit.py"), "decide", os.path.join(ROOT, "examples", "duolingo-ios-tests", "loop.json"), os.path.join(ROOT, "examples", "duolingo-ios-tests", "pr-state-ci-red.json")], 0)
    ok &= run(py + [os.path.join(HERE, "loop_audit.py"), "audit", os.path.join(ROOT, "templates", "loop-spec.template.json")], 0)
    if not ok:
        print("SELFCHECK FAIL: smoke probes")
        return 1
    total = result.testsRun
    print("SELFCHECK PASS: %d tests + 6 smoke probes" % total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())