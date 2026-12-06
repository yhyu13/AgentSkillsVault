"""Encode a self-contained Canvas starter as an H.264 MP4."""
import argparse
import base64
import math
from pathlib import Path
import subprocess
import sys
import tempfile


READ_FRAME = """t => {
    window.render(t);
    const png = document.getElementById("stage").toDataURL("image/png");
    if (!png.startsWith("data:image/png;base64,")) throw Error("Cannot read the Canvas frame");
    return png.slice("data:image/png;base64,".length);
}"""


def encode(page, output, count, fps, crf):
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-filter_threads", "1", "-f", "image2pipe", "-c:v", "png",
        "-framerate", str(fps), "-i", "pipe:0", "-an", "-c:v", "libx264",
        "-threads", "2", "-preset", "veryfast", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            for n in range(count):
                png = page.evaluate(READ_FRAME, n / fps)
                encoder.stdin.write(base64.b64decode(png))
            encoder.stdin.close()
        except BaseException:
            encoder.kill()
            raise
        if encoder.wait() != 0:
            raise RuntimeError("FFmpeg did not finish encoding the Canvas frames")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="standalone HTML containing canvas#stage")
    parser.add_argument("output", type=Path, help="MP4 path, replaced after successful encoding")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--crf", type=int, default=17, help="H.264 quality setting, lower preserves more detail")
    args = parser.parse_args()
    html, output = args.html.resolve(), args.output.resolve()
    if not html.is_file() or output.suffix.lower() != ".mp4" or not output.parent.is_dir():
        parser.error("provide an existing HTML and an .mp4 path in an existing directory")
    if not 1 <= args.fps <= 120:
        parser.error("--fps must be an integer in [1, 120]")
    if not 0 <= args.crf <= 51:
        parser.error("--crf must be an integer in [0, 51]")

    try:
        from playwright.sync_api import Error as BrowserError, sync_playwright
    except ImportError:
        parser.exit(2, "Install the pinned Python requirements and Chromium before exporting.\n")

    try:
        with tempfile.TemporaryDirectory(prefix=".canvas-render-", dir=output.parent) as tmp:
            pending = Path(tmp) / "video.mp4"
            with sync_playwright() as pw:
                browser = pw.chromium.launch(args=["--disable-gpu"])
                page = browser.new_page()
                page.goto(html.as_uri() + "?still")
                page.wait_for_function("window.READY === true && typeof window.render === 'function'")
                duration = page.evaluate("window.DUR")
                if (type(duration) not in (int, float) or not math.isfinite(duration)
                        or not 0 < duration <= 120):
                    raise ValueError("window.DUR must be a positive duration in seconds, up to 120")
                count = round(duration * args.fps)
                if count < 1 or not math.isclose(duration * args.fps, count, rel_tol=0, abs_tol=1e-6):
                    raise ValueError("window.DUR × fps must be a positive integer frame count")
                width, height = page.locator("canvas#stage").evaluate("c => [c.width, c.height]")
                if not (width > 0 and height > 0 and width % 2 == height % 2 == 0):
                    raise ValueError("the Canvas requires positive even dimensions for H.264 yuv420p")
                encode(page, pending, count, args.fps, args.crf)
                browser.close()
            pending.replace(output)
    except (BrowserError, OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"Export failed: {exc}\n")

    print(f"Encoded {count} frames at {width}x{height}, {args.fps} fps -> {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
