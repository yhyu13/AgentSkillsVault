# -*- coding: utf-8 -*-
"""Extract a K-color palette from images (k-means, no external ML deps).

Usage: python palette.py <img_or_dir> [k] [out.json]
"""
import sys, json, pathlib, glob
import numpy as np
from PIL import Image

src = sys.argv[1]; k = int(sys.argv[2]) if len(sys.argv) > 2 else 6
out = sys.argv[3] if len(sys.argv) > 3 else ""
files = [src] if pathlib.Path(src).is_file() else sorted(glob.glob(str(pathlib.Path(src) / "*.jpg")) + glob.glob(str(pathlib.Path(src) / "*.png")))
px = []
for f in files[:40]:
    im = Image.open(f).convert("RGB").resize((160, 90))
    a = np.asarray(im).reshape(-1, 3).astype(np.float32)
    px.append(a[::7])
X = np.concatenate(px)
rng = np.random.default_rng(7)
C = X[rng.choice(len(X), k, replace=False)]
for _ in range(18):
    d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1)
    lab = d.argmin(1)
    for j in range(k):
        m = lab == j
        if m.any(): C[j] = X[m].mean(0)
counts = np.bincount(lab, minlength=k)
order = np.argsort(-counts)
pal = [{"hex": "#%02x%02x%02x" % tuple(int(v) for v in C[j]), "share": round(float(counts[j] / len(X)), 3)} for j in order]
res = {"source": src, "files": len(files), "k": k, "palette": pal}
print(json.dumps(res, ensure_ascii=False, indent=1))
if out:
    op = pathlib.Path(out); op.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
