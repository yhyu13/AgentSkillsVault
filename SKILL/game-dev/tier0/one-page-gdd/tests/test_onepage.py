#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for the one-page-gdd skill (stdlib unittest, no network)."""
import copy
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import onepage  # noqa: E402
from onepage import (  # noqa: E402
    SpecError,
    build_layout,
    contrast_ratio,
    load_spec,
    render_html,
    render_svg,
    text_width,
    validate_spec,
    wrap_text,
)

PALETTE = {
    "ink": "#1B1F24",
    "muted": "#5B6470",
    "accent": "#B23A26",
    "line": "#3C4652",
    "background": "#FFFFFF",
    "fills": ["#EAF2F7", "#F7EBDD", "#E7F1E4", "#F3E8F0", "#F1F1E6", "#E3EDF2"],
}


def base_spec(pattern, data):
    return {
        "schema_version": 1,
        "meta": {"title": "测试页", "version": "1.0", "date": "2026-12-18"},
        "canvas": {"width": 1600, "height": 900, "margin": 44},
        "palette": copy.deepcopy(PALETTE),
        "title": "一页纸示例",
        "subtitle": "副标题",
        "sidebar": {"heading": "支柱", "bullets": ["要点一", "要点二"]},
        "description": "描述文字。",
        "notes": ["备注一"],
        "legend": [{"label": "节点", "shape": "square"}],
        "pattern": pattern,
        "pattern_data": data,
    }


def flow_data():
    return {
        "stages": [{"id": "s1", "label": "开始"}, {"id": "s2", "label": "结束"}],
        "nodes": [
            {"id": "n1", "stage": "s1", "label": "接单", "note": "说明"},
            {"id": "n2", "stage": "s2", "label": "送达"},
        ],
        "edges": [{"from": "n1", "to": "n2"}],
        "start": "n1",
        "goal": "n2",
    }


def zone_data():
    return {
        "zones": [
            {"id": "z1", "label": "营地", "x": 0.05, "y": 0.1, "w": 0.35, "h": 0.4},
            {"id": "z2", "label": "港口", "x": 0.5, "y": 0.1, "w": 0.35, "h": 0.4},
        ],
        "routes": [{"from": "z1", "to": "z2", "label": "补给"}],
        "pois": [{"zone": "z1", "label": "存档点"}],
    }


def system_data():
    return {
        "modules": [
            {"id": "m1", "label": "顾客", "note": "客流"},
            {"id": "m2", "label": "收入", "note": "现金"},
        ],
        "flows": [{"from": "m1", "to": "m2", "label": "付费"}],
        "hub": "m2",
    }


def triangle_data():
    return {
        "axes": [
            {"label": "攻", "low": "低", "high": "高"},
            {"label": "防", "low": "低", "high": "高"},
            {"label": "速", "low": "低", "high": "高"},
        ],
        "items": [{"id": "i1", "label": "重甲兵", "scores": [3, 6, 2]}],
    }


def matrix_data():
    return {
        "rows": ["阵营甲", "阵营乙"],
        "cols": ["战士", "法师"],
        "row_axis": "阵营",
        "col_axis": "职业",
        "cells": [{"row": 0, "col": 0, "text": "正面推进"}],
    }


def storyboard_data():
    return {
        "panels": [
            {"title": "一", "caption": "第一格", "sketch": "wave"},
            {"title": "二", "caption": "第二格", "sketch": "loop"},
            {"title": "三", "caption": "第三格", "sketch": "rise"},
            {"title": "四", "caption": "第四格", "sketch": "branch"},
        ]
    }


def timespace_data():
    return {
        "phases": [
            {"id": "p1", "label": "启航", "start": 0, "end": 2},
            {"id": "p2", "label": "探索", "start": 2, "end": 5},
        ],
        "events": [{"at": 1, "label": "获得船", "phase": "p1"}],
        "zones": [
            {"id": "z1", "label": "母港", "x": 0.05, "y": 0.1, "w": 0.35, "h": 0.4},
            {"id": "z2", "label": "灯塔", "x": 0.5, "y": 0.1, "w": 0.35, "h": 0.4},
        ],
        "links": [{"from": "z1", "to": "z2", "label": "航线"}],
    }


