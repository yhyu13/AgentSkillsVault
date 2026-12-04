# -*- coding: utf-8 -*-
"""Score a Blockbench model on what can be checked mechanically.

    python score_model.py model.bbmodel --spec spec.json
    python score_model.py model.bbmodel --spec spec.json --identify 8
    python score_model.py --selftest
"""
import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbcore

DEFAULT_WEIGHTS = {"model": 0.375, "texture": 0.375, "animation": 0.25}
VIDEO_WEIGHTS = {"model": 0.3, "texture": 0.3, "animation": 0.2}
MIN_TOTAL = 6.0


def _clamp(v):
    return max(0.0, min(10.0, v))


def score(rep, spec, identify=None, weights=None, identify_weight=0.2):
    budget = int(spec.get("cube_budget") or 200)
    tmax = int(spec.get("texture_max") or 512)
    cubes = rep["cubes"]

    ratio = cubes / float(budget) if budget else 99
    budget_s = 10.0 if ratio <= 1 else _clamp(10.0 * (2.0 - ratio))

    parented_frac = 1.0 - (len(rep["unparented"]) / float(cubes)) if cubes else 1.0
    structure = 3.0 * parented_frac
    if not rep["unparented"]:
        structure += 0.0
    if rep["groups"] >= 2:
        structure += 3.0
    if rep["groups"] and rep["non_origin_pivots"] > 0:
        structure += 2.0
    if rep["max_depth"] <= 4:
        structure += 2.0
    structure = _clamp(structure)

    mirror = rep["mirror"].get("score")
    symmetry_s = 6.0 if mirror is None else _clamp(mirror)
    symmetry_flag = "unverified" if mirror is None else "checked"

    tw = rep["texture_size"][0]
    if tw <= 0:
        resolution_s = 0.0
    elif tw <= tmax:
        resolution_s = 10.0
    else:
        resolution_s = _clamp(10.0 * (2.0 - tw / float(tmax)))

    coverage_s = 10.0 * (rep["faces_with_uv"] / float(rep["faces"])) if rep["faces"] else 0.0
    integrity_s = _clamp(10.0 - 2.0 * (len(rep["uv_out_of_bounds"]) + len(rep["missing_texture"]) + len(rep["missing_uv"])))

    rig_s = 10.0 * (rep["rigged_groups"] / float(rep["groups"])) if rep["groups"] else 0.0
    if rep["loops"]:
        loops_s = 10.0 * rep["loops_closed"] / float(rep["loops"])
    else:
        loops_s = 0.0
    clips_s = 10.0 if rep["animations"] >= 2 else (6.0 if rep["animations"] == 1 else 0.0)

    model_core = (budget_s + structure + symmetry_s) / 3.0
    penalties = 2.0 * min(3, len(rep["off_grid"])) + 1.0 * min(3, len(rep["zero_size"]))
    dims = {
        "model": _clamp(model_core - penalties),
        "texture": _clamp((resolution_s + coverage_s + integrity_s) / 3.0),
        "animation": _clamp((rig_s + loops_s + clips_s) / 3.0),
    }
    detail = {
        "budget": budget_s, "structure": structure, "symmetry": symmetry_s,
        "resolution": resolution_s, "coverage": coverage_s, "integrity": integrity_s,
        "rig": rig_s, "loops": loops_s, "clips": clips_s,
    }
    w = dict(weights or DEFAULT_WEIGHTS)
    animation_missing = rep["kind"] == "geo" and rep["animations"] == 0
    if animation_missing:
        w.pop("animation", None)
        dims.pop("animation", None)
    total_w = sum(w.values()) or 1.0
    base = sum(dims[k] * w[k] for k in w) / total_w

    if identify is None:
        total = base
        included_identify = False
    else:
        identify = _clamp(float(identify))
        total = (1.0 - identify_weight) * base + identify_weight * identify
        included_identify = True

    notes = []
    if rep["unparented"]:
        notes.append("%d cube(s) outside every group" % len(rep["unparented"]))
    if rep["uv_out_of_bounds"]:
        notes.append("%d face(s) have uv outside the texture" % len(rep["uv_out_of_bounds"]))
    if rep["off_grid"]:
        notes.append("%d cube(s) are off the 1/16 grid" % len(rep["off_grid"]))
    if mirror is None:
        notes.append("symmetry not verifiable: no *_left/*_right groups")
    if animation_missing:
        notes.append("animation is not stored in a geo export; weighted over model + texture only")
    elif rep["animations"] == 0:
        notes.append("no animation in this file; animation dimension scores 0")
    return {
        "model_file": os.path.basename(rep["path"]),
        "cubes": cubes,
        "budget": budget,
        "texture_size": rep["texture_size"],
        "texture_max": tmax,
        "dimensions": {k: round(v, 2) for k, v in dims.items()},
        "detail": {k: round(v, 2) for k, v in detail.items()},
        "weights": w,
        "identify": identify,
        "identify_included": included_identify,
        "identify_weight": identify_weight,
        "total": round(total, 2),
        "symmetry_flag": symmetry_flag,
        "notes": notes,
    }


