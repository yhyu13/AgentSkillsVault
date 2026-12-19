# -*- coding: utf-8 -*-
import sys

sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import audit  # noqa: E402

BASE_CSS = (
    ":root { --ink: oklch(22% 0.02 250); --paper: oklch(98% 0.004 250); "
    "--focus: oklch(52% 0.15 250); --font-body: \"Public Sans\", sans-serif; }\n"
    ":root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; }\n"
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
            target.write_text(content, encoding="utf-8")
        return audit.audit_paths([str(base)], **kwargs)


def audit_css(css, **kwargs):
    return run_files({"styles.css": css}, **kwargs)


def audit_html(body, css="", **kwargs):
    return run_files({"index.html": clean_page(body, css)}, **kwargs)


def rule_ids(report):
    return {finding["rule"] for finding in report["findings"]}


class FloorRuleTests(unittest.TestCase):
    def test_purple_gradient_variants(self):
        bad_css = [
            ".x { background: linear-gradient(135deg, #667eea, #764ba2); }",
            ".x { background: linear-gradient(90deg, oklch(72% 0.14 285), oklch(68% 0.12 250)); }",
            ".x { background: linear-gradient(180deg, #22d3ee 0%, #0f172a 100%); }",
            ".x { background: linear-gradient(90deg, purple, pink); }",
        ]
        for css in bad_css:
            with self.subTest(css=css):
                self.assertIn("floor-purple-gradient", rule_ids(audit_css(css)))
        good_css = [
            ".x { background: linear-gradient(90deg, #f7f4ee, #e9e0d0); }",
            ".x { background: linear-gradient(90deg, #0f1220, #1b2238); }",
            ".x { background: linear-gradient(90deg, var(--purple-brand), var(--ink)); }",
        ]
        for css in good_css:
            with self.subTest(css=css):
                self.assertNotIn("floor-purple-gradient", rule_ids(audit_css(css)))
        resolved = audit_css(":root { --a: #667eea; --b: #764ba2; } .x { background: linear-gradient(var(--a), var(--b)); }")
        self.assertIn("floor-purple-gradient", rule_ids(resolved))
        root_wins = audit_css(":root { --a: #667eea; --b: #764ba2; } [data-theme=\"dark\"] { --a: #222; --b: #333; } .x { background: linear-gradient(var(--a), var(--b)); }")
        self.assertIn("floor-purple-gradient", rule_ids(root_wins))
        dark_only = audit_css(":root { --a: #f7f4ee; --b: #e9e0d0; } [data-theme=\"dark\"] { --a: #667eea; --b: #764ba2; } .x { background: linear-gradient(var(--a), var(--b)); }")
        self.assertNotIn("floor-purple-gradient", rule_ids(dark_only))
        for css in (
            ".x { background: linear-gradient(180deg, #22d3ee, #0000); }",
            ".x { background: linear-gradient(180deg, #22d3ee, #00000000); }",
        ):
            with self.subTest(css=css):
                self.assertNotIn("floor-purple-gradient", rule_ids(audit_css(css)))
        tw = audit_html("<div class=\"bg-gradient-to-r from-purple-500 to-pink-500\">x</div>")
        self.assertIn("floor-purple-gradient", rule_ids(tw))
        tw_cyan = audit_html("<div class=\"bg-gradient-to-b from-cyan-400 to-slate-900\">x</div>")
        self.assertIn("floor-purple-gradient", rule_ids(tw_cyan))
        tw_ok = audit_html("<div class=\"bg-gradient-to-r from-amber-100 to-orange-200\">x</div>")
        self.assertNotIn("floor-purple-gradient", rule_ids(tw_ok))
        self.assertNotIn("floor-purple-gradient", rule_ids(audit_css(".x { background-image: url(\"sprite.svg#linear-gradient(#8b5cf6,#4f46e5)\"); }")))
        self.assertNotIn("floor-purple-gradient", rule_ids(audit_css(".x::before { content: \"linear-gradient(#8b5cf6,#4f46e5)\"; }")))

    def test_raw_black_white_outside_tokens(self):
        rep = audit_css(".x { color: #fff; } .y { background: #000; } .z { color: oklch(100% 0 0); } .w { color: oklch(0% 0 0); }")
        self.assertGreaterEqual(sum(1 for f in rep["findings"] if f["rule"] == "floor-raw-black-white"), 4)
        for css in (".x { color: #000f; }", ".y { color: #000000ff; }", ".z { color: #ffffffff; }"):
            with self.subTest(css=css):
                self.assertIn("floor-raw-black-white", rule_ids(audit_css(css)))
        for css in (":root { --ink: #000; --paper: #fff; }", ".x { color: #0f1220; }", ".x { background: #0000; }", ".x { color: #fff0; }"):
            with self.subTest(css=css):
                self.assertNotIn("floor-raw-black-white", rule_ids(audit_css(css)))
        self.assertIn("floor-raw-black-white", rule_ids(audit_css(".x { background: url(data:abc #000000; }")))

    def test_transition_all_and_geometry(self):
        bad = [
            ".x { transition: all .2s; }",
            ".x { transition: opacity .2s, width .2s; }",
            ".x { transition-property: left; }",
            "@keyframes k { from { width: 0; } to { width: 10px; } }",
            ".x { transition: all var(--dur); }",
        ]
        for css in bad:
            with self.subTest(css=css):
                self.assertIn("floor-transition-all", rule_ids(audit_css(css)))
        good = [
            ".x { transition: opacity .2s, transform .2s; }",
            "@keyframes k { from { transform: none; } to { transform: scale(1.1); } }",
        ]
        for css in good:
            with self.subTest(css=css):
                self.assertNotIn("floor-transition-all", rule_ids(audit_css(css)))
        tw = audit_html("<button class=\"transition-all\">Go</button>")
        self.assertIn("floor-transition-all", rule_ids(tw))

    def test_hero_vh(self):
        self.assertIn("floor-hero-vh", rule_ids(audit_css(".hero { min-height: 100vh; }")))
        self.assertIn("floor-hero-vh", rule_ids(audit_css(".banner { height: 80vh; }")))
        self.assertIn("floor-hero-vh", rule_ids(audit_html("<div style=\"min-height: 100vh\">x</div>")))
        self.assertNotIn("floor-hero-vh", rule_ids(audit_css(".hero { min-height: 100dvh; }")))
        self.assertNotIn("floor-hero-vh", rule_ids(audit_css(".hero { min-height: 100svh; }")))
        self.assertNotIn("floor-hero-vh", rule_ids(audit_css(".box { height: 40vh; }")))

    def test_overflow_x_100vw(self):
        for css in (".x { width: 100vw; }", ".x { min-width: calc(100vw - 20px); }"):
            self.assertIn("floor-overflow-x-100vw", rule_ids(audit_css(css)), css)
        self.assertIn("floor-overflow-x-100vw", rule_ids(audit_html("<div class=\"w-screen\">x</div>")))
        self.assertNotIn("floor-overflow-x-100vw", rule_ids(audit_css(".x { width: 100%; }")))
        self.assertIn("floor-overflow-x-100vw", rule_ids(audit_css(".x { left: -100vw; }")))

    def test_overflow_x_missing(self):
        bare = run_files({"index.html": "<!doctype html><html><body><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(bare))
        doc_isolation = run_files({
            "a.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }</style></head><body><button>A</button></body></html>",
            "b.html": "<!doctype html><html><body><button>B</button></body></html>",
        })
        b_rules = {f["rule"] for f in doc_isolation["findings"] if f["file"] == "b.html"}
        a_rules = {f["rule"] for f in doc_isolation["findings"] if f["file"] == "a.html"}
        self.assertIn("floor-focus-visible-missing", b_rules)
        self.assertIn("floor-overflow-x-missing", b_rules)
        self.assertNotIn("floor-focus-visible-missing", a_rules)
        self.assertNotIn("floor-overflow-x-missing", a_rules)
        shared_css = run_files({
            "styles.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
            "a.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"styles.css\"></head><body><button>A</button></body></html>",
            "b.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"styles.css\"></head><body><button>B</button></body></html>",
        })
        shared_rules = {f["rule"] for f in shared_css["findings"]}
        self.assertNotIn("floor-focus-visible-missing", shared_rules)
        self.assertNotIn("floor-overflow-x-missing", shared_rules)
        var_leak = run_files({
            "a.html": "<!doctype html><html><head><style>:root { --focus: #123456; } html, body { overflow-x: clip; } .btn:focus-visible { outline: 2px solid var(--focus); }</style></head><body><button class=\"btn\">A</button></body></html>",
            "b.html": "<!doctype html><html><head><style>html, body { overflow-x: clip; } .btn:focus-visible { outline: 2px solid var(--focus); }</style></head><body><button class=\"btn\">B</button></body></html>",
        })
        self.assertIn("floor-focus-visible-missing", {f["rule"] for f in var_leak["findings"] if f["file"] == "b.html"})
        self.assertNotIn("floor-focus-visible-missing", {f["rule"] for f in var_leak["findings"] if f["file"] == "a.html"})
        unlinked_css = run_files({
            "index.html": "<!doctype html><html><body><button>Go</button></body></html>",
            "unrelated-a.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertIn("floor-focus-visible-missing", rule_ids(unlinked_css))
        self.assertIn("floor-overflow-x-missing", rule_ids(unlinked_css))
        dup_basename = run_files({
            "a/styles.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
            "a/index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"styles.css\"></head><body><button>A</button></body></html>",
            "b/styles.css": "html, body { overflow-x: clip; } button { outline: none; }",
            "b/index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"styles.css\"></head><body><button>B</button></body></html>",
        })
        self.assertIn("floor-focus-visible-missing", {f["rule"] for f in dup_basename["findings"] if f["file"] == "b/index.html"})
        self.assertNotIn("floor-focus-visible-missing", {f["rule"] for f in dup_basename["findings"] if f["file"] == "a/index.html"})
        root_relative = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"/styles.css\"></head><body><button>Go</button></body></html>",
            "styles.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertNotIn("floor-focus-visible-missing", rule_ids(root_relative))
        self.assertNotIn("floor-overflow-x-missing", rule_ids(root_relative))
        mixed_branch_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } a:focus-visible, button { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(mixed_branch_focus))
        is_mixed_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } :is(a:focus-visible, button) { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(is_mixed_focus))
        where_mixed_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } :where(a:focus-visible, button) { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(where_mixed_focus))
        is_focus_ok = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } :is(a:focus-visible, button:focus-visible) { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(is_focus_ok))
        print_link = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"print.css\" media=\"print\"></head><body><p>x</p></body></html>",
            "print.css": "html, body { overflow-x: clip; }",
        })
        self.assertIn("floor-overflow-x-missing", rule_ids(print_link))
        alt_link = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"alternate stylesheet\" href=\"alt.css\"></head><body><button>Go</button></body></html>",
            "alt.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertIn("floor-focus-visible-missing", rule_ids(alt_link))
        self.assertIn("floor-overflow-x-missing", rule_ids(alt_link))
        dis_link = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"dis.css\" disabled></head><body><button>Go</button></body></html>",
            "dis.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertIn("floor-focus-visible-missing", rule_ids(dis_link))
        per_doc_visible = run_files({
            "a.html": "<!doctype html><html><head><style>a { outline: none; } html, body { overflow-x: clip; }</style></head><body><a>Text</a></body></html>",
            "b.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } a:focus-visible { outline: 2px solid var(--x); }</style></head><body><p>x</p></body></html>",
        })
        self.assertIn("floor-focus-outline-removed", {f["rule"] for f in per_doc_visible["findings"] if f["file"] == "a.html"})
        per_doc_vars = run_files({
            "a.html": "<!doctype html><html><head><style>:root { --a: #667eea; --b: #764ba2; } html, body { overflow-x: clip; } .hero { background: linear-gradient(90deg, var(--a), var(--b)); } a:focus-visible { outline: 2px solid var(--a); }</style></head><body><p class=\"hero\">x</p></body></html>",
            "b.html": "<!doctype html><html><head><style>:root { --a: #f7f4ee; --b: #e9e0d0; } html, body { overflow-x: clip; } .hero { background: linear-gradient(90deg, var(--a), var(--b)); } a:focus-visible { outline: 2px solid var(--a); }</style></head><body><p class=\"hero\">x</p></body></html>",
        })
        self.assertIn("floor-purple-gradient", {f["rule"] for f in per_doc_vars["findings"] if f["file"] == "a.html"})
        self.assertNotIn("floor-purple-gradient", {f["rule"] for f in per_doc_vars["findings"] if f["file"] == "b.html"})
        disabled_removal = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"dis.css\" disabled><link rel=\"stylesheet\" href=\"ok.css\"></head><body><button>Go</button></body></html>",
            "dis.css": "a { outline: none; }",
            "ok.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertIn("floor-focus-outline-removed", {f["rule"] for f in disabled_removal["findings"] if f["file"] == "dis.css"})
        unlinked_removal = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"ok.css\"></head><body><button>Go</button></body></html>",
            "c.css": "a { outline: none; }",
            "ok.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertIn("floor-focus-outline-removed", {f["rule"] for f in unlinked_removal["findings"] if f["file"] == "c.css"})
        encoded_link = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"/my%20styles.css\"></head><body><button>Go</button></body></html>",
            "my styles.css": ":root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertNotIn("floor-focus-visible-missing", rule_ids(encoded_link))
        self.assertNotIn("floor-overflow-x-missing", rule_ids(encoded_link))
        disabled_controls = run_files({"index.html": "<!doctype html><html><head><style>html, body { overflow-x: clip; }</style></head><body><button disabled>Go</button><input disabled><fieldset disabled><button>In</button></fieldset></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(disabled_controls))
        legend_control = run_files({"index.html": "<!doctype html><html><head><style>html, body { overflow-x: clip; }</style></head><body><fieldset disabled><legend><button>Legend</button></legend><button>In</button></fieldset></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(legend_control))
        html_only = run_files({"index.html": "<!doctype html><html><head><style>html { overflow-x: clip; }</style></head><body><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(html_only))
        visible_x = run_files({"index.html": "<!doctype html><html><head><style>html, body { overflow: visible hidden; }</style></head><body><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(visible_x))
        qualifier_miss = run_files({"index.html": "<!doctype html><html><head><style>html.unrelated, body.unrelated { overflow-x: clip; }</style></head><body><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(qualifier_miss))
        qualifier_hit = run_files({"index.html": "<!doctype html><html class=\"unrelated\"><head><style>html.unrelated, body.unrelated { overflow-x: clip; }</style></head><body class=\"unrelated\"><p>x</p></body></html>"})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(qualifier_hit))
        good = run_files({"index.html": clean_page("<p>ok</p>")})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(good))
        alt = run_files({"index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"a.css\"></head><body><p>x</p></body></html>", "a.css": ":root, body { overflow: hidden; }"})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(alt))
        fragment = run_files({"frag.html": "<div>x</div>", "a.css": "body { color: var(--ink); }"})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(fragment))
        tailwind = run_files({"index.html": "<!doctype html><html class=\"overflow-x-clip\"><body class=\"overflow-hidden\"><p>x</p></body></html>"})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(tailwind))
        tw_arbitrary = run_files({"index.html": "<!doctype html><html class=\"overflow-x-[clip]\"><body class=\"overflow-x-hidden\"><p>x</p></body></html>"})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(tw_arbitrary))
        tw_partial = run_files({"index.html": "<!doctype html><html class=\"overflow-x-clip\"><body><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(tw_partial))
        tw_resp = run_files({"index.html": "<!doctype html><html class=\"overflow-x-clip md:overflow-x-visible\"><body class=\"overflow-x-clip\"><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(tw_resp))
        tw_resp_safe = run_files({"index.html": "<!doctype html><html class=\"overflow-x-clip md:overflow-x-clip\"><body class=\"overflow-x-clip\"><p>x</p></body></html>"})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(tw_resp_safe))
        tw_conflict = run_files({"index.html": "<!doctype html><html class=\"overflow-x-clip overflow-x-auto\"><body class=\"overflow-x-clip\"><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(tw_conflict))
        print_only_clip = run_files({"index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"a.css\"></head><body><p>x</p></body></html>", "a.css": "@media print { :root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } }"})
        self.assertIn("floor-overflow-x-missing", rule_ids(print_only_clip))
        conditional_clip = run_files({"index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"a.css\"></head><body><p>x</p></body></html>", "a.css": "@media (min-width: 768px) { :root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } }"})
        self.assertIn("floor-overflow-x-missing", rule_ids(conditional_clip))
        screen_clip = run_files({"index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"a.css\"></head><body><p>x</p></body></html>", "a.css": "@media screen { :root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } }"})
        self.assertNotIn("floor-overflow-x-missing", rule_ids(screen_clip))
        two_pages = run_files({
            "a.html": "<!doctype html><html class=\"overflow-x-clip\"><body class=\"overflow-x-clip\"><p>a</p></body></html>",
            "b.html": "<!doctype html><html><body><p>b</p></body></html>",
        })
        missing = [f for f in two_pages["findings"] if f["rule"] == "floor-overflow-x-missing"]
        self.assertEqual([f["file"] for f in missing], ["b.html"])

    def test_focus_visible_missing(self):
        bare = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(bare))
        focus_only = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:focus { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(focus_only))
        color_only = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:focus-visible { color: red; }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(color_only))
        mixed = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } a:focus-visible { outline: 2px solid var(--x); }</style></head><body><a href=\"/\">Home</a><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(mixed))
        both = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } a:focus-visible, button:focus-visible { outline: 2px solid var(--x); }</style></head><body><a href=\"/\">Home</a><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(both))
        class_ok = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } .primary:focus-visible { outline: 2px solid var(--x); }</style></head><body><button class=\"primary\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(class_ok))
        class_miss = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } .primary:focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(class_miss))
        tw_mixed = run_files({"page.jsx": "<button className=\"focus-visible:ring-2\">A</button><button className=\"btn\">B</button>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(tw_mixed))
        descendant = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } .header :focus-visible { outline: 2px solid var(--x); }</style></head><body><div class=\"header\"><button>Go</button></div></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(descendant))
        descendant_outside = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } .header :focus-visible { outline: 2px solid var(--x); }</style></head><body><div class=\"header\"><button>In</button></div><button>Out</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(descendant_outside))
        negated_miss = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:not(.unstyled):focus-visible { outline: 2px solid var(--x); }</style></head><body><button class=\"primary\">Go</button><button class=\"unstyled\">Plain</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(negated_miss))
        negated_ok = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:not(.unstyled):focus-visible { outline: 2px solid var(--x); }</style></head><body><button class=\"primary\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(negated_ok))
        hover_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:hover:focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(hover_focus))
        not_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:not(:focus-visible) { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(not_focus))
        not_hover = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:not(:hover):focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(not_hover))
        not_disabled = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:not(:disabled):focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(not_disabled))
        where_inline = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:where(.primary):focus-visible { outline: 2px solid var(--x); }</style></head><body><button class=\"primary\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(where_inline))
        where_inline_miss = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:where(.primary):focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(where_inline_miss))
        is_inline = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:is(.primary, .secondary):focus-visible { outline: 2px solid var(--x); }</style></head><body><button class=\"secondary\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(is_inline))
        attr_colon = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button[data-x=\"a:b\"]:focus-visible { outline: 2px solid var(--x); }</style></head><body><button data-x=\"a:b\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(attr_colon))
        attr_colon_miss = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button[data-x=\"a:b\"]:focus-visible { outline: 2px solid var(--x); }</style></head><body><button data-x=\"c:d\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(attr_colon_miss))
        hidden_input = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } .field:focus-visible { outline: 2px solid var(--x); }</style></head><body><input type=\"hidden\" name=\"csrf\"><button class=\"field\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(hidden_input))
        presentation_link = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; }</style></head><body><a role=\"presentation\">Logo</a></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(presentation_link))
        presentation_href = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; }</style></head><body><a role=\"presentation\" href=\"/\">Logo</a></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(presentation_href))
        presentation_button = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; }</style></head><body><button role=\"presentation\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(presentation_button))
        framework_clicks = run_files({
            "page.vue": "<template><div @click=\"go\">Vue</div><div v-on:click.prevent=\"go\">Vue2</div></template>",
            "page.svelte": "<div on:click|preventDefault={go}>Svelte</div>",
            "page.astro": "<div on:click=\"go\">Astro</div>",
        })
        self.assertIn("floor-focus-visible-missing", rule_ids(framework_clicks))
        component_upper = run_files({"page.jsx": "<Button>Save</Button><Input name=\"x\" /><button>Native</button>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(component_upper))
        component_with_focus = run_files({"page.jsx": "<Button>Save</Button><Input name=\"x\" />"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(component_with_focus))
        nested_amp = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button { outline: none; &:focus-visible { outline: 2px solid var(--x); } }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(nested_amp))
        self.assertNotIn("floor-focus-outline-removed", rule_ids(nested_amp))
        print_media = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } @media print { button:focus-visible { outline: 2px solid var(--x); } }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(print_media))
        screen_media = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } @media screen { button:focus-visible { outline: 2px solid var(--x); } }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(screen_media))
        scoped_media = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } @scope (.card) { button:focus-visible { outline: 2px solid var(--x); } }</style></head><body><div class=\"card\"><button>In</button></div><button>Out</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(scoped_media))
        responsive_screen = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } @media screen and (min-width: 768px) { button:focus-visible { outline: 2px solid var(--x); } }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(responsive_screen))
        combinator = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } main > .section button:focus-visible { outline: 2px solid var(--x); }</style></head><body><main><div class=\"section\"><button>Go</button></div></main></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(combinator))
        unresolved_outline = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--missing); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(unresolved_outline))
        unresolved_shadow = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:focus-visible { box-shadow: 0 0 0 3px var(--missing); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(unresolved_shadow))
        fallback_outline = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--missing, #123456); }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(fallback_outline))
        feature_only_media = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } @media (min-width: 768px) { button:focus-visible { outline: 2px solid var(--x); } }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(feature_only_media))
        dark_focus = run_files({"page.jsx": "<button className=\"dark:focus-visible:ring-2 dark:focus-visible:ring-blue-500\">Go</button>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(dark_focus))
        comma_media = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } @media screen, (max-width: 600px) { button:focus-visible { outline: 2px solid var(--x); } }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(comma_media))
        screen_pair = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } @media screen, all { button:focus-visible { outline: 2px solid var(--x); } }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(screen_pair))
        comma_overflow = run_files({"index.html": "<!doctype html><html><head><style>@media screen, (max-width: 600px) { html, body { overflow-x: clip; } }</style></head><body><p>x</p></body></html>"})
        self.assertIn("floor-overflow-x-missing", rule_ids(comma_overflow))
        var_color_sticky = run_files({"index.html": "<!doctype html><html><head><style>:root { --focus: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline-color: var(--missing); outline-width: 2px; outline-style: solid; }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(var_color_sticky))
        var_color_resolved = run_files({"index.html": "<!doctype html><html><head><style>:root { --focus: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline-color: var(--missing); outline-width: 2px; outline-style: solid; outline-color: var(--focus); }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(var_color_resolved))
        focus_override = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x); } button:focus-visible { outline: none; }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(focus_override))
        focus_override_ok = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: none; } button:focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(focus_override_ok))
        focus_override_shadow = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { box-shadow: 0 0 0 3px var(--x); } button:focus-visible { box-shadow: none; }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(focus_override_shadow))
        outline_zero = run_files({"index.html": "<!doctype html><html><head><style>:root { --r: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline-style: solid; outline-width: 0; outline-color: var(--r); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(outline_zero))
        outline_zero_shorthand = run_files({"index.html": "<!doctype html><html><head><style>:root { --r: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 0 solid var(--r); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(outline_zero_shorthand))
        important_none = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: none !important; } button:focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(important_none))
        important_visible = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible { outline: 2px solid var(--x) !important; } button:focus-visible { outline: none; }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(important_visible))
        inline_none = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } .btn:focus-visible { outline: 2px solid var(--x); }</style></head><body><button class=\"btn\" style=\"outline: none\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(inline_none))
        inline_none_important_css = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } .btn:focus-visible { outline: 2px solid var(--x) !important; }</style></head><body><button class=\"btn\" style=\"outline: none\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(inline_none_important_css))
        tw_outline_inline_none = run_files({"index.html": "<!doctype html><html><head><style>html, body { overflow-x: clip; }</style></head><body><button class=\"focus-visible:outline-2 focus-visible:outline-blue-500\" style=\"outline: none\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(tw_outline_inline_none))
        tw_ring_inline_outline_none = run_files({"index.html": "<!doctype html><html><head><style>html, body { overflow-x: clip; }</style></head><body><button class=\"focus-visible:ring-2 focus-visible:ring-blue-500\" style=\"outline: none\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(tw_ring_inline_outline_none))
        tw_ring_inline_shadow_none = run_files({"index.html": "<!doctype html><html><head><style>html, body { overflow-x: clip; }</style></head><body><button class=\"focus-visible:ring-2 focus-visible:ring-blue-500\" style=\"box-shadow: none\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(tw_ring_inline_shadow_none))
        branch_specificity = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } #ghost, button:focus-visible { outline: 2px solid var(--x); } button:focus-visible { outline: none; }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(branch_specificity))
        pseudo_element_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button:focus-visible::before { outline: 2px solid var(--x); content: \"\"; }</style></head><body><button>Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(pseudo_element_focus))
        attr_flag_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button[data-external=\"true\" i]:focus-visible { outline: 2px solid var(--x); }</style></head><body><button data-external=\"true\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(attr_flag_focus))
        attr_plain_focus = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } button[data-x=\"1\"]:focus-visible { outline: 2px solid var(--x); }</style></head><body><button data-x=\"1\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(attr_plain_focus))
        is_override = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } :is(.a, .b):focus-visible { outline: 2px solid var(--x); } .a:focus-visible { outline: none; }</style></head><body><button class=\"a\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(is_override))
        where_low = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } :where(.a, #x):focus-visible { outline: 2px solid var(--x); } button:focus-visible { outline: none; }</style></head><body><button class=\"a\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(where_low))
        is_id_max = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } :is(#x, button):focus-visible { outline: 2px solid var(--x); } .a:focus-visible { outline: none; }</style></head><body><button class=\"a\">Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(is_id_max))
        link_order_bad = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"z.css\"><link rel=\"stylesheet\" href=\"a.css\"></head><body><button>Go</button></body></html>",
            "a.css": "button:focus-visible { outline: none; }",
            "z.css": ":root { --x: #123456; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertIn("floor-focus-visible-missing", rule_ids(link_order_bad))
        link_order_good = run_files({
            "index.html": "<!doctype html><html><head><link rel=\"stylesheet\" href=\"a.css\"><link rel=\"stylesheet\" href=\"z.css\"></head><body><button>Go</button></body></html>",
            "a.css": "button:focus-visible { outline: none; }",
            "z.css": ":root { --x: #123456; } button:focus-visible { outline: 2px solid var(--x); }",
        })
        self.assertNotIn("floor-focus-visible-missing", rule_ids(link_order_good))
        jsx_arrow = run_files({"page.jsx": "<button onClick={() => submit()} className=\"bg-gradient-to-r from-purple-500 to-pink-500\">Go</button>"})
        self.assertIn("floor-purple-gradient", rule_ids(jsx_arrow))
        self.assertIn("floor-focus-visible-missing", rule_ids(jsx_arrow))
        jsx_quoted_gt = run_files({"page.jsx": "<button onClick={() => submit(\">\", value)} className=\"bg-gradient-to-r from-purple-500 to-pink-500\">Go</button>"})
        self.assertIn("floor-purple-gradient", rule_ids(jsx_quoted_gt))
        base_reset = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; } html, body { overflow-x: clip; } #submit { outline: none; } button:focus-visible { outline: 2px solid var(--x); }</style></head><body><button id=\"submit\">Go</button></body></html>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(base_reset))
        attr_selector_cases = (
            ('a[data-t="mailto:hi@example.com"]:focus-visible', '<a data-t="mailto:hi@example.com" href="mailto:hi@example.com">Mail</a>'),
            ('a[href="#main"]:focus-visible', '<a href="#main">Skip</a>'),
            ('a[href$=".pdf"]:focus-visible', '<a href="guide.pdf">Guide</a>'),
        )
        for selector, body in attr_selector_cases:
            with self.subTest(selector=selector):
                page = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } " + selector + " { outline: 2px solid var(--x); }</style></head><body>" + body + "</body></html>"})
                self.assertNotIn("floor-focus-visible-missing", rule_ids(page))
        where_sel = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } :where(a, button):focus-visible { outline: 2px solid var(--x); }</style></head><body><a href=\"/\">Home</a><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(where_sel))
        for token in ("focus-visible:ring-0", "focus-visible:outline-none", "focus-visible:ring-transparent"):
            with self.subTest(token=token):
                bad_tw = run_files({"page.jsx": "<button className=\"" + token + "\">A</button>"})
                self.assertIn("floor-focus-visible-missing", rule_ids(bad_tw))
        for token in ("focus-visible:ring-[3px]", "focus-visible:outline-2", "focus-visible:ring"):
            with self.subTest(token=token):
                good_tw = run_files({"page.jsx": "<button className=\"" + token + "\">A</button>"})
                self.assertNotIn("floor-focus-visible-missing", rule_ids(good_tw))
        for tokens in (
            "focus-visible:ring-2 focus-visible:ring-transparent",
            "focus-visible:ring-2 focus-visible:ring-[#0000]",
            "focus-visible:ring-2 focus-visible:ring-[rgb(0_0_0/0)]",
            "focus-visible:outline-2 focus-visible:outline-transparent",
            "focus-visible:outline-[none]",
            "focus-visible:ring-[0.0px]",
            "focus-visible:ring-2 focus-visible:ring-black/0",
            "focus-visible:ring-2 focus-visible:ring-blue-500/0",
            "focus-visible:outline-2 focus-visible:outline-blue-500/0",
            "focus-visible:ring-2 ring-transparent",
            "focus-visible:outline-2 outline-transparent",
        ):
            with self.subTest(tokens=tokens):
                bad_tw = run_files({"page.jsx": "<button className=\"" + tokens + "\">A</button>"})
                self.assertIn("floor-focus-visible-missing", rule_ids(bad_tw))
        ghost_var = run_files({
            "page.jsx": "<button className=\"focus-visible:ring-2 focus-visible:ring-[color:var(--ghost)]\">A</button>",
            "a.css": ":root { --ghost: transparent; }",
        })
        self.assertIn("floor-focus-visible-missing", rule_ids(ghost_var))
        ink_var = run_files({
            "page.jsx": "<button className=\"focus-visible:ring-2 focus-visible:ring-[color:var(--ink)]\">A</button>",
            "a.css": ":root { --ink: #123456; }",
        })
        self.assertNotIn("floor-focus-visible-missing", rule_ids(ink_var))
        override_good = run_files({"page.jsx": "<button className=\"focus-visible:ring-2 focus-visible:ring-blue-500 ring-transparent\">A</button>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(override_good))
        base_ring_width = run_files({"page.jsx": "<button className=\"ring-2 ring-transparent focus-visible:ring-blue-500\">A</button>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(base_ring_width))
        base_outline_width = run_files({"page.jsx": "<button className=\"outline-2 outline-transparent focus-visible:outline-blue-500\">A</button>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(base_outline_width))
        base_transparent_no_focus = run_files({"page.jsx": "<button className=\"ring-2 ring-transparent\">A</button>"})
        self.assertIn("floor-focus-visible-missing", rule_ids(base_transparent_no_focus))
        for tokens in (
            "focus-visible:ring-2 focus-visible:ring-blue-500",
            "focus-visible:ring-2 focus-visible:ring-offset-2",
            "focus-visible:outline-2 focus-visible:outline-dashed",
        ):
            with self.subTest(tokens=tokens):
                good_tw = run_files({"page.jsx": "<button className=\"" + tokens + "\">A</button>"})
                self.assertNotIn("floor-focus-visible-missing", rule_ids(good_tw))
        self.assertNotIn("floor-focus-visible-missing", rule_ids(audit_html("<button>Go</button>")))
        tw = run_files({"page.jsx": "<button className=\"focus-visible:ring-2\">Go</button>"})
        self.assertNotIn("floor-focus-visible-missing", rule_ids(tw))
        self.assertNotIn("floor-focus-visible-missing", rule_ids(audit_html("<p>No controls here</p>")))

    def test_focus_outline_removed(self):
        for css in (
            "button { outline: none; }",
            "button:focus-visible { outline: none; }",
            "button { outline-width: 0; }",
            "button { outline-style: none; }",
        ):
            with self.subTest(css=css):
                self.assertIn("floor-focus-outline-removed", rule_ids(audit_css(css)))
        replaced = ":root { --focus: #123456; } button { outline: none; } button:focus-visible { outline: 3px solid var(--focus); }"
        self.assertNotIn("floor-focus-outline-removed", rule_ids(audit_css(replaced)))
        shadow = ":root { --focus: #123456; } button:focus-visible { outline: none; box-shadow: 0 0 0 3px var(--focus); }"
        self.assertNotIn("floor-focus-outline-removed", rule_ids(audit_css(shadow)))
        transparent = "button:focus-visible { outline: 2px solid transparent; }"
        self.assertIn("floor-focus-outline-removed", rule_ids(audit_css(transparent + " button { outline: none; }")))
        partial = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button { outline: none; } a:focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button><a href=\"/\">Home</a></body></html>"})
        self.assertIn("floor-focus-outline-removed", rule_ids(partial))
        covered = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button { outline: none; } button:focus-visible { outline: 2px solid var(--x); }</style></head><body><button>Go</button></body></html>"})
        self.assertNotIn("floor-focus-outline-removed", rule_ids(covered))
        descendant_outside = run_files({"index.html": "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button { outline: none; } .header :focus-visible { outline: 2px solid var(--x); }</style></head><body><div class=\"header\"><a href=\"/\">Home</a></div><button>Go</button></body></html>"})
        self.assertIn("floor-focus-outline-removed", rule_ids(descendant_outside))
        width_only = "button { outline: none; } button:focus-visible { outline-width: 3px; }"
        self.assertIn("floor-focus-outline-removed", rule_ids(audit_css(width_only)))
        width_none = "button { outline: none; } button:focus-visible { outline-width: 3px; outline-style: none; }"
        self.assertIn("floor-focus-outline-removed", rule_ids(audit_css(width_none)))
        style_only = "button { outline: none; } button:focus-visible { outline-style: solid; }"
        self.assertNotIn("floor-focus-outline-removed", rule_ids(audit_css(style_only)))
        ghost = ":root { --ghost: transparent; } button { outline: none; } button:focus-visible { outline: 2px solid var(--ghost); }"
        self.assertIn("floor-focus-outline-removed", rule_ids(audit_css(ghost)))
        shadow_fallback = "button { outline: none; } button:focus-visible { box-shadow: 0 0 0 3px var(--focus, transparent); }"
        self.assertIn("floor-focus-outline-removed", rule_ids(audit_css(shadow_fallback)))

    def test_reduced_motion_missing(self):
        for css in (
            "@keyframes k { from { opacity: 0; } to { opacity: 1; } }",
            ".x { transition: transform .2s ease; }",
            ".x { animation: fade .3s; }",
        ):
            with self.subTest(css=css):
                self.assertIn("floor-reduced-motion-missing", rule_ids(audit_css(css)))
        good = "@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .x { animation: none; } }"
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(audit_css(good)))
        empty_reduce = "@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { }"
        self.assertIn("floor-reduced-motion-missing", rule_ids(audit_css(empty_reduce)))
        cross_file_inline = run_files({
            "a.html": "<!doctype html><html><head><style>@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .x { animation: none; } }</style></head><body><p class=\"x\">a</p></body></html>",
            "b.html": "<!doctype html><html><body><p style=\"transition: transform .2s\">b</p></body></html>",
        })
        missing_motion = [f for f in cross_file_inline["findings"] if f["rule"] == "floor-reduced-motion-missing"]
        self.assertEqual([f["file"] for f in missing_motion], ["b.html"])
        same_file_inline = run_files({
            "index.html": "<!doctype html><html><head><style>@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .x { animation: none; transition: none !important; } }</style></head><body><p class=\"x\" style=\"transition: transform .2s\">b</p></body></html>",
        })
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(same_file_inline))
        unmatched_inline = run_files({
            "index.html": "<!doctype html><html><head><style>@media (prefers-reduced-motion: reduce) { .other { animation: none; } }</style></head><body><p class=\"card\" style=\"transition: transform .2s\">b</p></body></html>",
        })
        self.assertIn("floor-reduced-motion-missing", rule_ids(unmatched_inline))
        unrelated_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .other { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(unrelated_reduce))
        continuing_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card { animation: k 1s; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(continuing_reduce))
        matching_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card { animation: none; } }")
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(matching_reduce))
        iteration_once = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card { animation-iteration-count: 1; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(iteration_once))
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(audit_css(".x { transition: opacity .2s; }")))
        self.assertIn("floor-reduced-motion-missing", rule_ids(audit_html("<p style=\"transition: transform .2s\">x</p>")))
        hover_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card:hover { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(hover_reduce))
        base_hover_motion = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card { animation: none; } .card:hover { animation: none; } }")
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(base_hover_motion))
        body_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { body { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(body_reduce))
        html_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { html { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(html_reduce))
        root_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { :root { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(root_reduce))
        star_reduce_plain = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { * { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(star_reduce_plain))
        star_reduce = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }")
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(star_reduce))
        reduce_before_motion = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .card { animation: none; } } .card { animation: k 1s; }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(reduce_before_motion))
        inline_non_important = run_files({"index.html": "<!doctype html><html><head><style>@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .x { animation: none; } }</style></head><body><p class=\"x\" style=\"animation: k 1s\">b</p></body></html>"})
        self.assertIn("floor-reduced-motion-missing", rule_ids(inline_non_important))
        inline_important = run_files({"index.html": "<!doctype html><html><head><style>@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .x { animation: none !important; } }</style></head><body><p class=\"x\" style=\"animation: k 1s\">b</p></body></html>"})
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(inline_important))
        star_important_vs_important_motion = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s !important; } @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(star_important_vs_important_motion))
        important_equal_after = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s !important; } @media (prefers-reduced-motion: reduce) { .card { animation: none !important; } }")
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(important_equal_after))
        important_equal_before = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .card { animation: none !important; } } .card { animation: k 1s !important; }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(important_equal_before))
        inline_important_motion = run_files({"index.html": "<!doctype html><html><head><style>@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .x { animation: none !important; } }</style></head><body><p class=\"x\" style=\"animation: k 1s !important\">b</p></body></html>"})
        self.assertIn("floor-reduced-motion-missing", rule_ids(inline_important_motion))
        negated_media = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media not all and (prefers-reduced-motion: reduce) { .card { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(negated_media))
        negated_inner = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (not (prefers-reduced-motion: reduce)) { .card { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(negated_inner))
        static_transform_not_motion = audit_css(".card { transform: translateY(2px); }")
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(static_transform_not_motion))
        transform_transition_wrong_family = audit_css(".card { transition: transform .2s; } @media (prefers-reduced-motion: reduce) { .card { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(transform_transition_wrong_family))
        transform_transition_covered_by_transform = audit_css(".card { transition: transform .2s; } @media (prefers-reduced-motion: reduce) { .card { transform: none; } }")
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(transform_transition_covered_by_transform))
        partial_list = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card, .other { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(partial_list))
        full_list = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card, .other { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card, .other { animation: none; } }")
        self.assertNotIn("floor-reduced-motion-missing", rule_ids(full_list))
        family_mismatch = audit_css("@keyframes k { from { opacity: 0; } to { opacity: 1; } } .card { animation: k 1s; } @media (prefers-reduced-motion: reduce) { .card { transform: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(family_mismatch))
        transition_wrong_family = audit_css(".card { transition: transform .2s; } @media (prefers-reduced-motion: reduce) { .card { animation: none; } }")
        self.assertIn("floor-reduced-motion-missing", rule_ids(transition_wrong_family))
        inline_family_mismatch = run_files({"index.html": "<!doctype html><html><head><style>@keyframes k { from { opacity: 0; } to { opacity: 1; } } @media (prefers-reduced-motion: reduce) { .x { transform: none; } }</style></head><body><p class=\"x\" style=\"animation: k 1s\">b</p></body></html>"})
        self.assertIn("floor-reduced-motion-missing", rule_ids(inline_family_mismatch))

    def test_emoji_icon(self):
        self.assertIn("floor-emoji-icon", rule_ids(audit_html("<button>🚀 Launch</button>")))
        self.assertIn("floor-emoji-icon", rule_ids(audit_html("<span class=\"icon\">🔥</span>")))
        self.assertNotIn("floor-emoji-icon", rule_ids(audit_html("<p>Use 🚀 to launch</p>")))
        self.assertNotIn("floor-emoji-icon", rule_ids(audit_html("<pre>🚀</pre>")))
        nested = audit_html("<button><span>🚀</span></button>")
        self.assertEqual(sum(1 for f in nested["findings"] if f["rule"] == "floor-emoji-icon"), 1)

    def test_card_in_card(self):
        self.assertIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\"><div class=\"card\">inner</div></div>")))
        self.assertIn("floor-card-in-card", rule_ids(audit_html("<section class=\"feature-card\"><div class=\"panel\">inner</div></section>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\"><div class=\"card-body\">inner</div></div>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\"><div class=\"card__body\">inner</div></div>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\"><div class=\"card__header\">h</div><div class=\"card__footer\">f</div></div>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\">a</div><div class=\"card\">b</div>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\"><div class=\"box\">inner</div></div>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\"><div class=\"bg-card text-card-foreground\">inner</div></div>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"card\"><div class=\"card-shadow\">inner</div></div>")))
        self.assertNotIn("floor-card-in-card", rule_ids(audit_html("<div class=\"bg-card\"><div class=\"text-card\">inner</div></div>")))

    def test_italic_heading(self):
        self.assertIn("floor-italic-heading", rule_ids(audit_html("<h1>Build <em>fast</em> pages</h1>")))
        self.assertIn("floor-italic-heading", rule_ids(audit_html("<h2>Build <span class=\"italic\">fast</span> pages</h2>")))
        self.assertNotIn("floor-italic-heading", rule_ids(audit_html("<h1 class=\"italic\"><em>All italic</em></h1>")))
        self.assertNotIn("floor-italic-heading", rule_ids(audit_html("<p>Some <em>emphasis</em> here</p>")))

    def test_copy_tells(self):
        rep = audit_html("<p>Seamless, robust, world-class — built for the modern team.</p>")
        self.assertIn("floor-copy-tells", rule_ids(rep))
        evidence = " ".join(f["evidence"] for f in rep["findings"] if f["rule"] == "floor-copy-tells")
        self.assertIn("em/en dash", evidence)
        self.assertIn("seamless", evidence)
        own = run_files({"index.html": clean_page("<h1>Acme Health</h1><p>Acme Health helps patients.</p>").replace("<title>Sample</title>", "<title>Acme Health</title>")})
        self.assertNotIn("floor-copy-tells", rule_ids(own))
        branded = audit_html("<header><a class=\"wordmark\" href=\"/\">Acme</a></header><p>Acme helps patients.</p>")
        self.assertNotIn("floor-copy-tells", rule_ids(branded))
        cadence = audit_html("<p>Not a tool. A platform.</p><p>Not a feature. A platform.</p><p>Not a page. A system.</p>")
        self.assertTrue(any(f["rule"] == "floor-copy-tells" and "rebuttal" in f["evidence"] for f in cadence["findings"]))
        two = audit_html("<p>Not a tool. A platform.</p><p>Not a feature. A platform.</p>")
        self.assertNotIn("floor-copy-tells", rule_ids(two))
        self.assertNotIn("floor-copy-tells", rule_ids(audit_html("<p>Book a clinic visit.</p>")))
        vue_tells = run_files({"page.vue": "<template><section><p>Seamless, robust, world-class — built for teams.</p></section></template><script setup>const x = 1</script>"})
        self.assertIn("floor-copy-tells", rule_ids(vue_tells))
        vue_metric = run_files({"page.vue": "<template><p>Trusted by 10,000 teams</p></template>"})
        self.assertIn("reflex-unverified-metric", rule_ids(vue_metric))
        vue_punct = run_files({"page.vue": "<template><p>Design · Build · Ship</p></template>"})
        self.assertIn("floor-template-punctuation", rule_ids(vue_punct))
        html_template = run_files({"index.html": clean_page("<template><p>Seamless, robust, world-class — built for teams.</p></template>")})
        self.assertNotIn("floor-copy-tells", rule_ids(html_template))

    def test_template_punctuation(self):
        self.assertIn("floor-template-punctuation", rule_ids(audit_html("<p>Design · Build · Ship</p>")))
        self.assertNotIn("floor-template-punctuation", rule_ids(audit_html("<p>Design · Build</p>")))
        self.assertIn("floor-template-punctuation", rule_ids(audit_html("<a href=\"/x\">Learn more →</a>")))
        self.assertNotIn("floor-template-punctuation", rule_ids(audit_html("<p>Go →</p>")))
        self.assertIn("floor-template-punctuation", rule_ids(audit_html("<span class=\"live-dot\"></span><span>Live</span>")))
        self.assertNotIn("floor-template-punctuation", rule_ids(audit_html("<span role=\"status\"><span class=\"live-dot\"></span>Live</span>")))
        self.assertIn("floor-template-punctuation", rule_ids(audit_html("<p>FAST - SIMPLE</p>")))
        self.assertIn("floor-template-punctuation", rule_ids(audit_css(".btn::after { content: \"→\"; }")))

    def test_raw_color_literal(self):
        rep = audit_css(".x { color: #333; } .y { background: rgba(0,0,0,.1); } .z { border: 1px solid red; }")
        self.assertGreaterEqual(sum(1 for f in rep["findings"] if f["rule"] == "floor-raw-color-literal"), 3)
        good = ":root { --ink: #333; } .x { color: var(--ink); background: transparent; outline-color: currentColor; }"
        self.assertNotIn("floor-raw-color-literal", rule_ids(audit_css(good)))
        self.assertNotIn("floor-raw-color-literal", rule_ids(audit_css(".x { background: url(red.png) no-repeat; }")))
        self.assertIn("floor-raw-color-literal", rule_ids(audit_html("<p style=\"color: #333\">x</p>")))
        self.assertIn("floor-raw-color-literal", rule_ids(audit_css(".x { border-block: 1px solid #333; }")))
        self.assertIn("floor-raw-color-literal", rule_ids(audit_css(".x { border-inline-end: 1px solid red; }")))
        self.assertNotIn("floor-raw-color-literal", rule_ids(audit_css(".x { color: rgb(var(--ink-rgb)); }")))
        self.assertNotIn("floor-raw-color-literal", rule_ids(audit_css(".x { color: hsl(var(--h), var(--s), var(--l)); }")))
        self.assertNotIn("floor-raw-color-literal", rule_ids(audit_css(".x { color: rgb(from var(--ink) r g b); }")))
        self.assertIn("floor-raw-color-literal", rule_ids(audit_css(".x { color: rgb(var(--r), 0, 0); }")))
        self.assertIn("floor-raw-color-literal", rule_ids(audit_css(".x { color: rgb(from var(--ink) r g b / 50%); }")))
        data_uri_color = audit_css(".x { background: url(\"data:image/svg+xml,<svg fill='rgb(255,0,0)'></svg>\") no-repeat; }")
        self.assertNotIn("floor-raw-color-literal", rule_ids(data_uri_color))
        data_uri_bw = audit_css(".x { background: url(\"data:image/svg+xml,<svg fill='#ffffff'></svg>\") no-repeat; }")
        self.assertNotIn("floor-raw-black-white", rule_ids(data_uri_bw))

    def test_raw_font_literal(self):
        self.assertIn("floor-raw-font-literal", rule_ids(audit_css(".x { font-family: Georgia, serif; }")))
        self.assertIn("floor-raw-font-literal", rule_ids(audit_css(".x { font-family: var(--font-body), Georgia; }")))
        self.assertNotIn("floor-raw-font-literal", rule_ids(audit_css(":root { --font-body: Georgia, serif; } .x { font-family: var(--font-body); }")))
        self.assertNotIn("floor-raw-font-literal", rule_ids(audit_css("@font-face { font-family: \"X\"; src: url(x.woff2); } .x { font-family: var(--font-body); }")))
        self.assertNotIn("floor-raw-font-literal", rule_ids(audit_css(".x { font-family: var(--font-body), sans-serif; }")))

    def test_raw_spacing_when_tokens_exist(self):
        self.assertIn("floor-raw-spacing", rule_ids(audit_css(":root { --space-2: 8px; } .card { padding: 16px; }")))
        self.assertIn("floor-raw-spacing", rule_ids(audit_css(":root { --space-2: 8px; } .x { gap: 1rem; }")))
        self.assertIn("floor-raw-spacing", rule_ids(audit_css(":root { --space-2: 8px; } .x { margin: -16px; }")))
        self.assertIn("floor-raw-spacing", rule_ids(audit_css(":root { --space-2: 8px; } .x { margin-left: -1rem; }")))
        good = ":root { --space-2: 8px; } .card { padding: var(--space-2); } .y { margin: 0 auto; } .z { padding: 0 var(--space-2); }"
        self.assertNotIn("floor-raw-spacing", rule_ids(audit_css(good)))
        self.assertNotIn("floor-raw-spacing", rule_ids(audit_css(".card { padding: 16px; }")))

    def test_fake_send(self):
        self.assertIn("floor-fake-send", rule_ids(audit_html("<form><button>Send</button></form><p role=\"status\">Thanks, you're on the list!</p>")))
        jsx = run_files({"page.jsx": "const submit = () => setSent(true); <form onSubmit={submit}><button>Send</button></form><p role=\"status\">Thanks, you're on the list</p>"})
        self.assertIn("floor-fake-send", rule_ids(jsx))
        wired = audit_html("<form action=\"/api/book\"><button>Send</button></form><p role=\"status\">Thanks, we got it.</p>")
        self.assertNotIn("floor-fake-send", rule_ids(wired))
        commented = run_files({"page.jsx": "// fetch('/api')\nconst submit = () => setSent(true); <form onSubmit={submit}><button>Send</button></form><p role=\"status\">Thanks, you're on the list</p>"})
        self.assertIn("floor-fake-send", rule_ids(commented))
        stringed = run_files({"page.jsx": "const hint = \"call fetch( later\"; const submit = () => setSent(true); <form onSubmit={submit}><button>Send</button></form><p role=\"status\">Thanks, you're on the list</p>"})
        self.assertIn("floor-fake-send", rule_ids(stringed))
        fetched = run_files({"page.jsx": "const submit = () => fetch('/api').then(() => setSent(true)); <form onSubmit={submit}><button>Send</button></form><p role=\"status\">Thanks, you're on the list</p>"})
        self.assertNotIn("floor-fake-send", rule_ids(fetched))
        comment_only = run_files({"page.jsx": "<form><button>Send</button><script>// TODO: setSuccess(); showToast(\"thanks\")</script></form>"})
        self.assertNotIn("floor-fake-send", rule_ids(comment_only))
        string_only = run_files({"page.jsx": "<form><button>Send</button><script>const note = \"setSuccess thanks\";</script></form>"})
        self.assertNotIn("floor-fake-send", rule_ids(string_only))
        real_setter = run_files({"page.jsx": "<form><button>Send</button><script>let success = false; function done(){ success = true; setSuccess(); }</script></form>"})
        self.assertIn("floor-fake-send", rule_ids(real_setter))
        nested_handler_ok = run_files({"page.html": "<form onsubmit=\"go()\"><button>Send</button><p role=\"status\">Thanks</p></form><script>function go(){ if(!ok){ return; } fetch('/api') }</script>"})
        self.assertNotIn("floor-fake-send", rule_ids(nested_handler_ok))
        adjacent_handler_fake = run_files({"page.jsx": "const submit = () => setSent(true); const loadMore = () => { fetch('/api/more') }; <form onSubmit={submit}><button>Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertIn("floor-fake-send", rule_ids(adjacent_handler_fake))
        async_bare_arrow = run_files({"page.jsx": "const submit = async e => { e.preventDefault(); fetch('/api'); }; <form onSubmit={submit}><button>Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertNotIn("floor-fake-send", rule_ids(async_bare_arrow))
        inline_submit = run_files({"page.html": "<form onsubmit=\"fetch('/api')\"><button>Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertNotIn("floor-fake-send", rule_ids(inline_submit))
        inline_click = run_files({"page.html": "<form><button onclick=\"fetch('/api')\">Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertNotIn("floor-fake-send", rule_ids(inline_click))
        script_text_success = run_files({"page.html": "<form><button>Send</button><div role=\"status\"></div><script>setSuccess(true); status.textContent='Thanks, we\\'ll be in touch'</script></form>"})
        self.assertIn("floor-fake-send", rule_ids(script_text_success))
        apostrophe = run_files({"page.html": "<form onsubmit=\"go()\"><button>Send</button><p>Don't panic.</p><p role=\"status\">Thanks</p></form><script>function go(){ fetch('/api'); }</script>"})
        self.assertNotIn("floor-fake-send", rule_ids(apostrophe))
        unrelated_fetch = run_files({"page.html": "<form><button>Send</button></form><p role=\"status\">Thanks</p><script>fetch('/analytics')</script>"})
        self.assertIn("floor-fake-send", rule_ids(unrelated_fetch))
        unrelated_endpoint = run_files({"page.html": "<div data-endpoint=\"/api/other\"></div><form><button>Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertIn("floor-fake-send", rule_ids(unrelated_endpoint))
        form_endpoint = run_files({"page.html": "<form data-endpoint=\"/api/book\"><button>Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertNotIn("floor-fake-send", rule_ids(form_endpoint))
        multi_forms = run_files({"page.html": "<form id=\"news\"><button>Send</button></form><form><button>Send</button></form><p role=\"status\">Thanks</p><script>document.getElementById('news').addEventListener('submit', function(e){ e.preventDefault(); fetch('/api/news'); });</script>"})
        self.assertIn("floor-fake-send", rule_ids(multi_forms))
        single_generic = run_files({"page.html": "<form><button>Send</button></form><p role=\"status\">Thanks</p><script>document.querySelector('form').addEventListener('submit', function(e){ e.preventDefault(); fetch('/api'); });</script>"})
        self.assertNotIn("floor-fake-send", rule_ids(single_generic))
        named_before = run_files({"page.html": "<form><button>Send</button></form><p role=\"status\">Thanks</p><script>function submitForm(){ fetch('/api'); } document.querySelector('form').addEventListener('submit', submitForm);</script>"})
        self.assertNotIn("floor-fake-send", rule_ids(named_before))
        named_after = run_files({"page.html": "<form><button>Send</button></form><p role=\"status\">Thanks</p><script>document.querySelector('form').addEventListener('submit', submitForm); function submitForm(){ fetch('/api'); }</script>"})
        self.assertNotIn("floor-fake-send", rule_ids(named_after))
        later_fetch_not_callback = run_files({"page.html": "<form><button>Send</button></form><p role=\"status\">Thanks</p><script>function noop(){} document.querySelector('form').addEventListener('submit', noop); function later(){ fetch('/api'); }</script>"})
        self.assertIn("floor-fake-send", rule_ids(later_fetch_not_callback))
        far_handler = run_files({"page.html": "<form><button>Send</button></form><p role=\"status\">Thanks</p><script>" + "\n".join(["// padding"] * 80) + "\ndocument.querySelector('form').addEventListener('submit', farSubmit); function farSubmit(){ fetch('/api'); }</script>"})
        self.assertNotIn("floor-fake-send", rule_ids(far_handler))
        jsx_string_handler = run_files({"page.jsx": "const tpl = '<button onclick=\"fetch(1)\">x</button>'; <form><button>Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertIn("floor-fake-send", rule_ids(jsx_string_handler))
        comment_handler = run_files({"page.html": "<!-- <button onclick=\"fetch('/api')\">x</button> --><form><button>Send</button></form><p role=\"status\">Thanks</p>"})
        self.assertIn("floor-fake-send", rule_ids(comment_handler))
        script_string_handler = run_files({"page.html": "<form><button>Send</button><script>const s = \" onclick='fetch(1)' \";</script></form><p role=\"status\">Thanks</p>"})
        self.assertIn("floor-fake-send", rule_ids(script_string_handler))
        comment_success_only = run_files({"page.jsx": "<form><button>Send</button></form><script>setSuccess(); // thanks</script>"})
        self.assertNotIn("floor-fake-send", rule_ids(comment_success_only))
        self.assertNotIn("floor-fake-send", rule_ids(audit_html("<form action=\"#\"><button>Send</button></form>")))
        self.assertNotIn("floor-fake-send", rule_ids(audit_html("<p role=\"status\">Thanks</p>")))
        self.assertNotIn("floor-fake-send", rule_ids(audit_html("<form><button>Thanks</button></form>")))

    def test_decorative_unlabeled(self):
        self.assertIn("floor-decorative-unlabeled", rule_ids(audit_html("<svg width=\"10\" height=\"10\"><circle cx=\"5\" cy=\"5\" r=\"4\"/></svg>")))
        self.assertIn("floor-decorative-unlabeled", rule_ids(audit_html("<canvas width=\"10\" height=\"10\"></canvas>")))
        self.assertNotIn("floor-decorative-unlabeled", rule_ids(audit_html("<svg aria-hidden=\"true\" width=\"10\" height=\"10\"><circle cx=\"5\" cy=\"5\" r=\"4\"/></svg>")))
        self.assertNotIn("floor-decorative-unlabeled", rule_ids(audit_html("<svg role=\"img\" aria-label=\"Trend\"><path d=\"M0 0h10\"/></svg>")))
        self.assertNotIn("floor-decorative-unlabeled", rule_ids(audit_html("<svg role=\"img\"><title>Trend</title><path d=\"M0 0h10\"/></svg>")))
        self.assertNotIn("floor-decorative-unlabeled", rule_ids(audit_html("<canvas width=\"10\" height=\"10\">Trend chart</canvas>")))
        self.assertNotIn("floor-decorative-unlabeled", rule_ids(audit_html("<code><svg><circle cx=\"5\" cy=\"5\" r=\"4\"/></svg></code>")))
        jsx = run_files({"page.jsx": "<svg aria-hidden={true}></svg><svg aria-hidden></svg>"})
        self.assertNotIn("floor-decorative-unlabeled", rule_ids(jsx))
        vue = run_files({"page.vue": "<template><svg :aria-hidden=\"true\"></svg><svg v-bind:aria-hidden=\"true\"></svg></template>"})
        self.assertNotIn("floor-decorative-unlabeled", rule_ids(vue))
        vue_false = run_files({"page.vue": "<template><svg :aria-hidden=\"false\"></svg></template>"})
        self.assertIn("floor-decorative-unlabeled", rule_ids(vue_false))
        self.assertIn("floor-decorative-unlabeled", rule_ids(audit_html("<svg aria-hidden=\"false\" width=\"10\" height=\"10\"></svg>")))

    def test_two_sticky(self):
        self.assertIn("floor-two-sticky", rule_ids(audit_css(".a { position: sticky; top: 0; } .b { position: sticky; top: 0; }")))
        self.assertIn("floor-two-sticky", rule_ids(audit_html("<div class=\"sticky top-0\">a</div><div class=\"sticky top-0\">b</div>")))
        self.assertNotIn("floor-two-sticky", rule_ids(audit_css(".a { position: sticky; top: 0; } .b { position: sticky; top: var(--banner-height); }")))
        self.assertNotIn("floor-two-sticky", rule_ids(audit_css(".a { position: sticky; } .b { position: sticky; }")))

    def test_reveal_hidden_at_rest(self):
        self.assertIn("floor-reveal-hidden-at-rest", rule_ids(audit_css(".reveal { opacity: 0; }")))
        self.assertIn("floor-reveal-hidden-at-rest", rule_ids(audit_css(".fade-up { visibility: hidden; }")))
        self.assertNotIn("floor-reveal-hidden-at-rest", rule_ids(audit_css(".js .reveal { opacity: 0; }")))
        self.assertNotIn("floor-reveal-hidden-at-rest", rule_ids(audit_css("html.js .reveal { opacity: 0; }")))
        self.assertNotIn("floor-reveal-hidden-at-rest", rule_ids(audit_css("[data-js=\"true\"] .reveal { opacity: 0; }")))
        self.assertIn("floor-reveal-hidden-at-rest", rule_ids(audit_css("body:not(.js) .reveal { opacity: 0; }")))
        self.assertIn("floor-reveal-hidden-at-rest", rule_ids(audit_css("[data-js=\"false\"] .reveal { opacity: 0; }")))
        self.assertNotIn("floor-reveal-hidden-at-rest", rule_ids(audit_css("@starting-style { .reveal { opacity: 0; } }")))
        self.assertNotIn("floor-reveal-hidden-at-rest", rule_ids(audit_css(".reveal { opacity: 0; animation: fade .4s both; }")))
        self.assertNotIn("floor-reveal-hidden-at-rest", rule_ids(audit_css(".hidden { opacity: 0; }")))

    def test_tracked_caps_label(self):
        self.assertIn("floor-tracked-caps-label", rule_ids(audit_css(".label { font-size: 12px; text-transform: uppercase; }")))
        self.assertIn("floor-tracked-caps-label", rule_ids(audit_css(".eyebrow { letter-spacing: .12em; }")))
        self.assertIn("floor-tracked-caps-label", rule_ids(audit_css(".nav a { font-size: 14px; font-variant: small-caps; }")))
        self.assertNotIn("floor-tracked-caps-label", rule_ids(audit_css("h1 { font-size: 64px; text-transform: uppercase; }")))
        self.assertNotIn("floor-tracked-caps-label", rule_ids(audit_css(".label { letter-spacing: .03em; }")))
        self.assertNotIn("floor-tracked-caps-label", rule_ids(audit_css(".wordmark { font-size: 12px; text-transform: uppercase; }")))
        self.assertIn("floor-tracked-caps-label", rule_ids(audit_css(".label { font-size: 10px; letter-spacing: .1rem; }")))
        self.assertIn("floor-tracked-caps-label", rule_ids(audit_html("<span class=\"text-xs uppercase tracking-wider\">New</span>")))
        self.assertNotIn("floor-tracked-caps-label", rule_ids(audit_html("<span class=\"text-base uppercase\">New</span>")))

    def test_uppercase_tight_heading(self):
        self.assertIn("floor-uppercase-tight-heading", rule_ids(audit_css(".hero { text-transform: uppercase; font-size: 64px; line-height: .9; }")))
        self.assertIn("floor-uppercase-tight-heading", rule_ids(audit_css(".display { text-transform: uppercase; font-size: 48px; line-height: 95%; }")))
        self.assertIn("floor-uppercase-tight-heading", rule_ids(audit_css(".hero { text-transform: uppercase; font-size: 64px; line-height: 99.9%; }")))
        self.assertNotIn("floor-uppercase-tight-heading", rule_ids(audit_css(".hero { text-transform: uppercase; font-size: 64px; line-height: 1em; }")))
        self.assertIn("floor-uppercase-tight-heading", rule_ids(audit_css(".hero { text-transform: uppercase; font-size: 64px; line-height: 0.98em; }")))
        self.assertNotIn("floor-uppercase-tight-heading", rule_ids(audit_css(".hero { text-transform: uppercase; font-size: 64px; line-height: 1.05; }")))
        self.assertNotIn("floor-uppercase-tight-heading", rule_ids(audit_css(".hero { text-transform: none; font-size: 64px; line-height: .9; }")))
        small = audit_css(".label { text-transform: uppercase; font-size: 12px; line-height: .9; }")
        self.assertNotIn("floor-uppercase-tight-heading", rule_ids(small))

    def test_bare_1fr_image_grid(self):
        self.assertIn("floor-bare-1fr-image-grid", rule_ids(audit_html("<div class=\"gallery\"><img src=\"a.jpg\" alt=\"a\"></div>", ".gallery { display: grid; grid-template-columns: 1fr 1fr; }")))
        self.assertIn("floor-bare-1fr-image-grid", rule_ids(audit_html("<div class=\"gallery\"><img src=\"a.jpg\" alt=\"a\"></div>", ".gallery { display: grid; grid-template-columns: repeat(2, 1fr); }")))
        self.assertNotIn("floor-bare-1fr-image-grid", rule_ids(audit_html("<div class=\"gallery\"><img src=\"a.jpg\" alt=\"a\"></div>", ".gallery { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }")))
        self.assertNotIn("floor-bare-1fr-image-grid", rule_ids(audit_html("<div class=\"layout\"><p>a</p><p>b</p></div>", ".layout { display: grid; grid-template-columns: 1fr 1fr; }")))
        nested = audit_html("<div class=\"gallery\"><img src=\"a.jpg\" alt=\"a\"></div>", ".gallery { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr)); }")
        self.assertNotIn("floor-bare-1fr-image-grid", rule_ids(nested))

    def test_root_descendant_selector_is_not_token_block(self):
        rep = audit_css(":root .hero { color: #fff; }")
        self.assertIn("floor-raw-color-literal", rule_ids(rep))
        self.assertIn("floor-raw-black-white", rule_ids(rep))
        self.assertNotIn("floor-raw-color-literal", rule_ids(audit_css(":root { --hero-ink: #fff; } .hero { color: var(--hero-ink); }")))

    def test_display_head_unbreakable(self):
        self.assertIn("floor-display-head-unbreakable", rule_ids(audit_html("<h1>Supercalifragilisticexpialidocious</h1>")))
        self.assertNotIn("floor-display-head-unbreakable", rule_ids(audit_html("<h1>Supercalifragilisticexpialidocious</h1>", "h1 { overflow-wrap: break-word; }")))
        self.assertNotIn("floor-display-head-unbreakable", rule_ids(audit_html("<h1>Short heading</h1>")))
        self.assertIn("floor-display-head-unbreakable", rule_ids(audit_html("<h1>Supercalifragilisticexpialidocious</h1>", "h1 { overflow-wrap: anywhere; }")))
        mixed = audit_html("<h1>Supercalifragilisticexpialidocious</h1>", ".lede { overflow-wrap: break-word; }")
        self.assertIn("floor-display-head-unbreakable", rule_ids(mixed))
        inherited = audit_html("<h1>Supercalifragilisticexpialidocious</h1>", "body { overflow-wrap: break-word; }")
        self.assertNotIn("floor-display-head-unbreakable", rule_ids(inherited))
        ancestor = audit_html("<div class=\"hero\"><h1>Supercalifragilisticexpialidocious</h1></div>", ".hero { overflow-wrap: break-word; }")
        self.assertNotIn("floor-display-head-unbreakable", rule_ids(ancestor))
        ordinary_h3 = audit_html("<h3>Supercalifragilisticexpialidocious</h3>")
        self.assertNotIn("floor-display-head-unbreakable", rule_ids(ordinary_h3))
        hero_h3 = audit_html("<div class=\"hero\"><h3>Supercalifragilisticexpialidocious</h3></div>")
        self.assertIn("floor-display-head-unbreakable", rule_ids(hero_h3))

    def test_stamp_opt_in(self):
        self.assertNotIn("floor-stamp-missing", rule_ids(audit_css(".x { color: var(--ink); }")))
        self.assertIn("floor-stamp-missing", rule_ids(audit_css(".x { color: var(--ink); }", require_stamp=True)))
        stamped = "/* Hallmark · pre-emit critique: P4 H4 E4 S4 R4 V4 · weakest: S, tightened the lede */\n.x { color: var(--ink); }"
        self.assertNotIn("floor-stamp-missing", rule_ids(audit_css(stamped, require_stamp=True)))
        charset = "@charset \"utf-8\";\n" + stamped
        self.assertNotIn("floor-stamp-missing", rule_ids(audit_css(charset, require_stamp=True)))
        late = "body { margin: 0; }\n" + stamped
        self.assertIn("floor-stamp-missing", rule_ids(audit_css(late, require_stamp=True)))
        filler = "\n".join(["/* filler %d */" % i for i in range(7)]) + "\n" + stamped
        self.assertIn("floor-stamp-missing", rule_ids(audit_css(filler, require_stamp=True)))
        fake_string = ".x::before { content: \"/* Hallmark · checked */\"; }\n.x { color: var(--ink); }"
        self.assertIn("floor-stamp-missing", rule_ids(audit_css(fake_string, require_stamp=True)))
        plain_comment = "/* Hallmark */\n.x { color: var(--ink); }"
        self.assertNotIn("floor-stamp-missing", rule_ids(audit_css(plain_comment, require_stamp=True)))
        lower_stamp = "/* hallmark */\n.x { color: var(--ink); }"
        self.assertIn("floor-stamp-missing", rule_ids(audit_css(lower_stamp, require_stamp=True)))
        tight_stamp = "/*Hallmark */\n.x { color: var(--ink); }"
        self.assertIn("floor-stamp-missing", rule_ids(audit_css(tight_stamp, require_stamp=True)))
        spaced_stamp = "/*  Hallmark */\n.x { color: var(--ink); }"
        self.assertNotIn("floor-stamp-missing", rule_ids(audit_css(spaced_stamp, require_stamp=True)))
        multi_unstamped = run_files({"styles.css": stamped, "b.css": ".y { color: var(--ink); }"}, require_stamp=True)
        self.assertIn("floor-stamp-missing", rule_ids(multi_unstamped))
        multi_stamped = run_files({"styles.css": stamped, "b.css": "/* Hallmark */\n.y { color: var(--ink); }"}, require_stamp=True)
        self.assertNotIn("floor-stamp-missing", rule_ids(multi_stamped))
        inline_unstamped = run_files({"index.html": "<!doctype html><html><head><style>.x { color: var(--ink); }</style></head><body><p>x</p></body></html>", "styles.css": stamped}, require_stamp=True)
        self.assertIn("floor-stamp-missing", rule_ids(inline_unstamped))


class ReflexRuleTests(unittest.TestCase):
    def test_reflex_gradient_text(self):
        multi = ":root { --a: hsl(20 70% 50%); --b: hsl(200 70% 50%); } .g { background: linear-gradient(90deg, var(--a), var(--b)); background-clip: text; }"
        self.assertIn("reflex-gradient-text", rule_ids(audit_css(multi)))
        literal = ".g { background: linear-gradient(90deg, #22c55e, #06b6d4); -webkit-background-clip: text; }"
        self.assertIn("reflex-gradient-text", rule_ids(audit_css(literal)))
        ramp = ":root { --a: hsl(220 60% 40%); --b: hsl(230 60% 50%); } .g { background: linear-gradient(90deg, var(--a), var(--b)); background-clip: text; }"
        self.assertNotIn("reflex-gradient-text", rule_ids(audit_css(ramp)))
        transparent_ramp = ":root { --a: hsl(20 70% 50%); --clear: transparent; } .g { background: linear-gradient(90deg, var(--a), var(--clear)); background-clip: text; }"
        self.assertNotIn("reflex-gradient-text", rule_ids(audit_css(transparent_ramp)))
        self.assertNotIn("reflex-gradient-text", rule_ids(audit_css(".g { background: linear-gradient(90deg, #22c55e, #06b6d4); }")))
        purple = ".g { background: linear-gradient(90deg, #667eea, #764ba2); background-clip: text; }"
        purple_rules = rule_ids(audit_css(purple))
        self.assertIn("floor-purple-gradient", purple_rules)
        self.assertNotIn("reflex-gradient-text", purple_rules)
        tw = audit_html("<span class=\"bg-clip-text bg-gradient-to-r from-green-400 to-teal-500\">x</span>")
        self.assertIn("reflex-gradient-text", rule_ids(tw))

    def test_reflex_generic_display(self):
        self.assertIn("reflex-generic-display", rule_ids(audit_css(":root { --font-display: Inter, sans-serif; }")))
        self.assertIn("reflex-generic-display", rule_ids(audit_css(".hero h1 { font-family: system-ui, sans-serif; }")))
        resolved = audit_css(":root { --font-display: Roboto, sans-serif; } h1 { font-family: var(--font-display); }")
        self.assertIn("reflex-generic-display", rule_ids(resolved))
        good = audit_css(":root { --font-display: \"Fraunces\", serif; } h1 { font-family: var(--font-display); }")
        self.assertNotIn("reflex-generic-display", rule_ids(good))
        self.assertIn("reflex-generic-display", rule_ids(audit_css(":root { --font-heading: Arial, sans-serif; }")))
        self.assertIn("reflex-generic-display", rule_ids(audit_css("h1 { font-family: \"Helvetica Neue\", sans-serif; }")))
        self.assertIn("reflex-generic-display", rule_ids(audit_css(":root { --head-font: Inter, sans-serif; } h1 { font-family: var(--head-font), sans-serif; }")))
        body_only = audit_css("body { font-family: Inter, sans-serif; }")
        self.assertNotIn("reflex-generic-display", rule_ids(body_only))

    def test_reflex_many_fonts(self):
        four = (":root { --font-display: \"Fraunces\", serif; --font-body: \"Public Sans\", sans-serif; "
                "--font-mono: \"JetBrains Mono\", monospace; } .x { font-family: Georgia, serif; }")
        self.assertIn("reflex-many-fonts", rule_ids(audit_css(four)))
        three = (":root { --font-display: \"Fraunces\", serif; --font-body: \"Public Sans\", sans-serif; "
                 "--font-mono: \"JetBrains Mono\", monospace; } body { font-family: var(--font-body); }")
        self.assertNotIn("reflex-many-fonts", rule_ids(audit_css(three)))
        duplicate = (":root { --font-display: \"Fraunces\", serif; --font-body: \"Public Sans\", sans-serif; "
                     "--font-body: \"Public Sans\", sans-serif; --font-mono: \"JetBrains Mono\", monospace; "
                     "--font-size: 16px; }")
        self.assertNotIn("reflex-many-fonts", rule_ids(audit_css(duplicate)))

    def test_reflex_glow_blur(self):
        self.assertIn("reflex-glow-blur", rule_ids(audit_css(".orb { filter: blur(32px); }")))
        self.assertIn("reflex-glow-blur", rule_ids(audit_css(".aurora { background: radial-gradient(circle, var(--a), transparent); }")))
        self.assertIn("reflex-glow-blur", rule_ids(audit_html("<div class=\"glow\">x</div>")))
        self.assertNotIn("reflex-glow-blur", rule_ids(audit_css(".x { filter: blur(2px); }")))
        self.assertNotIn("reflex-glow-blur", rule_ids(audit_css(".hero { background: radial-gradient(circle, var(--a), transparent); }")))
        self.assertNotIn("reflex-glow-blur", rule_ids(audit_css(".x { box-shadow: 0 8px 24px var(--shade); }")))

    def test_reflex_tailwind_swatch(self):
        self.assertIn("reflex-tailwind-swatch", rule_ids(audit_html("<div class=\"bg-indigo-500\">x</div>")))
        self.assertIn("reflex-tailwind-swatch", rule_ids(audit_html("<a class=\"hover:text-violet-600\" href=\"/x\">x</a>")))
        self.assertNotIn("reflex-tailwind-swatch", rule_ids(audit_html("<div class=\"bg-purple-500\">x</div>")))
        self.assertNotIn("reflex-tailwind-swatch", rule_ids(audit_html("<div class=\"bg-[#123456]\">x</div>")))

    def test_reflex_small_body_text(self):
        self.assertIn("reflex-small-body-text", rule_ids(audit_css("p { font-size: 11px; }")))
        self.assertIn("reflex-small-body-text", rule_ids(audit_css("button { font-size: 10px; }")))
        self.assertIn("reflex-small-body-text", rule_ids(audit_css(".prose { font-size: 0.7rem; }")))
        self.assertNotIn("reflex-small-body-text", rule_ids(audit_css("p { font-size: 12px; }")))
        self.assertNotIn("reflex-small-body-text", rule_ids(audit_css("button { font-size: 11px; }")))
        self.assertNotIn("reflex-small-body-text", rule_ids(audit_css("html { font-size: 62.5%; }")))

    def test_reflex_line_length(self):
        self.assertIn("reflex-line-length", rule_ids(audit_css(".prose { max-width: 90ch; }")))
        self.assertIn("reflex-line-length", rule_ids(audit_css("p { max-width: 30ch; }")))
        self.assertNotIn("reflex-line-length", rule_ids(audit_css(".prose { max-width: 65ch; }")))
        self.assertNotIn("reflex-line-length", rule_ids(audit_css(".lede { max-width: 30ch; }")))
        self.assertNotIn("reflex-line-length", rule_ids(audit_css("p { max-width: 100%; }")))

    def test_reflex_accented_heading(self):
        self.assertIn("reflex-accented-heading", rule_ids(audit_html("<h1>Build <span class=\"accent\">better</span> pages</h1>")))
        self.assertIn("reflex-accented-heading", rule_ids(audit_html("<h2>Save <mark>time</mark> now</h2>")))
        self.assertIn("reflex-accented-heading", rule_ids(audit_html("<h1>Build <strong>fast</strong> pages</h1>")))
        self.assertNotIn("reflex-accented-heading", rule_ids(audit_html("<h1>Build better pages</h1>")))
        self.assertNotIn("reflex-accented-heading", rule_ids(audit_html("<h1><strong>Build fast pages</strong></h1>")))

    def test_reflex_three_icon_cards(self):
        cards = (
            "<article class=\"card\"><svg aria-hidden=\"true\" width=\"12\" height=\"12\"><circle cx=\"6\" cy=\"6\" r=\"5\"/></svg><h3>Fast</h3><p>Ship now.</p></article>"
            "<article class=\"card\"><svg aria-hidden=\"true\" width=\"12\" height=\"12\"><circle cx=\"6\" cy=\"6\" r=\"5\"/></svg><h3>Secure</h3><p>Stay safe.</p></article>"
            "<article class=\"card\"><svg aria-hidden=\"true\" width=\"12\" height=\"12\"><circle cx=\"6\" cy=\"6\" r=\"5\"/></svg><h3>Scalable</h3><p>Grow more.</p></article>"
        )
        self.assertIn("reflex-three-icon-cards", rule_ids(audit_html("<div class=\"features grid\">" + cards + "</div>")))
        two = (
            "<article class=\"card\"><svg aria-hidden=\"true\" width=\"12\" height=\"12\"><circle cx=\"6\" cy=\"6\" r=\"5\"/></svg><h3>Fast</h3></article>"
            "<article class=\"card\"><svg aria-hidden=\"true\" width=\"12\" height=\"12\"><circle cx=\"6\" cy=\"6\" r=\"5\"/></svg><h3>Secure</h3></article>"
        )
        self.assertNotIn("reflex-three-icon-cards", rule_ids(audit_html("<div class=\"features grid\">" + two + "</div>")))
        no_icon = (
            "<article class=\"card\"><h3>Fast</h3><p>Ship now.</p></article>"
            "<article class=\"card\"><h3>Secure</h3><p>Stay safe.</p></article>"
            "<article class=\"card\"><h3>Scalable</h3><p>Grow more.</p></article>"
        )
        self.assertNotIn("reflex-three-icon-cards", rule_ids(audit_html("<div class=\"features grid\">" + no_icon + "</div>")))
        self.assertNotIn("reflex-three-icon-cards", rule_ids(audit_html("<div class=\"items\">" + cards + "</div>")))

    def test_reflex_unverified_metric(self):
        for text in ("<p>Trusted by 10,000+ teams.</p>", "<p>Rated 4.9/5 by builders.</p>", "<p>10x faster deploys.</p>"):
            with self.subTest(text=text):
                rep = audit_html(text)
                hits = [f for f in rep["findings"] if f["rule"] == "reflex-unverified-metric"]
                self.assertTrue(hits, text)
                self.assertTrue(all(f["severity"] == "warn" for f in hits))
        self.assertNotIn("reflex-unverified-metric", rule_ids(audit_html("<p>Open Monday to Friday in Room 18.</p>")))

    def test_reflex_stock_footer(self):
        rep = audit_html("<footer><p>All rights reserved.</p></footer>")
        self.assertIn("reflex-stock-footer", rule_ids(rep))
        self.assertNotIn("reflex-stock-footer", rule_ids(audit_html("<footer><p>CareLoop Clinic, 18 Willow Court.</p></footer>")))


    def test_focus_ring_zero_alpha_is_not_visible(self):
        for css in (
            "button:focus-visible { box-shadow: 0 0 0 3px #0000; }",
            "button:focus-visible { box-shadow: 0 0 0 3px rgb(0 0 0 / 0); }",
            "button:focus-visible { box-shadow: 0 0 0 0 var(--focus); }",
            "button:focus-visible { outline: 2px solid #0000; }",
        ):
            with self.subTest(css=css):
                html = "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } " + css + "</style></head><body><button>Go</button></body></html>"
                self.assertIn("floor-focus-visible-missing", rule_ids(run_files({"index.html": html})))
        good = "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } button:focus-visible { box-shadow: 0 0 0 3px var(--focus); }</style></head><body><button>Go</button></body></html>"
        self.assertNotIn("floor-focus-visible-missing", rule_ids(run_files({"index.html": good})))
        for var_css in (
            ":root { --ghost: #0000; } button:focus-visible { outline: 2px solid var(--ghost); }",
            ":root { --zero-shadow: 0 0 0 0 #000; } button:focus-visible { box-shadow: var(--zero-shadow); }",
        ):
            with self.subTest(var_css=var_css):
                html = "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } " + var_css + "</style></head><body><button>Go</button></body></html>"
                self.assertIn("floor-focus-visible-missing", rule_ids(run_files({"index.html": html})))
        ring_var = "<!doctype html><html><head><style>:root { --x: #123456; --focus: #123456; } html, body { overflow-x: clip; } :root { --ring: 0 0 0 3px #000; } button:focus-visible { box-shadow: var(--ring); }</style></head><body><button>Go</button></body></html>"
        self.assertNotIn("floor-focus-visible-missing", rule_ids(run_files({"index.html": ring_var})))

if __name__ == "__main__":
    unittest.main()

