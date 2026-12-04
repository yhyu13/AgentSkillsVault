#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a Yes Steve Model (YSM) player model pack.

    python check_ysm_pack.py <pack-dir-or-zip> [--json report.json]
    python check_ysm_pack.py <pack> --fix -o <out-dir>
    python check_ysm_pack.py --selftest

Mechanical checks only: will YSM load this, and will it keep the parts that are
easy to lose. Not a beauty contest.

Exit codes: 0 = no errors (warnings allowed), 1 = errors, 2 = usage.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import struct
import tempfile
import sys
import zipfile
import zlib
from pathlib import Path

REQUIRED_BONES = ["Head", "LeftHandLocator", "RightHandLocator"]
OPTIONAL_BONES = [
    "AllHead", "ViewLocator", "ElytraLocator",
    "LeftShoulderLocator", "RightShoulderLocator",
    "LeftWaistLocator", "RightWaistLocator",
    "BladeLocator", "SheathLocator",
    "PistolLocator", "RifleLocator", "BackpackLocator",
]
REQUIRED_PARENTS = {
    "LeftHandLocator": "LeftHand",
    "RightHandLocator": "RightHand",
}
# Default-model placement (B level): deviating costs the default animation or
# the attachment's default position, but does not stop the model from loading.
DEFAULT_PARENTS = {
    "ViewLocator": "Head",
    "LeftShoulderLocator": "Head",
    "RightShoulderLocator": "Head",
    "SheathLocator": "LeftHand",
    "LeftWaistLocator": "LeftHand",
    "BladeLocator": "RightHand",
    "RightWaistLocator": "UpBody",
    "PistolLocator": "UpBody",
    "ElytraLocator": "UpperBody",
    "RifleLocator": "UpperBody",
    "BackpackLocator": "UpperBody",
    "AllHead": "UpperBody",
}
PARENT_RULES = dict(REQUIRED_PARENTS)
PARENT_RULES.update(DEFAULT_PARENTS)
ARM_ROOTS = ["LeftArm", "RightArm"]
DEFAULT_SCALE = 0.7


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.stats = {}

    def err(self, code, msg):
        self.errors.append({"code": code, "message": msg})

    def warn(self, code, msg):
        self.warnings.append({"code": code, "message": msg})

    @property
    def ok(self):
        return not self.errors


def png_size(data):
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    off = 8
    width = height = None
    has_idat = False
    while off + 12 <= len(data):
        length = struct.unpack(">I", data[off:off + 4])[0]
        ctype = data[off + 4:off + 8]
        if off + 12 + length > len(data):
            return None
        body = data[off + 8:off + 8 + length]
        if ctype == b"IHDR":
            if length != 13:
                return None
            width, height = struct.unpack(">II", body[:8])
        elif ctype == b"IDAT":
            has_idat = True
        elif ctype == b"IEND":
            break
        off += 12 + length
    if width is None or height is None or not has_idat:
        return None
    return (width, height)


def make_png(w, h):
    raw = b"".join(b"\x00" + b"\x00\x00\x00\x00" * w for _ in range(h))

    def chunk(tag, payload):
        body = tag + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b""))


def _unsafe_name(name):
    p = name.replace("\\", "/")
    if p.startswith("/") or re.match(r"^[A-Za-z]:", p):
        return True
    return any(seg == ".." for seg in p.split("/"))


def load_pack(path):
    files = {}
    if path.is_dir():
        for f in path.rglob("*"):
            if f.is_file():
                files[f.relative_to(path).as_posix()] = f.read_bytes()
        # a directory is installed as-is: never re-root it, or a misplaced
        # ysm.json would pass here and fail in game
        return files
    if path.suffix.lower() == ".ysm":
        print(".ysm is an encrypted package; the checker cannot read it. "
              "Export the folder or a .zip, or unpack it with the YSM tooling first.",
              file=sys.stderr)
        raise SystemExit(2)
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith("/"):
                    continue
                if _unsafe_name(n):
                    print("refusing unsafe zip entry: %r" % n, file=sys.stderr)
                    raise SystemExit(2)
                files[n] = z.read(n)
        # zip tools often wrap everything in one folder; that wrapper is safe
        return strip_common_prefix(files)
    raise SystemExit("pack must be a directory or .zip: %s" % path)


def strip_common_prefix(files):
    if "ysm.json" in files:
        return files
    candidates = [n for n in files if n.endswith("/ysm.json")]
    if len(candidates) != 1:
        return files
    prefix = candidates[0][: -len("ysm.json")]
    outside = [n for n in files if not n.startswith(prefix)]
    if outside:
        return files
    return {n[len(prefix):]: v for n, v in files.items() if n.startswith(prefix)}


