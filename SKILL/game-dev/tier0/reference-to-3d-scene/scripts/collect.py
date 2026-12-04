# -*- coding: utf-8 -*-
"""Collect a public Bilibili video into evidence: mp4, frames, contact sheet, transcript.

Usage:
  python collect.py <b23.tv|BV url> -o work/BVxxxx [--no-asr] [--model small]

Output:
  source.mp4 / source.m4a / source.meta.json
  frames/f_001.jpg ...            (1 frame / 2 s, 320 px wide)
  contact_0.jpg ...               (5x6 contact sheets)
  transcript.json                 (faster-whisper, CPU int8; skipped if not installed)

Only public videos: a login-gated video raises instead of writing half a result.
"""
import argparse, json, os, re, subprocess, sys, urllib.request
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}
QN = {"best": 80, "720": 64, "480": 32}


def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def curl(url, out):
    exe = "curl.exe" if os.name == "nt" else "curl"
    subprocess.run([exe, "-L", "--fail", "--silent", "--show-error", "-A", UA,
                    "-e", "https://www.bilibili.com/", "-o", str(out), url], check=True)
    if Path(out).stat().st_size < 100_000:
        raise SystemExit("payload too small — probably an error page")
    return Path(out).stat().st_size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--quality", default="best", choices=list(QN))
    ap.add_argument("--no-asr", action="store_true")
    ap.add_argument("--model", default="small")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    req = urllib.request.Request(a.url, headers=HEADERS)
    final = urllib.request.urlopen(req, timeout=30).geturl()
    m = re.search(r"(BV[0-9A-Za-z]{10})", final)
    if not m:
        raise SystemExit("no BV id in %s" % final)
    bvid = m.group(1)

    view = get_json("https://api.bilibili.com/x/web-interface/view?bvid=%s" % bvid)
    if view.get("code") != 0:
        raise SystemExit("view API: %s" % view.get("message"))
    d = view["data"]
    pu = get_json("https://api.bilibili.com/x/player/playurl?bvid=%s&cid=%s&qn=%d&fnval=16&fnver=0&fourk=0"
                  % (bvid, d["cid"], QN[a.quality]))
    if pu.get("code") != 0:
        raise SystemExit("playurl API %s: %s (auth / region / paid, or API shape changed)"
                         % (pu.get("code"), pu.get("message")))
    dash = (pu.get("data") or {}).get("dash") or {}
    vids, auds = dash.get("video") or [], dash.get("audio") or []
    if not vids or not auds:
        raise SystemExit("playurl returned no DASH streams for bvid=%s: auth-required, region-locked, "
                         "or the API shape changed — open the page in a browser to see which" % bvid)

    v = max(vids, key=lambda s: s.get("bandwidth", 0))
    au = max(auds, key=lambda s: s.get("bandwidth", 0))
    vr, ar = out / "video_raw.m4s", out / "audio_raw.m4s"
    curl(v["baseUrl"], vr); curl(au["baseUrl"], ar)
    subprocess.run(["ffmpeg", "-y", "-i", str(vr), "-i", str(ar), "-c", "copy", str(out / "source.mp4")],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-i", str(ar), "-vn", "-c:a", "copy", str(out / "source.m4a")],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    vr.unlink(); ar.unlink()

    meta = {"bvid": bvid, "aid": d["aid"], "cid": d["cid"], "title": d["title"],
            "owner": d["owner"]["name"], "duration_sec": d["duration"], "desc": d["desc"],
            "pubdate": d["pubdate"], "source_url": a.url, "resolved_url": final}
    (out / "source.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    frames = out / "frames"; frames.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(out / "source.mp4"),
                    "-vf", "fps=1/2,scale=320:-1", "-q:v", "3", str(frames / "f_%03d.jpg")], check=True)
    make_contact(frames, out)

    if not a.no_asr:
        try:
            transcribe(out / "source.m4a", out / "transcript.json", a.model)
        except Exception as e:
            print("ASR skipped:", e)
    print("OK", out, json.dumps({"title": meta["title"], "duration": meta["duration_sec"]}, ensure_ascii=False))


def make_contact(frames, out, cols=5, rows=6, tw=320):
    from PIL import Image
    files = sorted(frames.glob("f_*.jpg"))
    if not files:
        return
    sample = Image.open(files[0]); th = int(sample.height * tw / sample.width)
    per = cols * rows
    for page in range((len(files) + per - 1) // per):
        sheet = Image.new("RGB", (cols * tw, rows * th), "white")
        for i, f in enumerate(files[page * per:(page + 1) * per]):
            sheet.paste(Image.open(f).resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
        sheet.save(out / ("contact_%d.jpg" % page), quality=88)


def transcribe(src, dst, model_name):
    import numpy as np
    from faster_whisper import WhisperModel
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-f", "f32le",
                          "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    segs, _ = WhisperModel(model_name, device="cpu", compute_type="int8").transcribe(
        audio, language="zh", beam_size=5, vad_filter=True)
    rows = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segs]
    Path(dst).write_text(json.dumps({"file": str(src), "model": model_name, "segments": rows},
                                    ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
