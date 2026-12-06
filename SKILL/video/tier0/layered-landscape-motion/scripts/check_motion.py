"""Measure grayscale change in user-defined regions of a fixed-camera shot."""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess
import sys


WIDTH, HEIGHT = 320, 180
STRIDE = WIDTH * HEIGHT
EDGE_STEPS = 3


@dataclass
class Region:
    name: str
    kind: str
    limit: float
    indexes: list
    seam_limit: float | None
    seam_min_step: float | None
    seam_max_step: float | None

    def delta(self, earlier, later):
        return sum(abs(earlier[i] - later[i]) for i in self.indexes) / len(self.indexes)


def sample_rate(value):
    try:
        rate = Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise argparse.ArgumentTypeError("fps must be a number or a ratio such as 30000/1001") from exc
    if not 1 <= rate <= 120:
        raise argparse.ArgumentTypeError("fps must be in [1, 120]")
    return rate


def parse_regions(path, loop):
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("regions must be a nonempty array")
    result = []
    names = set()
    for region in raw:
        name, kind, box, limit = (region[key] for key in ("name", "kind", "box", "limit"))
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("region names must be nonempty and unique")
        if kind not in ("stable", "moving"):
            raise ValueError(f"{name}: kind must be stable or moving")
        if not isinstance(box, list) or len(box) != 4:
            raise ValueError(f"{name}: box must contain four normalized coordinates")
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in box):
            raise ValueError(f"{name}: box coordinates must be finite numbers")
        x, y, w, h = box
        if not (0 <= x < 1 and 0 <= y < 1 and w > 0 and h > 0 and x + w <= 1 and y + h <= 1):
            raise ValueError(f"{name}: box must be nonempty and within the frame")
        if type(limit) not in (int, float) or not math.isfinite(limit) or not 0 < limit <= 255:
            raise ValueError(f"{name}: limit must be in (0, 255]")
        seam_limit = region.get("seam_limit")
        if loop and (type(seam_limit) not in (int, float) or
                     not math.isfinite(seam_limit) or not 0 <= seam_limit <= 255):
            raise ValueError(f"{name}: --loop requires seam_limit in [0, 255]")
        seam_min_step = region.get("seam_min_step")
        if loop and seam_min_step is not None and (
            kind != "moving" or type(seam_min_step) not in (int, float) or
            not math.isfinite(seam_min_step) or not 0 < seam_min_step <= seam_limit
        ):
            raise ValueError(f"{name}: seam_min_step requires a moving region and 0 < value <= seam_limit")
        seam_max_step = region.get("seam_max_step")
        if loop and seam_max_step is not None and (
            type(seam_max_step) not in (int, float) or not math.isfinite(seam_max_step)
            or not (seam_min_step or 0) <= seam_max_step <= 255
        ):
            raise ValueError(f"{name}: seam_max_step must be in [seam_min_step or 0, 255]")
        rows = range(int(y * HEIGHT), math.ceil((y + h) * HEIGHT))
        cols = range(int(x * WIDTH), math.ceil((x + w) * WIDTH))
        indexes = [row * WIDTH + col for row in rows for col in cols]
        names.add(name)
        result.append(Region(name, kind, limit, indexes, seam_limit, seam_min_step, seam_max_step))
    if {region.kind for region in result} != {"stable", "moving"}:
        raise ValueError("add at least one stable and one moving region")
    return result


def measure(video, start, seconds, fps, regions, loop):
    filters = f"fps={fps},scale={WIDTH}:{HEIGHT}:flags=area,format=gray"
    command = [
        "ffmpeg", "-v", "error", "-nostdin", "-ss", str(start), "-i", str(video),
        "-map", "0:v:0", "-an", "-sn", "-dn", "-t", str(seconds + (1.0 / fps if loop else 0)),
        "-vf", filters,
        "-threads:v", "1", "-f", "rawvideo", "-"
    ]
    totals = [0] * len(regions)
    leading = [[] for _ in regions]
    trailing = [deque(maxlen=EDGE_STEPS) for _ in regions]
    frames = 0
    first = None
    previous = None
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        while True:
            current = proc.stdout.read(STRIDE)
            if not current:
                break
            if len(current) != STRIDE:
                raise ValueError("FFmpeg returned an incomplete sample frame")
            if previous is None:
                first = current
            else:
                for i, region in enumerate(regions):
                    delta = region.delta(previous, current)
                    totals[i] += delta
                    if loop:
                        if len(leading[i]) < EDGE_STEPS:
                            leading[i].append(delta)
                        trailing[i].append(delta)
            frames += 1
            previous = current
        if proc.wait() != 0:
            raise ValueError("FFmpeg could not decode the selected video interval")
    if frames < 3:
        raise ValueError(f"need at least three sample frames, obtained {frames}")
    if loop and frames != round(seconds * fps):
        raise ValueError(f"loop length requires {round(seconds * fps)} samples, obtained {frames}")
    if loop and frames < 1 + EDGE_STEPS * 2 and any(
        r.seam_min_step is not None or r.seam_max_step is not None for r in regions
    ):
        raise ValueError("seam window step limits require at least seven samples")
    measurements = []
    for i, region in enumerate(regions):
        value = totals[i] / (frames - 1)
        passed = value <= region.limit if region.kind == "stable" else value >= region.limit
        result = dict(name=region.name, kind=region.kind, limit=region.limit,
                      mean_abs_luma_delta=round(value, 4))
        if loop:
            seam = region.delta(previous, first)
            steps = (seam, *leading[i], *trailing[i])
            lowest, highest = min(steps), max(steps)
            result.update(
                seam_abs_luma_delta=round(seam, 4),
                seam_limit=region.seam_limit,
                approaching_seam=[round(delta, 4) for delta in trailing[i]],
                leaving_seam=[round(delta, 4) for delta in leading[i]],
                seam_min_step=region.seam_min_step,
                lowest_seam_step=round(lowest, 4),
                seam_max_step=region.seam_max_step,
                highest_seam_step=round(highest, 4),
            )
            passed = passed and seam <= region.seam_limit
            if region.seam_min_step is not None:
                passed = passed and lowest >= region.seam_min_step
            if region.seam_max_step is not None:
                passed = passed and highest <= region.seam_max_step
        result["status"] = "pass" if passed else "fail"
        measurements.append(result)
    return frames, measurements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("regions", type=Path)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--seconds", type=float, default=8)
    parser.add_argument("--fps", type=sample_rate, default="4")
    parser.add_argument("--loop", action="store_true", help="compare last and first samples; set --seconds to full loop length")
    args = parser.parse_args()
    try:
        if not (math.isfinite(args.start) and args.start >= 0 and
                math.isfinite(args.seconds) and 0 < args.seconds <= 120):
            raise ValueError("start must be nonnegative and seconds in (0, 120]")
        if not args.video.is_file():
            raise ValueError("video file was not found")
        if args.loop and (args.start != 0 or
                          not math.isclose(args.seconds * args.fps, round(args.seconds * args.fps), abs_tol=1e-6)):
            raise ValueError("--loop requires start=0 and an integer number of samples")
        regions = parse_regions(args.regions, args.loop)
        frames, results = measure(args.video, args.start, args.seconds, args.fps, regions, args.loop)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        print(json.dumps({"status": "error", "detail": str(exc)}, ensure_ascii=True))
        return 2
    passed = all(result["status"] == "pass" for result in results)
    print(json.dumps(dict(status="pass" if passed else "fail", frames=frames,
                          start_s=args.start, max_seconds=args.seconds, sample_fps=float(args.fps), loop=args.loop,
                          regions=results), ensure_ascii=True))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