def version_tuple(v):
    try:
        parts = [int(x) for x in str(v).split(".")]
    except (ValueError, AttributeError):
        return None
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def check(files):
    r = Report()
    if "ysm.json" not in files:
        r.err("E_YSMCONFIG", "ysm.json must sit in the pack root")
        return r
    try:
        cfg = json.loads(files["ysm.json"].decode("utf-8-sig"))
    except Exception as e:
        r.err("E_JSON", "ysm.json is not valid JSON: %s" % e)
        return r
    if cfg.get("spec") != 2:
        r.err("E_SPEC", "ysm.json spec must be 2, got %r" % cfg.get("spec"))

    meta = cfg.get("metadata") or {}
    if not isinstance(meta, dict) or not str(meta.get("name") or "").strip():
        r.err("E_METADATA", "metadata.name is required (otherwise the in-game list shows <Unknown>)")
    lic = meta.get("license") if isinstance(meta, dict) else None
    if not isinstance(lic, dict) or not str(lic.get("type") or "").strip():
        r.warn("W_LICENSE", "metadata.license.type is empty; default is All Rights Reserved")

    player = ((cfg.get("files") or {}).get("player") or {})
    model = player.get("model") or {}
    main_path = str(model.get("main") or "").strip().replace("\\", "/")
    if not main_path:
        r.err("E_MODEL_MISSING", "files.player.model.main is required")
        return r
    if main_path not in files:
        r.err("E_MODEL_MISSING", "model file not found: %s" % main_path)
        return r
    try:
        geom_doc = json.loads(files[main_path].decode("utf-8-sig"))
    except Exception as e:
        r.err("E_JSON", "%s is not valid JSON: %s" % (main_path, e))
        return r

    props = cfg.get("properties") or {}
    scale = props.get("height_scale", DEFAULT_SCALE)
    try:
        scale = float(scale)
    except (TypeError, ValueError):
        r.err("E_SCALE", "properties.height_scale must be a number, got %r" % props.get("height_scale"))
        scale = DEFAULT_SCALE
    if not (0.05 <= scale <= 2.0):
        r.err("E_SCALE", "properties.height_scale %r is outside the plugin UI range 0.05-2" % scale)

    geos = geom_doc.get("minecraft:geometry")
    if geos is None:
        r.err("E_FORMAT", "missing minecraft:geometry — this is not a Bedrock geometry file")
        return r
    if isinstance(geos, dict):
        geos = [geos]
    if not isinstance(geos, list) or not geos:
        r.err("E_FORMAT", "minecraft:geometry must be a non-empty array")
        return r
    if len(geos) > 1:
        r.warn("W_MULTI_GEOMETRY", "model has %d geometries; YSM loads the first in most paths" % len(geos))

    fv = version_tuple(geom_doc.get("format_version"))
    if fv is None:
        r.err("E_FORMAT", "format_version is missing or not dotted")
    elif fv < (1, 12, 0):
        r.err("E_FORMAT", "format_version %s is below the 1.12.0 floor" % geom_doc.get("format_version"))

    tex_w = tex_h = 128
    all_names = {}
    total_cubes = 0
    empty_bones = 0
    uv_bad = 0
    bbox_min = [None, None, None]
    bbox_max = [None, None, None]

    for gi, geo in enumerate(geos):
        desc = geo.get("description") or {}
        if gi == 0:
            try:
                tex_w = int(desc.get("texture_width", 128))
                tex_h = int(desc.get("texture_height", 128))
            except (TypeError, ValueError):
                r.err("E_TEXTURE_SIZE", "texture_width/height are not integers")
        bones = geo.get("bones")
        if not isinstance(bones, list) or not bones:
            r.err("E_NO_BONES", "geometry %d has no bones" % gi)
            continue
        local = set()
        for b in bones:
            name = str(b.get("name") or "")
            if not name:
                r.err("E_BONE_NAME", "a bone in geometry %d has no name" % gi)
                continue
            if name in local:
                r.err("E_BONE_DUPLICATE", "duplicate bone name %r" % name)
            local.add(name)
            if name in all_names:
                r.warn("W_BONE_DUPLICATE_GEO",
                       "bone %r also appears in another geometry; YSM loads the first one" % name)
            all_names[name] = b
            cubes = b.get("cubes") or []
            total_cubes += len(cubes)
            if not cubes:
                empty_bones += 1
            for c in cubes:
                origin = c.get("origin") or [0, 0, 0]
                size = c.get("size") or [0, 0, 0]
                for axis in range(3):
                    try:
                        a = float(origin[axis])
                        s = float(size[axis])
                    except (TypeError, ValueError, IndexError):
                        continue
                    lo, hi = min(a, a + s), max(a, a + s)
                    bbox_min[axis] = lo if bbox_min[axis] is None else min(bbox_min[axis], lo)
                    bbox_max[axis] = hi if bbox_max[axis] is None else max(bbox_max[axis], hi)
                uv = c.get("uv")
                if isinstance(uv, dict):
                    faces = list(uv.values())
                elif isinstance(uv, list) and len(uv) == 2:
                    faces = []
                    if not (0 <= uv[0] <= tex_w and 0 <= uv[1] <= tex_h):
                        uv_bad += 1
                else:
                    faces = []
                for f in faces:
                    if not isinstance(f, dict):
                        continue
                    u = f.get("uv")
                    sz = f.get("uv_size")
                    if not (isinstance(u, list) and isinstance(sz, list) and len(u) == 2 and len(sz) == 2):
                        continue
                    du, dv = abs(sz[0]), abs(sz[1])
                    if u[0] < 0 or u[1] < 0 or u[0] + du > tex_w or u[1] + dv > tex_h:
                        uv_bad += 1

    if total_cubes == 0:
        r.err("E_EMPTY_GEOMETRY", "geometry has bones but no cubes; nothing will render")

    for name in REQUIRED_BONES:
        if name not in all_names:
            hint = ""
            if name.endswith("Locator"):
                hint = "; if it was exported with export_empty_groups off, the empty group was pruned"
            r.err("E_BONE_MISSING",
                  "required bone %r is missing — that attachment will not render%s" % (name, hint))
    for name in OPTIONAL_BONES:
        if name not in all_names:
            r.warn("W_BONE_OPTIONAL", "optional bone %r is missing — that attachment stays invisible" % name)
    for name, bone in all_names.items():
        parent = bone.get("parent")
        if parent is None:
            continue
        if not isinstance(parent, str):
            r.err("E_PARENT_TYPE", "%s has a non-string parent %r" % (name, parent))
            continue
        if parent not in all_names and name not in REQUIRED_PARENTS:
            if name in REQUIRED_BONES or name.endswith("Locator"):
                r.err("E_PARENT_MISSING",
                      "%s points at missing parent %r; it will not inherit the hand/body transform" % (name, parent))
            else:
                r.warn("W_PARENT_MISSING", "%s points at missing parent %r" % (name, parent))

    for name, parent in REQUIRED_PARENTS.items():
        if name not in all_names:
            continue
        actual = all_names[name].get("parent")
        if parent not in all_names:
            r.err("E_LOCATOR_PARENT",
                  "%s needs parent %s, but %s is missing; the hand transform is gone" % (name, parent, parent))
        elif actual != parent:
            r.err("E_LOCATOR_PARENT",
                  "%s must sit under %s, found parent %r" % (name, parent, actual))

    chain = ["Root", "MAllBody", "AllBody", "UpBody", "UpperBody"]
    for i, name in enumerate(chain):
        if name not in all_names:
            r.warn("W_HIERARCHY", "default-model bone %r is missing; default animations may misalign" % name)
        elif i > 0 and all_names[name].get("parent") != chain[i - 1]:
            r.warn("W_HIERARCHY",
                   "default model has %s under %s, found parent %r" % (name, chain[i - 1], all_names[name].get("parent")))

    for name, parent in DEFAULT_PARENTS.items():
        if name in all_names and parent in all_names:
            actual = all_names[name].get("parent")
            if actual != parent:
                r.warn("W_LOCATOR_PARENT",
                       "default model places %s under %s, found parent %r" % (name, parent, actual))


    tex_entries = player.get("texture") or []
    if isinstance(tex_entries, (str, dict)):
        tex_entries = [tex_entries]
    if not tex_entries:
        r.warn("W_TEXTURE", "files.player.texture is empty; the game will use a missing texture")
    for entry in tex_entries:
        p = entry if isinstance(entry, str) else (entry or {}).get("uv")
        if not p:
            continue
        p = str(p).replace("\\", "/")
        if p not in files:
            r.err("E_TEXTURE_MISSING", "texture file not found: %s" % p)
            continue
        size = png_size(files[p])
        if size is None:
            r.err("E_TEXTURE_FORMAT", "%s is not a PNG" % p)
            continue
        if size != (tex_w, tex_h):
            r.err("E_TEXTURE_SIZE", "%s is %dx%d but geometry declares %dx%d" % (p, size[0], size[1], tex_w, tex_h))

    if uv_bad:
        r.warn("W_UV_RANGE", "%d UV faces fall outside %dx%d" % (uv_bad, tex_w, tex_h))

    height_units = 0.0
    if bbox_min[1] is not None and bbox_max[1] is not None:
        height_units = bbox_max[1] - bbox_min[1]
        blocks = height_units * scale / 16.0
        if not (1.4 <= blocks <= 2.3):
            r.warn("W_HEIGHT", "estimated height %.2f blocks (%.1f units x %.2f); players are 1.8"
                   % (blocks, height_units, scale))
        if abs(bbox_min[1]) > 0.01:
            r.warn("W_ORIGIN", "lowest cube starts at Y=%.2f; YSM origin is the feet centre" % bbox_min[1])

    arm_path = str(model.get("arm") or "").strip().replace("\\", "/")
    if arm_path:
        if arm_path not in files:
            r.err("E_ARM_MISSING", "files.player.model.arm points to a missing file: %s" % arm_path)
        else:
            try:
                arm_doc = json.loads(files[arm_path].decode("utf-8-sig"))
                arm_geos = arm_doc.get("minecraft:geometry")
                if isinstance(arm_geos, dict):
                    arm_geos = [arm_geos]
                arm_bones = (arm_geos or [{}])[0].get("bones") or []
                if not any(b.get("cubes") for b in arm_bones):
                    r.err("E_EMPTY_GEOMETRY", "arm.json has bones but no cubes; the first-person arms stay invisible")
                names = {str(b.get("name")) for b in arm_bones}
                roots = {str(b.get("name")) for b in arm_bones if b.get("parent") in (None, "")}
                for need in ARM_ROOTS:
                    if need not in names:
                        r.err("E_ARM_ROOT", "arm model lacks %r" % need)
                    elif need not in roots:
                        r.err("E_ARM_ROOT", "arm model root must be %r, not a child bone" % need)
                if "Root" in names:
                    r.warn("W_ARM_ROOT", "arm.json still contains Root; the default guide keeps only the two arm roots")
            except Exception as e:
                r.err("E_JSON", "%s is not valid JSON: %s" % (arm_path, e))

    r.stats = {
        "bones": len(all_names),
        "cubes": total_cubes,
        "empty_bones": empty_bones,
        "geometry": len(geos),
        "format_version": geom_doc.get("format_version"),
        "texture": "%dx%d" % (tex_w, tex_h),
        "height_units": round(height_units, 2),
        "height_blocks": round(height_units * scale / 16.0, 2),
        "textures": len(tex_entries),
    }
    return r


