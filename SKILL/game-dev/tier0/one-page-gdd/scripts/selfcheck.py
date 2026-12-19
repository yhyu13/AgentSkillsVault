#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the bundled unit tests, validate every example, and render a smoke page."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(ROOT / "tests"), "-v"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    if proc.returncode != 0:
        print("SELFCHECK FAIL: unit tests returned %d" % proc.returncode)
        return 1
    sys.path.insert(0, str(ROOT / "scripts"))
    from onepage import build_layout, load_spec, render_html, render_svg, validate_spec  # noqa: E402

    examples = sorted((ROOT / "examples").glob("*.json"))
    if not examples:
        print("SELFCHECK FAIL: no example specs found")
        return 1
    for path in examples:
        spec = load_spec(path)
        errors = validate_spec(spec)
        if errors:
            print("SELFCHECK FAIL: %s: %s" % (path.name, "; ".join(errors)))
            return 1
        layout = build_layout(spec)
        svg = render_svg(spec, layout)
        html = render_html(spec, svg, layout)
        if "<svg" not in svg or "</svg>" not in svg or "<html" not in html:
            print("SELFCHECK FAIL: %s rendered empty output" % path.name)
            return 1
    print("SELFCHECK PASS: %d example(s) validated and rendered" % len(examples))
    return 0


if __name__ == "__main__":
    sys.exit(main())
