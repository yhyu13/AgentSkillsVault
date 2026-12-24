#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests (Rounds 3-7): scoping verification, edge cases, gates."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from unittest import mock
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_DIR / "scripts" / "galaxy.py"
SAMPLE = SKILL_DIR / "examples" / "galaxy-sample"
CSS_BUTTON = "Buttons/0x-Sarthak_hungry-penguin-30.html"
TW_BUTTON = "Buttons/0x3ther_afraid-eagle-38.html"
LOADER = "loaders/VashonG_spicy-crab-68.html"

spec = importlib.util.spec_from_file_location("galaxy3", SCRIPT)
galaxy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(galaxy)


def make_repo(root: Path, files: dict) -> Path:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def extract_args(repo, file, out, **kw):
    base = dict(repo=str(repo), file=file, out=str(out), prefix=None,
                allow_js=False, with_tailwind_cdn=False, tech=None,
                force_tech=False, strict=False, accept_warn="", json=True)
    base.update(kw)
    return type("A", (), base)()


class Round3RegressionTests(unittest.TestCase):
    def test_body_html_uppercase_and_root_scoping(self):
        css = (
            "BODY{display:flex;background:#123;min-height:100vh}"
            " HTML body .x{color:red} :root{--a:1}"
        )
        out = galaxy.scope_css(css, {"x": "ui-x"}, "ui")
        self.assertIn(".ui-scope{display:flex", out)
        self.assertIn(".ui-scope .ui-x{color:red}", out)
        self.assertIn(".ui-scope{--a:1}", out)
        self.assertNotIn("BODY", out)
        self.assertNotIn("HTML", out)
        self.assertEqual(galaxy.verify_scoped_css(out, "ui"), [])

    def test_extract_body_rules_override_contents_and_wrapper_has_no_inline_style(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/canvas.html": (
                    "<!-- From Uiverse.io by tester - Tags: button -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>\n"
                    "<style>body{display:flex;background:#123;min-height:100vh}"
                    ".b{color:red} .b:hover{color:blue}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/canvas.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            html = (out / "component.html").read_text(encoding="utf-8")
            body_rule = ".ui-scope{display:flex;background:#123;min-height:100vh}"
            self.assertIn(body_rule, css)
            # A component with body/html/:root rules gets a real block canvas,
            # not display:contents, so paint/box declarations are not inert.
            self.assertNotIn("display: contents", css)
            self.assertIn('<div class="ui-scope">', html)
            self.assertNotIn('style="display: contents"', html)

    def test_body_background_gets_block_canvas_and_plain_component_gets_contents(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Cards/bg.html": (
                    "<!-- From Uiverse.io by t - Tags: card -->\n"
                    "<div class=\"card\">x</div>"
                    "<style>body{background:#123;min-height:100vh}"
                    ".card{color:red}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Cards/bg.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn(".ui-scope{background:#123;min-height:100vh}", css)
            self.assertNotIn("display: contents", css)
            out2 = Path(td) / "out2"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out2,
                                                prefix="ui"))
            css2 = (out2 / "component.css").read_text(encoding="utf-8")
            self.assertIn(".ui-scope{display: contents;}", css2)

    def test_inline_style_animation_reference_rewritten(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/anim.html": (
                    "<!-- From Uiverse.io by tester - Tags: button -->\n"
                    "<button class=\"b\" type=\"button\" "
                    "style=\"animation: spin 2s infinite\">Hi</button>\n"
                    "<style>@keyframes spin{to{transform:rotate(1turn)}}"
                    ".b{color:red}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/anim.html", out,
                                                prefix="ui"))
            html = (out / "component.html").read_text(encoding="utf-8")
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn("animation: ui-spin 2s infinite", html)
            self.assertIn("@keyframes ui-spin", css)

    def test_unclosed_style_is_error_and_extract_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/bad.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\">Hi</button><style>.b{color:red}"
                )
            })
            res = galaxy.audit_component(repo, repo / "Buttons/bad.html")
            self.assertIn("style-unclosed", res["errors"])
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(repo, "Buttons/bad.html",
                                                Path(td) / "out"))
            self.assertIn("unclosed", str(ctx.exception))

    def test_own_transition_class_not_tailwind_motion(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Cards/x.html": (
                    "<!-- From Uiverse.io by t - Tags: card -->\n"
                    "<div class=\"transition-box\"></div>"
                    "<style>.transition-box{display:block}</style>"
                )
            })
            idx = galaxy.build_index(repo)
            comp = idx["components"][0]
            self.assertEqual(comp["tech"], "css")
            self.assertFalse(comp["signals"]["motion"])
            res = galaxy.audit_component(repo, repo / "Cards/x.html")
            self.assertNotIn("reduced-motion-missing", res["warnings"])

    def test_accept_warn_exact_and_unknown_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(
                    SAMPLE, LOADER, out, prefix="ui", strict=True,
                    accept_warn="reduced-motion"))
            self.assertIn("unknown --accept-warn", str(ctx.exception))
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(
                    SAMPLE, LOADER, out, prefix="ui", strict=True,
                    accept_warn="reduced-motion-empty"))

    def test_element_ids_and_id_refs_are_gated(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/id.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" id=\"go\">Hi</button>"
                    "<style>#go{color:red} .b:hover{color:blue}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/id.html", out,
                                                prefix="ui"))
            manifest = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            joined = " ".join(manifest["warnings"])
            self.assertIn("id-selectors-present=1", joined)
            self.assertIn("element-ids-present=1", joined)
            self.assertFalse(manifest["scoping_complete"])

    def test_index_load_errors_are_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            with self.assertRaises(galaxy.CliError):
                galaxy.load_index_file(str(td / "missing.json"))
            bad = td / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            with self.assertRaises(galaxy.CliError):
                galaxy.load_index_file(str(bad))
            stale = td / "stale.json"
            stale.write_text(json.dumps({"schema": 1, "components": []}),
                             encoding="utf-8")
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.load_index_file(str(stale))
            self.assertIn("stale", str(ctx.exception).lower())

    def test_foreign_notice_not_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            out.mkdir()
            own = out / "NOTICE.txt"
            own.write_text("my project notice", encoding="utf-8")
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out,
                                                prefix="ui"))
            self.assertIn("non-tool file", str(ctx.exception))
            self.assertEqual(own.read_text(encoding="utf-8"), "my project notice")

    def test_js_with_prefix_warns_reference_not_rewritten(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/js.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>.b{color:red}</style>"
                    "<script>document.querySelector('.b')</script>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/js.html", out,
                                                prefix="ui", allow_js=True))
            manifest = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertIn("js-not-rewritten", manifest["warnings"])
            self.assertFalse(manifest["scoping_complete"])
            self.assertIn("document.querySelector('.b')",
                          (out / "component.js").read_text(encoding="utf-8"))

    def test_comment_text_does_not_suppress_focus_warning(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/c.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>/* focus ring removed; no transition here */"
                    ".b{color:red} .b:hover{color:blue}</style>"
                )
            })
            res = galaxy.audit_component(repo, repo / "Buttons/c.html")
            self.assertIn("focus-style-missing", res["warnings"])
            self.assertNotIn("external-assets=1", " ".join(res["warnings"]))