def fix_pack(files, add_optional=False):
    """Only mechanical repairs: config defaults and missing A-level locator bones."""
    files = dict(files)
    notes = []
    if "ysm.json" not in files:
        return files, ["cannot fix: ysm.json missing"]
    cfg = json.loads(files["ysm.json"].decode("utf-8-sig"))
    changed = False
    if cfg.get("spec") != 2:
        cfg["spec"] = 2
        changed = True
        notes.append("spec -> 2")
    meta = cfg.setdefault("metadata", {})
    if not str(meta.get("name") or "").strip():
        meta["name"] = "Unnamed Model"
        changed = True
        notes.append("metadata.name -> Unnamed Model")
    lic = meta.setdefault("license", {})
    if not str(lic.get("type") or "").strip():
        lic["type"] = "All Rights Reserved"
        changed = True
        notes.append("metadata.license.type -> All Rights Reserved")
    props = cfg.setdefault("properties", {})
    if "height_scale" not in props:
        props["height_scale"] = DEFAULT_SCALE
        changed = True
        notes.append("properties.height_scale -> 0.7")
    if changed:
        files["ysm.json"] = json.dumps(cfg, ensure_ascii=False, indent=2).encode("utf-8")

    player = ((cfg.get("files") or {}).get("player") or {})
    main_path = str(((player.get("model") or {}).get("main")) or "").replace("\\", "/")
    if not main_path or main_path not in files:
        return files, notes + ["cannot fix bones: main model missing"]
    try:
        doc = json.loads(files[main_path].decode("utf-8-sig"))
    except Exception:
        return files, notes + ["cannot fix bones: model is not JSON"]
    geos = doc.get("minecraft:geometry") or []
    if isinstance(geos, dict):
        geos = [geos]
    if not geos:
        return files, notes + ["cannot fix bones: no geometry"]
    bones = geos[0].setdefault("bones", [])
    names = {str(b.get("name")) for b in bones}
    changed_model = False
    wanted = REQUIRED_BONES + (OPTIONAL_BONES if add_optional else [])
    for name in wanted:
        if name in names:
            continue
        parent = PARENT_RULES.get(name)
        if parent and parent not in names:
            notes.append("skipped %s: canonical parent %s is missing; fix the model, not the locator" % (name, parent))
            continue
        pivot = [0, 0, 0]
        if parent:
            src = next((b for b in bones if b.get("name") == parent), None)
            if src and isinstance(src.get("pivot"), list) and len(src["pivot"]) == 3:
                pivot = list(src["pivot"])
        bone = {"name": name, "pivot": pivot}
        if parent:
            bone["parent"] = parent
        bones.append(bone)
        names.add(name)
        changed_model = True
        notes.append("added bone %s%s" % (name, (" under " + bone["parent"]) if "parent" in bone else ""))
    if changed_model:
        files[main_path] = json.dumps(doc, ensure_ascii=False, indent=2).encode("utf-8")
    return files, notes


