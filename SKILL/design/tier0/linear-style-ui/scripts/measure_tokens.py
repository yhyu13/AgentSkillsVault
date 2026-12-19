#!/usr/bin/env python3
"""Measure the Linear-style tokens from the skill's own CSS, and write evidence.

Source of truth: templates/tokens.css. The script also checks that every hex
appears in references/tokens.md, so prose and implementation cannot drift apart
silently.

Usage:
  python measure_tokens.py            # write references/evidence.json
  python measure_tokens.py --check    # fail if source or evidence drifted

Formulas: WCAG 2.1 relative luminance; CIE L* from sRGB (D65).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

NAMES = {
    "bg": "ls-bg",
    "s1": "ls-s1",
    "s2": "ls-s2",
    "s3": "ls-s3",
    "s4": "ls-s4",
    "text": "ls-text",
    "text-2": "ls-text-2",
    "text-3": "ls-text-3",
    "text-muted": "ls-text-muted",
    "text-disabled": "ls-text-disabled",
    "accent": "ls-accent",
    "accent-2": "ls-accent-2",
    "accent-3": "ls-accent-3",
}


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 4)


def lstar(hex_color: str) -> float:
    y = luminance(hex_color)
    return round(116 * (y ** (1 / 3)) - 16 if y > 0.008856 else 903.3 * y, 4)


def read_tokens(css_path: pathlib.Path) -> dict[str, str]:
    text = css_path.read_text(encoding="utf-8")
    found = {}
    for key, var in NAMES.items():
        m = re.search(r"--" + re.escape(var) + r"\s*:\s*(#[0-9a-fA-F]{3,8})", text)
        if not m:
            raise SystemExit(f"missing --{var} in {css_path}")
        found[key] = m.group(1)
    return found


def build(root: pathlib.Path) -> dict:
    css_path = root / "templates" / "tokens.css"
    md_path = root / "references" / "tokens.md"
    values = read_tokens(css_path)
    md = md_path.read_text(encoding="utf-8").upper()
    missing = [hexv for hexv in values.values() if hexv.upper() not in md]
    if missing:
        raise SystemExit("tokens.md is missing: " + ", ".join(missing))
    bg = values["bg"]
    surfaces = {k: {"hex": values[k], "lstar": lstar(values[k])} for k in ("bg", "s1", "s2", "s3", "s4")}
    texts = {k: {"hex": values[k], "contrast_on_bg": contrast(values[k], bg)}
             for k in ("text", "text-2", "text-3", "text-muted", "text-disabled")}
    accents = {k: {"hex": values[k], "contrast_on_bg": contrast(values[k], bg)}
               for k in ("accent", "accent-2", "accent-3")}
    return {
        "generated_by": "scripts/measure_tokens.py",
        "source": "templates/tokens.css (cross-checked against references/tokens.md)",
        "date": "2026-12-15",
        "formula": "WCAG 2.1 relative luminance; CIE L* from sRGB D65",
        "background": bg.upper(),
        "surfaces": surfaces,
        "text": texts,
        "accents": accents,
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    root = pathlib.Path(__file__).resolve().parents[1]
    out = root / "references" / "evidence.json"
    data = build(root)
    if args.check:
        if not out.is_file():
            print("missing references/evidence.json", file=sys.stderr)
            return 1
        old = json.loads(out.read_text(encoding="utf-8"))
        if old != data:
            print("evidence drifted from templates/tokens.css; re-run measure_tokens.py", file=sys.stderr)
            return 1
        print("evidence matches templates/tokens.css and references/tokens.md")
        return 0
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