MAKERS = {
    "flow-map": flow_data,
    "zone-map": zone_data,
    "system-diagram": system_data,
    "relationship-triangle": triangle_data,
    "matrix": matrix_data,
    "storyboard": storyboard_data,
    "time-space-map": timespace_data,
}


def valid(pattern):
    return base_spec(pattern, MAKERS[pattern]())


class TestCommonContract(unittest.TestCase):
    def test_all_minimal_specs_valid(self):
        for pattern in MAKERS:
            with self.subTest(pattern=pattern):
                errors = validate_spec(valid(pattern))
                self.assertEqual(errors, [], errors)

    def test_non_object_spec(self):
        self.assertTrue(validate_spec([]))
        self.assertTrue(validate_spec(None))

    def test_missing_and_unknown_top_keys(self):
        spec = valid("flow-map")
        del spec["title"]
        self.assertTrue(any("title" in e for e in validate_spec(spec)))
        spec = valid("flow-map")
        spec["typo"] = 1
        self.assertTrue(any("typo" in e for e in validate_spec(spec)))

    def test_schema_version_bool_rejected(self):
        spec = valid("flow-map")
        spec["schema_version"] = True
        self.assertTrue(validate_spec(spec))

    def test_bad_date(self):
        for bad in ("2026-02-30", "2026/12/18", "20261218", 20261218):
            spec = valid("flow-map")
            spec["meta"]["date"] = bad
            self.assertTrue(validate_spec(spec), bad)

    def test_bad_colors(self):
        for bad in ("#fff", "#GGGGGG", "red", 123, None):
            spec = valid("flow-map")
            spec["palette"]["ink"] = bad
            self.assertTrue(validate_spec(spec), bad)

    def test_contrast_gate(self):
        spec = valid("flow-map")
        spec["palette"]["ink"] = "#EEEEEE"
        errors = validate_spec(spec)
        self.assertTrue(any("contrast" in e for e in errors), errors)

    def test_palette_fills_bounds(self):
        spec = valid("flow-map")
        spec["palette"]["fills"] = ["#FFFFFF"]
        self.assertTrue(validate_spec(spec))
        spec["palette"]["fills"] = ["#FFFFFF"] * 9
        self.assertTrue(validate_spec(spec))

    def test_canvas_portrait_rejected(self):
        spec = valid("flow-map")
        spec["canvas"]["width"], spec["canvas"]["height"] = 900, 1600
        self.assertTrue(validate_spec(spec))

    def test_canvas_too_small_for_frame(self):
        spec = valid("flow-map")
        spec["canvas"]["width"] = 800
        spec["canvas"]["height"] = 600
        errors = validate_spec(spec)
        self.assertTrue(errors, "small canvas should fail frame check")

    def test_notes_limit_matches_footer_capacity(self):
        spec = valid("flow-map")
        spec["notes"] = ["n%d" % i for i in range(4)]
        self.assertEqual(validate_spec(spec), [])
        spec["notes"].append("n5")
        errors = validate_spec(spec)
        self.assertTrue(any("notes" in e for e in errors), errors)

    def test_sidebar_bullets_bounds(self):
        spec = valid("flow-map")
        spec["sidebar"]["bullets"] = ["only one"]
        self.assertTrue(validate_spec(spec))
        spec["sidebar"]["bullets"] = ["x"] * 9
        self.assertTrue(validate_spec(spec))

    def test_title_and_subtitle_limits(self):
        spec = valid("flow-map")
        spec["title"] = "长" * 91
        self.assertTrue(validate_spec(spec))
        spec = valid("flow-map")
        spec["subtitle"] = "长" * 161
        self.assertTrue(validate_spec(spec))

    def test_control_chars_rejected(self):
        spec = valid("flow-map")
        spec["description"] = "bad\x00text"
        self.assertTrue(validate_spec(spec))

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dup.json"
            p.write_text('{"schema_version": 0, "schema_version": 1}', encoding="utf-8")
            with self.assertRaises(SpecError) as ctx:
                load_spec(p)
            self.assertIn("duplicate", str(ctx.exception).lower())

    def test_lone_surrogate_rejected(self):
        spec = valid("flow-map")
        spec["title"] = "bad\ud800title"
        errors = validate_spec(spec)
        self.assertTrue(errors)
        spec = valid("flow-map")
        spec["pattern_data"]["nodes"][0]["label"] = "bad\udffflabel"
        self.assertTrue(validate_spec(spec))

    def test_xml_illegal_char_rejected(self):
        for bad in ("\ufffe", "\uffff", "\x00", "\x0b"):
            spec = valid("flow-map")
            spec["title"] = "bad" + bad + "title"
            self.assertTrue(validate_spec(spec), repr(bad))
        spec = valid("flow-map")
        spec["description"] = "tab\nnewline ok"
        self.assertEqual(validate_spec(spec), [])

    def test_surrogate_key_rejected_without_crash(self):
        spec = valid("flow-map")
        spec["bad\ud800key"] = 1
        errors = validate_spec(spec)
        self.assertTrue(errors)
        json.dumps({"ok": False, "errors": errors}, ensure_ascii=True)

    def test_unknown_pattern(self):
        spec = valid("flow-map")
        spec["pattern"] = "gantt"
        self.assertTrue(validate_spec(spec))

    def test_legend_shape(self):
        spec = valid("flow-map")
        spec["legend"][0]["shape"] = "star"
        self.assertTrue(validate_spec(spec))

    def test_unknown_pattern_data_key(self):
        spec = valid("flow-map")
        spec["pattern_data"]["oops"] = 1
        self.assertTrue(any("oops" in e for e in validate_spec(spec)))


