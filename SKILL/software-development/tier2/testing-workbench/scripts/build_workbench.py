#!/usr/bin/env python3
"""Build a self-contained single-file HTML test-workbench report from a JSON manifest.

Usage:
    python scripts/build_workbench.py workbench.json -o workbench.html

The manifest may reference local images/audio/video by path (relative to the manifest).
All media is inlined as data URIs so the output HTML works offline and can be sent as one file.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import re
import sys
from pathlib import Path

MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
}

STATUS_LABEL = {
    "PASS": "PASS",
    "FAIL": "FAIL",
    "BLOCKED": "BLOCKED",
    "INFRA_FAILED": "INFRA_FAILED",
    "SKIP": "SKIP",
    "WARN": "WARN",
}


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def inline(value) -> str:
    text = esc(value)
    bt = chr(96)
    text = re.sub(bt + r"([^" + bt + r"]+)" + bt, r"<code>\1</code>", text)
    return text.replace("\n", "<br>")


def status_class(status) -> str:
    value = str(status or "").strip().upper()
    if value == "PASS":
        return "pass"
    if value in ("FAIL", "INFRA_FAILED"):
        return "fail"
    if value in ("BLOCKED", "WARN"):
        return "blocked"
    return "neutral"


def media_uri(raw_path: str, base_dir: Path) -> str:
    path = Path(raw_path)
    if not path.is_absolute():
        path = base_dir / path
    if not path.is_file():
        raise FileNotFoundError("media file not found: " + str(path))
    suffix = path.suffix.lower()
    mime = MIME_BY_EXT.get(suffix) or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return "data:" + mime + ";base64," + encoded


CSS = """
:root{--bg:#f4f6fb;--panel:#fff;--ink:#14213d;--muted:#667085;--line:#e3e8f0;--nav:#0f172a;--nav2:#16233f;--accent:#4f46e5;--pass:#0f8a6a;--passBg:#e9f8f3;--fail:#c92a2a;--failBg:#fff0f0;--blocked:#8a5a00;--blockedBg:#fff6df;--shadow:0 12px 34px rgba(15,23,42,.07)}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font-family:"Segoe UI","Microsoft YaHei",system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);line-height:1.6}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.app{display:grid;grid-template-columns:236px minmax(0,1fr);min-height:100vh}
.side{background:linear-gradient(180deg,var(--nav),var(--nav2));color:#cbd5e1;padding:24px 16px;position:sticky;top:0;height:100vh;display:flex;flex-direction:column;gap:18px}
.brand{display:flex;gap:10px;align-items:center;color:#fff;font-weight:800;font-size:17px}
.brand-mark{width:32px;height:32px;border-radius:10px;background:linear-gradient(135deg,#7c6cf5,#22d3ee);display:grid;place-items:center;font-size:13px;color:#fff}
.brand small{display:block;font-weight:600;font-size:10px;color:#94a3b8;letter-spacing:1.2px;margin-top:2px}
.nav{display:flex;flex-direction:column;gap:4px;margin-top:6px}
.nav a{color:#cbd5e1;padding:9px 12px;border-radius:10px;font-size:13px}
.nav a:hover{background:rgba(124,108,245,.18);color:#e0e7ff;text-decoration:none}
.side-foot{margin-top:auto;font-size:11px;color:#94a3b8;border-top:1px solid rgba(148,163,184,.2);padding-top:14px;word-break:break-all}
.main{padding:28px 34px 48px;min-width:0}
.top{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:18px}
h1{font-size:26px;line-height:1.25;margin:0 0 6px;letter-spacing:-.3px}
.sub{color:var(--muted);font-size:13px}
.badge{display:inline-flex;align-items:center;padding:6px 12px;border-radius:999px;font-size:12px;font-weight:800;white-space:nowrap;border:1px solid #f2d694;background:var(--blockedBg);color:var(--blocked)}
.badge.pass{border-color:#b6e8d8;background:var(--passBg);color:var(--pass)}
.badge.fail{border-color:#f6c7c7;background:var(--failBg);color:var(--fail)}
.hero{background:linear-gradient(135deg,#111c36,#1e2b52);color:#eef2ff;border-radius:18px;padding:22px 24px;box-shadow:var(--shadow);margin-bottom:18px}
.hero h2{margin:0 0 8px;font-size:21px;line-height:1.35;max-width:980px}
.hero p{margin:0;color:#c7d2fe;font-size:13.5px;max-width:980px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0 0}
.kpi{background:rgba(255,255,255,.08);border:1px solid rgba(224,231,255,.18);border-radius:14px;padding:12px 13px}
.kpi b{display:block;font-size:22px;line-height:1.15;color:#fff}
.kpi span{font-size:11px;color:#c7d2fe;font-weight:600}
.kpi.bad b{color:#fecaca}.kpi.ok b{color:#99f6e4}
section{margin-top:26px;scroll-margin-top:18px}
h3.sec{font-size:17px;margin:0 0 12px;display:flex;align-items:center;gap:9px}
h3.sec .num{font-size:11px;font-weight:800;color:var(--accent);background:#eef2ff;border-radius:8px;padding:3px 7px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow);overflow:hidden}
.card.pad{padding:16px 18px}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.step-card{background:var(--panel);border:1px solid var(--line);border-radius:15px;padding:15px 16px;box-shadow:var(--shadow)}
.step-card h4{margin:0 0 8px;font-size:14px}
.step-card p,.step-card li{font-size:12.5px;color:#344054;margin:5px 0}
.step-card ul{padding-left:18px;margin:6px 0}
code{background:#f1f5f9;border:1px solid #e2e8f0;border-radius:5px;padding:1px 5px;font-family:Consolas,monospace;font-size:11.5px;color:#1e293b}
pre{background:#0f172a;color:#dbeafe;border-radius:12px;padding:13px 15px;overflow:auto;font-size:11.5px;line-height:1.6;margin:10px 0 0}
pre code{background:transparent;border:0;color:inherit;padding:0}
.table-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th,td{padding:10px 11px;border-bottom:1px solid var(--line);vertical-align:top;text-align:left}
th{background:#f8fafc;color:#475467;font-size:11px;letter-spacing:.4px;text-transform:uppercase}
tr:last-child td{border-bottom:0}
.ct-name{font-weight:700;font-size:12.5px}
.ct-line{font-size:11.5px;color:#475467;margin-top:2px}
.textcell{max-width:420px;word-break:break-word}
.pill{display:inline-flex;align-items:center;border-radius:999px;padding:4px 9px;font-size:10.5px;font-weight:800;white-space:nowrap}
.pill.pass{background:var(--passBg);color:var(--pass);border:1px solid #b6e8d8}
.pill.fail{background:var(--failBg);color:var(--fail);border:1px solid #f6c7c7}
.pill.blocked{background:var(--blockedBg);color:var(--blocked);border:1px solid #f0d79d}
.pill.neutral{background:#eef2f7;color:#475467;border:1px solid #d8dee9}
.ev-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.ev{background:var(--panel);border:1px solid var(--line);border-radius:15px;box-shadow:var(--shadow);overflow:hidden}
.ev img,.ev video{display:block;width:100%;height:auto;background:#eef2f7}
.ev audio{width:100%;margin-top:8px}
.ev .cap{padding:11px 13px;font-size:12px;color:#344054}
.ev.wide{grid-column:1/-1}
.note{font-size:12px;color:var(--muted);margin-top:9px}
.finding{background:var(--panel);border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:14px;padding:15px 17px;box-shadow:var(--shadow);margin-bottom:12px}
.finding.p0{border-left-color:var(--fail)}.finding.p2{border-left-color:#d97706}
.finding h4{margin:0 0 6px;font-size:14.5px}
.finding p,.finding li{font-size:12.5px;color:#344054;margin:5px 0}
.finding ul{padding-left:18px}
.tag{display:inline-block;font-size:10px;font-weight:800;border-radius:6px;padding:2px 6px;margin-right:6px;vertical-align:2px;background:#eef2ff;color:#4338ca}
.tag.p0{background:var(--failBg);color:var(--fail)}.tag.p2{background:#fff4e5;color:#b45309}
details{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin-top:10px;box-shadow:var(--shadow)}
details summary{cursor:pointer;font-size:12.5px;font-weight:700;color:#334155}
details pre{margin-top:10px;max-height:360px}
.artifact-path{font-family:Consolas,monospace;font-size:11px;word-break:break-all;color:#334155}
.small{font-size:11.5px;color:var(--muted)}
@media(max-width:1000px){.app{grid-template-columns:1fr}.side{position:static;height:auto}.nav{flex-direction:row;flex-wrap:wrap}.side-foot{margin-top:0}.main{padding:20px 16px 36px}}
"""


def render(manifest: dict, base_dir: Path) -> str:
    title = manifest.get("title", "Test Workbench")
    subtitle = manifest.get("subtitle", "")
    badge = manifest.get("badge") or {}
    badge_text = badge.get("text", "")
    badge_tone = str(badge.get("tone", "warn")).lower()
    if badge_tone not in ("warn", "pass", "fail"):
        badge_tone = "warn"

    nav = []
    body = []

    def add_section(anchor: str, label: str, section_html: str) -> None:
        nav.append('<a href="#' + anchor + '">' + esc(label) + "</a>")
        body.append(section_html)

    # Hero / verdict
    kpis = manifest.get("kpis") or []
    kpi_html = "".join(
        '<div class="kpi ' + esc(item.get("tone", "")) + '"><b>' + esc(item.get("value", "")) + "</b><span>" + esc(item.get("label", "")) + "</span></div>"
        for item in kpis
    )
    hero = (
        '<section id="verdict">'
        '<div class="hero">'
        "<h2>" + inline(manifest.get("headline", title)) + "</h2>"
        + ("<p>" + inline(manifest.get("summary", "")) + "</p>" if manifest.get("summary") else "")
        + ('<div class="kpis">' + kpi_html + "</div>" if kpi_html else "")
        + "</div></section>"
    )
    nav.append('<a href="#verdict">结论与指标</a>')
    body.append(hero)

    # Criteria
    criteria = manifest.get("criteria") or []
    if criteria:
        rows = []
        for item in criteria:
            rows.append(
                "<tr><td><b>" + esc(item.get("id", "")) + "</b></td><td><div class=\"ct-name\">" + inline(item.get("name", "")) + "</div><div class=\"ct-line\">" + inline(item.get("line", "")) + "</div></td><td><span class=\"pill " + status_class(item.get("status")) + "\">" + esc(STATUS_LABEL.get(str(item.get("status", "")).upper(), item.get("status", ""))) + "</span></td><td>" + inline(item.get("note", "")) + "</td></tr>"
            )
        add_section(
            "criteria",
            "测试标准",
            '<section id="criteria"><h3 class="sec"><span class="num">01</span>测试标准与结果</h3><div class="card"><div class="table-wrap"><table><thead><tr><th style="width:54px">ID</th><th>验收标准</th><th style="width:110px">结果</th><th style="width:36%">实测说明</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div></div></section>",
        )

    # Methods
    methods = manifest.get("methods") or []
    if methods:
        cards = []
        for index, method in enumerate(methods):
            items = "".join("<li>" + inline(item) + "</li>" for item in (method.get("items") or []))
            cards.append('<div class="step-card"><h4>' + esc(method.get("title", "方法 " + str(index + 1))) + "</h4><ul>" + items + "</ul></div>")
        add_section(
            "methods",
            "测试方式",
            '<section id="methods"><h3 class="sec"><span class="num">02</span>测试方式与环境</h3><div class="grid3">' + "".join(cards) + "</div></section>",
        )

    # Generic tables
    tables = manifest.get("tables") or []
    if tables:
        blocks = []
        for table in tables:
            cols = "".join("<th>" + esc(col) + "</th>" for col in (table.get("columns") or []))
            rows = []
            for row in (table.get("rows") or []):
                cells = "".join('<td class="textcell">' + inline(cell) + "</td>" for cell in row)
                rows.append("<tr>" + cells + "</tr>")
            blocks.append(
                '<div class="card" style="margin-bottom:14px">'
                + ("<div class=\"card pad small\" style=\"border-bottom:1px solid var(--line)\"><b>" + inline(table.get("title", "")) + "</b></div>" if table.get("title") else "")
                + '<div class="table-wrap"><table><thead><tr>' + cols + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div></div>"
            )
        add_section(
            "tables",
            "结果表",
            '<section id="tables"><h3 class="sec"><span class="num">03</span>结果明细</h3>' + "".join(blocks) + "</section>",
        )

    # Evidence
    evidence = manifest.get("evidence") or []
    if evidence:
        cards = []
        for item in evidence:
            kind = item.get("type", "image")
            uri = media_uri(item.get("path", ""), base_dir)
            wide = " wide" if item.get("wide") else ""
            if kind == "video":
                media = '<video controls preload="metadata" src="' + uri + '"></video>'
            elif kind == "audio":
                media = '<audio controls src="' + uri + '"></audio>'
            else:
                media = '<img src="' + uri + '" alt="' + esc(item.get("alt", item.get("caption", "evidence image"))) + '">'
            cards.append('<div class="ev' + wide + '">' + media + '<div class="cap">' + inline(item.get("caption", "")) + "</div></div>")
        add_section(
            "evidence",
            "证据",
            '<section id="evidence"><h3 class="sec"><span class="num">04</span>证据</h3><div class="ev-grid">' + "".join(cards) + "</div></section>",
        )

    # Findings
    findings = manifest.get("findings") or []
    if findings:
        cards = []
        for item in findings:
            level = str(item.get("level", "P3")).upper()
            level_class = level.lower() if level.lower() in ("p0", "p2", "p3") else ""
            parts = ['<div class="finding ' + level_class + '">']
            head = ""
            if level:
                head += '<span class="tag ' + level_class + '">' + esc(level) + "</span>"
            head += esc(item.get("title", ""))
            parts.append("<h4>" + head + "</h4>")
            for paragraph in (item.get("body") or []):
                parts.append("<p>" + inline(paragraph) + "</p>")
            bullets = item.get("bullets") or []
            if bullets:
                parts.append("<ul>" + "".join("<li>" + inline(b) + "</li>" for b in bullets) + "</ul>")
            if item.get("code"):
                parts.append("<pre><code>" + esc(item.get("code")) + "</code></pre>")
            if item.get("note"):
                parts.append('<p class="small">' + inline(item.get("note")) + "</p>")
            parts.append("</div>")
            cards.append("".join(parts))
        add_section(
            "findings",
            "发现与建议",
            '<section id="findings"><h3 class="sec"><span class="num">05</span>发现与修复建议</h3>' + "".join(cards) + "</section>",
        )

    # Checklist
    checklist = manifest.get("checklist") or {}
    if checklist.get("items"):
        items = "".join("<li>□ " + inline(item) + "</li>" for item in checklist["items"])
        add_section(
            "checklist",
            "复测清单",
            '<section id="checklist"><h3 class="sec"><span class="num">06</span>' + esc(checklist.get("title", "复测清单")) + '</h3><div class="card pad"><ul class="small">' + items + "</ul></div></section>",
        )

    # Artifacts
    artifacts = manifest.get("artifacts") or []
    if artifacts:
        rows = []
        for item in artifacts:
            rows.append(
                "<tr><td>" + inline(item.get("category", "")) + '</td><td class="artifact-path">' + esc(item.get("path", "")) + "</td><td>" + inline(item.get("note", "")) + "</td></tr>"
            )
        add_section(
            "artifacts",
            "产物清单",
            '<section id="artifacts"><h3 class="sec"><span class="num">07</span>产物清单</h3><div class="card"><div class="table-wrap"><table><thead><tr><th>类别</th><th>绝对路径</th><th>内容</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div></div></section>",
        )

    footer = manifest.get("footer", "")
    html_doc = (
        "<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
        "<title>" + esc(title) + "</title>\n<style>" + CSS + "</style>\n</head>\n<body>\n"
        "<div class=\"app\">\n<aside class=\"side\">\n"
        "<div class=\"brand\"><span class=\"brand-mark\">TW</span><div>Test Workbench<small>" + esc(manifest.get("eyebrow", "SINGLE FILE · TEST REPORT")) + "</small></div></div>\n"
        "<nav class=\"nav\">" + "".join(nav) + "</nav>\n"
        "<div class=\"side-foot\">" + inline(manifest.get("sidebar_note", "")) + "</div>\n"
        "</aside>\n<main class=\"main\">\n"
        "<div class=\"top\"><div><h1>" + esc(title) + "</h1><div class=\"sub\">" + inline(subtitle) + "</div></div>"
        + ('<span class="badge ' + badge_tone + '">' + esc(badge_text) + "</span>" if badge_text else "")
        + "</div>\n"
        + "\n".join(body)
        + "\n"
        + ('<p class="small" style="margin-top:26px">' + inline(footer) + "</p>\n" if footer else "")
        + "</main>\n</div>\n</body>\n</html>\n"
    )
    if "@@" in html_doc:
        raise ValueError("unresolved placeholder token found in output")
    return html_doc


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a self-contained single-file HTML test workbench.")
    parser.add_argument("manifest", help="path to workbench manifest JSON")
    parser.add_argument("-o", "--output", default="", help="output HTML path (default: next to manifest as workbench.html)")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).resolve()
    if not manifest_path.is_file():
        print("manifest not found: " + str(manifest_path), file=sys.stderr)
        return 1
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if not isinstance(manifest, dict):
            raise ValueError("manifest root must be a JSON object")
        output = render(manifest, manifest_path.parent)
    except Exception as exc:
        print("build failed: " + str(exc), file=sys.stderr)
        return 1

    out_path = Path(args.output).resolve() if args.output else manifest_path.with_name("workbench.html")
    out_path.write_text(output, encoding="utf-8")
    print("wrote " + str(out_path) + " (" + str(len(output.encode("utf-8"))) + " bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

