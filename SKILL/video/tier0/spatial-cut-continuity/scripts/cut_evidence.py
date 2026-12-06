"""Export frame evidence for one candidate A-to-B cut (requires FFmpeg)."""
import argparse
import json
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def timestamps(video):
    cmd = [
        "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "info", "-copyts",
        "-i", str(video), "-map", "0:v:0", "-vf", "showinfo", "-an", "-f", "null", "-",
    ]
    result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            encoding="utf-8", errors="replace", check=True)
    pattern = r"showinfo.*?\bn:\s*(\d+)\s+pts:\s*\S+\s+pts_time:(\S+)"
    rows = re.findall(pattern, result.stderr)
    if not rows or [int(n) for n, _ in rows] != list(range(len(rows))):
        raise ValueError(f"Could not read decoded frame order: {video}")
    return [None if pts == "NOPTS" else pts for _, pts in rows]

def extract(video, index, path):
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(video),
        "-map", "0:v:0", "-vf", f"select=eq(n\\,{index})",
        "-frames:v", "1", str(path),
    ], check=True)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"Could not extract frame {index} from {video}")


def collect(a, b, a_out, b_in, window, out):
    if out.exists():
        raise ValueError(f"Choose a new output directory: {out}")
    if not out.parent.is_dir():
        raise ValueError(f"Output parent directory does not exist: {out.parent}")
    if window < 1:
        raise ValueError("--window must be a positive frame count")
    inputs = {"A": a.resolve(strict=True), "B": b.resolve(strict=True)}
    times = {key: timestamps(path) for key, path in inputs.items()}
    a_out = len(times["A"]) - 1 if a_out is None else a_out
    if not 0 <= a_out < len(times["A"]):
        raise ValueError(f"--a-out must be in 0..{len(times['A'])-1}")
    if not 0 <= b_in < len(times["B"]):
        raise ValueError(f"--b-in must be in 0..{len(times['B'])-1}")

    seq = [("A", a_out, "a-out")]
    if b_in > 0:
        seq.append(("B", b_in - 1, "b-before"))
    seq.append(("B", b_in, "b-in"))
    check_end = min(b_in + window, len(times["B"]) - 1)
    for index in range(b_in + 1, check_end + 1):
        seq.append(("B", index, f"b-after-{index-b_in:02d}"))
    results = []
    with TemporaryDirectory(prefix=".cut-evidence-", dir=out.parent) as scratch:
        temp = Path(scratch) / "result"
        temp.mkdir()
        for side, index, label in seq:
            name = f"{label}.png"
            extract(inputs[side], index, temp / name)
            results.append({
                "clip": side,
                "frame_index": index,
                "pts_seconds": times[side][index],
                "image": name,
            })
        (temp / "frames.json").write_text(json.dumps({
            "source": {key: path.name for key, path in inputs.items()},
            "frame_numbering": "zero-based decoded order",
            "b_post_frames_requested": window,
            "b_post_frames_exported": check_end - b_in,
            "frames": results,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp.rename(out)
    return len(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a", type=Path, required=True, help="preceding generated clip")
    parser.add_argument("--b", type=Path, required=True, help="following generated clip")
    parser.add_argument("--a-out", type=int, help="last kept A frame, 0-based (default is last decoded)")
    parser.add_argument("--b-in", type=int, required=True, help="candidate first kept B frame, 0-based")
    parser.add_argument("--window", type=int, default=4, help="number of B frames after its candidate in")
    parser.add_argument("--out", type=Path, required=True, help="new output directory with an existing parent")
    args = parser.parse_args()
    try:
        count = collect(args.a, args.b, args.a_out, args.b_in, args.window, args.out)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"cut_evidence: {exc}\n")
    print(f"{count} frames and frames.json → {args.out}")


if __name__ == "__main__":
    main()
