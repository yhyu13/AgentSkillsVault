# -*- coding: utf-8 -*-
"""Check that a delivery folder is complete, above the pass line, and consistent.

    python verify_package.py out/ [--spec out/spec.json] [--min 6.0]

Three independent claims are checked here, and any one of them failing kills
the package: the model obeys the spec, the export is the same model, and the
scorecard can be recomputed from the model. A pretty scorecard beside a thin
model is exactly the failure this gate exists for.
"""
import argparse
import contextlib
import io
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbcore
import score_model


def find_all(root, ext):
    hits = []
    for base, _dirs, files in os.walk(root):
        for name in files:
            if name.lower().endswith(ext):
                hits.append(os.path.join(base, name))
    return hits


def model_cubes(rep, doc):
    """(from, to) pairs from a .bbmodel or an exported geo/java model."""
    if "minecraft:geometry" in doc:
        out = []
        for bone in doc["minecraft:geometry"][0].get("bones") or []:
            for cube in bone.get("cubes") or []:
                o = [float(v) for v in cube.get("origin") or [0, 0, 0]]
                s = [float(v) for v in cube.get("size") or [0, 0, 0]]
                out.append((o, [o[i] + s[i] for i in range(3)]))
        return out, bool(doc["minecraft:geometry"][0].get("bones"))
    out = [([float(v) for v in e.get("from") or [0, 0, 0]],
            [float(v) for v in e.get("to") or [0, 0, 0]])
           for e in doc.get("elements") or []]
    return out, True


def _match_once(a, b, tol):
    if len(a) != len(b):
        return False
    pool = list(b)
    for frm, to in a:
        for i, (f2, t2) in enumerate(pool):
            if all(abs(frm[j] - f2[j]) <= tol and abs(to[j] - t2[j]) <= tol for j in range(3)):
                pool.pop(i)
                break
        else:
            return False
    return True


def cubes_match(a, b, tol=1.01):
    """Compare raw coordinates, then try the 1/16-unit scale some exporters use."""
    if _match_once(a, b, tol):
        return True
    scaled = [([v / 16.0 for v in f], [v / 16.0 for v in t]) for f, t in b]
    if _match_once(a, scaled, 0.02):
        return True
    scaled_a = [([v / 16.0 for v in f], [v / 16.0 for v in t]) for f, t in a]
    return _match_once(scaled_a, b, 0.02)


def _png(path, w=640, h=360):
    import struct
    import zlib
    raw = b"".join(b"\x00" + bytes((30, 40, 50)) * w for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)

    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(data)