def card_md(result):
    d = result["dimensions"]
    t = result["detail"]
    rows = [
        ("model", d["model"], "budget %.1f / structure %.1f / symmetry %.1f" % (t["budget"], t["structure"], t["symmetry"])),
        ("texture", d["texture"], "resolution %.1f / coverage %.1f / integrity %.1f" % (t["resolution"], t["coverage"], t["integrity"])),
    ]
    if "animation" in d:
        rows.append(("animation", d["animation"], "rig %.1f / loops %.1f / clips %.1f" % (t["rig"], t["loops"], t["clips"])))
    out = ["# Scorecard", "", "file: %s" % os.path.basename(result["model_file"]), "",
           "| dimension | score | detail |", "|---|---|---|"]
    for name, val, detail in rows:
        out.append("| %s | %.2f | %s |" % (name, val, detail))
    out += ["", "weights: %s" % ", ".join("%s=%.3f" % (k, v) for k, v in result["weights"].items()),
            "identify: %s" % ("%.1f" % result["identify"] if result["identify_included"] else "not scored (unverified)"),
            "", "**total: %.2f / 10**" % result["total"]]
    if result["notes"]:
        out += ["", "notes:"] + ["- " + n for n in result["notes"]]
    return "\n".join(out)


def _fixture(good=True):
    png = ("iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAFElEQVR42mNk"
           "YPhfz0AEYBxVSF+FABJADveWkH6oAAAAAElFTkSuQmCC")
    def cube(name, frm, to, uuid):
        faces = {f: {"uv": [0, 0, 4, 4], "texture": 0} for f in ("north", "south", "east", "west", "up", "down")}
        return {"name": name, "uuid": uuid, "from": frm, "to": to, "faces": faces}
    elements = [
        cube("head", [-4, 16, -4], [4, 24, 4], "e1"),
        cube("arm_left", [4, 8, -2], [6, 16, 2], "e2"),
        cube("arm_right", [-6, 8, -2], [-4, 16, 2], "e3"),
    ]
    outliner = [
        {"name": "body", "uuid": "g1", "origin": [0, 8, 0], "children": ["e1"]},
        {"name": "arm_left", "uuid": "g2", "origin": [4, 16, 0], "children": ["e2"]},
        {"name": "arm_right", "uuid": "g3", "origin": [-4, 16, 0], "children": ["e3"]},
    ]
    anim = {"name": "idle", "loop": "loop", "length": 2, "animators": {
        "g2": {"name": "arm_left", "keyframes": [
            {"channel": "rotation", "time": 0, "data_points": [{"x": 0, "y": 0, "z": 0}]},
            {"channel": "rotation", "time": 2, "data_points": [{"x": 0, "y": 0, "z": 0}]},
        ]},
        "g3": {"name": "arm_right", "keyframes": [
            {"channel": "rotation", "time": 0, "data_points": [{"x": 0, "y": 0, "z": 0}]},
            {"channel": "rotation", "time": 2, "data_points": [{"x": 0, "y": 0, "z": 0}]},
        ]},
    }}
    if not good:
        elements.append({"name": "stray", "uuid": "e9", "from": [-1.3, 0, 0], "to": [0, 0, 0], "faces": {}})
        anim["animators"]["g2"]["keyframes"][1]["data_points"][0]["y"] = 40
    return {
        "meta": {"format_version": "4.10", "model_format": "bedrock_entity"},
        "name": "fixture",
        "resolution": {"width": 16, "height": 16},
        "elements": elements,
        "outliner": outliner,
        "textures": [{"name": "skin.png", "source": "data:image/png;base64," + png}],
        "animations": [anim],
    }


