import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import audit as au  # noqa: E402


def run_cli(args, timeout=60):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "audit.py")] + args,
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=timeout,
    )


class AuditCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / "proj"
        self.project.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content):
        p = self.project / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def make_contract(self, colors=None, fonts=None, stack=None):
        data = {
            "schema": 1,
            "brief": "test brief",
            "stack": stack,
            "palette": {"primary": "#112233"},
            "typography": {"heading": "Figtree", "body": "Noto Sans"},
            "allowed_colors": colors if colors is not None else ["#112233", "#FFFFFF", "#000000"],
            "allowed_fonts": fonts if fonts is not None else ["Figtree", "Noto Sans"],
            "product": {"product_type": "Test Product"},
        }
        p = self.root / "contract.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        return au.load_contract(p), p

    def run_audit(self, contract=None, **kwargs):
        return au.audit_project(self.project, contract=contract, **kwargs)

    def rules_for(self, report):
        return [f["rule"] for f in report["findings"]]

    # ---- parse attribute helpers ----
    def test_has_attr_variants(self):
        self.assertTrue(au.has_attr('x alt="a"', "alt"))
        self.assertTrue(au.has_attr('x :aria-label="a"', "aria-label"))
        self.assertTrue(au.has_attr('x v-bind:title="a"', "title"))
        self.assertFalse(au.has_attr("x data-alt=\"a\"", "alt"))

    def test_normalize_hex(self):
        self.assertEqual(au.normalize_hex("#abc"), "#AABBCC")
        self.assertEqual(au.normalize_hex("aabbcc"), "#AABBCC")
        self.assertIsNone(au.normalize_hex("#abcd"))
        self.assertIsNone(au.normalize_hex("nope"))

    # ---- accessibility rules ----
    def test_img_missing_alt(self):
        self.write("a.html", '<html lang="en"><body><img src="x.png"></body></html>')
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-img-alt"])

    def test_img_alt_variants_clean(self):
        self.write("a.html", '<html lang="en"><body><img src="x.png" alt=""><img src="y.png" alt="A dog"><img src="z.png" aria-hidden="true"><img src="w.png" role="presentation"><img {...props}></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_control_label_icon_only(self):
        self.write("a.html", '<html lang="en"><body><button><svg><path d="M0 0"/></svg></button></body></html>')
        self.assertIn("a11y-control-label", self.rules_for(self.run_audit()))

    def test_control_label_variants_clean(self):
        self.write("a.html", '<html lang="en"><body><button>Save</button><button aria-label="Close"><svg/></button><button title="Help"><svg/></button><button><span>{label}</span></button><button :aria-label="closeLabel"><svg/></button><button {...props}><svg/></button><button><img src="x.png" alt="Print"></button><button><svg><title>Search</title></svg></button></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_form_label_missing(self):
        self.write("a.html", '<html lang="en"><body><input type="email" placeholder="Email"><textarea placeholder="x"></textarea><select><option>One</option></select></body></html>')
        rules = self.rules_for(self.run_audit())
        self.assertEqual(rules.count("a11y-form-label"), 3)

    def test_form_label_variants_clean(self):
        self.write("a.html", '<html lang="en"><body><label for="email">Email</label><input id="email" type="email"><label>Phone <input type="tel"></label><select aria-label="Dept"><option>A</option></select><textarea title="Notes"></textarea><input type="hidden" name="x"><input {...props}></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_form_label_jsx_htmlfor(self):
        self.write("a.jsx", '<html lang="en"><body><label htmlFor="email">Email</label><input id="email" /><input aria-label="Search" /></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_outline_removed(self):
        self.write("a.css", "button:focus { outline: none; }\n")
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-outline-removed"])
        self.write("a.css", "button:focus { outline: 0px; }\n")
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-outline-removed"])
        self.write("a.css", "button:focus { outline: 0rem !important; }\n")
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-outline-removed"])

    def test_outline_with_focus_visible_clean(self):
        self.write("a.css", "button:focus { outline: 0; }\nbutton:focus-visible { outline: 2px solid #112233; }\n")
        self.assertNotIn("a11y-outline-removed", self.rules_for(self.run_audit()))

    def test_outline_with_focus_visible_box_shadow_clean(self):
        self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { box-shadow: 0 0 0 3px #112233; }\n")
        self.assertNotIn("a11y-outline-removed", self.rules_for(self.run_audit()))
        self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { outline: none; box-shadow: none; }\n")
        self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()))
        self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { outline: 0; box-shadow: 0 0 0 0 red; }\n")
        self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()))
        self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { outline: 2px solid transparent; }\n")
        self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()))
        self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { box-shadow: 0 0 0 2px transparent; }\n")
        self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()))
        self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { outline: 2px solid rgb(0 0 0 / 0); }\n")
        self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()))
        self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { box-shadow: 0 0 0 2px hsl(0 0% 0% / 0); }\n")
        self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()))
        for sh in ("outline: 2px solid #00000000;", "outline: 2px solid rgba(0,0,0,0%);", "box-shadow: 0 0 0 2px #0000;", "outline: 0.0em;"):
            self.write("a.css", "button:focus { outline: none; }\nbutton:focus-visible { " + sh + " }\n")
            self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()), sh)

    def test_zoom_disabled(self):
        self.write("a.html", '<html lang="en"><head><meta name="viewport" content="width=device-width, user-scalable=no"></head></html>')
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-zoom-disabled"])
        self.write("a.html", '<html lang="en"><head><meta name="viewport" content="width=device-width, maximum-scale=2"></head></html>')
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-zoom-disabled"])

    def test_zoom_clean(self):
        self.write("a.html", '<html lang="en"><head><meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=5"></head></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_html_lang_missing(self):
        self.write("a.html", "<html><body>Hello</body></html>")
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-html-lang"])

    def test_html_lang_present_clean(self):
        self.write("a.html", '<html lang="zh-CN"><body>Hello</body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_iframe_title(self):
        self.write("a.html", '<html lang="en"><body><iframe src="x"></iframe></body></html>')
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-iframe-title"])
        self.write("a.html", '<html lang="en"><body><iframe title="Map" src="x"></iframe></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_positive_tabindex(self):
        self.write("a.html", '<html lang="en"><body><div tabindex="2">x</div><div tabindex="0">y</div><div data-tabindex="2">z</div><div tabIndex={3}>w</div></body></html>')
        rules = self.rules_for(self.run_audit())
        self.assertEqual(rules.count("a11y-tabindex-positive"), 2)

    def test_keyboard_click(self):
        self.write("a.html", '<html lang="en"><body><div onclick="go()">x</div><span @click="go">y</span></body></html>')
        rules = self.rules_for(self.run_audit())
        self.assertEqual(rules.count("a11y-keyboard-click"), 2)

    def test_keyboard_click_clean_with_role_and_tabindex(self):
        self.write("a.html", '<html lang="en"><body><div role="button" tabindex="0" onclick="go()">x</div></body></html>')
        self.assertIn("a11y-keyboard-click", self.rules_for(self.run_audit()))
        self.write("a.html", '<html lang="en"><body><div role="button" tabindex="-1" onclick="go()" onkeydown="go()">x</div></body></html>')
        self.assertIn("a11y-keyboard-click", self.rules_for(self.run_audit()))
        self.write("a.html", '<html lang="en"><body><div role="button" tabindex="0" onclick="go()" onkeydown="">x</div></body></html>')
        self.assertIn("a11y-keyboard-click", self.rules_for(self.run_audit()))
        self.write("a.html", '<html lang="en"><body><div role="" tabindex="0" onclick="go()" onkeydown="go()">x</div><div role="banana" tabindex="0" onclick="go()" onkeydown="go()">y</div><div role="presentation" tabindex="0" onclick="go()" onkeydown="go()">p</div><div role="button" tabindex="foo" onclick="go()" onkeydown="go()">f</div><div role="button" tabindex="+1" onclick="go()" onkeydown="go()">q</div><div role="button" tabindex="0px" onclick="go()" onkeydown="go()">z</div></body></html>')
        self.assertEqual(self.rules_for(self.run_audit()).count("a11y-keyboard-click"), 6)
        self.write("a.html", '<html lang="en"><body><div role="button" tabindex="0" onclick="go()" onkeydown="go()">x</div><div role="button" tabindex="0" onclick="go()" ONKEYDOWN="go()">y</div><span role="button" tabindex="0" on:click="go" on:keydown="go">z</span><div role="button" tabindex="0" on:click|preventDefault="go()" on:keydown|preventDefault="go()">s</div><div role="button" tabindex="0" v-on:click.prevent="go()" v-on:keydown.enter="go()">v</div><button onclick="go()">ok</button></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_motion_without_reduced_motion(self):
        self.write("a.css", ".spin { animation: spin 1s linear infinite; }\n@keyframes spin { to { transform: rotate(1turn); } }\n")
        self.assertEqual(self.rules_for(self.run_audit()), ["a11y-motion-preferences"])
        self.write("a.css", ".x { transition: all 0s; }\n.y { animation: spin 0s; }\n")
        self.assertEqual(self.run_audit()["findings"], [])

    def test_motion_with_reduced_motion_clean(self):
        self.write("a.css", ".spin { animation: spin 1s; }\n@media (prefers-reduced-motion: reduce) { .spin { animation: none; } }\n")
        self.assertEqual(self.run_audit()["findings"], [])

    def test_focus_visible_in_code_block_does_not_suppress_outline_rule(self):
        self.write("a.css", "button:focus { outline: none; }\n")
        self.write("a.html", '<html lang="en"><body><pre><code>:focus-visible { outline: 2px solid red; }</code></pre></body></html>')
        self.assertIn("a11y-outline-removed", self.rules_for(self.run_audit()))

    def test_reduced_motion_in_code_block_does_not_suppress_motion_rule(self):
        self.write("a.css", ".spin { animation: spin 1s; }\n")
        self.write("a.html", '<html lang="en"><body><pre><code>@media (prefers-reduced-motion: reduce) {}</code></pre></body></html>')
        self.assertIn("a11y-motion-preferences", self.rules_for(self.run_audit()))

    # ---- AI-template / slop rules ----
    def test_purple_gradient_css(self):
        self.write("a.css", ".hero { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }\n")
        self.assertEqual(self.rules_for(self.run_audit()), ["slop-purple-gradient"])
        self.write("a.css", ".hero { background: linear-gradient(135deg, rgba(255,255,255,0.1) 0%, #667eea 60%, #764ba2 100%); }\n")
        self.assertEqual(self.rules_for(self.run_audit()), ["slop-purple-gradient"])

    def test_purple_gradient_tailwind(self):
        self.write("a.html", '<html lang="en"><body><div class="bg-gradient-to-r from-purple-500 to-indigo-600">x</div></body></html>')
        self.assertEqual(self.rules_for(self.run_audit()), ["slop-purple-gradient"])

    def test_non_purple_gradient_clean(self):
        self.write("a.css", ".hero { background: linear-gradient(135deg, #112233, #223344); }\n")
        self.assertEqual(self.run_audit()["findings"], [])

    def test_gradient_text(self):
        self.write("a.css", ".t { background: linear-gradient(90deg, #667eea, #764ba2); -webkit-background-clip: text; }\n")
        rules = self.rules_for(self.run_audit())
        self.assertIn("slop-gradient-text", rules)
        self.assertIn("slop-purple-gradient", rules)

    def test_gradient_text_tailwind(self):
        self.write("a.html", '<html lang="en"><body><h1 class="bg-gradient-to-r bg-clip-text text-transparent">Hi</h1></body></html>')
        self.assertIn("slop-gradient-text", self.rules_for(self.run_audit()))

    def test_emoji_button(self):
        self.write("a.html", '<html lang="en"><body><button>🚀</button></body></html>')
        rules = self.rules_for(self.run_audit())
        self.assertIn("slop-emoji-icon", rules)
        self.assertIn("a11y-control-label", rules)

    def test_emoji_icon_class(self):
        self.write("a.html", '<html lang="en"><body><span class="feature-icon">✨</span></body></html>')
        self.assertEqual(self.rules_for(self.run_audit()), ["slop-emoji-icon"])

    def test_emoji_in_normal_copy_clean(self):
        self.write("a.html", '<html lang="en"><body><p>Great job 🎉</p><button>🚀 Launch</button></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    def test_slop_copy_english_and_chinese(self):
        self.write("a.html", '<html lang="en"><body>\n<h1>Unlock the power of seamless healthcare</h1>\n<p>赋能医疗，一站式解决方案</p>\n</body></html>')
        rules = self.rules_for(self.run_audit())
        self.assertEqual(rules.count("slop-copy"), 2)

    def test_placeholder_identity(self):
        self.write("a.html", '<html lang="zh-CN"><body>\n<p>John Doe, Acme Corp</p>\n<p>Lorem ipsum dolor sit amet</p>\n<p>示例公司</p>\n</body></html>')
        rules = self.rules_for(self.run_audit())
        self.assertEqual(rules.count("slop-lorem-identity"), 3)

    def test_code_blocks_and_comments_masked(self):
        self.write("a.html", '<html lang="en"><body><pre><code>outline: none; John Doe; Elevate your workflow; linear-gradient(#667eea,#764ba2);</code></pre><!-- <img src="x"> --></body></html>')
        self.assertEqual(self.run_audit()["findings"], [])

    # ---- contract drift ----
    def test_contract_color_drift(self):
        contract, _ = self.make_contract()
        self.write("a.css", ".a { color: #112233; background: #ff00aa; }\n")
        report = self.run_audit(contract=contract)
        self.assertEqual(self.rules_for(report), ["contract-color-drift"])
        self.assertIn("#FF00AA", report["findings"][0]["message"])
        self.write("a.css", ".a { color: #112233; background: rgb(255, 0, 170); border-color: hsl(300 100% 50%); }\n")
        report2 = self.run_audit(contract=contract)
        self.assertEqual(self.rules_for(report2), ["contract-color-drift"])
        self.assertIn("#FF00AA", report2["findings"][0]["message"])
        self.assertIn("#FF00FF", report2["findings"][0]["message"])

    def test_contract_color_clean_and_short_hex(self):
        contract, _ = self.make_contract(colors=["#112233", "#FFFFFF"])
        self.write("a.css", ".a { color: #123; background: #fff; border-color: #112233; }\n")
        self.assertEqual(self.run_audit(contract=contract)["findings"], [])
        self.write("a.css", "#abc { color: #112233; }\n#abc:hover { color: #112233; }\n#abc, .x { border-color: #112233; }\n")
        self.assertEqual(self.run_audit(contract=contract)["findings"], [])
        self.write("a.css", ".x { color: rgb(17 34 51); background: rgba(17, 34, 51, 0.5); border-color: hsla(0, 0%, 100%, 0.8); outline-color: rgba(255, 0, 170, 0); }\n")
        self.assertEqual(self.run_audit(contract=contract)["findings"], [])

    def test_contract_color_ignores_href_anchor(self):
        contract, _ = self.make_contract()
        self.write("a.html", '<html lang="en"><body><a href="#ff00aa">Jump</a></body></html>')
        self.assertEqual(self.run_audit(contract=contract)["findings"], [])

    def test_contract_color_inline_style_and_style_block(self):
        contract, _ = self.make_contract()
        self.write("a.html", '<html lang="en"><head><style>.x{color:#ff00aa}</style></head><body><div style="color: #00ff00">x</div></body></html>')
        report = self.run_audit(contract=contract)
        self.assertIn("contract-color-drift", self.rules_for(report))

    def test_contract_font_drift(self):
        contract, _ = self.make_contract()
        self.write("a.css", 'body { font-family: Inter, sans-serif; }\nh1 { font-family: "Figtree", sans-serif; }\np { font-family: var(--font-body); }\n')
        report = self.run_audit(contract=contract)
        self.assertEqual(self.rules_for(report), ["contract-font-drift"])
        self.assertIn("Inter", report["findings"][0]["message"])

    def test_contract_font_clean_and_generic(self):
        contract, _ = self.make_contract()
        self.write("a.css", 'body { font-family: "Noto Sans", sans-serif; }\ncode { font-family: monospace; }\n.x { font-family: inherit; }\n')
        self.assertEqual(self.run_audit(contract=contract)["findings"], [])

    def test_contract_inline_font_style(self):
        contract, _ = self.make_contract()
        self.write("a.html", '<html lang="en"><body><p style="font-family: Poppins">x</p></body></html>')
        self.assertEqual(self.rules_for(self.run_audit(contract=contract)), ["contract-font-drift"])

    # ---- accept / strict / CLI ----
    def test_accept_exact_rule_downgrades(self):
        self.write("a.html", '<html lang="en"><body><img src="x"></body></html>')
        report = self.run_audit(accept=["a11y-img-alt"])
        self.assertEqual(report["findings"], [])
        self.assertEqual(len(report["accepted_findings"]), 1)
        self.assertFalse(report["summary"]["failed"])

    def test_accept_is_exact(self):
        self.write("a.html", '<html lang="en"><body><img src="x"></body></html>')
        with self.assertRaises(au.AuditError):
            self.run_audit(accept=["a11y"])
        with self.assertRaises(au.AuditError):
            self.run_audit(accept=["nonexistent-rule"])

    def test_strict_turns_warning_into_fail(self):
        self.write("a.html", "<html><body>Hello</body></html>")
        self.assertTrue(self.run_audit()["summary"]["failed"] is False)
        self.assertEqual(self.run_audit()["verdict"], "PASS")
        self.assertTrue(self.run_audit(strict=True)["summary"]["failed"])

    def test_error_fails_even_without_strict(self):
        self.write("a.html", '<html lang="en"><body><img src="x"></body></html>')
        report = self.run_audit()
        self.assertTrue(report["summary"]["failed"])
        self.assertEqual(report["verdict"], "FAIL")

    def test_skip_directories(self):
        self.write("node_modules/pkg/bad.html", '<img src="x">')
        self.write(".hidden/bad.html", '<img src="x">')
        self.write("dist/bad.html", '<img src="x">')
        self.write("ok.html", '<html lang="en"><body>ok</body></html>')
        report = self.run_audit()
        self.assertEqual(report["files_scanned"], ["ok.html"])
        self.assertEqual(report["findings"], [])

    def test_unsupported_file_and_missing_target(self):
        self.write("a.txt", "hello")
        with self.assertRaises(au.AuditError):
            self.run_audit()
        with self.assertRaises(au.AuditError):
            au.audit_project(self.root / "missing")

    def test_single_file_target(self):
        p = self.write("a.html", '<html><body>Hello</body></html>')
        report = au.audit_project(p)
        self.assertEqual(report["files_scanned"], ["a.html"])
        self.assertEqual(report["findings"][0]["rule"], "a11y-html-lang")

    def test_max_file_bytes_skips_large(self):
        self.write("big.html", '<html lang="en"><body>' + ("x" * 500) + "</body></html>")
        self.write("ok.html", '<html lang="en"><body>ok</body></html>')
        report = self.run_audit(max_bytes=200)
        self.assertEqual(report["skipped_large"], ["big.html"])
        self.assertEqual(report["files_scanned"], ["ok.html"])

    def test_binary_file_skipped(self):
        (self.project / "bin.html").write_bytes(b"\x00\x01\x02" * 100)
        self.write("ok.html", '<html lang="en"><body>ok</body></html>')
        report = self.run_audit()
        self.assertEqual(report["files_scanned"], ["ok.html"])
        self.assertEqual(report["skipped_binary"], ["bin.html"])

    def test_stack_validated(self):
        self.write("a.html", '<html lang="en"><body>ok</body></html>')
        report = self.run_audit(stack="react")
        self.assertEqual(report["stack"], "react")
        with self.assertRaises(au.AuditError):
            self.run_audit(stack="no-such-stack")

    def test_contract_stack_used_when_cli_omitted(self):
        contract, _ = self.make_contract(stack="nextjs")
        self.write("a.html", '<html lang="en"><body>ok</body></html>')
        report = self.run_audit(contract=contract)
        self.assertEqual(report["stack"], "nextjs")
        bad = dict(contract)
        bad["stack"] = "bogus-stack"
        with self.assertRaises(au.AuditError):
            self.run_audit(contract=bad)

    def test_bad_contract_rejected(self):
        p = self.root / "bad.json"
        p.write_text("{bad", encoding="utf-8")
        with self.assertRaises(au.AuditError):
            au.load_contract(p)
        p.write_text(json.dumps({"schema": 2}), encoding="utf-8")
        with self.assertRaises(au.AuditError):
            au.load_contract(p)
        p.write_text(json.dumps({"schema": 1, "palette": {}, "typography": {}, "allowed_colors": [], "allowed_fonts": []}), encoding="utf-8")
        with self.assertRaises(au.AuditError):
            au.load_contract(p)

    def test_deterministic_findings_order(self):
        self.write("b.html", '<html><body><img src="x"></body></html>')
        self.write("a.html", '<html lang="en"><body><button><svg/></button></body></html>')
        r1 = self.run_audit()
        r2 = self.run_audit()
        self.assertEqual(r1, r2)
        self.assertEqual(r1["findings"][0]["file"], "a.html")
        self.assertEqual(r1["findings"][0]["rule"], "a11y-control-label")
        self.assertEqual(r1["findings"][1]["file"], "b.html")
        self.assertEqual({f["rule"] for f in r1["findings"]}, {"a11y-control-label", "a11y-html-lang", "a11y-img-alt"})

    def test_markdown_render(self):
        self.write("a.html", '<html><body><img src="x"></body></html>')
        report = self.run_audit()
        self.assertIn("verify rendered layout", report["disclaimer"])
        text = au.render_markdown(report)
        for needle in ("# UI UX Design Audit", "Verdict: **FAIL**", "a11y-img-alt", "Fix:", "Cite:", "a11y-html-lang"):
            self.assertIn(needle, text)

    def test_cli_exit_codes(self):
        self.write("a.html", '<html><body><img src="x"></body></html>')
        r = run_cli([str(self.project)])
        self.assertEqual(r.returncode, 1, r.stderr)
        r = run_cli([str(self.project), "--json"])
        self.assertEqual(r.returncode, 1)
        data = json.loads(r.stdout)
        self.assertEqual(data["verdict"], "FAIL")
        r = run_cli([str(self.root / "missing")])
        self.assertEqual(r.returncode, 2)
        self.assertIn("AUDIT ERROR", r.stderr)

    def test_cli_strict_and_accept(self):
        self.write("a.html", "<html><body>Hello</body></html>")
        self.assertEqual(run_cli([str(self.project)]).returncode, 0)
        self.assertEqual(run_cli([str(self.project), "--strict"]).returncode, 1)
        self.assertEqual(run_cli([str(self.project), "--strict", "--accept", "a11y-html-lang"]).returncode, 0)
        self.assertEqual(run_cli([str(self.project), "--accept", "bogus"]).returncode, 2)

    def test_examples_slop_and_clean(self):
        examples = ROOT / "examples"
        contract_path = examples / "demo-slop" / "contract.json"
        self.assertTrue(contract_path.exists())
        html = (examples / "demo-clean" / "index.html").read_text(encoding="utf-8")
        for ref in re.findall(r'(?:src|href)="([^"]+)"', html):
            if ref.startswith(("#", "http://", "https://", "mailto:")):
                continue
            self.assertTrue((examples / "demo-clean" / ref).exists(), ref)
        r_slop = run_cli([str(examples / "demo-slop"), "--contract", str(contract_path), "--strict", "--json"])
        self.assertEqual(r_slop.returncode, 1, r_slop.stderr)
        data = json.loads(r_slop.stdout)
        rules = {f["rule"] for f in data["findings"]}
        for rule in ("a11y-img-alt", "a11y-control-label", "a11y-form-label", "slop-purple-gradient",
                     "contract-color-drift", "contract-font-drift", "a11y-outline-removed"):
            self.assertIn(rule, rules)
        self.assertGreaterEqual(data["summary"]["errors"], 5)
        r_clean = run_cli([str(examples / "demo-clean"), "--contract", str(contract_path), "--strict", "--json"])
        self.assertEqual(r_clean.returncode, 0, r_clean.stdout + r_clean.stderr)
        data_clean = json.loads(r_clean.stdout)
        self.assertEqual(data_clean["verdict"], "PASS")
        self.assertEqual(data_clean["findings"], [])
        self.assertIn("map.html", data_clean["files_scanned"])


if __name__ == "__main__":
    unittest.main()