class TestFlowMap(unittest.TestCase):
    def test_duplicate_node_id(self):
        spec = valid("flow-map")
        spec["pattern_data"]["nodes"][1]["id"] = "n1"
        self.assertTrue(validate_spec(spec))

    def test_unknown_stage(self):
        spec = valid("flow-map")
        spec["pattern_data"]["nodes"][0]["stage"] = "s9"
        self.assertTrue(validate_spec(spec))

    def test_self_loop_and_duplicate_edge(self):
        spec = valid("flow-map")
        spec["pattern_data"]["edges"].append({"from": "n1", "to": "n1"})
        self.assertTrue(any("self-loop" in e for e in validate_spec(spec)))
        spec = valid("flow-map")
        spec["pattern_data"]["edges"].append({"from": "n1", "to": "n2"})
        self.assertTrue(any("duplicate edge" in e for e in validate_spec(spec)))

    def test_cycle_rejected_unless_allowed(self):
        spec = valid("flow-map")
        spec["pattern_data"]["edges"].append({"from": "n2", "to": "n1"})
        self.assertTrue(any("cycle" in e for e in validate_spec(spec)))
        spec["pattern_data"]["allow_cycles"] = True
        self.assertEqual(validate_spec(spec), [])

    def test_unreachable_node(self):
        spec = valid("flow-map")
        spec["pattern_data"]["nodes"].append({"id": "n3", "stage": "s2", "label": "孤岛"})
        errors = validate_spec(spec)
        self.assertTrue(any("unreachable" in e for e in errors), errors)

    def test_missing_start_goal(self):
        spec = valid("flow-map")
        spec["pattern_data"]["start"] = "nope"
        self.assertTrue(validate_spec(spec))
        spec = valid("flow-map")
        spec["pattern_data"]["goal"] = "nope"
        self.assertTrue(validate_spec(spec))

    def test_too_many_nodes_overflow(self):
        spec = valid("flow-map")
        data = spec["pattern_data"]
        data["stages"] = [{"id": "s1", "label": "开始"}, {"id": "s2", "label": "结束"}]
        data["nodes"] = [{"id": "n0", "stage": "s1", "label": "起点"}]
        data["edges"] = []
        for i in range(1, 24):
            data["nodes"].append({"id": "n%d" % i, "stage": "s1", "label": "节点%d" % i})
            data["edges"].append({"from": "n0", "to": "n%d" % i})
        data["start"] = "n0"
        data.pop("goal")
        errors = validate_spec(spec)
        self.assertTrue(any("too many nodes" in e for e in errors), errors)


