#!/usr/bin/env python3
"""Validate an Ink Studio PNG: exists, size, dimensions, foreground ratio, palette.

Unique colors are not palette colors: dithering, shading and the downscale
all add colors. The check counts *dominant* colors (share >= 0.5%) and leaves
the raw count as information only.

Exit codes: 0 pass, 1 fail, 2 cannot read.
"""
import argparse
import json
import os
import sys
import warnings
from collections import Counter

warnings.filterwarnings("ignore", category=DeprecationWarning)

try:
    from PIL import Image
except ImportError:
    print("check_render: Pillow >= 9.1 is required (pip install 'pillow>=9.1')", file=sys.stderr)
    sys.exit(2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--min-bytes", type=int, default=5000)
    ap.add_argument("--min-side", type=int, default=600)
    ap.add_argument("--min-fg", type=float, default=0.03)
    ap.add_argument("--max-fg", type=float, default=0.60)
    ap.add_argument("--max-dominant", type=int, default=32,
                    help="fail if more than N colors each cover >= 0.5%%")
    ap.add_argument("--max-colors", type=int, default=0,
                    help="optional hard cap on raw unique colors; 0 disables")
    args = ap.parse_args()

    if not os.path.isfile(args.path):
        print(json.dumps({"ok": False, "reason": "missing", "path": args.path}))
        return 1
    size = os.path.getsize(args.path)
    if size < args.min_bytes:
        print(json.dumps({"ok": False, "reason": "too-small", "bytes": size}))
        return 1

    try:
        im = Image.open(args.path).convert("RGB")
    except Exception as exc:
        print(json.dumps({"ok": False, "reason": "unreadable", "error": str(exc)}))
        return 2

    w, h = im.size
    if min(w, h) < args.min_side:
        print(json.dumps({"ok": False, "reason": "dimensions", "width": w, "height": h}))
        return 1

    small = im.resize((min(w, 200), min(h, 200)), Image.Resampling.NEAREST)
    px = list(small.getdata())
    border = [small.getpixel((x, 0)) for x in range(small.width)]
    border += [small.getpixel((x, small.height - 1)) for x in range(small.width)]
    border += [small.getpixel((0, y)) for y in range(small.height)]
    border += [small.getpixel((small.width - 1, y)) for y in range(small.height)]
    bg = Counter(border).most_common(1)[0][0]
    fg = sum(1 for p in px if p != bg) / len(px)

    counts = Counter(px)
    total = len(px)
    dominant = sum(1 for c, n in counts.items() if n / total >= 0.005)

    problems = []
    if not (args.min_fg <= fg <= args.max_fg):
        problems.append("foreground-ratio")
    if dominant > args.max_dominant:
        problems.append("too-many-dominant-colors")
    if args.max_colors and len(counts) > args.max_colors:
        problems.append("too-many-raw-colors")

    result = {
        "ok": not problems,
        "path": os.path.abspath(args.path),
        "bytes": size,
        "width": w,
        "height": h,
        "background": "#%02x%02x%02x" % bg,
        "foreground_ratio": round(fg, 3),
        "dominant_colors": dominant,
        "unique_colors": len(counts),
        "problems": problems,
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
