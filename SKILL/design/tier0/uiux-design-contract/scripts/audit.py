#!/usr/bin/env python3
"""Static UI audit: accessibility tells, AI-template cliches, and contract drift.

This is a deterministic, stdlib-only heuristic scanner. It does not render a
page and does not replace browser, screen-reader, keyboard, or visual QA.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as cat  # noqa: E402

SCHEMA = 1
TOOL_VERSION = "1.0.0"
TEXT_EXTS = {".html", ".htm", ".css", ".jsx", ".tsx", ".vue", ".svelte", ".astro"}
CSS_EXTS = {".css"}
SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", "out", ".next", ".nuxt", ".svelte-kit",
    "coverage", ".venv", "venv", "__pycache__", ".cache", "target", "vendor",
}
MAX_FILE_BYTES = 1024 * 1024
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
AI_PURPLES = {
    "#667EEA", "#764BA2", "#7C3AED", "#8B5CF6", "#A855F7", "#6366F1",
    "#4F46E5", "#C084FC", "#E879F9", "#D946EF", "#EC4899",
}
GENERIC_FONTS = {
    "serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui",
    "ui-sans-serif", "ui-serif", "ui-monospace", "ui-rounded", "inherit",
    "initial", "unset", "revert", "-apple-system", "blinkmacsystemfont",
}

RULE_META = {
    "a11y-img-alt": {
        "severity": "error",
        "title": "Image has no text alternative",
        "fix": "Add descriptive alt text, or mark decorative images with alt=\"\" plus aria-hidden=\"true\".",
        "cite": "ux-guidelines.csv#38 (Alt Text), app-interface.csv",
    },
    "a11y-control-label": {
        "severity": "error",
        "title": "Icon-only control has no accessible name",
        "fix": "Add visible text, aria-label, aria-labelledby, or title to every button.",
        "cite": "ux-guidelines.csv#40 (ARIA Labels)",
    },
    "a11y-form-label": {
        "severity": "error",
        "title": "Form control has no associated label",
        "fix": "Add a visible label with for=id or wrap the control, or add aria-label/aria-labelledby.",
        "cite": "ux-guidelines.csv#43 (Form Labels), #54 (Input Labels)",
    },
    "a11y-outline-removed": {
        "severity": "error",
        "title": "Focus outline removed without a visible replacement",
        "fix": "Keep or add a :focus-visible rule with a visible outline or focus ring.",
        "cite": "ux-guidelines.csv#28 (Focus States)",
    },
    "a11y-zoom-disabled": {
        "severity": "error",
        "title": "Viewport disables pinch zoom",
        "fix": "Remove user-scalable=no and maximum-scale values below 5 from the viewport meta.",
        "cite": "ux-guidelines.csv#112 (Text Reflow and Spacing)",
    },
    "a11y-html-lang": {
        "severity": "warn",
        "title": "Root html element has no lang attribute",
        "fix": "Set lang on the html element (for example lang=\"en\" or lang=\"zh-CN\").",
        "cite": "WCAG 3.1.1 Language of Page (external standard)",
    },
    "a11y-iframe-title": {
        "severity": "warn",
        "title": "Iframe has no title",
        "fix": "Add a descriptive title attribute to every iframe.",
        "cite": "WCAG 4.1.2 Name, Role, Value (external standard)",
    },
    "a11y-tabindex-positive": {
        "severity": "warn",
        "title": "Positive tabindex changes natural focus order",
        "fix": "Use tabindex=\"0\" and DOM order instead of positive values.",
        "cite": "ux-guidelines.csv#41 (Keyboard Navigation)",
    },
    "a11y-keyboard-click": {
        "severity": "warn",
        "title": "Click handler on non-interactive element without keyboard role",
        "fix": "Use a native button/link, or add role, tabindex=0, and key handling.",
        "cite": "ux-guidelines.csv#41 (Keyboard Navigation)",
    },
    "a11y-motion-preferences": {
        "severity": "warn",
        "title": "Motion exists without prefers-reduced-motion handling",
        "fix": "Add a prefers-reduced-motion media query that disables non-essential animation.",
        "cite": "ux-guidelines.csv#9 (Reduced Motion), #12 (Continuous Animation)",
    },
    "slop-purple-gradient": {
        "severity": "warn",
        "title": "Generic purple/indigo gradient signature",
        "fix": "Use the contract palette or make the gradient product-specific and justified.",
        "cite": "ui-reasoning.csv Anti_Patterns (e.g. AI purple/pink gradients); heuristic",
    },
    "slop-gradient-text": {
        "severity": "warn",
        "title": "Gradient-clipped text is a common AI landing-page cliche",
        "fix": "Use solid text color from the contract palette unless the effect is deliberate.",
        "cite": "heuristic (not an upstream catalog rule)",
    },
    "slop-emoji-icon": {
        "severity": "warn",
        "title": "Emoji used as an icon",
        "fix": "Replace emoji glyphs in controls/icons with a consistent SVG icon set.",
        "cite": "UI UX Pro Max workflow rule category (SVG icons, no emoji); heuristic",
    },
    "slop-copy": {
        "severity": "warn",
        "title": "Generic AI marketing copy",
        "fix": "Replace abstract superlatives with the product's concrete outcome and audience.",
        "cite": "heuristic (generic template copy list)",
    },
    "slop-lorem-identity": {
        "severity": "warn",
        "title": "Unedited placeholder content",
        "fix": "Replace lorem ipsum, John/Jane Doe, and Acme-style placeholders with real content.",
        "cite": "ux-guidelines.csv#87 (Placeholder Content); heuristic",
    },
    "contract-color-drift": {
        "severity": "warn",
        "title": "Hex colors outside the design contract palette",
        "fix": "Move colors into the contract palette tokens or document an approved exception.",
        "cite": "contract.json palette / allowed_colors",
    },
    "contract-font-drift": {
        "severity": "warn",
        "title": "Font family outside the design contract typography",
        "fix": "Use the contract heading/body font pair or bind to a contract font token.",
        "cite": "contract.json typography / allowed_fonts",
    },
}

SLOP_COPY_PATTERNS = [
    r"\belevate your\b",
    r"\bunlock the (?:full )?power\b",
    r"\bseamless(?:ly)?\b",
    r"\brevolutioni[sz](?:e|es|ing|ed)\b",
    r"\bgame[- ]chang(?:er|ers|ing)\b",
    r"\bempower(?:s|ing)? your\b",
    r"\bsupercharge(?:d|s)?\b",
    r"\bcutting[- ]edge\b",
    r"\bnext[- ]level\b",
    r"\btransform your\b",
    r"\btake your .{0,30} to the next level\b",
    r"\bworld[- ]class\b",
    r"\bstate[- ]of[- ]the[- ]art\b",
    r"赋能",
    r"打造极致",
    r"极致体验",
    r"一站式解决方案",
    r"全新升级",
    r"颠覆传统",
    r"开启全新",
]
PLACEHOLDER_IDENTITY_PATTERNS = [
    r"\bjohn\s+doe\b",
    r"\bjane\s+doe\b",
    r"\bacme\s+(?:corp|inc|co|corporation)\b",
    r"\blorem\s+ipsum\b",
    r"\byour company(?:\s+name)?\b",
    r"\byour brand(?:\s+name)?\b",
    r"示例公司",
]


class AuditError(ValueError):
    """Raised for invalid audit inputs (target, contract, accept list)."""


def normalize_hex(value):
    h = str(value or "").strip().upper()
    if not h.startswith("#"):
        h = "#" + h
    if re.fullmatch(r"#[0-9A-F]{3}", h):
        h = "#" + "".join(c * 2 for c in h[1:])
    if not re.fullmatch(r"#[0-9A-F]{6}", h):
        return None
    return h


def _parse_alpha(token):
    token = token.strip()
    if not token:
        return 1.0
    try:
        if token.endswith("%"):
            return float(token[:-1]) / 100.0
        return float(token)
    except ValueError:
        return None


def _parse_rgb_function(inner):
    alpha = 1.0
    body = inner.strip()
    if "/" in body:
        parts = body.split("/", 1)
        body = parts[0].strip()
        alpha = _parse_alpha(parts[1])
        if alpha is None:
            return None
    tokens = [t for t in re.split(r"[\s,]+", body) if t]
    if len(tokens) == 4:
        alpha = _parse_alpha(tokens[3])
        tokens = tokens[:3]
    if len(tokens) != 3 or alpha is None or alpha <= 0:
        return None
    vals = []
    for tok in tokens:
        try:
            v = float(tok[:-1]) * 2.55 if tok.endswith("%") else float(tok)
        except ValueError:
            return None
        vals.append(int(max(0, min(255, round(v)))))
    return "#%02X%02X%02X" % tuple(vals)


def _parse_hsl_function(inner):
    alpha = 1.0
    body = inner.strip()
    if "/" in body:
        parts = body.split("/", 1)
        body = parts[0].strip()
        alpha = _parse_alpha(parts[1])
        if alpha is None:
            return None
    tokens = [t for t in re.split(r"[\s,]+", body) if t]
    if len(tokens) == 4:
        alpha = _parse_alpha(tokens[3])
        tokens = tokens[:3]
    if len(tokens) != 3 or alpha is None or alpha <= 0:
        return None
    try:
        h = float(tokens[0].replace("deg", "")) % 360.0
        s = float(tokens[1].rstrip("%")) / 100.0
        l = float(tokens[2].rstrip("%")) / 100.0
    except ValueError:
        return None
    r, g, b = colorsys.hls_to_rgb(h / 360.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return "#%02X%02X%02X" % (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def extract_color_literals(region):
    found = []
    for m in re.finditer(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})(?![0-9a-fA-F])", region):
        if re.match(r"\s*(?:\{|:)", region[m.end():m.end() + 8]):
            continue
        seg_start = max(region.rfind("\n", 0, m.start()), region.rfind("{", 0, m.start()),
                        region.rfind("}", 0, m.start()), region.rfind(";", 0, m.start())) + 1
        prefix = region[seg_start:m.start()]
        if ":" not in prefix and not prefix.lstrip().startswith("["):
            continue
        hx = normalize_hex(m.group(0))
        if hx:
            found.append((m.start(), hx))
    for m in re.finditer(r"rgba?\(([^()]*)\)", region, re.I):
        hx = _parse_rgb_function(m.group(1))
        if hx:
            found.append((m.start(), hx))
    for m in re.finditer(r"hsla?\(([^()]*)\)", region, re.I):
        hx = _parse_hsl_function(m.group(1))
        if hx:
            found.append((m.start(), hx))
    found.sort(key=lambda x: x[0])
    return found


def _has_zero_alpha(value):
    v = value or ""
    if re.search(r"(?:rgba?|hsla?)\([^()]*[,/]\s*0(?:\.0+)?%?\s*\)", v, re.I):
        return True
    if re.search(r"#[0-9a-fA-F]{6}00\b", v) or re.search(r"#[0-9a-fA-F]{3}0\b", v):
        return True
    return False


def _outline_visible(value):
    v = re.sub(r"!important", "", value or "", flags=re.I).strip().casefold()
    if not v or v in ("none", "0") or "transparent" in v or _has_zero_alpha(v):
        return False
    if re.match(r"^0(?:\.0+)?(?:px|rem|em|pt|%)?(?:\s|$)", v):
        return False
    return True


def _shadow_visible(value):
    v = re.sub(r"!important", "", value or "", flags=re.I).strip().casefold()
    if not v or v == "none" or "transparent" in v or _has_zero_alpha(v):
        return False
    nums = re.findall(r"-?\d*\.?\d+", v)
    if not nums:
        return False
    return any(float(n) != 0 for n in nums)


def _has_visible_focus(text):
    for m in re.finditer(r":focus-visible[^{}]*\{([^{}]*)\}", text, re.I | re.S):
        block = m.group(1)
        for dm in re.finditer(r"outline(?:-width)?\s*:\s*([^;]+)", block, re.I):
            if _outline_visible(dm.group(1)):
                return True
        for dm in re.finditer(r"box-shadow\s*:\s*([^;]+)", block, re.I):
            if _shadow_visible(dm.group(1)):
                return True
    return False


def _has_nonempty_key_handler(attrs):
    pats = (
        r"(?:^|\s)(?:onkeydown|onkeyup|onkeypress)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|\{([^}]*)\}|([^\s>]+))",
        r"(?:^|\s)(?:@|v-on:|on:)keydown(?:[.|][\w-]+)*\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|\{([^}]*)\}|([^\s>]+))",
    )
    for pat in pats:
        m = re.search(pat, attrs, re.I)
        if m:
            val = next((g for g in m.groups() if g is not None), "")
            if val.strip():
                return True
    return False


def has_attr(attrs, name):
    pat = r"(?:^|\s)(?:[:@]|v-bind:)?" + re.escape(name) + r"\s*="
    return re.search(pat, attrs, re.I) is not None


def get_attr(attrs, name):
    pat = r"(?:^|\s)(?:[:@]|v-bind:)?" + re.escape(name) + r"\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|\{([^}]*)\}|([^\s>]+))"
    m = re.search(pat, attrs, re.I)
    if not m:
        return None
    for group in m.groups():
        if group is not None:
            return group
    return None


def mask_patterns(text, patterns):
    chars = list(text)

    def blank(a, b):
        for i in range(a, b):
            if chars[i] not in "\r\n":
                chars[i] = " "

    for pat in patterns:
        for m in re.finditer(pat, text, re.I | re.S):
            blank(m.start(), m.end())
    return "".join(chars)


def mask_code_and_comments(text):
    masked = mask_patterns(text, [r"<!--.*?-->", r"/\*.*?\*/"])
    masked = mask_patterns(masked, [r"<pre\b[^>]*>.*?</pre\s*>", r"<code\b[^>]*>.*?</code\s*>"])
    return masked


def line_col(text, idx):
    line = text.count("\n", 0, idx) + 1
    last_nl = text.rfind("\n", 0, idx)
    col = idx - last_nl
    return line, col


def make_finding(rule, rel, text, lines, idx, message=None, excerpt=None):
    meta = RULE_META[rule]
    line, col = line_col(text, idx)
    if excerpt is None:
        raw = lines[line - 1].strip() if 0 < line <= len(lines) else ""
        excerpt = raw[:180]
    return {
        "rule": rule,
        "severity": meta["severity"],
        "file": rel,
        "line": line,
        "column": col,
        "title": meta["title"],
        "message": message or meta["title"],
        "fix": meta["fix"],
        "cite": meta["cite"],
        "excerpt": excerpt,
    }


def load_contract(path):
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuditError("cannot read contract: %s" % exc)
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise AuditError("contract schema must be 1")
    if not isinstance(data.get("palette"), dict) or not isinstance(data.get("typography"), dict):
        raise AuditError("contract is missing palette or typography sections")
    colors = data.get("allowed_colors")
    if colors is None:
        colors = [v for k, v in data["palette"].items() if isinstance(v, str) and v.startswith("#")]
    colors_norm = sorted({normalize_hex(c) for c in colors if normalize_hex(c)})
    fonts = data.get("allowed_fonts")
    if fonts is None:
        fonts = [data["typography"].get("heading", ""), data["typography"].get("body", "")]
    fonts_norm = sorted({str(f).strip() for f in fonts if str(f).strip()})
    if not colors_norm or not fonts_norm:
        raise AuditError("contract has no allowed_colors or allowed_fonts")
    return {
        "path": str(p),
        "product_type": (data.get("product") or {}).get("product_type", ""),
        "stack": data.get("stack"),
        "allowed_colors": set(colors_norm),
        "allowed_fonts": {f.casefold() for f in fonts_norm},
        "allowed_colors_list": colors_norm,
        "allowed_fonts_list": fonts_norm,
        "brief": data.get("brief", ""),
        "catalog_sha256": (data.get("catalog") or {}).get("catalog_sha256", ""),
    }


def collect_files(target, max_bytes):
    t = Path(target)
    if not t.exists():
        raise AuditError("target does not exist: %s" % target)
    files = []
    skipped_large = []
    if t.is_file():
        if t.suffix.lower() not in TEXT_EXTS:
            raise AuditError("unsupported file extension: %s" % t.suffix)
        if t.stat().st_size > max_bytes:
            raise AuditError("file exceeds --max-file-bytes: %s" % t)
        files.append((t, t.name))
        return files, skipped_large
    if not t.is_dir():
        raise AuditError("target is not a file or directory: %s" % target)
    for root, dirs, names in os.walk(t, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(names):
            p = Path(root) / name
            if p.suffix.lower() not in TEXT_EXTS:
                continue
            if p.is_symlink():
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if size > max_bytes:
                skipped_large.append(p.relative_to(t).as_posix())
                continue
            files.append((p, p.relative_to(t).as_posix()))
    if not files:
        raise AuditError("no supported UI files found under %s" % target)
    return files, skipped_large


def extract_css_regions(rel, text):
    """Return list of (start_offset, text) for whole CSS files or style blocks/inline styles."""
    ext = Path(rel).suffix.lower()
    if ext in CSS_EXTS:
        return [(0, text)]
    regions = []
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", text, re.I | re.S):
        regions.append((m.start(1), m.group(1)))
    for m in re.finditer(r"\bstyle\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", text, re.I | re.S):
        val = m.group(1) if m.group(1) is not None else m.group(2)
        regions.append((m.start(), val))
    for m in re.finditer(r"\[#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\]", text):
        regions.append((m.start(), m.group(0)))
    return regions


def audit_project(target, contract=None, stack=None, accept=None, strict=False, max_bytes=MAX_FILE_BYTES):
    accept = sorted(set(accept or []))
    bad_rules = [r for r in accept if r not in RULE_META]
    if bad_rules:
        raise AuditError("unknown --accept rule id(s): %s" % ", ".join(bad_rules))
    if max_bytes <= 0:
        raise AuditError("--max-file-bytes must be positive")
    if contract is not None and stack is None:
        stack = contract.get("stack")
    if stack is not None:
        catalog = cat.load_catalog()
        if stack not in catalog["stacks"]:
            raise AuditError("unknown --stack %r; available: %s" % (stack, ", ".join(sorted(catalog["stacks"]))))

    file_pairs, skipped_large = collect_files(target, max_bytes)
    infos = []
    skipped_binary = []
    for path, rel in file_pairs:
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise AuditError("cannot read %s: %s" % (rel, exc))
        if b"\x00" in raw:
            skipped_binary.append(rel)
            continue
        text = raw.decode("utf-8-sig", errors="replace")
        infos.append({"path": path, "rel": rel, "text": text, "lines": text.splitlines(), "ext": Path(rel).suffix.lower()})
    if not infos:
        raise AuditError("no readable UI files found under %s" % target)

    findings = []

    def add(rule, info, idx, message=None, excerpt=None):
        findings.append(make_finding(rule, info["rel"], info["text"], info["lines"], idx, message, excerpt))

    for info in infos:
        if info["ext"] in (".html", ".htm", ".vue", ".svelte", ".jsx", ".tsx", ".astro"):
            info["masked"] = mask_code_and_comments(info["text"])
        else:
            info["masked"] = mask_patterns(info["text"], [r"/\*.*?\*/"])
    has_visible_focus = any(_has_visible_focus(i["masked"]) for i in infos)
    has_reduced_motion = any(re.search(r"@media[^{}]*prefers-reduced-motion", i["masked"], re.I) for i in infos)

    motion_locations = []
    for info in infos:
        text, lines, rel, ext = info["text"], info["lines"], info["rel"], info["ext"]
        masked = info["masked"]

        if ext in (".html", ".htm", ".vue", ".svelte", ".jsx", ".tsx", ".astro"):
            html = masked
            for m in re.finditer(r"<img\b[^>]*>", html, re.I | re.S):
                attrs = m.group(0)
                if "{..." in attrs:
                    continue
                has_alt = has_attr(attrs, "alt")
                decorative = bool(re.search(r"aria-hidden\s*=\s*[\"']?true|role\s*=\s*[\"']?(?:presentation|none)", attrs, re.I))
                if not has_alt and not decorative:
                    add("a11y-img-alt", info, m.start(), "img element has no alt attribute or decorative marker")
            for m in re.finditer(r"<button\b([^>]*)>(.*?)</button\s*>", html, re.I | re.S):
                attrs, inner = m.group(1), m.group(2)
                if "{..." in attrs:
                    continue
                has_name = any(has_attr(attrs, a) for a in ("aria-label", "aria-labelledby", "title"))
                inner_no_tags = re.sub(r"<[^>]+>", " ", inner)
                inner_text = re.sub(r"&nbsp;|&#160;", " ", inner_no_tags)
                dynamic_inner = bool(re.search(r"\{[^}]+\}", inner))
                inner_text = re.sub(r"\{[^}]*\}", " ", inner_text)
                label_text = re.sub(r"[\s\u200b]+", "", EMOJI_RE.sub("", inner_text))
                img_named = bool(re.search(r"<img\b[^>]*\balt\s*=\s*[\"']\s*[^\"'\s][^\"']*[\"']", inner, re.I))
                child_named = bool(re.search(r"aria-label\s*=\s*[\"'][^\"']+[\"']|<title>\s*[^<]+\s*</title>", inner, re.I))
                if img_named or child_named:
                    has_name = True
                if not has_name and not dynamic_inner and not label_text:
                    add("a11y-control-label", info, m.start(), "button has no visible text or aria-label/title")
                emoji_text = EMOJI_RE.sub("", inner_no_tags)
                emoji_text = re.sub(r"[\s.,;:!?/|+~-]+", "", emoji_text)
                if EMOJI_RE.search(inner_no_tags) and not re.sub(r"[\s.,;:!?/|+~-]+", "", emoji_text):
                    add("slop-emoji-icon", info, m.start(), "emoji used as the only visible button label")
            label_spans = [(m.start(), m.end()) for m in re.finditer(r"<label\b[^>]*>.*?</label\s*>", html, re.I | re.S)]
            label_for_ids = set()
            for m in re.finditer(r"<label\b([^>]*)>", html, re.I | re.S):
                attrs = m.group(1)
                val = get_attr(attrs, "for") or get_attr(attrs, "htmlFor")
                if val and "{" not in val:
                    label_for_ids.add(val.strip())
            dynamic_label_for = bool(re.search(r"\b(?:for|htmlFor)\s*=\s*\{", html))
            def check_control(tag, attrs, idx):
                if "{..." in attrs:
                    return
                if any(has_attr(attrs, a) for a in ("aria-label", "aria-labelledby", "title")):
                    return
                if any(a <= idx < b for a, b in label_spans):
                    return
                cid = get_attr(attrs, "id")
                if cid is not None and "{" not in cid and cid.strip() in label_for_ids:
                    return
                if dynamic_label_for and (cid is None or "{" in (cid or "")):
                    return
                add("a11y-form-label", info, idx, tag + " has no associated label or aria-label")
            for m in re.finditer(r"<input\b([^>]*)>", html, re.I | re.S):
                attrs = m.group(1)
                input_type = (get_attr(attrs, "type") or "text").strip().lower()
                if input_type in ("hidden", "submit", "button", "reset", "image"):
                    continue
                check_control("input", attrs, m.start())
            for tag in ("textarea", "select"):
                for m in re.finditer(r"<" + tag + r"\b([^>]*)>", html, re.I | re.S):
                    check_control(tag, m.group(1), m.start())
            for m in re.finditer(r"<html\b([^>]*)>", html, re.I | re.S):
                attrs = m.group(1)
                lang = get_attr(attrs, "lang")
                if lang is None or (not lang.strip() and "{" not in attrs):
                    add("a11y-html-lang", info, m.start(), "html element is missing a non-empty lang attribute")
            for m in re.finditer(r"<meta\b[^>]*>", html, re.I | re.S):
                tag = m.group(0)
                if not re.search(r"\bname\s*=\s*[\"']viewport[\"']", tag, re.I):
                    continue
                content = re.search(r"\bcontent\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag, re.I)
                cval = (content.group(1) if content and content.group(1) is not None else (content.group(2) if content else "")) or ""
                low = cval.lower().replace(" ", "")
                bad = "user-scalable=no" in low
                mm = re.search(r"maximum-scale=([0-9.]+)", low)
                if mm:
                    try:
                        if float(mm.group(1)) < 5:
                            bad = True
                    except ValueError:
                        bad = True
                if bad:
                    add("a11y-zoom-disabled", info, m.start(), "viewport disables zoom: " + cval[:100])
            for m in re.finditer(r"<iframe\b([^>]*)>", html, re.I | re.S):
                attrs = m.group(1)
                if "{..." in attrs:
                    continue
                title = get_attr(attrs, "title")
                if title is None or not title.strip():
                    add("a11y-iframe-title", info, m.start(), "iframe has no non-empty title")
            for m in re.finditer(r"(?<![-\w])tabindex\s*=\s*(?:[\"]?([1-9]\d*)[\"]?|\{\s*([1-9]\d*)\s*\})", html, re.I):
                val = m.group(1) or m.group(2)
                add("a11y-tabindex-positive", info, m.start(), "positive tabindex=" + val)
            for m in re.finditer(r"<(div|span)\b([^>]*)>", html, re.I | re.S):
                attrs = m.group(2)
                if "{..." in attrs:
                    continue
                if re.search(r"(?:^|\s)(?:onclick|@click|v-on:click|on:click)(?:[.|][\w-]+)*\s*=", attrs, re.I):
                    role_val = (get_attr(attrs, "role") or "").strip().casefold()
                    has_role = role_val in {"button", "link", "menuitem", "tab", "checkbox", "radio", "switch", "option"}
                    tab_val = get_attr(attrs, "tabindex")
                    has_tab = tab_val is not None and re.fullmatch(r"\d+", tab_val.strip()) is not None
                    has_key = _has_nonempty_key_handler(attrs)
                    if not (has_role and has_tab and has_key):
                        add("a11y-keyboard-click", info, m.start(), m.group(1) + " has a click handler without full keyboard attributes (role + tabindex + keydown)")
            for m in re.finditer(r"<([a-zA-Z][\w-]*)\b([^>]*\bclass(?:Name)?\s*=\s*[\"'][^\"']*(?:icon|badge)[^\"']*[\"'][^>]*)>([^<]{0,60})</", html, re.I | re.S):
                if EMOJI_RE.search(m.group(3)):
                    add("slop-emoji-icon", info, m.start(), "emoji inside an icon/badge element")
            for m in re.finditer(r"(?:class|className)\s*=\s*[\"']([^\"']{0,600})[\"']", html, re.I | re.S):
                cls = m.group(1)
                if re.search(r"\bfrom-(?:purple|violet|indigo|fuchsia|pink)-\d{2,3}\b", cls) and re.search(r"\bto-(?:purple|violet|indigo|fuchsia|pink|blue|cyan)-\d{2,3}\b", cls):
                    add("slop-purple-gradient", info, m.start(), "Tailwind purple/indigo gradient class pair")
                if "bg-clip-text" in cls and "text-transparent" in cls and "bg-gradient-" in cls:
                    add("slop-gradient-text", info, m.start(), "Tailwind gradient-clipped text")
            for m in re.finditer(r"(?:linear|radial|conic)-gradient\(((?:[^()]|\([^()]*\)){0,400})\)", html, re.I | re.S):
                _check_gradient(m, info, add)

        for m in re.finditer(r"outline\s*:\s*(?:none\b|0(?:\.0+)?(?:px|rem|em|pt|%)?(?=\s|;|\}|!|$))", masked, re.I):
            if not has_visible_focus:
                add("a11y-outline-removed", info, m.start(), "outline:none/0 found and no :focus-visible replacement exists in scanned files")
                break
        for m in re.finditer(r"(?:@keyframes\b|animation(?:-name)?\s*:\s*(?!none\b|0s?\b)[^;{}]+|transition\s*:\s*(?!none\b|0s?\b)[^;{}]+)", masked, re.I):
            val = m.group(0).casefold()
            if "animation" in val or "transition" in val:
                durs = re.findall(r"([0-9]*\.?[0-9]+)(ms|s)\b", val)
                if durs and all(float(n) == 0 for n, _ in durs):
                    continue
            motion_locations.append((info, m.start()))
            break

        for m in re.finditer(r"(?:-webkit-)?background-clip\s*:\s*text", masked, re.I):
            if re.search(r"gradient\s*\(", masked, re.I):
                add("slop-gradient-text", info, m.start(), "background-clip:text with gradient in the same file")
        for m in re.finditer(r"(?:linear|radial|conic)-gradient\(((?:[^()]|\([^()]*\)){0,400})\)", masked, re.I | re.S):
            _check_gradient(m, info, add)

        line_starts = [0]
        for i, ch in enumerate(masked):
            if ch == "\n":
                line_starts.append(i + 1)
        for ln, line in enumerate(masked.splitlines(), 1):
            hits = [p for p in SLOP_COPY_PATTERNS if re.search(p, line, re.I)]
            if hits:
                idx = line_starts[ln - 1] + (len(line) - len(line.lstrip()))
                add("slop-copy", info, idx, "template copy: " + ", ".join(sorted(set(hits))[:4]))
            ph = [p for p in PLACEHOLDER_IDENTITY_PATTERNS if re.search(p, line, re.I)]
            if ph:
                idx = line_starts[ln - 1] + (len(line) - len(line.lstrip()))
                mtext = ", ".join(sorted(set(x.group(0) for x in (re.search(p, line, re.I) for p in ph) if x)))
                add("slop-lorem-identity", info, idx, "placeholder content: " + mtext)

        if contract is not None:
            colors_found = []
            font_found = []
            for start, region in extract_css_regions(rel, masked):
                for pos, hx in extract_color_literals(region):
                    if hx not in contract["allowed_colors"]:
                        colors_found.append((start + pos, hx))
                for fm in re.finditer(r"font-family\s*:\s*([^;}\n]+)", region, re.I):
                    val = fm.group(1).strip()
                    if val.startswith("var(") or val.startswith("$") or "{" in val.split(",")[0]:
                        continue
                    first = val.split(",")[0].strip().strip("\"'")
                    low = first.casefold()
                    if not first or low in GENERIC_FONTS or low.startswith("var(") or low.startswith("--"):
                        continue
                    if low not in contract["allowed_fonts"]:
                        font_found.append((start + fm.start(), first))
            if colors_found:
                uniq = sorted({h for _, h in colors_found})
                idx = colors_found[0][0]
                add("contract-color-drift", info, idx, "colors outside contract palette: " + ", ".join(uniq[:8]) + (" (+%d more)" % (len(uniq) - 8) if len(uniq) > 8 else ""))
            if font_found:
                uniqf = sorted({f for _, f in font_found})
                idx = font_found[0][0]
                add("contract-font-drift", info, idx, "font families outside contract typography: " + ", ".join(uniqf[:6]))

    if motion_locations and not has_reduced_motion:
        info, idx = motion_locations[0]
        add("a11y-motion-preferences", info, idx, "animation/transition or @keyframes found but no prefers-reduced-motion rule exists in scanned files")

    seen = set()
    deduped = []
    for f in sorted(findings, key=lambda x: (x["file"], x["line"], x["column"], x["rule"])):
        key = (f["rule"], f["file"], f["line"], f["column"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(f)

    accepted_findings = [f for f in deduped if f["rule"] in accept]
    active_findings = [f for f in deduped if f["rule"] not in accept]
    counts = {"error": 0, "warn": 0}
    for f in active_findings:
        counts[f["severity"]] += 1
    failed = counts["error"] > 0 or (strict and counts["warn"] > 0)
    result = {
        "tool": "uiux-design-contract/audit.py",
        "tool_version": TOOL_VERSION,
        "schema": SCHEMA,
        "target": str(Path(target).resolve()),
        "stack": stack,
        "strict": bool(strict),
        "contract": {
            "path": contract["path"] if contract else None,
            "product_type": contract["product_type"] if contract else None,
            "brief": contract["brief"] if contract else None,
            "allowed_colors": contract["allowed_colors_list"] if contract else None,
            "allowed_fonts": contract["allowed_fonts_list"] if contract else None,
        } if contract else None,
        "files_scanned": [i["rel"] for i in infos],
        "skipped_large": skipped_large,
        "skipped_binary": skipped_binary,
        "summary": {
            "errors": counts["error"], "warnings": counts["warn"],
            "accepted": len(accepted_findings), "failed": failed,
        },
        "findings": active_findings,
        "accepted_findings": accepted_findings,
        "disclaimer": "Static heuristics only: verify rendered layout, contrast, keyboard flow, and screen-reader output in a real browser before release.",
        "verdict": "FAIL" if failed else "PASS",
    }
    return result


def _check_gradient(match, info, add):
    if match.lastindex and match.lastindex >= 2 and match.group(2) is not None:
        content = match.group(2)
    elif match.lastindex and match.group(1) is not None:
        content = match.group(1)
    else:
        content = match.group(0)
    hexes = {normalize_hex(h) for h in re.findall(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})(?![0-9a-fA-F])", content or "")}
    hits = sorted(h for h in hexes if h in AI_PURPLES)
    if hits and (len(hexes) >= 2 or any(h in ("#667EEA", "#764BA2") for h in hits)):
        add("slop-purple-gradient", info, match.start(), "gradient uses AI-purple/indigo cliche colors: " + ", ".join(hits))


def render_markdown(report):
    lines = []
    lines.append("# UI UX Design Audit")
    lines.append("")
    lines.append("- Target: %s" % report["target"])
    if report.get("contract"):
        c = report["contract"]
        lines.append("- Contract: product %s; allowed colors %d; allowed fonts %s" % (
            c["product_type"] or "unknown", len(c["allowed_colors"] or []), ", ".join(c["allowed_fonts"] or [])))
    lines.append("- Stack: %s" % (report.get("stack") or "not specified"))
    lines.append("- Files scanned: %d%s" % (
        len(report["files_scanned"]),
        (" (skipped large: %d)" % len(report["skipped_large"])) if report["skipped_large"] else ""))
    s = report["summary"]
    lines.append("- Verdict: **%s** — %d error(s), %d warning(s), %d accepted%s" % (
        report["verdict"], s["errors"], s["warnings"], s["accepted"],
        " (strict mode)" if report["strict"] else ""))
    lines.append("")
    if not report["findings"]:
        lines.append("No active static findings.")
    else:
        current = None
        for f in report["findings"]:
            if f["file"] != current:
                current = f["file"]
                lines.append("## %s" % current)
                lines.append("")
            lines.append("- **%s** line %d — %s (%s)" % (f["severity"].upper(), f["line"], f["rule"], f["title"]))
            lines.append("  - %s" % f["message"])
            lines.append("  - Fix: %s" % f["fix"])
            lines.append("  - Cite: %s" % f["cite"])
            if f["excerpt"]:
                lines.append("  - Excerpt: %s" % f["excerpt"])
        lines.append("")
    if report["accepted_findings"]:
        lines.append("## Accepted (suppressed by --accept)")
        lines.append("")
        for f in report["accepted_findings"]:
            lines.append("- %s:%d %s — %s" % (f["file"], f["line"], f["rule"], f["message"]))
        lines.append("")
    lines.append("---")
    lines.append("Static heuristics only: verify rendered layout, contrast, keyboard flow, and screen-reader output in a real browser before release.")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Static audit of HTML/CSS/JSX/Vue/Svelte/Astro UI files for accessibility tells, AI-template cliches, and design-contract drift."
    )
    parser.add_argument("target", help="file or directory to scan (read-only)")
    parser.add_argument("--contract", help="contract JSON produced by contract.py plan")
    parser.add_argument("--stack", help="implementation stack key (validated against the catalog)")
    parser.add_argument("--accept", default="", help="comma-separated exact rule IDs to suppress")
    parser.add_argument("--strict", action="store_true", help="warnings also fail (exit 1)")
    parser.add_argument("--json", action="store_true", help="print JSON report")
    parser.add_argument("--format", choices=["md", "json"], default="md", help="stdout format (default md)")
    parser.add_argument("--max-file-bytes", type=int, default=MAX_FILE_BYTES, help="skip files larger than this (default 1 MiB)")
    args = parser.parse_args(argv)
    accept = [x.strip() for x in args.accept.split(",") if x.strip()]
    try:
        contract = load_contract(args.contract) if args.contract else None
        report = audit_project(
            args.target, contract=contract, stack=args.stack, accept=accept,
            strict=args.strict, max_bytes=args.max_file_bytes,
        )
    except (AuditError, cat.CatalogError, KeyError, TypeError, AttributeError) as exc:
        print("AUDIT ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.json or args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(render_markdown(report))
    return 1 if report["summary"]["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