class TestZoneMap(unittest.TestCase):
    def test_overlap(self):
        spec = valid("zone-map")
        spec["pattern_data"]["zones"][1].update({"x": 0.2, "y": 0.2})
        self.assertTrue(any("overlaps" in e for e in validate_spec(spec)))

    def test_out_of_bounds(self):
        spec = valid("zone-map")
        spec["pattern_data"]["zones"][0]["x"] = 0.8
        self.assertTrue(validate_spec(spec))

    def test_unknown_endpoint_and_self_loop(self):
        spec = valid("zone-map")
        spec["pattern_data"]["routes"].append({"from": "z1", "to": "z9"})
        self.assertTrue(validate_spec(spec))
        spec = valid("zone-map")
        spec["pattern_data"]["routes"].append({"from": "z1", "to": "z1"})
        self.assertTrue(validate_spec(spec))

    def test_poi_unknown_zone(self):
        spec = valid("zone-map")
        spec["pattern_data"]["pois"].append({"zone": "zz", "label": "x"})
        self.assertTrue(validate_spec(spec))

    def test_zone_label_overflow(self):
        spec = valid("zone-map")
        spec["pattern_data"]["zones"][0]["label"] = "很长的区域名字" * 3
        self.assertTrue(validate_spec(spec))

    def test_bool_coordinate_rejected(self):
        spec = valid("zone-map")
        spec["pattern_data"]["zones"][0]["x"] = True
        self.assertTrue(validate_spec(spec))


class TestSystemDiagram(unittest.TestCase):
    def test_self_loop_and_duplicate_flow(self):
        spec = valid("system-diagram")
        spec["pattern_data"]["flows"].append({"from": "m1", "to": "m1"})
        self.assertTrue(validate_spec(spec))
        spec = valid("system-diagram")
        spec["pattern_data"]["flows"].append({"from": "m1", "to": "m2"})
        self.assertTrue(validate_spec(spec))

    def test_unknown_module(self):
        spec = valid("system-diagram")
        spec["pattern_data"]["flows"].append({"from": "m1", "to": "mx"})
        self.assertTrue(validate_spec(spec))

    def test_hub_unknown(self):
        spec = valid("system-diagram")
        spec["pattern_data"]["hub"] = "mx"
        self.assertTrue(validate_spec(spec))

    def test_too_many_modules_overlap(self):
        spec = valid("system-diagram")
        spec["canvas"]["width"], spec["canvas"]["height"] = 1000, 650
        data = spec["pattern_data"]
        data["modules"] = [{"id": "m%d" % i, "label": "模块模块模块%d" % i} for i in range(12)]
        data["flows"] = [{"from": "m0", "to": "m%d" % i} for i in range(1, 12)]
        errors = validate_spec(spec)
        self.assertTrue(errors)


class TestTriangle(unittest.TestCase):
    def test_wrong_axis_count(self):
        spec = valid("relationship-triangle")
        spec["pattern_data"]["axes"].pop()
        self.assertTrue(validate_spec(spec))

    def test_huge_int_score_rejected_without_overflow(self):
        spec = valid("relationship-triangle")
        spec["pattern_data"]["items"][0]["scores"][0] = 10 ** 400
        errors = validate_spec(spec)
        self.assertTrue(errors)
        self.assertTrue(any("scores[0]" in e for e in errors))

    def test_score_bounds_and_types(self):
        for bad in (-1, 11, float("nan"), float("inf"), True, "5"):
            spec = valid("relationship-triangle")
            spec["pattern_data"]["items"][0]["scores"][0] = bad
            self.assertTrue(validate_spec(spec), repr(bad))

    def test_zero_sum_scores(self):
        spec = valid("relationship-triangle")
        spec["pattern_data"]["items"][0]["scores"] = [0, 0, 0]
        self.assertTrue(validate_spec(spec))

    def test_duplicate_item_id(self):
        spec = valid("relationship-triangle")
        spec["pattern_data"]["items"].append({"id": "i1", "label": "另一个", "scores": [1, 1, 1]})
        self.assertTrue(validate_spec(spec))

    def test_points_too_close(self):
        spec = valid("relationship-triangle")
        spec["pattern_data"]["items"].append({"id": "i2", "label": "同点", "scores": [3, 6, 2]})
        self.assertTrue(any("too close" in e for e in validate_spec(spec)))


