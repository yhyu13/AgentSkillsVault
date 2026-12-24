#!/usr/bin/env python3
"""Validate the recorded fit of a modular asset kit (Python 3.10+)."""
import argparse
import copy
import json
import math
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]*", value) is not None


def vector(record, field, label):
    values = record.get(field)
    if not isinstance(values, list) or len(values) != 3 or not all(number(v) for v in values):
        raise ValueError(f"{label}: {field} must contain three finite numbers")
    if field == "dimensions_m" and any(v <= 0 for v in values):
        raise ValueError(f"{label}: each dimension must be positive")
    return values


def validate(data, asset_root=None):
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("schema_version must be 1")
    if data.get("units") != "m":
        raise ValueError("units must be m")
    tolerance = data.get("tolerance_m")
    if not number(tolerance) or tolerance <= 0:
        raise ValueError("tolerance_m must be a finite positive number")
    slots, modules = data.get("slots"), data.get("modules")
    if not isinstance(slots, dict) or not slots or not isinstance(modules, list) or not modules:
        raise ValueError("slots and modules must both be nonempty")
    fields = ("dimensions_m", "pivot_m")
    expected = {}
    for key, slot in slots.items():
        if not identifier(key) or not isinstance(slot, dict):
            raise ValueError(f"invalid slot: {key!r}")
        expected[key] = {field: vector(slot, field, key) for field in fields}

    seen_ids, seen_paths, covered = set(), set(), set()
    for module in modules:
        if not isinstance(module, dict):
            raise ValueError("module entries must be objects")
        key, slot, filename = (module.get(k) for k in ("id", "slot", "path"))
        if not identifier(key) or key in seen_ids:
            raise ValueError(f"invalid or duplicate module id: {key!r}")
        if not identifier(slot) or slot not in expected:
            raise ValueError(f"{key}: unknown slot {slot!r}")
        if not isinstance(filename, str) or not filename or "\\" in filename:
            raise ValueError(f"{key}: path must be relative and use forward slashes")
        path = PurePosixPath(filename)
        if path.is_absolute() or PureWindowsPath(filename).drive or ".." in path.parts or not path.name:
            raise ValueError(f"{key}: path must stay within the handoff directory: {filename!r}")
        if str(path).casefold() in seen_paths:
            raise ValueError(f"{key}: duplicate asset path: {filename}")
        if asset_root is not None:
            asset = (asset_root / path).resolve()
            if not asset.is_relative_to(asset_root) or not asset.is_file() or asset.stat().st_size == 0:
                raise ValueError(f"{key}: asset missing, empty, or outside the handoff directory: {filename}")
        for field, target in expected[slot].items():
            actual = vector(module, field, key)
            if any(abs(a - b) > tolerance + 1e-12 for a, b in zip(actual, target)):
                raise ValueError(f"{key}: {field} {actual} does not fit {slot} {target} within {tolerance:g} m")
        seen_ids.add(key)
        seen_paths.add(str(path).casefold())
        covered.add(slot)
    missing = sorted(expected.keys() - covered)
    if missing:
        raise ValueError(f"slots without module candidates: {', '.join(missing)}")
    return len(expected), len(modules)


def self_test():
    sample_file = Path(__file__).resolve().parents[1] / "examples" / "harbor-kit.json"
    sample = json.loads(sample_file.read_text(encoding="utf-8"))
    if validate(sample) != (2, 3):
        raise AssertionError("valid fixture did not match the expected counts")
    for field, value, expected in [
        ("dimensions_m", [3, 0.25, 3], "does not fit"),
        ("pivot_m", [0, 0.2, 0], "does not fit"),
        ("path", "../wall.fbx", "stay within"),
        ("id", sample["modules"][1]["id"], "duplicate module id"),
    ]:
        broken = copy.deepcopy(sample)
        broken["modules"][0][field] = value
        try:
            validate(broken)
        except ValueError as error:
            if expected not in str(error):
                raise
        else:
            raise AssertionError(f"accepted invalid {field}")
    print("PASS: valid handoff and 4 deliberate failures")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", type=Path)
    parser.add_argument("--asset-root", type=Path, help="also verify asset files exist inside this directory")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        if args.manifest or args.asset_root:
            parser.error("--self-test is standalone")
        self_test()
        return 0
    if not args.manifest:
        parser.error("provide a JSON manifest or --self-test")
    try:
        asset_root = args.asset_root.resolve(strict=True) if args.asset_root else None
        if asset_root and not asset_root.is_dir():
            raise ValueError("--asset-root must be a directory")
        counts = validate(json.loads(args.manifest.read_text(encoding="utf-8")), asset_root)
    except (OSError, TypeError, ValueError, OverflowError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    scope = "manifest + asset presence" if asset_root else "manifest only"
    print(f"PASS: {counts[0]} slots, {counts[1]} modules ({scope})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
