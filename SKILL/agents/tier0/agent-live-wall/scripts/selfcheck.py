#!/usr/bin/env python3
"""Run the full test suite and verify the bundled demo state."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from wall_core import load_state, parse_ts, state_to_markdown  # noqa: E402


def main() -> int:
    tests_dir = ROOT / "tests"
    loader = unittest.TestLoader()
    suite = loader.discover(str(tests_dir), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        print("SELFCHECK FAIL: unit tests failed")
        return 1

    demo = load_state(ROOT / "examples" / "demo_state", stale_after=600, now=parse_ts("2026-12-17T03:41:00Z"))
    summary = demo["summary"]
    if summary["agents_total"] != 3 or summary["errors"] != 0:
        print("SELFCHECK FAIL: demo state expected 3 agents and 0 errors, got %r" % summary)
        return 1
    md = state_to_markdown(demo)
    for needle in ("Working now: 1 / 3 agents", "Jobs finished: 4 of 6 started", "astra-ui"):
        if needle not in md:
            print("SELFCHECK FAIL: digest missing %r" % needle)
            return 1

    total = result.testsRun
    if total != 93:
        print("SELFCHECK FAIL: expected 93 tests, got %d" % total)
        return 1
    print("SELFCHECK PASS: %d tests + demo state" % total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
