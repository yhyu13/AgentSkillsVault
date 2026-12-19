#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a One-Page GDD JSON spec.

Exit codes: 0 valid, 1 contract errors, 2 unreadable input or invalid JSON.
"""
import argparse
import json
import sys

from onepage import SpecError, build_layout, load_spec, validate_spec


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate a One-Page GDD spec (JSON).")
    ap.add_argument("spec", help="path to page.json")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        if args.json:
            print(json.dumps({"ok": False, "errors": exc.errors}, ensure_ascii=False))
        else:
            for err in exc.errors:
                print("ERROR " + err, file=sys.stderr)
        return 2
    errors = validate_spec(spec)
    if errors:
        if args.json:
            print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False))
        else:
            for err in errors:
                print("ERROR " + err, file=sys.stderr)
            print("INVALID: %d error(s)" % len(errors), file=sys.stderr)
        return 1
    layout = build_layout(spec)
    summary = {
        "ok": True,
        "pattern": spec["pattern"],
        "main_elements": len(layout["main"]),
        "page_elements": len(layout["page"]),
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print("OK %s (%d main elements)" % (spec["pattern"], len(layout["main"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