class Round4RegressionTests(unittest.TestCase):
    def test_import_stays_before_base_rule(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/imp.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>@import url('https://fonts.googleapis.com/css2?family=X');"
                    ".b{color:red} .b:hover{color:blue}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/imp.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn("@import", css)
            self.assertIn(".ui-scope{display: contents;}", css)
            self.assertLess(css.index("@import"), css.index(".ui-scope{display: contents;}"))
            self.assertLess(css.index(".ui-scope{display: contents;}"),
                            css.index(".ui-scope .ui-b"))

    def test_root_vars_only_uses_contents_and_body_uses_block(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Cards/vars.html": (
                    "<!-- From Uiverse.io by t - Tags: card -->\n"
                    "<div class=\"card\">x</div>"
                    "<style>:root{--a:1}.card{color:red}</style>"
                ),
                "Cards/body.html": (
                    "<!-- From Uiverse.io by t - Tags: card -->\n"
                    "<div class=\"card\">x</div>"
                    "<style>body{background:#123}.card{color:red}</style>"
                ),
            })
            out1 = Path(td) / "out1"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Cards/vars.html", out1,
                                                prefix="ui"))
            m1 = json.loads((out1 / "extract.json").read_text(encoding="utf-8"))
            self.assertEqual(m1["scope_wrapper_mode"], "contents")
            self.assertIn("display: contents", (out1 / "component.css").read_text(encoding="utf-8"))
            out2 = Path(td) / "out2"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Cards/body.html", out2,
                                                prefix="ui"))
            m2 = json.loads((out2 / "extract.json").read_text(encoding="utf-8"))
            self.assertEqual(m2["scope_wrapper_mode"], "block")
            self.assertNotIn("display: contents",
                             (out2 / "component.css").read_text(encoding="utf-8"))

    def test_verify_scoped_css_negative_cases(self):
        bad = galaxy.verify_scoped_css(".leak{color:red} @keyframes spin{to{}}",
                                       "ui", kf_map={"spin": "ui-spin"},
                                       markup="<div style='animation: spin 1s'></div>")
        joined = " | ".join(bad)
        self.assertIn(".leak", joined)
        self.assertIn("@keyframes spin", joined)
        self.assertIn("leftover-keyframe:spin", joined)

    def test_starting_style_scoped_and_unknown_at_rule_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/ss.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>@starting-style{.b{opacity:0}}.b{opacity:1}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/ss.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn(".ui-scope .ui-b{opacity:0}", css)
            repo2 = make_repo(Path(td) / "repo2", {
                "Buttons/unk.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>@foo{.b{color:red}}.b{color:blue}</style>"
                )
            })
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(repo2, "Buttons/unk.html",
                                                Path(td) / "out2", prefix="ui"))
            self.assertIn("scoping verification failed", str(ctx.exception))

    def test_keyframe_indirection_custom_property_rewritten(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/kv.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>:root{--anim:spin} @keyframes spin{to{transform:rotate(1turn)}}"
                    ".b{animation:var(--anim) 1s}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/kv.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn("--anim:ui-spin", css)
            self.assertIn("@keyframes ui-spin", css)
            self.assertNotIn("--anim:spin", css)

    def test_attribute_values_not_corrupted(self):
        css = '[data-x="body"] .btn > [class*=".cta"] { color: red; }'
        out = galaxy.scope_css(css, {"btn": "ui-btn", "cta": "ui-cta"}, "ui")
        self.assertIn('.ui-scope [data-x="body"] .ui-btn > [class*=".cta"]', out)
        self.assertNotIn('data-x=".ui-scope"', out)

    def test_class_named_scope_does_not_collide_with_wrapper(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/sc.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"scope\" type=\"button\">Hi</button>"
                    "<style>.scope{color:red}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/sc.html", out,
                                                prefix="ui"))
            html = (out / "component.html").read_text(encoding="utf-8")
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn('<div class="ui-scope">', html)
            self.assertIn("ui-scope-el", html)
            self.assertIn(".ui-scope .ui-scope-el", css)

    def test_unquoted_class_attr_is_scoped(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/uq.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=b type=button>Hi</button>"
                    "<style>.b{color:red}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/uq.html", out,
                                                prefix="ui"))
            html = (out / "component.html").read_text(encoding="utf-8")
            self.assertIn("class=ui-b", html)
            self.assertNotIn("class=b", html)

    def test_force_tech_without_tech_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON,
                                                Path(td) / "o",
                                                force_tech=True))
            self.assertIn("requires --tech", str(ctx.exception))

    def test_comment_markup_and_string_signals_do_not_false_trigger(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/cm.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>/* paste under <html> */ .b{color:red;content:\"transition:\"}"
                    " .b:focus{color:blue} @media (prefers-reduced-motion:reduce){.b{transition:none}}</style>"
                )
            })
            res = galaxy.audit_component(repo, repo / "Buttons/cm.html")
            self.assertEqual(res["errors"], [])
            self.assertNotIn("reduced-motion-missing", res["warnings"])