def write_pack(files, out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        if _unsafe_name(name):
            print("refusing unsafe output path: %r" % name, file=sys.stderr)
            raise SystemExit(2)
        target = (out / name).resolve()
        if out != target and out not in target.parents:
            print("refusing to write outside the output directory: %r" % name, file=sys.stderr)
            raise SystemExit(2)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def empty_pack():
    main = {
        "format_version": "1.12.0",
        "minecraft:geometry": [{
            "description": {"identifier": "geometry.test", "texture_width": 128, "texture_height": 128},
            "bones": [
                {"name": "Root", "pivot": [0, 0, 0]},
                {"name": "MAllBody", "parent": "Root", "pivot": [0, 3, 0]},
                {"name": "AllBody", "parent": "MAllBody", "pivot": [0, 20, 0]},
                {"name": "UpBody", "parent": "AllBody", "pivot": [0, 20, 0]},
                {"name": "UpperBody", "parent": "UpBody", "pivot": [0, 28, 0],
                 "cubes": [{"origin": [-4, 20, -2], "size": [8, 10, 4]}]},
                {"name": "AllHead", "parent": "UpperBody", "pivot": [0, 33, 0]},
                {"name": "Head", "parent": "AllHead", "pivot": [0, 33, 0],
                 "cubes": [{"origin": [-4, 33, -4], "size": [8, 8, 8]}]},
                {"name": "ViewLocator", "parent": "Head", "pivot": [0, 37, 0]},
                {"name": "LeftShoulderLocator", "parent": "Head", "pivot": [3, 32, 0]},
                {"name": "RightShoulderLocator", "parent": "Head", "pivot": [-3, 32, 0]},
                {"name": "Arm", "parent": "UpperBody", "pivot": [0, 30, 0]},
                {"name": "LeftArm", "parent": "Arm", "pivot": [5, 30, 0],
                 "cubes": [{"origin": [4, 22, -2], "size": [4, 8, 4]}]},
                {"name": "LeftForeArm", "parent": "LeftArm", "pivot": [6, 22, 0],
                 "cubes": [{"origin": [4, 14, -2], "size": [4, 8, 4]}]},
                {"name": "LeftHand", "parent": "LeftForeArm", "pivot": [6, 14, 0]},
                {"name": "LeftHandLocator", "parent": "LeftHand", "pivot": [6, 14, 0]},
                {"name": "SheathLocator", "parent": "LeftHand", "pivot": [7, 14, 0]},
                {"name": "LeftWaistLocator", "parent": "LeftHand", "pivot": [4, 20, 0]},
                {"name": "RightArm", "parent": "Arm", "pivot": [-5, 30, 0],
                 "cubes": [{"origin": [-8, 22, -2], "size": [4, 8, 4]}]},
                {"name": "RightForeArm", "parent": "RightArm", "pivot": [-6, 22, 0],
                 "cubes": [{"origin": [-8, 14, -2], "size": [4, 8, 4]}]},
                {"name": "RightHand", "parent": "RightForeArm", "pivot": [-6, 14, 0]},
                {"name": "RightHandLocator", "parent": "RightHand", "pivot": [-6, 14, 0]},
                {"name": "BladeLocator", "parent": "RightHand", "pivot": [-7, 14, 0]},
                {"name": "RightWaistLocator", "parent": "UpBody", "pivot": [-4, 20, 0]},
                {"name": "PistolLocator", "parent": "UpBody", "pivot": [-6, 22, 0]},
                {"name": "ElytraLocator", "parent": "UpperBody", "pivot": [0, 28, 2]},
                {"name": "RifleLocator", "parent": "UpperBody", "pivot": [0, 26, 2]},
                {"name": "BackpackLocator", "parent": "UpperBody", "pivot": [0, 24, 3]},
                {"name": "DownBody", "parent": "AllBody", "pivot": [0, 20, 0]},
                {"name": "Leg", "parent": "DownBody", "pivot": [0, 20, 0]},
                {"name": "LeftLeg", "parent": "Leg", "pivot": [2, 20, 0],
                 "cubes": [{"origin": [0, 2, -2], "size": [4, 18, 4]}]},
                {"name": "LeftLowerLeg", "parent": "LeftLeg", "pivot": [2, 10, 0],
                 "cubes": [{"origin": [0, 2, -2], "size": [4, 8, 4]}]},
                {"name": "LeftFoot", "parent": "LeftLowerLeg", "pivot": [2, 2, 0],
                 "cubes": [{"origin": [0, 0, -4], "size": [4, 2, 6]}]},
                {"name": "RightLeg", "parent": "Leg", "pivot": [-2, 20, 0],
                 "cubes": [{"origin": [-4, 2, -2], "size": [4, 18, 4]}]},
                {"name": "RightLowerLeg", "parent": "RightLeg", "pivot": [-2, 10, 0],
                 "cubes": [{"origin": [-4, 2, -2], "size": [4, 8, 4]}]},
                {"name": "RightFoot", "parent": "RightLowerLeg", "pivot": [-2, 2, 0],
                 "cubes": [{"origin": [-4, 0, -4], "size": [4, 2, 6]}]},
            ],
        }],
    }
    arm = {
        "format_version": "1.12.0",
        "minecraft:geometry": [{
            "description": {"identifier": "geometry.arm", "texture_width": 128, "texture_height": 128},
            "bones": [
                {"name": "LeftArm", "pivot": [5, 29, 0], "cubes": [{"origin": [4, 20, -2], "size": [4, 10, 4]}]},
                {"name": "RightArm", "pivot": [-5, 29, 0], "cubes": [{"origin": [-8, 20, -2], "size": [4, 10, 4]}]},
                {"name": "LeftHandLocator", "parent": "LeftArm", "pivot": [6, 20, 0]},
                {"name": "RightHandLocator", "parent": "RightArm", "pivot": [-6, 20, 0]},
            ],
        }],
    }
    cfg = {
        "spec": 2,
        "metadata": {"name": "Selftest Model", "license": {"type": "CC0"},
                     "authors": [{"name": "selftest"}]},
        "properties": {"height_scale": 0.7, "width_scale": 0.7, "default_texture": "default"},
        "files": {"player": {
            "model": {"main": "models/main.json", "arm": "models/arm.json"},
            "texture": ["textures/default.png"],
        }},
    }
    return {
        "ysm.json": json.dumps(cfg, ensure_ascii=False, indent=2).encode("utf-8"),
        "models/main.json": json.dumps(main, ensure_ascii=False, indent=2).encode("utf-8"),
        "models/arm.json": json.dumps(arm, ensure_ascii=False, indent=2).encode("utf-8"),
        "textures/default.png": make_png(128, 128),
    }


def selftest():
    base = empty_pack()
    cases = []

    def mutate(name, fn):
        files = copy.deepcopy(base)
        fn(files)
        cases.append((name, files))

    def jload(files, key):
        return json.loads(files[key].decode("utf-8"))

    def jdump(files, key, obj):
        files[key] = json.dumps(obj, ensure_ascii=False).encode("utf-8")

    cases.append(("good-pack", copy.deepcopy(base)))
    mutate("missing-head", lambda f: jdump(f, "models/main.json", _drop_bone(jload(f, "models/main.json"), "Head")))
    mutate("wrong-locator-parent", lambda f: jdump(f, "models/main.json",
           _set_parent(jload(f, "models/main.json"), "LeftHandLocator", "Arm")))
    mutate("duplicate-bone", lambda f: jdump(f, "models/main.json",
           _duplicate_bone(jload(f, "models/main.json"), "Head")))
    mutate("spec-one", lambda f: jdump(f, "ysm.json", _set(jload(f, "ysm.json"), "spec", 1)))
    mutate("no-config", lambda f: f.pop("ysm.json"))
    mutate("missing-model", lambda f: f.pop("models/main.json"))
    mutate("missing-texture", lambda f: f.pop("textures/default.png"))
    mutate("texture-size", lambda f: f.__setitem__("textures/default.png", make_png(64, 64)))
    mutate("old-format", lambda f: jdump(f, "models/main.json",
           _set(jload(f, "models/main.json"), "format_version", "1.8.0")))
    mutate("uv-out", lambda f: jdump(f, "models/main.json", _bad_uv(jload(f, "models/main.json"))))
    mutate("arm-root", lambda f: jdump(f, "models/arm.json", _arm_root(jload(f, "models/arm.json"))))
    mutate("pruned-groups", lambda f: jdump(f, "models/main.json",
           _drop_all(jload(f, "models/main.json"), ["LeftHandLocator", "RightHandLocator"])))
    mutate("tiny-height", lambda f: jdump(f, "ysm.json",
           _set(_set(jload(f, "ysm.json"), "properties", {"height_scale": 0.2}), "spec", 2)))
    mutate("no-metadata", lambda f: jdump(f, "ysm.json", _drop(jload(f, "ysm.json"), "metadata")))
    mutate("not-json", lambda f: f.__setitem__("ysm.json", b"{nope"))
    mutate("multi-geometry", lambda f: jdump(f, "models/main.json",
           _dup_geometry(jload(f, "models/main.json"))))
    mutate("dangling-parent", lambda f: jdump(f, "models/main.json",
           _drop_bone(jload(f, "models/main.json"), "LeftHand")))
    mutate("no-cubes", lambda f: jdump(f, "models/main.json", _no_cubes(jload(f, "models/main.json"))))
    mutate("fake-png", lambda f: f.__setitem__("textures/default.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 16))
    mutate("parent-object", lambda f: jdump(f, "models/main.json", _parent_object(jload(f, "models/main.json"))))
    mutate("png-no-idat", lambda f: f.__setitem__("textures/default.png", _png_no_idat()))
    mutate("arm-no-cubes", lambda f: jdump(f, "models/arm.json", _no_cubes(jload(f, "models/arm.json"))))

    expect = {
        "good-pack": None,
        "missing-head": "E_BONE_MISSING",
        "wrong-locator-parent": "E_LOCATOR_PARENT",
        "duplicate-bone": "E_BONE_DUPLICATE",
        "spec-one": "E_SPEC",
        "no-config": "E_YSMCONFIG",
        "missing-model": "E_MODEL_MISSING",
        "missing-texture": "E_TEXTURE_MISSING",
        "texture-size": "E_TEXTURE_SIZE",
        "old-format": "E_FORMAT",
        "uv-out": "W_UV_RANGE",
        "arm-root": "E_ARM_ROOT",
        "pruned-groups": "E_BONE_MISSING",
        "tiny-height": "W_HEIGHT",
        "no-metadata": "E_METADATA",
        "not-json": "E_JSON",
        "multi-geometry": "W_MULTI_GEOMETRY",
        "dangling-parent": "E_PARENT_MISSING",
        "no-cubes": "E_EMPTY_GEOMETRY",
        "fake-png": "E_TEXTURE_FORMAT",
        "parent-object": "E_PARENT_TYPE",
        "png-no-idat": "E_TEXTURE_FORMAT",
        "arm-no-cubes": "E_EMPTY_GEOMETRY",
    }
    failures = []
    for name, files in cases:
        rep = check(files)
        codes = {e["code"] for e in rep.errors} | {w["code"] for w in rep.warnings}
        want = expect[name]
        if want is None or name == "multi-geometry":
            if rep.errors:
                failures.append("%s: expected clean, got %s" % (name, sorted({e["code"] for e in rep.errors})))
        elif want not in codes:
            failures.append("%s: expected %s, got %s" % (name, want, sorted(codes)))

    zip_ok = True
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "pack"
        write_pack(copy.deepcopy(base), src)
        zpath = Path(td) / "pack.zip"
        with zipfile.ZipFile(zpath, "w") as z:
            for f in src.rglob("*"):
                if f.is_file():
                    z.write(f, "wrapped/" + f.relative_to(src).as_posix())
        rep = check(load_pack(zpath))
        if rep.errors:
            zip_ok = False
            failures.append("zip: errors %s" % sorted({e["code"] for e in rep.errors}))

    fixed, notes = fix_pack(_drop_bone_pack(base))
    rep = check(fixed)
    if rep.errors:
        failures.append("fix: still has errors %s" % sorted({e["code"] for e in rep.errors}))
    if not notes:
        failures.append("fix: produced no notes")
    doc = json.loads(fixed["models/main.json"].decode("utf-8"))
    bones = {b["name"]: b for b in doc["minecraft:geometry"][0]["bones"]}
    if bones.get("LeftHandLocator", {}).get("pivot") != bones.get("LeftHand", {}).get("pivot"):
        failures.append("fix: added locator did not inherit the parent pivot")

    total = len(cases) + 2
    if failures:
        print("SELFTEST FAIL (%d/%d)" % (total - len(failures), total))
        for f in failures:
            print("  -", f)
        return 1
    print("SELFTEST PASS cases=%d" % total)
    return 0


def _png_no_idat():
    def chunk(tag, payload):
        body = tag + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 128, 128, 8, 6, 0, 0, 0))
            + chunk(b"IEND", b""))


