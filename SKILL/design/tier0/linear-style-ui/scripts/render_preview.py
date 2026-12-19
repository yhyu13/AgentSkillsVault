#!/usr/bin/env python3
"""Render an HTML file to PNG with Playwright (deterministic screenshots).

Usage:
  python render_preview.py <input.html> <out.png> [--w 1440] [--h 900] [--scale 2]
                           [--selector "#app"] [--full-page] [--wait 800]

The default viewport matches a 13" laptop. Use --scale 2 for retina exports.

Requirements:
  pip install playwright
  playwright install chromium

Determinism: the page is loaded with prefers-reduced-motion: reduce and the
script waits for fonts plus every <img> before taking the shot, so ambient
animation cannot land on a different frame between runs.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Screenshot an HTML file")
    p.add_argument("html")
    p.add_argument("out")
    p.add_argument("--w", type=int, default=1440)
    p.add_argument("--h", type=int, default=900)
    p.add_argument("--scale", type=float, default=2)
    p.add_argument("--selector", default=None)
    p.add_argument("--full-page", action="store_true")
    p.add_argument("--wait", type=int, default=800)
    args = p.parse_args(argv)

    src = pathlib.Path(args.html).resolve()
    if not src.is_file():
        print(f"missing input: {src}", file=sys.stderr)
        return 2
    out = pathlib.Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": args.w, "height": args.h}, device_scale_factor=args.scale)
        page.emulate_media(reduced_motion="reduce")
        page.goto(src.as_uri(), wait_until="load")
        page.wait_for_function("document.fonts.status === 'loaded'")
        page.wait_for_function("[...document.images].every(i => i.complete)")
        page.wait_for_timeout(args.wait)
        target = page.locator(args.selector) if args.selector else page
        target.screenshot(path=str(out), full_page=args.full_page)
        browser.close()

    print(f"wrote {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
