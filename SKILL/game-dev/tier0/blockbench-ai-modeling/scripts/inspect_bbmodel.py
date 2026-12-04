# -*- coding: utf-8 -*-
"""Print mechanical facts about a .bbmodel or Bedrock .geo.json.

    python inspect_bbmodel.py model.bbmodel
    python inspect_bbmodel.py model.bbmodel --json
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbcore


def summarize(rep):
    lines = []
    lines.append("file        %s" % os.path.basename(rep["path"]))
    lines.append("kind        %s (%s)" % (rep["kind"], rep["format"]))
    lines.append("cubes       %d    groups %d    depth %d" % (rep["cubes"], rep["groups"], rep["max_depth"]))
    lines.append("texture     %sx%s  (%d texture(s))" % (rep["texture_size"][0], rep["texture_size"][1], rep["textures"]))
    lines.append("faces       %d    with uv %d" % (rep["faces"], rep["faces_with_uv"]))
    lines.append("animation   %d clip(s), %d loop(s), %d closed, rigged groups %d" % (
        rep["animations"], rep["loops"], rep["loops_closed"], rep["rigged_groups"]))
    if rep["mirror"].get("score") is not None:
        lines.append("mirror      %.1f/10 over %d pair(s)" % (rep["mirror"]["score"], rep["mirror"]["pairs"]))
    else:
        lines.append("mirror      not applicable (no *_left / *_right groups)")
    problems = [
        ("unparented cubes", rep["unparented"]),
        ("off-grid coords", rep["off_grid"]),
        ("zero-size cubes", rep["zero_size"]),
        ("inverted cubes", rep["inverted"]),
        ("faces without uv", rep["missing_uv"]),
        ("faces without texture", rep["missing_texture"]),
        ("uv out of bounds", rep["uv_out_of_bounds"]),
        ("loops not closed", rep["loops_open"]),
    ]
    for label, items in problems:
        if items:
            preview = ", ".join(str(x) for x in items[:5])
            lines.append("PROBLEM     %s: %d (%s%s)" % (label, len(items), preview, " ..." if len(items) > 5 else ""))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        rep = bbcore.inspect(args.model)
    except Exception as exc:
        print("INSPECT FAIL: %s" % exc)
        return 1
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(summarize(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