def _no_cubes(doc):
    for geo in doc["minecraft:geometry"]:
        for b in geo["bones"]:
            b.pop("cubes", None)
    return doc


def _parent_object(doc):
    for geo in doc["minecraft:geometry"]:
        geo["bones"][0]["parent"] = {"x": 1}
    return doc


def _drop_bone_pack(base):
    files = copy.deepcopy(base)
    doc = json.loads(files["models/main.json"].decode("utf-8"))
    files["models/main.json"] = json.dumps(_drop_bone(doc, "LeftHandLocator")).encode("utf-8")
    return files


def _drop_bone(doc, name):
    for geo in doc["minecraft:geometry"]:
        geo["bones"] = [b for b in geo["bones"] if b.get("name") != name]
    return doc


def _drop_all(doc, names):
    for n in names:
        _drop_bone(doc, n)
    return doc


def _set_parent(doc, name, parent):
    for geo in doc["minecraft:geometry"]:
        for b in geo["bones"]:
            if b.get("name") == name:
                b["parent"] = parent
    return doc


def _duplicate_bone(doc, name):
    for geo in doc["minecraft:geometry"]:
        for b in list(geo["bones"]):
            if b.get("name") == name:
                geo["bones"].append(copy.deepcopy(b))
    return doc


def _bad_uv(doc):
    for geo in doc["minecraft:geometry"]:
        for b in geo["bones"]:
            for c in b.get("cubes", []):
                c["uv"] = {"north": {"uv": [120, 20], "uv_size": [32, 8]}}
    return doc


