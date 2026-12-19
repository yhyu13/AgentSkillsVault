#!/usr/bin/env python3
"""Static lint for Linear-style UI files.

Checks the rules that are cheap to verify and expensive to forget:
contrast of the actual token values, thick borders, blur budget, tiny type,
percent-encoded selectors, reduced-motion coverage and icon-button names.

Usage:
  python check_linear_ui.py <file.html|file.css> [--json] [--strict]

Exit codes:
  0 = clean
  1 = warnings only
  2 = hard failure (or warnings with --strict)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ANSI = {"reset": "\033[0m", "red": "\033[31m", "yellow": "\033[33m", "dim": "\033[2m", "green": "\033[32m"}


def colorize(text: str, color: str, enabled: bool) -> str:
    return f"{ANSI[color]}{text}{ANSI['reset']}" if enabled else text


def relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return 0.0
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def token(css: str, name: str) -> str | None:
    m = re.search(r"--" + re.escape(name) + r"\s*:\s*(#[0-9a-fA-F]{3,8})", css)
    return m.group(1) if m else None


def audit(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    issues: list[dict] = []

    def add(level: str, rule: str, detail: str) -> None:
        issues.append({"level": level, "rule": rule, "detail": detail})

    # 1. contrast, using the file's own tokens
    bg = token(text, "ls-bg")
    pairs = [
        ("ls-text", "primary text", 7.0, "fail"),
        ("ls-text-2", "secondary / clickable", 4.5, "fail"),
        ("ls-text-3", "meta text", 4.5, "fail"),
    ]
    if bg:
        for name, label, minimum, level in pairs:
            fg = token(text, name)
            if not fg:
                continue
            ratio = contrast(fg, bg)
            if ratio < minimum:
                add(level, "contrast", f"{label} {fg} on {bg} = {ratio}:1 (needs >= {minimum}:1).")
    else:
        add("info", "contrast", "No --ls-bg token found; contrast was not evaluated.")

    # 2. pure black / white (ignore mask gradients, where #000 means alpha)
    scan = re.sub(r"(?:-webkit-)?mask\s*:[^;}]+;?", "", text)
    if re.search(r"#[0]{3,6}\b", scan):
        add("warn", "pure-black", "Found #000. Use #08090A so hairlines and shadows still read.")
    if re.search(r"#[f]{3,6}\b", text, re.I):
        add("info", "pure-white", "Found #FFF. Prefer #F7F8F8 for text and rgba white for borders.")

    # 3. border width
    thick = []
    for m in re.finditer(r"border(?:-(?!radius)\w+)?\s*:\s*([0-9.]+)px", text, re.I):
        if float(m.group(1)) >= 2:
            thick.append(m.group(0))
    if thick:
        add("fail", "thick-border", f"{len(thick)} border(s) >= 2px: {', '.join(thick[:3])}. Hairline is 1px.")

    # 4. percent-encoded artifacts (write pipeline corruption)
    encoded = re.findall(r"[.#][A-Za-z0-9_-]+%[0-9A-Fa-f]{2}", text)
    if encoded:
        add("fail", "encoded-selector", f"{len(encoded)} percent-encoded selector(s): {', '.join(encoded[:3])}")
    outside_data = re.sub(r"data:[^)]+", "", text)
    stray_all = re.findall(r"%[0-9A-Fa-f]{2}", outside_data)
    # ASCII escapes such as %3C/%3E/%23 are legitimate inside inline SVG data URIs.
    # Corruption shows up as UTF-8 byte runs (>=0x80) or control/space escapes.
    stray = sorted({x for x in stray_all if int(x[1:], 16) >= 0x80 or int(x[1:], 16) in (9, 10, 13, 32)})
    if stray:
        add("fail", "encoded-fragment", f"{len(stray)} percent-encoded fragment(s) outside data URIs: {', '.join(stray[:4])}")

    # 5. blur budget (count rules, including the -webkit- prefix)
    blur_rules = [m.group(1) for m in re.finditer(r"\{([^{}]*)\}", text) if "backdrop-filter" in m.group(1).lower()]
    blurs = []
    for body in blur_rules:
        blurs += re.findall(r"blur\(([0-9.]+)px\)", body, re.I)
    if len(blur_rules) > 2:
        add("warn", "blur-budget", f"{len(blur_rules)} rules use backdrop-filter; budget is 2 per view.")
    odd_blur = [b for b in blurs if float(b) not in (4.0, 20.0)]
    if odd_blur:
        add("info", "blur-value", f"Non-standard blur radius: {', '.join(sorted(set(odd_blur)))}px (canonical: 4 / 20).")

    # 5b. hard-coded color/background pairs must also meet contrast
    for m in re.finditer(r"\{([^{}]*)\}", text):
        body = m.group(1)
        if "backdrop-filter" in body.lower():
            continue
        fgs = re.findall(r"(?<!-)\bcolor\s*:\s*(#[0-9a-fA-F]{3,6})\s*(?:;|$)", body, re.M)
        bgs = re.findall(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})\s*(?:;|$)", body, re.M)
        for fg in fgs:
            for bg in bgs:
                ratio = contrast(fg, bg)
                if ratio < 4.5:
                    add("fail", "hardcoded-contrast", f"color {fg} on background {bg} = {ratio}:1 (< 4.5).")

    # 6. type scale
    sizes = [float(x) for x in re.findall(r"font-size\s*:\s*([0-9.]+)px", text)]
    tiny = [s for s in sizes if s < 10]
    small = [s for s in sizes if 10 <= s < 12]
    if tiny:
        add("fail", "tiny-type", f"{len(tiny)} font-size(s) below 10px.")
    if small:
        add("info", "small-type", f"{len(small)} font-size(s) 10–11px; allowed only for uppercase micro-labels.")

    # 7. reduced motion
    if not re.search(r"prefers-reduced-motion", text, re.I):
        add("warn", "reduced-motion", "No prefers-reduced-motion block; ambient animation must be disableable.")
    elif re.search(r"animation\s*:[^;]*(?:infinite|alternate)", text, re.I) and not re.search(
        r"prefers-reduced-motion[\s\S]{0,400}animation\s*:\s*none", text, re.I
    ):
        add("warn", "infinite-motion", "Infinite animation lacks an explicit animation:none fallback.")

    # 8. focus visibility
    if re.search(r"outline\s*:\s*(?:none|0)", text, re.I) and not re.search(r"focus-visible", text, re.I):
        add("fail", "focus", "outline:none without a :focus-visible replacement.")

    # 9. icon button names
    unnamed = [b for b in re.findall(r"<button[^>]*>\s*<svg", text, re.I) if "aria-label" not in b]
    if unnamed:
        add("warn", "a11y-name", f"{len(unnamed)} icon-only <button> missing aria-label.")

    # 10. progress semantics
    if re.search(r'class="[^"]*\bprogress\b', text) and not re.search(r'role="progressbar"', text):
        add("warn", "progress-role", "Progress UI present without role=\"progressbar\"/aria-value*.")

    # 11. accent and shadow budgets (advisory)
    accents = len(re.findall(r"#5e6ad2|#7170ff|#828fff", text, re.I))
    if accents > 20:
        add("info", "accent-budget", f"{accents} accent declarations; count rendered groups, not lines.")
    shadows = len(re.findall(r"box-shadow\s*:\s*(?!inset)", text, re.I))
    if shadows > 8:
        add("info", "shadow-budget", f"{shadows} box-shadows; dark surfaces should rely on the ladder.")

    failures = [i for i in issues if i["level"] == "fail"]
    warns = [i for i in issues if i["level"] == "warn"]
    score = max(0.0, 10 - 2.0 * len(failures) - 0.7 * len(warns) - 0.1 * (len(issues) - len(failures) - len(warns)))
    return {
        "file": str(path),
        "score": round(score, 2),
        "failures": len(failures),
        "warnings": len(warns),
        "issues": issues,
        "blur_declarations": len(blurs),
        "accent_declarations": accents,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Lint a Linear-style HTML/CSS file.")
    parser.add_argument("file", help="HTML or CSS file to inspect")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.is_file():
        print(f"not a file: {path}", file=sys.stderr)
        return 2

    result = audit(path)
    color = not args.no_color and sys.stdout.isatty()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"\nLinear-style lint  {result['file']}")
        print(f"score {result['score']}/10   failures {result['failures']}   warnings {result['warnings']}")
        print(f"backdrop-filter: {result['blur_declarations']}   accent refs: {result['accent_declarations']}")
        if not result["issues"]:
            print(colorize("no issues found", "green", color))
        for issue in result["issues"]:
            tag = {"fail": colorize("FAIL", "red", color), "warn": colorize("WARN", "yellow", color), "info": colorize("info", "dim", color)}[issue["level"]]
            print(f"  {tag}  {issue['rule']}: {issue['detail']}")
        print()

    if result["failures"] or (args.strict and result["warnings"]):
        return 2
    return 1 if result["warnings"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