def selftest():
    spec = {"cube_budget": 200, "texture_max": 512}
    ok = 0
    tmpdir = tempfile.mkdtemp()
    for good in (True, False):
        path = os.path.join(tmpdir, "good.bbmodel" if good else "bad.bbmodel")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(_fixture(good), fh)
        rep = bbcore.inspect(path)
        res = score(rep, spec)
        if good:
            assert not rep["unparented"], rep["unparented"]
            assert res["dimensions"]["model"] > 8, res
            assert res["dimensions"]["animation"] > 5, res
            assert res["total"] > 8, res
            ok += 1
        else:
            assert rep["unparented"] == ["stray"], rep["unparented"]
            assert rep["zero_size"], "zero-size cube not detected"
            assert rep["off_grid"], "off-grid cube not detected"
            assert rep["loops_open"], "open loop not detected"
            assert res["dimensions"]["model"] < 7, res
            ok += 1
    missing = bbcore.inspect(os.path.join(tmpdir, "good.bbmodel"))
    res = score(missing, spec, identify=9)
    assert res["identify_included"] and res["total"] > 8, res
    print("SELFTEST PASS score_model (%d fixtures + identify path)" % ok)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", nargs="?")
    ap.add_argument("--spec")
    ap.add_argument("--identify", type=float)
    ap.add_argument("--weights", help="model=0.3,texture=0.3,animation=0.2")
    ap.add_argument("--identify-weight", type=float, default=0.2)
    ap.add_argument("--min", type=float, default=MIN_TOTAL)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", help="write a markdown scorecard here")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.model:
        ap.error("model is required unless --selftest")
    if args.identify is not None and not 0 <= args.identify <= 10:
        print("SCORE FAIL: --identify must be between 0 and 10, got %s" % args.identify)
        return 1
    spec = {"cube_budget": 200, "texture_max": 512}
    if args.spec:
        with open(args.spec, "r", encoding="utf-8") as fh:
            spec.update(json.load(fh))
    weights = None
    if args.weights:
        weights = {}
        for part in args.weights.split(","):
            k, _, v = part.partition("=")
            weights[k.strip()] = float(v)
        if set(weights) - set(DEFAULT_WEIGHTS):
            print("SCORE FAIL: unknown weight key(s) %s" % (set(weights) - set(DEFAULT_WEIGHTS)))
            return 1
    try:
        rep = bbcore.inspect(args.model, grid=int(spec.get("grid") or 16))
    except Exception as exc:
        print("SCORE FAIL: cannot read model: %s" % exc)
        return 1
    result = score(rep, spec, identify=args.identify, weights=weights, identify_weight=args.identify_weight)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(card_md(result))
    if args.write:
        with open(args.write, "w", encoding="utf-8") as fh:
            fh.write(card_md(result) + "\n")
        with open(os.path.splitext(args.write)[0] + ".json", "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
    if result["total"] < args.min:
        print("SCORE FAIL: %.2f < %.2f" % (result["total"], args.min))
        return 2
    print("SCORE PASS: %.2f / 10%s" % (result["total"], "" if result["identify_included"] else " (识别度未计)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
