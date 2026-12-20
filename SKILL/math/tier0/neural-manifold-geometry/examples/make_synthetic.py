#!/usr/bin/env python3
"""Deterministic synthetic dataset for the neural-manifold-geometry examples.

Six sessions (three MFC, three MTL), twelve neurons per session. The MFC sessions
carry the documented geometry effects: target compression on re-fixation, distractor
expansion after target fixation, larger fast-search orthogonal dispersion, cue-to-search
compaction, and target/distractor separation in the orthogonal subspace. MTL sessions
keep fast/slow dispersion equal as a negative control, and the parallel-axis contrast
is an exact null because orthogonal coordinates are centered within each session.
"""
from __future__ import annotations

import csv
import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "synthetic_population.csv"
META = ["session", "condition", "region", "stage", "role", "fixation",
        "rt_group", "category", "stimulus"]
N = 12
N_BASIS = 8


def _normalize(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _orth_basis(u, count=N_BASIS):
    basis = []
    for e in range(N):
        v = [1.0 if i == e else 0.0 for i in range(N)]
        for b in basis:
            d = _dot(v, b)
            v = [x - d * y for x, y in zip(v, b)]
        d = _dot(v, u)
        v = [x - d * y for x, y in zip(v, u)]
        n = math.sqrt(sum(x * x for x in v))
        if n > 1e-6:
            basis.append([x / n for x in v])
        if len(basis) >= count:
            break
    return basis


def _combine(u, basis, par, coefs, noise_rng, noise):
    v = [par * x for x in u]
    for c, b in zip(coefs, basis):
        v = [x + c * y for x, y in zip(v, b)]
    for _ in range(3):
        j = noise_rng.randrange(len(basis))
        g = noise_rng.gauss(0.0, noise)
        v = [x + g * y for x, y in zip(v, basis[j])]
    return v


def build_rows(seed=20261216):
    rows = []
    for region_idx, region in enumerate(("MFC", "MTL")):
        for si in range(3):
            sid = f"{region.lower()}_s{si + 1}"
            rng = random.Random(seed + region_idx * 1000 + si * 37)
            u = _normalize([1.0 + 0.08 * i for i in range(N)])
            basis = _orth_basis(u)
            pending = []
            for stim_idx in range(4):
                phase = stim_idx * math.pi / 2 + 0.3
                circle = [math.cos(phase), math.sin(phase), math.sin(2 * phase), 0.0]
                rt_group = "fast" if stim_idx < 2 else "slow"
                rt_boost = 0.0
                if region == "MFC":
                    rt_boost = 1.8 if rt_group == "fast" else -1.8
                first_amp = 7.0 + rt_boost
                cue = [8.0 * c for c in circle] + [0.0, 0.0, 0.0, 0.0]
                first = [first_amp * c for c in circle] + [2.0, 0.0, 0.0, 0.0]
                refix = [0.70 * first_amp * c for c in circle] + [1.6, 0.0, 0.0, 0.0]
                before = [4.2 * c for c in circle] + [1.0, 0.0, 0.0, 0.0]
                after = [5.9 * c for c in circle] + [1.4, 0.0, 0.0, 0.0]
                first[3] = 5.0
                refix[3] = 5.0
                before[3] = -5.0
                after[3] = -5.0
                common = {"region": region, "category": "face" if stim_idx % 2 == 0 else "nonface",
                          "stimulus": f"st{stim_idx + 1}"}
                specs = [
                    (f"cue_{stim_idx}", "cue", "cue", "cue", "na", 10.0, cue),
                    (f"tfirst_{stim_idx}", "search", "target", "first", rt_group, 10.0, first),
                    (f"trefix_{stim_idx}", "search", "target", "refixation", rt_group, 10.0, refix),
                    (f"dbefore_{stim_idx}", "search", "distractor", "before_target", "na", 9.0, before),
                    (f"dafter_{stim_idx}", "search", "distractor", "after_target", "na", 9.0, after),
                ]
                for cond, stage, role, fixation, rtg, par, coefs in specs:
                    pending.append(({"session": sid, "condition": cond, **common, "stage": stage,
                                     "role": role, "fixation": fixation, "rt_group": rtg}, par, coefs))
            mean_coefs = [sum(p[2][j] for p in pending) / len(pending) for j in range(N_BASIS)]
            session_rows = []
            for meta, par, coefs in pending:
                centered = [c - m for c, m in zip(coefs, mean_coefs)]
                session_rows.append((meta, _combine(u, basis, par, centered, rng, 0.015)))
            mean_vec = [sum(v[j] for _meta, v in session_rows) / len(session_rows) for j in range(N)]
            mean_along_u = _dot(mean_vec, u)
            orth_mean = [mv - mean_along_u * uv for mv, uv in zip(mean_vec, u)]
            for meta, v in session_rows:
                v = [x - om for x, om in zip(v, orth_mean)]
                row = dict(meta)
                for j, val in enumerate(v):
                    row[f"n{j + 1}"] = f"{val:.6f}"
                rows.append(row)
    return rows


def write_csv(rows, path=OUT):
    neuron_cols = [f"n{i + 1}" for i in range(N)]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=META + neuron_cols)
        writer.writeheader()
        writer.writerows(rows)
    return path


def main():
    rows = build_rows()
    path = write_csv(rows)
    print(f"wrote {path} rows={len(rows)} columns={len(META) + N}")


if __name__ == "__main__":
    main()
