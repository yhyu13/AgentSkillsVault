#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the package tests and a CLI smoke path on the bundled sample repo.

Usage: python scripts/selfcheck.py
Exit 0 only when unit tests pass and the CLI smoke path succeeds.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
CLI = SKILL_DIR / "scripts" / "galaxy.py"
SAMPLE = SKILL_DIR / "examples" / "galaxy-sample"


def run(args, expect=0):
    proc = subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True, text=True, encoding="utf-8",
    )
    if proc.returncode != expect:
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
        raise SystemExit(
            f"FAIL command {' '.join(args)} rc={proc.returncode} expected={expect}")
    return proc


def check(cond, msg):
    if not cond:
        raise SystemExit("FAIL " + msg)


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    tests = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s",
         str(SKILL_DIR / "tests"), "-p", "test_*.py", "-v"],
        capture_output=True, text=True, encoding="utf-8",
    )
    print(tests.stdout)
    if tests.stderr.strip():
        print(tests.stderr, file=sys.stderr)
    if tests.returncode != 0:
        raise SystemExit("FAIL unit tests")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        idx = td / "index.json"
        out = td / "extract"
        loader_out = td / "loader"
        run(["index", "--repo", str(SAMPLE), "--out", str(idx), "--quiet"])
        data = json.loads(idx.read_text(encoding="utf-8"))
        check(data["component_count"] == 3, "component_count")
        proc = run(["search", "--index", str(idx), "--query", "button hover",
                    "--limit", "2", "--json"])
        rows = json.loads(proc.stdout)
        check(bool(rows) and rows[0]["file"].endswith(".html"), "search rows")
        run(["audit", "--repo", str(SAMPLE),
             "--file", "Buttons/0x-Sarthak_hungry-penguin-30.html"])
        run(["extract", "--repo", str(SAMPLE),
             "--file", "Buttons/0x-Sarthak_hungry-penguin-30.html",
             "--out", str(out), "--prefix", "ui", "--json"])
        manifest = json.loads((out / "extract.json").read_text(encoding="utf-8"))
        check(manifest["scoped_classes"] == 1, "scoped_classes")
        check(manifest["scope_wrapper"] == "ui-scope", "scope wrapper")
        check((out / "preview.html").is_file(), "preview.html")
        check((out / "NOTICE.txt").is_file(), "NOTICE.txt")
        run(["extract", "--repo", str(SAMPLE),
             "--file", "loaders/VashonG_spicy-crab-68.html",
             "--out", str(loader_out), "--prefix", "ui", "--strict",
             "--accept-warn", "reduced-motion-empty", "--json"])
        loader = json.loads((loader_out / "extract.json").read_text(encoding="utf-8"))
        check(loader["scoping_complete"], "loader scoping_complete")
        check("ui-spin" in loader["keyframes_renamed"], "keyframe rename")
    print("SELFCHECK PASS: tests + index/search/audit/extract smoke path")
    return 0


if __name__ == "__main__":
    sys.exit(main())
