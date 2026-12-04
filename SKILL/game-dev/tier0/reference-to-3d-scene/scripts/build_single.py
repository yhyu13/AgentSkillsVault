# -*- coding: utf-8 -*-
"""Inline a JS bundle into an HTML template -> one self-contained file.

Usage: python build_single.py <template.html> <bundle.js> <out.html>

The template must contain exactly one of:
  <script src="bundle.js"></script>   (replaced by the inlined bundle)
Refuses to write when the bundle contains "</script" (would break the tag).
"""
import sys, pathlib

tpl, js, out = map(pathlib.Path, sys.argv[1:4])
html = tpl.read_text(encoding="utf-8")
bundle = js.read_text(encoding="utf-8")
if "</script" in bundle:
    sys.exit("bundle contains '</script' — escape it before inlining")
needle = '<script src="bundle.js"></script>'
if needle not in html:
    sys.exit("template has no '<script src=\"bundle.js\"></script>' marker")
html = html.replace(needle, "<script>\n" + bundle + "\n</script>")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html, encoding="utf-8")
print(out, out.stat().st_size)
