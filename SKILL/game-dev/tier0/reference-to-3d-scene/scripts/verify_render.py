# -*- coding: utf-8 -*-
"""Verify a browser scene with machine evidence.

Usage:
  python verify_render.py <file.html[?query]> <out/verify.json> [--shot out/x.png]
                           [--wait 5000] [--spec spec.json] [--min-fps 55]

Gates
  G1 no page / console errors
  G2 screenshot exists and is not a blank canvas (pixel variance > 50)
  G3 fps: three 1-second samples after load, averaged (headless numbers are advisory)
  G4 draw calls between 1 and 30
  G5 palette: only when --spec gives visual.palette[].hex; CIE76 ΔE mean <= 10

Exit code 0 only when every *run* gate passes. A skipped gate (no --spec) is
reported as "not_run" and does NOT count as passed.
"""
import sys, json, pathlib, argparse
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("target")
ap.add_argument("out")
ap.add_argument("--shot", default="")
ap.add_argument("--wait", type=int, default=5000)
ap.add_argument("--spec", default="")
ap.add_argument("--min-fps", type=float, default=55.0)
ap.add_argument("--enforce-fps", action="store_true", help="headless fps becomes a blocking gate (default: advisory)")
args = ap.parse_args()

path, _, query = args.target.partition("?")
url = pathlib.Path(path).resolve().as_uri() + (("?" + query) if query else "")
out_path = pathlib.Path(args.out)
out_path.parent.mkdir(parents=True, exist_ok=True)
shot = pathlib.Path(args.shot) if args.shot else out_path.with_suffix(".png")
shot.parent.mkdir(parents=True, exist_ok=True)

report = {"target": args.target, "checks": {}, "ok": False}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=angle", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1440, "height": 810}, device_scale_factor=1)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
    pg.goto(url)
    pg.wait_for_timeout(args.wait)
    samples = []
    for _ in range(3):
        s = pg.evaluate("() => (window.__vm ? {fps: window.__vm.fps, calls: window.__vm.calls, voxels: window.__vm.voxels} : null)")
        if s and s.get("fps"):
            samples.append(float(s["fps"]))
        pg.wait_for_timeout(1000)
    stats = s if s else None
    pg.screenshot(path=str(shot))
    b.close()

from PIL import Image, ImageStat
im = Image.open(shot).convert("RGB")
variance = sum(ImageStat.Stat(im).var) / 3
avg_fps = round(sum(samples) / len(samples), 2) if samples else 0.0

checks = {
    "no_page_errors": len(errors) == 0,
    "screenshot_written": shot.exists() and shot.stat().st_size > 20000,
    "not_blank": variance > 50,
    "fps_samples": len(samples),
    "fps_avg_ge_min": avg_fps >= args.min_fps,
    "draw_calls_in_range": bool(stats and 0 < stats.get("calls", 0) <= 30),
}

# G5 palette gate (optional)
palette_gate = "not_run"
palette_detail = None
if args.spec:
    try:
        spec = json.loads(pathlib.Path(args.spec).read_text(encoding="utf-8"))
    except Exception as e:
        report["palette"] = {"error": str(e)}
        checks["palette_gate"] = "error"
        report["checks"] = checks
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False))
        sys.exit(2)
    want = [c["hex"] for c in spec.get("visual", {}).get("palette", []) if c.get("hex")]
    if want:
        import numpy as np
        a = np.asarray(im.resize((160, 90))).reshape(-1, 3).astype(np.float32)
        k = max(2, min(len(want), 8))
        rng = np.random.default_rng(7)
        C = a[rng.choice(len(a), k, replace=False)]
        for _ in range(16):
            lab = ((a[:, None, :] - C[None, :, :]) ** 2).sum(-1).argmin(1)
            for j in range(k):
                m = lab == j
                if m.any():
                    C[j] = a[m].mean(0)
        def hex2lab(h):
            r, g, b2 = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
            r, g, b2 = lin(r), lin(g), lin(b2)
            X = (r * .4124 + g * .3576 + b2 * .1805) / .95047
            Y = r * .2126 + g * .7152 + b2 * .0722
            Z = (r * .0193 + g * .1192 + b2 * .9505) / 1.08883
            def f(t): return t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
            fx, fy, fz = f(X), f(Y), f(Z)
            return np.array([116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)])
        meas = [hex2lab("#%02x%02x%02x" % tuple(int(v) for v in c)) for c in C]
        deltas = []
        for h in want:
            w = hex2lab(h)
            deltas.append(min(float(np.linalg.norm(w - m)) for m in meas))
        mean_de = round(sum(deltas) / len(deltas), 2)
        palette_gate = "pass" if mean_de <= 10 else "fail"
        palette_detail = {"mean_delta_e": mean_de, "per_color": [round(d, 2) for d in deltas]}
checks["palette_gate"] = palette_gate

report["checks"] = checks
report["stats"] = stats
report["fps_avg"] = avg_fps
report["palette"] = palette_detail
report["errors"] = errors[:10]
report["pixel_variance"] = round(variance, 1)
report["shot"] = str(shot)
advisory = {"palette_gate", "fps_samples"}
if not args.enforce_fps:
    advisory.add("fps_avg_ge_min")
report["ok"] = all(v for k, v in checks.items() if k not in advisory) and palette_gate != "fail"
report["fps_gate"] = "enforced" if args.enforce_fps else "advisory"
out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False))
sys.exit(0 if report["ok"] else 1)
