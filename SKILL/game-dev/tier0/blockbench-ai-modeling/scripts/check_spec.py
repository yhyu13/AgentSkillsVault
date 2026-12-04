# -*- coding: utf-8 -*-
"""Validate a project spec before modeling. Exit 0 = usable, 1 = stop."""
import argparse
import json
import re
import sys

FORMATS = {"bedrock_entity", "bedrock_block", "java_block", "free", "bedrock_animation"}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
REQUIRED = ("name", "format", "cube_budget", "texture_max", "grid", "palette", "animation")


def validate(spec):
    errors, warnings = [], []
    if not isinstance(spec, dict):
        return ["spec must be a JSON object"], []
    for key in REQUIRED:
        if key not in spec:
            errors.append("missing field: %s" % key)
        elif spec[key] is None:
            errors.append("%s must not be null" % key)
    name = spec.get("name")
    if name is not None and (not isinstance(name, str) or not name.strip()):
        errors.append("name must be a non-empty string")
    fmt = spec.get("format")
    if fmt is not None and fmt not in FORMATS:
        errors.append("format must be one of: %s" % ", ".join(sorted(FORMATS)))
    budget = spec.get("cube_budget")
    if budget is not None:
        if not isinstance(budget, int) or isinstance(budget, bool) or not 1 <= budget <= 2000:
            errors.append("cube_budget must be an integer in 1..2000")
        elif budget > 400:
            warnings.append("cube_budget %d is heavy for a low-poly Minecraft model" % budget)
    tmax = spec.get("texture_max")
    if tmax is not None:
        if not isinstance(tmax, int) or isinstance(tmax, bool) or not 8 <= tmax <= 2048:
            errors.append("texture_max must be an integer in 8..2048")
        elif tmax & (tmax - 1):
            warnings.append("texture_max %d is not a power of two" % tmax)
    grid = spec.get("grid")
    if grid is not None and grid not in (8, 16, 32):
        errors.append("grid must be 8, 16 or 32 (Minecraft default is 16)")
    palette = spec.get("palette")
    if palette is not None:
        if not isinstance(palette, list) or not palette:
            errors.append("palette must be a non-empty list of #rrggbb")
        else:
            bad = [c for c in palette if not isinstance(c, str) or not HEX.match(c)]
            if bad:
                errors.append("palette entries must look like #rrggbb: %s" % bad[:3])
            if len(palette) > 6:
                errors.append("palette has %d colours; low-poly reads best at <= 6" % len(palette))
            elif len(palette) < 2:
                warnings.append("one-colour palette leaves no room for shading")
    anim = spec.get("animation")
    if anim is not None:
        if not isinstance(anim, dict):
            errors.append("animation must be an object")
        else:
            clips = anim.get("clips")
            if not isinstance(clips, list) or not clips:
                errors.append("animation.clips must list at least one clip, or remove animation")
            if "loop" in anim and not isinstance(anim["loop"], bool):
                errors.append("animation.loop must be a boolean")
            length = anim.get("length_sec")
            if length is not None and (not isinstance(length, (int, float)) or length <= 0):
                errors.append("animation.length_sec must be > 0")
    extra = set(spec) - set(REQUIRED)
    if extra:
        warnings.append("unknown fields: %s" % ", ".join(sorted(extra)))
    return errors, warnings


BASE = {"name": "t", "format": "bedrock_entity", "cube_budget": 40, "texture_max": 64,
        "grid": 16, "palette": ["#111111", "#eeeeee"],
        "animation": {"clips": ["idle"], "loop": True, "length_sec": 2}}

def _case(mutate):
    spec = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
            for k, v in BASE.items()}
    mutate(spec)
    return validate(spec)

def selftest():
    cases = []
    cases.append(("good", _case(lambda s: None), True))
    cases.append(("missing budget", _case(lambda s: s.pop("cube_budget")), False))
    cases.append(("seven colours", _case(lambda s: s.update(palette=["#111111", "#222222", "#333333", "#444444", "#555555", "#666666", "#777777"])), False))
    cases.append(("grid 12", _case(lambda s: s.update(grid=12)), False))
    cases.append(("bad palette", _case(lambda s: s.update(palette=["red", "#fff"])), False))
    cases.append(("no clips", _case(lambda s: s.update(animation={"clips": []})), False))
    failed = 0
    for label, (errors, _warnings), expect_ok in cases:
        ok = not errors
        if ok != expect_ok:
            failed += 1
            print("  case %-14s expected %s, got errors=%s" % (label, "PASS" if expect_ok else "FAIL", errors))
    if failed:
        print("SELFTEST FAIL check_spec (%d/%d)" % (failed, len(cases)))
        return 1
    print("SELFTEST PASS check_spec (%d cases)" % len(cases))
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.spec:
        ap.error("spec is required unless --selftest")
    try:
        with open(args.spec, "r", encoding="utf-8") as fh:
            spec = json.load(fh)
    except Exception as exc:
        print("SPEC FAIL: cannot read %s: %s" % (args.spec, exc))
        return 1
    errors, warnings = validate(spec)
    for w in warnings:
        print("WARN  " + w)
    for e in errors:
        print("ERROR " + e)
    if errors or (args.strict and warnings):
        print("SPEC FAIL: %d error(s), %d warning(s)" % (len(errors), len(warnings)))
        return 1
    print("SPEC PASS: %s (%d cubes, texture <= %d, %s)" % (
        spec.get("name"), spec.get("cube_budget"), spec.get("texture_max"), spec.get("format")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
