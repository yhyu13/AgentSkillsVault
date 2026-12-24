#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-Page GDD core library: validation, layout, SVG/HTML rendering.

Distilled from Stone Librande's GDC 2010 talk "One-Page Designs" (EA/Maxis).
Stdlib only; imported by validate_page.py, render_page.py, audit_page.py and selfcheck.py.
"""
from __future__ import annotations

import datetime as _dt
import html as _html
import json
import math
import os
import re
import tempfile
from pathlib import Path

SCHEMA_VERSION = 1
PATTERNS = (
    "flow-map",
    "zone-map",
    "system-diagram",
    "relationship-triangle",
    "matrix",
    "storyboard",
    "time-space-map",
)
SHAPES = ("circle", "square", "triangle", "diamond", "line", "arrow")
SKETCHES = ("wave", "loop", "rise", "branch", "spark", "grid", "clock", "box", "arrow")
FONT_FAMILY = "Microsoft YaHei, PingFang SC, Noto Sans CJK SC, Arial, sans-serif"
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
TOP_KEYS = (
    "schema_version", "meta", "canvas", "palette", "title", "subtitle",
    "sidebar", "description", "notes", "legend", "pattern", "pattern_data",
)


class SpecError(ValueError):
    """Raised when a spec violates the One-Page GDD contract."""

    def __init__(self, errors):
        if isinstance(errors, str):
            errors = [errors]
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


# ---------------------------------------------------------------- primitives

def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


def _has_surrogate(value):
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in value)


def _is_xml_char(ch):
    code = ord(ch)
    return (
        code in (0x9, 0xA, 0xD)
        or 0x20 <= code <= 0xD7FF
        or 0xE000 <= code <= 0xFFFD
        or 0x10000 <= code <= 0x10FFFF
    )


def _has_bad_char(value):
    return any(not _is_xml_char(ch) for ch in value)


def _str_ok(value, min_len, max_len):
    if not isinstance(value, str) or _has_bad_char(value):
        return False
    text = value.strip()
    return min_len <= len(text) <= max_len


def _add(errors, path, message):
    errors.append(f"{path}: {message}")


def _check_keys(errors, path, obj, required, optional=()):
    if not isinstance(obj, dict):
        _add(errors, path, "must be an object")
        return False
    allowed = set(required) | set(optional)
    for key in obj:
        if not isinstance(key, str) or _has_bad_char(key):
            _add(errors, path, "contains an invalid key (non-string or XML-illegal character)")
            continue
        if key not in allowed:
            _add(errors, f"{path}.{key}", "unknown key")
    for key in required:
        if key not in obj:
            _add(errors, f"{path}.{key}", "missing required key")
    return True


def _check_str(errors, path, value, min_len=1, max_len=200):
    if not _str_ok(value, min_len, max_len):
        _add(errors, path, "must be a string of %d-%d characters without control characters" % (min_len, max_len))
        return False
    return True


def _check_color(errors, path, value):
    if not isinstance(value, str) or not HEX_RE.match(value):
        _add(errors, path, "must be a #RRGGBB color")
        return False
    return True


def _hex_to_rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _channel_lum(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color):
    r, g, b = _hex_to_rgb(color)
    return 0.2126 * _channel_lum(r) + 0.7152 * _channel_lum(g) + 0.0722 * _channel_lum(b)


def contrast_ratio(fg, bg):
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def char_units(ch):
    code = ord(ch)
    if code >= 0x2E80 or 0xFF00 <= code <= 0xFFEF:
        return 1.0
    return 0.56


def text_width(text, size):
    return sum(char_units(ch) for ch in text) * size


def wrap_text(text, max_width, size, max_lines):
    """Greedy character wrap. Returns (lines, fits)."""
    if max_lines < 1:
        return [""], False
    lines = []
    current = ""
    for ch in text:
        if ch == "\n":
            lines.append(current)
            current = ""
            continue
        if current and text_width(current + ch, size) > max_width:
            lines.append(current)
            current = ch
        else:
            current += ch
    if current or not lines:
        lines.append(current)
    if len(lines) > max_lines:
        return lines[:max_lines], False
    return lines, all(text_width(line, size) <= max_width + 1e-6 for line in lines)


def _no_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate object key %r" % (key,))
        obj[key] = value
    return obj


def load_spec(path):
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise SpecError("cannot read %s: %s" % (path, exc)) from exc
    except UnicodeDecodeError as exc:
        raise SpecError("%s is not valid UTF-8: %s" % (path, exc)) from exc
    try:
        return json.loads(raw, object_pairs_hook=_no_duplicate_keys)
    except (json.JSONDecodeError, ValueError) as exc:
        raise SpecError("%s is not valid JSON, has duplicate keys, or has a numeric literal that is too large: %s" % (path, exc)) from exc


# ---------------------------------------------------------- common contract

def validate_common(spec):
    errors = []
    if not isinstance(spec, dict):
        return ["spec: must be a JSON object"]
    _check_keys(errors, "spec", spec, TOP_KEYS)
    sv = spec.get("schema_version")
    if not _is_int(sv) or sv != SCHEMA_VERSION:
        _add(errors, "schema_version", "must be %d" % SCHEMA_VERSION)

    meta = spec.get("meta")
    if _check_keys(errors, "meta", meta, ("title", "version", "date"), ("author", "source")):
        _check_str(errors, "meta.title", meta.get("title"), 1, 80)
        _check_str(errors, "meta.version", meta.get("version"), 1, 20)
        date = meta.get("date")
        if not isinstance(date, str) or not DATE_RE.match(date):
            _add(errors, "meta.date", "must be YYYY-MM-DD")
        else:
            try:
                _dt.date.fromisoformat(date)
            except ValueError:
                _add(errors, "meta.date", "is not a real calendar date")
        if "author" in meta:
            _check_str(errors, "meta.author", meta.get("author"), 1, 60)
        if "source" in meta:
            _check_str(errors, "meta.source", meta.get("source"), 1, 120)

    canvas = spec.get("canvas")
    if _check_keys(errors, "canvas", canvas, ("width", "height", "margin")):
        for key, lo, hi in (("width", 800, 4000), ("height", 600, 3000), ("margin", 24, 160)):
            val = canvas.get(key)
            if not _is_int(val) or not (lo <= val <= hi):
                _add(errors, "canvas.%s" % key, "must be an integer in [%d, %d]" % (lo, hi))
        if _is_int(canvas.get("width")) and _is_int(canvas.get("height")):
            if canvas["width"] <= canvas["height"]:
                _add(errors, "canvas", "width must be greater than height (landscape)")

    palette = spec.get("palette")
    if _check_keys(errors, "palette", palette, ("ink", "muted", "accent", "line", "background", "fills")):
        for key in ("ink", "muted", "accent", "line", "background"):
            _check_color(errors, "palette.%s" % key, palette.get(key))
        fills = palette.get("fills")
        if not isinstance(fills, list) or not (2 <= len(fills) <= 8):
            _add(errors, "palette.fills", "must be a list of 2-8 #RRGGBB colors")
        else:
            for i, color in enumerate(fills):
                _check_color(errors, "palette.fills[%d]" % i, color)
        color_keys = ("ink", "muted", "accent", "background")
        if all(isinstance(palette.get(k), str) and HEX_RE.match(palette.get(k) or "") for k in color_keys):
            bg = palette["background"]
            if contrast_ratio(palette["ink"], bg) < 4.5:
                _add(errors, "palette.ink", "contrast against background must be >= 4.5:1")
            if contrast_ratio(palette["muted"], bg) < 3.0:
                _add(errors, "palette.muted", "contrast against background must be >= 3.0:1")
            if contrast_ratio(palette["accent"], bg) < 3.0:
                _add(errors, "palette.accent", "contrast against background must be >= 3.0:1")

    _check_str(errors, "title", spec.get("title"), 1, 90)
    _check_str(errors, "subtitle", spec.get("subtitle"), 0, 160)

    sidebar = spec.get("sidebar")
    if _check_keys(errors, "sidebar", sidebar, ("heading", "bullets")):
        _check_str(errors, "sidebar.heading", sidebar.get("heading"), 1, 30)
        bullets = sidebar.get("bullets")
        if not isinstance(bullets, list) or not (2 <= len(bullets) <= 8):
            _add(errors, "sidebar.bullets", "must be a list of 2-8 strings")
        else:
            for i, b in enumerate(bullets):
                _check_str(errors, "sidebar.bullets[%d]" % i, b, 1, 70)

    _check_str(errors, "description", spec.get("description"), 1, 420)

    notes = spec.get("notes")
    if not isinstance(notes, list) or len(notes) > 4:
        _add(errors, "notes", "must be a list of 0-4 strings")
    else:
        for i, n in enumerate(notes):
            _check_str(errors, "notes[%d]" % i, n, 1, 140)

    legend = spec.get("legend")
    if not isinstance(legend, list) or len(legend) > 8:
        _add(errors, "legend", "must be a list of 0-8 entries")
    else:
        for i, item in enumerate(legend):
            if _check_keys(errors, "legend[%d]" % i, item, ("label", "shape"), ("fill",)):
                _check_str(errors, "legend[%d].label" % i, item.get("label"), 1, 30)
                if item.get("shape") not in SHAPES:
                    _add(errors, "legend[%d].shape" % i, "must be one of %s" % ", ".join(SHAPES))
                if "fill" in item:
                    _check_color(errors, "legend[%d].fill" % i, item.get("fill"))

    pattern = spec.get("pattern")
    if pattern not in PATTERNS:
        _add(errors, "pattern", "must be one of %s" % ", ".join(PATTERNS))
    if not isinstance(spec.get("pattern_data"), dict):
        _add(errors, "pattern_data", "must be an object")
    return errors


# ------------------------------------------------------ pattern validators

def _validate_flow_map(data):
    errors = []
    if not _check_keys(errors, "pattern_data", data, ("stages", "nodes", "edges"), ("start", "goal", "allow_cycles")):
        return errors
    stages = data.get("stages")
    stage_ids = set()
    if not isinstance(stages, list) or not (1 <= len(stages) <= 6):
        _add(errors, "pattern_data.stages", "must be a list of 1-6 stages")
    else:
        for i, st in enumerate(stages):
            p = "pattern_data.stages[%d]" % i
            if _check_keys(errors, p, st, ("id", "label")):
                _check_str(errors, p + ".id", st.get("id"), 1, 20)
                _check_str(errors, p + ".label", st.get("label"), 1, 16)
                sid = st.get("id")
                if isinstance(sid, str):
                    if sid in stage_ids:
                        _add(errors, p + ".id", "duplicate id '%s'" % sid)
                    stage_ids.add(sid)
    nodes = data.get("nodes")
    node_ids = set()
    if not isinstance(nodes, list) or not (2 <= len(nodes) <= 24):
        _add(errors, "pattern_data.nodes", "must be a list of 2-24 nodes")
    else:
        for i, nd in enumerate(nodes):
            p = "pattern_data.nodes[%d]" % i
            if _check_keys(errors, p, nd, ("id", "stage", "label"), ("note",)):
                _check_str(errors, p + ".id", nd.get("id"), 1, 20)
                _check_str(errors, p + ".label", nd.get("label"), 1, 20)
                if "note" in nd:
                    _check_str(errors, p + ".note", nd.get("note"), 1, 40)
                nid = nd.get("id")
                if isinstance(nid, str):
                    if nid in node_ids:
                        _add(errors, p + ".id", "duplicate id '%s'" % nid)
                    node_ids.add(nid)
                stg = nd.get("stage")
                if isinstance(stg, str) and stg not in stage_ids:
                    _add(errors, p + ".stage", "unknown stage '%s'" % stg)
    edges = data.get("edges")
    pairs = set()
    adj = {}
    if not isinstance(edges, list) or not (1 <= len(edges) <= 40):
        _add(errors, "pattern_data.edges", "must be a list of 1-40 edges")
    else:
        for i, ed in enumerate(edges):
            p = "pattern_data.edges[%d]" % i
            if _check_keys(errors, p, ed, ("from", "to"), ("label",)):
                frm, to = ed.get("from"), ed.get("to")
                if "label" in ed:
                    _check_str(errors, p + ".label", ed.get("label"), 1, 16)
                for key, val in (("from", frm), ("to", to)):
                    if not isinstance(val, str) or val not in node_ids:
                        _add(errors, "%s.%s" % (p, key), "unknown node '%s'" % (val,))
                if isinstance(frm, str) and isinstance(to, str) and frm in node_ids and to in node_ids:
                    if frm == to:
                        _add(errors, p, "self-loop is not allowed")
                    elif (frm, to) in pairs:
                        _add(errors, p, "duplicate edge %s->%s" % (frm, to))
                    else:
                        pairs.add((frm, to))
                        adj.setdefault(frm, []).append(to)
    start = data.get("start")
    if "start" in data and (not isinstance(start, str) or start not in node_ids):
        _add(errors, "pattern_data.start", "unknown node '%s'" % (start,))
    if "goal" in data and (not isinstance(data.get("goal"), str) or data.get("goal") not in node_ids):
        _add(errors, "pattern_data.goal", "unknown node '%s'" % (data.get("goal"),))
    if "allow_cycles" in data and not isinstance(data.get("allow_cycles"), bool):
        _add(errors, "pattern_data.allow_cycles", "must be a boolean")
    if errors:
        return errors
    if not data.get("allow_cycles", False):
        color = {}

        def has_cycle(u):
            color[u] = 1
            for v in adj.get(u, []):
                if color.get(v) == 1:
                    return True
                if color.get(v, 0) == 0 and has_cycle(v):
                    return True
            color[u] = 2
            return False

        if any(color.get(n, 0) == 0 and has_cycle(n) for n in sorted(node_ids)):
            _add(errors, "pattern_data.edges", "cycle detected; set allow_cycles=true if intentional")
    if isinstance(start, str) and start in node_ids:
        seen = {start}
        stack = [start]
        while stack:
            u = stack.pop()
            for v in adj.get(u, []):
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        missing = sorted(node_ids - seen)
        if missing:
            _add(errors, "pattern_data.edges", "unreachable from start '%s': %s" % (start, ", ".join(missing)))
    return errors


def _validate_norm_rect(errors, path, obj, min_w=0.08, min_h=0.06):
    for key in ("x", "y", "w", "h"):
        if not _is_num(obj.get(key)):
            _add(errors, "%s.%s" % (path, key), "must be a finite number")
            return False
    x, y, w, h = obj["x"], obj["y"], obj["w"], obj["h"]
    if w <= 0 or h <= 0:
        _add(errors, path, "width and height must be > 0")
        return False
    if w < min_w or h < min_h:
        _add(errors, path, "zone is too small (w >= %.2f, h >= %.2f)" % (min_w, min_h))
    if x < 0 or y < 0 or x + w > 1 + 1e-9 or y + h > 1 + 1e-9:
        _add(errors, path, "zone must stay inside the normalized [0,1] map area")
        return False
    return True


def _rects_overlap(a, b, eps=1e-9):
    return (
        a[0] < b[0] + b[2] - eps
        and b[0] < a[0] + a[2] - eps
        and a[1] < b[1] + b[3] - eps
        and b[1] < a[1] + a[3] - eps
    )


def _validate_zones(errors, zones, min_count=1, max_count=12):
    ids = set()
    rects = []
    if not isinstance(zones, list) or not (min_count <= len(zones) <= max_count):
        _add(errors, "pattern_data.zones", "must be a list of %d-%d zones" % (min_count, max_count))
        return ids, rects
    for i, z in enumerate(zones):
        p = "pattern_data.zones[%d]" % i
        if _check_keys(errors, p, z, ("id", "label", "x", "y", "w", "h"), ("fill",)):
            _check_str(errors, p + ".id", z.get("id"), 1, 20)
            _check_str(errors, p + ".label", z.get("label"), 1, 18)
            if "fill" in z and not _check_color(errors, p + ".fill", z.get("fill")):
                pass
            zid = z.get("id")
            if isinstance(zid, str):
                if zid in ids:
                    _add(errors, p + ".id", "duplicate id '%s'" % zid)
                ids.add(zid)
            if _validate_norm_rect(errors, p, z):
                rects.append((p, z["x"], z["y"], z["w"], z["h"]))
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            if _rects_overlap(rects[i][1:], rects[j][1:]):
                _add(errors, rects[j][0], "overlaps %s" % rects[i][0])
    return ids, rects


def _validate_zone_map(data):
    errors = []
    if not _check_keys(errors, "pattern_data", data, ("zones",), ("routes", "pois")):
        return errors
    ids, _rects = _validate_zones(errors, data.get("zones"))
    routes = data.get("routes", [])
    if not isinstance(routes, list) or len(routes) > 20:
        _add(errors, "pattern_data.routes", "must be a list of 0-20 routes")
    else:
        seen = set()
        for i, r in enumerate(routes):
            p = "pattern_data.routes[%d]" % i
            if _check_keys(errors, p, r, ("from", "to"), ("label",)):
                frm, to = r.get("from"), r.get("to")
                if "label" in r:
                    _check_str(errors, p + ".label", r.get("label"), 1, 16)
                for key, val in (("from", frm), ("to", to)):
                    if not isinstance(val, str) or val not in ids:
                        _add(errors, "%s.%s" % (p, key), "unknown zone '%s'" % (val,))
                if isinstance(frm, str) and isinstance(to, str) and frm == to:
                    _add(errors, p, "self-loop is not allowed")
                elif isinstance(frm, str) and isinstance(to, str) and (frm, to) in seen:
                    _add(errors, p, "duplicate route %s->%s" % (frm, to))
                elif isinstance(frm, str) and isinstance(to, str):
                    seen.add((frm, to))
    pois = data.get("pois", [])
    if not isinstance(pois, list) or len(pois) > 20:
        _add(errors, "pattern_data.pois", "must be a list of 0-20 points of interest")
    else:
        for i, poi in enumerate(pois):
            p = "pattern_data.pois[%d]" % i
            if _check_keys(errors, p, poi, ("zone", "label")):
                _check_str(errors, p + ".label", poi.get("label"), 1, 20)
                if not isinstance(poi.get("zone"), str) or poi.get("zone") not in ids:
                    _add(errors, p + ".zone", "unknown zone '%s'" % (poi.get("zone"),))
    return errors


def _validate_system_diagram(data):
    errors = []
    if not _check_keys(errors, "pattern_data", data, ("modules", "flows"), ("hub",)):
        return errors
    modules = data.get("modules")
    ids = set()
    if not isinstance(modules, list) or not (2 <= len(modules) <= 12):
        _add(errors, "pattern_data.modules", "must be a list of 2-12 modules")
    else:
        for i, mod in enumerate(modules):
            p = "pattern_data.modules[%d]" % i
            if _check_keys(errors, p, mod, ("id", "label"), ("note",)):
                _check_str(errors, p + ".id", mod.get("id"), 1, 20)
                _check_str(errors, p + ".label", mod.get("label"), 1, 18)
                if "note" in mod:
                    _check_str(errors, p + ".note", mod.get("note"), 1, 30)
                mid = mod.get("id")
                if isinstance(mid, str):
                    if mid in ids:
                        _add(errors, p + ".id", "duplicate id '%s'" % mid)
                    ids.add(mid)
    flows = data.get("flows")
    if not isinstance(flows, list) or not (1 <= len(flows) <= 30):
        _add(errors, "pattern_data.flows", "must be a list of 1-30 flows")
    else:
        seen = set()
        for i, fl in enumerate(flows):
            p = "pattern_data.flows[%d]" % i
            if _check_keys(errors, p, fl, ("from", "to"), ("label",)):
                frm, to = fl.get("from"), fl.get("to")
                if "label" in fl:
                    _check_str(errors, p + ".label", fl.get("label"), 1, 16)
                for key, val in (("from", frm), ("to", to)):
                    if not isinstance(val, str) or val not in ids:
                        _add(errors, "%s.%s" % (p, key), "unknown module '%s'" % (val,))
                if isinstance(frm, str) and isinstance(to, str) and frm == to:
                    _add(errors, p, "self-loop is not allowed")
                elif isinstance(frm, str) and isinstance(to, str) and (frm, to) in seen:
                    _add(errors, p, "duplicate flow %s->%s" % (frm, to))
                elif isinstance(frm, str) and isinstance(to, str):
                    seen.add((frm, to))
    if "hub" in data and (not isinstance(data.get("hub"), str) or data.get("hub") not in ids):
        _add(errors, "pattern_data.hub", "unknown module '%s'" % (data.get("hub"),))
    return errors


def _validate_relationship_triangle(data):
    errors = []
    if not _check_keys(errors, "pattern_data", data, ("axes", "items")):
        return errors
    axes = data.get("axes")
    if not isinstance(axes, list) or len(axes) != 3:
        _add(errors, "pattern_data.axes", "must contain exactly 3 axes")
    else:
        for i, ax in enumerate(axes):
            p = "pattern_data.axes[%d]" % i
            if _check_keys(errors, p, ax, ("label", "low", "high")):
                _check_str(errors, p + ".label", ax.get("label"), 1, 16)
                _check_str(errors, p + ".low", ax.get("low"), 1, 20)
                _check_str(errors, p + ".high", ax.get("high"), 1, 20)
    items = data.get("items")
    ids = set()
    if not isinstance(items, list) or not (1 <= len(items) <= 12):
        _add(errors, "pattern_data.items", "must be a list of 1-12 items")
    else:
        for i, it in enumerate(items):
            p = "pattern_data.items[%d]" % i
            if _check_keys(errors, p, it, ("id", "label", "scores")):
                _check_str(errors, p + ".id", it.get("id"), 1, 20)
                _check_str(errors, p + ".label", it.get("label"), 1, 16)
                iid = it.get("id")
                if isinstance(iid, str):
                    if iid in ids:
                        _add(errors, p + ".id", "duplicate id '%s'" % iid)
                    ids.add(iid)
                scores = it.get("scores")
                if not isinstance(scores, list) or len(scores) != 3:
                    _add(errors, p + ".scores", "must be a list of 3 numbers in [0,10]")
                else:
                    for j, sc in enumerate(scores):
                        if not _is_num(sc) or not (0 <= sc <= 10):
                            _add(errors, "%s.scores[%d]" % (p, j), "must be a finite number in [0,10]")
                    if all(_is_num(sc) for sc in scores) and sum(scores) <= 0:
                        _add(errors, p + ".scores", "sum of scores must be > 0")
    return errors


def _validate_matrix(data):
    errors = []
    if not _check_keys(errors, "pattern_data", data, ("rows", "cols"), ("cells", "row_axis", "col_axis")):
        return errors
    for key in ("rows", "cols"):
        vals = data.get(key)
        if not isinstance(vals, list) or not (2 <= len(vals) <= 8):
            _add(errors, "pattern_data.%s" % key, "must be a list of 2-8 strings")
        else:
            seen = set()
            for i, v in enumerate(vals):
                if not _check_str(errors, "pattern_data.%s[%d]" % (key, i), v, 1, 18):
                    continue
                norm = v.strip()
                if norm in seen:
                    _add(errors, "pattern_data.%s[%d]" % (key, i), "duplicate label '%s'" % norm)
                seen.add(norm)
    for key in ("row_axis", "col_axis"):
        if key in data:
            _check_str(errors, "pattern_data.%s" % key, data.get(key), 1, 20)
    cells = data.get("cells", [])
    if not isinstance(cells, list):
        _add(errors, "pattern_data.cells", "must be a list")
        return errors
    rows, cols = data.get("rows"), data.get("cols")
    nrows = len(rows) if isinstance(rows, list) else 0
    ncols = len(cols) if isinstance(cols, list) else 0
    seen = set()
    for i, cell in enumerate(cells):
        p = "pattern_data.cells[%d]" % i
        if _check_keys(errors, p, cell, ("row", "col", "text"), ("fill",)):
            r, c, text = cell.get("row"), cell.get("col"), cell.get("text")
            if not _is_int(r) or not (0 <= r < nrows):
                _add(errors, p + ".row", "must be an integer in [0,%d)" % nrows)
            if not _is_int(c) or not (0 <= c < ncols):
                _add(errors, p + ".col", "must be an integer in [0,%d)" % ncols)
            _check_str(errors, p + ".text", text, 1, 24)
            if "fill" in cell:
                _check_color(errors, p + ".fill", cell.get("fill"))
            if _is_int(r) and _is_int(c):
                if (r, c) in seen:
                    _add(errors, p, "duplicate cell (%d,%d)" % (r, c))
                seen.add((r, c))
    return errors


def _validate_storyboard(data):
    errors = []
    if not _check_keys(errors, "pattern_data", data, ("panels",)):
        return errors
    panels = data.get("panels")
    if not isinstance(panels, list) or not (4 <= len(panels) <= 8):
        _add(errors, "pattern_data.panels", "must be a list of 4-8 panels")
        return errors
    for i, panel in enumerate(panels):
        p = "pattern_data.panels[%d]" % i
        if _check_keys(errors, p, panel, ("title", "caption"), ("sketch",)):
            _check_str(errors, p + ".title", panel.get("title"), 1, 24)
            _check_str(errors, p + ".caption", panel.get("caption"), 1, 80)
            if "sketch" in panel and panel.get("sketch") not in SKETCHES:
                _add(errors, p + ".sketch", "must be one of %s" % ", ".join(SKETCHES))
    return errors


def _validate_time_space_map(data):
    errors = []
    if not _check_keys(errors, "pattern_data", data, ("phases", "zones"), ("events", "links")):
        return errors
    phases = data.get("phases")
    phase_ids = set()
    phase_ranges = {}
    spans = []
    if not isinstance(phases, list) or not (2 <= len(phases) <= 8):
        _add(errors, "pattern_data.phases", "must be a list of 2-8 phases")
    else:
        for i, ph in enumerate(phases):
            p = "pattern_data.phases[%d]" % i
            if _check_keys(errors, p, ph, ("id", "label", "start", "end")):
                _check_str(errors, p + ".id", ph.get("id"), 1, 20)
                _check_str(errors, p + ".label", ph.get("label"), 1, 16)
                pid = ph.get("id")
                if isinstance(pid, str):
                    if pid in phase_ids:
                        _add(errors, p + ".id", "duplicate id '%s'" % pid)
                    phase_ids.add(pid)
                st, en = ph.get("start"), ph.get("end")
                if not _is_num(st) or not _is_num(en):
                    _add(errors, p, "start and end must be finite numbers")
                elif st < 0 or en > 999 or st >= en:
                    _add(errors, p, "requires 0 <= start < end <= 999")
                else:
                    spans.append((i, st, en))
                    if isinstance(pid, str):
                        phase_ranges[pid] = (st, en)
        spans.sort(key=lambda t: (t[1], t[2]))
        for k in range(1, len(spans)):
            prev_i, _ps, pe = spans[k - 1]
            cur_i, cs, _ce = spans[k]
            if cs < pe - 1e-9:
                _add(errors, "pattern_data.phases[%d]" % cur_i, "overlaps phases[%d] on the time axis" % prev_i)
    ids, _rects = _validate_zones(errors, data.get("zones"), min_count=1, max_count=8)
    events = data.get("events", [])
    if not isinstance(events, list) or len(events) > 16:
        _add(errors, "pattern_data.events", "must be a list of 0-16 events")
    else:
        valid_spans = [s for _i, s, e in spans]
        if spans:
            tmin = min(s for _i, s, _e in spans)
            tmax = max(e for _i, _s, e in spans)
        else:
            tmin = tmax = 0
        for i, ev in enumerate(events):
            p = "pattern_data.events[%d]" % i
            if _check_keys(errors, p, ev, ("at", "label"), ("phase",)):
                _check_str(errors, p + ".label", ev.get("label"), 1, 20)
                at = ev.get("at")
                if not _is_num(at) or not (tmin <= at <= tmax):
                    _add(errors, p + ".at", "must be a number within the phase time range [%s, %s]" % (tmin, tmax))
                if "phase" in ev:
                    ev_phase = ev.get("phase")
                    if not isinstance(ev_phase, str) or ev_phase not in phase_ids:
                        _add(errors, p + ".phase", "unknown phase '%s'" % (ev_phase,))
                    elif _is_num(at) and ev_phase in phase_ranges:
                        ps, pe = phase_ranges[ev_phase]
                        if not (ps <= at <= pe):
                            _add(errors, p + ".at", "must be within phase '%s' [%s, %s]" % (ev_phase, ps, pe))
    links = data.get("links", [])
    if not isinstance(links, list) or len(links) > 12:
        _add(errors, "pattern_data.links", "must be a list of 0-12 links")
    else:
        seen = set()
        for i, lk in enumerate(links):
            p = "pattern_data.links[%d]" % i
            if _check_keys(errors, p, lk, ("from", "to"), ("label",)):
                frm, to = lk.get("from"), lk.get("to")
                if "label" in lk:
                    _check_str(errors, p + ".label", lk.get("label"), 1, 16)
                for key, val in (("from", frm), ("to", to)):
                    if not isinstance(val, str) or val not in ids:
                        _add(errors, "%s.%s" % (p, key), "unknown zone '%s'" % (val,))
                if isinstance(frm, str) and isinstance(to, str) and frm == to:
                    _add(errors, p, "self-loop is not allowed")
                elif isinstance(frm, str) and isinstance(to, str) and (frm, to) in seen:
                    _add(errors, p, "duplicate link %s->%s" % (frm, to))
                elif isinstance(frm, str) and isinstance(to, str):
                    seen.add((frm, to))
    return errors


_VALIDATORS = {
    "flow-map": _validate_flow_map,
    "zone-map": _validate_zone_map,
    "system-diagram": _validate_system_diagram,
    "relationship-triangle": _validate_relationship_triangle,
    "matrix": _validate_matrix,
    "storyboard": _validate_storyboard,
    "time-space-map": _validate_time_space_map,
}


def validate_spec(spec):
    """Return a list of human-readable contract errors (empty list = valid)."""
    errors = validate_common(spec)
    if errors:
        return errors
    errors = _VALIDATORS[spec["pattern"]](spec["pattern_data"])
    if errors:
        return errors
    try:
        build_layout(spec)
    except SpecError as exc:
        return list(exc.errors)
    return []


# --------------------------------------------------------------- layout core

def _el_rect(x, y, w, h, fill="none", stroke="none", sw=1, rx=0):
    return {"kind": "rect", "x": x, "y": y, "w": w, "h": h, "rx": rx, "fill": fill, "stroke": stroke, "sw": sw}


def _el_text(x, y, lines, size, fill, weight="normal", anchor="start", lh=1.25):
    if isinstance(lines, str):
        lines = [lines]
    return {"kind": "text", "x": x, "y": y, "lines": list(lines), "size": size,
            "fill": fill, "weight": weight, "anchor": anchor, "lh": lh}


def _el_circle(cx, cy, r, fill="none", stroke="none", sw=1):
    return {"kind": "circle", "cx": cx, "cy": cy, "r": r, "fill": fill, "stroke": stroke, "sw": sw}


def _el_polygon(pts, fill="none", stroke="none", sw=1):
    return {"kind": "polygon", "pts": [list(p) for p in pts], "fill": fill, "stroke": stroke, "sw": sw}


def _el_path(d, stroke, sw=1.6, arrow=None, fill="none", dash=None):
    return {"kind": "path", "d": d, "stroke": stroke, "sw": sw, "arrow": arrow, "fill": fill, "dash": dash}


def text_bbox(el):
    lines = el["lines"]
    width = max((text_width(line, el["size"]) for line in lines), default=0.0)
    height = (len(lines) - 1) * el["size"] * el["lh"] + el["size"]
    top = el["y"] - el["size"] * 0.86
    if el["anchor"] == "middle":
        x0 = el["x"] - width / 2.0
    elif el["anchor"] == "end":
        x0 = el["x"] - width
    else:
        x0 = el["x"]
    return (x0, top, x0 + width, top + height)


def element_bbox(el):
    k = el["kind"]
    if k == "rect":
        return (el["x"], el["y"], el["x"] + el["w"], el["y"] + el["h"])
    if k == "text":
        return text_bbox(el)
    if k == "circle":
        return (el["cx"] - el["r"], el["cy"] - el["r"], el["cx"] + el["r"], el["cy"] + el["r"])
    if k == "polygon":
        xs = [p[0] for p in el["pts"]]
        ys = [p[1] for p in el["pts"]]
        return (min(xs), min(ys), max(xs), max(ys))
    if k == "path":
        return None
    return None


def _within(bbox, rect, tol=0.75):
    if bbox is None:
        return True
    x, y, w, h = rect
    return (
        bbox[0] >= x - tol
        and bbox[1] >= y - tol
        and bbox[2] <= x + w + tol
        and bbox[3] <= y + h + tol
    )


def _check_elements(errors, label, elements, rect):
    for i, el in enumerate(elements):
        bbox = element_bbox(el)
        if not _within(bbox, rect):
            if el["kind"] == "text":
                snippet = "".join(el["lines"])[:24]
                _add(errors, "%s[%d]" % (label, i), "text '%s' overflows its area" % snippet)
            else:
                _add(errors, "%s[%d]" % (label, i), "%s overflows its area" % el["kind"])
            return False
    return True


def _box_edge_point(box, target):
    """Point where the ray from box centre to target centre leaves the box."""
    bx, by, bw, bh = box
    cx, cy = bx + bw / 2.0, by + bh / 2.0
    tx, ty = target
    dx, dy = tx - cx, ty - cy
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    scale_x = (bw / 2.0) / abs(dx) if abs(dx) > 1e-9 else float("inf")
    scale_y = (bh / 2.0) / abs(dy) if abs(dy) > 1e-9 else float("inf")
    scale = min(scale_x, scale_y)
    return cx + dx * scale, cy + dy * scale


def _edge_between(box_a, box_b, stroke, arrow, sw=1.6, dash=None):
    acx, acy = box_a[0] + box_a[2] / 2.0, box_a[1] + box_a[3] / 2.0
    bcx, bcy = box_b[0] + box_b[2] / 2.0, box_b[1] + box_b[3] / 2.0
    p1 = _box_edge_point(box_a, (bcx, bcy))
    p2 = _box_edge_point(box_b, (acx, acy))
    d = "M %.1f %.1f L %.1f %.1f" % (p1[0], p1[1], p2[0], p2[1])
    return _el_path(d, stroke, sw=sw, arrow=arrow, dash=dash), ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)


def _edge_label(errors, label, elements, text, pos, palette, rect, size=10):
    if not text:
        return
    lines, fits = wrap_text(text, 120, size, 1)
    if not fits:
        _add(errors, label, "label '%s' is too long" % text)
        return
    el = _el_text(pos[0], pos[1] - 4, lines, size, palette["accent"], anchor="middle")
    if not _within(text_bbox(el), rect):
        _add(errors, label, "edge label '%s' overflows the page" % text)
        return
    elements.append(el)


# ------------------------------------------------------------- pattern: flow

def _layout_flow_map(spec, rect, palette, errors):
    mx, my, mw, mh = rect
    data = spec["pattern_data"]
    stages = data["stages"]
    nodes = data["nodes"]
    edges = data["edges"]
    elements = []
    ncols = len(stages)
    col_w = mw / float(ncols)
    box_w = col_w - 28
    if box_w < 84:
        _add(errors, "pattern_data.stages", "too many stages for the canvas width")
        return elements
    boxes = {}
    by_stage = {st["id"]: [] for st in stages}
    for nd in nodes:
        by_stage[nd["stage"]].append(nd)
    avail = mh - 34.0
    for si, st in enumerate(stages):
        col_cx = mx + si * col_w + col_w / 2.0
        elements.append(_el_text(col_cx, my + 18, [st["label"]], 13, palette["accent"], weight="bold", anchor="middle"))
        col_nodes = by_stage[st["id"]]
        if not col_nodes:
            continue
        slot = avail / float(len(col_nodes))
        desired_h = 64.0 if any(nd.get("note") for nd in col_nodes) else 48.0
        box_h = min(desired_h, slot - 12.0)
        if box_h < 36.0:
            _add(errors, "pattern_data.stages[%d]" % si, "too many nodes in stage '%s' to fit the canvas" % st["id"])
            return elements
        for ni, nd in enumerate(col_nodes):
            has_note = bool(nd.get("note"))
            bh = box_h if has_note else min(box_h, 48.0)
            y = my + 34.0 + ni * slot + (slot - bh) / 2.0
            x = mx + si * col_w + 14.0
            boxes[nd["id"]] = (x, y, box_w, bh)
            elements.append(_el_rect(x, y, box_w, bh, fill=palette["fills"][si % len(palette["fills"])], stroke=palette["line"], sw=1.2, rx=8))
            label_lines, fits = wrap_text(nd["label"], box_w - 14, 12.5, 2)
            if not fits:
                _add(errors, "pattern_data.nodes", "node label '%s' does not fit its box" % nd["label"])
                return elements
            ty = y + (bh / 2.0) + 4 if not has_note else y + 24
            elements.append(_el_text(x + box_w / 2.0, ty, label_lines, 12.5, palette["ink"], weight="bold", anchor="middle", lh=1.15))
            if has_note:
                note_lines, nfits = wrap_text(nd["note"], box_w - 14, 9.5, 1)
                if not nfits:
                    _add(errors, "pattern_data.nodes", "node note for '%s' does not fit its box" % nd["label"])
                    return elements
                elements.append(_el_text(x + box_w / 2.0, y + bh - 10, note_lines, 9.5, palette["muted"], anchor="middle"))
    for ei, ed in enumerate(edges):
        a, b = boxes[ed["from"]], boxes[ed["to"]]
        path_el, mid = _edge_between(a, b, palette["line"], "line")
        elements.append(path_el)
        _edge_label(errors, "pattern_data.edges[%d]" % ei, elements, ed.get("label"), (mid[0], mid[1] - 3), palette, rect)
    return elements


# ------------------------------------------------------------- pattern: zone

def _draw_zones(elements, errors, zones, map_rect, palette, label_prefix="pattern_data.zones"):
    mx, my, mw, mh = map_rect
    boxes = {}
    for i, z in enumerate(zones):
        x = mx + z["x"] * mw
        y = my + z["y"] * mh
        w = z["w"] * mw
        h = z["h"] * mh
        boxes[z["id"]] = (x, y, w, h)
        fill = z.get("fill") or palette["fills"][i % len(palette["fills"])]
        elements.append(_el_rect(x, y, w, h, fill=fill, stroke=palette["line"], sw=1.2, rx=10))
        lines, fits = wrap_text(z["label"], w - 18, 12.5, 2)
        if not fits:
            _add(errors, "%s[%d]" % (label_prefix, i), "label '%s' does not fit its zone" % z["label"])
        elements.append(_el_text(x + 10, y + 22, lines, 12.5, palette["ink"], weight="bold", lh=1.15))
    return boxes


def _layout_zone_map(spec, rect, palette, errors):
    mx, my, mw, mh = rect
    data = spec["pattern_data"]
    elements = []
    map_rect = (mx + 8, my + 8, mw - 16, mh - 16)
    boxes = _draw_zones(elements, errors, data["zones"], map_rect, palette)
    if errors:
        return elements
    for poi in data.get("pois", []):
        bx, by, bw, bh = boxes[poi["zone"]]
        text = "• " + poi["label"]
        lines, fits = wrap_text(text, bw - 20, 10, 1)
        if not fits:
            _add(errors, "pattern_data.pois", "poi '%s' does not fit zone '%s'" % (poi["label"], poi["zone"]))
            return elements
        # stack POIs below the zone label; caller validates total height via vertical fit check below
        elements.append(_el_text(bx + 10, by + 40, lines, 10, palette["muted"]))
    # verify POI text stays inside its zone and zones don't overflow their stack
    for i, el in enumerate(elements):
        if el["kind"] == "text" and el["lines"] and el["lines"][0].startswith("• "):
            bbox = text_bbox(el)
            inside = False
            for z in data["zones"]:
                bx, by, bw, bh = boxes[z["id"]]
                if bbox[0] >= bx and bbox[1] >= by and bbox[2] <= bx + bw and bbox[3] <= by + bh:
                    inside = True
                    break
            if not inside:
                _add(errors, "pattern_data.pois", "poi '%s' overflows its zone" % el["lines"][0][2:])
                return elements
    for ri, r in enumerate(data.get("routes", [])):
        path_el, mid = _edge_between(boxes[r["from"]], boxes[r["to"]], palette["accent"], "accent", sw=2.0)
        elements.append(path_el)
        _edge_label(errors, "pattern_data.routes[%d]" % ri, elements, r.get("label"), (mid[0], mid[1] - 3), palette, rect)
    return elements


# ----------------------------------------------------------- pattern: system

def _layout_system_diagram(spec, rect, palette, errors):
    mx, my, mw, mh = rect
    data = spec["pattern_data"]
    elements = []
    modules = data["modules"]
    hub_id = data.get("hub")
    cx, cy = mx + mw / 2.0, my + mh / 2.0
    rx, ry = mw * 0.34, mh * 0.32
    positions = {}
    others = [m for m in modules if m["id"] != hub_id]
    if hub_id:
        positions[hub_id] = (cx, cy)
    for i, mod in enumerate(others):
        angle = -math.pi / 2.0 + 2.0 * math.pi * i / max(1, len(others))
        positions[mod["id"]] = (cx + rx * math.cos(angle), cy + ry * math.sin(angle))
    boxes = {}
    for mod in modules:
        has_note = bool(mod.get("note"))
        bw = max(112.0, min(180.0, max(text_width(mod["label"], 12.5), text_width(mod.get("note", ""), 9.5)) + 26.0))
        bh = 52.0 if has_note else 40.0
        px, py = positions[mod["id"]]
        box = (px - bw / 2.0, py - bh / 2.0, bw, bh)
        if not _within((box[0], box[1], box[0] + box[2], box[1] + box[3]), rect):
            _add(errors, "pattern_data.modules", "module '%s' overflows the canvas" % mod["id"])
            return elements
        boxes[mod["id"]] = box
    ids = [m["id"] for m in modules]
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = boxes[ids[i]], boxes[ids[j]]
            if _rects_overlap(a, b):
                _add(errors, "pattern_data.modules", "module boxes '%s' and '%s' overlap; reduce modules or enlarge canvas" % (ids[i], ids[j]))
                return elements
    for i, mod in enumerate(modules):
        bx, by, bw, bh = boxes[mod["id"]]
        elements.append(_el_rect(bx, by, bw, bh, fill=palette["fills"][i % len(palette["fills"])], stroke=palette["line"], sw=1.2, rx=10))
        ty = by + bh / 2.0 + 4 if not mod.get("note") else by + 21
        elements.append(_el_text(bx + bw / 2.0, ty, [mod["label"]], 12.5, palette["ink"], weight="bold", anchor="middle"))
        if mod.get("note"):
            elements.append(_el_text(bx + bw / 2.0, by + bh - 9, [mod["note"]], 9.5, palette["muted"], anchor="middle"))
    for fi, fl in enumerate(data["flows"]):
        path_el, mid = _edge_between(boxes[fl["from"]], boxes[fl["to"]], palette["accent"], "accent", sw=1.8)
        elements.append(path_el)
        _edge_label(errors, "pattern_data.flows[%d]" % fi, elements, fl.get("label"), (mid[0], mid[1] - 3), palette, rect)
    return elements


# --------------------------------------------------------- pattern: triangle

def _layout_relationship_triangle(spec, rect, palette, errors):
    mx, my, mw, mh = rect
    data = spec["pattern_data"]
    elements = []
    tri_w = mw * 0.66
    tx, ty = mx, my
    v0 = (tx + tri_w / 2.0, ty + 74.0)
    v1 = (tx + 64.0, ty + mh - 64.0)
    v2 = (tx + tri_w - 64.0, ty + mh - 64.0)
    elements.append(_el_polygon([v0, v1, v2], fill=palette["fills"][0], stroke=palette["line"], sw=1.4))
    axes = data["axes"]
    verts = [v0, v1, v2]
    cent = ((v0[0] + v1[0] + v2[0]) / 3.0, (v0[1] + v1[1] + v2[1]) / 3.0)
    anchors = ["middle", "end", "start"]
    for i, (ax, vx) in enumerate(zip(axes, verts)):
        dx, dy = vx[0] - cent[0], vx[1] - cent[1]
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        if i == 0:
            lx, ly = vx[0], vx[1] - 44
            hx, hy = vx[0], vx[1] - 14
        elif i == 1:
            lx, ly = vx[0] - 18, vx[1] + 16
            hx, hy = vx[0] - 12, vx[1] - 6
        else:
            lx, ly = vx[0] + 18, vx[1] + 16
            hx, hy = vx[0] + 12, vx[1] - 6
        elements.append(_el_text(lx, ly, [ax["label"]], 12.5, palette["accent"], weight="bold", anchor=anchors[i]))
        elements.append(_el_text(hx, hy, ["高: " + ax["high"]], 10.5, palette["ink"], anchor=anchors[i]))
        low_x = vx[0] + (cent[0] - vx[0]) * 0.24
        low_y = vx[1] + (cent[1] - vx[1]) * 0.24
        elements.append(_el_text(low_x, low_y, ["低: " + ax["low"]], 10, palette["muted"], anchor="middle"))
    points = []
    for i, it in enumerate(data["items"]):
        s0, s1, s2 = it["scores"]
        total = float(s0 + s1 + s2)
        w0, w1, w2 = s0 / total, s1 / total, s2 / total
        px = w0 * v0[0] + w1 * v1[0] + w2 * v2[0]
        py = w0 * v0[1] + w1 * v1[1] + w2 * v2[1]
        for j, (qx, qy) in enumerate(points):
            if math.hypot(px - qx, py - qy) < 16:
                _add(errors, "pattern_data.items", "items '%s' and '%s' land too close; adjust scores" % (data["items"][j]["label"], it["label"]))
                return elements
        points.append((px, py))
        fill = palette["fills"][(i + 1) % len(palette["fills"])]
        elements.append(_el_circle(px, py, 6.5, fill=fill, stroke=palette["ink"], sw=1.2))
        lbl = _el_text(px + 10, py + 4, [it["label"]], 11, palette["ink"], weight="bold")
        if not _within(text_bbox(lbl), rect):
            _add(errors, "pattern_data.items", "item label '%s' overflows the canvas" % it["label"])
            return elements
        elements.append(lbl)
    list_x = mx + tri_w + 18
    list_w = mw - tri_w - 18
    if list_w < 120:
        _add(errors, "pattern_data.items", "canvas too narrow for the item list")
        return elements
    ly = my + 18
    for i, it in enumerate(data["items"]):
        fill = palette["fills"][(i + 1) % len(palette["fills"])]
        elements.append(_el_circle(list_x + 6, ly - 4, 5, fill=fill, stroke=palette["ink"], sw=1))
        text = "%s (%g/%g/%g)" % (it["label"], it["scores"][0], it["scores"][1], it["scores"][2])
        lines, fits = wrap_text(text, list_w - 20, 10.5, 2)
        if not fits:
            _add(errors, "pattern_data.items[%d]" % i, "item label '%s' is too long for the list" % it["label"])
            return elements
        el = _el_text(list_x + 18, ly, lines, 10.5, palette["ink"])
        if not _within(text_bbox(el), rect):
            _add(errors, "pattern_data.items", "item list overflows the canvas height")
            return elements
        elements.append(el)
        ly += 22 * len(lines) + 4
    return elements


# ----------------------------------------------------------- pattern: matrix

def _layout_matrix(spec, rect, palette, errors):
    mx, my, mw, mh = rect
    data = spec["pattern_data"]
    rows, cols = data["rows"], data["cols"]
    elements = []
    top = my + 8
    if "col_axis" in data:
        elements.append(_el_text(mx + 8, my + 16, [data["col_axis"]], 11, palette["accent"], weight="bold"))
        top = my + 28
    if "row_axis" in data:
        elements.append(_el_text(mx + 8, top + 14, [data["row_axis"]], 11, palette["accent"], weight="bold"))
    header_w = 116.0
    header_h = 46.0
    grid_x = mx + 8 + header_w
    grid_y = top + 8 + header_h
    grid_w = mw - 16 - header_w
    grid_h = my + mh - 8 - grid_y
    cw = grid_w / len(cols)
    ch = grid_h / len(rows)
    if cw < 48 or ch < 34:
        _add(errors, "pattern_data", "matrix is too dense for the canvas")
        return elements
    for ci, col in enumerate(cols):
        x = grid_x + ci * cw
        lines, fits = wrap_text(col, cw - 10, 11.5, 2)
        if not fits:
            _add(errors, "pattern_data.cols[%d]" % ci, "column label '%s' does not fit its cell" % col)
            return elements
        elements.append(_el_text(x + cw / 2.0, grid_y - header_h + 20, lines, 11.5, palette["ink"], weight="bold", anchor="middle", lh=1.15))
        elements.append(_el_rect(x, grid_y - header_h, cw, header_h, fill=palette["fills"][0], stroke=palette["line"], sw=1))
    for ri, row in enumerate(rows):
        y = grid_y + ri * ch
        lines, fits = wrap_text(row, header_w - 14, 11.5, 2)
        if not fits:
            _add(errors, "pattern_data.rows[%d]" % ri, "row label '%s' does not fit its cell" % row)
            return elements
        elements.append(_el_text(grid_x - 10, y + ch / 2.0 + 4, lines, 11.5, palette["ink"], weight="bold", anchor="end", lh=1.15))
        elements.append(_el_rect(mx + 8, y, header_w, ch, fill=palette["fills"][1 % len(palette["fills"])], stroke=palette["line"], sw=1))
    for ri in range(len(rows)):
        for ci in range(len(cols)):
            elements.append(_el_rect(grid_x + ci * cw, grid_y + ri * ch, cw, ch, fill="none", stroke=palette["line"], sw=1))
    for i, cell in enumerate(data.get("cells", [])):
        x = grid_x + cell["col"] * cw
        y = grid_y + cell["row"] * ch
        fill = cell.get("fill") or palette["fills"][(cell["row"] + cell["col"]) % len(palette["fills"])]
        elements.append(_el_rect(x + 2, y + 2, cw - 4, ch - 4, fill=fill, stroke="none", sw=0, rx=4))
        lines, fits = wrap_text(cell["text"], cw - 14, 10.5, 2)
        if not fits:
            _add(errors, "pattern_data.cells[%d]" % i, "cell text '%s' does not fit its cell" % cell["text"])
            return elements
        elements.append(_el_text(x + cw / 2.0, y + ch / 2.0 - (len(lines) - 1) * 6 + 4, lines, 10.5, palette["ink"], anchor="middle", lh=1.15))
    return elements


# -------------------------------------------------------- pattern: storyboard

def _sketch_elements(kind, x, y, w, h, palette):
    cx, cy = x + w / 2.0, y + h / 2.0
    stroke = palette["accent"]
    sw = 2.0
    out = []
    if kind == "loop":
        out.append(_el_circle(cx, cy, min(w, h) * 0.26, stroke=stroke, sw=sw))
        out.append(_el_path("M %.1f %.1f L %.1f %.1f" % (cx + 8, cy - 8, cx + 18, cy - 4), stroke, sw=sw, arrow="accent"))
    elif kind == "rise":
        out.append(_el_path("M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f" % (
            x + 10, y + h - 10, x + w * 0.35, cy, x + w * 0.6, cy + 6, x + w - 12, y + 12), stroke, sw=sw, arrow="accent"))
    elif kind == "branch":
        out.append(_el_path("M %.1f %.1f L %.1f %.1f" % (x + 12, cy, cx, cy), stroke, sw=sw))
        out.append(_el_path("M %.1f %.1f L %.1f %.1f" % (cx, cy, x + w - 14, y + 12), stroke, sw=sw, arrow="accent"))
        out.append(_el_path("M %.1f %.1f L %.1f %.1f" % (cx, cy, x + w - 14, y + h - 12), stroke, sw=sw, arrow="accent"))
    elif kind == "spark":
        pts = []
        for i in range(8):
            ang = -math.pi / 2.0 + i * math.pi / 4.0
            r = min(w, h) * (0.28 if i % 2 == 0 else 0.12)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        out.append(_el_polygon(pts, stroke=stroke, sw=sw))
    elif kind == "grid":
        for i in range(1, 3):
            out.append(_el_path("M %.1f %.1f L %.1f %.1f" % (x + w * i / 3.0, y + 8, x + w * i / 3.0, y + h - 8), stroke, sw=1.2, dash="4 4"))
            out.append(_el_path("M %.1f %.1f L %.1f %.1f" % (x + 8, y + h * i / 3.0, x + w - 8, y + h * i / 3.0), stroke, sw=1.2, dash="4 4"))
    elif kind == "clock":
        out.append(_el_circle(cx, cy, min(w, h) * 0.26, stroke=stroke, sw=sw))
        out.append(_el_path("M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f" % (cx, cy, cx, cy - h * 0.18, cx, cy, cx + w * 0.12, cy), stroke, sw=sw))
    elif kind == "box":
        out.append(_el_rect(cx - w * 0.22, cy - h * 0.2, w * 0.44, h * 0.4, stroke=stroke, sw=sw, rx=4))
    elif kind == "arrow":
        out.append(_el_path("M %.1f %.1f L %.1f %.1f" % (x + 12, cy, x + w - 14, cy), stroke, sw=sw, arrow="accent"))
    else:  # wave
        pts = []
        for i in range(25):
            t = i / 24.0
            px = x + 10 + t * (w - 20)
            py = cy + math.sin(t * math.pi * 3) * h * 0.18
            pts.append((px, py))
        d = "M " + " L ".join("%.1f %.1f" % p for p in pts)
        out.append(_el_path(d, stroke, sw=sw))
    return out


def _layout_storyboard(spec, rect, palette, errors):
    mx, my, mw, mh = rect
    panels = spec["pattern_data"]["panels"]
    elements = []
    n = len(panels)
    cols = 3 if n >= 5 else 2
    rows = int(math.ceil(n / float(cols)))
    gap = 14.0
    pw = (mw - gap * (cols - 1)) / cols
    ph = (mh - gap * (rows - 1)) / rows
    if pw < 150 or ph < 116:
        _add(errors, "pattern_data.panels", "too many panels for the canvas size")
        return elements
    for i, panel in enumerate(panels):
        col, row = i % cols, i // cols
        x = mx + col * (pw + gap)
        y = my + row * (ph + gap)
        elements.append(_el_rect(x, y, pw, ph, fill=palette["background"], stroke=palette["line"], sw=1.2, rx=8))
        num = _el_text(x + 10, y + 18, ["%02d" % (i + 1)], 11, palette["accent"], weight="bold")
        elements.append(num)
        title_lines, tfit = wrap_text(panel["title"], pw - 52, 12, 1)
        if not tfit:
            _add(errors, "pattern_data.panels[%d]" % i, "panel title '%s' does not fit" % panel["title"])
            return elements
        elements.append(_el_text(x + 36, y + 18, title_lines, 12, palette["ink"], weight="bold"))
        sx, sy = x + 10, y + 28
        sw, sh = pw - 20, ph - 28 - 38
        elements.append(_el_rect(sx, sy, sw, sh, fill=palette["fills"][i % len(palette["fills"])], stroke=palette["line"], sw=1, rx=6))
        elements.extend(_sketch_elements(panel.get("sketch", "wave"), sx, sy, sw, sh, palette))
        cap_lines, cfit = wrap_text(panel["caption"], pw - 20, 10.5, 2)
        if not cfit:
            _add(errors, "pattern_data.panels[%d]" % i, "panel caption does not fit" % ())
            return elements
        elements.append(_el_text(x + 10, y + ph - 22, cap_lines, 10.5, palette["ink"], lh=1.2))
    return elements


# ------------------------------------------------------ pattern: time+space

def _layout_time_space_map(spec, rect, palette, errors):
    mx, my, mw, mh = rect
    data = spec["pattern_data"]
    elements = []
    phases = data["phases"]
    tmin = min(p["start"] for p in phases)
    tmax = max(p["end"] for p in phases)
    span = float(tmax - tmin) or 1.0
    band_h = max(100.0, mh * 0.32)
    tx = mx + 28.0
    tw = mw - 56.0
    ty = my + 18.0
    th = 34.0
    for i, ph in enumerate(phases):
        px = tx + (ph["start"] - tmin) / span * tw
        pw = (ph["end"] - ph["start"]) / span * tw
        elements.append(_el_rect(px, ty, pw, th, fill=palette["fills"][i % len(palette["fills"])], stroke=palette["line"], sw=1.2, rx=5))
        lines, fits = wrap_text(ph["label"], pw - 8, 11, 1)
        if not fits:
            _add(errors, "pattern_data.phases[%d]" % i, "phase label '%s' does not fit its time span" % ph["label"])
            return elements
        elements.append(_el_text(px + pw / 2.0, ty + th / 2.0 + 4, lines, 11, palette["ink"], weight="bold", anchor="middle"))
    for i, ev in enumerate(data.get("events", [])):
        ex = tx + (ev["at"] - tmin) / span * tw
        elements.append(_el_circle(ex, ty + th + 6, 3.5, fill=palette["accent"]))
        lines, fits = wrap_text(ev["label"], 120, 10, 1)
        if not fits:
            _add(errors, "pattern_data.events[%d]" % i, "event label is too long" % ())
            return elements
        ly = ty + th + 24 + (i % 2) * 16
        el = _el_text(ex, ly, lines, 10, palette["ink"], anchor="middle")
        if not _within(text_bbox(el), rect):
            _add(errors, "pattern_data.events[%d]" % i, "event label overflows the canvas" % ())
            return elements
        elements.append(el)
    map_y = my + band_h
    map_h = mh - band_h
    if map_h < 150:
        _add(errors, "pattern_data.zones", "not enough height for the map area")
        return elements
    map_rect = (mx + 8, map_y + 8, mw - 16, map_h - 16)
    boxes = _draw_zones(elements, errors, data["zones"], map_rect, palette)
    if errors:
        return elements
    for li, lk in enumerate(data.get("links", [])):
        path_el, mid = _edge_between(boxes[lk["from"]], boxes[lk["to"]], palette["accent"], "accent", sw=1.8)
        elements.append(path_el)
        _edge_label(errors, "pattern_data.links[%d]" % li, elements, lk.get("label"), (mid[0], mid[1] - 3), palette, rect)
    return elements


_PATTERN_LAYOUTS = {
    "flow-map": _layout_flow_map,
    "zone-map": _layout_zone_map,
    "system-diagram": _layout_system_diagram,
    "relationship-triangle": _layout_relationship_triangle,
    "matrix": _layout_matrix,
    "storyboard": _layout_storyboard,
    "time-space-map": _layout_time_space_map,
}


# ------------------------------------------------------------ frame + build

def _legend_icon(elements, shape, cx, cy, palette, fill=None):
    color = fill or palette["accent"]
    if shape == "circle":
        elements.append(_el_circle(cx, cy, 5.5, fill=color))
    elif shape == "square":
        elements.append(_el_rect(cx - 5, cy - 5, 10, 10, fill=color))
    elif shape == "triangle":
        elements.append(_el_polygon([(cx, cy - 6), (cx - 6, cy + 5), (cx + 6, cy + 5)], fill=color))
    elif shape == "diamond":
        elements.append(_el_polygon([(cx, cy - 6), (cx + 6, cy), (cx, cy + 6), (cx - 6, cy)], fill=color))
    elif shape == "line":
        elements.append(_el_path("M %.1f %.1f L %.1f %.1f" % (cx - 6, cy, cx + 6, cy), color, sw=2))
    else:
        elements.append(_el_path("M %.1f %.1f L %.1f %.1f" % (cx - 6, cy, cx + 5, cy), color, sw=2, arrow="accent"))


def build_layout(spec):
    """Validate the spec and return page geometry + SVG element list."""
    errors = validate_common(spec)
    if errors:
        raise SpecError(errors)
    errors = _VALIDATORS[spec["pattern"]](spec["pattern_data"])
    if errors:
        raise SpecError(errors)
    W, H = spec["canvas"]["width"], spec["canvas"]["height"]
    m = spec["canvas"]["margin"]
    palette = spec["palette"]
    page = []
    main_errors = []

    header_h = 86.0
    footer_h = 108.0
    gap = 20.0
    sidebar_w = max(210.0, min(320.0, W * 0.21))
    main_x = m + sidebar_w + gap
    main_y = m + header_h + gap
    main_w = W - m - main_x
    main_h = H - m - footer_h - gap - main_y
    if main_w < 400 or main_h < 280:
        raise SpecError(["canvas: too small for the one-page frame (need main area >= 400x280 px)"])

    # header
    page.append(_el_rect(0, 0, W, H, fill=palette["background"]))
    title_w = W - 2 * m - 230
    title_lines, tfit = wrap_text(spec["title"], title_w, 28, 1)
    if not tfit:
        raise SpecError(["title: too wide for the header; shorten it or move detail to subtitle"])
    page.append(_el_text(m, m + 32, title_lines, 28, palette["ink"], weight="bold"))
    if spec["subtitle"]:
        sub_lines, sfit = wrap_text(spec["subtitle"], W - 2 * m, 14, 1)
        if not sfit:
            raise SpecError(["subtitle: too wide for the header"])
        page.append(_el_text(m, m + 58, sub_lines, 14, palette["muted"]))
    meta_line = "v%s · %s" % (spec["meta"]["version"], spec["meta"]["date"])
    page.append(_el_text(W - m, m + 22, [meta_line], 12, palette["muted"], anchor="end"))
    credit = spec["meta"].get("author") or spec["meta"].get("source") or ""
    if credit:
        clines, cfit = wrap_text(credit, 220, 11, 1)
        if not cfit:
            raise SpecError(["meta: author/source is too wide for the header"])
        page.append(_el_text(W - m, m + 42, clines, 11, palette["muted"], anchor="end"))
    page.append(_el_path("M %.1f %.1f L %.1f %.1f" % (m, m + header_h - 10, W - m, m + header_h - 10), palette["line"], sw=1))

    # sidebar
    sx = m
    page.append(_el_text(sx, main_y + 14, [spec["sidebar"]["heading"]], 14, palette["accent"], weight="bold"))
    legend = spec["legend"]
    legend_h = (22 + len(legend) * 22 + 12) if legend else 0.0
    legend_y = main_y + main_h - legend_h
    by = main_y + 42.0
    for i, bullet in enumerate(spec["sidebar"]["bullets"]):
        lines, fits = wrap_text(bullet, sidebar_w - 16, 12, 2)
        if not fits:
            raise SpecError(["sidebar.bullets[%d]: bullet does not fit the sidebar width" % i])
        page.append(_el_circle(sx + 4, by - 4, 2.5, fill=palette["accent"]))
        page.append(_el_text(sx + 14, by, lines, 12, palette["ink"], lh=1.2))
        by += 22 * len(lines) + 6
    if by > legend_y - 10:
        raise SpecError(["sidebar.bullets: bullets overflow the sidebar; shorten bullets or reduce count"])
    if legend:
        page.append(_el_path("M %.1f %.1f L %.1f %.1f" % (sx, legend_y, sx + sidebar_w, legend_y), palette["line"], sw=0.8))
        page.append(_el_text(sx, legend_y + 16, ["Legend"], 11, palette["muted"], weight="bold"))
        ly = legend_y + 36
        for i, item in enumerate(legend):
            _legend_icon(page, item["shape"], sx + 8, ly - 4, palette, item.get("fill"))
            lines, fits = wrap_text(item["label"], sidebar_w - 30, 11, 1)
            if not fits:
                raise SpecError(["legend[%d].label: does not fit the sidebar" % i])
            page.append(_el_text(sx + 24, ly, lines, 11, palette["ink"]))
            ly += 22

    # footer
    fy = H - m - footer_h
    page.append(_el_path("M %.1f %.1f L %.1f %.1f" % (m, fy - 8, W - m, fy - 8), palette["line"], sw=1))
    left_w = (W - 2 * m) * 0.58
    right_x = m + left_w + 18
    right_w = W - m - right_x
    desc_lines, dfit = wrap_text(spec["description"], left_w, 12, 3)
    if not dfit:
        raise SpecError(["description: does not fit the footer (max 3 lines at 12px)"])
    page.append(_el_text(m, fy + 14, desc_lines, 12, palette["ink"], lh=1.3))
    if spec["notes"]:
        page.append(_el_text(right_x, fy + 14, ["Notes"], 11, palette["accent"], weight="bold"))
        ny = fy + 34
        for i, note in enumerate(spec["notes"]):
            lines, nfit = wrap_text("• " + note, right_w, 10.5, 2)
            if not nfit:
                raise SpecError(["notes[%d]: note does not fit the footer" % i])
            el = _el_text(right_x, ny, lines, 10.5, palette["muted"], lh=1.2)
            if not _within(text_bbox(el), (m, fy, W - 2 * m, footer_h)):
                raise SpecError(["notes: notes overflow the footer"])
            page.append(el)
            ny += 16 * len(lines) + 3

    # main pattern
    main_rect = (main_x, main_y, main_w, main_h)
    elements = _PATTERN_LAYOUTS[spec["pattern"]](spec, main_rect, palette, main_errors)
    _check_elements(main_errors, "pattern_data", elements, main_rect)
    if main_errors:
        raise SpecError(main_errors)

    return {
        "width": W,
        "height": H,
        "page": page,
        "main": elements,
        "main_rect": main_rect,
        "frame": {"header_h": header_h, "footer_h": footer_h, "sidebar_w": sidebar_w},
    }


# ----------------------------------------------------------------- renderer

def _fmt(value):
    if isinstance(value, float):
        s = "%.2f" % value
        s = s.rstrip("0").rstrip(".")
        return s if s not in ("", "-0") else "0"
    return str(value)


def _esc(text):
    return _html.escape(str(text), quote=True)


def _render_element(el, palette):
    k = el["kind"]
    if k == "rect":
        stroke = el["stroke"]
        sw = el["sw"]
        attrs = 'x="%s" y="%s" width="%s" height="%s" fill="%s"' % (
            _fmt(el["x"]), _fmt(el["y"]), _fmt(el["w"]), _fmt(el["h"]), el["fill"])
        if el.get("rx"):
            attrs += ' rx="%s"' % _fmt(el["rx"])
        if stroke and stroke != "none" and sw > 0:
            attrs += ' stroke="%s" stroke-width="%s"' % (stroke, _fmt(sw))
        return "<rect %s/>" % attrs
    if k == "circle":
        attrs = 'cx="%s" cy="%s" r="%s" fill="%s"' % (
            _fmt(el["cx"]), _fmt(el["cy"]), _fmt(el["r"]), el["fill"])
        if el["stroke"] and el["stroke"] != "none":
            attrs += ' stroke="%s" stroke-width="%s"' % (el["stroke"], _fmt(el["sw"]))
        return "<circle %s/>" % attrs
    if k == "polygon":
        pts = " ".join("%s,%s" % (_fmt(x), _fmt(y)) for x, y in el["pts"])
        attrs = 'points="%s" fill="%s"' % (pts, el["fill"])
        if el["stroke"] and el["stroke"] != "none":
            attrs += ' stroke="%s" stroke-width="%s" stroke-linejoin="round"' % (el["stroke"], _fmt(el["sw"]))
        return "<polygon %s/>" % attrs
    if k == "path":
        attrs = 'd="%s" fill="%s" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"' % (
            _esc(el["d"]), el["fill"], el["stroke"], _fmt(el["sw"]))
        if el.get("dash"):
            attrs += ' stroke-dasharray="%s"' % _esc(el["dash"])
        if el.get("arrow"):
            attrs += ' marker-end="url(#arrow-%s)"' % el["arrow"]
        return "<path %s/>" % attrs
    if k == "text":
        lines = el["lines"]
        anchor = el["anchor"]
        weight = "700" if el["weight"] == "bold" else "400"
        parts = ['<text x="%s" y="%s" font-family="%s" font-size="%s" font-weight="%s" fill="%s" text-anchor="%s">' % (
            _fmt(el["x"]), _fmt(el["y"]), FONT_FAMILY, _fmt(el["size"]), weight, el["fill"], anchor)]
        for i, line in enumerate(lines):
            dy = "0" if i == 0 else _fmt(el["size"] * el["lh"])
            parts.append('<tspan x="%s" dy="%s">%s</tspan>' % (_fmt(el["x"]), dy, _esc(line)))
        parts.append("</text>")
        return "".join(parts)
    raise SpecError("unknown element kind %r" % (k,))


def render_svg(spec, layout=None):
    layout = layout or build_layout(spec)
    W, H = layout["width"], layout["height"]
    bg = spec["palette"]["background"]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">'
        % (W, H, W, H, _esc(spec["title"])),
        "<defs>",
        '<marker id="arrow-line" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="%s"/></marker>' % spec["palette"]["line"],
        '<marker id="arrow-accent" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="%s"/></marker>' % spec["palette"]["accent"],
        "</defs>",
        '<rect x="0" y="0" width="%d" height="%d" fill="%s"/>' % (W, H, bg),
    ]
    for el in layout["page"]:
        out.append(_render_element(el, spec["palette"]))
    for el in layout["main"]:
        out.append(_render_element(el, spec["palette"]))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def render_html(spec, svg, layout=None):
    title = _esc(spec["title"])
    css = (
        "html,body{margin:0;padding:0;background:#e9e9e9;}\n"
        ".page{width:100%;max-width:1600px;margin:0 auto;background:__BG__;}\n"
        ".page svg{display:block;width:100%;height:auto;}\n"
        "@page{size:landscape;margin:0;}\n"
        "@media print{body{background:#fff;}.page{max-width:none;margin:0;width:100%;}}\n"
    ).replace("__BG__", spec["palette"]["background"])
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>" + title + "</title>\n<style>\n" + css + "</style>\n</head>\n<body>\n"
        "<div class=\"page\">\n" + svg + "</div>\n</body>\n</html>\n"
    )


def write_text_atomic(path, text):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=target.suffix, dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_outputs_atomic(pairs):
    """Write several (path, text) outputs together: all succeed or previous files are restored."""
    staged = []
    try:
        for path, text in pairs:
            target = Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=target.suffix, dir=str(target.parent))
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            staged.append((target, tmp))
        backups = []
        replaced = []
        try:
            for target, tmp in staged:
                backup = target.read_bytes() if target.is_file() else None
                backups.append((target, backup))
                os.replace(tmp, target)
                replaced.append(target)
        except BaseException:
            for target, backup in backups:
                if target in replaced:
                    try:
                        if backup is None:
                            if target.exists():
                                target.unlink()
                        else:
                            target.write_bytes(backup)
                    except OSError:
                        pass
            raise
    finally:
        for _target, tmp in staged:
            try:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            except OSError:
                pass
