#!/usr/bin/env python3
"""Browser-level layout assertions for a Linear-style page.

The static linter cannot see computed layout. This script loads the page in
Chromium at desktop and mobile sizes and checks the things that actually broke
in real deliveries: shell size, horizontal overflow, hidden rails, group rules
and progress semantics.

Usage:
  python audit_layout.py <file.html> [--shots <dir>]

Requires: pip install playwright && playwright install chromium
Exit: 0 all pass, 1 any assertion failed.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright


def run(page, label: str) -> list[tuple[bool, str]]:
    checks: list[tuple[bool, str]] = []

    def add(ok: bool, msg: str) -> None:
        checks.append((bool(ok), msg))

    shell = page.locator(".shell")
    if shell.count() and label == "desktop":
        box = shell.first.bounding_box()
        add(box is not None and abs(box["width"] - 1300) <= 2, f"shell width 1300 (got {box and round(box['width'])} )")
        add(box is not None and abs(box["height"] - 760) <= 2, f"shell height 760 (got {box and round(box['height'])} )")

    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    add(overflow == 0, f"no horizontal overflow (got {overflow}px)")

    if page.locator(".rail-left").count():
        display = page.eval_on_selector(".rail-left", "e => getComputedStyle(e).display")
        if label == "mobile":
            add(display == "none", f"left rail hidden on mobile (got {display})")
        else:
            add(display != "none", f"left rail visible on desktop (got {display})")

    if page.locator(".topbar").count():
        wrap = page.eval_on_selector(".topbar", "e => e.scrollWidth > e.clientWidth + 1")
        add(not wrap, "top bar does not wrap")

    if page.locator(".group .line").count():
        widths = page.eval_on_selector_all(".group .line", "els => els.map(e => e.getBoundingClientRect().width)")
        add(all(w > 0 for w in widths), f"group rules have width ({[round(w) for w in widths]})")

    if page.locator(".progress").count():
        roles = page.eval_on_selector_all(".progress", "els => els.map(e => e.getAttribute('role'))")
        add(all(r == "progressbar" for r in roles), f"progress roles present ({roles})")
        widths = page.eval_on_selector_all(".progress", "els => els.map(e => e.getBoundingClientRect().width)")
        add(all(w > 80 for w in widths), f"progress bars are readable ({[round(w) for w in widths]})")

    if label == "mobile":
        for sel, minimum in ((".btn-primary", 44), (".bell", 44)):
            if page.locator(sel).count():
                box = page.locator(sel).first.bounding_box()
                if box is None:
                    add(True, f"{sel} hidden in this viewport (ok)")
                else:
                    add(box["height"] >= minimum, f"{sel} height >= {minimum} (got {round(box['height'])})")
        rows = page.eval_on_selector_all(".task", """els => els.map(e => {
          const b = e.querySelector('.body'); const r = e.querySelector('.right');
          if (!b || !r) return {ok: true};
          const bb = b.getBoundingClientRect(), rr = r.getBoundingClientRect();
          return {ok: rr.top >= bb.bottom - 2 && rr.width > 100, top: Math.round(rr.top), bottom: Math.round(bb.bottom)};
        })""")
        add(all(r["ok"] for r in rows), f"task progress wraps below the title ({rows})")

    return checks


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--shots", default=None)
    args = ap.parse_args(argv)

    src = pathlib.Path(args.html).resolve()
    if not src.is_file():
        print(f"missing input: {src}", file=sys.stderr)
        return 1
    shots = pathlib.Path(args.shots) if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    failures = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for label, w, h in (("desktop", 1440, 900), ("mobile", 390, 844)):
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            page.emulate_media(reduced_motion="reduce")
            page.goto(src.as_uri(), wait_until="load")
            page.wait_for_function("document.fonts.status === 'loaded'")
            page.wait_for_function("[...document.images].every(i => i.complete)")
            page.wait_for_timeout(200)
            print(f"\n[{label}] {w}x{h}")
            for ok, msg in run(page, label):
                print(("PASS  " if ok else "FAIL  ") + msg)
                if not ok:
                    failures += 1
            if shots:
                page.screenshot(path=str(shots / f"{label}.png"), full_page=(label == "mobile"))
            page.close()
        browser.close()

    print(f"\n{failures} failed assertion(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
