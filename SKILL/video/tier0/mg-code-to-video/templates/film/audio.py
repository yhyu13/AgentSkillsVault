#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A deterministic starter soundtrack: 48 kHz stereo WAV, same length as the film.

Replace it with real music when you have it. The point of this file is that the
picture and the sound share one cue sheet and one duration from the first minute.

    python audio.py [--duration 10] [--out out/audio.wav]

cues.json (optional):
    {"duration": 10, "cues": [{"t": 2.0, "kind": "click"}, ...]}
"""
import argparse
import json
import os
import wave

import numpy as np

SR = 48000
rng = np.random.default_rng(7)


def env_exp(n, rate):
    return np.exp(-rate * np.arange(n) / SR)


def add(buf, sig, at):
    i = int(round(at * SR))
    if i >= buf.shape[1]:
        return
    n = min(len(sig), buf.shape[1] - i)
    buf[:, i:i + n] += sig[:n]


def pluck(freq, dur=0.45):
    n = int(SR * dur)
    t = np.arange(n) / SR
    tone = (np.sin(2 * np.pi * freq * t) * 0.7 +
            np.sin(2 * np.pi * freq * 2 * t) * 0.2 +
            np.sin(2 * np.pi * freq * 3 * t) * 0.08)
    return tone * env_exp(n, 9.0) * 0.22


def kick():
    n = int(SR * 0.22)
    t = np.arange(n) / SR
    f = 95 * np.exp(-22 * t) + 42
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 18.0) * 0.5


def click():
    n = int(SR * 0.035)
    return rng.standard_normal(n) * env_exp(n, 90.0) * 0.10


def whoosh(dur=0.6):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    # one-pole low-pass, opening then closing
    out = np.zeros(n)
    a = 0.02 + 0.18 * np.sin(np.pi * t / dur)
    for i in range(1, n):
        out[i] = out[i - 1] + a[i] * (noise[i] - out[i - 1])
    return out * np.sin(np.pi * t / dur) ** 2 * 0.12


def scale_note(i):
    # C major pentatonic around C4
    freqs = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25]
    return freqs[i % len(freqs)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--out", default="out/audio.wav")
    args = ap.parse_args()

    cues = {"duration": 10.0, "cues": []}
    if os.path.exists("cues.json"):
        with open("cues.json", encoding="utf-8") as f:
            cues = json.load(f)
    dur = args.duration or float(cues.get("duration", 10.0))
    n = int(round(dur * SR))
    buf = np.zeros((2, n), dtype=np.float64)

    # pad: slow-attack chord, low in the mix
    t = np.arange(n) / SR
    pad = (np.sin(2 * np.pi * 130.81 * t) + 0.8 * np.sin(2 * np.pi * 164.81 * t) +
           0.7 * np.sin(2 * np.pi * 196.00 * t) + 0.5 * np.sin(2 * np.pi * 261.63 * t))
    pad *= np.minimum(1.0, t / 1.2) * np.minimum(1.0, (dur - t) / 1.0) * 0.035
    buf[0] += pad
    buf[1] += pad

    # plucks every half second
    for i, at in enumerate(np.arange(0.25, dur - 0.4, 0.5)):
        add(buf, pluck(scale_note(i)), at)

    # pulse on the beat
    for at in np.arange(0.0, dur - 0.2, 1.0):
        add(buf, kick(), at)

    # cue hits
    for c in cues.get("cues", []):
        at = float(c.get("t", 0))
        kind = c.get("kind", "click")
        if kind == "whoosh":
            add(buf, whoosh(), max(0.0, at - 0.3))
        elif kind == "hit":
            sig = pluck(scale_note(0), 0.8) * 1.4
            c = click()
            sig[:len(c)] += c
            add(buf, sig, at)
        else:
            add(buf, click(), at)

    peak = float(np.max(np.abs(buf))) or 1.0
    buf = buf / peak * 0.85
    pcm = np.clip(buf.T, -1.0, 1.0)
    pcm = (pcm * 32767).astype(np.int16)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    raw = args.out + ".raw.wav"
    with wave.open(raw, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())

    # Two-pass loudness: the checker wants -14 LUFS integrated and <= -1 dBTP.
    import json as _json
    import re as _re
    import subprocess

    def measure(path):
        cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
               "loudnorm=I=-14:TP=-1.2:LRA=11:print_format=json",
               "-f", "null", "-"]
        p = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        m = _re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, _re.S)
        return _json.loads(m.group(0)) if m else None

    m = measure(raw)
    filt = "loudnorm=I=-14:TP=-1.2:LRA=11"
    if m:
        filt += (":measured_I=%s:measured_TP=%s:measured_LRA=%s"
                 ":measured_thresh=%s:offset=%s:linear=true"
                 % (m.get("input_i"), m.get("input_tp"), m.get("input_lra"),
                    m.get("input_thresh"), m.get("target_offset")))
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw,
           "-af", filt, "-ar", str(SR), "-c:a", "pcm_s16le", args.out]
    def measure_out(path):
        p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path,
                            "-filter_complex", "ebur128=peak=true",
                            "-f", "null", "-"],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        iv = _re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", p.stderr)
        pv = _re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", p.stderr)
        return (float(iv[-1]) if iv else None, float(pv[-1]) if pv else None)

    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    ok = proc.returncode == 0 and os.path.exists(args.out)
    if ok:
        lu, pk = measure_out(args.out)
        # Linear mode can miss the target when the true-peak ceiling blocks the
        # needed gain (short beds are the usual case). Fall back to dynamic mode.
        if lu is None or abs(lu + 14.0) > 1.0:
            dyn = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw,
                   "-af", "loudnorm=I=-14:TP=-1.2:LRA=11", "-ar", str(SR),
                   "-c:a", "pcm_s16le", args.out]
            p2 = subprocess.run(dyn, capture_output=True, text=True,
                                encoding="utf-8", errors="replace")
            ok = p2.returncode == 0 and os.path.exists(args.out)
            lu, pk = measure_out(args.out) if ok else (None, None)
        if ok:
            os.remove(raw)
            lu_s = "%.1f" % lu if lu is not None else "n/a"
            pk_s = "%.1f" % pk if pk is not None else "n/a"
            print("%s  %.3f s  %d Hz stereo  measured %s LUFS / %s dBFS"
                  % (args.out, dur, SR, lu_s, pk_s))
            if lu is None or abs(lu + 14.0) > 1.0:
                print("WARN loudness is outside -14 ±1 LUFS; shorten the bed or "
                      "lower the true-peak ceiling, then re-measure.")
        else:
            # The dynamic pass failed: keep the peak-normalised bed that was
            # actually written, instead of pointing at a file that no longer exists.
            if os.path.exists(raw):
                os.replace(raw, args.out)
            print("%s  %.3f s  %d Hz stereo  WARN loudnorm failed; "
                  "wrote peak-normalised bed" % (args.out, dur, SR))
    else:
        os.replace(raw, args.out)
        print("%s  %.3f s  %d Hz stereo  peak 0.85 (loudnorm unavailable)"
              % (args.out, dur, SR))


if __name__ == "__main__":
    main()