class Round5RegressionTests(unittest.TestCase):
    def test_nested_css_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/nest.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>.b{color:red;.inner{color:blue}}</style>"
                )
            })
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(repo, "Buttons/nest.html",
                                                Path(td) / "out", prefix="ui"))
            self.assertIn("scoping verification failed", str(ctx.exception))

    def test_mixed_tech_gets_requires_tailwind_build_and_manifest_info(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/mix.html": (
                    "<!-- From Uiverse.io by t - Tags: button -->\n"
                    "<button class=\"b flex\" type=\"button\">Hi</button>"
                    "<style>.b{color:red} .b:hover{color:blue}</style>"
                )
            })
            audit = galaxy.audit_component(repo, repo / "Buttons/mix.html")
            self.assertEqual(audit["tech"], "mixed")
            self.assertIn("requires-tailwind-build", audit["warnings"])
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/mix.html", out))
            m = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertIn("requires-tailwind-build", m["warnings"])
            self.assertIn("css-unscoped", m["warnings"])
            self.assertIn("mixed css+tailwind: verify both layers in host", m["info"])

    def test_tech_override_without_prefix_keeps_tailwind_warning_unresolved(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(SAMPLE, TW_BUTTON, out,
                                                tech="css", force_tech=True))
            m = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertIn("requires-tailwind-build", m["warnings"])
            self.assertNotIn("requires-tailwind-build", m["resolved_warnings"])
            self.assertFalse(m["scoping_complete"])

    def test_unreferenced_custom_property_and_strings_not_rewritten(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/cp.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>:root{--label:spin;--anim:spin}"
                    "@keyframes spin{to{transform:rotate(1turn)}}"
                    ".b{--note:spin;content:\"animation: spin\";"
                    "animation:var(--anim) 1s}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/cp.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn("--label:spin", css)
            self.assertIn("--note:spin", css)
            self.assertIn('content:"animation: spin"', css)
            self.assertIn("--anim:ui-spin", css)
            self.assertIn("@keyframes ui-spin", css)

    def test_charset_stays_first_before_attribution_header(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/cs.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>@charset \"UTF-8\"; .b{color:red}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/cs.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertTrue(css.startswith('@charset "UTF-8";'))
            self.assertIn("Uiverse Galaxy component:", css)
            # Re-extracting a @charset component into the same out must work.
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/cs.html", out,
                                                prefix="ui"))
            self.assertTrue((out / "component.css").is_file())

    def test_leading_dash_keyframe_is_renamed(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/dash.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>@keyframes -spin{to{transform:rotate(1turn)}}"
                    ".b{animation: -spin 1s}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/dash.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn("@keyframes ui--spin", css)
            self.assertIn("animation: ui--spin 1s", css)

    def test_id_selector_in_attribute_value_not_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/a.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<a class=\"b\" href=\"#top\">Hi</a>"
                    "<style>a[href=\"#top\"]{color:red}.b{color:blue}</style>"
                )
            })
            res = galaxy.audit_component(repo, repo / "Buttons/a.html")
            self.assertFalse(any(w.startswith("id-selectors-present")
                                 for w in res["warnings"]))

    def test_failed_swap_restores_previous_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out,
                                                prefix="ui"))
            before = (out / "component.html").read_text(encoding="utf-8")
            real_move = galaxy.shutil.move
            state = {"failed": False}

            def flaky_move(src, dst):
                if (not state["failed"] and Path(dst).parent == out
                        and Path(dst).name == "preview.html"):
                    state["failed"] = True
                    raise OSError("simulated disk error")
                return real_move(src, dst)

            with mock.patch.object(galaxy.shutil, "move", side_effect=flaky_move):
                with self.assertRaises(OSError):
                    galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out,
                                                    prefix="ui"))
            self.assertEqual((out / "component.html").read_text(encoding="utf-8"), before)
            self.assertTrue((out / "preview.html").is_file())