class TestMatrix(unittest.TestCase):
    def test_duplicate_row_label(self):
        spec = valid("matrix")
        spec["pattern_data"]["rows"][1] = spec["pattern_data"]["rows"][0]
        self.assertTrue(validate_spec(spec))

    def test_cell_index_types_and_range(self):
        for bad in (-1, 2, True, 1.0, "0"):
            spec = valid("matrix")
            spec["pattern_data"]["cells"][0]["row"] = bad
            self.assertTrue(validate_spec(spec), repr(bad))

    def test_duplicate_cell(self):
        spec = valid("matrix")
        spec["pattern_data"]["cells"].append({"row": 0, "col": 0, "text": "重复"})
        self.assertTrue(validate_spec(spec))

    def test_cell_text_overflow(self):
        spec = valid("matrix")
        spec["pattern_data"]["cells"][0]["text"] = "很长的格子文字" * 5
        self.assertTrue(validate_spec(spec))


class TestStoryboard(unittest.TestCase):
    def test_panel_count(self):
        spec = valid("storyboard")
        spec["pattern_data"]["panels"] = spec["pattern_data"]["panels"][:3]
        self.assertTrue(validate_spec(spec))
        spec = valid("storyboard")
        spec["pattern_data"]["panels"] = spec["pattern_data"]["panels"] * 3
        self.assertTrue(validate_spec(spec))

    def test_unknown_sketch(self):
        spec = valid("storyboard")
        spec["pattern_data"]["panels"][0]["sketch"] = "banana"
        self.assertTrue(validate_spec(spec))

    def test_caption_overflow(self):
        spec = valid("storyboard")
        spec["pattern_data"]["panels"][0]["caption"] = "很长的说明文字" * 12
        self.assertTrue(validate_spec(spec))


class TestTimeSpace(unittest.TestCase):
    def test_overlapping_phases(self):
        spec = valid("time-space-map")
        spec["pattern_data"]["phases"][1]["start"] = 1
        self.assertTrue(any("overlaps" in e for e in validate_spec(spec)))

    def test_event_outside_referenced_phase(self):
        spec = valid("time-space-map")
        spec["pattern_data"]["events"][0].update({"phase": "p1", "at": 4})
        errors = validate_spec(spec)
        self.assertTrue(any("within phase" in e for e in errors), errors)

    def test_event_out_of_range(self):
        spec = valid("time-space-map")
        spec["pattern_data"]["events"][0]["at"] = 99
        self.assertTrue(validate_spec(spec))

    def test_unknown_phase_and_zone(self):
        spec = valid("time-space-map")
        spec["pattern_data"]["events"][0]["phase"] = "p9"
        self.assertTrue(validate_spec(spec))
        spec = valid("time-space-map")
        spec["pattern_data"]["links"].append({"from": "z1", "to": "zz"})
        self.assertTrue(validate_spec(spec))

    def test_zone_overlap(self):
        spec = valid("time-space-map")
        spec["pattern_data"]["zones"][1].update({"x": 0.1, "y": 0.1})
        self.assertTrue(validate_spec(spec))


