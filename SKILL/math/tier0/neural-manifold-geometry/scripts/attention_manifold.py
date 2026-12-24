#!/usr/bin/env python3
"""Transformer attention geometry (multi-head subspaces and positional clock).

Pure standard library. Accepts either raw projections (X, Wq, Wk, Wv, n_heads)
or explicit per-head Q/K/V matrices.

Exit codes: 0 success, 2 input error, 3 degenerate matrices.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

VERSION = "1.0.0"
EPS = 1e-12


class InputError(Exception):
    pass


class DegenerateError(Exception):
    pass


def transpose(m):
    return [list(row) for row in zip(*m)]


def matmul(a, b):
    if not a or not b:
        raise InputError("matmul requires non-empty matrices")
    if len(a[0]) != len(b):
        raise InputError(f"matmul shape mismatch: {len(a[0])} columns vs {len(b)} rows")
    bt = transpose(b)
    return [[sum(x * y for x, y in zip(row, col)) for col in bt] for row in a]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def norm(a):
    if not a:
        return 0.0
    peak = max(abs(x) for x in a)
    if peak == 0.0:
        return 0.0
    return peak * math.sqrt(sum((x / peak) ** 2 for x in a))


def softmax_row(vals):
    if not vals:
        raise DegenerateError("empty softmax row")
    m = max(vals)
    exps = [math.exp(v - m) for v in vals]
    total = sum(exps)
    if total <= 0 or not math.isfinite(total):
        raise DegenerateError("softmax denominator is not finite")
    return [e / total for e in exps]


def validate_matrix(matrix, name, rows=None, cols=None):
    if not isinstance(matrix, list) or not matrix:
        raise InputError(f"{name} must be a non-empty 2D list")
    if not isinstance(matrix[0], list) or not matrix[0]:
        raise InputError(f"{name} must be a non-empty 2D list")
    width = len(matrix[0])
    if width == 0:
        raise InputError(f"{name} has zero columns")
    for i, row in enumerate(matrix):
        if not isinstance(row, list) or len(row) != width:
            raise InputError(f"{name}[{i}] has inconsistent length")
        for x in row:
            if isinstance(x, bool) or not isinstance(x, (int, float)):
                raise InputError(f"{name}[{i}] contains a non-numeric value")
            try:
                finite = math.isfinite(float(x))
            except (OverflowError, ValueError):
                finite = False
            if not finite:
                raise InputError(f"{name}[{i}] contains a non-finite or out-of-range value")
    if rows is not None and len(matrix) != rows:
        raise InputError(f"{name} must have {rows} rows, got {len(matrix)}")
    if cols is not None and width != cols:
        raise InputError(f"{name} must have {cols} columns, got {width}")
    return matrix


def jacobi_eigen(symmetric, max_sweeps=80):
    n = len(symmetric)
    scale = 0.0
    for row in symmetric:
        for x in row:
            if abs(x) > scale:
                scale = abs(x)
    if scale <= 0.0:
        return [0.0] * n, [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    a = [[symmetric[i][j] / scale for j in range(n)] for i in range(n)]
    v = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for _sweep in range(max_sweeps):
        off = sum(a[i][j] ** 2 for i in range(n) for j in range(i + 1, n))
        if off < 1e-22:
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                apq = a[p][q]
                if abs(apq) < 1e-18:
                    continue
                theta = (a[q][q] - a[p][p]) / (2.0 * apq)
                t = (1.0 if theta >= 0 else -1.0) / (abs(theta) + math.sqrt(theta * theta + 1.0))
                c = 1.0 / math.sqrt(t * t + 1.0)
                s = t * c
                for k in range(n):
                    akp, akq = a[k][p], a[k][q]
                    a[k][p] = c * akp - s * akq
                    a[k][q] = s * akp + c * akq
                for k in range(n):
                    apk, aqk = a[p][k], a[q][k]
                    a[p][k] = c * apk - s * aqk
                    a[q][k] = s * apk + c * aqk
                for k in range(n):
                    vkp, vkq = v[k][p], v[k][q]
                    v[k][p] = c * vkp - s * vkq
                    v[k][q] = s * vkp + c * vkq
    vals = [a[i][i] * scale for i in range(n)]
    order = sorted(range(n), key=lambda i: vals[i], reverse=True)
    return [max(0.0, vals[i]) for i in order], [[v[r][i] for i in order] for r in range(n)]


def effective_rank(matrix):
    mat = validate_matrix(matrix, "matrix")
    rows, cols = len(mat), len(mat[0])
    if rows <= cols:
        gram = [[dot(mat[i], mat[j]) for j in range(rows)] for i in range(rows)]
    else:
        cols_m = transpose(mat)
        gram = [[dot(cols_m[i], cols_m[j]) for j in range(cols)] for i in range(cols)]
    vals, _ = jacobi_eigen(gram, max_sweeps=60)
    if not vals or vals[0] <= 0.0:
        raise DegenerateError("all singular values are zero")
    positive = [x for x in vals if x > 1e-12 * vals[0]]
    if not positive:
        raise DegenerateError("all singular values are zero")
    s1 = sum(positive)
    s2 = sum(x * x for x in positive)
    return s1 * s1 / s2


def orthonormal_basis(columns_matrix):
    """Columns of a matrix (list of rows) -> list of orthonormal column vectors."""
    cols = transpose(columns_matrix)
    norms = [norm(col) for col in cols]
    max_norm = max(norms) if norms else 0.0
    if max_norm <= 0.0:
        return []
    basis = []
    for col, cn in zip(cols, norms):
        if cn <= 1e-9 * max_norm:
            continue
        w = [x / cn for x in col]
        for b in basis:
            proj = dot(w, b)
            w = [x - proj * y for x, y in zip(w, b)]
        wn = norm(w)
        if wn > 1e-9:
            basis.append([x / wn for x in w])
    return basis


def principal_angles_deg(q1, q2):
    b1 = orthonormal_basis(q1)
    b2 = orthonormal_basis(q2)
    if not b1 or not b2:
        raise DegenerateError("zero column space; principal angles undefined")
    k = min(len(b1), len(b2))
    cross = [[dot(b1[i], b2[j]) for j in range(len(b2))] for i in range(len(b1))]
    if len(b1) <= len(b2):
        gram = [[sum(cross[i][t] * cross[j][t] for t in range(len(b2))) for j in range(len(b1))]
                for i in range(len(b1))]
    else:
        gram = [[sum(cross[t][i] * cross[t][j] for t in range(len(b1))) for j in range(len(b2))]
                for i in range(len(b2))]
    vals, _ = jacobi_eigen(gram, max_sweeps=60)
    angles = []
    for lam in vals[:k]:
        c = math.sqrt(max(0.0, min(1.0, lam)))
        angles.append(round(math.degrees(math.acos(c)), 6))
    return angles


def sinusoidal_pe(positions, d_model):
    if d_model % 2 != 0:
        raise InputError("d_model must be even for sinusoidal positional encoding")
    pe = []
    for pos in positions:
        row = []
        for i in range(d_model // 2):
            div = 10000 ** (2 * i / d_model)
            row.extend([math.sin(pos / div), math.cos(pos / div)])
        pe.append(row)
    return pe


def cosine(a, b):
    na, nb = norm(a), norm(b)
    if na <= EPS or nb <= EPS:
        return None
    return max(-1.0, min(1.0, dot(a, b) / (na * nb)))


def analyze_attention(payload):
    if not isinstance(payload, dict):
        raise InputError("input must be a JSON object")
    tokens = payload.get("tokens")
    if not isinstance(tokens, list) or not tokens or not all(isinstance(t, str) for t in tokens):
        raise InputError("tokens must be a non-empty list of strings")
    n = len(tokens)
    heads_in = []
    if "heads" in payload:
        heads_raw = payload["heads"]
        if not isinstance(heads_raw, list) or not heads_raw:
            raise InputError("heads must be a non-empty list")
        for idx, h in enumerate(heads_raw):
            if not isinstance(h, dict):
                raise InputError(f"heads[{idx}] must be an object")
            q = validate_matrix(h.get("Q"), f"heads[{idx}].Q", rows=n)
            k = validate_matrix(h.get("K"), f"heads[{idx}].K", rows=n, cols=len(q[0]))
            v = validate_matrix(h.get("V"), f"heads[{idx}].V", rows=n, cols=len(q[0]))
            heads_in.append({"name": h.get("name", f"head_{idx + 1}"), "Q": q, "K": k, "V": v})
    else:
        x = validate_matrix(payload.get("X"), "X", rows=n)
        d_model = len(x[0])
        n_heads = payload.get("n_heads")
        if not isinstance(n_heads, int) or isinstance(n_heads, bool) or n_heads < 1 or d_model % n_heads != 0:
            raise InputError("n_heads must be a positive integer dividing d_model")
        for key in ("Wq", "Wk", "Wv"):
            validate_matrix(payload.get(key), key, rows=d_model, cols=d_model)
        d_k = d_model // n_heads
        wq, wk, wv = payload["Wq"], payload["Wk"], payload["Wv"]
        for h in range(n_heads):
            lo, hi = h * d_k, (h + 1) * d_k
            wqh = [row[lo:hi] for row in wq]
            wkh = [row[lo:hi] for row in wk]
            wvh = [row[lo:hi] for row in wv]
            heads_in.append({
                "name": f"head_{h + 1}",
                "Q": matmul(x, wqh),
                "K": matmul(x, wkh),
                "V": matmul(x, wvh),
            })

    heads_out = []
    for h in heads_in:
        q, k, v = h["Q"], h["K"], h["V"]
        d_k = len(q[0])
        scores = matmul(q, transpose(k))
        scores = [[val / math.sqrt(d_k) for val in row] for row in scores]
        attn = [softmax_row(row) for row in scores]
        entropies = []
        for row in attn:
            ent = -sum(p * math.log(p) for p in row if p > 0)
            entropies.append(ent)
        mean_entropy = sum(entropies) / len(entropies)
        norm_entropy = (mean_entropy / math.log(n)) if n > 1 else 0.0
        max_w = sum(max(row) for row in attn) / len(attn)
        heads_out.append({
            "name": h["name"],
            "d_k": d_k,
            "q_rank": len(orthonormal_basis(q)),
            "k_rank": len(orthonormal_basis(k)),
            "attention": [[round(x, 6) for x in row] for row in attn],
            "row_sums": [round(sum(row), 9) for row in attn],
            "mean_entropy": round(mean_entropy, 6),
            "normalized_entropy": round(norm_entropy, 6),
            "mean_max_weight": round(max_w, 6),
            "q_effective_rank": round(effective_rank(q), 6),
            "k_effective_rank": round(effective_rank(k), 6),
            "output": matmul(attn, v),
        })

    pairs = []
    for i in range(len(heads_in)):
        for j in range(i + 1, len(heads_in)):
            angles = principal_angles_deg(heads_in[i]["Q"], heads_in[j]["Q"])
            ra = len(orthonormal_basis(heads_in[i]["Q"]))
            rb = len(orthonormal_basis(heads_in[j]["Q"]))
            pairs.append({
                "a": heads_in[i]["name"], "b": heads_in[j]["name"],
                "q_rank_a": ra, "q_rank_b": rb, "same_rank": ra == rb,
                "principal_angles_deg": angles,
                "min_angle_deg": min(angles), "max_angle_deg": max(angles),
            })

    result = {
        "version": VERSION,
        "tokens": tokens,
        "n_heads": len(heads_out),
        "heads": heads_out,
        "head_pairs": pairs,
    }
    if "positions" in payload:
        positions = payload["positions"]
        def _finite_number(value):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return False
            try:
                return math.isfinite(float(value))
            except (OverflowError, ValueError):
                return False
        if not isinstance(positions, list) or not all(_finite_number(p) for p in positions):
            raise InputError("positions must be a list of finite numbers")
        d_model = len(payload.get("X", [[]])[0]) if "X" in payload else int(payload.get("d_model", 0))
        if d_model <= 0 or d_model % 2:
            raise InputError("positions require a positive even d_model (or X)")
        pe = sinusoidal_pe(positions, d_model)
        pairs_pe = []
        for i in range(len(positions) - 1):
            c = cosine(pe[i], pe[i + 1])
            if c is not None:
                pairs_pe.append({"pos_a": positions[i], "pos_b": positions[i + 1],
                                 "cosine_similarity": round(c, 6)})
        wavelengths = [round(2 * math.pi * (10000 ** (2 * i / d_model)), 4) for i in range(d_model // 2)]
        result["positional_encoding"] = {
            "d_model": d_model,
            "wavelengths": wavelengths,
            "fastest_wavelength": wavelengths[0],
            "slowest_wavelength": wavelengths[-1],
            "wavelength_ratio": round(wavelengths[-1] / wavelengths[0], 4),
            "adjacent_cosine": pairs_pe,
        }
    return result


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="attention_manifold.py", description="Transformer multi-head geometry")
    ap.add_argument("--version", action="version", version=f"attention-manifold {VERSION}")
    sub = ap.add_subparsers(dest="cmd")
    an = sub.add_parser("analyze")
    an.add_argument("--input", required=True)
    an.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.cmd != "analyze":
        ap.print_help()
        return 2
    try:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(f"ERROR: cannot read input: {exc}", file=sys.stderr)
        return 2
    try:
        result = analyze_attention(payload)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except DegenerateError as exc:
        print(f"DEGENERATE: {exc}", file=sys.stderr)
        return 3
    except (TypeError, ValueError, KeyError, IndexError, OverflowError) as exc:
        print(f"ERROR: invalid input structure: {exc}", file=sys.stderr)
        return 2
    try:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: cannot write output: {exc}", file=sys.stderr)
        return 2
    print(f"OK heads={result['n_heads']} tokens={len(result['tokens'])}")
    for h in result["heads"]:
        print(f"  {h['name']}: entropy={h['mean_entropy']} norm_entropy={h['normalized_entropy']} "
              f"q_eff_rank={h['q_effective_rank']}")
    for p in result["head_pairs"]:
        print(f"  {p['a']} vs {p['b']}: min_angle={p['min_angle_deg']} max_angle={p['max_angle_deg']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