def _arm_root(doc):
    for geo in doc["minecraft:geometry"]:
        for b in geo["bones"]:
            if b.get("name") == "LeftArm":
                b["parent"] = "Root"
    return doc


def _dup_geometry(doc):
    geo = copy.deepcopy(doc["minecraft:geometry"][0])
    geo["description"]["identifier"] = "geometry.second"
    doc["minecraft:geometry"].append(geo)
    return doc


def _set(obj, key, value):
    obj[key] = value
    return obj


def _drop(obj, key):
    obj.pop(key, None)
    return obj


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate a Yes Steve Model (YSM) pack")
    ap.add_argument("pack", nargs="?", help="pack directory or .zip")
    ap.add_argument("--json", metavar="PATH", help="write a machine-readable report")
    ap.add_argument("--fix", action="store_true", help="apply mechanical repairs")
    ap.add_argument("-o", "--out", metavar="PATH", help="output directory for --fix")
    ap.add_argument("--add-optional", action="store_true",
                    help="with --fix, also add the optional attachment locators")
    ap.add_argument("--selftest", action="store_true", help="run the built-in fixture suite")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.pack:
        ap.print_help()
        return 2

    src = Path(args.pack)
    if not src.exists():
        print("pack not found: %s" % src, file=sys.stderr)
        return 2
    files = load_pack(src)
    if args.fix:
        if not args.out:
            ap.error("--fix needs -o <output-dir>")
        out_path = Path(args.out)
        if out_path.exists() and not out_path.is_dir():
            ap.error("--fix -o must be a directory, but a file exists there: %s" % out_path)
        fixed, notes = fix_pack(files, add_optional=args.add_optional)
        write_pack(fixed, Path(args.out))
        print("FIXED -> %s" % args.out)
        for n in notes:
            print("  -", n)
        files = fixed

    rep = check(files)
    label = str(args.out) if (args.fix and args.out) else str(src)
    payload = {"pack": label, "ok": rep.ok, "errors": rep.errors,
               "warnings": rep.warnings, "stats": rep.stats}
    if args.json:
        try:
            Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            print("cannot write --json report: %s" % e, file=sys.stderr)
            return 2

    print(("PASS" if rep.ok else "FAIL") + " " + label)
    if rep.stats:
        print("  " + " ".join("%s=%s" % (k, v) for k, v in rep.stats.items()))
    for e in rep.errors:
        print("  ERROR %-18s %s" % (e["code"], e["message"]))
    for w in rep.warnings:
        print("  WARN  %-18s %s" % (w["code"], w["message"]))
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())