class TestRenderAndMetrics(unittest.TestCase):
    def test_contrast_math(self):
        self.assertAlmostEqual(contrast_ratio("#000000", "#FFFFFF"), 21.0, places=2)
        self.assertAlmostEqual(contrast_ratio("#123456", "#123456"), 1.0, places=4)

    def test_text_width_and_wrap(self):
        self.assertAlmostEqual(text_width("中", 10), 10.0)
        self.assertAlmostEqual(text_width("ab", 10), 11.2)
        lines, fits = wrap_text("一二三四五六七", 30, 10, 2)
        self.assertFalse(fits)
        lines, fits = wrap_text("一二三", 30, 10, 2)
        self.assertTrue(fits)
        self.assertEqual(lines, ["一二三"])

    def test_render_all_examples_and_determinism(self):
        for path in sorted((ROOT / "examples").glob("*.json")):
            with self.subTest(example=path.name):
                spec = load_spec(path)
                self.assertEqual(validate_spec(spec), [])
                layout = build_layout(spec)
                svg1 = render_svg(spec, layout)
                svg2 = render_svg(spec, build_layout(spec))
                self.assertEqual(svg1, svg2)
                root = ET.fromstring(svg1)
                self.assertTrue(root.tag.endswith("svg"))
                html = render_html(spec, svg1, layout)
                self.assertIn("<svg", html)
                self.assertIn("@page", html)

    def test_xml_escaping(self):
        spec = valid("flow-map")
        spec["title"] = "A < B & C"
        spec["pattern_data"]["nodes"][0]["label"] = "<起点> & '引号'"
        layout = build_layout(spec)
        svg = render_svg(spec, layout)
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("&lt;起点&gt; &amp;", svg)

    def test_all_legend_shapes_render(self):
        spec = valid("flow-map")
        spec["legend"] = [{"label": "项%d" % i, "shape": s} for i, s in enumerate(onepage.SHAPES)]
        layout = build_layout(spec)
        svg = render_svg(spec, layout)
        ET.fromstring(svg)

    def test_audit_counts_meta_and_axis_text(self):
        import audit_page
        base = valid("relationship-triangle")
        _, base_chars = audit_page.audit(base)
        base["pattern_data"]["axes"][0]["label"] = "更长更长的轴标签"
        base["meta"]["author"] = "一位作者"
        _, new_chars = audit_page.audit(base)
        self.assertGreater(new_chars, base_chars)

    def test_audit_counts_only_rendered_meta(self):
        import audit_page
        base = valid("flow-map")
        base["meta"]["author"] = "作者甲"
        _, base_chars = audit_page.audit(base)
        base["meta"]["source"] = "被 author 遮蔽的来源" * 5
        _, same_chars = audit_page.audit(base)
        self.assertEqual(same_chars, base_chars)
        base["meta"].pop("author")
        _, source_chars = audit_page.audit(base)
        self.assertGreater(source_chars, base_chars)

    def test_audit_counts_matrix_row_and_col_labels(self):
        import audit_page
        base = valid("matrix")
        _, base_chars = audit_page.audit(base)
        base["pattern_data"]["rows"][0] = "更长更长的行标签"
        base["pattern_data"]["cols"][0] = "更长更长的列标签"
        _, new_chars = audit_page.audit(base)
        self.assertGreaterEqual(new_chars - base_chars, 8)

    def test_output_path_casefold_collision(self):
        import render_page
        self.assertTrue(render_page._same_output_path("out.svg", "OUT.SVG"))
        self.assertTrue(render_page._same_output_path("sub/out.svg", "SUB/OUT.SVG"))
        self.assertFalse(render_page._same_output_path("out.svg", "out.html"))
        self.assertTrue(render_page._same_output_path("caf\u00e9.svg", "cafe\u0301.svg"))

    def test_write_text_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "sub" / "out.svg"
            onepage.write_text_atomic(target, "<svg/>")
            self.assertEqual(target.read_text(encoding="utf-8"), "<svg/>")
            self.assertEqual([p.name for p in target.parent.iterdir()], ["out.svg"])

    def test_cli_exit_codes(self):
        scripts = ROOT / "scripts"
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "good.json"
            good.write_text(json.dumps(valid("flow-map"), ensure_ascii=False), encoding="utf-8")
            bad = Path(td) / "bad.json"
            s = valid("flow-map")
            s["palette"]["ink"] = "#EEEEEE"
            bad.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
            broken = Path(td) / "broken.json"
            broken.write_text("{not json", encoding="utf-8")
            env = dict(os.environ)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONUTF8"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"
            r0 = subprocess.run([sys.executable, "-B", str(scripts / "validate_page.py"), str(good)], capture_output=True, text=True, env=env)
            self.assertEqual(r0.returncode, 0, r0.stderr)
            r1 = subprocess.run([sys.executable, "-B", str(scripts / "validate_page.py"), str(bad)], capture_output=True, text=True, env=env)
            self.assertEqual(r1.returncode, 1, r1.stderr)
            r2 = subprocess.run([sys.executable, "-B", str(scripts / "validate_page.py"), str(broken)], capture_output=True, text=True, env=env)
            self.assertEqual(r2.returncode, 2, r2.stderr)
            r3 = subprocess.run([sys.executable, "-B", str(scripts / "validate_page.py"), str(Path(td) / "missing.json")], capture_output=True, text=True, env=env)
            self.assertEqual(r3.returncode, 2, r3.stderr)
            out = Path(td) / "out.svg"
            r4 = subprocess.run([sys.executable, "-B", str(scripts / "render_page.py"), str(bad), "--svg", str(out)], capture_output=True, text=True, env=env)
            self.assertEqual(r4.returncode, 1, r4.stderr)
            self.assertFalse(out.exists(), "render must not write output for an invalid spec")
            r5 = subprocess.run([sys.executable, "-B", str(scripts / "render_page.py"), str(good), "--svg", str(out), "--html", str(Path(td) / "out.html")], capture_output=True, text=True, env=env)
            self.assertEqual(r5.returncode, 0, r5.stderr)
            self.assertTrue(out.exists())
            bigjson = Path(td) / "bigint.json"
            raw_good = good.read_text(encoding="utf-8")
            bigjson.write_text(raw_good.replace('"schema_version": 1', '"schema_version": 1, "extra": ' + "9" * 5000), encoding="utf-8")
            r_big = subprocess.run([sys.executable, "-B", str(scripts / "validate_page.py"), str(bigjson)], capture_output=True, text=True, env=env)
            self.assertEqual(r_big.returncode, 2, r_big.stderr)
            self.assertNotIn("Traceback", r_big.stderr)
            self.assertIn("ERROR", r_big.stderr)
            self_copy = Path(td) / "self_spec.json"
            raw_self = good.read_text(encoding="utf-8")
            self_copy.write_text(raw_self, encoding="utf-8")
            r_self = subprocess.run([sys.executable, "-B", str(scripts / "render_page.py"), str(self_copy), "--svg", str(self_copy)], capture_output=True, text=True, env=env)
            self.assertEqual(r_self.returncode, 2, r_self.stderr)
            self.assertNotIn("Traceback", r_self.stderr)
            self.assertEqual(self_copy.read_text(encoding="utf-8"), raw_self, "input spec must not be overwritten")
            if os.name == "nt":
                case_a = Path(td) / "CaseTarget.svg"
                case_b = Path(td) / "casetarget.svg"
                r_case = subprocess.run([sys.executable, "-B", str(scripts / "render_page.py"), str(good), "--svg", str(case_a), "--html", str(case_b)], capture_output=True, text=True, env=env)
                self.assertEqual(r_case.returncode, 2, r_case.stderr)
                self.assertFalse(case_a.exists(), "case-folded duplicate output path must not be written")
            same_path = Path(td) / "same.out"
            r_same = subprocess.run([sys.executable, "-B", str(scripts / "render_page.py"), str(good), "--svg", str(same_path), "--html", str(same_path)], capture_output=True, text=True, env=env)
            self.assertEqual(r_same.returncode, 2, r_same.stderr)
            self.assertNotIn("Traceback", r_same.stderr)
            self.assertFalse(same_path.exists(), "duplicate output path must not be written")
            good_svg = Path(td) / "multi.svg"
            dir_html = Path(td) / "dir_html"
            dir_html.mkdir()
            r_multi = subprocess.run([sys.executable, "-B", str(scripts / "render_page.py"), str(good), "--svg", str(good_svg), "--html", str(dir_html)], capture_output=True, text=True, env=env)
            self.assertEqual(r_multi.returncode, 2, r_multi.stderr)
            self.assertNotIn("Traceback", r_multi.stderr)
            self.assertFalse(good_svg.exists(), "SVG must be rolled back when HTML output fails")
            dir_out = Path(td) / "dir_out"
            dir_out.mkdir()
            r_dir = subprocess.run([sys.executable, "-B", str(scripts / "render_page.py"), str(good), "--svg", str(dir_out)], capture_output=True, text=True, env=env)
            self.assertEqual(r_dir.returncode, 2, r_dir.stderr)
            self.assertNotIn("Traceback", r_dir.stderr)
            self.assertIn("ERROR cannot write output", r_dir.stderr)
            surrogate = Path(td) / "surrogate.json"
            s_sur = valid("flow-map")
            s_sur["title"] = "bad\ud800title"
            surrogate.write_text(json.dumps(s_sur, ensure_ascii=True), encoding="utf-8")
            r_sur = subprocess.run([sys.executable, "-B", str(scripts / "validate_page.py"), str(surrogate)], capture_output=True, text=True, env=env)
            self.assertEqual(r_sur.returncode, 1, r_sur.stderr)
            self.assertNotIn("Traceback", r_sur.stderr)
            r6 = subprocess.run([sys.executable, "-B", str(scripts / "audit_page.py"), str(good), "--json"], capture_output=True, text=True, env=env)
            self.assertEqual(r6.returncode, 0, r6.stderr)
            payload = json.loads(r6.stdout)
            self.assertTrue(payload["ok"])
            self.assertGreaterEqual(payload["score"], 80)


if __name__ == "__main__":
    unittest.main()
