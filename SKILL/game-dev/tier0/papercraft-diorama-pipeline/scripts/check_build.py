#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run the papercraft capture and turn it into a small machine-checkable verdict.

Usage:
    python scripts/check_build.py <project-root> [--page examples/spring-garden/index.html]
                                  [--shots overview] [--out examples/spring-garden/frames]
                                  [--min-cards 100] [--measure] [--json qa/check_build.json]

Checks, in order:
  1. `capture.py` exits 0 (a page error, a clipping hero, or a broken walk is a failure).
  2. Every expected output exists: PNGs are not blank (Pillow; byte-size floor as fallback); MP4s have a
     duration > 0 via ffprobe.
  3. Standing cards in frame >= --min-cards (density smoke test, not a quality gate).
  4. Optional `measure.py` runs on a frame this run just wrote (overview when captured, else the first
   frame shot) — never on a checked-in image.

Exit 0 = capture/PNG/density passed; 1 = one of those failed; 2 = usage/setup error. `measure` WARNs do
not fail the build, because measure is a gate, not proof: read the WARN lines.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAPTURE = HERE / "vendor" / "capture.py"
MEASURE = HERE / "vendor" / "measure.py"


def run(cmd, cwd):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    p = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout


def planned_file(shot):
    """Replicate capture.py's plan() file name for one shot."""
    name = None
    body = shot
    if ":" in shot.split("=")[0]:
        name, body = shot.split(":", 1)
    key, _, arg = body.partition("=")
    if key in ("overview", "midrise", "test", "key", "walk", "hold"):
        return (name or key) + ".png", "frame"
    if key == "mood":
        return (name or f"mood-{arg}") + ".png", "frame"
    if key == "look":
        v = [float(t) for t in arg.split(",")]
        return (name or "look-" + "_".join(f"{t:g}" for t in v[:2])) + ".png", "frame"
    if key == "spot":
        sp = arg.partition(",")[0]
        return (name or f"spot-{sp}") + ".png", "frame"
    if key == "at":
        x, z = [float(t) for t in arg.split(",")]
        return (name or f"at-{x:g}_{z:g}") + ".png", "frame"
    if key == "time":
        sec = float(arg.split(",")[0] or 0)
        return (name or f"time-{sec:g}") + ".png", "frame"
    if key in ("timeline", "video", "route"):
        return (name or key) + ".mp4", "video"
    return (name or key) + ".png", "frame"


def png_ok(path):
    if not path.is_file() or path.stat().st_size < 20_000:
        return False, "missing or under 20 KB"
    try:
        from PIL import Image, ImageStat
        im = Image.open(path).convert("RGB")
        spread = max(ImageStat.Stat(im).stddev)
        return spread > 3.0, f"stddev {spread:.2f}, {im.width}x{im.height}"
    except Exception as e:
        return False, f"Pillow unavailable ({e}); cannot prove the PNG is not blank"


def video_ok(path):
    if not path.is_file() or path.stat().st_size < 50_000:
        return False, "missing or under 50 KB"
    try:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                       "-of", "csv=p=0", str(path)], text=True).strip()
        d = float(out)
        return d > 0, f"{d:.2f} s, {path.stat().st_size} bytes"
    except Exception as e:
        return False, f"ffprobe failed: {e}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--page", default="examples/spring-garden/index.html")
    ap.add_argument("--shots", nargs="+", default=["overview"])
    ap.add_argument("--out", default="frames")
    ap.add_argument("--min-cards", type=int, default=100)
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--json", default="qa/check_build.json")
    a = ap.parse_args()

    project = Path(a.project).expanduser().resolve()
    page = project / a.page
    if not page.is_file():
        sys.exit(f"check_build: page not found: {page}")
    if not CAPTURE.is_file():
        sys.exit(f"check_build: capture.py not found at {CAPTURE}")

    cmd = [sys.executable, str(CAPTURE), ".", "--page", a.page, *a.shots, "--out", a.out]
    code, out = run(cmd, project)
    print(out.rstrip())
    ledger = {"generated_at": dt.datetime.now().isoformat(timespec="seconds"),
              "project": str(project), "page": a.page, "shots": a.shots,
              "out": str(project / a.out), "capture_exit": code, "checks": []}

    if code != 0:
        ledger["ok"] = False
        ledger["checks"].append({"name": "capture", "ok": False, "detail": f"exit {code}"})
        _finish(ledger, a.json, 1)

    cards = None
    m = re.search(r"(\d+)\s+standing cards in frame", out)
    if m:
        cards = int(m.group(1))
    build = None
    m = re.search(r"build (\d+) ms", out)
    if m:
        build = int(m.group(1))
    ledger["build_ms"] = build
    ledger["standing_cards"] = cards
    pm = re.search(r"pieces (\d+)", out)
    ledger["pieces"] = int(pm.group(1)) if pm else None

    ok_all = True
    for shot in a.shots:
        fname, kind = planned_file(shot)
        path = project / a.out / fname
        good, detail = (video_ok(path) if kind == "video" else png_ok(path))
        ledger["checks"].append({"name": f"{kind}:{fname}", "ok": good,
                                 "path": str(path.resolve()), "detail": detail})
        ok_all = ok_all and good

    if cards is not None:
        good = cards >= a.min_cards
        ledger["checks"].append({"name": "density", "ok": good, "detail": f"{cards} cards >= {a.min_cards}"})
        ok_all = ok_all and good

    if a.measure:
        frame_shots = [sh for sh in a.shots if planned_file(sh)[1] == "frame"]
        png = None
        for sh in frame_shots:
            fn, _ = planned_file(sh)
            if fn == "overview.png":
                png = project / a.out / fn
                break
        if png is None and frame_shots:
            png = project / a.out / planned_file(frame_shots[0])[0]
        if png is None or not png.is_file():
            ledger["measure"] = {"ok": False, "detail": "no frame shot in --shots, or its PNG is missing; cannot measure"}
            ok_all = False
        else:
            code2, out2 = run([sys.executable, str(MEASURE), str(png)], project)
            rows = [ln for ln in out2.splitlines() if not ln.lstrip().startswith("=>")]
            m = re.search(r"=>\s*(\d+)\s*PASS,\s*(\d+)\s*WARN", out2)
            passed = int(m.group(1)) if m else len(re.findall(r"\bPASS\b", "\n".join(rows)))
            warned = int(m.group(2)) if m else len(re.findall(r"\bWARN\b", "\n".join(rows)))
            ledger["measure"] = {"exit": code2, "png": str(png.resolve()), "pass": passed, "warn": warned,
                                 "ok": code2 == 0,
                                 "warn_lines": [ln.strip() for ln in out2.splitlines()
                                                if "WARN" in ln and not ln.lstrip().startswith("=>")]}
            if code2 != 0:
                ok_all = False
                ledger["checks"].append({"name": "measure", "ok": False, "detail": f"measure.py exit {code2}"})
            print(out2.rstrip())

    ledger["ok"] = bool(ok_all)
    _finish(ledger, a.json, 0 if ok_all else 1)


def _finish(ledger, json_path, code):
    print(json.dumps(ledger, ensure_ascii=False, indent=2))
    p = Path(json_path)
    if not p.is_absolute():
        p = Path(ledger["project"]) / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ledger: {p.resolve()}")
    sys.exit(code)


if __name__ == "__main__":
    main()
