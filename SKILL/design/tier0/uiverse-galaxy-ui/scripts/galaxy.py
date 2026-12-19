#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline index, search, audit and extract tool for Uiverse Galaxy components.

Uiverse Galaxy (https://github.com/uiverse-io/galaxy) is a collection of
standalone HTML/CSS/Tailwind UI elements. This CLI makes the collection usable
by an agent without pasting blindly:

  index       scan a local galaxy checkout into a deterministic JSON index
  search      query components by keyword, category, tech and motion
  audit       lint one component (licensing, a11y, motion, JS, external assets)
  extract     scope selectors/keyframes, split HTML/CSS, add MIT attribution
  categories  print category counts

Standard library only (Python 3.9+). Exit codes: 0 ok, 2 validation refusal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = 2
INTERACTIVE_TAGS = {"button", "a", "input", "select", "textarea", "summary"}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
STYLE_OPEN_RE = re.compile(r"<style\b", re.I)
STYLE_CLOSE_RE = re.compile(r"</style\s*>", re.I)
STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
SCRIPT_RE = re.compile(r"<script\b[^>]*>(.*?)</script\s*>", re.I | re.S)
SCRIPT_TAG_RE = re.compile(r"<script\b", re.I)
TAILWIND_EXACT = {
    "flex", "inline-flex", "grid", "hidden", "block", "inline-block", "relative",
    "absolute", "fixed", "sticky", "static", "uppercase", "lowercase", "italic",
    "underline", "truncate", "antialiased", "overflow-hidden", "cursor-pointer",
}
TAILWIND_PREFIX = re.compile(
    r"^(?:hover|focus|focus-visible|active|disabled|dark|group-hover|sm|md|lg|xl|2xl|"
    r"motion-reduce|motion-safe):"
    r"|^(?:bg|text|border|rounded|shadow|ring|outline|font|leading|tracking|gap|space|"
    r"grid-cols|col-span|row-span|items|justify|content|self|place|flex|order|"
    r"w|h|min-w|min-h|max-w|max-h|p|px|py|pt|pb|pl|pr|m|mx|my|mt|mb|ml|mr|"
    r"transition|duration|delay|ease|animate|scale|rotate|translate|skew|opacity|"
    r"z|inset|top|left|right|bottom|overflow|object|aspect|list|divide|backdrop|"
    r"blur|brightness|contrast|grayscale|invert|saturate|sepia)-",
    re.I,
)
EXTERNAL_URL_RE = re.compile(r"https?://[^\s\"'<>)]+", re.I)
JS_URL_RE = re.compile(r"(?:href|src|action|formaction)\s*=\s*[\"']\s*javascript:", re.I)
KEYFRAMES_RE = re.compile(
    r"@(?:-(?:webkit|moz|o|ms)-)?keyframes\s+(-?[A-Za-z_][\w-]*)", re.I)
KEYFRAMES_AT_RE = re.compile(r"^@(?:-(?:webkit|moz|o|ms)-)?keyframes\b", re.I)
CLASS_ATTR_RE = re.compile(
    r'(?<![\w-])class\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))',
    re.I | re.S,
)
NON_SCOPED_AT_RULES = (
    "@keyframes", "@-webkit-keyframes", "@-moz-keyframes", "@-o-keyframes", "@-ms-keyframes",
    "@font-face", "@font-feature-values", "@property", "@page",
    "@counter-style",
)

MIT_FALLBACK = """MIT License

Copyright (c) 2023 Uiverse.io

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


class CliError(Exception):
    """Validation refusal; main() prints it to stderr and exits with code 2."""


# --------------------------------------------------------------------------
# Parsing helpers
# --------------------------------------------------------------------------

def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def raw_sha256(path: Path):
    raw = path.read_bytes()
    return hashlib.sha256(raw).hexdigest(), len(raw)


def parse_source_meta(text: str):
    """Return (author, tags, source, original_comment_line)."""
    author, tags, source, comment_line = None, [], None, None
    for line in text.splitlines():
        if "uiverse.io" in line.lower() and re.search(r"\bby\b", line, re.I):
            comment_line = line.strip()
            m = re.search(
                r"from\s+uiverse\.io\s+by\s+(.+?)"
                r"(?=\s+-\s+(?:website|source|name|tags)\b|\s*(?:\*/|-->|$))",
                line, re.I,
            )
            if m:
                author = m.group(1).strip().strip("-").strip()
            mt = re.search(r"\btags?\s*:\s*(.*?)\s*(?:\*/|-->|$)", line, re.I)
            if mt:
                tags = [t.strip().lower() for t in mt.group(1).split(",") if t.strip()]
            ms = re.search(
                r"(?:source|website)\s*:\s*(https?://.+?)"
                r"(?=\s+-\s+(?:name|tags)\b|\s*(?:\*/|-->|$))",
                line, re.I,
            )
            if ms:
                source = ms.group(1).strip()
            break
    return author, tags, source, comment_line


class ComponentScanner(HTMLParser):
    """Collect tags, classes, interactive controls and accessibility signals."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tag_counts = Counter()
        self.classes = set()
        self.ids = set()
        self.interactive = []
        self.label_for = set()
        self.label_depth = 0
        self._active = []
        self.external_assets = []
        self.external_links = []
        self.inline_events = []
        self.scripts = 0
        self.img_without_alt = 0
        self.has_aria = False
        self.feed_error = None

    def _handle_attrs(self, tag, attrs):
        ad = {k.lower(): (v or "") for k, v in attrs}
        if "class" in ad:
            self.classes.update(ad["class"].split())
        if "id" in ad:
            self.ids.add(ad["id"])
        for k, v in ad.items():
            if k.startswith("on"):
                self.inline_events.append(k)
            if k.startswith("aria-") or k == "role":
                self.has_aria = True
            if k in ("src", "poster", "srcset") and re.search(r"https?://", v, re.I):
                self.external_assets.append(v)
            if k == "href" and tag == "link" and re.search(r"https?://", v, re.I):
                self.external_assets.append(v)
            if k == "href" and tag == "a" and re.search(r"https?://", v, re.I):
                self.external_links.append(v)
        return ad

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        self.tag_counts[tag] += 1
        ad = self._handle_attrs(tag, attrs)
        if tag == "script":
            self.scripts += 1
        if tag == "label":
            self.label_depth += 1
            if ad.get("for"):
                self.label_for.add(ad["for"])
        if tag == "img" and "alt" not in ad:
            self.img_without_alt += 1
        if tag in INTERACTIVE_TAGS:
            if tag == "input" and ad.get("type", "text").lower() == "hidden":
                return
            rec = {
                "tag": tag, "attrs": ad, "text": "",
                "in_label": self.label_depth > 0,
            }
            self.interactive.append(rec)
            if tag not in VOID_TAGS:
                self._active.append(rec)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_data(self, data):
        if self._active:
            for rec in self._active:
                rec["text"] += data

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "label" and self.label_depth > 0:
            self.label_depth -= 1
        if tag in INTERACTIVE_TAGS:
            for idx in range(len(self._active) - 1, -1, -1):
                if self._active[idx]["tag"] == tag:
                    self._active.pop(idx)
                    break

    def accessible_name(self, rec) -> bool:
        attrs = rec["attrs"]
        if rec["text"].strip():
            return True
        if attrs.get("aria-label") or attrs.get("aria-labelledby") or attrs.get("title"):
            return True
        if rec["in_label"] or (attrs.get("id") and attrs["id"] in self.label_for):
            return True
        if rec["tag"] == "input":
            itype = attrs.get("type", "text").lower()
            if itype in ("submit", "button", "reset", "image") and attrs.get("value"):
                return True
        return False

    def missing_name_tags(self):
        out = []
        for rec in self.interactive:
            if not self.accessible_name(rec):
                out.append(rec["tag"])
        return out


def is_tailwind_token(tok: str) -> bool:
    return tok in TAILWIND_EXACT or bool(TAILWIND_PREFIX.match(tok))


# --------------------------------------------------------------------------
# CSS scanner helpers (respect strings, comments and nested braces)
# --------------------------------------------------------------------------

def _strip_comments(css: str) -> str:
    out = []
    i, n = 0, len(css)
    quote = None
    while i < n:
        ch = css[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(css[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and css[i + 1] == "*":
            end = css.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_comments_and_strings(css: str) -> str:
    out = []
    i, n = 0, len(css)
    quote = None
    while i < n:
        ch = css[i]
        if quote:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            i += 1
            continue
        if ch == "/" and i + 1 < n and css[i + 1] == "*":
            end = css.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _brace_stats(css: str):
    s = _strip_comments(css)
    opens = closes = 0
    quote = None
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "{":
            opens += 1
        elif ch == "}":
            closes += 1
        i += 1
    return opens, closes


def css_brace_balance(css: str):
    return _brace_stats(css)


def _find_close_brace(css: str, open_idx: int) -> int:
    """Index just past the matching '}', ignoring braces in strings/comments."""
    depth = 1
    k = open_idx + 1
    n = len(css)
    quote = None
    while k < n:
        ch = css[k]
        if quote:
            if ch == "\\":
                k += 2
                continue
            if ch == quote:
                quote = None
            k += 1
            continue
        if ch in "\"'":
            quote = ch
            k += 1
            continue
        if ch == "/" and k + 1 < n and css[k + 1] == "*":
            end = css.find("*/", k + 2)
            k = n if end == -1 else end + 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return k + 1
        k += 1
    return n


def _find_rule_end(css: str, start: int):
    """Find next '{' or ';' at rule level, outside strings/brackets/parens."""
    i, n = start, len(css)
    quote = None
    bracket = paren = 0
    while i < n:
        ch = css[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "/" and i + 1 < n and css[i + 1] == "*":
            end = css.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(0, bracket - 1)
        elif ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(0, paren - 1)
        elif bracket == 0 and paren == 0 and ch in "{;":
            return i, ch
        i += 1
    return n, None


def _iter_rule_blocks(css: str):
    """Yield (prelude, body) of style rules, recursing into grouping at-rules."""
    css = _strip_comments(css)
    i, n = 0, len(css)
    while i < n:
        j, kind = _find_rule_end(css, i)
        if kind is None:
            break
        if kind == ";":
            i = j + 1
            continue
        prelude = css[i:j].strip()
        k = _find_close_brace(css, j)
        body = css[j + 1:k - 1] if css[k - 1:k] == "}" else css[j + 1:]
        low = prelude.lower()
        if low.startswith(NON_SCOPED_AT_RULES):
            pass
        elif low.startswith("@"):
            yield from _iter_rule_blocks(body)
        else:
            yield prelude, body
            if "{" in _strip_comments_and_strings(body):
                yield from _iter_rule_blocks(body)
        i = k


def _iter_rule_selectors(css: str):
    """Yield selector preludes of style rules (not inside @keyframes/@font-face)."""
    for prelude, _body in _iter_rule_blocks(css):
        yield prelude


def _split_selector_list(sel: str):
    parts, cur = [], []
    depth = 0
    quote = None
    for ch in sel:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch in "([":
            depth += 1
            cur.append(ch)
        elif ch in ")]":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur).strip())
    return [p for p in parts if p]


def _selector_has_type(sel: str) -> bool:
    if ":root" in sel:
        return True
    s = re.sub(r"\[[^\]]*\]", "", sel)
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"[.#][\w-]+", "", s)
    s = re.sub(r"::?[\w-]+", "", s)
    return bool(re.search(r"[A-Za-z*]", s))


def css_structure_info(css: str):
    clean = _strip_comments(css)
    selectors = []
    for prelude in _iter_rule_selectors(clean):
        selectors.extend(_split_selector_list(prelude))
    type_selectors = [s for s in selectors if _selector_has_type(s)]
    id_selectors = [s for s in selectors if re.search(
        r"#[\w-]+",
        re.sub(r"\[[^\]]*\]|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'",
               "", s))]
    kf_names = sorted(set(KEYFRAMES_RE.findall(clean)))
    font_faces = len(re.findall(r"@font-face\b", clean, re.I))
    url_id_refs = len(re.findall(r"url\(\s*[\"']?#[^)]+", clean, re.I))
    return {
        "selector_count": len(selectors),
        "type_selectors": type_selectors,
        "type_selector_count": len(type_selectors),
        "id_selector_count": len(id_selectors),
        "keyframes_names": kf_names,
        "keyframes_count": len(kf_names),
        "font_face_count": font_faces,
        "url_id_refs": url_id_refs,
    }


def _reduced_motion_info(css: str):
    s = _strip_comments_and_strings(css)
    blocks = []
    for m in re.finditer(r"@media[^{]*prefers-reduced-motion[^{]*\{", s, re.I):
        open_idx = s.find("{", m.start())
        k = _find_close_brace(s, open_idx)
        prelude = s[m.start():open_idx]
        body = s[open_idx + 1:k - 1] if s[k - 1:k] == "}" else s[open_idx + 1:]
        blocks.append((prelude, body))
    if not blocks:
        return {
            "blocks": 0, "empty": False, "effective": False,
            "no_preference": False,
        }
    effective = 0
    empty = 0
    no_pref = 0
    for prelude, body in blocks:
        low_p = prelude.lower()
        if "no-preference" in low_p or re.search(r"\bnot\b", low_p):
            no_pref += 1
            continue
        if body.strip():
            effective += 1
        else:
            empty += 1
    return {
        "blocks": len(blocks),
        "empty": empty > 0 and effective == 0,
        "effective": effective > 0,
        "no_preference": no_pref > 0,
    }


def _tailwind_signals(classes):
    focus = motion = keyframes = transition = hover = reduce = False
    for tok in classes:
        if ":" in tok:
            prefix = tok.split(":", 1)[0]
            if prefix in ("focus", "focus-visible", "focus-within"):
                focus = True
            if prefix == "hover":
                hover = True
            if prefix == "motion-reduce":
                reduce = True
            if prefix == "motion-safe":
                motion = True
        if tok.startswith("animate-"):
            keyframes = True
            motion = True
        if tok.startswith(("transition", "duration-")):
            transition = True
            motion = True
    return {
        "focus": focus, "hover": hover, "motion": motion,
        "keyframes": keyframes, "transition": transition, "reduce": reduce,
    }


def analyze_text(text: str, rel: str):
    author, tags, source, comment_line = parse_source_meta(text)
    styles = STYLE_RE.findall(text)
    css_text = "\n".join(styles)
    scripts = SCRIPT_RE.findall(text)
    script_tags = len(SCRIPT_TAG_RE.findall(text))

    scanner = ComponentScanner()
    try:
        scanner.feed(text)
        scanner.close()
    except Exception as exc:  # malformed HTML should not crash the index
        scanner.feed_error = str(exc)

    css_clean = _strip_comments(css_text)
    css_code = _strip_comments_and_strings(css_text)
    style_markup = bool(re.search(
        r"<!doctype|<html\b|<style\b|</body|</html", css_code, re.I))
    unclosed_style = len(STYLE_OPEN_RE.findall(text)) > len(STYLE_CLOSE_RE.findall(text))
    structure = css_structure_info(css_text)
    reduced = _reduced_motion_info(css_text)

    css_defined = set(re.findall(r"\.(-?[A-Za-z_][\w-]*)", css_code))
    tailwind_tokens = sorted(
        t for t in scanner.classes if t not in css_defined and is_tailwind_token(t))
    tailwind_tag = any("tailwind" in t for t in tags)
    has_style = bool(css_text.strip())
    has_tailwind = tailwind_tag or bool(tailwind_tokens)
    if has_style and has_tailwind:
        tech = "mixed"
    elif has_style:
        tech = "css"
    elif has_tailwind:
        tech = "tailwind"
    else:
        tech = "unknown"

    tw = _tailwind_signals(tailwind_tokens)
    low_css = css_code.lower()
    has_keyframes = structure["keyframes_count"] > 0 or tw["keyframes"]
    has_transition = (
        bool(re.search(r"(?<![\w-])(?:transition|animation)(?:-[a-z-]+)?\s*:", low_css))
        or tw["transition"] or tw["motion"])
    has_hover = ":hover" in low_css or tw["hover"]
    has_active = ":active" in low_css or any(
        t.startswith("active:") for t in scanner.classes)
    has_focus = bool(re.search(
        r":focus(?:-visible|-within)?\b", low_css)) or tw["focus"]
    reduced_any = reduced["blocks"] > 0 or tw["reduce"]
    reduced_effective = reduced["effective"] or tw["reduce"]
    reduced_empty = reduced["empty"] and not tw["reduce"]

    ext_css = [u for u in EXTERNAL_URL_RE.findall(css_clean)
               if "w3.org" not in u]
    ext_assets = sorted(set(scanner.external_assets + ext_css))
    has_js = (
        script_tags > 0 or bool(scanner.inline_events)
        or bool(JS_URL_RE.search(text))
    )
    missing_names = scanner.missing_name_tags()
    display_tokens = sorted({t.lower() for t in scanner.tag_counts})

    braces_ok = True
    for block in styles:
        o, c = css_brace_balance(block)
        if o != c:
            braces_ok = False
            break

    signals = {
        "hover": has_hover,
        "active": has_active,
        "focus_style": has_focus,
        "keyframes": has_keyframes,
        "animation": has_transition,
        "motion": has_hover or has_keyframes or has_transition or tw["motion"],
        "reduced_motion": reduced_effective,
        "reduced_motion_empty": reduced_empty,
        "reduced_motion_no_preference": reduced["no_preference"] and not reduced_effective,
        "tailwind": has_tailwind,
        "tailwind_tokens": tailwind_tokens[:20],
        "js": has_js,
        "scripts": script_tags,
        "inline_events": sorted(set(scanner.inline_events)),
        "external_assets": ext_assets,
        "external_assets_count": len(ext_assets),
        "external_links_count": len(scanner.external_links),
        "aria": scanner.has_aria,
        "interactive_tags": sorted(set(r["tag"] for r in scanner.interactive)),
        "interactive_count": len(scanner.interactive),
        "a11y_missing_names": missing_names,
        "img_without_alt": scanner.img_without_alt,
        "style_blocks": len(styles),
        "style_contains_markup": style_markup,
        "style_unclosed": unclosed_style,
        "braces_balanced": braces_ok,
        "type_selector_count": structure["type_selector_count"],
        "type_selectors": structure["type_selectors"][:8],
        "id_selector_count": structure["id_selector_count"],
        "keyframes_count": structure["keyframes_count"],
        "keyframes_names": structure["keyframes_names"],
        "font_face_count": structure["font_face_count"],
        "url_id_refs": structure["url_id_refs"],
        "html_parse_error": scanner.feed_error,
        "tags": display_tokens,
        "ids": sorted(scanner.ids),
        "classes": sorted(scanner.classes),
    }
    return {
        "author": author,
        "tags": tags,
        "source": source,
        "comment": comment_line,
        "tech": tech,
        "signals": signals,
    }


def component_entry(repo: Path, path: Path):
    text = read_text(path)
    sha, size = raw_sha256(path)
    rel = path.relative_to(repo).as_posix()
    info = analyze_text(text, rel)
    category = path.parent.name
    return {
        "id": rel[:-5] if rel.lower().endswith(".html") else rel,
        "category": category,
        "file": rel,
        "name": path.stem,
        "author": info["author"] or "unknown",
        "tags": info["tags"],
        "source": info["source"],
        "tech": info["tech"],
        "sha256": sha,
        "bytes": size,
        "lines": text.count("\n") + 1,
        "signals": info["signals"],
    }


def validate_file(repo: Path, rel: str) -> Path:
    repo_r = repo.resolve()
    cand = (repo_r / rel).resolve()
    if repo_r != cand and repo_r not in cand.parents:
        raise CliError(f"refusing path outside repo: {rel}")
    if not cand.is_file():
        raise CliError(f"component not found: {rel} (under {repo})")
    if cand.suffix.lower() != ".html":
        raise CliError(f"not an .html component: {rel}")
    return cand


def repo_commit(repo: Path):
    try:
        git_dir = repo / ".git"
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref:"):
            ref = head.split(" ", 1)[1].strip()
            p = git_dir / ref
            if p.is_file():
                return p.read_text(encoding="utf-8").strip()
            packed = git_dir / "packed-refs"
            if packed.is_file():
                for line in packed.read_text(encoding="utf-8").splitlines():
                    if line.endswith(" " + ref):
                        return line.split(" ", 1)[0]
        elif re.fullmatch(r"[0-9a-f]{40}", head):
            return head
    except OSError:
        pass
    return None


# --------------------------------------------------------------------------
# Commands: index / categories / search
# --------------------------------------------------------------------------

def build_index(repo: Path):
    repo = repo.resolve()
    if not repo.is_dir():
        raise CliError(f"repo directory not found: {repo}")
    files = sorted(
        (p for p in repo.rglob("*") if p.is_file()
         and p.suffix.lower() == ".html" and ".git" not in p.parts),
        key=lambda p: p.relative_to(repo).as_posix(),
    )
    if not files:
        raise CliError(f"no .html components found under {repo}")
    comps = [component_entry(repo, p) for p in files]
    cats = Counter(c["category"] for c in comps)
    techs = Counter(c["tech"] for c in comps)
    return {
        "schema": SCHEMA,
        "repo_name": repo.name,
        "repo_commit": repo_commit(repo),
        "component_count": len(comps),
        "categories": dict(sorted(cats.items())),
        "tech_counts": dict(sorted(techs.items())),
        "components": comps,
    }


def cmd_index(args):
    index = build_index(Path(args.repo))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(out, json.dumps(index, ensure_ascii=False, indent=1, sort_keys=True))
    if not args.quiet:
        print(f"indexed {index['component_count']} components -> {out}")
        if not index["repo_commit"]:
            print("note: repo_commit=null (not a git checkout; sha256 per file still recorded)")
        print("categories: " + ", ".join(
            f"{k}={v}" for k, v in sorted(index["categories"].items(),
                                          key=lambda kv: -kv[1])))
        print("tech: " + ", ".join(f"{k}={v}" for k, v in
                                   sorted(index["tech_counts"].items())))
    return 0


def load_index_file(path: str):
    p = Path(path)
    if not p.is_file():
        raise CliError(f"index file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        raise CliError(f"invalid index JSON ({path}): {exc}")
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise CliError(
            f"stale or incompatible index schema {data.get('schema') if isinstance(data, dict) else '?'} "
            f"(expected {SCHEMA}); rebuild with: galaxy.py index --repo <galaxy> --out <index.json>")
    return data


def cmd_categories(args):
    index = build_index(Path(args.repo)) if args.repo else load_index_file(args.index)
    print("category\tcount")
    for k, v in sorted(index["categories"].items(),
                       key=lambda kv: (-kv[1], kv[0])):
        print(f"{k}\t{v}")
    print("tech\tcount")
    for k, v in sorted(index["tech_counts"].items()):
        print(f"{k}\t{v}")
    print(f"total\t{index['component_count']}")
    return 0


def score_component(comp, tokens):
    tags = set(comp["tags"])
    name = comp["name"].lower()
    cat = comp["category"].lower()
    author = comp["author"].lower()
    why = []
    score = 0
    for tok in tokens:
        hit = 0
        if tok in tags:
            hit += 6
            why.append(f"tag={tok}")
        elif any(tok in t for t in tags):
            hit += 3
            why.append(f"tag~{tok}")
        if tok in name:
            hit += 2
            why.append(f"name~{tok}")
        if tok in cat:
            hit += 1
        if tok in author:
            hit += 1
        if hit == 0:
            return 0, []
        score += hit
    sig = comp["signals"]
    if sig["motion"]:
        score += 0.5
    if sig["reduced_motion"]:
        score += 0.25
    if sig["js"] or sig["external_assets_count"]:
        score -= 0.5
    if comp["author"] == "unknown":
        score -= 0.25
    return score, why


def cmd_search(args):
    if args.index:
        index = load_index_file(args.index)
    else:
        index = build_index(Path(args.repo))
    comps = index["components"]
    if args.category:
        want = args.category.lower()
        comps = [c for c in comps if c["category"].lower() == want]
    if args.tech:
        comps = [c for c in comps if c["tech"] == args.tech]
    if args.tag:
        want = args.tag.lower()
        comps = [c for c in comps if any(t == want or want in t
                                         for t in c["tags"])]
    if args.motion:
        comps = [c for c in comps if c["signals"]["motion"]]
    if args.safe:
        comps = [c for c in comps
                 if not c["signals"]["js"] and not c["signals"]["external_assets_count"]]
    tokens = [t.lower() for t in (args.query or "").split() if t.strip()]
    scored = []
    for c in comps:
        if tokens:
            s, why = score_component(c, tokens)
            if s <= 0:
                continue
        else:
            s, why = 1.0, ["browse"]
        scored.append((s, c, why))
    scored.sort(key=lambda x: (-x[0], x[1]["category"], x[1]["file"]))
    rows = []
    for s, c, why in scored[: args.limit]:
        sig = c["signals"]
        rows.append({
            "id": c["id"], "file": c["file"], "category": c["category"],
            "author": c["author"], "tags": c["tags"], "tech": c["tech"],
            "score": round(s, 2), "why": why,
            "motion": sig["motion"], "reduced_motion": sig["reduced_motion"],
            "js": sig["js"],
            "external_assets": sig["external_assets_count"],
            "a11y_missing": sig["a11y_missing_names"],
        })
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        if not rows:
            print("no matches")
        for r in rows:
            flags = []
            if r["js"]:
                flags.append("js")
            if r["external_assets"]:
                flags.append(f"ext={r['external_assets']}")
            if r["a11y_missing"]:
                flags.append("a11y-name-missing")
            if r["motion"] and not r["reduced_motion"]:
                flags.append("no-reduced-motion")
            flag_s = (" [" + ",".join(flags) + "]") if flags else ""
            print(f"{r['score']:>4}  {r['file']}  ({r['tech']}){flag_s}")
            print(f"      tags: {', '.join(r['tags'][:8]) or '-'}")
    return 0


# --------------------------------------------------------------------------
# Audit
# --------------------------------------------------------------------------

def audit_component(repo: Path, path: Path):
    text = read_text(path)
    rel = path.relative_to(repo).as_posix()
    info = analyze_text(text, rel)
    sig = info["signals"]
    sha, _size = raw_sha256(path)
    errors, warnings, info_notes = [], [], []

    if not sig["braces_balanced"]:
        errors.append("css-braces-unbalanced")
    if sig["style_contains_markup"]:
        errors.append("style-contains-markup")
    if sig["style_unclosed"]:
        errors.append("style-unclosed")
    if sig["html_parse_error"]:
        warnings.append("html-parse-error")
    if sig["js"]:
        detail = []
        if sig["scripts"]:
            detail.append(f"script={sig['scripts']}")
        if sig["inline_events"]:
            detail.append("events=" + ",".join(sig["inline_events"]))
        warnings.append("js-present" + ("(" + ";".join(detail) + ")" if detail else ""))
    if sig["external_assets_count"]:
        warnings.append(f"external-assets={sig['external_assets_count']}")
    if sig["a11y_missing_names"]:
        warnings.append("a11y-name-missing=" + ",".join(sig["a11y_missing_names"]))
    if sig["interactive_count"] and not sig["focus_style"]:
        warnings.append("focus-style-missing")
    if sig["motion"] and not sig["reduced_motion"]:
        if sig["reduced_motion_empty"]:
            warnings.append("reduced-motion-empty")
        elif sig["reduced_motion_no_preference"]:
            warnings.append("reduced-motion-no-preference")
        else:
            warnings.append("reduced-motion-missing")
    if sig["tailwind"] and info["tech"] in ("tailwind", "mixed"):
        warnings.append("requires-tailwind-build")
    if info["tech"] == "mixed":
        info_notes.append("mixed css+tailwind: verify both layers in host")
    if sig["type_selector_count"]:
        warnings.append(f"type-selectors-present={sig['type_selector_count']}")
    if sig["keyframes_count"]:
        warnings.append(f"keyframes-global={sig['keyframes_count']}")
    if sig["id_selector_count"]:
        warnings.append(f"id-selectors-present={sig['id_selector_count']}")
    if sig["font_face_count"]:
        warnings.append(f"font-face-global={sig['font_face_count']}")
    if not info["author"]:
        warnings.append("attribution-missing")
    if sig["ids"]:
        warnings.append(f"element-ids-present={len(sig['ids'])}")
    if sig["url_id_refs"]:
        warnings.append(f"url-id-refs-present={sig['url_id_refs']}")
    if sig["img_without_alt"]:
        warnings.append(f"img-without-alt={sig['img_without_alt']}")

    return {
        "file": rel,
        "sha256": sha,
        "author": info["author"] or "unknown",
        "source": info["source"],
        "tags": info["tags"],
        "tech": info["tech"],
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "info": info_notes,
        "signals": sig,
    }


def cmd_audit(args):
    repo = Path(args.repo).resolve()
    path = validate_file(repo, args.file)
    res = audit_component(repo, path)
    failed = bool(res["errors"]) or (args.strict and bool(res["warnings"]))
    if args.json:
        res["strict_failed"] = failed
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        status = "PASS" if not failed else "FAIL"
        print(f"{status} {res['file']}")
        print(f"  author={res['author']} tech={res['tech']} tags={','.join(res['tags']) or '-'}")
        for e in res["errors"]:
            print(f"  ERROR   {e}")
        for w in res["warnings"]:
            print(f"  WARN    {w}")
        for i in res["info"]:
            print(f"  INFO    {i}")
        if args.strict and res["warnings"]:
            print("  strict mode: warnings fail the gate")
    return 2 if failed else 0


# --------------------------------------------------------------------------
# Extract (scope + split + attribution + preview)
# --------------------------------------------------------------------------

SELECTOR_PROTECT_RE = re.compile(
    r"\[[^\]]*\]|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'")


def _map_selector_outside_protected(sel: str, fn):
    protected = []

    def repl(m):
        protected.append(m.group(0))
        return f"\x00{len(protected) - 1}\x00"

    masked = SELECTOR_PROTECT_RE.sub(repl, sel)
    masked = fn(masked)
    return re.sub(
        r"\x00(\d+)\x00",
        lambda m: protected[int(m.group(1))] if int(m.group(1)) < len(protected) else "",
        masked,
    )


def _rewrite_classes_raw(masked: str, mapping: dict) -> str:
    for old, new in sorted(mapping.items(), key=lambda kv: -len(kv[0])):
        masked = re.sub(
            r"\." + re.escape(old) + r"(?![\w-])", "." + new, masked)
    return masked


def _scope_selector(sel: str, mapping: dict, scope_sel: str) -> str:
    out = []
    scope_pat = r"\." + re.escape(scope_sel) + r"(?![\w-])"
    for part in _split_selector_list(sel):
        def transform(masked):
            s = _rewrite_classes_raw(masked, mapping).strip()
            # Replace a leading root selector (html/body/:root) with the scope
            # class; collapse chains like "html body .x" into ".scope .x".
            s = re.sub(
                r"^(?::root|html|body)(?![\w-])",
                "." + scope_sel, s, flags=re.I)
            while True:
                s2 = re.sub(
                    r"^" + scope_pat
                    + r"\s*(?:[>+~]\s*)?(?::root|html|body)(?![\w-])",
                    "." + scope_sel, s, flags=re.I)
                if s2 == s:
                    break
                s = s2
            if not re.match(r"^" + scope_pat, s):
                s = "." + scope_sel + " " + s
            return s
        out.append(_map_selector_outside_protected(part, transform))
    return ", ".join(out)


def _rewrite_animation_values(body: str, kf_map: dict,
                              custom_vars=None) -> str:
    if not kf_map:
        return body
    protected = []

    def protect(m):
        protected.append(m.group(0))
        return f"\x00{len(protected) - 1}\x00"

    masked = re.sub(
        r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', protect, body)
    prop_re = re.compile(
        r"((?<![\w-])(?:-[a-z]+-)?animation(?:-name)?\s*:)([^;{}]*)", re.I)

    def repl(m):
        val = m.group(2)
        for old, new in sorted(kf_map.items(), key=lambda kv: -len(kv[0])):
            val = re.sub(r"(?<![\w-])" + re.escape(old) + r"(?![\w-])", new, val)
        return m.group(1) + val
    masked = prop_re.sub(repl, masked)
    if custom_vars:
        for name in sorted(custom_vars):
            cre = re.compile(
                r"((?<![\w-])" + re.escape(name) + r"\s*:)([^;{}]*)")
            masked = cre.sub(repl, masked)
    return re.sub(
        r"\x00(\d+)\x00",
        lambda m: protected[int(m.group(1))]
        if int(m.group(1)) < len(protected) else "",
        masked)


def _var_closure(code: str, initial):
    names = set(initial)
    seen = set()
    queue = list(names)
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        for m in re.finditer(
                r"(?<![\w-])" + re.escape(name) + r"\s*:([^;{}]*)", code):
            for v in re.findall(r"var\(\s*(--[\w-]+)", m.group(1)):
                if v not in names:
                    names.add(v)
                    queue.append(v)
    return names


def _animation_custom_vars(code: str, vals):
    direct = set()
    for v in vals:
        direct.update(re.findall(r"var\(\s*(--[\w-]+)", v))
    return _var_closure(code, direct)


def _custom_vars_in_animations(css_text: str):
    code = _strip_comments_and_strings(css_text)
    vals = []
    anim_re = re.compile(
        r"(?<![\w-])(?:-[a-z]+-)?animation(?:-name)?\s*:([^;{}]*)", re.I)
    for m in anim_re.finditer(code):
        vals.append(m.group(1))
    return _animation_custom_vars(code, vals)


def _rewrite_inline_styles(markup: str, kf_map: dict, css_custom_vars=None) -> str:
    if not kf_map:
        return markup

    def repl(m):
        sign, quote, val = m.group(1), m.group(2), m.group(3)
        cvs = _custom_vars_in_animations(val) | set(css_custom_vars or ())
        return sign + quote + _rewrite_animation_values(val, kf_map, cvs) + quote
    return re.sub(r"((?<![\w-])style\s*=\s*)([\"'])(.*?)\2", repl, markup,
                  flags=re.I | re.S)


def _scope_css_impl(css: str, mapping: dict, kf_map: dict, prefix: str,
                    scope_sel: str = None, custom_vars=None) -> str:
    if scope_sel is None:
        scope_sel = prefix + "-scope"
    out = []
    i, n = 0, len(css)
    while i < n:
        j, kind = _find_rule_end(css, i)
        if kind is None:
            out.append(css[i:])
            break
        if kind == ";":
            out.append(css[i:j + 1])
            i = j + 1
            continue
        prelude = css[i:j]
        k = _find_close_brace(css, j)
        closed = k > j + 1 and css[k - 1:k] == "}"
        body = css[j + 1:k - 1] if closed else css[j + 1:]
        low = prelude.strip().lower()
        if KEYFRAMES_AT_RE.match(low):
            m = re.search(
                r"(@(?:-(?:webkit|moz|o|ms)-)?keyframes\s+)(-?[A-Za-z_][\w-]*)",
                prelude, re.I)
            if m:
                old = m.group(2)
                new = kf_map.get(old, prefix + "-" + old)
                prelude = prelude[:m.start(2)] + new + prelude[m.end(2):]
            out.append(prelude + "{" + body + "}")
        elif low.startswith(("@media", "@supports", "@layer", "@container",
                             "@scope", "@starting-style")):
            out.append(prelude + "{" + _scope_css_impl(
                body, mapping, kf_map, prefix, scope_sel, custom_vars) + "}")
        elif low.startswith("@"):
            out.append(prelude + "{" + body + "}")
        else:
            leading = prelude[:len(prelude) - len(prelude.lstrip())]
            new_sel = leading + _scope_selector(prelude, mapping, scope_sel)
            new_body = _rewrite_animation_values(body, kf_map, custom_vars)
            out.append(new_sel + "{" + new_body + "}")
        i = k
    return "".join(out)


def scope_css(css: str, mapping: dict, prefix: str = "ui", kf_map: dict = None,
              scope_sel: str = None) -> str:
    """Scope class selectors, type/root selectors and @keyframes under a wrapper."""
    cleaned = _strip_comments(css)
    if kf_map is None:
        kf_names = KEYFRAMES_RE.findall(cleaned)
        kf_map = {name: f"{prefix}-{name}" for name in sorted(set(kf_names))}
    custom_vars = _custom_vars_in_animations(cleaned)
    return _scope_css_impl(cleaned, mapping, kf_map, prefix, scope_sel,
                           custom_vars)


def _iter_class_tokens(markup: str):
    tokens = []
    for m in CLASS_ATTR_RE.finditer(markup):
        val = m.group(1) if m.group(1) is not None else (
            m.group(2) if m.group(2) is not None else m.group(3))
        tokens.extend(val.split())
    return tokens


def scope_html_classes(markup: str, mapping: dict) -> str:
    if not mapping:
        return markup

    def repl(m):
        if m.group(1) is not None:
            quote, val = '"', m.group(1)
        elif m.group(2) is not None:
            quote, val = "'", m.group(2)
        else:
            quote, val = "", m.group(3)
        toks = [mapping.get(t, t) for t in val.split()]
        new_val = " ".join(toks)
        if quote:
            return "class=" + quote + new_val + quote
        return "class=" + new_val
    return CLASS_ATTR_RE.sub(repl, markup)


def _animation_context_values(css_text: str) -> str:
    code = _strip_comments_and_strings(css_text)
    vals = []
    anim_re = re.compile(
        r"(?<![\w-])(?:-[a-z]+-)?animation(?:-name)?\s*:([^;{}]*)", re.I)
    for m in anim_re.finditer(code):
        vals.append(m.group(1))
    var_names = _animation_custom_vars(code, vals)
    for name in var_names:
        for m in re.finditer(
                r"(?<![\w-])" + re.escape(name) + r"\s*:([^;{}]*)", code):
            vals.append(m.group(1))
    return " ".join(vals)


def verify_scoped_css(css_out: str, prefix: str, kf_map: dict = None,
                      markup: str = "", css_custom_vars=None):
    """Return selectors/keyframes/custom-prop residues outside the scope, if any."""
    scope_sel = prefix + "-scope"
    pat = re.compile(r"^\." + re.escape(scope_sel) + r"(?![\w-])")
    bad = []
    for prelude in _iter_rule_selectors(css_out):
        for sel in _split_selector_list(prelude):
            if not pat.match(sel.strip()):
                bad.append(sel.strip())
    for name in KEYFRAMES_RE.findall(css_out):
        if not name.startswith(prefix + "-") and name != scope_sel:
            bad.append("@keyframes " + name)
    if kf_map:
        style_vals = " ".join(
            (g1 or g2)
            for g1, g2 in re.findall(
                r'''(?<![\w-])style\s*=\s*(?:"([^"]*)"|'([^']*)')''',
                markup, re.I | re.S)
        )
        extra = []
        for name in (css_custom_vars or ()):
            for m in re.finditer(
                    r"(?<![\w-])" + re.escape(name) + r"\s*:([^;{}]*)",
                    style_vals):
                extra.append(m.group(1))
        searchable = (_animation_context_values(css_out) + "\n"
                      + _animation_context_values(style_vals) + "\n"
                      + " ".join(extra))
        for old in kf_map:
            if re.search(r"(?<![\w-])" + re.escape(old) + r"(?![\w-])", searchable):
                bad.append("leftover-keyframe:" + old)
    return bad


def _warning_code(warning: str) -> str:
    return re.split(r"[=(]", warning, maxsplit=1)[0].strip()


def _write_lf(path: Path, text: str):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _is_tool_artifact(path: Path, name: str) -> bool:
    try:
        text = path.read_bytes()[:4096].decode("utf-8-sig", errors="replace")
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    except OSError:
        return False
    if name == "component.html":
        return text.startswith("<!--\n  Uiverse Galaxy component:")
    if name == "component.css":
        css_head = re.sub(r"^@charset\s+[^;]+;\s*", "", text, flags=re.I)
        return css_head.startswith("/*\n  Uiverse Galaxy component:")
    if name == "component.js":
        return text.startswith("// Uiverse Galaxy component:")
    if name == "NOTICE.txt":
        return text.startswith("Uiverse Galaxy component:")
    if name == "preview.html":
        return "— Galaxy preview</title>" in text and "Uiverse Galaxy component:" in text
    if name == "extract.json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return isinstance(data, dict) and "source_file" in data and "source_sha256" in data
        except Exception:
            return False
    return False


OUTPUT_NAMES = ("component.html", "component.css", "component.js",
                "preview.html", "NOTICE.txt", "extract.json")


def _validate_out_existing(out: Path, rel: str, repo: Path = None):
    """Check existing --out without modifying it; refuse foreign/other-source files."""
    if repo is not None:
        out_r = out.resolve()
        repo_r = repo.resolve()
        if out_r == repo_r or repo_r in out_r.parents:
            raise CliError("refusing --out inside the galaxy repo; choose a normal output dir")
    if out.exists() and not out.is_dir():
        raise CliError(f"output path exists and is not a directory: {out}")
    if not out.is_dir():
        return
    manifest_path = out / "extract.json"
    if manifest_path.is_file() and _is_tool_artifact(manifest_path, "extract.json"):
        try:
            prev = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
        if prev.get("source_file") != rel:
            raise CliError(
                f"output dir {out} holds artifacts from another component "
                f"({prev.get('source_file')}); use a fresh --out")
    for name in OUTPUT_NAMES:
        p = out / name
        if p.exists() and (not p.is_file() or not _is_tool_artifact(p, name)):
            raise CliError(
                f"refusing to overwrite non-tool file in output dir: {name}")


def _split_leading_at_statements(css: str):
    leading = []
    i, n = 0, len(css)
    while i < n:
        while i < n and css[i].isspace():
            i += 1
        if not re.match(r"@(?:import|charset|namespace)\b", css[i:], re.I):
            break
        j, kind = _find_rule_end(css, i)
        if kind != ";":
            break
        leading.append(css[i:j + 1])
        i = j + 1
    return "".join(leading), css[i:]


def _root_rule_requires_box(css: str) -> bool:
    for prelude, body in _iter_rule_blocks(css):
        for sel in _split_selector_list(prelude):
            if re.match(r"^(?::root|html|body)(?![\w-])", sel.strip(), re.I):
                clean = _strip_comments_and_strings(body)
                for decl in clean.split(";"):
                    if ":" not in decl:
                        continue
                    prop = decl.split(":", 1)[0].strip()
                    if prop and not prop.startswith("--"):
                        return True
    return False


def cmd_extract(args):
    repo = Path(args.repo).resolve()
    path = validate_file(repo, args.file)
    rel = path.relative_to(repo).as_posix()
    out = Path(args.out)
    _validate_out_existing(out, rel, repo)

    text = read_text(path)
    info = analyze_text(text, rel)
    sig = info["signals"]
    if not sig["braces_balanced"]:
        raise CliError("refusing extract: CSS braces are unbalanced")
    if sig["style_contains_markup"]:
        raise CliError("refusing extract: <style> contains markup (broken source)")
    if sig["style_unclosed"]:
        raise CliError("refusing extract: <style> is unclosed")
    if sig["html_parse_error"]:
        raise CliError("refusing extract: HTML could not be parsed safely")
    if sig["js"] and not args.allow_js:
        raise CliError(
            "refusing extract: component contains JS/inline handlers; "
            "re-run with --allow-js after reviewing the script")
    declared_tech = getattr(args, "tech", None)
    force_tech = getattr(args, "force_tech", False)
    if force_tech and not declared_tech:
        raise CliError("--force-tech requires --tech")
    if declared_tech and declared_tech != info["tech"]:
        if not force_tech:
            raise CliError(
                f"refusing --tech {declared_tech}: detected tech={info['tech']}; "
                "pass --force-tech after confirming the override")
    tech = declared_tech or info["tech"]
    prefix = args.prefix
    if prefix:
        if not re.fullmatch(r"[a-z][a-z0-9-]*$", prefix):
            raise CliError("--prefix must match ^[a-z][a-z0-9-]*$ (lowercase)")
        if tech != "css":
            raise CliError(
                f"refusing --prefix: tech={tech}; Tailwind/mixed class "
                "names must not be renamed. Extract without --prefix and scope "
                "via the host build/container instead (or pass --tech css "
                "--force-tech if the classifier misread a pure-CSS component).")

    styles = STYLE_RE.findall(text)
    css_raw = "\n\n".join(s.strip() for s in styles if s.strip())
    markup = STYLE_RE.sub("", text)
    script_blocks = SCRIPT_RE.findall(text)
    markup = SCRIPT_RE.sub("", markup)
    original_comment = info["comment"] or ""
    original_credit = re.sub(
        r"^\s*(?:/\*|<!--)\s*|\s*(?:\*/|-->)\s*$", "", original_comment
    ).strip()

    kf_names = KEYFRAMES_RE.findall(css_raw)
    kf_map = {n: f"{prefix}-{n}" for n in sorted(set(kf_names))} if prefix else {}
    css_custom_vars = _custom_vars_in_animations(css_raw)
    mapping = {}
    scoped_classes = 0
    scope_wrapper = None
    wrapper_mode = None
    keyframes_renamed = []
    tailwind_renamed = []
    bad_scoped = []
    css_out = css_raw
    css_defined = set(re.findall(
        r"\.(-?[A-Za-z_][\w-]*)", _strip_comments_and_strings(css_raw)))
    if prefix:
        scope_wrapper = prefix + "-scope"
        for c in sorted(set(_iter_class_tokens(markup))):
            if not re.fullmatch(r"[A-Za-z_][\w-]*", c):
                continue
            mapping[c] = f"{prefix}-{c}"
        # Never let a source class collide with the wrapper class name.
        for c in list(mapping):
            if mapping[c] == scope_wrapper:
                mapping[c] = scope_wrapper + "-el"
                while mapping[c] in mapping.values() and list(mapping.values()).count(mapping[c]) > 1:
                    mapping[c] += "-el"
        scoped_classes = len(mapping)
        tailwind_renamed = sorted({
            t for t in mapping
            if is_tailwind_token(t) and t not in css_defined
        })
        markup = _rewrite_inline_styles(markup, kf_map, css_custom_vars)
        markup = scope_html_classes(markup, mapping)
        scoped_css = scope_css(
            css_raw, mapping, prefix, kf_map=kf_map, scope_sel=scope_wrapper)
        root_rule = _root_rule_requires_box(css_raw)
        wrapper_mode = "block" if root_rule else "contents"
        base_rule = "" if root_rule else f".{scope_wrapper}{{display: contents;}}\n"
        leading, rest = _split_leading_at_statements(scoped_css)
        css_out = (leading + base_rule + rest).strip() + "\n"
        bad_scoped = verify_scoped_css(
            scoped_css, prefix, kf_map=kf_map, markup=markup,
            css_custom_vars=css_custom_vars)
        if bad_scoped:
            raise CliError(
                "scoping verification failed: "
                + "; ".join(bad_scoped[:6])
                + " (refusing to write unscoped output)")
        keyframes_renamed = sorted(set(KEYFRAMES_RE.findall(scoped_css)))
        body_markup = (
            f'<div class="{scope_wrapper}">\n'
            f"{markup.strip()}\n</div>"
        )
    else:
        body_markup = markup.strip()

    audit_res = audit_component(repo, path)
    warnings = list(audit_res["warnings"])
    resolved_warnings = []
    if css_out.strip() and not prefix:
        warnings.append("css-unscoped")
    if prefix:
        resolved_prefixes = ("type-selectors-present", "keyframes-global")
        resolved_warnings = [w for w in warnings
                             if w.startswith(resolved_prefixes)]
        warnings = [w for w in warnings if not w.startswith(resolved_prefixes)]
        if tailwind_renamed:
            warnings.append(f"tailwind-classes-renamed={len(tailwind_renamed)}")
        if sig["js"]:
            warnings.append("js-not-rewritten")

    accept_tokens = [t.strip() for t in
                     (getattr(args, "accept_warn", "") or "").split(",") if t.strip()]
    valid_codes = sorted({_warning_code(w) for w in warnings})
    resolved_codes = sorted({_warning_code(w) for w in resolved_warnings})
    known_codes = set(valid_codes) | set(resolved_codes)
    unknown_tokens = [t for t in accept_tokens if t not in known_codes]
    if unknown_tokens:
        raise CliError(
            "unknown --accept-warn code(s): " + ", ".join(unknown_tokens)
            + "; residual: " + (", ".join(valid_codes) or "(none)")
            + "; already resolved: " + (", ".join(resolved_codes) or "(none)"))
    accepted = [w for w in warnings if _warning_code(w) in accept_tokens]
    unaccepted = [w for w in warnings if w not in accepted]
    scoping_complete = bool(prefix) and not tailwind_renamed and not any(
        w.startswith(("id-selectors-present", "element-ids-present",
                      "url-id-refs-present", "font-face-global",
                      "tailwind-classes-renamed", "js-not-rewritten"))
        for w in warnings)
    if getattr(args, "strict", False) and unaccepted:
        raise CliError(
            "strict extract refused: unaccepted warnings: "
            + "; ".join(unaccepted)
            + ". Fix them or pass --accept-warn <code,code> to record acceptance.")

    commit = repo_commit(repo) or "main"
    attribution = (
        f"Uiverse Galaxy component: {rel}\n"
        f"Author: {info['author'] or 'unknown'}\n"
        f"Tags: {', '.join(info['tags']) or '-'}\n"
        f"Original credit: {original_credit}\n"
        f"Repo: https://github.com/uiverse-io/galaxy/blob/{commit}/{rel}\n"
        f"License: MIT (Uiverse.io Galaxy)"
    )
    header_html = "<!--\n  " + attribution.replace("\n", "\n  ") + "\n-->\n"
    header_css = "/*\n  " + attribution.replace("\n", "\n  ") + "\n*/\n"

    component_html = header_html + body_markup + "\n"
    component_css = ""
    if css_out.strip():
        body_css = css_out.strip()
        charset = ""
        m = re.match(r"(@charset\s+[^;]+;)\s*", body_css, re.I)
        if m:
            charset = m.group(1) + "\n"
            body_css = body_css[m.end():]
        component_css = charset + header_css + body_css + "\n"

    license_text = MIT_FALLBACK
    lic_path = repo / "LICENSE"
    if lic_path.is_file():
        license_text = read_text(lic_path).strip() + "\n"
    notice_text = attribution + "\n\n" + license_text

    tailwind_preview = getattr(args, "with_tailwind_cdn", False)
    extra_script = ""
    if tech in ("tailwind", "mixed"):
        if tailwind_preview:
            extra_script = '\n<script src="https://cdn.tailwindcss.com"></script>'
        else:
            extra_script = "\n<!-- Tailwind classes detected: load Tailwind in the host project -->"
    script_tag = ""
    if script_blocks and args.allow_js:
        script_tag = "\n<script>\n" + "\n\n".join(script_blocks) + "\n</script>"
    preview = (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>" + rel + " — Galaxy preview</title>\n"
        + header_html
        + (("<style>\n" + css_out.strip() + "\n</style>\n") if css_out.strip() else "")
        + extra_script
        + "\n</head>\n<body style=\"margin:0;min-height:100vh;display:grid;place-items:center;background:#15161a;color:#eee;font-family:Georgia,'Microsoft YaHei',serif\">\n"
        + body_markup
        + script_tag
        + "\n</body>\n</html>\n"
    )

    outputs = {"component.html": component_html}
    if component_css:
        outputs["component.css"] = component_css
    if script_blocks:
        outputs["component.js"] = (
            "// Uiverse Galaxy component: " + rel + "\n\n"
            + "\n\n".join(script_blocks))
    outputs["preview.html"] = preview
    outputs["NOTICE.txt"] = notice_text
    sha, _size = raw_sha256(path)
    new_files = sorted(list(outputs.keys()) + ["extract.json"])
    manifest = {
        "source_file": rel,
        "source_sha256": sha,
        "author": info["author"] or "unknown",
        "tags": info["tags"],
        "tech": tech,
        "detected_tech": info["tech"],
        "tech_override": bool(declared_tech and declared_tech != info["tech"]),
        "force_tech": bool(declared_tech and declared_tech != info["tech"]
                           and force_tech),
        "prefix": prefix or None,
        "scoped_classes": scoped_classes,
        "scope_wrapper": scope_wrapper,
        "scope_wrapper_mode": wrapper_mode,
        "scoping_complete": scoping_complete,
        "keyframes_renamed": keyframes_renamed,
        "tailwind_classes_renamed": tailwind_renamed[:20],
        "has_css": bool(component_css),
        "has_js": sig["js"],
        "tailwind_preview_cdn": bool(tailwind_preview) if tech in ("tailwind", "mixed") else False,
        "resolved_warnings": resolved_warnings,
        "warnings": warnings,
        "info": audit_res["info"],
        "accepted_warnings": accepted,
        "unaccepted_warnings": unaccepted,
        "strict": bool(getattr(args, "strict", False)),
        "files": new_files,
    }
    outputs["extract.json"] = json.dumps(
        manifest, ensure_ascii=False, indent=1, sort_keys=True)

    out.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=".galaxy-extract-", dir=str(out.parent)))
    old_dir = Path(tempfile.mkdtemp(prefix=".galaxy-old-", dir=str(out.parent)))
    moved_old = []
    moved_new = []
    success = False
    try:
        for name, content in outputs.items():
            _write_lf(tmp_dir / name, content)
        out.mkdir(parents=True, exist_ok=True)
        try:
            for name in OUTPUT_NAMES:
                existing = out / name
                if existing.exists():
                    shutil.move(str(existing), str(old_dir / name))
                    moved_old.append(name)
            for item in tmp_dir.iterdir():
                shutil.move(str(item), str(out / item.name))
                moved_new.append(item.name)
            success = True
        except Exception:
            for name in moved_new:
                target = out / name
                try:
                    if target.exists():
                        target.unlink()
                except OSError:
                    pass
            for name in moved_old:
                source = old_dir / name
                try:
                    if source.exists():
                        shutil.move(str(source), str(out / name))
                except OSError as exc:
                    print(f"warning: could not restore {name}: {exc}; "
                          f"backup kept in {old_dir}", file=sys.stderr)
            raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if success:
            shutil.rmtree(old_dir, ignore_errors=True)
        else:
            try:
                leftovers = list(old_dir.iterdir()) if old_dir.exists() else []
            except OSError:
                leftovers = []
            if not leftovers:
                shutil.rmtree(old_dir, ignore_errors=True)
            else:
                print(f"note: previous artifacts preserved in {old_dir}",
                      file=sys.stderr)

    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=1))
    else:
        print(f"extracted {rel} -> {out}")
        print(f"  tech={tech} prefix={prefix or '-'} scoped_classes={scoped_classes} "
              f"wrapper={scope_wrapper or '-'} mode={wrapper_mode or '-'} "
              f"css={bool(component_css)} js={bool(script_blocks)}")
        if resolved_warnings:
            print("  RESOLVED " + "; ".join(resolved_warnings))
        for w in accepted:
            print(f"  ACCEPTED {w}")
        for w in unaccepted:
            print(f"  WARN {w}")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("index", help="scan a galaxy repo into index.json")
    pi.add_argument("--repo", required=True)
    pi.add_argument("--out", required=True)
    pi.add_argument("--quiet", action="store_true")
    pi.set_defaults(func=cmd_index)

    pc = sub.add_parser("categories", help="list category counts")
    pc.add_argument("--repo")
    pc.add_argument("--index")
    pc.set_defaults(func=cmd_categories)

    ps = sub.add_parser("search", help="search components")
    g = ps.add_mutually_exclusive_group(required=True)
    g.add_argument("--index")
    g.add_argument("--repo")
    ps.add_argument("--query", default="")
    ps.add_argument("--category")
    ps.add_argument("--tech", choices=("css", "tailwind", "mixed", "unknown"))
    ps.add_argument("--tag")
    ps.add_argument("--motion", action="store_true")
    ps.add_argument("--safe", action="store_true",
                    help="exclude JS and external assets")
    ps.add_argument("--limit", type=int, default=8)
    ps.add_argument("--json", action="store_true")
    ps.set_defaults(func=cmd_search)

    pa = sub.add_parser("audit", help="lint one component")
    pa.add_argument("--repo", required=True)
    pa.add_argument("--file", required=True)
    pa.add_argument("--strict", action="store_true")
    pa.add_argument("--json", action="store_true")
    pa.set_defaults(func=cmd_audit)

    pe = sub.add_parser("extract", help="split + scope + attribute one component")
    pe.add_argument("--repo", required=True)
    pe.add_argument("--file", required=True)
    pe.add_argument("--out", required=True)
    pe.add_argument("--prefix")
    pe.add_argument("--allow-js", action="store_true")
    pe.add_argument("--with-tailwind-cdn", action="store_true")
    pe.add_argument("--tech", choices=("css", "tailwind", "mixed", "unknown"),
                    help="override detected tech for prefix eligibility (requires --force-tech)")
    pe.add_argument("--force-tech", action="store_true",
                    help="confirm an explicit --tech override")
    pe.add_argument("--strict", action="store_true",
                    help="refuse if any residual warning is unaccepted")
    pe.add_argument("--accept-warn", default="",
                    help="comma-separated warning codes to accept explicitly")
    pe.add_argument("--json", action="store_true")
    pe.set_defaults(func=cmd_extract)
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    if getattr(args, "cmd", None) == "categories" and not (args.repo or args.index):
        print("categories requires --repo or --index", file=sys.stderr)
        return 2
    try:
        return args.func(args)
    except CliError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
