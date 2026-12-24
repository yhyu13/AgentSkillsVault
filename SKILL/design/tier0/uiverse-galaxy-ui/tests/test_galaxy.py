#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit and integration tests for scripts/galaxy.py (stdlib unittest only)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_DIR / "scripts" / "galaxy.py"
SAMPLE = SKILL_DIR / "examples" / "galaxy-sample"
CSS_BUTTON = "Buttons/0x-Sarthak_hungry-penguin-30.html"
TW_BUTTON = "Buttons/0x3ther_afraid-eagle-38.html"
LOADER = "loaders/VashonG_spicy-crab-68.html"

spec = importlib.util.spec_from_file_location("galaxy", SCRIPT)
galaxy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(galaxy)


def make_repo(root: Path, files: dict) -> Path:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text, encoding="utf-8")
    return root


def extract_args(repo, file, out, **kw):
    base = dict(repo=str(repo), file=file, out=str(out), prefix=None,
                allow_js=False, with_tailwind_cdn=False, tech=None,
                force_tech=False, strict=False, accept_warn="", json=True)
    base.update(kw)
    return type("A", (), base)()


class IndexAndSearchTests(unittest.TestCase):
    def test_index_sample_repo(self):
        idx = galaxy.build_index(SAMPLE)
        self.assertEqual(idx["component_count"], 3)
        self.assertEqual(idx["categories"], {"Buttons": 2, "loaders": 1})
        self.assertEqual(idx["tech_counts"], {"css": 2, "tailwind": 1})
        by_file = {c["file"]: c for c in idx["components"]}
        btn = by_file[CSS_BUTTON]
        self.assertEqual(btn["author"], "0x-Sarthak")
        self.assertIn("hover", btn["tags"])
        self.assertEqual(btn["tech"], "css")
        self.assertTrue(btn["signals"]["hover"])
        self.assertTrue(btn["signals"]["motion"])
        tw = by_file[TW_BUTTON]
        self.assertEqual(tw["author"], "0x3ther")
        self.assertEqual(tw["tech"], "tailwind")
        self.assertTrue(tw["signals"]["tailwind"])
        self.assertTrue(tw["signals"]["focus_style"])
        self.assertTrue(tw["signals"]["motion"])
        self.assertFalse(tw["signals"]["reduced_motion"])
        loader = by_file[LOADER]
        self.assertTrue(loader["signals"]["reduced_motion_empty"])
        self.assertFalse(loader["signals"]["reduced_motion"])
        self.assertGreater(loader["signals"]["type_selector_count"], 0)
        self.assertEqual(loader["signals"]["keyframes_count"], 2)

    def test_index_is_deterministic(self):
        a = json.dumps(galaxy.build_index(SAMPLE), sort_keys=True)
        b = json.dumps(galaxy.build_index(SAMPLE), sort_keys=True)
        self.assertEqual(a, b)

    def test_sha256_is_raw_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            raw = b"\xef\xbb\xbf<!-- From Uiverse.io by t - Tags: x -->\n<div class=\"a\"></div>\r\n"
            repo = make_repo(Path(td), {"Buttons/bom.html": raw})
            idx = galaxy.build_index(repo)
            self.assertEqual(idx["components"][0]["sha256"],
                             hashlib.sha256(raw).hexdigest())
            self.assertEqual(idx["components"][0]["bytes"], len(raw))

    def test_search_filters_and_ranks(self):
        args = type("A", (), {
            "index": None, "repo": str(SAMPLE), "query": "button tailwind",
            "category": None, "tech": None, "tag": None, "motion": False,
            "safe": False, "limit": 5, "json": True,
        })()
        buf = StringIO()
        with redirect_stdout(buf):
            galaxy.cmd_search(args)
        rows = json.loads(buf.getvalue())
        self.assertTrue(rows)
        self.assertEqual(rows[0]["file"], TW_BUTTON)
        args.query = "hover"
        args.tech = "css"
        buf = StringIO()
        with redirect_stdout(buf):
            galaxy.cmd_search(args)
        rows = json.loads(buf.getvalue())
        self.assertEqual([r["file"] for r in rows], [CSS_BUTTON])

    def test_search_query_must_match_all_tokens(self):
        idx = galaxy.build_index(SAMPLE)
        score, _ = galaxy.score_component(
            next(c for c in idx["components"] if c["file"] == CSS_BUTTON),
            ["button", "nonexistent-token"],
        )
        self.assertEqual(score, 0)


