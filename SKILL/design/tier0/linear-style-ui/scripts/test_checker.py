#!/usr/bin/env python3
"""Regression tests for check_linear_ui.py.

Each case is a tiny HTML file with a known defect; the test asserts the exit
code. Run: python scripts/test_checker.py
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile

CHECKER = pathlib.Path(__file__).with_name("check_linear_ui.py")

BASE = """<!doctype html><html><head><style>
:root{
  --ls-bg:#08090a; --ls-text:#f7f8f8; --ls-text-2:#8a8f98; --ls-text-3:#767b84;
}
body{background:var(--ls-bg);color:var(--ls-text);font-size:14px}
.card{border:1px solid #23252a}
@media (prefers-reduced-motion:reduce){*{animation:none}}
</style></head><body>
<button aria-label="close"><svg></svg></button>
<div class="progress" role="progressbar" aria-valuenow="70" aria-valuemin="0" aria-valuemax="100"></div>
</body></html>"""

CASES = [
    ("clean", BASE, 0),
    ("low-primary-contrast", BASE.replace("--ls-text:#f7f8f8", "--ls-text:#8a8f98"), 2),
    ("thick-border", BASE.replace("border:1px solid #23252a", "border:2px solid #23252a"), 2),
    ("encoded-selector", BASE.replace(".card{", ".card%20.x{"), 2),
    ("encoded-text", BASE.replace("</style>", "/* 渐变%E7%99%BD */</style>"), 2),
    ("three-blurs", BASE.replace(".card{", ".card{backdrop-filter:blur(20px)}.b{backdrop-filter:blur(20px)}.c{backdrop-filter:blur(20px)}"), 1),
    ("nine-px-type", BASE.replace("font-size:14px", "font-size:9px"), 2),
    ("hardcoded-contrast", BASE.replace(".card{", ".card{color:#4a4d52;background:#08090a;"), 2),
]


def main() -> int:
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name, html, expected in CASES:
            f = pathlib.Path(tmp) / f"{name}.html"
            f.write_text(html, encoding="utf-8")
            proc = subprocess.run([sys.executable, str(CHECKER), str(f), "--no-color"], capture_output=True, text=True)
            ok = proc.returncode == expected
            print(f"{'PASS' if ok else 'FAIL'}  {name}: exit {proc.returncode} (expected {expected})")
            if not ok:
                failures += 1
                print(proc.stdout)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
