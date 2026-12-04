# -*- coding: utf-8 -*-
"""Read a .bbmodel or Bedrock .geo.json and report mechanically checkable facts.

No third-party dependencies. PNG size is read from the IHDR header.
"""
import base64
import json
import math
import os
import re
import struct

GRID_TOL = 1e-6
MIRROR_TOL = 1.0


def load(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def png_size(raw):
    if len(raw) < 24 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", raw[16:24])
    return int(w), int(h)


def texture_size(texture, base_dir):
    src = texture.get("source") or texture.get("path") or ""
    if isinstance(src, str) and src.startswith("data:image"):
        try:
            raw = base64.b64decode(src.split(",", 1)[1])
            return png_size(raw)
        except Exception:
            return None
    if isinstance(src, str) and src and base_dir:
        p = src if os.path.isabs(src) else os.path.join(base_dir, src)
        if os.path.exists(p):
            with open(p, "rb") as fh:
                return png_size(fh.read())
    return None


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _vec(item, key, default=(0.0, 0.0, 0.0)):
    v = item.get(key) or default
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        return tuple(default)
    return tuple(_num(x) for x in v)


def _walk_nodes(nodes, parent, depth, out_groups, out_elems):
    for node in nodes or []:
        if isinstance(node, str):
            out_elems.append((node, parent, depth))
            continue
        if not isinstance(node, dict):
            continue
        uuid = node.get("uuid") or node.get("name")
        out_groups.append({
            "uuid": uuid,
            "name": node.get("name") or "",
            "origin": _vec(node, "origin", (0.0, 0.0, 0.0)),
            "rotation": _vec(node, "rotation", (0.0, 0.0, 0.0)),
            "parent": parent,
            "depth": depth,
        })
        _walk_nodes(node.get("children"), uuid, depth + 1, out_groups, out_elems)


def _mirror_key(name):
    n = (name or "").lower()
    m = re.match(r"^(.*?)(?:_left|_l|left|\.l)$", n)
    if m:
        return m.group(1) + "*", "L"
    m = re.match(r"^(.*?)(?:_right|_r|right|\.r)$", n)
    if m:
        return m.group(1) + "*", "R"
    return None, None


def inspect_bbmodel(doc, path, grid=16):
    base_dir = os.path.dirname(os.path.abspath(path))
    elements = doc.get("elements") or []
    groups, elem_links = [], []
    _walk_nodes(doc.get("outliner") or [], None, 0, groups, elem_links)

    parent_of = {}
    depth_of = {}
    for uuid, parent, depth in elem_links:
        parent_of[uuid] = parent
        depth_of[uuid] = depth

    elem_ids = [e.get("uuid") for e in elements]
    seen, dup = set(), []
    for uid in elem_ids:
        if uid in seen:
            dup.append(uid)
        seen.add(uid)
    unparented = [e.get("name") or e.get("uuid") for e in elements if e.get("uuid") not in parent_of]

    off_grid, zero_size, inverted = [], [], []
    bbox = None
    for e in elements:
        frm, to = _vec(e, "from"), _vec(e, "to")
        name = e.get("name") or e.get("uuid")
        for v in list(frm) + list(to):
            if abs(v * grid - round(v * grid)) > 1e-4:
                off_grid.append(name)
                break
        size = [to[i] - frm[i] for i in range(3)]
        if any(abs(s) < 1e-6 for s in size):
            zero_size.append(name)
        if any(s < 0 for s in size):
            inverted.append(name)
        lo = [min(frm[i], to[i]) for i in range(3)]
        hi = [max(frm[i], to[i]) for i in range(3)]
        if bbox is None:
            bbox = [lo, hi]
        else:
            bbox[0] = [min(bbox[0][i], lo[i]) for i in range(3)]
            bbox[1] = [max(bbox[1][i], hi[i]) for i in range(3)]

    textures = doc.get("textures") or []
    tex_sizes = []
    for t in textures:
        size = texture_size(t, base_dir)
        tex_sizes.append(size)
    max_tex = max([s[0] for s in tex_sizes if s] or [0])
    max_tex_h = max([s[1] for s in tex_sizes if s] or [0])

    missing_uv, missing_texture, uv_out = [], [], []
    total_faces = 0
    uv_faces = 0
    for e in elements:
        faces = e.get("faces") or {}
        for fname, face in faces.items():
            if not isinstance(face, dict):
                continue
            total_faces += 1
            uv = face.get("uv")
            if not uv or len(uv) != 4:
                missing_uv.append("%s/%s" % (e.get("name") or e.get("uuid"), fname))
                continue
            uv_faces += 1
            idx = face.get("texture")
            if idx is None:
                missing_texture.append("%s/%s" % (e.get("name") or e.get("uuid"), fname))
                continue
            if not isinstance(idx, int) or not 0 <= idx < len(tex_sizes):
                missing_texture.append("%s/%s (texture %r)" % (e.get("name") or e.get("uuid"), fname, idx))
                continue
            size = tex_sizes[idx]
            if size:
                w, h = size
                u1, v1, u2, v2 = [float(x) for x in uv]
                if min(u1, u2) < -1e-6 or min(v1, v2) < -1e-6 or max(u1, u2) > w + 1e-6 or max(v1, v2) > h + 1e-6:
                    uv_out.append("%s/%s" % (e.get("name") or e.get("uuid"), fname))

    animations = doc.get("animations") or []
    loops, loop_closed, loop_open = 0, 0, []
    channels_by_group = {}
    for anim in animations:
        is_loop = str(anim.get("loop", "")).lower() in ("loop", "true")
        if is_loop:
            loops += 1
        animators = anim.get("animators") or {}
        closed_here = True
        for aid, animator in animators.items():
            gname = animator.get("name") or aid
            kfs = animator.get("keyframes") or []
            for kf in kfs:
                channels_by_group.setdefault(gname, set()).add(kf.get("channel"))
            if not is_loop or not kfs:
                continue
            by_channel = {}
            for kf in kfs:
                by_channel.setdefault(kf.get("channel"), []).append(kf)
            for ch, seq in by_channel.items():
                seq = sorted(seq, key=lambda k: _num(k.get("time")))
                first = (seq[0].get("data_points") or [{}])[0]
                last = (seq[-1].get("data_points") or [{}])[0]
                same = all(abs(_num(first.get(k)) - _num(last.get(k))) < 1e-3 for k in ("x", "y", "z"))
                if not same:
                    closed_here = False
                    loop_open.append("%s/%s/%s" % (anim.get("name"), gname, ch))
        if is_loop and closed_here:
            loop_closed += 1

    rigged = [g for g in groups if g["uuid"] in channels_by_group or g["name"] in channels_by_group]
    non_origin_pivots = [g for g in groups if any(abs(v) > 1e-6 for v in g["origin"])]

    mirror = mirror_report(elements, groups, parent_of)

    return {
        "path": os.path.abspath(path),
        "kind": "bbmodel",
        "format": (doc.get("meta") or {}).get("model_format", "unknown"),
        "cubes": len(elements),
        "groups": len(groups),
        "max_depth": max([g["depth"] for g in groups] + [0]),
        "unparented": unparented,
        "duplicate_uuid": dup,
        "off_grid": off_grid,
        "zero_size": zero_size,
        "inverted": inverted,
        "bbox": bbox,
        "textures": len(textures),
        "texture_size": [max_tex, max_tex_h],
        "texture_names": [t.get("name") for t in textures],
        "faces": total_faces,
        "faces_with_uv": uv_faces,
        "missing_uv": missing_uv,
        "missing_texture": missing_texture,
        "uv_out_of_bounds": uv_out,
        "animations": len(animations),
        "animation_names": [a.get("name") for a in animations],
        "duplicate_animation": sorted({n for n in [a.get("name") for a in animations]
                                      if n and [x.get("name") for x in animations].count(n) > 1}),
        "animation_detail": [{"name": a.get("name"),
                              "loop": str(a.get("loop", "")).lower(),
                              "length": _num(a.get("length", a.get("animation_length")))} for a in animations],
        "loops": loops,
        "loops_closed": loop_closed,
        "loops_open": loop_open,
        "animated_groups": sorted(channels_by_group.keys()),
        "rigged_groups": len(rigged),
        "non_origin_pivots": len(non_origin_pivots),
        "mirror": mirror,
    }


def inspect_geo(doc, path, grid=16):
    geos = doc.get("minecraft:geometry") or []
    if not geos:
        raise ValueError("not a bedrock geometry file: missing minecraft:geometry")
    geo = geos[0]
    desc = geo.get("description") or {}
    bones = geo.get("bones") or []
    cubes, uv_missing, zero_size, off_grid, uv_out = 0, [], [], [], []
    bbox = None
    for bone in bones:
        for cube in bone.get("cubes") or []:
            cubes += 1
            size = cube.get("size") or [0, 0, 0]
            origin = cube.get("origin") or [0, 0, 0]
            if any(abs(float(s)) < 1e-6 for s in size):
                zero_size.append(bone.get("name"))
            if not cube.get("uv"):
                uv_missing.append(bone.get("name"))
            if any(abs(float(v) * grid - round(float(v) * grid)) > 1e-4 for v in list(origin) + list(size)):
                off_grid.append(bone.get("name"))
            uv = cube.get("uv")
            if isinstance(uv, (list, tuple)) and uv:
                tw0 = int(desc.get("texture_width", 0) or 0)
                th0 = int(desc.get("texture_height", 0) or 0)
                over = False
                if tw0 and (float(uv[0]) > tw0 + 1e-6 or (len(uv) > 3 and float(uv[2]) > tw0 + 1e-6)):
                    over = True
                if th0 and len(uv) > 1 and (float(uv[1]) > th0 + 1e-6 or (len(uv) > 3 and float(uv[3]) > th0 + 1e-6)):
                    over = True
                if any(float(v) < -1e-6 for v in uv) or over:
                    uv_out.append(bone.get("name"))
            lo = [float(origin[i]) for i in range(3)]
            hi = [float(origin[i]) + float(size[i]) for i in range(3)]
            if bbox is None:
                bbox = [lo, hi]
            else:
                bbox[0] = [min(bbox[0][i], lo[i]) for i in range(3)]
                bbox[1] = [max(bbox[1][i], hi[i]) for i in range(3)]
    tw, th = int(desc.get("texture_width", 0)), int(desc.get("texture_height", 0))
    pivots = [b for b in bones if any(abs(float(x)) > 1e-6 for x in (b.get("pivot") or [0, 0, 0]))]
    seen_bones, dup_bones = set(), []
    for b in bones:
        name = b.get("name")
        if name in seen_bones:
            dup_bones.append(name)
        seen_bones.add(name)
    return {
        "path": os.path.abspath(path),
        "kind": "geo",
        "format": "bedrock_geometry",
        "identifier": desc.get("identifier", ""),
        "cubes": cubes,
        "groups": len(bones),
        "max_depth": 0,
        "unparented": [],
        "off_grid": off_grid,
        "zero_size": zero_size,
        "inverted": [],
        "bbox": bbox,
        "textures": 1 if tw else 0,
        "texture_size": [tw, th],
        "texture_names": [],
        "faces": cubes * 6,
        "faces_with_uv": (cubes * 6) - len(uv_missing) * 6 if cubes else 0,
        "missing_uv": uv_missing,
        "missing_texture": [],
        "uv_out_of_bounds": uv_out,
        "animations": 0,
        "loops": 0,
        "loops_closed": 0,
        "loops_open": [],
        "animated_groups": [],
        "rigged_groups": len(bones),
        "non_origin_pivots": len(pivots),
        "duplicate_bone": dup_bones,
        "mirror": {"pairs": 0, "score": None},
    }


def mirror_report(elements, groups, parent_of):
    by_group = {}
    for g in groups:
        by_group.setdefault(g["uuid"], []).append(g)
    keyed = {}
    for g in groups:
        key, side = _mirror_key(g.get("name"))
        if key:
            keyed.setdefault(key, {})[side] = g
    pairs = 0
    matched = 0
    total = 0
    for key, sides in keyed.items():
        if "L" not in sides or "R" not in sides:
            continue
        pairs += 1
        left_elems = [e for e in elements if parent_of.get(e.get("uuid")) == sides["L"]["uuid"]]
        right_elems = [e for e in elements if parent_of.get(e.get("uuid")) == sides["R"]["uuid"]]
        for le in left_elems:
            total += 1
            lf, lt = _vec(le, "from"), _vec(le, "to")
            for re_ in right_elems:
                rf, rt = _vec(re_, "from"), _vec(re_, "to")
                if (abs(-lt[0] - rf[0]) <= MIRROR_TOL and abs(-lf[0] - rt[0]) <= MIRROR_TOL
                        and abs(lf[1] - rf[1]) <= MIRROR_TOL and abs(lt[1] - rt[1]) <= MIRROR_TOL
                        and abs(lf[2] - rf[2]) <= MIRROR_TOL and abs(lt[2] - rt[2]) <= MIRROR_TOL):
                    matched += 1
                    break
    if total == 0:
        return {"pairs": pairs, "score": None}
    return {"pairs": pairs, "score": 10.0 * matched / total, "matched": matched, "total": total}


def parent_uuid(elem):
    return (elem.get("_parent") or {}).get("uuid") if isinstance(elem.get("_parent"), dict) else elem.get("__parent__")


def inspect(path, grid=16):
    doc = load(path)
    if not isinstance(doc, dict):
        raise ValueError("model root must be a JSON object")
    if "minecraft:geometry" in doc:
        return inspect_geo(doc, path, grid)
    if not isinstance(doc.get("elements"), list):
        raise ValueError("not a .bbmodel: missing elements[]")
    return inspect_bbmodel(doc, path, grid)