class ClassifierTests(unittest.TestCase):
    def test_pure_css_block_class_not_tailwind(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "loaders/x.html": (
                    "<!-- From Uiverse.io by t - Tags: loader -->\n"
                    "<div class=\"block flex\"></div>\n"
                    "<style>.block{display:block}.flex{display:flex}</style>"
                )
            })
            idx = galaxy.build_index(repo)
            comp = idx["components"][0]
            self.assertEqual(comp["tech"], "css")
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "loaders/x.html", out, prefix="ui"))
            self.assertIn(".ui-scope .ui-block", (out / "component.css").read_text(encoding="utf-8"))

    def test_tailwind_focus_and_motion_from_classes(self):
        idx = galaxy.build_index(SAMPLE)
        tw = next(c for c in idx["components"] if c["file"] == TW_BUTTON)
        res = galaxy.audit_component(SAMPLE, SAMPLE / TW_BUTTON)
        self.assertTrue(tw["signals"]["focus_style"])
        self.assertNotIn("focus-style-missing", res["warnings"])
        self.assertIn("reduced-motion-missing", res["warnings"])


class AuditTests(unittest.TestCase):
    def test_audit_css_button_warnings(self):
        res = galaxy.audit_component(SAMPLE, SAMPLE / CSS_BUTTON)
        self.assertTrue(res["ok"])
        self.assertIn("focus-style-missing", res["warnings"])
        self.assertIn("reduced-motion-missing", res["warnings"])
        self.assertEqual(res["author"], "0x-Sarthak")

    def test_audit_loader_flags_type_and_keyframes(self):
        res = galaxy.audit_component(SAMPLE, SAMPLE / LOADER)
        self.assertIn("reduced-motion-empty", res["warnings"])
        self.assertNotIn("reduced-motion-missing", res["warnings"])
        self.assertIn("type-selectors-present=4", res["warnings"])
        self.assertIn("keyframes-global=2", res["warnings"])

    def test_audit_detects_js_external_and_a11y(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td), {
                "Buttons/bad.html": (
                    '<img src="https://example.com/a.png">\n'
                    '<button onclick="go()"></button>\n'
                    '<style>.x{color:red} .x:hover{color:blue}</style>\n'
                    '<script>function go(){}</script>\n'
                )
            })
            res = galaxy.audit_component(repo, repo / "Buttons/bad.html")
            joined = " ".join(res["warnings"])
            self.assertIn("js-present", joined)
            self.assertIn("external-assets=1", joined)
            self.assertIn("a11y-name-missing=button", joined)
            self.assertIn("img-without-alt=1", joined)
            self.assertIn("focus-style-missing", joined)
            self.assertIn("reduced-motion-missing", joined)

    def test_audit_unbalanced_css_is_error(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td), {
                "loaders/broken.html": "<style>.a{color:red</style><div></div>"
            })
            res = galaxy.audit_component(repo, repo / "loaders/broken.html")
            self.assertFalse(res["ok"])
            self.assertIn("css-braces-unbalanced", res["errors"])

    def test_audit_style_contains_markup_is_error(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td), {
                "loaders/markup.html": "<div class=x></div><style>body{color:red}\n<!doctype html><html></html></style>"
            })
            res = galaxy.audit_component(repo, repo / "loaders/markup.html")
            self.assertIn("style-contains-markup", res["errors"])

    def test_reduced_motion_edge_cases(self):
        base = "<button class=\"x\">Hi</button><style>.x:hover{color:red}%s</style>"
        cases = {
            "comment-only": "@media (prefers-reduced-motion: reduce){/* none */}",
            "empty-plus-real": (
                "@media (prefers-reduced-motion: reduce){}"
                "@media (prefers-reduced-motion: reduce){.x{transition:none}}"
            ),
            "no-preference": "@media (prefers-reduced-motion: no-preference){.x{transition:none}}",
        }
        for name, block in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                repo = make_repo(Path(td), {
                    "Buttons/r.html": "<!-- From Uiverse.io by t - Tags: x -->\n"
                    + (base % block)
                })
                res = galaxy.audit_component(repo, repo / "Buttons/r.html")
                if name == "comment-only":
                    self.assertIn("reduced-motion-empty", res["warnings"])
                elif name == "empty-plus-real":
                    self.assertNotIn("reduced-motion-empty", res["warnings"])
                    self.assertNotIn("reduced-motion-missing", res["warnings"])
                else:
                    self.assertIn("reduced-motion-no-preference", res["warnings"])

    def test_cli_audit_exit_codes(self):
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "audit", "--repo", str(SAMPLE),
             "--file", LOADER, "--strict"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(r.returncode, 2)
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "audit", "--repo", str(SAMPLE),
             "--file", CSS_BUTTON],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(r.returncode, 0)