def _write_package(root, mutate_model=None, mutate_export=None, mutate_card=None, mutate_spec=None):
    import shutil
    os.makedirs(os.path.join(root, "export"), exist_ok=True)
    os.makedirs(os.path.join(root, "shots"), exist_ok=True)
    spec = {"name": "fixture", "format": "bedrock_entity", "cube_budget": 200,
            "texture_max": 512, "grid": 16, "palette": ["#111111", "#eeeeee"],
            "animation": {"clips": ["idle"], "loop": True, "length_sec": 2}}
    model = score_model._fixture(True)
    bb = os.path.join(root, "fixture.bbmodel")
    with open(bb, "w", encoding="utf-8") as fh:
        json.dump(model, fh)
    bones = [{"name": "body", "pivot": [0, 0, 0], "cubes": [
        {"origin": e["from"], "size": [e["to"][i] - e["from"][i] for i in range(3)], "uv": [0, 0]}
        for e in model["elements"]]}]
    geo = {"format_version": "1.12.0", "minecraft:geometry": [{
        "description": {"identifier": "geometry.fixture", "texture_width": 16, "texture_height": 16},
        "bones": bones}]}
    gp = os.path.join(root, "export", "fixture.geo.json")
    with open(gp, "w", encoding="utf-8") as fh:
        json.dump(geo, fh)
    if mutate_spec:
        mutate_spec(spec)
    with open(os.path.join(root, "spec.json"), "w", encoding="utf-8") as fh:
        json.dump(spec, fh)
    _png(os.path.join(root, "shots", "preview.png"))
    rep = bbcore.inspect(bb)
    res = score_model.score(rep, spec, identify=8)
    with open(os.path.join(root, "scorecard.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh)
    if mutate_model:
        d = json.load(open(bb, encoding="utf-8"))
        mutate_model(d)
        json.dump(d, open(bb, "w", encoding="utf-8"))
    if mutate_export:
        d = json.load(open(gp, encoding="utf-8"))
        mutate_export(d)
        json.dump(d, open(gp, "w", encoding="utf-8"))
    if mutate_card:
        d = json.load(open(os.path.join(root, "scorecard.json"), encoding="utf-8"))
        mutate_card(d)
        json.dump(d, open(os.path.join(root, "scorecard.json"), "w", encoding="utf-8"))


def selftest():
    import shutil
    import tempfile
    base = tempfile.mkdtemp()

    def case(label, expect, **mut):
        root = os.path.join(base, label.replace(" ", "_"))
        _write_package(root, **mut)
        with contextlib.redirect_stdout(io.StringIO()):
            code = main([root])
        ok = (code == 0) == expect
        return ok, label, code

    def open_loop(d):
        d["animations"][0]["animators"]["g2"]["keyframes"][-1]["data_points"][0]["y"] = 25

    def drop_cube(d):
        d["minecraft:geometry"][0]["bones"][0]["cubes"].pop()

    def dup_uuid(d):
        d["elements"][1]["uuid"] = d["elements"][0]["uuid"]

    def once(d):
        d["animations"][0]["loop"] = "once"

    def spec_once(extra):
        extra["animation"]["loop"] = False

    def renamed(d):
        d["animations"][0]["name"] = "walk"

    cases = [
        case("good", True),
        case("forged total", False, mutate_card=lambda d: d.update(total=99)),
        case("export missing a cube", False, mutate_export=drop_cube),
        case("identify null", False, mutate_card=lambda d: d.update(identify=None)),
        case("open loop", False, mutate_model=open_loop),
        case("duplicate uuid", False, mutate_model=dup_uuid),
        case("loop once", False, mutate_model=once),
        case("loop false but looping", False, mutate_spec=spec_once),
        case("clip renamed", False, mutate_model=renamed),
    ]
    shutil.rmtree(base, ignore_errors=True)
    failed = [c for c in cases if not c[0]]
    for _ok, label, code in cases:
        print("  %-24s exit %d" % (label, code))
    if failed:
        print("SELFTEST FAIL verify_package (%d/%d)" % (len(failed), len(cases)))
        return 1
    print("SELFTEST PASS verify_package (%d cases)" % len(cases))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("package", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--spec")
    ap.add_argument("--min", type=float, default=6.0)
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.package:
        ap.error("package is required unless --selftest")
    root = os.path.abspath(args.package)
    failures, passes = [], []

    def ok(msg):
        passes.append(msg)

    def bad(msg):
        failures.append(msg)

    if not os.path.isdir(root):
        print("PACKAGE FAIL: %s is not a directory" % root)
        return 1

    spec = {}
    spec_path = args.spec or os.path.join(root, "spec.json")
    if os.path.exists(spec_path):
        try:
            with open(spec_path, "r", encoding="utf-8") as fh:
                spec = json.load(fh)
            ok("spec.json readable")
            import check_spec
            spec_errors, _spec_warn = check_spec.validate(spec)
            if spec_errors:
                bad("spec.json is not valid: %s" % "; ".join(spec_errors[:3]))
            else:
                ok("spec.json passes check_spec")
        except Exception as exc:
            bad("spec.json unreadable: %s" % exc)
    else:
        bad("spec.json missing")

    models = find_all(root, ".bbmodel")
    rep, model_path = None, None
    if not models:
        bad("no .bbmodel in package")
    elif len(models) > 1:
        bad("%d .bbmodel files in package; a package carries one model" % len(models))
    else:
        model_path = models[0]
        try:
            rep = bbcore.inspect(model_path, grid=int(spec.get("grid") or 16))
        except Exception as exc:
            bad("model unreadable: %s" % exc)
    if rep is not None:
        ok("model: %s (%d cubes)" % (os.path.basename(model_path), rep["cubes"]))
        if rep["cubes"] <= 0:
            bad("model has no cubes")
        if spec.get("cube_budget") and rep["cubes"] > spec["cube_budget"]:
            bad("cube budget exceeded: %d > %d" % (rep["cubes"], spec["cube_budget"]))
        else:
            ok("cube budget ok")
        if spec.get("texture_max") and rep["texture_size"][0] > spec["texture_max"]:
            bad("texture %dpx exceeds %d" % (rep["texture_size"][0], spec["texture_max"]))
        else:
            ok("texture size ok")
        if rep["unparented"]:
            bad("%d cube(s) outside groups" % len(rep["unparented"]))
        if rep.get("duplicate_uuid"):
            bad("%d duplicate element uuid(s)" % len(rep["duplicate_uuid"]))
        if rep["uv_out_of_bounds"]:
            bad("%d face(s) with uv outside texture" % len(rep["uv_out_of_bounds"]))
        if rep["missing_texture"]:
            bad("%d face(s) point at a texture that is not there" % len(rep["missing_texture"]))
        if rep["off_grid"]:
            bad("%d cube(s) are off the 1/%s grid" % (len(rep["off_grid"]), spec.get("grid") or 16))
        if rep.get("duplicate_animation"):
            bad("duplicate animation name(s): %s" % ", ".join(rep["duplicate_animation"]))
        if rep.get("duplicate_bone"):
            bad("%d duplicate bone name(s)" % len(rep["duplicate_bone"]))
        if rep["loops_open"]:
            bad("%d animation loop(s) do not end where they start" % len(rep["loops_open"]))
        else:
            ok("animation loops closed")
        spec_anim = spec.get("animation") or {}
        wanted = spec_anim.get("clips") or []
        if wanted:
            detail = {str(a.get("name")).lower(): a for a in (rep.get("animation_detail") or [])}
            missing = [c for c in wanted if str(c).lower() not in detail]
            if missing:
                bad("spec requires clip(s) %s; model has %s" % (", ".join(missing), sorted(detail) or "none"))
            else:
                ok("required clips present: %s" % ", ".join(wanted))
                if spec_anim.get("loop") is True:
                    flat = [c for c in wanted if detail[str(c).lower()].get("loop") not in ("loop", "true")]
                    if flat:
                        bad("clip(s) %s must loop, but are set to play once" % ", ".join(flat))
                    else:
                        ok("required clips loop")
                elif spec_anim.get("loop") is False:
                    looping = [c for c in wanted if detail[str(c).lower()].get("loop") in ("loop", "true")]
                    if looping:
                        bad("clip(s) %s must play once, but are set to loop" % ", ".join(looping))
                    else:
                        ok("required clips do not loop")
                want_len = spec_anim.get("length_sec")
                if isinstance(want_len, (int, float)) and not isinstance(want_len, bool):
                    off = [c for c in wanted
                           if abs(float(detail[str(c).lower()].get("length") or 0) - float(want_len)) > 0.01]
                    if off:
                        bad("clip(s) %s do not match length_sec=%s" % (", ".join(off), want_len))
                    else:
                        ok("clip length matches spec")
        spec_fmt = spec.get("format")
        if spec_fmt and spec_fmt != "free":
            want = {"bedrock_entity": ("bedrock_entity",), "java_block": ("java_block", "java_entity"),
                    "bedrock_block": ("bedrock_block", "bedrock")}.get(spec_fmt, ())
            if want and rep["format"] not in want:
                bad("spec says %s but the model is %s" % (spec_fmt, rep["format"]))
            else:
                ok("format matches spec (%s)" % rep["format"])

    export = None
    for p in find_all(root, ".json"):
        if os.path.basename(p) in ("spec.json", "scorecard.json"):
            continue
        try:
            with open(p, "r", encoding="utf-8") as fh:
                doc = json.load(fh)
        except Exception:
            continue
        if isinstance(doc, dict) and ("minecraft:geometry" in doc or ("elements" in doc and "textures" in doc)):
            export = (p, doc)
            break
    if export is None:
        bad("no exported geo.json / java block model found")
    else:
        path, doc = export
        try:
            exp_rep = bbcore.inspect(path)
            if exp_rep.get("duplicate_bone"):
                bad("%d duplicate bone name(s) in export" % len(exp_rep["duplicate_bone"]))
            if exp_rep.get("uv_out_of_bounds"):
                bad("%d exported face(s) with uv outside the texture" % len(exp_rep["uv_out_of_bounds"]))
        except Exception:
            pass
        try:
            cubes, has_bones = model_cubes(rep, doc)
        except Exception as exc:
            cubes, has_bones = [], False
            bad("export geometry is malformed: %s" % exc)
        ok("export: %s (%d cubes)" % (os.path.basename(path), len(cubes)))
        if not cubes:
            bad("export contains no cubes")
        elif not has_bones:
            bad("geo export has no bones")
        elif rep is not None:
            src = []
            for e in (json.load(open(model_path, encoding="utf-8")).get("elements") or []):
                src.append(([float(v) for v in e.get("from")], [float(v) for v in e.get("to")]))
            if not cubes_match(cubes, src):
                bad("export geometry does not match the .bbmodel cube-for-cube")
            else:
                ok("export matches .bbmodel cube-for-cube")

    shots = [p for p in find_all(root, ".png")
             if (os.sep + "shots" + os.sep) in p or "shot" in os.path.basename(p).lower()]
    big = []
    for p in shots:
        try:
            with open(p, "rb") as fh:
                size = bbcore.png_size(fh.read(64))
        except Exception:
            size = None
        if size and size[0] >= 480 and size[1] >= 270:
            big.append(p)
    if not shots:
        bad("no screenshot (shots/*.png)")
    elif not big:
        bad("screenshots exist but none is at least 480x270 (a thumbnail is not evidence)")
    else:
        ok("screenshots: %d (usable: %d)" % (len(shots), len(big)))

    card = os.path.join(root, "scorecard.json")
    if not os.path.exists(card):
        bad("scorecard.json missing")
    else:
        data = None
        try:
            with open(card, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception as exc:
            bad("scorecard unreadable: %s" % exc)
        if isinstance(data, dict):
            identify = data.get("identify")
            included = data.get("identify_included") is True
            numeric_id = (isinstance(identify, (int, float)) and not isinstance(identify, bool)
                          and 0 <= float(identify) <= 10)
            if not included or not numeric_id:
                bad("scorecard needs a numeric identify in 0..10 with identify_included=true")
            if not isinstance(data.get("total"), (int, float)) or not math.isfinite(float(data["total"])):
                bad("scorecard has no finite numeric total")
            elif float(data["total"]) < args.min:
                bad("scorecard total %.2f is below the pass line %.2f" % (float(data["total"]), args.min))
            if rep is not None and data.get("model_file"):
                if os.path.basename(str(data["model_file"])) != os.path.basename(model_path):
                    bad("scorecard was computed for %s, not %s" % (
                        os.path.basename(str(data["model_file"])), os.path.basename(model_path)))
                if data.get("cubes") is not None and int(data["cubes"]) != rep["cubes"]:
                    bad("scorecard says %s cubes, model has %d" % (data["cubes"], rep["cubes"]))
            fresh = None
            if rep is not None and numeric_id and isinstance(data.get("total"), (int, float)):
                try:
                    iw = data.get("identify_weight", 0.2)
                    if iw is None:
                        raise ValueError("identify_weight is null")
                    if isinstance(iw, bool):
                        raise ValueError("identify_weight must be a number, not a boolean")
                    iw = float(iw)
                    if not 0 <= iw <= 1:
                        raise ValueError("identify_weight must be in 0..1")
                    fresh = score_model.score(rep, spec, identify=float(identify),
                                               weights=data.get("weights"), identify_weight=iw)
                except (TypeError, ValueError, KeyError) as exc:
                    bad("scorecard weights are malformed: %s" % exc)
            if fresh is not None:
                if abs(fresh["total"] - float(data["total"])) > 0.06:
                    bad("scorecard total %.2f is not reproducible (recomputed %.2f)" % (
                        float(data["total"]), fresh["total"]))
                elif fresh["total"] < args.min:
                    bad("recomputed total %.2f is below the pass line %.2f" % (fresh["total"], args.min))
                else:
                    ok("scorecard total %.2f reproduced" % fresh["total"])
    for line in passes:
        print("  ok   " + line)
    for line in failures:
        print("  FAIL " + line)
    print("PACKAGE %s (%d ok, %d failed)" % ("PASS" if not failures else "FAIL", len(passes), len(failures)))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
