#!/usr/bin/env python3
"""Neural-manifold geometry analysis (pure Python standard library).

Decompose population vectors into the average-firing-rate (parallel) axis and
its orthogonal complement, compute geometry metrics, run deterministic label
permutation tests, and report a top-k PCA embedding.

Exit codes: 0 success, 2 input/spec error, 3 degenerate data.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

try:
    from check_spec import validate_spec
except ImportError:
    from .check_spec import validate_spec

VERSION = "1.0.0"
EPS = 1e-12
DEFAULT_META = [
    "session", "condition", "stage", "role", "fixation",
    "rt_group", "category", "stimulus",
]
EXIT_INPUT = 2
EXIT_DEGENERATE = 3


class InputError(Exception):
    """Malformed input, spec, or CLI usage."""


class DegenerateError(Exception):
    """The data violates a geometric precondition (e.g. zero mean axis)."""


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def norm(a):
    if not a:
        return 0.0
    peak = max(abs(x) for x in a)
    if peak == 0.0:
        return 0.0
    return peak * math.sqrt(sum((x / peak) ** 2 for x in a))


def euclid(a, b):
    return norm([x - y for x, y in zip(a, b)])


def centroid(vectors):
    if not vectors:
        raise DegenerateError("centroid of an empty group")
    n = len(vectors[0])
    return [sum(v[j] for v in vectors) / len(vectors) for j in range(n)]


def angle_deg(a, b):
    na, nb = norm(a), norm(b)
    if na <= EPS or nb <= EPS:
        return None
    ua = [x / na for x in a]
    ub = [x / nb for x in b]
    cos = max(-1.0, min(1.0, dot(ua, ub)))
    return math.degrees(math.acos(cos))


def load_csv(path, meta_columns=None):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise InputError("CSV has no header row")
        cols = [c.strip() for c in reader.fieldnames]
        if len(set(cols)) != len(cols):
            raise InputError("CSV has duplicate column names")
        header_map = {c.strip(): c for c in reader.fieldnames}
        missing = [c for c in ("session", "condition") if c not in header_map]
        if missing:
            raise InputError(f"CSV missing required columns: {missing}")
        meta = [c for c in (meta_columns or DEFAULT_META) if c in header_map]
        neuron_cols = [c for c in cols if c not in meta]
        if not neuron_cols:
            raise InputError("CSV has no neuron columns after removing metadata columns")
        rows, seen = [], set()
        for line_no, raw in enumerate(reader, start=2):
            if None in raw:
                raise InputError(f"line {line_no}: too many fields (extra values present)")
            meta_row = {c: (raw.get(header_map[c]) or "").strip() for c in meta}
            if not meta_row["session"]:
                raise InputError(f"line {line_no}: empty session")
            if not meta_row["condition"]:
                raise InputError(f"line {line_no}: empty condition")
            key = (meta_row["session"], meta_row["condition"])
            if key in seen:
                raise InputError(f"line {line_no}: duplicate session/condition {key}")
            seen.add(key)
            vec = []
            for c in neuron_cols:
                text = (raw.get(header_map[c]) or "").strip()
                if text == "":
                    raise InputError(f"line {line_no}: empty neuron value in column {c}")
                try:
                    val = float(text)
                except ValueError as exc:
                    raise InputError(f"line {line_no}: non-numeric value in {c}: {text!r}") from exc
                if not math.isfinite(val):
                    raise InputError(f"line {line_no}: non-finite value in {c}: {text!r}")
                vec.append(val)
            rows.append({"meta": meta_row, "vec": vec})
    if not rows:
        raise InputError("CSV has no data rows")
    return meta, neuron_cols, rows


class SessionAxis:
    """Average-firing-rate axis u and its orthogonal complement for one session."""

    def __init__(self, rows):
        n = len(rows[0]["vec"])
        peak = max((abs(val) for row in rows for val in row["vec"]), default=0.0)
        if peak <= 0.0:
            raise DegenerateError("mean response vector has zero norm; average-firing-rate axis is undefined")
        mean = [0.0] * n
        for row in rows:
            for j, val in enumerate(row["vec"]):
                mean[j] += val / peak
        mean = [x / len(rows) for x in mean]
        length = norm(mean)
        if length <= EPS:
            raise DegenerateError("mean response vector has zero norm; average-firing-rate axis is undefined")
        self.mean = mean
        self.u = [x / length for x in mean]

    def parallel(self, vec):
        return dot(vec, self.u)

    def orth(self, vec):
        p = self.parallel(vec)
        return [x - p * u for x, u in zip(vec, self.u)]

    def project(self, vec, space):
        if space == "full":
            return list(vec)
        if space == "parallel":
            return [self.parallel(vec)]
        if space == "orth":
            return self.orth(vec)
        raise InputError(f"unknown space: {space}")


def mean_pairwise_vectors(vectors, metric):
    values = []
    if metric == "angle":
        for vec in vectors:
            if norm(vec) <= EPS:
                return None
    for i in range(len(vectors)):
        for j in range(i + 1, len(vectors)):
            if metric == "distance":
                values.append(euclid(vectors[i], vectors[j]))
            else:
                ang = angle_deg(vectors[i], vectors[j])
                if ang is not None:
                    values.append(ang)
    if not values:
        return None
    return sum(values) / len(values)


def separation_vectors(a, b):
    ca, cb = centroid(a), centroid(b)
    dist = euclid(ca, cb)
    within = sum(euclid(x, ca) ** 2 for x in a) + sum(euclid(x, cb) ** 2 for x in b)
    rms = math.sqrt(within / (len(a) + len(b)))
    if rms <= EPS:
        return None
    return dist / rms


def mean_pairwise(rows, axis, space, metric):
    return mean_pairwise_vectors([axis.project(r["vec"], space) for r in rows], metric)


def separation(rows_a, rows_b, axis, space):
    a = [axis.project(r["vec"], space) for r in rows_a]
    b = [axis.project(r["vec"], space) for r in rows_b]
    return separation_vectors(a, b)


def filter_rows(rows, flt):
    out = []
    for row in rows:
        ok = True
        for key, val in flt.items():
            actual = row["meta"].get(key)
            if isinstance(val, list):
                if actual not in val:
                    ok = False
                    break
            elif actual != val:
                ok = False
                break
        if ok:
            out.append(row)
    return out


def check_direction_match(diff, expected):
    if expected == "lt":
        return diff < 0
    if expected == "gt":
        return diff > 0
    return None


def run_contrast(contrast, sessions, axes, spec_seed):
    cid = contrast["id"]
    ctype = contrast["type"]
    flt = contrast.get("filter", {})
    split_field = contrast["split_field"]
    a_lev, b_lev = contrast["a"], contrast["b"]
    space = contrast.get("space", "full")
    metric = contrast.get("metric", "distance")
    expected = contrast["expected"]
    min_size = int(contrast.get("min_group_size", 2 if ctype == "dispersion_ratio" else 1))
    per_session, valid, skipped = [], [], []

    for sid in sorted(sessions):
        axis = axes.get(sid)
        if axis is None:
            skipped.append({"session": sid, "reason": "degenerate axis"})
            continue
        picked = filter_rows(sessions[sid], flt)
        if not picked:
            skipped.append({"session": sid, "reason": "no rows match filter"})
            continue
        ga = [r for r in picked if r["meta"].get(split_field) == a_lev]
        gb = [r for r in picked if r["meta"].get(split_field) == b_lev]
        if len(ga) < min_size or len(gb) < min_size:
            skipped.append({"session": sid, "reason": f"group sizes {len(ga)}/{len(gb)} below {min_size}"})
            continue
        pa = [axis.project(r["vec"], space) for r in ga]
        pb = [axis.project(r["vec"], space) for r in gb]
        if ctype == "dispersion_ratio":
            va = mean_pairwise_vectors(pa, metric)
            vb = mean_pairwise_vectors(pb, metric)
            if va is None or vb is None:
                skipped.append({"session": sid, "reason": "metric undefined (zero-norm vector)"})
                continue
            stat_val = vb - va
            ratio = (vb / va) if va > 1e-6 else None
            detail = {"session": sid, "a_value": round(va, 6), "b_value": round(vb, 6),
                      "diff": round(stat_val, 6), "ratio": (round(ratio, 6) if ratio is not None else None),
                      "n_a": len(ga), "n_b": len(gb)}
        else:
            val = separation_vectors(pa, pb)
            if val is None:
                skipped.append({"session": sid, "reason": "separation undefined (zero pooled radius)"})
                continue
            stat_val = val
            detail = {"session": sid, "separation": round(val, 6), "n_a": len(ga), "n_b": len(gb)}
        per_session.append(detail)
        valid.append({"session": sid, "axis": axis, "ga": ga, "gb": gb, "na": len(pa), "stat": stat_val,
                      "pa": pa, "pb": pb})

    result = {
        "id": cid, "type": ctype, "label": contrast.get("label", cid),
        "space": space, "metric": metric if ctype == "dispersion_ratio" else "separation",
        "expected": expected, "permutations": int(contrast.get("permutations", 0)),
        "sessions_used": [v["session"] for v in valid], "sessions_skipped": skipped,
    }
    if not valid:
        result["status"] = "not_evaluable"
        result["reason"] = "no session met the contrast preconditions"
        return result

    obs = sum(v["stat"] for v in valid) / len(valid)
    result["status"] = "ok"
    result["observed_mean"] = round(obs, 6)
    result["per_session"] = per_session
    if expected != "ne":
        result["direction_match"] = check_direction_match(obs, expected)
    if ctype == "dispersion_ratio":
        ratios = [p["ratio"] for p in per_session if p["ratio"] is not None]
        if ratios:
            result["mean_ratio"] = round(sum(ratios) / len(ratios), 6)
    result["n_sessions"] = len(valid)

    n_perms = int(contrast.get("permutations", 0))
    if n_perms > 0:
        rnd = random.Random(spec_seed)
        perm_stats = []
        for _ in range(n_perms):
            total, count = 0.0, 0
            for item in valid:
                pool = item["pa"] + item["pb"]
                na = item["na"]
                shuffled = pool[:]
                rnd.shuffle(shuffled)
                sa, sb = shuffled[:na], shuffled[na:]
                if ctype == "dispersion_ratio":
                    va = mean_pairwise_vectors(sa, metric)
                    vb = mean_pairwise_vectors(sb, metric)
                    if va is None or vb is None:
                        continue
                    val = vb - va
                else:
                    val = separation_vectors(sa, sb)
                    if val is None:
                        continue
                total += val
                count += 1
            if count:
                perm_stats.append(total / count)
        if perm_stats:
            tie_tol = 1e-6
            p_lt = (1 + sum(1 for x in perm_stats if x <= obs + tie_tol)) / (1 + len(perm_stats))
            p_gt = (1 + sum(1 for x in perm_stats if x >= obs - tie_tol)) / (1 + len(perm_stats))
            if expected == "lt":
                p_val = p_lt
            elif expected == "gt":
                p_val = p_gt
            else:
                p_val = min(1.0, 2.0 * min(p_lt, p_gt))
            result["permutation_p"] = round(p_val, 6)
            result["significant_raw_0_05"] = p_val < 0.05
            result["significant_0_05"] = p_val < 0.05
            result["null_mean"] = round(sum(perm_stats) / len(perm_stats), 6)
        else:
            result["permutation_p"] = None
            result["reason_perm"] = "all permutations degenerate"
    else:
        result["permutation_p"] = None
    if expected == "ne":
        result["direction_match"] = None
        p_val = result.get("permutation_p")
        result["null_consistent"] = (p_val is not None and p_val >= 0.05)
    return result


def pca_embedding(rows, k=3, center=True, iters=100, seed=7):
    vectors = [r["vec"] for r in rows]
    n = len(vectors[0])
    mean = centroid(vectors) if center else [0.0] * n
    centered = [[x - m for x, m in zip(vec, mean)] for vec in vectors]
    cov = [[0.0] * n for _ in range(n)]
    for x in centered:
        for i in range(n):
            xi = x[i]
            if xi == 0.0:
                continue
            ci = cov[i]
            for j in range(i, n):
                ci[j] += xi * x[j]
    for i in range(n):
        for j in range(i):
            cov[i][j] = cov[j][i]
    trace = sum(cov[i][i] for i in range(n))
    if trace <= EPS:
        return {"status": "degenerate", "reason": "zero variance across conditions",
                "explained_variance_ratio": [], "components": [], "coordinates": []}
    rnd = random.Random(seed)
    remaining = [row[:] for row in cov]
    comps, lams = [], []
    for _ in range(min(k, n)):
        v = [rnd.uniform(-1.0, 1.0) for _ in range(n)]
        v = _orthogonalize(v, comps)
        vn = norm(v)
        if vn <= EPS:
            break
        v = [x / vn for x in v]
        for _it in range(iters):
            w = [dot(row, v) for row in remaining]
            w = _orthogonalize(w, comps)
            wn = norm(w)
            if wn <= EPS:
                break
            w = [x / wn for x in w]
            if norm([x - y for x, y in zip(w, v)]) < 1e-11:
                v = w
                break
            v = w
        lam = sum(v[i] * sum(cov[i][j] * v[j] for j in range(n)) for i in range(n))
        if lam <= 1e-10 * trace:
            break
        pivot = max(range(n), key=lambda i: abs(v[i]))
        if v[pivot] < 0:
            v = [-x for x in v]
        comps.append(v)
        lams.append(lam)
        for i in range(n):
            vi = v[i]
            ri = remaining[i]
            for j in range(n):
                ri[j] -= lam * vi * v[j]
    coords = []
    for row in rows:
        x = [a - b for a, b in zip(row["vec"], mean)]
        coords.append({
            "session": row["meta"].get("session", ""),
            "condition": row["meta"].get("condition", ""),
            "coords": [round(dot(x, v), 6) for v in comps],
        })
    return {
        "status": "ok",
        "center": center,
        "explained_variance_ratio": [round(lam / trace, 6) for lam in lams],
        "components": [[round(x, 6) for x in v] for v in comps],
        "coordinates": coords,
    }


def _orthogonalize(vec, basis):
    out = list(vec)
    for b in basis:
        proj = dot(out, b)
        out = [x - proj * y for x, y in zip(out, b)]
    return out


def analyze(data_path, spec, meta_columns=None, embed=True):
    errors, warnings = validate_spec(spec)
    if errors:
        raise InputError("invalid spec: " + "; ".join(errors[:5]))
    meta, neuron_cols, rows = load_csv(data_path, meta_columns or spec.get("meta_columns"))
    sessions = defaultdict(list)
    for row in rows:
        sessions[row["meta"]["session"]].append(row)
    axes, degenerate_sessions = {}, []
    for sid, srows in sessions.items():
        try:
            axes[sid] = SessionAxis(srows)
        except DegenerateError as exc:
            degenerate_sessions.append({"session": sid, "reason": str(exc)})
    if not axes:
        raise DegenerateError("no session yields a valid average-firing-rate axis")
    contrasts_out = []
    for contrast in spec["contrasts"]:
        c = dict(contrast)
        c["permutations"] = int(contrast.get("permutations", spec.get("permutations", 0)))
        contrasts_out.append(run_contrast(c, sessions, axes, int(spec.get("seed", 0))))
    report = {
        "version": VERSION,
        "spec_name": spec["name"],
        "data": str(data_path),
        "n_rows": len(rows),
        "n_neurons": len(neuron_cols),
        "meta_columns": meta,
        "sessions": sorted(sessions),
        "degenerate_sessions": degenerate_sessions,
        "warnings": warnings,
        "boundary": spec.get("boundary", []),
        "claims": spec.get("claims", []),
        "seed": spec.get("seed", 0),
        "permutations": spec.get("permutations", 0),
        "contrasts": contrasts_out,
    }
    perm_entries = [(i, c["permutation_p"]) for i, c in enumerate(contrasts_out)
                    if c.get("permutation_p") is not None]
    m = len(perm_entries)
    running = 0.0
    for rank, (idx, p_val) in enumerate(sorted(perm_entries, key=lambda x: x[1]), 1):
        adj = min(1.0, (m - rank + 1) * p_val)
        running = max(running, adj)
        contrasts_out[idx]["p_holm"] = round(running, 6)
        contrasts_out[idx]["significant_holm_0_05"] = running < 0.05
    report["p_value_note"] = ("permutation_p / significant_0_05 are raw and descriptive only; p_holm / "
                              "significant_holm_0_05 are Holm-adjusted across the contrasts that have a "
                              "permutation p and are the confirmatory fields; pre-registered primary contrasts are preferred")
    if embed:
        emb_cfg = spec.get("embedding", {"k": 3, "center": True, "seed": 7, "scope": "session"})
        k = int(emb_cfg.get("k", 3))
        center = bool(emb_cfg.get("center", True))
        emb_seed = int(emb_cfg.get("seed", 7))
        scope = emb_cfg.get("scope", "session")
        if scope == "pooled":
            valid_rows = [r for r in rows if r["meta"]["session"] in axes]
            pooled = pca_embedding(valid_rows, k=k, center=center, seed=emb_seed)
            pooled["scope"] = "pooled"
            pooled["warning"] = "pooled across sessions is a descriptive visualization only; not the paper's session-wise PCA"
            report["pooled_embedding"] = pooled
            report["embedding_scope"] = "pooled"
        else:
            report["embedding_scope"] = "session"
            report["embeddings"] = []
            for sid in sorted(axes):
                emb = pca_embedding(sessions[sid], k=k, center=center, seed=emb_seed)
                emb["session"] = sid
                emb["scope"] = "session"
                report["embeddings"].append(emb)
    return report


def _fmt(value):
    return "n/a" if value is None else str(value)


def render_markdown(report):
    lines = [f"# Neural-manifold report: {report['spec_name']}", ""]
    lines.append(f"- rows: {report['n_rows']}; neurons: {report['n_neurons']}; sessions: {len(report['sessions'])}")
    if report.get("degenerate_sessions"):
        lines.append(f"- degenerate sessions skipped: {len(report['degenerate_sessions'])}")
    lines += ["", "## Boundary", ""]
    for b in report.get("boundary", []):
        lines.append(f"- {b}")
    lines += ["", "## Contrasts", "",
              "| id | label | space | expected | observed | mean ratio | p | p_holm | direction_match | null_consistent | n_sessions | status |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in report["contrasts"]:
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            c["id"], c.get("label", ""), c.get("space", ""), c.get("expected"),
            _fmt(c.get("observed_mean")), _fmt(c.get("mean_ratio")), _fmt(c.get("permutation_p")),
            _fmt(c.get("p_holm")), _fmt(c.get("direction_match")), _fmt(c.get("null_consistent")),
            _fmt(c.get("n_sessions")), c.get("status")))
    lines += ["", "## Claims", ""]
    by_id = {c["id"]: c for c in report["contrasts"]}
    for i, cl in enumerate(report.get("claims", []), 1):
        refs = cl.get("contrast")
        refs = [refs] if isinstance(refs, str) else list(refs or [])
        lines.append(f"{i}. [{cl.get('strength', '?')} / {cl.get('claim_type', '?')}] {cl.get('text', '')}")
        for rid in refs:
            cr = by_id.get(rid, {})
            lines.append(f"   - {rid}: status={cr.get('status', 'missing')}, expected={cr.get('expected')}, "
                         f"p_raw={_fmt(cr.get('permutation_p'))}, p_holm={_fmt(cr.get('p_holm'))}, "
                         f"significant_holm_0_05={_fmt(cr.get('significant_holm_0_05'))}, "
                         f"direction_match={_fmt(cr.get('direction_match'))}, "
                         f"null_consistent={_fmt(cr.get('null_consistent'))}, n_sessions={_fmt(cr.get('n_sessions'))}")
    if report.get("embedding_scope") == "session":
        lines += ["", "## PCA embeddings (per session)", ""]
        for emb in report.get("embeddings", []):
            if emb.get("status") == "ok":
                evr = emb.get("explained_variance_ratio", [])
                lines.append("- {}: explained variance ratio {}".format(
                    emb.get("session", "?"), ", ".join(f"{x:.3f}" for x in evr)))
            else:
                lines.append("- {}: {}".format(emb.get("session", "?"), emb.get("status")))
    elif report.get("embedding_scope") == "pooled":
        pooled = report.get("pooled_embedding", {})
        lines += ["", "## Pooled PCA embedding (descriptive only)", "",
                  "- note: " + str(pooled.get("warning", "")),
                  "- explained variance ratio: " + ", ".join(f"{x:.3f}" for x in pooled.get("explained_variance_ratio", []))]
    lines += ["", "## Interpretation rule", "",
              "- Permutation p-values test label exchangeability only; they do not establish causation.",
              "- permutation_p is uncorrected per contrast; p_holm is Holm-adjusted across evaluable contrasts. Use p_holm for confirmatory claims or pre-register primary contrasts.",
              "- For expected lt/gt: direction_match plus p_holm < 0.05 (significant_holm_0_05) supports a confirmatory descriptive/associative reading; raw p is descriptive only.",
              "- For expected ne: direction_match is n/a; read null_consistent (p >= 0.05) as absence of evidence against the null, not proof of equivalence.",
              "- Replication, controls, and pre-registration are outside what this script can prove."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="manifold.py", description="Neural-manifold geometry analysis")
    ap.add_argument("--version", action="version", version=f"neural-manifold-geometry {VERSION}")
    sub = ap.add_subparsers(dest="cmd")
    an = sub.add_parser("analyze", help="run geometry analysis")
    an.add_argument("--data", required=True)
    an.add_argument("--spec", required=True)
    an.add_argument("--out", required=True)
    an.add_argument("--md")
    an.add_argument("--no-embed", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd != "analyze":
        ap.print_help()
        return EXIT_INPUT
    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(f"ERROR: cannot read spec: {exc}", file=sys.stderr)
        return EXIT_INPUT
    try:
        report = analyze(args.data, spec, embed=not args.no_embed)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_INPUT
    except DegenerateError as exc:
        print(f"DEGENERATE: {exc}", file=sys.stderr)
        return EXIT_DEGENERATE
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_INPUT
    try:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        if args.md:
            md_path = Path(args.md)
            md_path.parent.mkdir(parents=True, exist_ok=True)
            md_path.write_text(render_markdown(report), encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: cannot write output: {exc}", file=sys.stderr)
        return EXIT_INPUT
    print(f"OK rows={report['n_rows']} neurons={report['n_neurons']} sessions={len(report['sessions'])}")
    for c in report["contrasts"]:
        print(f"  {c['id']}: status={c['status']} observed={c.get('observed_mean')} "
              f"p={c.get('permutation_p')} direction_match={c.get('direction_match')} "
              f"null_consistent={c.get('null_consistent')}")
    if not any(c.get("status") == "ok" for c in report["contrasts"]):
        print("DEGENERATE: no contrast is evaluable", file=sys.stderr)
        return EXIT_DEGENERATE
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
