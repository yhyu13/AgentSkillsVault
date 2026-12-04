# -*- coding: utf-8 -*-
"""Append one entry to the model skill library. All three fields are required.

    python library_add.py references/library/props.md \
        --family prop --scope "..." --judgement "..." --guessed "..."
"""
import argparse
import datetime
import os
import sys


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--family", required=True)
    ap.add_argument("--scope", required=True)
    ap.add_argument("--judgement", required=True)
    ap.add_argument("--guessed", required=True)
    ap.add_argument("--model", default="")
    args = ap.parse_args(argv)
    for name in ("family", "scope", "judgement", "guessed", "model"):
        value = getattr(args, name)
        if name != "model" and not value.strip():
            print("LIBRARY FAIL: --%s is empty" % name)
            return 1
        if chr(10) in value or chr(13) in value:
            print("LIBRARY FAIL: --%s must be one line" % name)
            return 1
        if value.lstrip().startswith("#") or value.lstrip().startswith("-"):
            print("LIBRARY FAIL: --%s must not start with # or -" % name)
            return 1
    today = datetime.date.today().isoformat()
    os.makedirs(os.path.dirname(os.path.abspath(args.path)) or ".", exist_ok=True)
    exists = os.path.exists(args.path)
    with open(args.path, "a", encoding="utf-8") as fh:
        if not exists:
            fh.write("# %s library\n\n" % args.family)
        fh.write("## %s · %s\n\n" % (today, args.family))
        fh.write("- model: %s\n" % (args.model or "(unspecified)"))
        fh.write("- scope: %s\n" % args.scope.strip())
        fh.write("- judgement: %s\n" % args.judgement.strip())
        fh.write("- guessed wrong: %s\n\n" % args.guessed.strip())
    print("LIBRARY APPENDED: %s" % args.path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
