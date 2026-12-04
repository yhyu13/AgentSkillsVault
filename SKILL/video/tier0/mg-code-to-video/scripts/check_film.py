#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify a code-rendered film against the output contract.

    python check_film.py video.mp4 [--expect-duration 10] [--width 1920]
                          [--height 1080] [--fps 30] [--lufs -14]
                          [--peak -1] [--json out.json] [--allow-black]
                          [--allow-black-head N] [--allow-black-tail N]

Exit codes
  0  every hard check passed
  1  at least one hard check failed
  2  wrong usage or the file cannot be probed

What it checks (machine-checkable):
  * file exists and is not a zero-byte / error-page payload
  * video stream, width, height, frame rate, duration (within one frame)
  * audio stream, 48 kHz, two channels
  * integrated loudness and true peak (ebur128)
  * black frames (blackdetect); any black segment is a failure unless --allow-black
  * long frozen spans before the end hold (freezedetect); a final hold is allowed

It does NOT judge whether the film is good. Use references/review-rubric.md.
"""
import argparse
import json
import os
import re
import subprocess
import sys

FPS_TOL = 0.05
LUFS_TOL = 1.0
PEAK_TOL = 0.10


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def probe(path):
    code, out = run(["ffprobe", "-v", "error", "-print_format", "json",
                     "-show_format", "-show_streams", path])
    if code != 0:
        raise SystemExit("ffprobe failed on %s:\n%s" % (path, out[-800:]))
    return json.loads(out)


def rate(s):
    if not s or "/" not in s:
        return 0.0
    a, b = s.split("/", 1)
    try:
        return float(a) / float(b) if float(b) else 0.0
    except ValueError:
        return 0.0


def loudness(path):
    code, out = run(["ffmpeg", "-nostats", "-hide_banner", "-i", path,
                     "-filter_complex", "ebur128=peak=true", "-f", "null", "-"])
    # The final summary block is what we want; earlier frames print running values.
    i_vals = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", out)
    peaks = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", out)
    return (float(i_vals[-1]) if i_vals else None,
            float(peaks[-1]) if peaks else None, out)


def black_segments(path):
    code, out = run(["ffmpeg", "-hide_banner", "-i", path, "-vf",
                     "blackdetect=d=0.1:pix_th=0.10", "-an", "-f", "null", "-"])
    segs = []
    for m in re.finditer(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)", out):
        segs.append((float(m.group(1)), float(m.group(2))))
    return segs


def frozen_segments(path, fps):
    """Runs of byte-identical consecutive frames.

    freezedetect's noise threshold is per frame-pair; a legitimate slow camera
    push can stay under it for seconds. What this gate actually cares about is
    a repeated frame, so compare frame hashes instead.
    """
    code, out = run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0",
                     "-f", "framemd5", "-"])
    hashes = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 6:
            hashes.append(parts[-1])
    runs = []
    start = 0
    for i in range(1, len(hashes) + 1):
        if i == len(hashes) or hashes[i] != hashes[start]:
            n = i - start
            if n >= 2:
                runs.append((start / fps, (i - 1) / fps, n / fps))
            start = i
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--expect-duration", type=float, default=10.0)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--peak", type=float, default=-1.0)
    ap.add_argument("--json", default="")
    ap.add_argument("--allow-black", action="store_true",
                    help="accept black segments (for films whose concept is black)")
    ap.add_argument("--allow-black-head", type=float, default=0.0,
                    help="accept a black segment that ends within N seconds of the start")
    ap.add_argument("--allow-black-tail", type=float, default=0.0,
                    help="accept a black segment that starts within N seconds of the end")
    args = ap.parse_args()

    if not os.path.isfile(args.video):
        print("MISSING %s" % args.video)
        return 2
    size = os.path.getsize(args.video)
    if size < 100_000:
        print("TOO SMALL %s (%d bytes) — likely an error page or an empty render"
              % (args.video, size))
        return 2

    info = probe(args.video)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v:
        print("FAIL no video stream")
        return 1

    duration = float(info.get("format", {}).get("duration") or v.get("duration") or 0)
    fps = rate(v.get("r_frame_rate") or v.get("avg_frame_rate"))
    width, height = int(v.get("width") or 0), int(v.get("height") or 0)
    frame_tol = 1.0 / max(args.fps, 1.0) + 0.02

    lu, peak, _ = loudness(args.video)
    blacks = black_segments(args.video)
    freezes = [s for s in frozen_segments(args.video, args.fps)
               if s[2] >= 0.5]

    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    add("duration", abs(duration - args.expect_duration) <= frame_tol,
        "%.3f s (target %.3f ± %.3f)" % (duration, args.expect_duration, frame_tol))
    add("resolution", (width, height) == (args.width, args.height),
        "%dx%d (target %dx%d)" % (width, height, args.width, args.height))
    add("fps", abs(fps - args.fps) <= FPS_TOL,
        "%.3f fps (target %.3f)" % (fps, args.fps))
    add("audio stream", a is not None,
        "present" if a else "missing")
    if a:
        sr = int(a.get("sample_rate") or 0)
        ch = int(a.get("channels") or 0)
        add("audio format", sr == 48000 and ch == 2,
            "%d Hz, %d ch (target 48000 Hz, 2 ch)" % (sr, ch))
    add("loudness", lu is not None and abs(lu - args.lufs) <= LUFS_TOL,
        ("%.1f LUFS (target %.1f ± %.1f)" % (lu, args.lufs, LUFS_TOL))
        if lu is not None else "not measured")
    add("true peak", peak is not None and peak <= args.peak + PEAK_TOL,
        ("%.1f dBFS (limit %.1f)" % (peak, args.peak))
        if peak is not None else "not measured")

    bad_black = [] if args.allow_black else [
        s for s in blacks
        if s[1] - s[0] >= 0.08
        and not (s[1] <= args.allow_black_head + 0.05)
        and not (s[0] >= duration - args.allow_black_tail - 0.05)]
    add("black frames", not bad_black,
        "none" if not bad_black else "segments " + ", ".join(
            "%.2f-%.2fs" % s for s in bad_black))

    # A held end frame is intentional. Only a long freeze before the last 2 s fails.
    # A held black head/tail is both a black segment and a run of identical
    # frames; if the user accepted that window, do not fail it as a freeze.
    early = [s for s in freezes
             if s[0] < max(0.0, duration - 2.0) and s[2] >= 1.0
             and not (s[1] <= args.allow_black_head + 0.05)
             and not (s[0] >= duration - args.allow_black_tail - 0.05)]
    add("frozen spans", not early,
        "none" if not freezes else "segments " + ", ".join(
            "%.2f-%.2fs" % (s[0], s[1]) for s in freezes))

    ok = all(c["ok"] for c in checks)
    print("\n%s  %s" % ("PASS" if ok else "FAIL", os.path.basename(args.video)))
    print("%-14s %-6s %s" % ("check", "state", "detail"))
    for c in checks:
        print("%-14s %-6s %s" % (c["check"], "ok" if c["ok"] else "FAIL", c["detail"]))
    if blacks:
        print("black segments: " + ", ".join("%.2f-%.2fs" % s for s in blacks))
    if freezes:
        print("frozen segments: " + ", ".join(
            "%.2f-%.2fs" % (s[0], s[1] if s[1] is not None else s[0] + (s[2] or 0))
            for s in freezes))
    print("bytes=%d" % size)

    if args.json:
        payload = {
            "video": os.path.abspath(args.video),
            "bytes": size,
            "duration": duration,
            "width": width,
            "height": height,
            "fps": round(fps, 3),
            "loudness_lufs": lu,
            "true_peak_dbfs": peak,
            "black_segments": blacks,
            "frozen_segments": freezes,
            "checks": checks,
            "pass": ok,
        }
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print("json -> %s" % args.json)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