class Round6RegressionTests(unittest.TestCase):
    def test_transitive_custom_property_keyframes_rewritten_and_verified(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/tv.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>:root{--a:var(--b);--b:spin}"
                    "@keyframes spin{to{transform:rotate(1turn)}}"
                    ".b{animation:var(--a) 1s}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/tv.html", out,
                                                prefix="ui"))
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn("--b:ui-spin", css)
            self.assertIn("--a:var(--b)", css)
            self.assertIn("@keyframes ui-spin", css)

    def test_media_not_reduced_motion_is_not_effective(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/nm.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>.b:hover{color:red}"
                    "@media not (prefers-reduced-motion: reduce){.b{transition:none}}"
                    ".b:focus{outline:2px solid blue}</style>"
                )
            })
            res = galaxy.audit_component(repo, repo / "Buttons/nm.html")
            self.assertNotIn("reduced-motion-missing", res["warnings"])
            self.assertFalse(res["signals"]["reduced_motion"])

    def test_out_inside_repo_refused(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/a.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\">Hi</button>"
                    "<style>.b{color:red}</style>"
                )
            })
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(repo, "Buttons/a.html",
                                                repo / "out", prefix="ui"))
            self.assertIn("inside the galaxy repo", str(ctx.exception))


class Round7RegressionTests(unittest.TestCase):
    def test_inline_custom_property_referenced_by_css_animation_rewritten(self):
        with tempfile.TemporaryDirectory() as td:
            repo = make_repo(Path(td) / "repo", {
                "Buttons/iv.html": (
                    "<!-- From Uiverse.io by t - Tags: x -->\n"
                    "<button class=\"b\" type=\"button\" style=\"--k: spin\">Hi</button>"
                    "<style>@keyframes spin{to{transform:rotate(1turn)}}"
                    ".b{animation:var(--k) 1s}</style>"
                )
            })
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(repo, "Buttons/iv.html", out,
                                                prefix="ui"))
            html = (out / "component.html").read_text(encoding="utf-8")
            css = (out / "component.css").read_text(encoding="utf-8")
            self.assertIn("--k: ui-spin", html)
            self.assertIn("@keyframes ui-spin", css)

    def test_css_without_prefix_emits_css_unscoped_warning(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            with redirect_stdout(StringIO()):
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out))
            m = json.loads((out / "extract.json").read_text(encoding="utf-8"))
            self.assertIn("css-unscoped", m["warnings"])
            self.assertFalse(m["scoping_complete"])
            out2 = Path(td) / "out2"
            with self.assertRaises(galaxy.CliError) as ctx:
                galaxy.cmd_extract(extract_args(SAMPLE, CSS_BUTTON, out2,
                                                strict=True))
            self.assertIn("css-unscoped", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