class ExtractTests(unittest.TestCase):
    def test_extract_css_with_prefix(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                self.assertEqual(galaxy.cmd_extract(
                    extract_args(SAMPLE, CSS_BUTTON, out, prefix="ui")), 0)
            html = (out / "component.html").read_text(encoding="utf-8")
            css = (out / "component.css").read_text(encoding="utf-8")
            notice = (out / "NOTICE.txt").read_text(encoding="utf-8")
            manifest = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertIn('class="ui-scope"', html)
            self.assertIn('class="ui-cta"', html)
            self.assertNotIn('class="cta"', html)
            self.assertIn(".ui-scope .ui-cta", css)
            self.assertIn(".ui-scope .ui-cta:hover:before", css)
            self.assertNotIn("\n.cta ", css)
            self.assertIn("MIT License", notice)
            self.assertIn("0x-Sarthak", notice)
            self.assertEqual(manifest["scoped_classes"], 1)
            self.assertEqual(manifest["scope_wrapper"], "ui-scope")
            self.assertEqual(manifest["scope_wrapper_mode"], "contents")
            self.assertTrue(manifest["scoping_complete"])
            self.assertTrue((out / "preview.html").is_file())
            self.assertEqual(manifest["source_sha256"],
                             hashlib.sha256((SAMPLE / CSS_BUTTON).read_bytes()).hexdigest())

    def test_extract_loader_scopes_type_selectors_and_keyframes(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(
                    SAMPLE, LOADER, out, prefix="ui",
                    accept_warn="reduced-motion-empty"))
            css = (out / "component.css").read_text(encoding="utf-8")
            html = (out / "component.html").read_text(encoding="utf-8")
            manifest = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertIn(".ui-scope figure", css)
            self.assertIn(".ui-scope figure > *", css)
            self.assertIn("@keyframes ui-spin", css)
            self.assertIn("@keyframes ui-diamonds", css)
            self.assertNotIn("@keyframes spin", css)
            self.assertIn("animation: ui-spin", css)
            self.assertIn("animation: ui-diamonds", css)
            self.assertIn('class="ui-scope"', html)
            self.assertEqual(manifest["scoped_classes"], 0)
            self.assertEqual(manifest["scope_wrapper"], "ui-scope")
            self.assertEqual(manifest["scope_wrapper_mode"], "contents")
            self.assertTrue(manifest["scoping_complete"])
            self.assertIn("reduced-motion-empty", manifest["accepted_warnings"])
            self.assertEqual(manifest["unaccepted_warnings"], [])
            self.assertTrue(any(w.startswith("type-selectors-present")
                                for w in manifest["resolved_warnings"]))

    def test_extract_strict_refuses_unaccepted_warning(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with self.assertRaises(galaxy.CliError):
                galaxy.cmd_extract(extract_args(SAMPLE, LOADER, out, prefix="ui",
                                                strict=True))
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(
                    SAMPLE, LOADER, out, prefix="ui", strict=True,
                    accept_warn="reduced-motion-empty"))
            self.assertTrue((out / "extract.json").is_file())

    def test_extract_tailwind_refuses_prefix(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(SAMPLE, TW_BUTTON, out, prefix="ui"))
            self.assertIn("refusing --prefix", str(ctx.exception))

    def test_extract_tailwind_preview_notes_build(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(SAMPLE, TW_BUTTON, out,
                                                with_tailwind_cdn=True))
            preview = (out / "preview.html").read_text(encoding="utf-8")
            manifest = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertIn("cdn.tailwindcss.com", preview)
            self.assertTrue(manifest["tailwind_preview_cdn"])
            self.assertFalse((out / "component.css").exists())

    def test_extract_js_requires_flag_and_cleans_stale(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/jsbtn.html": (
                    "<!-- From Uiverse.io by tester - Tags: button -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>\n"
                    "<style>.b{color:red} .b:hover{color:blue}</style>\n"
                    "<script>console.log('x')</script>\n"
                )
            })
            out = Path(td) / "out"
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(repo, "Buttons/jsbtn.html", out))
            self.assertIn("--allow-js", str(ctx.exception))
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/jsbtn.html", out,
                                                allow_js=True))
            self.assertTrue((out / "component.js").is_file())
            self.assertIn("console.log", (out / "preview.html").read_text(encoding="utf-8"))
            # A refused re-extraction must NOT destroy the previous good output.
            with self.assertRaises(galaxy.CliError):
                galaxy.cmd_extract(extract_args(repo, "Buttons/jsbtn.html", out))
            self.assertTrue((out / "component.js").is_file())
            self.assertTrue((out / "component.html").is_file())
            # Using the folder for a different component is refused and preserves files.
            with self.assertRaises(galaxy.CliError) as ctx2:
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out))
            self.assertIn("another component", str(ctx2.exception))
            self.assertTrue((out / "component.js").is_file())
            # A successful same-source re-extract removes stale tool-owned outputs.
            with tempfile.TemporaryDirectory() as td2:
                out2 = Path(td2) / "out"
                with redirect_stdout(StringIO()):
                    galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out2,
                                                    prefix="ui"))
                stale = out2 / "component.js"
                stale.write_text("// Uiverse Galaxy component: stale\n", encoding="utf-8")
                with redirect_stdout(StringIO()):
                    galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out2,
                                                    prefix="ui"))
                self.assertFalse(stale.exists())

    def test_extract_tech_override_requires_force_and_flags_tailwind(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o"
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(SAMPLE, TW_BUTTON, out,
                                                prefix="ui", tech="css"))
            self.assertIn("--force-tech", str(ctx.exception))
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(SAMPLE, TW_BUTTON, out,
                                                prefix="ui", tech="css",
                                                force_tech=True))
            manifest = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["tech_override"])
            self.assertTrue(manifest["force_tech"])
            self.assertFalse(manifest["scoping_complete"])
            self.assertTrue(manifest["tailwind_classes_renamed"])
            self.assertTrue(any(w.startswith("tailwind-classes-renamed")
                                for w in manifest["warnings"]))

    def test_extract_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(SAMPLE, "../../SKILL.md",
                                                Path(td) / "o"))
            self.assertIn("refusing path outside repo", str(ctx.exception))
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(
                    SAMPLE, str(Path(td) / "abs.html"), Path(td) / "o"))
            self.assertIn("refusing path outside repo", str(ctx.exception))

    def test_scope_css_handles_braces_inside_strings(self):
        css = (
            "@keyframes glitch { 55% { content: \"\\;1}]\"; } 80% { content: \"{0%\"; } }\n"
            ".btn, .btn:hover { color: red; animation: glitch 1s; }\n"
            "@media (min-width: 1px) { .btn span { content: \"{\"; } }\n"
        )
        out = galaxy.scope_css(css, {"btn": "ui-btn"}, "ui")
        self.assertIn(".ui-scope .ui-btn, .ui-scope .ui-btn:hover", out)
        self.assertIn(".ui-scope .ui-btn span", out)
        self.assertIn("@keyframes ui-glitch", out)
        self.assertIn("animation: ui-glitch 1s", out)
        opens, closes = galaxy.css_brace_balance(out)
        self.assertEqual(opens, closes)
        self.assertIn('content: "\\;1}]"', out)

    def test_scope_css_import_and_root(self):
        css = "@import url('https://fonts.googleapis.com/x.css');\n:root{--a:1}\n.btn{x:1}"
        out = galaxy.scope_css(css, {"btn": "ui-btn"}, "ui")
        self.assertIn("https://fonts.googleapis.com/x.css", out)
        self.assertIn(".ui-scope{--a:1}", out)
        self.assertIn(".ui-scope .ui-btn{x:1}", out)

    def test_prefix_validation(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(galaxy.CliError):
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, Path(td) / "o",
                                                prefix="Bad Prefix"))

    def test_cli_extract_exit_code_2(self):
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run(
                [sys.executable, str(SCRIPT), "extract", "--repo", str(SAMPLE),
                 "--file", TW_BUTTON, "--out", str(Path(td) / "out"),
                 "--prefix", "ui"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r.returncode, 2)
            self.assertIn("refusing --prefix", r.stderr)


class FetchRepoTests(unittest.TestCase):
    @staticmethod
    def _load():
        spec = importlib.util.spec_from_file_location("fetch_repo", SKILL_DIR / "scripts" / "fetch_repo.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_offline_failure_and_valid_cache(self):
        fetch_repo = self._load()
        script = SKILL_DIR / "scripts" / "fetch_repo.py"
        help_run = subprocess.run([sys.executable, str(script), "--help"],
                                  capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(help_run.returncode, 0)
        with tempfile.TemporaryDirectory() as td:
            offline = subprocess.run(
                [sys.executable, str(script), "--offline", "--dest", str(Path(td) / "missing")],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(offline.returncode, 2)
            self.assertIn("no valid cache", offline.stderr)

            dest = Path(td) / "cache"
            dest.mkdir()
            for category in fetch_repo.CATEGORIES:
                (dest / category).mkdir()
            for index in range(fetch_repo.EXPECTED_HTML):
                (dest / "Buttons" / ("x%04d.html" % index)).write_bytes(b"<div></div>")
            (dest / "LICENSE").write_text("MIT License\n", encoding="utf-8")
            marker = {"repo": fetch_repo.REPO, "commit": fetch_repo.COMMIT}
            (dest / ".galaxy-fetch.json").write_text(json.dumps(marker), encoding="utf-8")

            ok = subprocess.run(
                [sys.executable, str(script), "--offline", "--dest", str(dest), "--json"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)
            payload = json.loads(ok.stdout)
            self.assertTrue(payload["cached"])
            self.assertEqual(payload["html_files"], fetch_repo.EXPECTED_HTML)

            path_run = subprocess.run(
                [sys.executable, str(script), "--offline", "--dest", str(dest), "--path"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(path_run.returncode, 0)
            self.assertEqual(path_run.stdout.strip(), str(dest))


if __name__ == "__main__":
    unittest.main(verbosity=2)
