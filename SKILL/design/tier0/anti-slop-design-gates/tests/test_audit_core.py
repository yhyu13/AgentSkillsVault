# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(SCRIPTS))
import audit  # noqa: E402
import catalog as cat  # noqa: E402

BASE_CSS = (
    ":root { --ink: oklch(22% 0.02 250); --paper: oklch(98% 0.004 250); "
    "--focus: oklch(52% 0.15 250); --font-body: \"Public Sans\", sans-serif; }\n"
    "html, body { overflow-x: clip; }\n"
    "body { margin: 0; font-family: var(--font-body); font-size: 16px; color: var(--ink); background: var(--paper); }\n"
    "a:focus-visible, button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }\n"
)


def clean_page(body, css=""):
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Sample</title>"
            "<style>" + BASE_CSS + css + "</style></head><body>" + body + "</body></html>")


def run_files(files, **kwargs):
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        for name, content in files.items():
            target = base / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8")
        return audit.audit_paths([str(base)], **kwargs)


def rule_ids(report):
    return {finding["rule"] for finding in report["findings"]}


def run_cli(args, cwd=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, str(SCRIPTS / "audit.py")] + list(args),
                          capture_output=True, text=True, encoding="utf-8", env=env, cwd=cwd, timeout=60)


class AuditCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = cat.load_catalog(cat.ROOT)

    def test_rule_meta_ids_and_counts(self):
        self.assertEqual(len(audit.RULE_META), 37)
        errors = [r for r, m in audit.RULE_META.items() if m["severity"] == "error"]
        warnings = [r for r, m in audit.RULE_META.items() if m["severity"] == "warn"]
        self.assertEqual(len(errors), 26)
        self.assertEqual(len(warnings), 11)
        for rule_id, meta in audit.RULE_META.items():
            self.assertRegex(rule_id, r"^[a-z][a-z0-9-]*$")
            for key in ("severity", "tier", "title", "fix", "cite"):
                self.assertTrue(meta[key], rule_id)

    def test_rule_meta_citations_resolve(self):
        gate_ids = {gate["id"] for gate in self.catalog["gates"]}
        for rule_id, meta in audit.RULE_META.items():
            self.assertTrue(meta["cite"].startswith("gates.md#"), rule_id)
            self.assertIn(meta["cite"].split("#", 1)[1], gate_ids, rule_id)
            self.assertTrue(meta["tier"].startswith(("Floor", "Reflex")), rule_id)

    def test_parse_css_basic_tokens_and_decls(self):
        doc = audit.parse_css(
            ":root { --ink: #fff; }\n"
            ".card { color: #fff; padding: var(--space-2); }\n"
            "@media (prefers-reduced-motion: reduce) { .card { transition: none; } }\n"
            "@keyframes spin { from { transform: rotate(0); } to { transform: rotate(1turn); } }\n"
        )
        props = [decl.prop for decl in doc.decls]
        self.assertIn("--ink", props)
        self.assertIn("padding", props)
        token_decl = [d for d in doc.decls if d.prop == "--ink"][0]
        color_decl = [d for d in doc.decls if d.prop == "color"][0]
        white_decl = [d for d in doc.decls if d.prop == "--ink"][0]
        self.assertTrue(token_decl.token_block)
        self.assertFalse(color_decl.token_block)
        self.assertEqual(white_decl.value, "#fff")
        self.assertEqual(doc.defined_vars["--ink"], "#fff")
        self.assertTrue(doc.has_reduced_motion_media)
        self.assertFalse(doc.has_starting_style)
        keyframe_decls = [d for d in doc.decls if d.kind == "keyframes"]
        self.assertTrue(keyframe_decls)
        self.assertTrue(all(d.prop == "transform" for d in keyframe_decls))

    def test_parse_css_handles_strings_urls_and_comments(self):
        doc = audit.parse_css(
            "/* } .fake { color: #fff; } */\n"
            ".x { content: \"} {\"; background: url(https://example.com/a.png); color: var(--ink); }\n"
        )
        self.assertFalse(any(d.prop == "color" and d.value == "#fff" for d in doc.decls))
        content = [d for d in doc.decls if d.prop == "content"][0]
        self.assertEqual(content.value, "\"} {\"")
        background = [d for d in doc.decls if d.prop == "background"][0]
        self.assertIn("https://example.com/a.png", background.value)
        self.assertTrue(any(d.token_block is False for d in doc.decls if d.prop == "color"))

    def test_parse_css_font_face_property_starting_style(self):
        doc = audit.parse_css(
            "@font-face { font-family: \"Example\"; src: url(example.woff2); }\n"
            "@property --angle { syntax: \"<angle>\"; inherits: false; initial-value: 0deg; }\n"
            "@starting-style { .card { opacity: 0; } }\n"
        )
        self.assertTrue(doc.has_starting_style)
        font_family = [d for d in doc.decls if d.prop == "font-family"][0]
        self.assertEqual(font_family.kind, "font-face")
        self.assertTrue(font_family.token_block)
        property_decl = [d for d in doc.decls if d.prop == "syntax"][0]
        self.assertEqual(property_decl.kind, "property")
        self.assertTrue(property_decl.token_block)
        card_decl = [d for d in doc.decls if d.prop == "opacity"][0]
        self.assertTrue(any("@starting-style" in item for item in card_decl.at_stack))

    def test_parse_css_media_rules_and_selector_prefix(self):
        doc = audit.parse_css("@media (min-width: 600px) { .a { color: var(--ink); } } @supports (display: grid) { .b { display: grid; } }")
        self.assertEqual(len(doc.rules), 2)
        self.assertTrue(any("@media" in rule.at_stack[0] for rule in doc.rules))
        self.assertEqual(doc.rules[0].selector, ".a")
        self.assertEqual(doc.rules[1].selector, ".b")

    def test_parse_css_nested_blocks_do_not_crash(self):
        doc = audit.parse_css(".a { color: var(--ink); .b { padding: 4px; } }")
        self.assertEqual(len(doc.decls), 2)
        self.assertTrue(any(d.selector == ".a .b" for d in doc.decls))

    def test_parse_inline_decls(self):
        decls = audit.parse_inline_decls("color: var(--ink); padding: 16px; --local: #fff; broken; : x", line=7)
        self.assertEqual([d.prop for d in decls], ["color", "padding", "--local"])
        self.assertEqual([d.token_block for d in decls], [False, False, True])
        self.assertTrue(all(d.line == 7 for d in decls))
        self.assertEqual(decls[1].value, "16px")

    def test_demo_clean_strict_stamp_passes(self):
        report = audit.audit_paths([str(EXAMPLES / "demo-clean")], strict=True, require_stamp=True)
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(report["summary"]["warnings"], 0)
        self.assertEqual(report["summary"]["files"], 2)

    def test_demo_slop_hits_every_rule_with_stamp(self):
        report = audit.audit_paths([str(EXAMPLES / "demo-slop")], strict=True, require_stamp=True)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(rule_ids(report), set(audit.RULE_META))
        self.assertGreater(report["summary"]["errors"], 20)
        self.assertGreater(report["summary"]["warnings"], 5)
        self.assertEqual(report["summary"]["files"], 2)
        for finding in report["findings"]:
            for key in ("rule", "severity", "tier", "title", "fix", "cite", "file", "line", "column", "evidence", "accepted"):
                self.assertIn(key, finding)
            self.assertGreaterEqual(finding["line"], 1)
            self.assertTrue(finding["evidence"])
            self.assertFalse(finding["accepted"])

    def test_demo_slop_without_require_stamp(self):
        report = audit.audit_paths([str(EXAMPLES / "demo-slop")], strict=True)
        self.assertNotIn("floor-stamp-missing", rule_ids(report))
        self.assertEqual(len(rule_ids(report)), len(audit.RULE_META) - 1)

    def test_audit_paths_rejects_bad_targets(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            with self.assertRaises(audit.AuditError):
                audit.audit_paths([str(base / "missing")])
            txt = base / "note.txt"
            txt.write_text("hello", encoding="utf-8")
            with self.assertRaises(audit.AuditError):
                audit.audit_paths([str(txt)])
            empty = base / "empty"
            empty.mkdir()
            with self.assertRaises(audit.AuditError):
                audit.audit_paths([str(empty)])
            (empty / "note.txt").write_text("hello", encoding="utf-8")
            with self.assertRaises(audit.AuditError):
                audit.audit_paths([str(empty)])

    def test_ignored_dirs_non_utf8_and_too_large(self):
        report = run_files({
            "index.html": clean_page("<p>Hello</p>"),
            "node_modules/bad.html": "<style>.x { color: #fff; }",
        })
        self.assertEqual(report["files_scanned"], ["index.html"])
        with self.assertRaises(audit.AuditError):
            run_files({"index.html": "<p>中文</p>".encode("gbk")})
        large = "a" * 4000
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "small.html").write_text(clean_page("<p>ok</p>"), encoding="utf-8")
            (base / "big.css").write_text(large, encoding="utf-8")
            report = audit.audit_paths([str(base)], max_bytes=2000)
            self.assertEqual(report["files_scanned"], ["small.html"])
            self.assertEqual(report["files_skipped"][0]["file"], "big.css")
            self.assertIn("too-large", report["files_skipped"][0]["reason"])
            self.assertEqual(report["verdict"], "FAIL")
            proc = run_cli([str(base), "--json", "--max-file-bytes", "2000"])
            self.assertEqual(proc.returncode, 2, proc.stderr)
            (base / "small.html").unlink()
            with self.assertRaises(audit.AuditError):
                audit.audit_paths([str(base)], max_bytes=2000)

    def test_warnings_only_non_strict_and_strict_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "snippet.jsx").write_text("<div className=\"bg-indigo-500\">x</div>", encoding="utf-8")
            ok = run_cli([str(base), "--json"])
            self.assertEqual(ok.returncode, 0, ok.stderr)
            data = json.loads(ok.stdout)
            self.assertEqual(data["verdict"], "PASS")
            self.assertEqual(data["summary"]["warnings"], 1)
            self.assertEqual(data["summary"]["errors"], 0)
            strict = run_cli([str(base), "--strict", "--json"])
            self.assertEqual(strict.returncode, 1)
            self.assertEqual(json.loads(strict.stdout)["verdict"], "FAIL")

    def test_cli_accept_exact_and_unknown(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "snippet.jsx").write_text("<div className=\"bg-indigo-500\">x</div>", encoding="utf-8")
            accepted = run_cli([str(base), "--strict", "--accept", "reflex-tailwind-swatch", "--json"])
            self.assertEqual(accepted.returncode, 0, accepted.stderr)
            data = json.loads(accepted.stdout)
            self.assertEqual(data["verdict"], "PASS")
            self.assertEqual(data["summary"]["accepted"], 1)
            self.assertEqual(data["summary"]["warnings"], 0)
            self.assertTrue(data["findings"][0]["accepted"])
            unrelated = run_cli([str(base), "--strict", "--accept", "reflex-stock-footer", "--json"])
            self.assertEqual(unrelated.returncode, 1)
            unknown = run_cli([str(base), "--accept", "made-up-rule"])
            self.assertEqual(unknown.returncode, 2)
            self.assertIn("unknown --accept rule id", unknown.stderr)

    def test_cli_accept_rejects_floor_errors_and_accepts_warn_ids(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "index.html").write_text(clean_page("<p class=\"x\">Hello</p>", ".x { color: #333; }"), encoding="utf-8")
            blocked = run_cli([str(base), "--strict", "--json"])
            self.assertEqual(blocked.returncode, 1)
            rejected = run_cli([str(base), "--strict", "--accept", "floor-raw-color-literal", "--json"])
            self.assertEqual(rejected.returncode, 2)
            self.assertIn("cannot accept Floor error rule", rejected.stderr)
            (base / "index.html").unlink()
            (base / "snippet.jsx").write_text("<div className=\"bg-indigo-500\">All rights reserved.</div>", encoding="utf-8")
            warn_ok = run_cli([str(base), "--strict", "--accept", "reflex-tailwind-swatch,reflex-stock-footer", "--json"])
            self.assertEqual(warn_ok.returncode, 0, warn_ok.stderr)
            data = json.loads(warn_ok.stdout)
            self.assertEqual(data["verdict"], "PASS")
            self.assertEqual(data["summary"]["errors"], 0)
            self.assertEqual(data["summary"]["warnings"], 0)
            self.assertEqual(data["summary"]["accepted"], 2)
            self.assertEqual(data["accept"], ["reflex-stock-footer", "reflex-tailwind-swatch"])
            self.assertTrue(all(f["accepted"] for f in data["findings"]))

    def test_cli_list_rules_and_no_paths(self):
        listed = run_cli(["--list-rules"])
        self.assertEqual(listed.returncode, 0)
        lines = [line for line in listed.stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), len(audit.RULE_META))
        self.assertTrue(any(line.startswith("floor-purple-gradient |") for line in lines))
        self.assertTrue(any("gates.md#2a" in line for line in lines))
        none = run_cli([])
        self.assertEqual(none.returncode, 2)
        self.assertIn("at least one path", none.stderr)
        import contextlib, io
        from unittest import mock
        with mock.patch.object(audit.cat, "load_catalog", side_effect=cat.CatalogError("snapshot broken")):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(audit.main(["--list-rules"]), 2)
            self.assertIn("snapshot check failed", err.getvalue())

    def test_cli_examples_json_markdown(self):
        clean = run_cli([str(EXAMPLES / "demo-clean"), "--strict", "--require-stamp", "--json"])
        self.assertEqual(clean.returncode, 0, clean.stderr)
        clean_data = json.loads(clean.stdout)
        self.assertEqual(clean_data["verdict"], "PASS")
        self.assertEqual(clean_data["findings"], [])
        slop = run_cli([str(EXAMPLES / "demo-slop"), "--strict", "--require-stamp", "--json"])
        self.assertEqual(slop.returncode, 1)
        self.assertEqual(json.loads(slop.stdout)["verdict"], "FAIL")
        md = run_cli([str(EXAMPLES / "demo-slop"), "--strict", "--require-stamp"])
        self.assertEqual(md.returncode, 1)
        self.assertIn("# Anti-Slop Audit", md.stdout)
        self.assertIn("- [error]", md.stdout)
        self.assertIn("Evidence:", md.stdout)
        self.assertIn("Fix:", md.stdout)
        self.assertIn("## Limits", md.stdout)

    def test_findings_sorted_and_deterministic(self):
        first = audit.audit_paths([str(EXAMPLES / "demo-slop")], strict=True, require_stamp=True)
        second = audit.audit_paths([str(EXAMPLES / "demo-slop")], strict=True, require_stamp=True)
        self.assertEqual(json.dumps(first, ensure_ascii=False), json.dumps(second, ensure_ascii=False))
        keys = [(f["file"].lower(), f["line"], f["column"], f["rule"], f["evidence"]) for f in first["findings"]]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(first["summary"]["total"], len(first["findings"]))

    def test_embedded_style_line_numbers(self):
        html = (
            "<!doctype html>\n"
            "<html>\n"
            "<head>\n"
            "<style>\n"
            ".x { color: #fff; }\n"
            "</style>\n"
            "</head>\n"
            "<body><p class=\"x\">Hello</p></body>\n"
            "</html>\n"
        )
        report = run_files({"index.html": html})
        raw_color = [f for f in report["findings"] if f["rule"] == "floor-raw-color-literal"]
        self.assertTrue(raw_color)
        self.assertEqual(raw_color[0]["line"], 5)
        bw = [f for f in report["findings"] if f["rule"] == "floor-raw-black-white"]
        self.assertTrue(bw)
        self.assertEqual(bw[0]["line"], 5)

    def test_inline_style_checked(self):
        bad = run_files({"index.html": clean_page("<p style=\"color: #333; padding: 16px\">Hello</p>")})
        self.assertIn("floor-raw-color-literal", rule_ids(bad))
        self.assertNotIn("floor-raw-spacing", rule_ids(bad))
        good = run_files({"index.html": clean_page("<p style=\"color: var(--ink)\">Hello</p>")})
        self.assertNotIn("floor-raw-color-literal", rule_ids(good))

    def test_report_schema_fields(self):
        report = audit.audit_paths([str(EXAMPLES / "demo-clean")], strict=True, require_stamp=True)
        for key in ("schema", "tool", "targets", "files_scanned", "files_skipped", "findings", "summary", "strict", "require_stamp", "accept", "verdict", "limits"):
            self.assertIn(key, report)
        self.assertEqual(report["schema"], 1)
        self.assertEqual(report["tool"]["name"], "anti-slop-design-gates")
        self.assertTrue(report["strict"])
        self.assertTrue(report["require_stamp"])
        self.assertTrue(report["limits"])
        self.assertEqual(report["summary"]["total"], 0)

    def test_max_file_bytes_validation(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "page.html"
            path.write_text(clean_page("<p>ok</p>"), encoding="utf-8")
            with self.assertRaises(audit.AuditError):
                audit.audit_paths([str(path)], max_bytes=0)



    def test_audit_fails_closed_when_snapshot_corrupt(self):
        from unittest import mock
        with mock.patch.object(audit.cat, "load_catalog", side_effect=cat.CatalogError("catalog missing")):
            with self.assertRaises(audit.AuditError) as caught:
                audit.audit_paths([str(EXAMPLES / "demo-clean")])
        self.assertIn("snapshot check failed", str(caught.exception))

    def test_audit_rejects_unreadable_catalog_file(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            (data_dir / "manifest.json").write_bytes((ROOT / "data" / "manifest.json").read_bytes())
            with mock.patch.object(cat, "ROOT", Path(td)):
                with self.assertRaises(cat.CatalogError):
                    cat.load_catalog(cat.ROOT)
                import contextlib, io
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(cat.main(["verify"]), 2)

    def test_multi_root_display_identity_and_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            for name in ("a", "b"):
                folder = base / name
                folder.mkdir()
                (folder / "index.html").write_text(clean_page("<button>🚀 Launch</button>"), encoding="utf-8")
            report = audit.audit_paths([str(base / "a"), str(base / "b")])
            self.assertEqual(report["files_scanned"], ["a/index.html", "b/index.html"])
            emoji = [f for f in report["findings"] if f["rule"] == "floor-emoji-icon"]
            self.assertEqual(sorted({f["file"] for f in emoji}), ["a/index.html", "b/index.html"])
            files_report = audit.audit_paths([str(base / "a" / "index.html"), str(base / "b" / "index.html")])
            self.assertEqual(files_report["files_scanned"], ["index.html", "index.html-2"])

if __name__ == "__main__":
    unittest.main()
