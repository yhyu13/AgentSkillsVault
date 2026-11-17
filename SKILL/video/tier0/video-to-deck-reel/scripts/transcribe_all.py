#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Chunked Chinese transcription driver with resume.

Usage:
    python transcribe_all.py source/source.mp4 source/transcript [--model large-v3] [--chunk 115]
    python transcribe_all.py source/source.mp4 source/transcript --engine funasr

Why chunk: one 20-minute pass through a large model can be killed by the OS
without a traceback, and a kill loses everything. 115-second chunks keep memory
flat and let a rerun continue after `chunk_03.txt` instead of from zero.

Resume rule: a chunk file is skipped only when an `.asr_manifest.json` in the
output dir matches the current (engine, model, prompt, chunk size, source size):
chunks written by another engine or model are not the same transcript, and
mixing whisper chunks with funasr chunks produces a file that reads fine and is
wrong. A zero-byte file (crash mid-write) is always rewritten. The final transcript
is assembled from the files on disk, in filename order, never from an in-memory
list, so an interrupted run can be resumed by simply running the command again.

--engine funasr is forwarded to transcribe_zh.py for every chunk. Chunk files
written by either engine have the same line format, so resume works across a
switch: delete the chunk files if the old ones came from a different engine.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LINE = re.compile(r"^\[(\d{2}):(\d{2})-(\d{2}):(\d{2})\]\s*(.*)$")


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def duration(src):
    """Read the container header. The progress line prints time=N/A on some builds."""
    p = subprocess.run([ffmpeg(), "-i", src], stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE, universal_newlines=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", p.stderr)
    if not m:
        raise SystemExit("cannot read duration of %s" % src)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def build_chunks(src, outdir, size):
    total = duration(src)
    n = int(-(-total // size))
    paths = []
    for i in range(n):
        p = os.path.join(outdir, "audio_%02d.mp3" % (i + 1))
        paths.append(p)
        if os.path.exists(p) and os.path.getsize(p) > 4096:
            continue
        subprocess.check_call(
            [ffmpeg(), "-y", "-v", "error", "-ss", str(i * size),
             "-t", str(size), "-i", src, "-ac", "1", "-ar", "16000",
             "-b:a", "64k", p])
    return paths, total, n


def manifest_for(args, total):
    return {
        "engine": args.engine,
        "model": args.model if args.engine == "whisper" else "paraformer-zh",
        "prompt": args.prompt or "",
        "chunk": args.chunk,
        "accept_lang": args.accept_lang,
        "source_size": os.path.getsize(args.src),
        "source_seconds": round(total, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("outdir")
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--chunk", type=float, default=115.0)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--accept-lang", default="zh")
    ap.add_argument("--engine", default="whisper", choices=("whisper", "funasr"),
                    help="forwarded to transcribe_zh.py")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    paths, total, n = build_chunks(args.src, args.outdir, args.chunk)

    stamp_path = os.path.join(args.outdir, ".asr_manifest.json")
    want = manifest_for(args, total)
    have = None
    if os.path.exists(stamp_path):
        try:
            have = json.load(open(stamp_path, encoding="utf-8"))
        except ValueError:
            have = None
    if have != want:
        stale = [f for f in os.listdir(args.outdir) if re.match(r"chunk_\d+\.txt$", f)]
        if stale:
            print("asr: 转写设置变了（%s -> %s），丢弃 %d 个旧 chunk"
                  % (have and have.get("engine", "?"), want["engine"], len(stale)))
            for f in stale:
                os.remove(os.path.join(args.outdir, f))
        with open(stamp_path, "w", encoding="utf-8") as f:
            json.dump(want, f, ensure_ascii=False, indent=1)

    for i, p in enumerate(paths):
        dst = os.path.join(args.outdir, "chunk_%02d.txt" % (i + 1))
        if os.path.exists(dst) and os.path.getsize(dst) > 20 and not args.force:
            print("skip %s" % dst)
            continue
        cmd = [sys.executable, os.path.join(HERE, "transcribe_zh.py"),
               p, dst, "--model", args.model,
               "--offset", str(i * args.chunk),
               "--engine", args.engine]
        if args.prompt:
            cmd += ["--prompt", args.prompt]
        if args.accept_lang != "zh":
            cmd += ["--accept-lang", args.accept_lang]
        subprocess.check_call(cmd)
        if not os.path.exists(dst) or os.path.getsize(dst) <= 20:
            raise SystemExit("chunk %d produced no text; stop before assembling" % (i + 1))

    merged = []
    for i in range(n):
        f = os.path.join(args.outdir, "chunk_%02d.txt" % (i + 1))
        if not os.path.exists(f) or os.path.getsize(f) <= 20:
            raise SystemExit("missing chunk %s" % f)
        merged.append(open(f, encoding="utf-8").read().strip())

    body = "\n".join(merged) + "\n"
    out = os.path.join(args.outdir, "transcript_clean.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write(body)

    lines = [l for l in body.splitlines() if LINE.match(l)]
    chars = sum(len(LINE.match(l).group(5)) for l in lines)
    print("OK %s lines=%d chars=%d total=%.1fs chunks=%d"
          % (out, len(lines), chars, total, n))


if __name__ == "__main__":
    main()
