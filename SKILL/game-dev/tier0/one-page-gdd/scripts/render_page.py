#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render a validated One-Page GDD spec to SVG (and optional HTML).

Exit codes: 0 rendered, 1 contract errors, 2 unreadable input, invalid JSON, or unwritable output.
"""
import argparse
import os
import sys
import unicodedata

from onepage import SpecError, build_layout, load_spec, render_html, render_svg, write_outputs_atomic


def _norm_path(p):
    return unicodedata.normalize("NFC", os.path.normcase(os.path.realpath(os.path.abspath(p))).casefold())


def _same_output_path(a, b):
    if _norm_path(a) == _norm_path(b):
        return True
    try:
        if os.path.exists(a) and os.path.exists(b) and os.path.samefile(a, b):
            return True
    except OSError:
        pass
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render a One-Page GDD spec to SVG/HTML.")
    ap.add_argument("spec", help="path to page.json")
    ap.add_argument("--svg", required=True, help="output SVG path")
    ap.add_argument("--html", default="", help="optional output HTML path")
    args = ap.parse_args(argv)
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        for err in exc.errors:
            print("ERROR " + err, file=sys.stderr)
        return 2
    try:
        layout = build_layout(spec)
    except SpecError as exc:
        for err in exc.errors:
            print("ERROR " + err, file=sys.stderr)
        return 1
    if args.html and _same_output_path(args.svg, args.html):
        print("ERROR --svg and --html must point to different files", file=sys.stderr)
        return 2
    for out_path in ([args.svg] + ([args.html] if args.html else [])):
        if _same_output_path(args.spec, out_path):
            print("ERROR output path must not overwrite the input spec: %s" % out_path, file=sys.stderr)
            return 2
    svg = render_svg(spec, layout)
    outputs = [(args.svg, svg)]
    if args.html:
        outputs.append((args.html, render_html(spec, svg, layout)))
    try:
        write_outputs_atomic(outputs)
    except (OSError, UnicodeError) as exc:
        print("ERROR cannot write output: %s" % exc, file=sys.stderr)
        return 2
    print("OK rendered %s%s" % (args.svg, (" and " + args.html) if args.html else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
