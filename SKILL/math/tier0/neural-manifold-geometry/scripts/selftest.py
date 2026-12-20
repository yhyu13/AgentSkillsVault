#!/usr/bin/env python3
"""Self-test suite for neural-manifold-geometry (exit 0 only when everything passes)."""
from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "examples"))

import attention_manifold as am
import check_spec as cs
import manifold as mf

PASSED = 0
TOTAL = 0
FAILURES = []


def check(cond, name, detail=""):
    global PASSED, TOTAL
    TOTAL += 1
    if cond:
        PASSED += 1
    else:
        FAILURES.append((name, detail))
    return bool(cond)


def approx(a, b, tol=1e-6):
    if a is None or b is None:
        return False
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def expect_raises(exc_type, fn, name):
    try:
        fn()
    except exc_type:
        check(True, name)
        return
    except Exception as exc:
        check(False, name, f"wrong exception {type(exc).__name__}: {exc}")
        return
    check(False, name, "no exception raised")


def make_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def run_cli(script, args):
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / script)] + args,
                          cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout, proc.stderr


def clone(obj):
    return json.loads(json.dumps(obj))


def main():
    good_spec = json.loads((ROOT / "examples" / "spec_good.json").read_text(encoding="utf-8"))
    bad_spec = json.loads((ROOT / "examples" / "spec_bad_claim.json").read_text(encoding="utf-8"))
    template_spec = json.loads((ROOT / "templates" / "analysis-spec.json").read_text(encoding="utf-8"))

    # ---------- check_spec ----------
    errs, warns = cs.validate_spec(good_spec)
    check(errs == [], "good spec has no errors", str(errs))
    check(warns == [], "good spec has no warnings", str(warns))
    errs, warns = cs.validate_spec(template_spec)
    check(errs == [] and warns == [], "template spec is valid", str(errs) + str(warns))
    errs, warns = cs.validate_spec(bad_spec)
    joined = " | ".join(errs)
    check(len(errs) == 12, "bad spec reports 12 errors", str(len(errs)))
    check(warns == [], "bad spec has zero warnings", str(warns))
    check("boundary" in joined, "bad spec flags missing boundary")
    check("permutations must be an integer in [99" in joined, "bad spec flags low permutations")
    check("a and b must differ" in joined, "bad spec flags equal a/b")
    check("expected must be" in joined, "bad spec flags invalid expected")
    check("duplicate id" in joined, "bad spec flags duplicate id")
    check("type must be" in joined, "bad spec flags unknown type")
    check("negative-control contrast" in joined, "bad spec flags missing negative control")
    check("does not reference a declared contrast" in joined, "bad spec flags dangling claim reference")
    check("claim_type must be" in joined, "bad spec flags missing claim_type")
    check("causal wording" in joined, "bad spec flags causal wording")
    check(cs.validate_spec("not a dict")[0] != [], "non-object spec rejected")

    s = clone(good_spec)
    s["permutations"] = True
    check(any("permutations must be an integer" in e for e in cs.validate_spec(s)[0]), "bool permutations rejected")
    s = clone(good_spec)
    s["contrasts"][0]["permutations"] = 10
    check(any("per-contrast permutations" in e for e in cs.validate_spec(s)[0]), "per-contrast low permutations rejected")
    s = clone(good_spec)
    s["contrasts"][0]["min_group_size"] = 1
    check(any("min_group_size >= 2" in e for e in cs.validate_spec(s)[0]), "dispersion min_group_size < 2 rejected")
    s = clone(good_spec)
    s["contrasts"][0]["min_group_size"] = "two"
    check(any("min_group_size must be an integer" in e for e in cs.validate_spec(s)[0]), "string min_group_size rejected gracefully")
    s = clone(good_spec)
    s["embedding"] = {"k": 0}
    check(any("embedding.k" in e for e in cs.validate_spec(s)[0]), "embedding.k=0 rejected")
    s = clone(good_spec)
    s["embedding"]["scope"] = "global"
    check(any("embedding.scope" in e for e in cs.validate_spec(s)[0]), "bad embedding.scope rejected")
    s = clone(good_spec)
    s["meta_columns"] = []
    check(any("meta_columns" in e for e in cs.validate_spec(s)[0]), "empty meta_columns rejected")
    s = clone(good_spec)
    s["claims"][0]["contrast"] = ["mfc_target_compression"]
    check(any("geometry_change claim must cover spaces" in e for e in cs.validate_spec(s)[0]), "geometry_change missing spaces rejected")
    s = clone(good_spec)
    s["claims"][0]["claim_type"] = "single_contrast"
    s["claims"][0]["contrast"] = "unknown_ref"
    check(any("does not reference a declared contrast" in e for e in cs.validate_spec(s)[0]), "multi-ref missing id rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "目标压缩导致搜索变快"
    s["claims"][0]["strength"] = "descriptive"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "causal wording cannot be bypassed with descriptive label")
    s = clone(good_spec)
    s["claims"][0]["text"] = "ground truth causes faster search"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "English causal word rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "This can prove association"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "English prove rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "Because the target became more compact, distance fell"
    check(cs.validate_spec(s)[0] == [], "because is not misread as cause", str(cs.validate_spec(s)[0]))
    s = clone(good_spec)
    s["claims"][0]["text"] = "This does not imply causality; the result is not necessarily causal"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "causal vocabulary rejected even when negated")
    s = clone(good_spec)
    s["claims"][0]["text"] = "这是观察性关联，仅相关，不推断机制"
    check(cs.validate_spec(s)[0] == [], "observational wording without causal vocabulary tolerated", str(cs.validate_spec(s)[0]))
    s = clone(good_spec)
    s["claims"][0]["text"] = "This is an observational association only"
    check(cs.validate_spec(s)[0] == [], "English observational wording tolerated", str(cs.validate_spec(s)[0]))
    s = clone(good_spec)
    s["claims"][0]["text"] = "这是观察性关联，不导致因果，也不证明因果"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "negated causal vocabulary rejected with reword hint")
    s = clone(good_spec)
    s["claims"][0]["text"] = "因目标压缩导致搜索变快"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "Chinese 导致 inside compound clause rejected")
    s = clone(good_spec)
    s["claims"][0]["contrast"] = ["mfc_target_compression", "mfc_fast_dispersion_orth", "mfc_distractor_expansion_parallel"]
    check(any("only space may differ" in e for e in cs.validate_spec(s)[0]), "geometry_change mixed-effect contrasts rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "不同条件下导致变化"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "不同 + 导致 is not treated as negation")
    s = clone(good_spec)
    s["claims"][0]["text"] = "不仅相关而且导致变化"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "不仅 + 导致 is not treated as negation")
    s = clone(good_spec)
    s["claims"][0]["text"] = "This is not only correlated but causal"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "not only + causal rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "No doubt this proves causality"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "No doubt this proves causality rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "Causality is not claimed"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "postfix negation rejected with vocabulary rule")
    s = clone(good_spec)
    s["claims"][0]["text"] = "This is not necessarily a causal relationship"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "not necessarily a causal rejected with vocabulary rule")
    s = clone(good_spec)
    s["claims"][0]["text"] = "Causality has not been established"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "postfix has not been established rejected with vocabulary rule")
    s = clone(good_spec)
    s["claims"][0]["text"] = "This is not only causal but also predictive"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "not only causal rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "非常显著的变化导致搜索变快"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "非常 + 导致 rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "未来条件导致变化"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "未来 + 导致 rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "无关变量导致变化"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "无关 + 导致 rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "目标压缩与搜索变快存在因果关系"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "因果关系 rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "目标压缩归因于搜索变快"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "归因 rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "目标压缩引发搜索变快"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "引发 rejected")
    s = clone(good_spec)
    s["embedding"]["center"] = "false"
    check(any("embedding.center must be a JSON boolean" in e for e in cs.validate_spec(s)[0]), "string embedding.center rejected")
    s = clone(good_spec)
    s["embedding"]["seed"] = "7"
    check(any("embedding.seed must be an integer" in e for e in cs.validate_spec(s)[0]), "string embedding.seed rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "target compression causing faster search"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "causing rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "a causally relevant effect"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "causally rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "the causative mechanism"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "causative rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "proving a link"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "proving rejected")
    s = clone(good_spec)
    s["claims"][0]["text"] = "This is not necessarily causal"
    check(any("causal wording" in e for e in cs.validate_spec(s)[0]), "not necessarily causal rejected with vocabulary rule")
    s = clone(good_spec)
    s["filt"] = {"x": 1}
    check(any("unknown top-level field: filt" in e for e in cs.validate_spec(s)[0]), "unknown top-level field rejected")
    s = clone(good_spec)
    s["contrasts"][0]["filt"] = {}
    check(any("unknown field filt" in e for e in cs.validate_spec(s)[0]), "unknown contrast field rejected")
    s = clone(good_spec)
    del s["meta_columns"]
    check(any("missing required field: meta_columns" in e for e in cs.validate_spec(s)[0]), "missing meta_columns rejected")
    s = clone(good_spec)
    s["contrasts"][-1]["expected"] = "lt"
    check(any("separation statistic is non-negative" in e for e in cs.validate_spec(s)[0]), "separation with expected lt rejected")
    s = clone(good_spec)
    s["contrasts"][0]["filter"] = "oops"
    errs_bad_filter, _w = cs.validate_spec(s)
    check(any("filter must be an object" in e for e in errs_bad_filter), "malformed filter returns error list without crash", str(errs_bad_filter[:2]))
    s = clone(good_spec)
    s["contrasts"][0]["filter"] = {"bad": {"x": 1}}
    errs_nested_filter, _w = cs.validate_spec(s)
    check(any("filter[bad]" in e for e in errs_nested_filter), "nested dict filter returns error list without crashing", str(errs_nested_filter[:2]))
    s = clone(good_spec)
    for cobj in s["contrasts"]:
        if cobj["id"] == "mfc_cue_to_search_compression":
            cobj["filter"]["role"] = ["target", "cue"]
    check(cs.validate_spec(s)[0] == [], "filter list order does not change signature", str(cs.validate_spec(s)[0]))
    s = clone(good_spec)
    s["claims"][0]["direction"] = "gt"
    e_s, w_s = cs.validate_spec(s)
    check(e_s == [] and any("differs from contrast expected" in w or "not the expected direction" in w for w in w_s), "claim direction mismatch is a warning")
    s = clone(good_spec)
    s["contrasts"][0]["id"] = "Bad ID"
    check(any("id must match" in e for e in cs.validate_spec(s)[0]), "invalid slug rejected")
    s = clone(good_spec)
    s["contrasts"] = [c for c in s["contrasts"] if c["expected"] != "ne"]
    s["claims"] = []
    check(any("negative-control contrast" in e for e in cs.validate_spec(s)[0]), "spec without ne contrast rejected")
    s = clone(good_spec)
    del s["seed"]
    check(any("missing required field: seed" in e for e in cs.validate_spec(s)[0]), "missing seed rejected")

    # ---------- linear algebra and axis decomposition ----------
    check(approx(mf.dot([1, 2], [3, 4]), 11.0), "dot product")
    check(approx(mf.norm([3, 4]), 5.0), "norm")
    check(math.isfinite(mf.norm([1e308, 0.0])) and mf.norm([1e308, 0.0]) > 1e307, "norm stable for huge magnitudes")
    huge_axis = mf.SessionAxis([{"meta": {}, "vec": [1e308, 0.0]}, {"meta": {}, "vec": [1e308, 1e308]}])
    check(math.isfinite(huge_axis.u[0]) and approx(mf.norm(huge_axis.u), 1.0, 1e-9), "SessionAxis stable for huge magnitudes")
    check(approx(mf.euclid([0, 0], [3, 4]), 5.0), "euclid")
    check(approx(mf.euclid([1e200], [-1e200]), 2e200, 1e-6), "euclid stable for huge magnitudes")
    check(approx(mf.angle_deg([1e200, 0], [-1e200, 0]), 180.0, 1e-6), "angle stable for huge magnitudes")
    check(approx(mf.centroid([[1, 3], [5, 7]])[0], 3.0), "centroid x")
    check(approx(mf.centroid([[1, 3], [5, 7]])[1], 5.0), "centroid y")
    expect_raises(mf.DegenerateError, lambda: mf.centroid([]), "empty centroid raises")
    check(approx(mf.angle_deg([1, 0], [0, 1]), 90.0), "angle 90")
    check(approx(mf.angle_deg([2, 0], [5, 0]), 0.0), "angle 0 for scaled vectors")
    check(approx(mf.angle_deg([1, 0], [-1, 0]), 180.0), "angle 180")
    check(mf.angle_deg([0, 0], [1, 0]) is None, "angle with zero vector is None")

    rows = [{"meta": {"session": "s", "condition": "a"}, "vec": [1.0, 1.0]},
            {"meta": {"session": "s", "condition": "b"}, "vec": [1.0, -1.0]}]
    axis = mf.SessionAxis(rows)
    check(approx(axis.u[0], 1.0) and approx(axis.u[1], 0.0), "axis aligns with mean [1,0]")
    v = [3.0, 4.0]
    p = axis.parallel(v)
    o = axis.orth(v)
    check(approx(p, 3.0), "parallel projection scalar")
    check(approx(o[0], 0.0) and approx(o[1], 4.0), "orthogonal projection vector")
    check(approx(mf.dot(o, axis.u), 0.0), "orth vector perpendicular to u")
    check(approx(o[0] ** 2 + o[1] ** 2 + p ** 2, mf.norm(v) ** 2), "Pythagorean reconstruction")
    check(axis.project(v, "full") == v, "full projection identity")
    check(axis.project(v, "parallel") == [p], "parallel projection returns 1D scalar")
    zero_rows = [{"meta": {"session": "s", "condition": "a"}, "vec": [1.0, -1.0]},
                 {"meta": {"session": "s", "condition": "b"}, "vec": [-1.0, 1.0]}]
    expect_raises(mf.DegenerateError, lambda: mf.SessionAxis(zero_rows), "zero mean axis raises")
    expect_raises(mf.InputError, lambda: axis.project([1.0], "bogus"), "unknown space raises")

    theta = 0.7
    rot = lambda x: [math.cos(theta) * x[0] - math.sin(theta) * x[1],
                     math.sin(theta) * x[0] + math.cos(theta) * x[1]]
    rot_rows = [{"meta": r["meta"], "vec": rot(r["vec"])} for r in rows]
    axis_rot = mf.SessionAxis(rot_rows)
    ru = rot(axis.u)
    check(approx(axis_rot.u[0], ru[0], 1e-9) and approx(axis_rot.u[1], ru[1], 1e-9), "axis rotates equivariantly")
    o_rot = axis_rot.orth(rot(v))
    check(approx(mf.norm(o_rot), mf.norm(o), 1e-9), "orth length invariant under rotation")

    # ---------- geometry metrics ----------
    two = [{"meta": {}, "vec": [0.0, 0.0]}, {"meta": {}, "vec": [3.0, 0.0]}, {"meta": {}, "vec": [0.0, 4.0]}]
    dmean = mf.mean_pairwise(two, mf.SessionAxis([{"meta": {}, "vec": [1.0, 0.0]}, {"meta": {}, "vec": [1.0, 1.0]}]), "full", "distance")
    check(approx(dmean, (3.0 + 4.0 + 5.0) / 3.0), "mean pairwise distance 3-4-5", str(dmean))
    check(mf.mean_pairwise(two[:1], axis, "full", "distance") is None, "single row dispersion is None")
    check(mf.mean_pairwise_vectors([[0.0, 0.0], [1.0, 0.0]], "angle") is None, "zero-norm vector in angle metric returns None")
    a_rows = [{"meta": {}, "vec": [1.0, 0.0]}, {"meta": {}, "vec": [1.0, 0.2]}]
    b_rows = [{"meta": {}, "vec": [3.0, 0.0]}, {"meta": {}, "vec": [3.0, 0.2]}]
    sep_axis = mf.SessionAxis([{"meta": {}, "vec": [1.0, 0.0]}, {"meta": {}, "vec": [2.0, 0.0]}])
    check(approx(mf.separation(a_rows, b_rows, sep_axis, "full"), 20.0), "separation formula", str(mf.separation(a_rows, b_rows, sep_axis, "full")))
    check(approx(mf.separation(a_rows, a_rows, sep_axis, "full"), 0.0), "identical groups separation 0")
    same_rows = [{"meta": {}, "vec": [1.0, 0.0]}, {"meta": {}, "vec": [1.0, 0.0]}]
    check(mf.separation(same_rows[:1], same_rows[1:], sep_axis, "full") is None, "zero pooled radius returns None")
    ang_mean = mf.mean_pairwise([{"meta": {}, "vec": [1.0, 0.0]}, {"meta": {}, "vec": [0.0, 1.0]}], sep_axis, "full", "angle")
    check(ang_mean is not None and 0 <= ang_mean <= 180, "angle metric in range")

    # ---------- CSV loader ----------
    meta, neuron_cols, data_rows = mf.load_csv(ROOT / "examples" / "synthetic_population.csv", good_spec["meta_columns"])
    check(len(data_rows) == 120, "synthetic rows 120", str(len(data_rows)))
    check(len(neuron_cols) == 12, "synthetic neuron columns 12", str(len(neuron_cols)))
    check(len(meta) == 9, "synthetic meta columns 9", str(len(meta)))
    check(sorted({r["meta"]["session"] for r in data_rows}) == ["mfc_s1", "mfc_s2", "mfc_s3", "mtl_s1", "mtl_s2", "mtl_s3"], "six sessions present")
    check(sum(1 for r in data_rows if r["meta"]["region"] == "MFC") == 60, "60 MFC rows")
    check(sum(1 for r in data_rows if r["meta"]["role"] == "target") == 48, "48 target rows")
    check(len(data_rows[0]["vec"]) == 12, "row vectors length 12")

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        meta_cols = ["session", "condition", "grp"]
        make_csv(td / "ok.csv", ["session", "condition", "grp", "n1", "n2"],
                 [["s1", "a", "x", "1", "2"], ["s1", "b", "y", "3", "4"]])
        _, nc, rr = mf.load_csv(td / "ok.csv", meta_cols)
        check(len(rr) == 2 and nc == ["n1", "n2"], "loader reads basic CSV")
        (td / "bom.csv").write_text("\ufeffsession,condition,n1\ns1,a,1\n", encoding="utf-8")
        check(len(mf.load_csv(td / "bom.csv", ["session", "condition"])[2]) == 1, "loader accepts BOM")
        make_csv(td / "dup.csv", ["session", "condition", "n1"], [["s1", "a", "1"], ["s1", "a", "2"]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "dup.csv", meta_cols), "duplicate condition rejected")
        make_csv(td / "nan.csv", ["session", "condition", "n1"], [["s1", "a", "nan"]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "nan.csv", meta_cols), "NaN rejected")
        make_csv(td / "inf.csv", ["session", "condition", "n1"], [["s1", "a", "inf"]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "inf.csv", meta_cols), "Inf rejected")
        make_csv(td / "txt.csv", ["session", "condition", "n1"], [["s1", "a", "abc"]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "txt.csv", meta_cols), "non-numeric rejected")
        make_csv(td / "emptyval.csv", ["session", "condition", "n1"], [["s1", "a", ""]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "emptyval.csv", meta_cols), "empty neuron value rejected")
        make_csv(td / "missing.csv", ["condition", "n1"], [["a", "1"]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "missing.csv", meta_cols), "missing session column rejected")
        make_csv(td / "nodata.csv", ["session", "condition", "n1"], [])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "nodata.csv", meta_cols), "header-only CSV rejected")
        make_csv(td / "dupcol.csv", ["session", "condition", "n1", "n1"], [["s1", "a", "1", "2"]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "dupcol.csv", meta_cols), "duplicate column rejected")
        make_csv(td / "nocols.csv", ["session", "condition"], [["s1", "a"]])
        expect_raises(mf.InputError, lambda: mf.load_csv(td / "nocols.csv", meta_cols), "no neuron columns rejected")

        spec = clone(good_spec)
        report = mf.analyze(ROOT / "examples" / "synthetic_population.csv", spec)
        check(report["n_rows"] == 120 and report["n_neurons"] == 12, "report counts")
        check(len(report["sessions"]) == 6, "report sessions 6")
        check(report["degenerate_sessions"] == [], "no degenerate sessions")
        check(report["boundary"] == spec["boundary"], "report carries boundary verbatim")
        check(report["claims"] == spec["claims"], "report carries claims")
        by_id = {c["id"]: c for c in report["contrasts"]}
        check(len(by_id) == 12, "twelve contrasts", str(len(by_id)))
        for cid, c in by_id.items():
            check(c["status"] == "ok", f"{cid} status ok", str(c.get("status")))
            if c["expected"] == "ne":
                check(c.get("direction_match") is None, f"{cid} direction_match is null for ne")
                check(c.get("null_consistent") is True, f"{cid} null_consistent true")
                check(c.get("permutation_p", 0) >= 0.05, f"{cid} null p >= 0.05", str(c.get("permutation_p")))
            else:
                check(c.get("direction_match") is True, f"{cid} direction match")
                check(c.get("permutation_p") is not None, f"{cid} has permutation p")
        check(by_id["mfc_target_compression"]["observed_mean"] < 0, "target compression negative diff")
        check(by_id["mfc_target_compression"]["mean_ratio"] < 1.0, "target compression ratio < 1")
        check(by_id["mfc_target_compression"]["permutation_p"] < 0.05, "target compression significant")
        check(by_id["mfc_target_compression_orth"]["observed_mean"] < 0, "target compression orth negative")
        check(by_id["mfc_target_compression_orth"]["permutation_p"] < 0.05, "target compression orth significant")
        check(by_id["mfc_target_compression_parallel"]["permutation_p"] > 0.5, "target compression parallel null")
        check(by_id["mfc_distractor_expansion"]["observed_mean"] > 0, "distractor expansion positive diff")
        check(by_id["mfc_distractor_expansion"]["mean_ratio"] > 1.0, "distractor expansion ratio > 1")
        check(by_id["mfc_distractor_expansion"]["permutation_p"] < 0.05, "distractor expansion significant")
        check(by_id["mfc_distractor_expansion_orth"]["permutation_p"] < 0.05, "distractor expansion orth significant")
        check(by_id["mfc_distractor_expansion_parallel"]["permutation_p"] > 0.5, "distractor expansion parallel null")
        check(by_id["mfc_fast_dispersion_full"]["observed_mean"] > 0 and by_id["mfc_fast_dispersion_full"]["permutation_p"] < 0.05, "fast full dispersion significant")
        check(by_id["mfc_fast_dispersion_orth"]["observed_mean"] > 0 and by_id["mfc_fast_dispersion_orth"]["permutation_p"] < 0.05, "fast orth dispersion significant")
        check(by_id["mfc_fast_dispersion_parallel"]["permutation_p"] > 0.5, "parallel null control p high", str(by_id["mfc_fast_dispersion_parallel"]["permutation_p"]))
        check(by_id["mfc_fast_dispersion_orth"]["space"] == "orth", "space label orth")
        check(by_id["mtl_fast_dispersion_orth"]["permutation_p"] > 0.05, "MTL negative control p > 0.05")
        check(by_id["mfc_cue_to_search_compression"]["observed_mean"] < 0 and by_id["mfc_cue_to_search_compression"]["permutation_p"] < 0.05, "cue to search compaction")
        check(by_id["mfc_target_vs_distractor_orth"]["observed_mean"] > 0 and by_id["mfc_target_vs_distractor_orth"]["permutation_p"] < 0.05, "target vs distractor separation significant")
        check(by_id["mfc_fast_dispersion_orth"]["n_sessions"] == 3, "MFC contrast uses 3 sessions")
        check(len(by_id["mfc_fast_dispersion_orth"]["sessions_skipped"]) == 3, "MTL sessions skipped for MFC filter")
        check(by_id["mtl_fast_dispersion_orth"]["permutations"] == 200, "per-contrast permutation override honoured")
        check(by_id["mfc_fast_dispersion_orth"]["permutations"] == 400, "top-level permutations inherited")
        check(all("p_holm" in c for c in report["contrasts"] if c.get("permutation_p") is not None), "Holm-adjusted p present for every contrast with raw p")
        check(by_id["mfc_cue_to_search_compression"]["significant_0_05"] is True and by_id["mfc_cue_to_search_compression"]["significant_holm_0_05"] is False, "raw p < .05 but Holm p > .05 is flagged as non-significant for confirmatory use")
        check(all("significant_holm_0_05" in c for c in report["contrasts"] if "p_holm" in c), "significant_holm_0_05 present")
        check(all(c["p_holm"] >= c["permutation_p"] and c["p_holm"] <= 1.0 for c in report["contrasts"] if "p_holm" in c), "Holm p >= raw p and <= 1")
        check(report["embedding_scope"] == "session", "embedding scope defaults to session")
        embs = report["embeddings"]
        check(len(embs) == 6, "six per-session embeddings", str(len(embs)))
        check(all(e["status"] == "ok" for e in embs), "all per-session embeddings ok")
        check(all(len(e["explained_variance_ratio"]) == 3 for e in embs), "each embedding has 3 components")
        check(all(sum(e["explained_variance_ratio"]) <= 1.000001 for e in embs), "each evr sum <= 1")
        check(all(len(e["coordinates"]) == 20 for e in embs), "each session embedding has 20 rows")
        check(all(e["session"] == sid for e, sid in zip(embs, sorted(report["sessions"]))), "embeddings sorted by session")
        report2 = mf.analyze(ROOT / "examples" / "synthetic_population.csv", spec)
        check(json.dumps(report, sort_keys=True) == json.dumps(report2, sort_keys=True), "analysis is deterministic")
        md = mf.render_markdown(report)
        check("p_holm" in md and "uncorrected per contrast" in md, "markdown carries p_holm and multiple-comparison note")
        check("Neural-manifold report" in md and "mfc_target_compression" in md, "markdown render")
        check("## Boundary" in md and "## Claims" in md and "## PCA embeddings (per session)" in md, "markdown carries boundary/claims/pca")
        check("do not establish causation" in md and "null_consistent" in md, "markdown carries causal boundary and null_consistent")
        check("| n_sessions |" in md and "null_consistent=n/a" in md and "| n/a |" in md, "markdown includes n_sessions and n/a formatting")

        s_pooled = clone(spec)
        s_pooled["embedding"]["scope"] = "pooled"
        rep_pooled = mf.analyze(ROOT / "examples" / "synthetic_population.csv", s_pooled)
        check(rep_pooled["embedding_scope"] == "pooled", "pooled scope reported")
        check("descriptive visualization only" in rep_pooled["pooled_embedding"]["warning"], "pooled embedding carries warning")
        md_pooled = mf.render_markdown(rep_pooled)
        check("descriptive only" in md_pooled, "pooled wording in markdown")

        ne_ctrl = next(c for c in spec["contrasts"] if c["id"] == "mfc_fast_dispersion_parallel")

        def spec_with(contrasts, permutations=99):
            sp = clone(spec)
            sp["contrasts"] = contrasts
            sp["claims"] = []
            sp["permutations"] = permutations
            return sp

        no_match = dict(spec["contrasts"][0], id="no_match", filter={"region": "NOPE"})
        no_match_null = dict(ne_ctrl, id="no_match_null", filter={"region": "NOPE"})
        rep_none = mf.analyze(ROOT / "examples" / "synthetic_population.csv", spec_with([no_match, no_match_null]))
        check(all(c["status"] == "not_evaluable" for c in rep_none["contrasts"]), "no-match contrasts not evaluable")

        angle_c = dict(spec["contrasts"][0], id="angle_compression", metric="angle", permutations=99)
        rep_angle = mf.analyze(ROOT / "examples" / "synthetic_population.csv", spec_with([angle_c, ne_ctrl]))
        check(rep_angle["contrasts"][0]["status"] == "ok", "angle metric runs")
        check(rep_angle["contrasts"][0]["observed_mean"] < 0, "angle compression direction")

        too_few = dict(spec["contrasts"][0], id="too_few", filter={"region": "MFC", "condition": "tfirst_1"})
        rep_small = mf.analyze(ROOT / "examples" / "synthetic_population.csv", spec_with([too_few, ne_ctrl]))
        check(rep_small["contrasts"][0]["status"] == "not_evaluable", "insufficient group size not evaluable")

        make_csv(td / "degen.csv", ["session", "condition", "stage", "role", "fixation", "rt_group", "n1", "n2"],
                 [["s1", "a", "search", "target", "first", "fast", "1", "0"],
                  ["s1", "b", "search", "target", "refixation", "fast", "-1", "0"],
                  ["s2", "a", "search", "target", "first", "fast", "2", "0"],
                  ["s2", "c", "search", "target", "first", "fast", "2.2", "0"],
                  ["s2", "b", "search", "target", "refixation", "slow", "2", "0.5"],
                  ["s2", "d", "search", "target", "refixation", "slow", "2.2", "0.5"]])
        deg_c = dict(spec["contrasts"][0], id="deg_test", filter={"stage": "search", "role": "target"},
                     expected="lt", permutations=99)
        deg_null = dict(ne_ctrl, id="deg_null", filter={"stage": "search", "role": "target"},
                        split_field="fixation", a="first", b="refixation", expected="ne")
        s_deg = spec_with([deg_c, deg_null])
        rep_deg = mf.analyze(td / "degen.csv", s_deg)
        check(len(rep_deg["degenerate_sessions"]) == 1 and rep_deg["degenerate_sessions"][0]["session"] == "s1", "partial degenerate session recorded")
        check(rep_deg["contrasts"][0]["status"] == "ok", "valid session evaluated despite partial degenerate")
        make_csv(td / "alldegen.csv", ["session", "condition", "stage", "role", "fixation", "n1", "n2"],
                 [["s1", "a", "search", "target", "first", "1", "0"],
                  ["s1", "b", "search", "target", "refixation", "-1", "0"]])
        expect_raises(mf.DegenerateError, lambda: mf.analyze(td / "alldegen.csv", s_deg), "all-degenerate sessions raise")

        (td / "bom_spec.json").write_text("\ufeff" + json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        rc, out, err = run_cli("check_spec.py", [str(td / "bom_spec.json")])
        check(rc == 0, "CLI check_spec accepts UTF-8 BOM JSON", f"rc={rc} {err[:80]}")

        line_rows = [{"meta": {"session": "s", "condition": f"c{i}"}, "vec": [float(i), 2.0 * i, 0.0]} for i in range(5)]
        emb_line = mf.pca_embedding(line_rows, k=2)
        check(emb_line["status"] == "ok", "line PCA ok")
        check(approx(emb_line["explained_variance_ratio"][0], 1.0, 1e-6), "line PCA first ratio 1")
        check(len(emb_line["components"]) == 1, "rank-1 PCA stops after 1 component")
        const_rows = [{"meta": {"session": "s", "condition": f"c{i}"}, "vec": [1.0, 1.0]} for i in range(3)]
        check(mf.pca_embedding(const_rows)["status"] == "degenerate", "constant PCA degenerate")
        check(mf.pca_embedding(line_rows, k=2)["components"] == emb_line["components"], "PCA deterministic")

        rc, out, err = run_cli("check_spec.py", [str(ROOT / "examples" / "spec_good.json")])
        check(rc == 0 and "PASS" in out, "CLI check_spec good exit 0")
        rc, out, err = run_cli("check_spec.py", [str(ROOT / "examples" / "spec_bad_claim.json")])
        check(rc == 1 and "FAIL" in out, "CLI check_spec bad exit 1")
        rc, out, err = run_cli("check_spec.py", [str(td / "nope.json")])
        check(rc == 2, "CLI check_spec missing file exit 2")
        rc, out, err = run_cli("manifold.py", ["analyze", "--data", str(ROOT / "examples" / "synthetic_population.csv"),
                                               "--spec", str(ROOT / "examples" / "spec_good.json"),
                                               "--out", str(td / "r.json"), "--md", str(td / "r.md")])
        check(rc == 0 and (td / "r.json").exists() and (td / "r.md").exists(), "CLI manifold analyze exit 0")
        rc, out, err = run_cli("manifold.py", ["analyze", "--data", str(ROOT / "examples" / "synthetic_population.csv"),
                                               "--spec", str(ROOT / "examples" / "spec_bad_claim.json"), "--out", str(td / "x.json")])
        check(rc == 2, "CLI manifold bad spec exit 2")
        rc, out, err = run_cli("manifold.py", ["analyze", "--data", str(ROOT / "examples" / "synthetic_population.csv"),
                                               "--spec", str(td / "nope.json"), "--out", str(td / "x.json")])
        check(rc == 2 and "cannot read spec" in err, "CLI manifold missing spec exit 2 cleanly", f"rc={rc} {err[:80]}")
        rc, out, err = run_cli("manifold.py", ["analyze", "--data", str(td / "alldegen.csv"),
                                               "--spec", str(ROOT / "examples" / "spec_good.json"), "--out", str(td / "x.json")])
        check(rc == 3, "CLI manifold degenerate exit 3", f"rc={rc} err={err[:120]}")
        rc, out, err = run_cli("manifold.py", ["--version"])
        check(rc == 0 and mf.VERSION in out, "CLI manifold version")
        rc, out, err = run_cli("attention_manifold.py", ["analyze", "--input", str(ROOT / "examples" / "transformer_demo.json"),
                                                         "--out", str(td / "attn.json")])
        check(rc == 0 and (td / "attn.json").exists(), "CLI attention analyze exit 0")
        rc, out, err = run_cli("attention_manifold.py", ["analyze", "--input", str(td / "missing.json"), "--out", str(td / "a.json")])
        check(rc == 2 and "cannot read input" in err, "CLI attention missing input exit 2 cleanly", f"rc={rc} {err[:120]}")
        bad_json = td / "bad.json"
        bad_json.write_text("{not json", encoding="utf-8")
        rc, out, err = run_cli("attention_manifold.py", ["analyze", "--input", str(bad_json), "--out", str(td / "a.json")])
        check(rc == 2 and "cannot read input" in err, "CLI attention bad JSON exit 2 cleanly", f"rc={rc}")
        rc, out, err = run_cli("attention_manifold.py", ["analyze", "--input", str(ROOT / "examples" / "transformer_demo.json"),
                                                         "--out", str(td / "sub" / "ok.json")])
        check(rc == 0 and (td / "sub" / "ok.json").exists(), "CLI attention creates output directory")

    # ---------- attention module ----------
    check(am.transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]], "transpose")
    check(am.matmul([[1, 2], [3, 4]], [[5], [6]]) == [[17], [39]], "matmul")
    expect_raises(am.InputError, lambda: am.matmul([[1, 2, 3]], [[1], [2]]), "matmul shape mismatch rejected")
    check(approx(am.norm([3, 4]), 5.0), "attention norm")
    row = am.softmax_row([0.0, 0.0])
    check(approx(row[0], 0.5) and approx(row[1], 0.5), "softmax uniform")
    check(approx(sum(am.softmax_row([1.0, 2.0, 3.0])), 1.0), "softmax sums to 1")
    big = am.softmax_row([1000.0, 1000.0])
    check(approx(big[0], 0.5) and approx(big[1], 0.5), "softmax numerically stable")
    expect_raises(am.DegenerateError, lambda: am.softmax_row([]), "empty softmax raises")
    expect_raises(am.InputError, lambda: am.validate_matrix([], "x"), "empty matrix rejected")
    expect_raises(am.InputError, lambda: am.validate_matrix([[1, 2], [3]], "x"), "ragged matrix rejected")
    expect_raises(am.InputError, lambda: am.validate_matrix([[1, float("nan")]], "x"), "NaN matrix rejected")
    expect_raises(am.InputError, lambda: am.validate_matrix([[10 ** 400]], "x"), "huge int matrix rejected as InputError")
    expect_raises(am.InputError, lambda: am.validate_matrix([[True, 1]], "x"), "bool matrix rejected")

    check(approx(am.effective_rank([[1, 0], [0, 1]]), 2.0, 1e-6), "effective rank orthonormal rows = 2")
    check(approx(am.effective_rank([[1, 2], [2, 4]]), 1.0, 1e-6), "effective rank collinear rows = 1")
    check(approx(am.effective_rank([[1e-7, 0], [0, 1e-7]]), 2.0, 1e-6), "effective rank small-scale identity = 2")
    check(approx(am.effective_rank([[1e-7, 1e-7], [1e-7, 1e-7]]), 1.0, 1e-6), "effective rank small-scale non-diagonal rank-1 = 1")
    r2 = 1e-7 * 0.70710678
    check(approx(am.effective_rank([[r2, -r2], [r2, r2]]), 2.0, 1e-6), "effective rank small-scale rotated rank-2 = 2")
    check(approx(am.effective_rank([[1e-7, 0], [0, 0]]), 1.0, 1e-6), "effective rank small-scale rank-1 = 1")
    expect_raises(am.DegenerateError, lambda: am.effective_rank([[0, 0], [0, 0]]), "zero matrix effective rank raises")

    ang_same = am.principal_angles_deg([[1, 0], [0, 1]], [[2, 0], [0, 3]])
    check(all(approx(a, 0.0, 1e-5) for a in ang_same), "identical subspaces angles 0", str(ang_same))
    ang_orth = am.principal_angles_deg([[1, 0], [0, 0]], [[0, 0], [0, 1]])
    check(len(ang_orth) == 1 and approx(ang_orth[0], 90.0, 1e-5), "orthogonal subspaces angle 90", str(ang_orth))
    ang_n4 = am.principal_angles_deg([[0], [0], [0], [1]], [[1, 0], [0, 1], [0, 0], [0, 0]])
    check(len(ang_n4) == 1 and approx(ang_n4[0], 90.0, 1e-5), "principal angles use all ambient dimensions (N>k)", str(ang_n4))
    r = 0.7071067811865476
    ang_blocks = am.principal_angles_deg(
        [[r, 0], [r, 0], [0, 1], [0, 0]],
        [[r, 0], [-r, 0], [0, 0], [0, 1]])
    check(len(ang_blocks) == 2 and all(approx(a, 90.0, 1e-4) for a in ang_blocks), "rotated block subspaces in R^4 angle 90,90", str(ang_blocks))
    expect_raises(am.DegenerateError, lambda: am.principal_angles_deg([[0, 0], [0, 0]], [[1, 0], [0, 1]]), "zero column space raises")
    ang_noise = am.principal_angles_deg([[1, 0], [0, 1]], [[1, 0], [0, 1e-14]])
    check(len(ang_noise) == 1 and approx(ang_noise[0], 0.0, 1e-5), "relative threshold drops tiny noise column", str(ang_noise))
    ang_scaled = am.principal_angles_deg([[1e-10, 0], [0, 1e-10]], [[1, 0], [0, 1]])
    check(len(ang_scaled) == 2 and all(approx(a, 0.0, 1e-5) for a in ang_scaled), "tiny uniform scaling keeps identical subspaces", str(ang_scaled))


    pe = am.sinusoidal_pe([0, 1, 2], 4)
    check(pe[0] == [0.0, 1.0, 0.0, 1.0], "PE at position 0")
    check(approx(pe[1][0], math.sin(1.0)) and approx(pe[1][1], math.cos(1.0)), "PE at position 1 high freq")
    check(approx(pe[1][2], math.sin(1.0 / 100.0)) and approx(pe[1][3], math.cos(1.0 / 100.0)), "PE at position 1 low freq")
    expect_raises(am.InputError, lambda: am.sinusoidal_pe([0], 5), "odd d_model PE rejected")
    check(am.cosine([1, 0], [0, 0]) is None, "cosine zero vector None")
    check(approx(am.cosine([1, 0], [1, 0]), 1.0), "cosine identical 1")

    demo_payload = json.loads((ROOT / "examples" / "transformer_demo.json").read_text(encoding="utf-8"))
    demo = am.analyze_attention(demo_payload)
    check(demo["n_heads"] == 2 and len(demo["heads"]) == 2, "demo two heads")
    for h in demo["heads"]:
        check(all(approx(s, 1.0, 1e-6) for s in h["row_sums"]), f"{h['name']} row sums 1")
        check(0.0 <= h["normalized_entropy"] <= 1.000001, f"{h['name']} normalized entropy range")
        check(0.0 < h["mean_max_weight"] <= 1.0, f"{h['name']} max weight range")
        check(len(h["attention"]) == 4 and len(h["attention"][0]) == 4, f"{h['name']} attention shape 4x4")
        check(h["q_effective_rank"] >= 1.0, f"{h['name']} q effective rank")
    check(len(demo["head_pairs"]) == 1, "one head pair")
    check(all("q_rank" in h and "k_rank" in h for h in demo["heads"]), "head ranks reported")
    check(demo["head_pairs"][0]["q_rank_a"] == 2 and demo["head_pairs"][0]["q_rank_b"] == 3 and demo["head_pairs"][0]["same_rank"] is False, "pair reports ranks and same_rank flag")
    hp = demo["head_pairs"][0]
    check(len(hp["principal_angles_deg"]) == 2, "two principal angles")
    check(all(0.0 <= a <= 90.0001 for a in hp["principal_angles_deg"]), "principal angles in [0,90]")
    check(approx(hp["principal_angles_deg"][0], 0.0, 1e-4) and approx(hp["principal_angles_deg"][1], 45.0, 1e-4),
          "demo head principal angles are [0, 45]", str(hp["principal_angles_deg"]))
    pe_sum = demo["positional_encoding"]
    check(pe_sum["d_model"] == 6 and len(pe_sum["wavelengths"]) == 3, "PE summary wavelengths")
    check(pe_sum["wavelength_ratio"] > 1.0, "PE wavelength ratio > 1")
    check(len(pe_sum["adjacent_cosine"]) == 3, "demo adjacent cosine has 3 pairs")
    check(all(-1.0 <= x["cosine_similarity"] <= 1.0 for x in pe_sum["adjacent_cosine"]), "adjacent cosine range")
    res8 = am.analyze_attention(dict(demo_payload, positions=list(range(8))))
    check(len(res8["positional_encoding"]["adjacent_cosine"]) == 7, "all adjacent position pairs emitted (no truncation)")
    expect_raises(am.InputError, lambda: am.analyze_attention(dict(demo_payload, positions=[0, float("nan")])), "NaN position rejected")
    expect_raises(am.InputError, lambda: am.analyze_attention(dict(demo_payload, positions=[10 ** 400])), "huge integer position rejected")
    expect_raises(am.InputError, lambda: am.analyze_attention({"tokens": ["a"], "X": [[1, 2]], "n_heads": 3, "Wq": [[1, 0], [0, 1]], "Wk": [[1, 0], [0, 1]], "Wv": [[1, 0], [0, 1]]}), "n_heads not dividing d_model rejected")
    expect_raises(am.InputError, lambda: am.analyze_attention({"tokens": ["a"], "X": [[1, 2]], "n_heads": True, "Wq": [[1, 0], [0, 1]], "Wk": [[1, 0], [0, 1]], "Wv": [[1, 0], [0, 1]]}), "bool n_heads rejected")
    expect_raises(am.InputError, lambda: am.analyze_attention({"tokens": [], "X": [[1, 2]], "n_heads": 1, "Wq": [[1, 0], [0, 1]], "Wk": [[1, 0], [0, 1]], "Wv": [[1, 0], [0, 1]]}), "empty tokens rejected")
    expect_raises(am.InputError, lambda: am.analyze_attention({"tokens": ["a", "b"], "X": [[1, 2]], "n_heads": 1, "Wq": [[1, 0], [0, 1]], "Wk": [[1, 0], [0, 1]], "Wv": [[1, 0], [0, 1]]}), "X row count mismatch rejected")
    expect_raises(am.DegenerateError, lambda: am.analyze_attention({"tokens": ["a", "b"], "X": [[0, 0], [0, 0]], "n_heads": 1, "Wq": [[1, 0], [0, 1]], "Wk": [[1, 0], [0, 1]], "Wv": [[1, 0], [0, 1]]}), "zero Q/K degenerate")

    direct_heads = {
        "tokens": ["a", "b"],
        "heads": [{"name": "hA", "Q": [[1, 0], [0, 1]], "K": [[1, 0], [0, 1]], "V": [[1, 0], [0, 1]]},
                  {"name": "hB", "Q": [[1, 0], [0, 1]], "K": [[1, 0], [0, 1]], "V": [[1, 0], [0, 1]]}]
    }
    direct = am.analyze_attention(direct_heads)
    check(direct["n_heads"] == 2 and direct["head_pairs"][0]["max_angle_deg"] < 1e-4, "direct head input identical heads angle 0")
    expect_raises(am.InputError, lambda: am.analyze_attention({"tokens": ["a"], "heads": [{"Q": [[1]], "K": [[1]], "V": [[1]]}], "positions": [0]}), "positions without d_model rejected")

    print(f"PASSED {PASSED}/{TOTAL}")
    if FAILURES:
        for name, detail in FAILURES[:40]:
            print(f"FAIL: {name} :: {detail}")
        print(f"FAILURES {len(FAILURES)}")
        return 1
    print(f"ALL PASS {PASSED}/{TOTAL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
