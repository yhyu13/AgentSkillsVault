"""Check media, time coverage and findings for a same-window review record."""

import argparse
import hashlib
import json
import math
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path


VIDEO = {".mp4", ".webm", ".mov", ".mkv", ".gif"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp"}
FINDINGS = {"pass", "fail", "unknown"}


def nonempty(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value.strip()


def timestamp(value, label):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{label} must be a number in seconds")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{label} must be finite and nonnegative")
    return value


def evidence_path(root, value, suffixes, label):
    path = Path(nonempty(value, label))
    if path.is_absolute() or path.drive:
        raise ValueError(f"{label} must be relative to the review record")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root) or resolved.suffix.lower() not in suffixes:
        raise ValueError(f"{label} must be a supported file inside the record directory")
    if not resolved.is_file() or resolved.stat().st_size == 0:
        raise ValueError(f"{label} is missing or empty: {path}")
    return resolved


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def command(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", check=True, timeout=45).stdout
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{args[0]} timed out; use a shorter review clip") from error
    except subprocess.CalledProcessError as error:
        raise ValueError(f"{args[0]} failed: {error.stderr.strip()[:400]}") from error


def check_media(clip, sheet, origin, start, end):
    detail = json.loads(command("ffprobe", "-v", "error", "-show_entries",
                                "stream=codec_type,width,height,avg_frame_rate,duration:format=duration",
                                "-of", "json", str(clip)))
    stream = next((s for s in detail.get("streams", []) if s["codec_type"] == "video"), None)
    if stream is None or not stream.get("width") or not stream.get("height"):
        raise ValueError(f"{clip.name} has no readable video stream")
    video_length = stream.get("duration")
    if video_length in (None, "N/A"):
        video_length = detail.get("format", {}).get("duration")
    length = timestamp(float(video_length), f"{clip.name} duration")
    try:
        frame_rate = float(Fraction(stream["avg_frame_rate"]))
    except (KeyError, ValueError, ZeroDivisionError) as error:
        raise ValueError(f"{clip.name} frame rate is unavailable") from error
    if frame_rate <= 0 or start < origin or end > origin + length + 0.001:
        raise ValueError(f"{clip.name} does not cover the review window")
    command("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-ss", str(start - origin),
            "-i", str(clip), "-t", str(end - start), "-map", "0:v:0", "-map", "0:a:0?",
            "-f", "null", "-")
    command("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(sheet),
            "-map", "0:v:0", "-frames:v", "1", "-f", "null", "-")
    audio = any(s["codec_type"] == "audio" for s in detail["streams"])
    return stream["width"], stream["height"], frame_rate, audio


def evaluate(data, root):
    nonempty(data["goal"], "goal")
    window = data["window"]
    start = timestamp(window["start"], "window.start")
    end = timestamp(window["end"], "window.end")
    times = data["times"]
    if not isinstance(times, list):
        raise ValueError("times must be a list")
    times = [timestamp(t, "sample time") for t in times]
    if len(times) < 3 or times != sorted(set(times)) or not start <= times[0] < times[-1] < end:
        raise ValueError("provide at least three distinct, ordered samples inside the review window")
    if window.get("cue") is not None:
        cue = timestamp(window["cue"], "window.cue")
        if not times[0] < cue < times[-1]:
            raise ValueError("sample both before and after the cue")

    target = nonempty(data["target"], "target")
    guards = data["guards"]
    if not isinstance(guards, list) or not guards:
        raise ValueError("guards must contain at least one protected requirement")
    guards = [nonempty(item, "guard") for item in guards]
    expected = {target, *guards}
    if len(expected) != 1 + len(guards):
        raise ValueError("target and guards must have distinct names")

    for executable in ("ffprobe", "ffmpeg"):
        if not shutil.which(executable):
            raise ValueError(f"{executable} not on PATH; use the manual review workflow")
    clips, sheets, media, observations = [], [], [], []
    results = {}
    for side in ("baseline", "candidate"):
        record = data[side]
        clips.append(evidence_path(root, record["clip"], VIDEO, f"{side}.clip"))
        sheets.append(evidence_path(root, record["sheet"], IMAGE, f"{side}.sheet"))
        origin = timestamp(record["clip_start"], f"{side}.clip_start")
        media.append(check_media(clips[-1], sheets[-1], origin, start, end))
        viewing = record["viewing"]
        method = nonempty(viewing["method"], f"{side}.viewing.method")
        audio = nonempty(viewing["audio"], f"{side}.viewing.audio")
        width = viewing["viewport_width"]
        if (method not in {"continuous", "stills", "unverified"}
                or audio not in {"heard", "silent", "unheard"}
                or type(width) is not int or width < 1):
            raise ValueError(f"{side}.viewing has an invalid method, audio status, or viewport width")
        observations.append((method, audio, width))
        findings = record["findings"]
        if not isinstance(findings, dict) or set(findings) != expected:
            raise ValueError(f"{side} findings must match the target and all guards")
        results[side] = {}
        for name, finding in findings.items():
            status = nonempty(finding["status"], f"{side}.{name}.status")
            if status not in FINDINGS:
                raise ValueError(f"unknown status for {side}.{name}")
            nonempty(finding["observation"], f"{side}.{name}.observation")
            results[side][name] = status

    if sha256(clips[0]) == sha256(clips[1]) or sha256(sheets[0]) == sha256(sheets[1]):
        raise ValueError("capture separate versions and give each version its own evidence")
    if media[0][:3] != media[1][:3] or observations[0][2] != observations[1][2]:
        raise ValueError("use the same video size, frame rate and viewing width for the pair")

    baseline = results["baseline"]
    candidate = results["candidate"]
    reasons = []
    for side, (method, audio, _width), info in zip(("baseline", "candidate"), observations, media):
        if method != "continuous":
            reasons.append(f"{side}: continuous playback at original speed is unverified")
        if audio != ("heard" if info[-1] else "silent"):
            reasons.append(f"{side}: listening or the absence of an audio track is unverified")
    if baseline[target] != "fail" or candidate[target] != "pass":
        reasons.append(f"{target}: improvement requires observed fail to pass")
    for guard in guards:
        if baseline[guard] != "pass" or candidate[guard] != "pass":
            reasons.append(f"{guard}: both versions must pass to establish preservation")
    return {"decision": "KEEP" if reasons else "SUPPORTED", "reasons": reasons,
            "sample_count": len(times), "guard_count": len(guards)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.record.read_text(encoding="utf-8-sig"))
        result = evaluate(data, args.record.resolve().parent)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, AttributeError) as error:
        result = {"decision": "INVALID", "reasons": [str(error)]}
    print(json.dumps(result))
    return {"SUPPORTED": 0, "KEEP": 1, "INVALID": 2}[result["decision"]]


if __name__ == "__main__":
    raise SystemExit(main())
