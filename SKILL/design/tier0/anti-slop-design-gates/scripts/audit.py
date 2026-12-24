#!/usr/bin/env python3
"""Static anti-slop audit for HTML/CSS/JSX/TSX/Vue/Svelte/Astro pages.

Deterministic, stdlib-only heuristic scanner. It checks the statically
detectable subset of the Hallmark gate list and never claims to replace
real-browser rendering, contrast measurement or a fresh-context reviewer.
"""
from __future__ import annotations

import argparse
import colorsys
import html.parser
import json
import os
from urllib.parse import unquote
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as cat  # noqa: E402

SCHEMA = 1
TOOL_VERSION = "1.0.0"
TEXT_EXTS = {".html", ".htm", ".css", ".jsx", ".tsx", ".vue", ".svelte", ".astro"}
CSS_EXTS = {".css"}
MARKUP_EXTS = TEXT_EXTS - CSS_EXTS
SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", "out", ".next", ".nuxt", ".svelte-kit",
    "coverage", ".venv", "venv", "__pycache__", ".cache", "target", "vendor",
}
MAX_FILE_BYTES = 1024 * 1024

STAMP_LINE_RE = re.compile(r"^/\*\s+Hallmark\b")

RULE_META = {
    "floor-purple-gradient": {
        "severity": "error", "tier": "Floor",
        "title": "Purple/blue, purple/pink or cyan-on-dark gradient",
        "fix": "Use one anchor hue and solid ink; do not put the gradient on text.",
        "cite": "gates.md#2a",
    },
    "floor-raw-black-white": {
        "severity": "error", "tier": "Floor",
        "title": "Raw #000/#fff or oklch(0%/100%) outside the token block",
        "fix": "Tint black and white toward the anchor hue and lift them into tokens.",
        "cite": "gates.md#7a",
    },
    "floor-transition-all": {
        "severity": "error", "tier": "Floor",
        "title": "transition: all or animating width/height/top/left",
        "fix": "List opacity/transform only; never animate layout geometry.",
        "cite": "gates.md#10a",
    },
    "floor-hero-vh": {
        "severity": "error", "tier": "Floor",
        "title": "Hero or full-screen block sized in vh",
        "fix": "Use dvh or svh so mobile browser chrome does not crop the hero.",
        "cite": "gates.md#6a",
    },
    "floor-overflow-x-100vw": {
        "severity": "error", "tier": "Floor",
        "title": "100vw width or w-screen utility",
        "fix": "Use width: 100% instead of 100vw.",
        "cite": "gates.md#34",
    },
    "floor-overflow-x-missing": {
        "severity": "error", "tier": "Floor",
        "title": "overflow-x is not set on both html and body",
        "fix": "Set overflow-x: clip on html and body; verify 320 to 1920 in a browser.",
        "cite": "gates.md#34",
    },
    "floor-focus-visible-missing": {
        "severity": "error", "tier": "Floor",
        "title": "Interactive elements have no :focus-visible styling",
        "fix": "Add a :focus-visible ring at 3:1 or better; show it instantly.",
        "cite": "gates.md#26a",
    },
    "floor-focus-outline-removed": {
        "severity": "error", "tier": "Floor",
        "title": "Focus outline removed with no visible replacement",
        "fix": "Replace any outline removal with a visible :focus-visible outline or ring.",
        "cite": "gates.md#26a",
    },
    "floor-reduced-motion-missing": {
        "severity": "error", "tier": "Floor",
        "title": "Keyframes or transform motion without prefers-reduced-motion",
        "fix": "Add @media (prefers-reduced-motion: reduce) that removes or shortens the motion.",
        "cite": "gates.md#27",
    },
    "floor-emoji-icon": {
        "severity": "error", "tier": "Floor",
        "title": "Emoji used as an icon",
        "fix": "Use one icon library, custom SVG or typography instead of an emoji.",
        "cite": "gates.md#30a",
    },
    "floor-card-in-card": {
        "severity": "error", "tier": "Floor",
        "title": "A card nested inside a card",
        "fix": "Keep one containment layer; separate the inner content with rules or spacing.",
        "cite": "gates.md#4",
    },
    "floor-italic-heading": {
        "severity": "error", "tier": "Floor",
        "title": "One italic word or phrase inside an otherwise roman heading",
        "fix": "Set the whole heading one way or use a line break or second line.",
        "cite": "gates.md#38i",
    },
    "floor-copy-tells": {
        "severity": "error", "tier": "Floor",
        "title": "Copy tell: placeholder name, buzzword, filler opener or em/en dash",
        "fix": "Say what the product does in its own nouns; remove the dash and the cliché.",
        "cite": "gates.md#19",
    },
    "floor-template-punctuation": {
        "severity": "error", "tier": "Floor",
        "title": "Template punctuation: dot-chained meta, arrow-glued action, decorative dot or WORD - fragment",
        "fix": "Use line breaks, columns, hairlines or a verb label instead.",
        "cite": "gates.md#63",
    },
    "floor-raw-color-literal": {
        "severity": "error", "tier": "Floor",
        "title": "Colour literal outside the token block",
        "fix": "Lift the colour into :root / [data-theme] tokens and reference it with var().",
        "cite": "gates.md#48",
    },
    "floor-raw-font-literal": {
        "severity": "error", "tier": "Floor",
        "title": "font-family literal outside the token block",
        "fix": "Put each font stack in a token (for example --font-display) and use var().",
        "cite": "gates.md#48",
    },
    "floor-raw-spacing": {
        "severity": "error", "tier": "Floor",
        "title": "Raw padding/margin/gap length while --space-* tokens exist",
        "fix": "Use the --space-* token for the length (zero and auto are fine).",
        "cite": "gates.md#24a",
    },
    "floor-fake-send": {
        "severity": "error", "tier": "Floor",
        "title": "Form prints success with no request behind it",
        "fix": "Wire a real action or fetch before showing success; use an empty data-endpoint until wired.",
        "cite": "gates.md#70",
    },
    "floor-decorative-unlabeled": {
        "severity": "error", "tier": "Floor",
        "title": "Decorative svg/canvas has neither aria-hidden=true nor a label",
        "fix": "Add aria-hidden=\"true\" for decoration, or a label/title for meaningful art.",
        "cite": "gates.md#33",
    },
    "floor-two-sticky": {
        "severity": "error", "tier": "Floor",
        "title": "Two sticky elements share the top: 0 edge",
        "fix": "Offset the second sticky element below the first, for example top: var(--banner-height).",
        "cite": "gates.md#56",
    },
    "floor-reveal-hidden-at-rest": {
        "severity": "error", "tier": "Floor",
        "title": "Reveal class hides content at rest and depends on JavaScript",
        "fix": "Keep content visible by default or scope hiding under .js / @starting-style.",
        "cite": "gates.md#62",
    },
    "floor-tracked-caps-label": {
        "severity": "error", "tier": "Floor",
        "title": "Small text set uppercase, small-caps or letter-spaced past 0.03em",
        "fix": "Use sentence case in the body face, one step smaller and untracked.",
        "cite": "gates.md#67",
    },
    "floor-uppercase-tight-heading": {
        "severity": "error", "tier": "Floor",
        "title": "Uppercase display heading with line-height under 1.0",
        "fix": "Set line-height to at least 1.0 (1.02 to 1.08 recommended) or drop uppercase.",
        "cite": "gates.md#55a",
    },
    "floor-bare-1fr-image-grid": {
        "severity": "error", "tier": "Floor",
        "title": "Image-bearing grid track uses a bare 1fr",
        "fix": "Use minmax(0, 1fr) for image grid tracks.",
        "cite": "gates.md#50",
    },
    "floor-display-head-unbreakable": {
        "severity": "error", "tier": "Floor",
        "title": "Long unbreakable heading token without overflow-wrap: break-word",
        "fix": "Add overflow-wrap: break-word and min-width: 0 to the display head rule.",
        "cite": "gates.md#50",
    },
    "floor-stamp-missing": {
        "severity": "error", "tier": "Floor (opt-in)",
        "title": "Hallmark stamp missing from the first non-empty CSS line",
        "fix": "Make the first non-empty CSS line (only @charset may precede it) a /* Hallmark ... */ comment with the critique scores and weakest-axis fix.",
        "cite": "gates.md#20",
    },
    "reflex-gradient-text": {
        "severity": "warn", "tier": "Reflex",
        "title": "Gradient text outside a single-hue token ramp",
        "fix": "Use solid ink and weight or a display face; keep a sanctioned ramp inside 40 degrees.",
        "cite": "gates.md#2b",
    },
    "reflex-generic-display": {
        "severity": "warn", "tier": "Reflex",
        "title": "Display face is Inter/Roboto/Open Sans/Poppins/Lato or system",
        "fix": "Use a display face from the theme or fonts.md.",
        "cite": "gates.md#1",
    },
    "reflex-many-fonts": {
        "severity": "warn", "tier": "Reflex",
        "title": "More than three font families",
        "fix": "Keep display, body and one outlier; waive a font slot only on the record.",
        "cite": "gates.md#37",
    },
    "reflex-glow-blur": {
        "severity": "warn", "tier": "Reflex",
        "title": "Glow blob, blurred orb or aurora wash",
        "fix": "Use a solid or grained surface; elevate with lightness and offset shadows.",
        "cite": "gates.md#29",
    },
    "reflex-tailwind-swatch": {
        "severity": "warn", "tier": "Reflex",
        "title": "Tailwind stock indigo/violet/slate swatch",
        "fix": "Mix a colour for the page in OKLCH instead of the framework default palette.",
        "cite": "gates.md#74",
    },
    "reflex-small-body-text": {
        "severity": "warn", "tier": "Reflex",
        "title": "Running text under 12px or functional text under 11px",
        "fix": "Set body copy to 16px with 1.5 to 1.65 leading; step labels down one size.",
        "cite": "gates.md#75",
    },
    "reflex-line-length": {
        "severity": "warn", "tier": "Reflex",
        "title": "Running prose max-width outside 45 to 75ch",
        "fix": "Set running prose max-width around 65ch or verify rendered line length.",
        "cite": "gates.md#25",
    },
    "reflex-accented-heading": {
        "severity": "warn", "tier": "Reflex",
        "title": "One accented word or phrase inside a heading",
        "fix": "Set the whole head one way, use a line break or a second line at a second size.",
        "cite": "gates.md#38iii",
    },
    "reflex-three-icon-cards": {
        "severity": "warn", "tier": "Reflex",
        "title": "Three side-by-side icon-above-heading cards",
        "fix": "Build a different composition; do not default to three feature cards.",
        "cite": "gates.md#3",
    },
    "reflex-unverified-metric": {
        "severity": "warn", "tier": "Floor (human verify)",
        "title": "Social-proof or performance metric claim needs a real source",
        "fix": "Replace with the user's real number, a marked sample slot, or nothing; gate 46a is Floor.",
        "cite": "gates.md#46a",
    },
    "reflex-stock-footer": {
        "severity": "warn", "tier": "Reflex",
        "title": "Stock footer line (All rights reserved)",
        "fix": "Write the page's own footer; the stock line is a WARN in gate 19.",
        "cite": "gates.md#19",
    },
}

GENERIC_FONTS = {
    "serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif",
    "ui-serif", "ui-monospace", "ui-rounded", "math", "emoji", "fangsong", "-apple-system",
    "blinkmacsystemfont", "inherit", "initial", "unset", "revert", "revert-layer", "none",
}
SYSTEM_DISPLAY_FONTS = {
    "inter", "roboto", "open sans", "poppins", "lato", "system-ui", "-apple-system",
    "blinkmacsystemfont", "ui-sans-serif", "sans-serif", "segoe ui", "arial",
    "helvetica", "helvetica neue",
}
CSS_NAMED_COLORS = set("""
aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet
brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan
darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen
darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey
darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite
forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew
hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue
lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon
lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime
limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple
mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue
mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen
seashell sienna silver skyblue slateblue slategray slategrey snow springgreen steelblue tan teal
thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen
""".split())

AI_PURPLES = {
    "#667eea", "#764ba2", "#7c3aed", "#8b5cf6", "#a855f7", "#6366f1", "#4f46e5",
    "#c084fc", "#e879f9", "#d946ef", "#ec4899", "#9333ea", "#7e22ce", "#6d28d9",
}
PURPLE_NAMES = {
    "purple", "violet", "indigo", "fuchsia", "magenta", "orchid", "plum", "blueviolet",
    "darkviolet", "mediumpurple", "rebeccapurple", "darkorchid", "mediumorchid", "darkmagenta",
    "mediumvioletred",
}
CYAN_NAMES = {"cyan", "aqua", "turquoise", "darkturquoise", "lightseagreen", "darkcyan", "teal"}
DARK_NAMES = {"black", "navy", "midnightblue", "darkblue", "darkslateblue", "indigo"}
COLOR_PROPS = {
    "color", "background", "background-color", "background-image", "border", "border-color",
    "border-top", "border-right", "border-bottom", "border-left", "border-top-color",
    "border-right-color", "border-bottom-color", "border-left-color",
    "border-block", "border-inline", "border-block-start", "border-block-end",
    "border-inline-start", "border-inline-end", "border-block-color", "border-inline-color",
    "border-block-start-color", "border-block-end-color", "border-inline-start-color",
    "border-inline-end-color", "outline", "outline-color",
    "box-shadow", "text-shadow", "fill", "stroke", "text-decoration-color", "accent-color",
    "caret-color", "column-rule", "column-rule-color", "scrollbar-color",
}
SPACING_PROPS_RE = re.compile(
    r"^(?:padding|margin)(?:-(?:top|right|bottom|left|inline|block|inline-start|inline-end|block-start|block-end))?$"
    r"|^(?:gap|row-gap|column-gap)$"
)
LENGTH_RE = re.compile(r"(?<![\w-])-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|%|ch|vw|vh|dvh|svh|lvh)\b", re.I)
VW_RE = re.compile(r"(?<![\w-])-?100(?:\.0+)?vw\b", re.I)
VH_RE = re.compile(r"(?<![\w-])(\d+(?:\.\d+)?)vh\b", re.I)
HEX_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-fA-F])")
FUNC_COLOR_RE = re.compile(r"\b(?:rgba?|hsla?|oklch|oklab|lch|lab|hwb|color)\s*\(", re.I)
RAW_BW_RE = re.compile(
    r"#(?:0{3}|0{6}|0{8}|0{3}f|0{6}f{2}|f{3}|f{4}|f{6}|f{8})(?![0-9a-fA-F])|oklch\(\s*(?:0(?:\.0+)?|100(?:\.0+)?)%",
    re.I,
)
GRADIENT_RE = re.compile(r"(?:repeating-)?(?:linear|radial|conic)-gradient\s*\(", re.I)
VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)[^)]*\)")
FOCUS_VISIBLE_RE = re.compile(r":focus-visible\b", re.I)
REDUCED_MOTION_RE = re.compile(r"@media[^{]*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)", re.I)


def _is_reduced_motion_at_rule(at_rule: str) -> bool:
    low = (at_rule or "").strip().lower()
    if not low.startswith("@media"):
        return False
    query = low[len("@media"):].strip()
    for branch in _split_top_level(query, ","):
        b = branch.strip()
        if not b or b.startswith("not "):
            continue
        if "not (" in b or "not(" in b or "not " in b.replace("not all", ""):
            continue
        if re.search(r"prefers-reduced-motion\s*:\s*reduce", b):
            return True
    return False
REVEAL_TOKEN_RE = re.compile(r"(?:^|[-_])(reveal|aos|fade-in|fade-up|slide-up|scroll-animate|will-reveal|animate-in)(?:$|[-_])", re.I)
CARD_SUBPARTS = {
    "header", "body", "footer", "title", "content", "media", "text", "action", "actions",
    "meta", "icon", "grid", "list", "wrap", "image", "img", "desc", "description", "label",
    "sub", "eyebrow", "head", "top", "bottom", "shadow", "foreground", "background", "border",
    "ring", "radius", "padding", "margin", "gap", "color", "fill", "stroke", "outline",
    "divide", "from", "via", "to", "accent", "decoration", "caret", "bg",
}
CARD_ROOTS = {"card", "panel", "tile"}
CARD_UTILITY_PREFIXES = {"bg", "text", "border", "ring", "outline", "fill", "stroke", "divide", "from", "via", "to", "shadow", "accent", "decoration", "caret", "color"}
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")
ARROW_RE = re.compile("[\u2190\u2192\u2191\u2193\u2794\u279C\u00BB\u203A]")
SKIP_TEXT_TAGS = {"script", "style", "code", "pre", "textarea", "noscript", "template", "title", "desc"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


def _mask_comments(text: str) -> str:
    chars = list(text)
    index = 0
    length = len(text)
    quote = None
    while index < length:
        char = text[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
            index += 1
            continue
        if char in ('"', "'"):
            quote = char
            index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "*":
            end = text.find("*/", index + 2)
            end = length if end == -1 else end + 2
            for cursor in range(index, end):
                if chars[cursor] not in ("\n", "\r"):
                    chars[cursor] = " "
            index = end
            continue
        index += 1
    return "".join(chars)


def _find_matching(text: str, open_idx: int, end: int, open_char: str = "{", close_char: str = "}") -> int:
    depth = 0
    index = open_idx
    quote = None
    while index < end:
        char = text[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
            index += 1
            continue
        if char in ('"', "'"):
            quote = char
            index += 1
            continue
        if char == open_char:
            depth += 1
        elif char == close_char:
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return end


def _find_paren_end(text: str, open_idx: int) -> int:
    return _find_matching(text, open_idx, len(text), "(", ")")


def _replace_nesting_amp(child: str, parent: str) -> str:
    out = []
    quote = None
    bracket = 0
    index = 0
    while index < len(child):
        char = child[index]
        if quote:
            out.append(char)
            if char == "\\" and index + 1 < len(child):
                out.append(child[index + 1])
                index += 2
                continue
            if char == quote:
                quote = None
        elif char in ('"', "'"):
            quote = char
            out.append(char)
        elif char == "[":
            bracket += 1
            out.append(char)
        elif char == "]":
            bracket = max(0, bracket - 1)
            out.append(char)
        elif char == "&" and bracket == 0:
            out.append(parent)
        else:
            out.append(char)
        index += 1
    return "".join(out)


def _combine_nested_selector(parent: str, child: str) -> str:
    if not parent:
        return child
    parents = [part.strip() for part in _split_top_level(parent, ",") if part.strip()]
    children = [part.strip() for part in _split_top_level(child, ",") if part.strip()]
    combined = []
    for parent_part in parents:
        for child_part in children:
            if "&" in child_part:
                combined.append(_replace_nesting_amp(child_part, parent_part))
            else:
                combined.append(parent_part + " " + child_part)
    return ", ".join(combined)


def _token_selector(selector: str) -> bool:
    value = (selector or "").strip().lower()
    if not value:
        return False
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if not parts:
        return False
    for part in parts:
        if re.fullmatch(r":root(?:\[[^\]]+\])?", part):
            continue
        if re.fullmatch(r":host(?:\[[^\]]+\])?", part):
            continue
        if re.fullmatch(r"\[data-theme[^\]]*\]", part):
            continue
        if re.fullmatch(r"(?:html|body)?(?:\.dark|\.light|\.theme-[a-z0-9-]+)(?:\[[^\]]+\])?", part):
            continue
        return False
    return True


def _root_var_scope(decl) -> bool:
    for item in decl.at_stack:
        low = item.lower()
        if low.startswith("@theme") or low.startswith("@property"):
            return True
    parts = [part.strip().lower() for part in decl.selector.split(",") if part.strip()]
    return any(re.fullmatch(r":root(?:\[[^\]]+\])?", part) or re.fullmatch(r":host(?:\[[^\]]+\])?", part) for part in parts)


@dataclass
class CssDecl:
    prop: str
    value: str
    offset: int
    line: int
    col: int
    selector: str
    at_stack: tuple
    kind: str
    token_block: bool
    important: bool = False


@dataclass
class CssRule:
    prelude: str
    selector: str
    at_stack: tuple
    offset: int
    line: int
    col: int
    decls: list = field(default_factory=list)
    kind: str = "style"


@dataclass
class CssDoc:
    raw: str
    masked: str
    rules: list
    decls: list
    has_starting_style: bool
    defined_vars: dict
    has_reduced_motion_media: bool
    line_offset: int = 0


class _CssParser:
    def __init__(self, raw: str, line_offset: int = 0):
        self.raw = raw
        self.masked = _mask_comments(raw)
        self.line_offset = line_offset
        self.rules = []
        self.decls = []
        self.has_starting_style = False
        self.defined_vars = {}
        self._parse_container(0, len(self.masked), (), "")

    def _pos(self, index: int):
        line = self.masked.count("\n", 0, index) + 1 + self.line_offset
        last = self.masked.rfind("\n", 0, index)
        col = index - last if last != -1 else index + 1
        return line, col

    def _kind_for(self, at_stack, default="style"):
        joined = " ".join(at_stack).lower()
        if "@keyframes" in joined:
            return "keyframes"
        if "@font-face" in joined:
            return "font-face"
        if "@property" in joined:
            return "property"
        if "@theme" in joined:
            return "theme"
        return default

    def _is_token_block(self, prop, selector, at_stack, kind):
        if prop.startswith("--"):
            return True
        if kind in ("font-face", "property", "theme"):
            return True
        if any(item.lower().startswith("@theme") or item.lower().startswith("@property") for item in at_stack):
            return True
        return _token_selector(selector)

    def _parse_container(self, start: int, end: int, at_stack: tuple, selector_prefix: str):
        index = start
        while index < end:
            while index < end and self.masked[index] in " \t\r\n;":
                index += 1
            if index >= end:
                break
            seg_start = index
            depth_paren = 0
            depth_bracket = 0
            quote = None
            cursor = index
            delim_idx = -1
            delim_char = ""
            while cursor < end:
                char = self.masked[cursor]
                if quote:
                    if char == "\\":
                        cursor += 2
                        continue
                    if char == quote:
                        quote = None
                    cursor += 1
                    continue
                if char in ('"', "'"):
                    quote = char
                    cursor += 1
                    continue
                if char == "(":
                    depth_paren += 1
                elif char == ")":
                    depth_paren = max(0, depth_paren - 1)
                elif char == "[":
                    depth_bracket += 1
                elif char == "]":
                    depth_bracket = max(0, depth_bracket - 1)
                elif depth_paren == 0 and depth_bracket == 0 and char in ("{", ";", "}"):
                    delim_idx = cursor
                    delim_char = char
                    break
                cursor += 1
            if delim_idx == -1:
                break
            if delim_char in (";", "}"):
                index = delim_idx + 1
                continue
            prelude = self.masked[seg_start:delim_idx].strip()
            close = _find_matching(self.masked, delim_idx, end)
            inner_start = delim_idx + 1
            inner_end = close
            prelude_offset = seg_start + (len(self.masked[seg_start:delim_idx]) - len(prelude))
            if prelude:
                if prelude.startswith("@"):
                    token_match = re.split(r"[\s(]", prelude, maxsplit=1)
                    name = token_match[0].lower() if token_match else prelude.lower()
                    if name in ("@media", "@supports", "@layer", "@container", "@scope", "@document", "@starting-style"):
                        if name == "@starting-style":
                            self.has_starting_style = True
                        self._parse_container(inner_start, inner_end, at_stack + (prelude,), selector_prefix)
                    elif name in ("@keyframes", "@-webkit-keyframes", "@-moz-keyframes"):
                        self._parse_decl_block(prelude, inner_start, inner_end, at_stack + (prelude,),
                                               prelude, prelude_offset)
                    elif name == "@font-face":
                        self._parse_decl_block(prelude, inner_start, inner_end, at_stack + (prelude,),
                                               prelude, prelude_offset, kind="font-face")
                    elif name == "@property":
                        self._parse_decl_block(prelude, inner_start, inner_end, at_stack + (prelude,),
                                               prelude, prelude_offset, kind="property")
                    elif name == "@theme":
                        self._parse_decl_block(prelude, inner_start, inner_end, at_stack + (prelude,),
                                               prelude, prelude_offset, kind="theme")
                    else:
                        if self._has_top_level_brace(inner_start, inner_end):
                            self._parse_decl_block(prelude, inner_start, inner_end, at_stack + (prelude,),
                                                   prelude, prelude_offset)
                        else:
                            self._parse_decl_block(prelude, inner_start, inner_end, at_stack + (prelude,),
                                                   prelude, prelude_offset, kind="at")
                else:
                    combined = _combine_nested_selector(selector_prefix, prelude)
                    self._parse_decl_block(prelude, inner_start, inner_end, at_stack, combined, prelude_offset)
            if close >= end:
                break
            index = close + 1

    def _has_top_level_brace(self, start: int, end: int) -> bool:
        depth_paren = 0
        quote = None
        cursor = start
        while cursor < end:
            char = self.masked[cursor]
            if quote:
                if char == "\\":
                    cursor += 2
                    continue
                if char == quote:
                    quote = None
                cursor += 1
                continue
            if char in ('"', "'"):
                quote = char
            elif char == "(":
                depth_paren += 1
            elif char == ")":
                depth_paren = max(0, depth_paren - 1)
            elif char == "{" and depth_paren == 0:
                return True
            cursor += 1
        return False

    def _parse_decl_block(self, prelude, start, end, at_stack, selector, block_offset, kind=None):
        rule_decls = []
        kind_value = kind or self._kind_for(at_stack)
        index = start
        while index < end:
            while index < end and self.masked[index] in " \t\r\n;":
                index += 1
            if index >= end:
                break
            seg_start = index
            depth_paren = 0
            depth_bracket = 0
            quote = None
            cursor = index
            delim_idx = -1
            delim_char = ""
            while cursor < end:
                char = self.masked[cursor]
                if quote:
                    if char == "\\":
                        cursor += 2
                        continue
                    if char == quote:
                        quote = None
                    cursor += 1
                    continue
                if char in ('"', "'"):
                    quote = char
                    cursor += 1
                    continue
                if char == "(":
                    depth_paren += 1
                elif char == ")":
                    depth_paren = max(0, depth_paren - 1)
                elif char == "[":
                    depth_bracket += 1
                elif char == "]":
                    depth_bracket = max(0, depth_bracket - 1)
                elif depth_paren == 0 and depth_bracket == 0 and char in (";", "{", "}"):
                    delim_idx = cursor
                    delim_char = char
                    break
                cursor += 1
            if delim_idx == -1:
                self._parse_decl_segment(seg_start, end, selector, at_stack, kind_value, rule_decls)
                break
            if delim_char == "{":
                nested_prelude = self.masked[seg_start:delim_idx].strip()
                close = _find_matching(self.masked, delim_idx, end)
                if nested_prelude:
                    child_kind = None
                    if nested_prelude.startswith("@"):
                        token_match = re.split(r"[\s(]", nested_prelude, maxsplit=1)
                        name = token_match[0].lower() if token_match else ""
                        if name in ("@media", "@supports", "@container", "@starting-style"):
                            self._parse_container(delim_idx + 1, close, at_stack + (nested_prelude,), selector)
                            if close >= end:
                                break
                            index = close + 1
                            continue
                        if name in ("@font-face", "@property", "@theme"):
                            self._parse_decl_block(nested_prelude, delim_idx + 1, close,
                                                   at_stack + (nested_prelude,), nested_prelude,
                                                   seg_start, kind=name[1:])
                            if close >= end:
                                break
                            index = close + 1
                            continue
                        child_kind = self._kind_for(at_stack + (nested_prelude,))
                    child_selector = _combine_nested_selector(selector, nested_prelude)
                    self._parse_decl_block(nested_prelude, delim_idx + 1, close, at_stack,
                                           child_selector, seg_start, kind=child_kind)
                if close >= end:
                    break
                index = close + 1
                continue
            if delim_char == "}":
                self._parse_decl_segment(seg_start, delim_idx, selector, at_stack, kind_value, rule_decls)
                index = delim_idx + 1
                break
            self._parse_decl_segment(seg_start, delim_idx, selector, at_stack, kind_value, rule_decls)
            index = delim_idx + 1
        if rule_decls:
            line, col = self._pos(max(0, min(block_offset, len(self.masked))))
            self.rules.append(CssRule(prelude=prelude, selector=selector, at_stack=at_stack,
                                      offset=block_offset, line=line, col=col, decls=rule_decls,
                                      kind=kind_value))

    def _parse_decl_segment(self, start, end, selector, at_stack, kind, bucket):
        while start < end and self.masked[start] in " \t\r\n":
            start += 1
        while end > start and self.masked[end - 1] in " \t\r\n":
            end -= 1
        if start >= end:
            return
        depth_paren = 0
        quote = None
        colon = -1
        cursor = start
        while cursor < end:
            char = self.masked[cursor]
            if quote:
                if char == "\\":
                    cursor += 2
                    continue
                if char == quote:
                    quote = None
                cursor += 1
                continue
            if char in ('"', "'"):
                quote = char
            elif char == "(":
                depth_paren += 1
            elif char == ")":
                depth_paren = max(0, depth_paren - 1)
            elif char == ":" and depth_paren == 0:
                colon = cursor
                break
            cursor += 1
        if colon == -1:
            return
        prop = self.masked[start:colon].strip().lower()
        if not (re.fullmatch(r"--[a-z0-9_-]+", prop) or re.fullmatch(r"[a-z-]+", prop)):
            return
        val_start = colon + 1
        while val_start < end and self.masked[val_start] in " \t\r\n":
            val_start += 1
        val_raw = self.masked[val_start:end].strip()
        important = bool(re.search(r"!important\s*$", val_raw, flags=re.I))
        value = re.sub(r"\s*!important\s*$", "", val_raw, flags=re.I).strip()
        if not value:
            return
        line, col = self._pos(val_start)
        token_block = self._is_token_block(prop, selector, at_stack, kind)
        decl = CssDecl(prop=prop, value=value, offset=val_start, line=line, col=col,
                       selector=selector, at_stack=at_stack, kind=kind, token_block=token_block,
                       important=important)
        bucket.append(decl)
        self.decls.append(decl)
        if prop.startswith("--"):
            self.defined_vars[prop] = value


def parse_css(raw: str, line_offset: int = 0) -> CssDoc:
    parser = _CssParser(raw, line_offset=line_offset)
    masked = parser.masked
    has_reduced = False
    for rule in parser.rules:
        if not any(_is_reduced_motion_at_rule(at_rule) for at_rule in rule.at_stack):
            continue
        if any(_decl_disables_motion(decl) for decl in rule.decls):
            has_reduced = True
            break
    return CssDoc(raw=raw, masked=masked, rules=parser.rules, decls=parser.decls,
                  has_starting_style=parser.has_starting_style, defined_vars=parser.defined_vars,
                  has_reduced_motion_media=has_reduced, line_offset=line_offset)


def parse_inline_decls(value: str, line: int, col: int = 1):
    decls = []
    segments = []
    depth = 0
    quote = None
    start = 0
    index = 0
    while index < len(value):
        char = value[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
            index += 1
            continue
        if char in ('"', "'"):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        elif char == ";" and depth == 0:
            segments.append(value[start:index])
            start = index + 1
        index += 1
    segments.append(value[start:])
    for segment in segments:
        segment = segment.strip()
        if ":" not in segment:
            continue
        prop, raw_value = segment.split(":", 1)
        prop = prop.strip().lower()
        raw_value = raw_value.strip()
        if not prop or not raw_value:
            continue
        if not (re.fullmatch(r"--[a-z0-9_-]+", prop) or re.fullmatch(r"[a-z-]+", prop)):
            continue
        important = bool(re.search(r"!important\s*$", raw_value, flags=re.I))
        cleaned = re.sub(r"\s*!important\s*$", "", raw_value, flags=re.I).strip()
        decls.append(CssDecl(prop=prop, value=cleaned, offset=0, line=line, col=col,
                             selector="[inline style]", at_stack=(), kind="inline",
                             token_block=prop.startswith("--"), important=important))
    return decls


def gradient_calls(text: str):
    calls = []
    for match in GRADIENT_RE.finditer(text):
        open_idx = text.find("(", match.start())
        if open_idx == -1:
            continue
        close_idx = _find_paren_end(text, open_idx)
        args = text[open_idx + 1: close_idx if close_idx < len(text) else len(text)]
        calls.append((match.group(0).rstrip("( ").lower(), args, match.start()))
    return calls


def expand_vars(value: str, vars_map: dict, depth: int = 2) -> str:
    result = value
    for _ in range(depth):
        changed = False
        out = []
        index = 0
        while index < len(result):
            match = re.search(r"\bvar\(", result[index:], re.I)
            if not match:
                out.append(result[index:])
                break
            start = index + match.start()
            out.append(result[index:start])
            open_idx = start + 3
            close_idx = _find_paren_end(result, open_idx)
            if close_idx >= len(result):
                out.append(result[start:])
                break
            inner = result[open_idx + 1:close_idx]
            parts = _split_top_level(inner, ",")
            name = parts[0].strip() if parts else ""
            fallback = ",".join(parts[1:]).strip() if len(parts) > 1 else None
            if name in vars_map:
                out.append(vars_map[name])
                changed = True
            elif fallback is not None:
                out.append(fallback)
                changed = True
            else:
                out.append(result[start:close_idx + 1])
            index = close_idx + 1
        updated = "".join(out)
        if not changed:
            break
        result = updated
    return result


def _remove_func_calls(value: str, name: str) -> str:
    pattern = re.compile(r"(?<![\w-])" + re.escape(name) + r"\s*\(", re.I)
    result = value
    while True:
        match = pattern.search(result)
        if not match:
            return result
        open_idx = result.find("(", match.start())
        close_idx = _find_paren_end(result, open_idx)
        if close_idx >= len(result):
            return result
        result = result[:match.start()] + result[close_idx + 1:]


def strip_vars(value: str) -> str:
    return _remove_func_calls(value, "var")


def has_color_literal(value: str) -> bool:
    cleaned = _remove_func_calls(value, "url")
    if HEX_COLOR_RE.search(strip_vars(cleaned)):
        return True
    for match in FUNC_COLOR_RE.finditer(cleaned):
        open_idx = cleaned.find("(", match.start())
        close_idx = _find_paren_end(cleaned, open_idx)
        if close_idx >= len(cleaned):
            return True
        args = cleaned[open_idx + 1:close_idx]
        args_no_var = _remove_func_calls(args, "var")
        if re.search(r"\d", args_no_var) or "#" in args_no_var:
            return True
        for token in re.findall(r"[A-Za-z]+", args_no_var):
            low = token.lower()
            if low in CSS_NAMED_COLORS and low != "transparent":
                return True
    named_source = _remove_func_calls(strip_vars(cleaned), "url")
    for token in re.findall(r"[A-Za-z]+", named_source):
        if token.lower() in CSS_NAMED_COLORS:
            return True
    return False


def _gradient_source(value: str) -> str:
    stripped = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', value)
    return _remove_func_calls(stripped, "url")


def extract_font_families(value: str) -> list:
    cleaned = strip_vars(value)
    families = []
    for part in re.split(r",(?![^()]*\))", cleaned):
        name = part.strip().strip("\"'").strip()
        if not name:
            continue
        lowered = name.lower()
        if lowered in GENERIC_FONTS or lowered.startswith("ui-"):
            continue
        if re.fullmatch(r"[-+]?[0-9.%]+[a-z%]*", lowered):
            continue
        families.append(name)
    return families


def _split_top_level(value: str, sep: str = ",") -> list:
    parts = []
    depth_paren = 0
    quote = None
    start = 0
    index = 0
    while index < len(value):
        char = value[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
            index += 1
            continue
        if char in ('"', "'"):
            quote = char
        elif char == "(":
            depth_paren += 1
        elif char == ")":
            depth_paren = max(0, depth_paren - 1)
        elif char == sep and depth_paren == 0:
            parts.append(value[start:index])
            start = index + 1
        index += 1
    parts.append(value[start:])
    return [p.strip() for p in parts if p.strip()]


def parse_length_px(value: str, default_em: float = 16.0):
    match = re.search(r"(-?(?:\d+\.?\d*|\.\d+))\s*(px|rem|em|pt|pc|in|cm|mm)\b", value, re.I)
    if not match:
        return None
    number = float(match.group(1))
    unit = match.group(2).lower()
    factors = {"px": 1.0, "rem": 16.0, "em": default_em, "pt": 4.0 / 3.0, "pc": 16.0,
               "in": 96.0, "cm": 37.795, "mm": 3.7795}
    return number * factors.get(unit, 1.0)


def parse_em(value: str, font_size_px: float = 16.0):
    match = re.search(r"(-?(?:\d+\.?\d*|\.\d+))\s*em\b", value, re.I)
    if match:
        return float(match.group(1))
    match = re.search(r"(-?(?:\d+\.?\d*|\.\d+))\s*rem\b", value, re.I)
    if match:
        return float(match.group(1)) * 16.0 / max(1.0, font_size_px)
    match = re.search(r"(-?(?:\d+\.?\d*|\.\d+))\s*px\b", value, re.I)
    if match:
        return float(match.group(1)) / max(1.0, font_size_px)
    return None


def parse_line_height(value: str, font_size_px=None):
    stripped = value.strip().lower()
    if re.fullmatch(r"-?(?:\d+\.?\d*|\.\d+)", stripped):
        return float(stripped)
    if stripped.endswith("%"):
        try:
            return float(stripped[:-1]) / 100.0
        except ValueError:
            return None
    em_match = re.fullmatch(r"(-?(?:\d+\.?\d*|\.\d+))\s*em", stripped)
    if em_match:
        return float(em_match.group(1))
    rem_match = re.fullmatch(r"(-?(?:\d+\.?\d*|\.\d+))\s*rem", stripped)
    if rem_match and font_size_px:
        return float(rem_match.group(1)) * 16.0 / font_size_px
    px = parse_length_px(stripped)
    if px is not None and font_size_px:
        return px / font_size_px
    return None


def color_info(token: str):
    token = token.strip().lower()
    if token == "transparent":
        return ("transparent", None, 0.0, 0.0, token)
    if re.fullmatch(r"#(?:[0-9a-f]{4}|[0-9a-f]{8})", token) and _alpha_zero_color(token):
        return ("transparent", None, 0.0, 0.0, token)
    if re.match(r"(?:rgba?|hsla?|oklch|oklab|lch|lab|hwb|color)\(", token) and _alpha_zero_color(token):
        return ("transparent", None, 0.0, 0.0, token)
    if token in CSS_NAMED_COLORS:
        if token == "black":
            return ("named", 0.0, 0.0, 0.0, token)
        if token in PURPLE_NAMES:
            return ("named", 280.0, 0.7, 0.5, token)
        if token in CYAN_NAMES:
            return ("named", 185.0, 0.8, 0.6, token)
        if token in DARK_NAMES:
            return ("named", 240.0, 0.6, 0.12, token)
        return ("named", None, 0.0, 0.5, token)
    match = re.fullmatch(r"#([0-9a-fA-F]{3,8})", token)
    if match:
        hex_value = match.group(1)
        if len(hex_value) in (3, 4):
            hex_value = "".join(ch * 2 for ch in hex_value[:3])
        elif len(hex_value) in (6, 8):
            hex_value = hex_value[:6]
        else:
            return None
        try:
            red = int(hex_value[0:2], 16) / 255.0
            green = int(hex_value[2:4], 16) / 255.0
            blue = int(hex_value[4:6], 16) / 255.0
        except ValueError:
            return None
        hue, sat, val = colorsys.rgb_to_hsv(red, green, blue)
        return ("hex", hue * 360.0, sat, val, token)
    match = re.match(r"rgba?\(([^)]+)\)", token)
    if match:
        body = match.group(1).replace("/", " ").replace(",", " ")
        parts = [p for p in body.split() if p]
        if len(parts) < 3:
            return None
        try:
            if "%" in parts[0]:
                red = float(parts[0].strip("%")) / 100.0
                green = float(parts[1].strip("%")) / 100.0
                blue = float(parts[2].strip("%")) / 100.0
            else:
                red = float(parts[0]) / 255.0
                green = float(parts[1]) / 255.0
                blue = float(parts[2]) / 255.0
        except ValueError:
            return None
        hue, sat, val = colorsys.rgb_to_hsv(red, green, blue)
        return ("rgb", hue * 360.0, sat, val, token)
    match = re.match(r"hsla?\(([^)]+)\)", token)
    if match:
        body = match.group(1).replace("/", " ").replace(",", " ")
        parts = [p for p in body.split() if p]
        if len(parts) < 3:
            return None
        try:
            hue = float(re.sub(r"deg$", "", parts[0]))
            sat = float(parts[1].strip("%")) / 100.0
            light = float(parts[2].strip("%")) / 100.0
        except ValueError:
            return None
        return ("hsl", hue % 360.0, sat, light, token)
    match = re.match(r"oklch\(([^)]+)\)", token)
    if match:
        body = match.group(1).replace("/", " ").replace(",", " ")
        parts = [p for p in body.split() if p]
        if len(parts) < 3:
            return None
        try:
            lightness = float(parts[0].strip("%"))
            if lightness > 1:
                lightness /= 100.0
            chroma = float(parts[1])
            hue = float(re.sub(r"deg$", "", parts[2])) % 360.0
        except ValueError:
            return None
        return ("oklch", hue, chroma, lightness, token)
    return None


def color_hue(token: str):
    info = color_info(token)
    if not info:
        return None
    kind, hue, sat_or_chroma, light_or_val, _ = info
    if kind == "oklch":
        return hue if sat_or_chroma >= 0.03 else None
    if kind in ("hex", "rgb", "hsl"):
        return hue if sat_or_chroma >= 0.12 else None
    return info[1] if kind == "named" else None


def hue_spread(hues: list):
    if len(hues) < 2:
        return 0.0
    spread = 0.0
    for index, first in enumerate(hues):
        for second in hues[index + 1:]:
            diff = abs(first - second) % 360.0
            diff = min(diff, 360.0 - diff)
            spread = max(spread, diff)
    return spread


def _extract_color_tokens(expr: str) -> list:
    tokens = []
    for match in re.finditer(r"\btransparent\b", expr, re.I):
        tokens.append(match.group(0).lower())
    for match in re.finditer(r"var\(\s*(--[A-Za-z0-9_-]+)[^)]*\)", expr, re.I):
        tokens.append(match.group(0))
    for match in HEX_COLOR_RE.finditer(expr):
        tokens.append(match.group(0))
    for pattern in (r"rgba?\([^)]*\)", r"hsla?\([^)]*\)", r"oklch\([^)]*\)"):
        for match in re.finditer(pattern, expr, re.I):
            tokens.append(match.group(0))
    for name in re.findall(r"(?<![\w#-])[A-Za-z]+(?![\w-])", expr):
        if name.lower() in CSS_NAMED_COLORS:
            tokens.append(name.lower())
    return tokens


def gradient_is_purple(args: str, vars_map: dict) -> bool:
    expanded = expand_vars(args, vars_map)
    colors = _extract_color_tokens(expanded)
    has_cyan = False
    has_dark = False
    for color in colors:
        info = color_info(color)
        if not info:
            continue
        kind, hue, sat_or_chroma, light_or_val, raw = info
        low = raw.lower()
        if low in AI_PURPLES or low in PURPLE_NAMES:
            return True
        if kind in ("hex", "rgb"):
            if hue is not None and 255.0 <= hue <= 335.0 and sat_or_chroma >= 0.30 and 0.12 <= light_or_val <= 0.90:
                return True
            if hue is not None and 165.0 <= hue <= 200.0 and sat_or_chroma >= 0.40:
                has_cyan = True
            if light_or_val <= 0.22:
                has_dark = True
        elif kind == "hsl":
            if 255.0 <= hue <= 335.0 and sat_or_chroma >= 0.30 and 0.12 <= light_or_val <= 0.90:
                return True
            if 165.0 <= hue <= 200.0 and sat_or_chroma >= 0.40:
                has_cyan = True
            if light_or_val <= 0.24:
                has_dark = True
        elif kind == "oklch":
            if 255.0 <= hue <= 335.0 and sat_or_chroma >= 0.05 and 0.12 <= light_or_val <= 0.90:
                return True
            if 165.0 <= hue <= 205.0 and sat_or_chroma >= 0.05:
                has_cyan = True
            if light_or_val <= 0.32:
                has_dark = True
        elif kind == "named":
            if raw.lower() in CYAN_NAMES:
                has_cyan = True
            if raw.lower() in DARK_NAMES or raw.lower() == "black":
                has_dark = True
    return has_cyan and has_dark


def gradient_ramp_compliant(args: str, vars_map: dict) -> bool:
    stops = _split_top_level(args, ",")
    hues = []
    saw_color = False
    for stop in stops:
        tokens = _extract_color_tokens(stop)
        if not tokens:
            continue
        for token in tokens:
            if _alpha_zero_color(token):
                continue
            if token.lower().startswith("var("):
                name_match = re.search(r"var\(\s*(--[A-Za-z0-9_-]+)", token, re.I)
                if not name_match or name_match.group(1) not in vars_map:
                    return False
                resolved = expand_vars(vars_map[name_match.group(1)], vars_map)
                color_tokens = _extract_color_tokens(resolved)
                if len(color_tokens) != 1:
                    return False
                token_value = color_tokens[0]
                if _alpha_zero_color(token_value):
                    continue
            else:
                return False
            hue = color_hue(token_value)
            if hue is None:
                return False
            hues.append(hue)
            saw_color = True
    if not saw_color:
        return False
    return hue_spread(hues) <= 40.0


@dataclass
class HtmlNode:
    tag: str
    attrs: dict
    line: int
    col: int
    parent: object
    children: list = field(default_factory=list)
    text_segments: list = field(default_factory=list)
    order: int = 0
    raw_tag: str = ""


class _MarkupParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = HtmlNode("#document", {}, 1, 1, None)
        self.stack = [self.root]
        self.elements = []
        self._order = 0

    def _make_node(self, tag, attrs, push, raw_tag=""):
        line, col = self.getpos()
        tag = tag.lower()
        attr_map = {}
        for key, value in attrs:
            attr_map[key.lower()] = value if value is not None else ""
        parent = self.stack[-1]
        node = HtmlNode(tag=tag, attrs=attr_map, line=line, col=col, parent=parent, order=self._order, raw_tag=raw_tag)
        self._order += 1
        parent.children.append(node)
        self.elements.append(node)
        if push and tag not in VOID_TAGS:
            self.stack.append(node)

    def _raw_tag_from_text(self, fallback):
        text = self.get_starttag_text() or ""
        match = re.match(r"<\s*([A-Za-z][\w.:-]*)", text)
        return match.group(1) if match else fallback

    def handle_starttag(self, tag, attrs):
        self._make_node(tag, attrs, push=True, raw_tag=self._raw_tag_from_text(tag))

    def handle_startendtag(self, tag, attrs):
        self._make_node(tag, attrs, push=False, raw_tag=self._raw_tag_from_text(tag))

    def handle_endtag(self, tag):
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if not data:
            return
        line, col = self.getpos()
        self.stack[-1].text_segments.append((data, line, col))


@dataclass
class MarkupDoc:
    raw: str
    text: str
    root: HtmlNode
    elements: list


def _mask_jsx_gt(source: str) -> str:
    out = []
    index = 0
    length = len(source)
    in_tag = False
    quote = None
    brace = 0
    while index < length:
        ch = source[index]
        if not in_tag:
            if ch == "<" and index + 1 < length and (source[index + 1].isalpha() or source[index + 1] in ("/", "!")):
                in_tag = True
                quote = None
                brace = 0
            out.append(ch)
            index += 1
            continue
        if ch == ">" and brace > 0:
            out.append("&gt;")
            index += 1
            continue
        if quote:
            if ch == quote:
                quote = None
            out.append(ch)
            index += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            out.append(ch)
            index += 1
            continue
        if ch == "{":
            brace += 1
            out.append(ch)
            index += 1
            continue
        if ch == "}":
            if brace > 0:
                brace -= 1
            out.append(ch)
            index += 1
            continue
        if ch == ">":
            in_tag = False
            out.append(ch)
            index += 1
            continue
        out.append(ch)
        index += 1
    return "".join(out)


def parse_markup(source: str):
    parser = _MarkupParser()
    try:
        parser.feed(source)
        parser.close()
    except Exception as exc:  # noqa: BLE001
        raise ValueError("cannot parse markup: %s" % exc) from exc
    return MarkupDoc(raw=source, text=source, root=parser.root, elements=parser.elements)


def node_classes(node) -> list:
    raw = node.attrs.get("class") or node.attrs.get("classname") or ""
    if not raw:
        return []
    tokens = re.findall(r"[A-Za-z_!][A-Za-z0-9_:/\-\[\]\.#%(),]*", raw)
    seen = []
    for token in tokens:
        if token not in seen:
            seen.append(token)
    return seen


def node_attr(node, name: str, default=""):
    value = node.attrs.get(name.lower())
    return default if value is None else value


def ancestors(node):
    current = node.parent
    while current is not None:
        yield current
        current = current.parent


def has_ancestor_tag(node, tags) -> bool:
    for parent in ancestors(node):
        if parent.tag in tags:
            return True
    return False


def descendants(node):
    for child in node.children:
        yield child
        yield from descendants(child)


def element_visible_text(node) -> str:
    if node.tag in SKIP_TEXT_TAGS:
        return ""
    parts = []
    def walk(current):
        for text, _, _ in current.text_segments:
            parts.append(text)
        for child in current.children:
            if child.tag in SKIP_TEXT_TAGS:
                continue
            walk(child)
    walk(node)
    return " ".join(" ".join(parts).split())


def iter_visible_segments(doc: MarkupDoc, ext: str = ""):
    skip_tags = SKIP_TEXT_TAGS - {"template"} if ext == ".vue" else SKIP_TEXT_TAGS
    for element in doc.elements:
        if not element.text_segments:
            continue
        if element.tag in skip_tags or has_ancestor_tag(element, skip_tags):
            continue
        for text, line, col in element.text_segments:
            if text.strip():
                yield element, text, line, col


def _has_click_handler(element) -> bool:
    for key in element.attrs:
        low = key.lower()
        if low in ("onclick", "onkeydown", "onkeypress"):
            return True
        if re.match(r"^@(?:click|keydown|keypress)(?:\.|$)", low):
            return True
        if re.match(r"^v-on:(?:click|keydown|keypress)(?:\.|$)", low):
            return True
        if re.match(r"^on:(?:click|keydown|keypress)(?:\||$)", low):
            return True
    return False


FRAMEWORK_EXTS = {".jsx", ".tsx", ".vue", ".svelte", ".astro"}


def _is_disabled_control(element) -> bool:
    if element.tag not in ("button", "input", "select", "textarea"):
        return False
    if "disabled" in element.attrs:
        return True
    child = element
    current = element.parent
    while current is not None and current.tag != "#document":
        if current.tag == "fieldset" and "disabled" in current.attrs:
            legends = [c for c in current.children if c.tag == "legend"]
            if not (legends and child is legends[0]):
                return True
        child = current
        current = current.parent
    return False


def is_interactive(element, framework=False) -> bool:
    tag = element.tag
    role = (element.attrs.get("role") or "").strip().lower()
    if framework and getattr(element, "raw_tag", "") and element.raw_tag[0].isupper():
        return False
    if _is_disabled_control(element):
        return False
    if tag == "input":
        input_type = (element.attrs.get("type") or "text").strip().lower()
        if input_type == "hidden":
            return False
        return True
    if tag in ("button", "select", "textarea", "summary"):
        return True
    if tag == "a" and "href" in element.attrs:
        return True
    if role in ("button", "link", "tab", "checkbox", "radio", "switch", "menuitem", "option"):
        return True
    if "tabindex" in element.attrs and element.attrs.get("tabindex", "").strip() not in ("", "-1"):
        return True
    if _has_click_handler(element):
        return True
    return False


def is_card_token(token: str) -> bool:
    base = token.lower().split(":")[-1]
    if "__" in base:
        return False
    base = base.split("--", 1)[0]
    words = [w for w in re.split(r"[-_]", base) if w]
    if not words:
        return False
    root_positions = [i for i, word in enumerate(words) if word in CARD_ROOTS]
    if not root_positions:
        return False
    if any(word in CARD_SUBPARTS for word in words if word not in CARD_ROOTS):
        return False
    if words[0] in CARD_UTILITY_PREFIXES and root_positions[0] > 0:
        return False
    return True


def is_card_node(node) -> bool:
    return any(is_card_token(token) for token in node_classes(node))


def parse_element_styles(doc: MarkupDoc):
    inline_decls = []
    for element in doc.elements:
        raw = element.attrs.get("style")
        if raw and raw.strip():
            inline_decls.extend(parse_inline_decls(raw, element.line, element.col))
    return inline_decls


def extract_style_blocks(raw: str):
    blocks = []
    for match in re.finditer(r"<style\b[^>]*>(.*?)</style>", raw, re.I | re.S):
        content = match.group(1)
        content_start = match.start(1)
        line_offset = raw.count("\n", 0, content_start)
        blocks.append(parse_css(content, line_offset=line_offset))
    return blocks


@dataclass
class ScannedFile:
    display: str
    path: Path
    ext: str
    text: str
    markup: object = None
    css_docs: list = field(default_factory=list)
    inline_decls: list = field(default_factory=list)
    root: object = None


class AuditError(ValueError):
    """Raised when the target cannot be audited safely."""


class AuditContext:
    def __init__(self, files, require_stamp=False):
        self.files = files
        self.require_stamp = require_stamp
        self.findings = []
        self.vars_map = {}
        self.root_vars = {}
        self.has_space_tokens = False
        self.all_css = []
        self.img_classes = set()
        self.parsed_ok = True
        other_vars = {}
        for sf in files:
            if sf.ext in CSS_EXTS:
                sf.css_docs = [parse_css(sf.text)]
            else:
                markup_source = _mask_jsx_gt(sf.text) if sf.ext in (".jsx", ".tsx") else sf.text
                sf.markup = parse_markup(markup_source)
                sf.css_docs = extract_style_blocks(sf.text)
                sf.inline_decls = parse_element_styles(sf.markup)
            for doc in sf.css_docs:
                self.all_css.append((sf, doc))
                for decl in doc.decls:
                    if not decl.prop.startswith("--"):
                        continue
                    target = self.root_vars if _root_var_scope(decl) else other_vars
                    target[decl.prop] = decl.value
                    if decl.prop.startswith("--space-"):
                        self.has_space_tokens = True
            for decl in sf.inline_decls:
                if decl.prop.startswith("--"):
                    other_vars[decl.prop] = decl.value
                    if decl.prop.startswith("--space-"):
                        self.has_space_tokens = True
            if sf.markup is not None:
                for element in sf.markup.elements:
                    if any(desc.tag == "img" for desc in descendants(element)):
                        self.img_classes.update(node_classes(element))
        self.vars_map = dict(other_vars)
        self.vars_map.update(self.root_vars)
        self._ordered_cache = {}
        self._vars_cache = {}

    def ordered_css_for(self, sf):
        key = id(sf)
        if key in self._ordered_cache:
            return self._ordered_cache[key]
        external_css = [(s, doc) for s, doc in self.all_css if s.ext in CSS_EXTS]
        if sf.markup is None:
            self._ordered_cache[key] = []
            return self._ordered_cache[key]
        if sf.ext not in (".html", ".htm"):
            self._ordered_cache[key] = list(external_css) + [(sf, doc) for doc in sf.css_docs]
            return self._ordered_cache[key]
        css_by_path = {}
        for csf, doc in external_css:
            try:
                resolved = os.path.normcase(str(Path(csf.path).resolve()))
            except OSError:
                resolved = os.path.normcase(str(csf.path))
            css_by_path.setdefault(resolved, (csf, doc))
        base_dir = Path(sf.path).parent if sf.path is not None else None
        ordered = []
        used_css = set()
        used_docs = set()
        style_docs = list(sf.css_docs)
        for element in sf.markup.elements:
            tag = element.tag
            if tag == "link":
                rel_tokens = (element.attrs.get("rel") or "").lower().split()
                if "stylesheet" not in rel_tokens or "alternate" in rel_tokens:
                    continue
                if "disabled" in element.attrs:
                    continue
                href = (element.attrs.get("href") or "").strip()
                if not href or href.startswith(("http://", "https://", "//", "data:")):
                    continue
                media_attr = (element.attrs.get("media") or "").strip().lower()
                if media_attr:
                    media_parts = [part.strip() for part in media_attr.split(",") if part.strip()]
                    if not media_parts or not all(re.fullmatch(r"(?:only\s+)?(?:screen|all)", part) for part in media_parts):
                        continue
                clean_href = unquote(href.split("?", 1)[0].split("#", 1)[0].strip())
                entry = None
                if clean_href:
                    targets = []
                    if clean_href.startswith("/"):
                        if sf.root is not None:
                            try:
                                targets.append((Path(sf.root) / clean_href.lstrip("/")).resolve())
                            except OSError:
                                pass
                    elif base_dir is not None:
                        try:
                            targets.append((base_dir / clean_href).resolve())
                        except OSError:
                            pass
                    for target in targets:
                        entry = css_by_path.get(os.path.normcase(str(target)))
                        if entry is not None:
                            break
                if entry is not None and id(entry[1]) not in used_css:
                    used_css.add(id(entry[1]))
                    ordered.append(entry)
            elif tag == "style":
                for doc in style_docs:
                    if id(doc) in used_docs:
                        continue
                    if doc.line_offset + 1 >= element.line:
                        used_docs.add(id(doc))
                        ordered.append((sf, doc))
                        break
        for doc in style_docs:
            if id(doc) not in used_docs:
                used_docs.add(id(doc))
                ordered.append((sf, doc))
        self._ordered_cache[key] = ordered
        return ordered

    def vars_for(self, sf):
        key = id(sf)
        if key in self._vars_cache:
            return self._vars_cache[key]
        root_vars = {}
        other_vars = {}
        if sf.markup is None:
            docs = list(sf.css_docs)
            inline_decls = []
        else:
            docs = [doc for _, doc in self.ordered_css_for(sf)]
            inline_decls = sf.inline_decls
        for doc in docs:
            for decl in doc.decls:
                if not decl.prop.startswith("--"):
                    continue
                target = root_vars if _root_var_scope(decl) else other_vars
                target[decl.prop] = decl.value
        for decl in inline_decls:
            if decl.prop.startswith("--"):
                other_vars[decl.prop] = decl.value
        merged = dict(other_vars)
        merged.update(root_vars)
        self._vars_cache[key] = merged
        return merged

    def add(self, rule_id, file_display, line, col, evidence):
        meta = RULE_META[rule_id]
        self.findings.append({
            "rule": rule_id,
            "severity": meta["severity"],
            "tier": meta["tier"],
            "title": meta["title"],
            "fix": meta["fix"],
            "cite": meta["cite"],
            "file": file_display,
            "line": int(line),
            "column": int(col),
            "evidence": _truncate(str(evidence).replace("\n", " ").strip(), 240),
            "accepted": False,
        })

    def iter_decls(self):
        for sf in self.files:
            for doc in sf.css_docs:
                for decl in doc.decls:
                    yield sf, decl
            for decl in sf.inline_decls:
                yield sf, decl


def _truncate(text: str, limit: int = 180) -> str:
    value = str(text)
    if len(value) <= limit:
        return value
    return value[: limit - 1] + "…"


def _selector_is_hero(selector: str) -> bool:
    value = (selector or "").lower()
    return bool(re.search(r"(hero|masthead|banner|splash|page-top|cover|fold)", value))


def _opacity_zero(value: str) -> bool:
    match = re.fullmatch(r"\s*(-?(?:\d+\.?\d*|\.\d+))%?\s*", value)
    if not match:
        return False
    try:
        number = float(match.group(1))
    except ValueError:
        return False
    if value.strip().endswith("%"):
        number /= 100.0
    return number == 0.0


def _transition_props(value: str) -> list:
    cleaned = strip_vars(value)
    props = []
    for part in _split_top_level(cleaned, ","):
        first = re.split(r"\s+", part.strip(), maxsplit=1)[0].lower() if part.strip() else ""
        if first:
            props.append(first)
    return props


def _spacing_raw(value: str) -> bool:
    cleaned = strip_vars(value)
    cleaned = re.sub(r"(?<![\d.])0(?:\.0+)?(?:px|rem|em|%)?(?![\d.])", " ", cleaned, flags=re.I)
    return bool(LENGTH_RE.search(cleaned))


def check_decl_rules(ctx: AuditContext):
    for sf, decl in ctx.iter_decls():
        prop = decl.prop
        value = decl.value
        # floor-purple-gradient
        gradient_source = _gradient_source(value)
        if "gradient" in gradient_source.lower():
            for _, args, _ in gradient_calls(gradient_source):
                if gradient_is_purple(args, ctx.vars_for(sf)):
                    ctx.add("floor-purple-gradient", sf.display, decl.line, decl.col,
                            "%s: %s" % (prop, _truncate(value, 140)))
                    break
        # floor-raw-black-white
        if not decl.token_block and decl.kind != "font-face" and RAW_BW_RE.search(_remove_func_calls(strip_vars(value), "url")):
            ctx.add("floor-raw-black-white", sf.display, decl.line, decl.col,
                    "%s: %s" % (prop, _truncate(value, 140)))
        # floor-transition-all
        if prop in ("transition", "transition-property"):
            bad = [p for p in _transition_props(value) if p in ("all", "width", "height", "top", "left")]
            if bad:
                ctx.add("floor-transition-all", sf.display, decl.line, decl.col,
                        "%s: %s (bad properties: %s)" % (prop, _truncate(value, 120), ", ".join(bad)))
        elif decl.kind == "keyframes" and prop in ("width", "height", "top", "left"):
            ctx.add("floor-transition-all", sf.display, decl.line, decl.col,
                    "keyframe animates %s: %s" % (prop, _truncate(value, 100)))
        # floor-hero-vh
        if prop in ("height", "min-height", "max-height", "block-size", "min-block-size"):
            for match in VH_RE.finditer(value):
                size = float(match.group(1))
                if _selector_is_hero(decl.selector) or size >= 95:
                    ctx.add("floor-hero-vh", sf.display, decl.line, decl.col,
                            "%s: %s (selector %s)" % (prop, _truncate(value, 100), _truncate(decl.selector, 80)))
                    break
        # floor-overflow-x-100vw
        if VW_RE.search(value):
            ctx.add("floor-overflow-x-100vw", sf.display, decl.line, decl.col,
                    "%s: %s" % (prop, _truncate(value, 120)))
        # floor-raw-color-literal
        if not decl.token_block and decl.kind != "font-face":
            is_color_prop = prop in COLOR_PROPS or bool(re.match(r"^(?:border|outline|column-rule)(?:-(?:top|right|bottom|left|block|inline|block-start|block-end|inline-start|inline-end))?-color$", prop))
            if is_color_prop and has_color_literal(value):
                ctx.add("floor-raw-color-literal", sf.display, decl.line, decl.col,
                        "%s: %s" % (prop, _truncate(value, 140)))
        # floor-raw-font-literal
        if prop == "font-family" and not decl.token_block and decl.kind != "font-face":
            families = extract_font_families(value)
            if families:
                ctx.add("floor-raw-font-literal", sf.display, decl.line, decl.col,
                        "font-family literal: %s" % _truncate(value, 140))
        # floor-raw-spacing
        if ctx.has_space_tokens and SPACING_PROPS_RE.match(prop) and not decl.token_block and decl.kind != "keyframes":
            if _spacing_raw(value):
                ctx.add("floor-raw-spacing", sf.display, decl.line, decl.col,
                        "%s: %s" % (prop, _truncate(value, 120)))


def _selector_labelish(selector: str) -> bool:
    value = (selector or "").lower()
    if re.search(r"eyebrow|kicker|overline|label|caption|tag|chip|badge|\bnav\b|button|meta|byline|status", value):
        return True
    if re.search(r"(^|[\s,>])th([\s,{:]|$)", value):
        return True
    return False


def _rule_text_transform_upper(rule) -> object:
    for decl in rule.decls:
        if decl.prop == "text-transform" and "uppercase" in decl.value.lower():
            return decl
    return None


def _rule_has_small_caps(rule) -> object:
    for decl in rule.decls:
        if decl.prop in ("font-variant", "font-variant-caps") and "small-caps" in decl.value.lower():
            return decl
    return None


def _rule_font_size(rule):
    for decl in rule.decls:
        if decl.prop == "font-size":
            px = parse_length_px(decl.value)
            if px is not None:
                return px, decl
    return None, None


def _first_decl(rule, props):
    wanted = (props,) if isinstance(props, str) else tuple(props)
    for decl in rule.decls:
        if decl.prop in wanted:
            return decl
    return None


def check_rule_rules(ctx: AuditContext):
    for sf, doc in ctx.all_css:
        for rule in doc.rules:
            if rule.kind in ("font-face", "property", "theme", "at"):
                continue
            sel = rule.selector.lower()
            # floor-tracked-caps-label
            if rule.kind != "keyframes":
                if "wordmark" not in sel and "logo" not in sel:
                    fs, _ = _rule_font_size(rule)
                    labelish = _selector_labelish(sel)
                    trigger = None
                    for decl in rule.decls:
                        low = decl.value.lower()
                        if decl.prop == "text-transform" and "uppercase" in low:
                            if (fs is not None and fs <= 15.5) or (fs is None and labelish):
                                trigger = decl
                                break
                        if decl.prop in ("font-variant", "font-variant-caps") and "small-caps" in low:
                            if (fs is not None and fs <= 15.5) or (fs is None and labelish):
                                trigger = decl
                                break
                    if trigger is None:
                        for decl in rule.decls:
                            if decl.prop == "letter-spacing":
                                em = parse_em(decl.value, fs if fs is not None else 16.0)
                                if em is not None and em > 0.0301:
                                    if (fs is not None and fs <= 15.5) or (fs is None and labelish):
                                        trigger = decl
                                        break
                    if trigger is not None:
                        ctx.add("floor-tracked-caps-label", sf.display, trigger.line, trigger.col,
                                "%s: %s (selector %s)" % (trigger.prop, _truncate(trigger.value, 80),
                                                         _truncate(rule.selector, 80)))
                # floor-uppercase-tight-heading
                upper_decl = _rule_text_transform_upper(rule)
                if upper_decl is not None:
                    fs, _ = _rule_font_size(rule)
                    lh_decl = _first_decl(rule, "line-height")
                    lh = parse_line_height(lh_decl.value, fs) if lh_decl else None
                    headingish = bool(re.search(r"(^|[\s,.#>])h[1-6]([\s,.#:>{]|$)|hero|display|headline|heading|title", sel))
                    if lh is not None and lh < 1.0 - 1e-9 and (headingish or (fs is not None and fs >= 32)):
                        ctx.add("floor-uppercase-tight-heading", sf.display, lh_decl.line, lh_decl.col,
                                "line-height %s with text-transform: uppercase" % _truncate(lh_decl.value, 60))
                # reflex-line-length
                if not re.search(r"\.(lede|caption|intro|byline|label)\b", sel) and re.search(
                        r"(^|[\s,>])(p|article|body)([\s,.#:>{]|$)|\.prose\b|\.body-copy\b|paragraph", sel):
                    for decl in rule.decls:
                        if decl.prop == "max-width":
                            match = re.search(r"(\d+(?:\.\d+)?)ch\b", decl.value)
                            if match and (float(match.group(1)) < 45 or float(match.group(1)) > 75):
                                ctx.add("reflex-line-length", sf.display, decl.line, decl.col,
                                        "max-width %s on prose selector %s" % (match.group(0), _truncate(rule.selector, 80)))
                # reflex-small-body-text
                running = bool(re.search(r"(^|[\s,>])(body|p|li|article)([\s,.#:>{]|$)|\.prose\b|\.lede\b|\.body-copy\b", sel))
                functional = bool(re.search(r"label|button|\bnav\b|\ba\b|input|select|textarea|caption|\btag\b|\bchip\b|\bbadge\b|\bmeta\b|footnote", sel))
                if running or functional:
                    for decl in rule.decls:
                        if decl.prop == "font-size":
                            px = parse_length_px(decl.value)
                            if px is None:
                                continue
                            if running and px < 12:
                                ctx.add("reflex-small-body-text", sf.display, decl.line, decl.col,
                                        "font-size %s on %s" % (_truncate(decl.value, 40), _truncate(rule.selector, 80)))
                            elif functional and px < 11:
                                ctx.add("reflex-small-body-text", sf.display, decl.line, decl.col,
                                        "font-size %s on functional selector %s" % (_truncate(decl.value, 40), _truncate(rule.selector, 80)))
                # reflex-gradient-text
                clip_decl = None
                gradients = []
                for decl in rule.decls:
                    if decl.prop in ("background-clip", "-webkit-background-clip") and "text" in decl.value.lower():
                        clip_decl = decl
                    gradient_source = _gradient_source(decl.value)
                    if decl.prop in ("background", "background-image") and "gradient" in gradient_source.lower():
                        for _, args, _ in gradient_calls(gradient_source):
                            gradients.append((decl, args))
                if clip_decl is not None and gradients:
                    file_vars = ctx.vars_for(sf)
                    for gdecl, args in gradients:
                        if gradient_is_purple(args, file_vars):
                            continue
                        if gradient_ramp_compliant(args, file_vars):
                            continue
                        ctx.add("reflex-gradient-text", sf.display, clip_decl.line, clip_decl.col,
                                "background-clip: text with gradient: %s" % _truncate(gdecl.value, 120))
                        break
                # floor-reveal-hidden-at-rest
                hide_decl = None
                for decl in rule.decls:
                    if decl.prop == "opacity" and _opacity_zero(decl.value):
                        hide_decl = decl
                        break
                    if decl.prop == "visibility" and decl.value.strip().lower() in ("hidden", "collapse"):
                        hide_decl = decl
                        break
                if hide_decl is not None:
                    tokens = re.findall(r"\.([A-Za-z_][\w-]*)", sel) + re.findall(r"\[([a-z-]+)", sel)
                    revealish = any(REVEAL_TOKEN_RE.search(tok) or tok in ("reveal", "aos", "fade-in", "fade-up", "slide-up", "animate-in") for tok in tokens)
                    if revealish:
                        scoped = _reveal_scoped_by_js(rule.selector)
                        self_start = any(d.prop in ("animation", "animation-name") and d.value.strip().lower() not in ("none", "initial", "unset") for d in rule.decls)
                        if not scoped and not doc.has_starting_style and not self_start:
                            ctx.add("floor-reveal-hidden-at-rest", sf.display, hide_decl.line, hide_decl.col,
                                    "%s: %s (selector %s)" % (hide_decl.prop, _truncate(hide_decl.value, 50), _truncate(rule.selector, 80)))
                # floor-bare-1fr-image-grid
                for decl in rule.decls:
                    if decl.prop in ("grid-template-columns", "grid-template") and ctx.img_classes:
                        cleaned = strip_vars(_remove_func_calls(decl.value, "minmax"))
                        if re.search(r"(?<![\w.-])1fr\b", cleaned):
                            sel_classes = set(re.findall(r"\.([A-Za-z_][\w-]*)", rule.selector))
                            if sel_classes & ctx.img_classes:
                                ctx.add("floor-bare-1fr-image-grid", sf.display, decl.line, decl.col,
                                        "grid track %s on image container %s" % (_truncate(decl.value, 80), _truncate(rule.selector, 80)))
                # CSS content arrow on an action
                for decl in rule.decls:
                    if decl.prop == "content" and ARROW_RE.search(decl.value):
                        if re.search(r"(^|[\s,>])(a|button)([\s,.:#\[]|$)|\.(btn|button|cta|link)\b", sel):
                            ctx.add("floor-template-punctuation", sf.display, decl.line, decl.col,
                                    "CSS content arrow on action selector %s" % _truncate(rule.selector, 80))
                        elif decl.selector:
                            pass


COPY_TELL_PATTERNS = [
    ("jane doe", r"\bjane doe\b"),
    ("acme", r"\bacme\b"),
    ("nexus", r"\bnexus\b"),
    ("seamless", r"\bseamless(?:ly)?\b"),
    ("robust", r"\brobust(?:ly)?\b"),
    ("empower", r"\bempowers?(?:ed|ing)?\b"),
    ("supercharge", r"\bsupercharg(?:e|es|ed|ing)\b"),
    ("elevate", r"\belevat(?:e|es|ed|ing)\b"),
    ("effortless", r"\beffortless(?:ly)?\b"),
    ("unlock", r"\bunlocks?(?:ed|ing)?\b"),
    ("unleash", r"\bunleash(?:es|ed|ing)?\b"),
    ("next-generation", r"\bnext[\s-]generation\b"),
    ("world-class", r"\bworld[\s-]class\b"),
    ("best-in-class", r"\bbest[\s-]in[\s-]class\b"),
    ("industry-leading", r"\bindustry[\s-]leading\b"),
    ("mission-critical", r"\bmission[\s-]critical\b"),
    ("future-proof", r"\bfuture[\s-]proof\b"),
    ("quietly trusted by", r"\bquietly trusted by\b"),
    ("built for the modern team", r"\bbuilt for the modern team\b"),
    ("in today's landscape", r"\bin today'?s landscape\b"),
]
REBUTTAL_RE = re.compile(
    r"\b(?:not|isn't|is not)\s+(?:just\s+)?(?:a|an)\s+[a-z]+(?:\s*[.,]\s*(?:it's|it is))?\s*[.,]?\s+(?:a|an)\s+[a-z]+\b",
    re.I,
)
METRIC_PATTERNS = [
    r"\btrusted by\s+(?:over\s+)?[\d,.]+(?:\+)?(?:\s*(?:k|m|million|thousand))?\s*(?:teams|companies|users|customers|developers|brands)\b",
    r"\b[\d,.]+\+?\s*(?:happy\s+)?(?:customers|users|teams|companies|developers|subscribers|downloads|reviews)\b",
    r"\b\d+(?:\.\d+)?\s*/\s*5\b",
    r"\b\d+x\s+(?:faster|more|cheaper|better)\b",
    r"\b\d{1,3}%\s+(?:faster|more|less|of\s+(?:users|teams|customers))\b",
]
SUCCESS_RE = re.compile(
    r"(?:\bsent\b|\breserved\b|\bsubscribed\b|you're on the list|you are on the list|we'll be in touch|message received|form submitted|\bthanks\b|\bthank you\b|\bsuccess\b)",
    re.I,
)
SUCCESS_ONLY_RE = re.compile(
    r"^\s*(?:thanks|thank you|sent|reserved|subscribed|success|you're on the list|you are on the list|we'll be in touch)[!.\s]*$",
    re.I,
)
STATUS_CONTAINER_RE = re.compile(r"success|thanks|sent|subscribed|confirmation|toast|alert|status", re.I)


def _own_name_match(phrase: str, own_names) -> bool:
    if isinstance(own_names, str):
        own_names = [own_names]
    needle = cat.normalize(phrase)
    if not needle:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])"
    return any(re.search(pattern, name) is not None for name in own_names if name)


def _visible_segments_in(node):
    segments = []
    def walk(current):
        for text, line, col in current.text_segments:
            if text.strip():
                segments.append((current, text, line, col))
        for child in current.children:
            if child.tag in SKIP_TEXT_TAGS:
                continue
            walk(child)
    walk(node)
    return segments


def _check_copy_segments(ctx: AuditContext, sf: ScannedFile, doc: MarkupDoc):
    own_names = []
    for element in doc.elements:
        if element.tag == "title":
            own_names.append(cat.normalize(_raw_text(element)))
            break
    for element in doc.elements:
        classes = [token.lower() for token in node_classes(element)]
        if any(re.search(r"(^|[-_])(logo|wordmark|brand)([-_]|$)", token) for token in classes):
            text = element_visible_text(element)
            if text:
                own_names.append(cat.normalize(text))
    own_names = [name for name in own_names if name]
    rebuttals = []
    for element, text, line, col in iter_visible_segments(doc, sf.ext):
        lowered = text.lower()
        snippet = _truncate(" ".join(text.split()), 120)
        tells = []
        if "\u2014" in text or "\u2013" in text:
            tells.append("em/en dash")
        for label, pattern in COPY_TELL_PATTERNS:
            if re.search(pattern, text, re.I) and not _own_name_match(label, own_names):
                tells.append(label)
        if tells:
            ctx.add("floor-copy-tells", sf.display, line, col,
                    "tells: %s | %s" % (", ".join(tells), snippet))
        for match in REBUTTAL_RE.finditer(text):
            rebuttals.append((match.group(0), line, col))
        for pattern in METRIC_PATTERNS:
            match = re.search(pattern, text, re.I)
            if match:
                ctx.add("reflex-unverified-metric", sf.display, line, col,
                        "claim: %s | %s" % (match.group(0), snippet))
                break
        if "all rights reserved" in lowered:
            ctx.add("reflex-stock-footer", sf.display, line, col, snippet)
        dot_count = text.count("·")
        word_frag = re.search(r"\b[A-Z][A-Z0-9]{1,}\s+-\s+[A-Za-z0-9]", text)
        if dot_count >= 2 or word_frag:
            detail = snippet
            if dot_count >= 2:
                detail = "two or more middle dots: " + detail
            else:
                detail = "WORD - fragment: " + detail
            ctx.add("floor-template-punctuation", sf.display, line, col, detail)
    if len(rebuttals) >= 3:
        _, line, col = rebuttals[0]
        ctx.add("floor-copy-tells", sf.display, line, col,
                "rebuttal cadence (%s) repeated %d times" % (_truncate(rebuttals[0][0], 60), len(rebuttals)))


def _is_italic_node(node) -> bool:
    if node.tag in ("em", "i"):
        return True
    for token in node_classes(node):
        if token.lower() in ("italic", "font-italic", "is-italic"):
            return True
    style = (node.attrs.get("style") or "").lower().replace(" ", "")
    return "font-style:italic" in style


def _check_headings(ctx: AuditContext, sf: ScannedFile, doc: MarkupDoc):
    for heading in doc.elements:
        if heading.tag not in ("h1", "h2", "h3", "h4", "h5", "h6"):
            continue
        heading_italic = _is_italic_node(heading)
        total_text = element_visible_text(heading)
        if not total_text:
            continue
        italic_text = []
        roman_text = []
        for owner, text, _, _ in _visible_segments_in(heading):
            is_italic = heading_italic
            if not is_italic:
                current = owner
                while current is not None and current is not heading:
                    if _is_italic_node(current):
                        is_italic = True
                        break
                    current = current.parent
            if is_italic:
                italic_text.append(text)
            else:
                roman_text.append(text)
        joined_italic = "".join(italic_text).strip()
        joined_roman = "".join(roman_text).strip()
        if joined_italic and joined_roman:
            ctx.add("floor-italic-heading", sf.display, heading.line, heading.col,
                    "partial italic heading: %s" % _truncate(total_text, 100))
        accent_hit = None
        for desc in descendants(heading):
            if desc.tag in SKIP_TEXT_TAGS:
                continue
            classes = [c.lower() for c in node_classes(desc)]
            style = (desc.attrs.get("style") or "").lower()
            accent = desc.tag == "mark" or desc.tag in ("strong", "b", "em", "i")
            accent = accent or any(re.search(r"(accent|highlight|underline|gradient-text|text-accent|text-primary|emphasis)", c) for c in classes)
            accent = accent or bool(re.search(r"(color|background|text-decoration|font-weight|font-style)", style))
            if accent:
                part = element_visible_text(desc)
                if part.strip() and part.strip().replace(" ", "") != total_text.replace(" ", ""):
                    accent_hit = desc
                    break
        if accent_hit is not None:
            ctx.add("reflex-accented-heading", sf.display, heading.line, heading.col,
                    "accented fragment in heading: %s" % _truncate(total_text, 100))


def _check_actions_and_dots(ctx: AuditContext, sf: ScannedFile, doc: MarkupDoc):
    dot_tokens = {"status-dot", "live-dot", "pulse-dot", "eyebrow-dot", "status-indicator"}
    for element in doc.elements:
        classes = [c.lower() for c in node_classes(element)]
        tag = element.tag
        # arrow glued to link/button text
        is_action = tag in ("a", "button", "summary") or any(re.search(r"(^|[-_])(btn|button|cta|link)([-_]|$)", c) for c in classes)
        if is_action:
            text = element_visible_text(element)
            if ARROW_RE.search(text):
                ctx.add("floor-template-punctuation", sf.display, element.line, element.col,
                        "arrow glued to action text: %s" % _truncate(text, 100))
        # decorative status dot before a label
        if any(c in dot_tokens for c in classes):
            text = element_visible_text(element)
            live = (element.attrs.get("role", "").lower() in ("status", "alert")) or bool(element.attrs.get("aria-live"))
            for anc in ancestors(element):
                if anc.attrs.get("role", "").lower() in ("status", "alert") or anc.attrs.get("aria-live"):
                    live = True
                    break
            if not text.strip() and not element.children and not live:
                ctx.add("floor-template-punctuation", sf.display, element.line, element.col,
                        "decorative status dot: %s" % _truncate(" ".join(classes), 80))


def _mask_code_noise(text: str) -> str:
    out = list(text)
    index = 0
    length = len(text)
    quote = None
    while index < length:
        char = text[index]
        if quote:
            if char == "\\":
                out[index] = " "
                if index + 1 < length:
                    out[index + 1] = " "
                index += 2
                continue
            if char == quote:
                quote = None
                out[index] = " "
                index += 1
                continue
            if out[index] not in "\r\n":
                out[index] = " "
            index += 1
            continue
        if char in ('"', "'", chr(96)):
            quote = char
            out[index] = " "
            index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "/":
            end = text.find("\n", index)
            if end == -1:
                end = length
            for cursor in range(index, end):
                out[cursor] = " "
            index = end
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "*":
            end = text.find("*/", index + 2)
            end = length if end == -1 else end + 2
            for cursor in range(index, end):
                if out[cursor] not in "\r\n":
                    out[cursor] = " "
            index = end
            continue
        if text.startswith("<!--", index):
            end = text.find("-->", index + 4)
            end = length if end == -1 else end + 3
            for cursor in range(index, end):
                if out[cursor] not in "\r\n":
                    out[cursor] = " "
            index = end
            continue
        index += 1
    return "".join(out)


def _mask_js_comments(text: str) -> str:
    out = list(text)
    index = 0
    length = len(text)
    quote = None
    while index < length:
        char = text[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
            index += 1
            continue
        if char in ('"', "'", chr(96)):
            quote = char
            index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "/":
            end = text.find("\n", index)
            if end == -1:
                end = length
            for cursor in range(index, end):
                out[cursor] = " "
            index = end
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "*":
            end = text.find("*/", index + 2)
            end = length if end == -1 else end + 2
            for cursor in range(index, end):
                if out[cursor] not in "\r\n":
                    out[cursor] = " "
            index = end
            continue
        index += 1
    return "".join(out)


NETWORK_RE = re.compile(r"\bfetch\s*\(|\baxios\b|\bXMLHttpRequest\b|\bsendBeacon\b")
SETTER_CALL_RE = re.compile(r"(setSent|setSubmitted|setSubscribed|setSuccess|showSuccess|showToast)\s*\(")


def _code_has_network(code: str) -> bool:
    return bool(NETWORK_RE.search(code or ""))


def _inline_handler_code(element) -> str:
    parts = []
    for key, value in element.attrs.items():
        if key.startswith("on") and value:
            parts.append(_mask_code_noise(value))
    return "\n".join(parts)


def _inline_handler_text(element) -> str:
    parts = []
    for key, value in element.attrs.items():
        if key.startswith("on") and value:
            parts.append(_mask_js_comments(value))
    return "\n".join(parts)


def _handler_names(element) -> list:
    ignored = {"function", "return", "event", "true", "false", "preventDefault", "stopPropagation", "this"}
    names = []
    for key, value in element.attrs.items():
        if key.startswith("on") and value:
            for name in re.findall(r"[A-Za-z_$][\w$]*", value):
                if name not in ignored and name not in names:
                    names.append(name)
    return names


def _skip_js_ws(code: str, index: int) -> int:
    while index < len(code) and code[index] in " \t\r\n":
        index += 1
    return index


def _js_arrow_expression_body(code: str, arrow_index: int) -> str:
    index = _skip_js_ws(code, arrow_index + 2)
    if index < len(code) and code[index] == "{":
        end = _find_matching(code, index, len(code), "{", "}")
        return code[index + 1:end]
    start = index
    depth = 0
    quote = None
    while index < len(code):
        char = code[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
        elif char in ('"', "'", chr(96)):
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and char in ";\n":
            break
        index += 1
    return code[start:index]


def _js_value_body(code: str, index: int) -> str:
    index = _skip_js_ws(code, index)
    if code[index:index + 5] == "async" and (index + 5 >= len(code) or not (code[index + 5].isalnum() or code[index + 5] in "_$")):
        index = _skip_js_ws(code, index + 5)
    if code[index:index + 8] == "function":
        paren = code.find("(", index)
        if paren == -1:
            return ""
        close_paren = _find_matching(code, paren, len(code), "(", ")")
        brace = _skip_js_ws(code, close_paren + 1)
        if brace >= len(code) or code[brace] != "{":
            return ""
        close_brace = _find_matching(code, brace, len(code), "{", "}")
        return code[brace + 1:close_brace]
    if index < len(code) and code[index] == "(":
        close_paren = _find_matching(code, index, len(code), "(", ")")
        arrow = _skip_js_ws(code, close_paren + 1)
        if code[arrow:arrow + 2] == "=>":
            return _js_arrow_expression_body(code, arrow)
        return ""
    match = re.match(r"[A-Za-z_$][\w$]*", code[index:])
    if match:
        after = _skip_js_ws(code, index + match.end())
        if code[after:after + 2] == "=>":
            return _js_arrow_expression_body(code, after)
    return ""


def _handler_has_network(name: str, code: str) -> bool:
    for match in re.finditer(r"\bfunction\s+" + re.escape(name) + r"\s*\(", code, re.I):
        body = _js_value_body(code, match.start())
        if _code_has_network(body):
            return True
    for pattern in (
        r"\b(?:const|let|var)\s+" + re.escape(name) + r"\s*=",
        r"(?<![\w$])" + re.escape(name) + r"\s*=(?![=>])",
    ):
        for match in re.finditer(pattern, code, re.I):
            body = _js_value_body(code, match.end())
            if _code_has_network(body):
                return True
    return False


def _listener_target_id(prefix: str):
    patterns = (
        r"getElementById\(\s*['\"]([^'\"]+)['\"]",
        r"querySelector(?:All)?\(\s*['\"][^'\"]*#([A-Za-z_][\w-]*)",
        r"#([A-Za-z_][\w-]*)",
    )
    for pattern in patterns:
        matches = list(re.finditer(pattern, prefix, re.I))
        if matches:
            return matches[-1].group(1)
    return None


def _check_fake_send(ctx: AuditContext, sf: ScannedFile, doc: MarkupDoc):
    forms = [element for element in doc.elements if element.tag == "form"]
    if not forms:
        return
    script_blocks = re.findall(r"<script\b[^>]*>(.*?)</script>", sf.text, re.I | re.S)
    script_code = "\n".join(_mask_code_noise(block) for block in script_blocks)
    no_comments_script = "\n".join(_mask_js_comments(block) for block in script_blocks)
    non_html = sf.ext not in (".html", ".htm")
    whole_code = _mask_code_noise(sf.text) if non_html else ""
    whole_no_comments = _mask_js_comments(sf.text) if non_html else ""
    definition_code = "\n".join([script_code, whole_code])
    listener_source = "\n".join([no_comments_script, whole_no_comments])

    inline_code = []
    inline_text = []
    for element in doc.elements:
        inline_code.append(_inline_handler_code(element))
        inline_text.append(_inline_handler_text(element))
    inline_code_joined = "\n".join(inline_code)
    inline_text_joined = "\n".join(inline_text)

    def _listener_callback_wired(code: str, start_index: int) -> bool:
        body = _js_value_body(code, start_index)
        if body and _code_has_network(_mask_code_noise(body)):
            return True
        ident_match = re.match(r"\s*([A-Za-z_$][\w$]*)", code[start_index:])
        if ident_match:
            return _handler_has_network(ident_match.group(1), definition_code)
        return False

    submit_listeners = []
    for match in re.finditer(r"addEventListener\s*\(\s*['\"]submit['\"]\s*,\s*", listener_source, re.I):
        prefix = listener_source[max(0, match.start() - 240):match.start()]
        if _listener_callback_wired(listener_source, match.end()):
            submit_listeners.append(_listener_target_id(prefix))
    for match in re.finditer(r"\.onsubmit\s*=\s*", listener_source, re.I):
        prefix = listener_source[max(0, match.start() - 240):match.start()]
        if _listener_callback_wired(listener_source, match.end()):
            submit_listeners.append(_listener_target_id(prefix))

    def _form_network_wired(form):
        if _code_has_network(_inline_handler_code(form)):
            return True
        nodes = list(descendants(form))
        if (form.attrs.get("data-endpoint") or "").strip():
            return True
        for node in nodes:
            if (node.attrs.get("data-endpoint") or "").strip():
                return True
            if _code_has_network(_inline_handler_code(node)):
                return True
        for node in [form] + nodes:
            for name in _handler_names(node):
                if _handler_has_network(name, definition_code):
                    return True
        form_id = (form.attrs.get("id") or "").strip()
        for target_id in submit_listeners:
            if target_id is None:
                if len(forms) == 1:
                    return True
            elif form_id and form_id == target_id:
                return True
        return False

    success_nodes = []
    for element, text, line, col in iter_visible_segments(doc, sf.ext):
        statusish = False
        current = element
        while current is not None and current.tag != "#document":
            classes = " ".join(node_classes(current)).lower()
            role = (current.attrs.get("role") or "").lower()
            if role in ("status", "alert") or STATUS_CONTAINER_RE.search(classes):
                statusish = True
                break
            current = current.parent
        stripped = text.strip()
        if element.tag in ("button", "a", "input", "select", "textarea", "label") and not statusish:
            continue
        if (statusish and SUCCESS_RE.search(text)) or SUCCESS_ONLY_RE.match(stripped):
            success_nodes.append((text, line, col))
    success_text = "\n".join([no_comments_script, inline_text_joined, whole_no_comments])
    setter_code = "\n".join([script_code, whole_code, inline_code_joined])
    script_success = bool(SETTER_CALL_RE.search(setter_code)) and bool(SUCCESS_RE.search(success_text))

    for form in forms:
        action = (form.attrs.get("action") or "").strip()
        wired_action = bool(action) and not action.lower().startswith("javascript:") and action != "#"
        if wired_action:
            continue
        if _form_network_wired(form):
            continue
        if success_nodes:
            text, line, col = success_nodes[0]
            ctx.add("floor-fake-send", sf.display, form.line, form.col,
                    "form has no action/fetch but prints success: %s" % _truncate(text, 100))
        elif script_success:
            ctx.add("floor-fake-send", sf.display, form.line, form.col,
                    "form has no action/fetch but script sets a success state")


def _check_three_icon_cards(ctx: AuditContext, sf: ScannedFile, doc: MarkupDoc):
    for node in doc.elements:
        children = [child for child in node.children if child.tag != "#document"]
        if len(children) != 3:
            continue
        classes = [c.lower() for c in node_classes(node)]
        side_by_side = any(re.search(r"(grid|cards|features|benefits|steps|tiers|columns|row)", c) for c in classes)
        if not side_by_side:
            continue
        ok = True
        for child in children:
            cardish = is_card_node(child) or child.tag in ("article", "li")
            if not cardish:
                ok = False
                break
            descs = list(descendants(child))
            has_heading = any(desc.tag in ("h2", "h3", "h4", "h5") for desc in descs)
            has_icon = any(desc.tag in ("svg", "img", "canvas") for desc in descs) or any(
                re.search(r"(^|[-_])(icon|glyph|pictogram)([-_]|$)", c.lower()) for desc in descs for c in node_classes(desc)
            )
            child_text = element_visible_text(child)
            if EMOJI_RE.search(child_text):
                has_icon = True
            if not (has_heading and has_icon):
                ok = False
                break
        if ok:
            ctx.add("reflex-three-icon-cards", sf.display, node.line, node.col,
                    "three icon-above-heading cards under %s" % _truncate(" ".join(classes), 80))


def _raw_text(node) -> str:
    return " ".join(" ".join(t for t, _, _ in node.text_segments).split())


def _aria_hidden_true(element, ext: str) -> bool:
    raw = element.attrs.get("aria-hidden")
    if raw is None:
        for key in (":aria-hidden", "v-bind:aria-hidden"):
            if key in element.attrs:
                raw = element.attrs[key]
                break
    if raw is None:
        return False
    normalized = re.sub(r"[\s{}\"']", "", raw).lower()
    if normalized == "true":
        return True
    if raw.strip() == "" and ext in (".jsx", ".tsx", ".vue", ".svelte", ".astro"):
        return True
    return False


def check_markup_rules(ctx: AuditContext):
    for sf in ctx.files:
        doc = sf.markup
        if doc is None:
            continue
        emoji_flagged = set()
        sticky_count = 0
        for element in doc.elements:
            tag = element.tag
            classes = node_classes(element)
            lower_classes = [c.lower() for c in classes]
            class_join = " ".join(classes)
            # Tailwind purple / cyan-on-dark gradient
            gradient_util = any(c.startswith(("bg-gradient", "bg-linear", "bg-radial", "bg-conic")) for c in lower_classes)
            purple_stop = any(re.match(r"^(?:from|via|to)-(?:purple|violet|indigo|fuchsia|pink)-", c) for c in lower_classes)
            cyan_stop = any(re.match(r"^(?:from|via|to)-(?:cyan|sky)-", c) for c in lower_classes)
            dark_stop = any(re.match(r"^(?:from|via|to)-(?:slate|gray|zinc|neutral|stone|black)(?:-\d{2,3})?$", c) for c in lower_classes) or any(
                c in ("bg-black", "bg-slate-900", "bg-gray-900", "bg-zinc-900", "bg-neutral-900", "bg-stone-900") for c in lower_classes
            )
            purple_tw = gradient_util and (purple_stop or (cyan_stop and dark_stop))
            if purple_tw:
                ctx.add("floor-purple-gradient", sf.display, element.line, element.col,
                        "Tailwind gradient classes: %s" % _truncate(class_join, 120))
            clip_text = any(c == "bg-clip-text" or c.startswith("bg-clip-text") for c in lower_classes)
            if clip_text and gradient_util and not purple_tw:
                ctx.add("reflex-gradient-text", sf.display, element.line, element.col,
                        "Tailwind gradient text: %s" % _truncate(class_join, 120))
            if any(c == "transition-all" or c.startswith("transition-all") for c in lower_classes):
                ctx.add("floor-transition-all", sf.display, element.line, element.col,
                        "Tailwind transition-all on <%s>" % tag)
            if any(c in ("w-screen", "min-w-screen") for c in lower_classes):
                ctx.add("floor-overflow-x-100vw", sf.display, element.line, element.col,
                        "Tailwind w-screen on <%s>" % tag)
            for token in lower_classes:
                if re.search(r"(?:^|:)(?:bg|text|border|from|via|to|ring|outline|fill|stroke|decoration|accent|shadow|divide)-(?:indigo|violet|slate)-\d{2,3}(?:/\d+)?$", token):
                    ctx.add("reflex-tailwind-swatch", sf.display, element.line, element.col,
                            "Tailwind stock swatch class: %s" % token)
                    break
            small_text = any(c in ("text-xs", "text-sm") or re.fullmatch(r"text-\[(?:[0-9]|1[0-5])px\]", c) for c in lower_classes)
            if small_text and any(c in ("uppercase", "small-caps") for c in lower_classes):
                ctx.add("floor-tracked-caps-label", sf.display, element.line, element.col,
                        "Tailwind uppercase small text: %s" % _truncate(class_join, 100))
            elif small_text and any(c in ("tracking-wider", "tracking-widest") for c in lower_classes):
                ctx.add("floor-tracked-caps-label", sf.display, element.line, element.col,
                        "Tailwind tracked small text: %s" % _truncate(class_join, 100))
            if any(re.search(r"^(?:hero-|bg-|gradient-)?(?:blob|orb|aurora|mesh|glow|halo|spotlight)(?:[-_][a-z0-9-]+)?$", c) for c in lower_classes):
                ctx.add("reflex-glow-blur", sf.display, element.line, element.col,
                        "glow/blob class: %s" % _truncate(class_join, 100))
            if "sticky" in lower_classes and any(c in ("top-0", "inset-0", "top-[0]", "top-[0px]") for c in lower_classes):
                sticky_count += 1
                if sticky_count == 2:
                    ctx.add("floor-two-sticky", sf.display, element.line, element.col,
                            "second sticky top-0 utility: %s" % _truncate(class_join, 100))
            # floor-emoji-icon
            emoji_text = None
            if tag in ("button", "a", "summary", "label") or any(re.search(r"(^|[-_])(icon|logo|badge|eyebrow)([-_]|$)", c) for c in lower_classes):
                text = element_visible_text(element)
                if EMOJI_RE.search(text):
                    emoji_text = text
            elif tag in ("span", "div", "i", "b", "strong") and not element.children:
                own = _raw_text(element)
                if own and len(own) <= 6 and EMOJI_RE.search(own) and not re.search(r"[A-Za-z0-9\u4e00-\u9fff]", own):
                    emoji_text = own
            if emoji_text and not has_ancestor_tag(element, {"code", "pre"}):
                if not any(anc.order in emoji_flagged for anc in ancestors(element)):
                    emoji_flagged.add(element.order)
                    ctx.add("floor-emoji-icon", sf.display, element.line, element.col,
                            "emoji as icon: %s" % _truncate(emoji_text.strip(), 80))
            # floor-card-in-card
            if is_card_node(element) and any(is_card_node(anc) for anc in ancestors(element) if anc.tag != "#document"):
                ctx.add("floor-card-in-card", sf.display, element.line, element.col,
                        "nested card: %s" % _truncate(class_join, 100))
            # floor-decorative-unlabeled
            if tag in ("svg", "canvas") and not has_ancestor_tag(element, {"code", "pre"}):
                aria_hidden = _aria_hidden_true(element, sf.ext)
                label = (element.attrs.get("aria-label") or "").strip() or (element.attrs.get("aria-labelledby") or "").strip()
                has_title = any(desc.tag == "title" and _raw_text(desc).strip() for desc in descendants(element))
                canvas_fallback = tag == "canvas" and bool(element_visible_text(element).strip())
                if not (aria_hidden or label or has_title or canvas_fallback):
                    ctx.add("floor-decorative-unlabeled", sf.display, element.line, element.col,
                            "<%s> has no aria-hidden=\"true\" and no label" % tag)
        _check_copy_segments(ctx, sf, doc)
        _check_headings(ctx, sf, doc)
        _check_actions_and_dots(ctx, sf, doc)
        _check_fake_send(ctx, sf, doc)
        _check_three_icon_cards(ctx, sf, doc)


def _split_css_tokens(value: str):
    tokens = []
    buf = []
    depth = 0
    quote = None
    for char in value:
        if quote:
            buf.append(char)
            if char == quote:
                quote = None
            continue
        if char in ('"', "'"):
            quote = char
            buf.append(char)
            continue
        if char in "([":
            depth += 1
            buf.append(char)
            continue
        if char in ")]":
            depth = max(0, depth - 1)
            buf.append(char)
            continue
        if depth == 0 and char.isspace():
            if buf:
                tokens.append("".join(buf))
                buf = []
            continue
        buf.append(char)
    if buf:
        tokens.append("".join(buf))
    return tokens


_OUTLINE_VISIBLE_STYLES = ("solid", "dashed", "dotted", "double", "groove", "ridge", "inset", "outset", "auto")


def _outline_state_from_decls(decls, vars_map=None):
    style = "none"
    width_px = None
    color_zero = False
    invalid = False
    saw = False
    for decl in decls:
        prop = decl.prop
        if prop not in ("outline", "outline-style", "outline-width", "outline-color"):
            continue
        value = expand_vars(decl.value.strip().lower(), vars_map or {}, depth=2).strip().lower()
        if prop == "outline-style":
            saw = True
            if "var(" in value:
                invalid = True
                style = "none"
            else:
                style = value if value in _OUTLINE_VISIBLE_STYLES else "none"
            continue
        if prop == "outline-width":
            saw = True
            if value in ("thin", "medium", "thick"):
                width_px = 3.0
            else:
                parsed = parse_length_px(value)
                if parsed is not None:
                    width_px = parsed
                elif re.fullmatch(r"[+-]?(?:0+(?:\.0+)?|\.0+)", value):
                    width_px = 0.0
                elif "var(" in value:
                    invalid = True
            continue
        if prop == "outline-color":
            saw = True
            if "var(" in value:
                invalid = True
            else:
                invalid = False
                color_zero = bool(value == "transparent" or _alpha_zero_color(value))
            continue
        saw = True
        if not value or value in ("initial", "inherit", "unset", "revert"):
            style = "none"
            width_px = None
            color_zero = False
            invalid = False
            continue
        tokens = _split_css_tokens(value)
        if any(token in ("none", "hidden") for token in tokens):
            style = "none"
            width_px = 0.0
            color_zero = False
            invalid = False
            continue
        style = "none"
        width_px = None
        color_zero = False
        invalid = False
        for token in tokens:
            if token in _OUTLINE_VISIBLE_STYLES:
                style = token
            elif token in ("thin", "medium", "thick"):
                width_px = 3.0
            elif token == "0" or re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|pt|pc|in|cm|mm)", token):
                if re.fullmatch(r"[+-]?(?:0+(?:\.0+)?|\.0+)", token):
                    width_px = 0.0
                else:
                    parsed = parse_length_px(token)
                    if parsed is not None:
                        width_px = parsed
            elif token.startswith("var("):
                invalid = True
            else:
                color_tokens = _color_tokens_in(token)
                if color_tokens:
                    color_zero = all(_alpha_zero_color(item) for item in color_tokens)
                elif token in CSS_NAMED_COLORS:
                    color_zero = token == "transparent"
    return saw, style, width_px, color_zero or invalid


def _outline_focus_state(rule, vars_map=None):
    return _outline_state_from_decls(rule.decls, vars_map)

def _motion_time_ms(value: str):
    times = []
    for match in re.finditer(r"(?<![\w-])([+-]?(?:\d+\.?\d*|\.\d+))(ms|s)\b", value, re.I):
        number = float(match.group(1))
        times.append(number if match.group(2).lower() == "ms" else number * 1000.0)
    return times


def _decl_disables_motion(decl) -> bool:
    prop = decl.prop.lower()
    value = decl.value.strip().lower()
    if prop in ("animation", "animation-name"):
        if value in ("none", "initial", "unset"):
            return True
        if prop == "animation-name":
            return False
        times = _motion_time_ms(value)
        return bool(times) and all(time <= 1.0 for time in times)
    if prop in ("animation-duration", "transition-duration"):
        times = _motion_time_ms(value)
        return bool(times) and all(time <= 1.0 for time in times)
    if prop == "animation-iteration-count":
        return False
    if prop == "animation-play-state":
        return value == "paused"
    if prop in ("transition", "transition-property"):
        if value in ("none", "initial", "unset"):
            return True
        times = _motion_time_ms(value)
        return bool(times) and all(time <= 1.0 for time in times)
    if prop in ("transform", "translate", "scale", "rotate"):
        compact = re.sub(r"\s+", "", value)
        if compact in ("none", "0", "0deg", "1", "scale(1)", "translate(0)", "translate(0px)", "translate3d(0,0,0)", "rotate(0)", "rotate(0deg)"):
            return True
        return bool(re.fullmatch(r"(?:translate[xyz3d]*|rotate[xyz]?|scale[xyz]?)\((?:0|0px|0deg|1|0\.0+|1\.0+)(?:,(?:0|0px|0deg))*\)", compact))
    return False


def _decl_is_motion(decl) -> bool:
    prop = decl.prop.lower()
    value = decl.value.strip().lower()
    if prop in ("animation", "animation-name"):
        return value not in ("none", "initial", "unset")
    if prop in ("transition", "transition-property"):
        return any(part in ("transform", "translate", "rotate", "scale") for part in _transition_props(decl.value))
    return False


def _motion_family_of_prop(prop: str) -> str:
    prop = prop.lower()
    if prop.startswith("animation"):
        return "animation"
    if prop.startswith("transition"):
        return "transition"
    if prop in ("transform", "translate", "scale", "rotate"):
        return "transform"
    return ""


def _decl_motion_families(decl) -> set:
    fam = _motion_family_of_prop(decl.prop)
    if not fam:
        return set()
    if fam == "transition":
        return {"transition", "transform"}
    return {fam}


def _reduced_motion_rules(docs):
    rules = []
    for index, doc in enumerate(docs):
        for rule in doc.rules:
            if not any(_is_reduced_motion_at_rule(at_rule) for at_rule in rule.at_stack):
                continue
            any_families = set()
            important_families = set()
            for decl in rule.decls:
                if _decl_disables_motion(decl):
                    fam = _motion_family_of_prop(decl.prop)
                    if fam:
                        any_families.add(fam)
                        if getattr(decl, "important", False):
                            important_families.add(fam)
            if any_families:
                rules.append((index, rule, any_families, important_families))
    return rules


def _selector_bases(selector: str):
    bases = set()
    for part in _split_selector_list(selector):
        cleaned = re.sub(r"\s+", " ", part).strip().lower()
        if cleaned:
            bases.add(cleaned)
    return bases


def _selector_motion_match(reduced_selector: str, motion_selector: str):
    reduced_bases = _selector_bases(reduced_selector)
    motion_bases = _selector_bases(motion_selector)
    if not motion_bases:
        return None
    matches = []
    for part in motion_bases:
        motion_spec = _selector_specificity(part)
        found = None
        if part in reduced_bases:
            found = (motion_spec, motion_spec, "exact")
        elif "::" in part:
            pseudo = part[part.index("::"):]
            if any(r.endswith(pseudo) and r[:-len(pseudo)].strip() == "*" for r in reduced_bases):
                found = (motion_spec, _selector_specificity("*" + pseudo), "universal")
        elif "*" in reduced_bases:
            found = (motion_spec, (0, 0, 0), "universal")
        if found is None:
            return None
        matches.append(found)
    return matches


def _reduce_rules_cover_decl(reduced_rules, doc_index, motion_rule, motion_decl) -> bool:
    needed = _decl_motion_families(motion_decl)
    if not needed:
        return True
    motion_pos = (doc_index, motion_rule.offset)
    motion_imp = 1 if getattr(motion_decl, "important", False) else 0
    for r_doc, reduced, any_families, important_families in reduced_rules:
        if not (any_families & needed):
            continue
        matches = _selector_motion_match(reduced.selector, motion_rule.selector)
        if not matches:
            continue
        for r_decl in reduced.decls:
            if not _decl_disables_motion(r_decl):
                continue
            fam = _motion_family_of_prop(r_decl.prop)
            r_families = {fam} if fam else set()
            if not (r_families & needed):
                continue
            r_imp = 1 if getattr(r_decl, "important", False) else 0
            covered_all = True
            for motion_spec, reduced_spec, mode in matches:
                if r_imp > motion_imp:
                    continue
                if r_imp < motion_imp:
                    covered_all = False
                    break
                if reduced_spec > motion_spec:
                    continue
                if reduced_spec == motion_spec and (r_doc, reduced.offset) > motion_pos:
                    continue
                covered_all = False
                break
            if covered_all:
                return True
    return False

def _selector_specificity(part: str):
    low = (part or "").strip().lower()
    extra = [0, 0, 0]

    def _replace_func(match):
        name = match.group(1)
        inner = match.group(2)
        if name == "where":
            return " "
        if name in ("is", "not", "has"):
            best = (0, 0, 0)
            for arg in _split_top_level(inner, ","):
                spec = _selector_specificity(arg.strip())
                if spec > best:
                    best = spec
            extra[0] += best[0]
            extra[1] += best[1]
            extra[2] += best[2]
            return " "
        return match.group(0)

    cleaned = low
    pattern = r":(where|is|not|has)\(([^()]*(?:\([^()]*\)[^()]*)*)\)"
    for _ in range(4):
        updated = re.sub(pattern, _replace_func, cleaned)
        if updated == cleaned:
            break
        cleaned = updated
    ids = len(re.findall(r"#[a-z_][\w-]*", cleaned))
    pseudo_els = len(re.findall(r"::[a-z-]+", cleaned))
    no_pseudo_el = re.sub(r"::[a-z-]+(?:\([^)]*\))?", " ", cleaned)
    no_func = re.sub(r":[a-z-]+\([^)]*\)", ":pseudo", no_pseudo_el)
    pseudos = len(re.findall(r"(?<!:):[a-z-]+", no_func))
    classes = len(re.findall(r"\.[a-z_][\w-]*", no_func))
    attrs = len(re.findall(r"\[[^\]]*\]", no_func))
    stripped = re.sub(r"\[[^\]]*\]", " ", no_func)
    stripped = re.sub(r"#[a-z_][\w-]*|\.[a-z_][\w-]*|:[a-z-]+", " ", stripped)
    types = len(re.findall(r"[a-z][\w-]*", stripped))
    return (ids + extra[0], classes + attrs + pseudos + extra[1], types + pseudo_els + extra[2])


def _selector_list_specificity(selector: str):
    best = (0, 0, 0)
    for part in _split_selector_list(selector):
        spec = _selector_specificity(part)
        if spec > best:
            best = spec
    return best


def _strip_pseudo_calls(text: str, names):
    calls = []
    out = []
    index = 0
    length = len(text)
    pattern = re.compile(r":(%s)\(" % "|".join(names), re.I)
    while index < length:
        match = pattern.match(text, index)
        if match:
            open_idx = match.end() - 1
            close_idx = _find_paren_end(text, open_idx)
            if close_idx < len(text):
                calls.append((match.group(1).lower(), text[open_idx + 1:close_idx]))
                index = close_idx + 1
                continue
        out.append(text[index])
        index += 1
    return "".join(out), calls


def _selector_part_is_focus_visible(part: str, element=None) -> bool:
    part = (part or "").strip()
    if not part:
        return False
    stripped, _not_calls = _strip_pseudo_calls(part, ("not",))
    core, func_calls = _strip_pseudo_calls(stripped, ("is", "where"))
    if re.search(r":focus-visible\b", core, flags=re.I):
        return True
    for _name, inner in func_calls:
        for branch in _split_selector_list(inner):
            branch = branch.strip()
            if not branch:
                continue
            if element is not None and not _selector_matches_element(branch, element):
                continue
            if _selector_part_is_focus_visible(branch, element):
                return True
    return False


def _selector_has_focus_visible(selector: str) -> bool:
    for part in _split_selector_list(selector):
        if _selector_part_is_focus_visible(part, None):
            return True
    return False


def _matched_selector_info(selector: str, element):
    results = []
    for part in _split_selector_list(selector):
        part = part.strip()
        if not part:
            continue
        if not _selector_matches_element(part, element):
            continue
        is_focus = _selector_part_is_focus_visible(part, element)
        results.append((_selector_specificity(part), is_focus))
    return results


def _matched_selector_specificity(selector: str, element):
    best = None
    for part in _split_selector_list(selector):
        part = part.strip()
        if not part:
            continue
        if not _selector_matches_element(part, element):
            continue
        spec = _selector_specificity(part)
        if best is None or spec > best:
            best = spec
    return best

def _rule_is_plain_screen(rule) -> bool:
    for at_rule in rule.at_stack:
        low = at_rule.strip().lower()
        if low.startswith("@media"):
            query = low[len("@media"):].strip()
            if not query:
                continue
            parts = [part.strip() for part in query.split(",") if part.strip()]
            if parts and all(re.fullmatch(r"(?:only\s+)?(?:screen|all)", part) for part in parts):
                continue
            return False
        if low.startswith(("@supports", "@container", "@starting-style", "@scope", "@document")):
            return False
    return True


def _rule_counts_as_focus_coverage(rule) -> bool:
    for at_rule in rule.at_stack:
        low = at_rule.strip().lower()
        if low.startswith("@media"):
            query = low[len("@media"):].strip()
            if not query:
                continue
            parts = [part.strip() for part in query.split(",") if part.strip()]
            if parts and all(re.fullmatch(r"(?:only\s+)?(?:screen|all)", part) for part in parts):
                continue
            return False
        if low.startswith(("@supports", "@container", "@starting-style", "@scope", "@document")):
            return False
    return True


def _rule_has_visible_focus(rule, vars_map=None) -> bool:
    saw, style, width_px, color_zero = _outline_focus_state(rule, vars_map)
    if saw and style in _OUTLINE_VISIBLE_STYLES and width_px != 0 and not color_zero:
        return True
    shadow_value = None
    for decl in rule.decls:
        if decl.prop == "box-shadow":
            shadow_value = expand_vars(decl.value.strip().lower(), vars_map or {}, depth=2).strip().lower()
    if shadow_value and _box_shadow_visible(shadow_value):
        return True
    return False


def _outline_removal(decl) -> bool:
    prop = decl.prop
    value = decl.value.strip().lower()
    if prop == "outline":
        return bool(re.match(r"^(?:none|0(?:px|rem|em)?)(?:\s|$)", value))
    if prop == "outline-width":
        if value in ("0", "none"):
            return True
        px = parse_length_px(value)
        return px is not None and px == 0
    if prop == "outline-style":
        return value == "none"
    return False


def _selector_is_html(part: str) -> bool:
    part = part.strip().lower()
    if part in ("html", ":root"):
        return True
    return bool(re.fullmatch(r"html(?:\.[\w-]+|\[[^\]]+\])*", part))


def _selector_is_body(part: str) -> bool:
    part = part.strip().lower()
    if part == "body":
        return True
    return bool(re.fullmatch(r"body(?:\.[\w-]+|\[[^\]]+\])*", part))


def _decl_sets_overflow_x_clip(decl) -> bool:
    ok_values = ("hidden", "clip")
    if decl.prop == "overflow-x":
        return decl.value.strip().lower().split()[0] in ok_values if decl.value.strip() else False
    if decl.prop == "overflow":
        parts = decl.value.strip().lower().split()
        if len(parts) == 1:
            return parts[0] in ok_values
        if len(parts) == 2:
            return parts[0] in ok_values
    return False


def _reveal_scoped_by_js(selector: str) -> bool:
    clean = re.sub(r":not\([^)]*\)", "", selector or "", flags=re.I)
    clean = re.sub(r"\[data-js\s*=\s*[\"']?(?:false|0)[\"']?\s*\]", "", clean, flags=re.I)
    if re.search(r"\.js(?=[\s>+~,:.#\[]|$)", clean, re.I):
        return True
    for match in re.finditer(r"\[data-js(?:\s*=\s*([^\]]+))?\]", clean, re.I):
        value = (match.group(1) or "").strip().strip("\"'").lower()
        if value not in ("false", "0"):
            return True
    return False


def _overflow_utility_kind(utility: str):
    low = utility.strip().lower().lstrip("!")
    if low in ("overflow-x-clip", "overflow-x-hidden", "overflow-clip", "overflow-hidden"):
        return "safe"
    if low in ("overflow-x-visible", "overflow-x-auto", "overflow-x-scroll", "overflow-visible", "overflow-auto", "overflow-scroll"):
        return "unsafe"
    match = re.fullmatch(r"overflow(?:-x)?-\[([^\]]+)\]", low)
    if match:
        value = match.group(1).strip().lower()
        if value in ("clip", "hidden"):
            return "safe"
        if value in ("visible", "auto", "scroll"):
            return "unsafe"
    return None


def _element_overflow_x_clip(element) -> bool:
    base_safe = False
    conflict = False
    for token in node_classes(element):
        parts = token.lower().split(":")
        utility = parts[-1]
        variant = ":".join(parts[:-1])
        kind = _overflow_utility_kind(utility)
        if kind is None:
            continue
        if variant:
            if kind == "unsafe":
                conflict = True
            continue
        if kind == "safe":
            base_safe = True
        else:
            conflict = True
    return base_safe and not conflict


def _first_family_name(value: str):
    stripped = value.strip()
    if stripped.lower().startswith("var("):
        return None
    first = stripped.split(",", 1)[0].strip().strip("\"'").strip().lower()
    return first or None


def _selector_is_display(selector: str) -> bool:
    value = (selector or "").lower()
    return bool(re.search(r"(^|[\s,.#>])h[1-6]([\s,.#:>{]|$)|hero|display|headline|heading|\btitle\b|\bhead\b", value))


def _css_has_stamp(raw: str) -> bool:
    lines = [line.strip() for line in raw.split("\n") if line.strip()]
    index = 0
    while index < len(lines) and re.match(r"^@charset\b", lines[index], re.I):
        index += 1
    return index < len(lines) and STAMP_LINE_RE.match(lines[index]) is not None


def _split_selector_list(selector: str):
    return _split_top_level(selector or "", ",")


_STATIC_PSEUDOS = {
    "focus", "focus-visible", "first-child", "last-child", "only-child", "root",
    "disabled", "enabled", "checked", "required", "optional", "link", "any-link", "empty",
}


def _pseudo_class_matches(name: str, element) -> bool:
    low = (name or "").lower()
    if low in ("focus", "focus-visible"):
        return True
    if low in ("first-child", "last-child", "only-child"):
        parent = element.parent
        if parent is None or not parent.children:
            return False
        if low == "first-child":
            return parent.children[0] is element
        if low == "last-child":
            return parent.children[-1] is element
        return len(parent.children) == 1
    if low == "root":
        return element.tag == "html"
    disabled = "disabled" in element.attrs or (element.attrs.get("aria-disabled", "").strip().lower() == "true")
    if low == "disabled":
        return disabled
    if low == "enabled":
        return not disabled
    if low == "checked":
        return "checked" in element.attrs or (element.attrs.get("aria-checked", "").strip().lower() == "true")
    required = "required" in element.attrs or (element.attrs.get("aria-required", "").strip().lower() == "true")
    if low == "required":
        return required
    if low == "optional":
        return not required
    if low in ("link", "any-link"):
        return element.tag in ("a", "area") and "href" in element.attrs
    if low == "empty":
        return not element.children and not any(text.strip() for text, _, _ in element.text_segments)
    return False


def _compound_matches(compound: str, element, classes=None) -> bool:
    if classes is None:
        classes = node_classes(element)
    compound = compound.strip()
    if not compound or compound == "*":
        return True
    wrap = re.fullmatch(r":(?:where|is)\((.*)\)", compound, re.I | re.S)
    if wrap:
        return any(_compound_matches(part, element, classes) for part in _split_selector_list(wrap.group(1)))
    for negated in re.findall(r":not\(([^)]*)\)", compound, flags=re.I):
        for inner in _split_selector_list(negated):
            inner = inner.strip()
            if not inner:
                continue
            if inner.startswith(":"):
                name_match = re.fullmatch(r":([a-zA-Z-]+)", inner)
                if name_match:
                    pseudo_name = name_match.group(1).lower()
                    if pseudo_name not in _STATIC_PSEUDOS:
                        return False
                    if _pseudo_class_matches(pseudo_name, element):
                        return False
                elif _compound_matches(inner, element, classes):
                    return False
            elif _compound_matches(inner, element, classes):
                return False
    compound = re.sub(r":not\([^)]*\)", "", compound, flags=re.I)
    for wrapped in list(re.finditer(r":(?:where|is)\(([^)]*)\)", compound, flags=re.I)):
        if not any(_compound_matches(part.strip(), element, classes) for part in _split_selector_list(wrapped.group(1))):
            return False
    compound = re.sub(r":(?:where|is)\([^)]*\)", "", compound, flags=re.I)
    tag_match = re.match(r"^([a-zA-Z][\w-]*)", compound)
    if tag_match and tag_match.group(1).lower() != element.tag.lower():
        return False
    cleaned = compound
    pseudo_source = re.sub(r"\[[^\]]*\]", "", cleaned)
    pseudo_names = re.findall(r"(?<!:):([a-zA-Z-]+)", pseudo_source)
    for pseudo_name in pseudo_names:
        if pseudo_name.lower() not in _STATIC_PSEUDOS or not _pseudo_class_matches(pseudo_name, element):
            return False
    held_attrs = []
    def _hold_attr(match):
        held_attrs.append(match.group(0))
        return "__HALLMARK_ATTR_%d__" % (len(held_attrs) - 1)
    protected = re.sub(r"\[[^\]]*\]", _hold_attr, cleaned, flags=re.S)
    protected = re.sub(r"::?[a-zA-Z-]+(?:\([^)]*\))?", "", protected)
    classes_req = re.findall(r"\.([A-Za-z_][\w-]*)", protected)
    for cls in classes_req:
        if cls not in classes:
            return False
    ids_req = re.findall(r"#([A-Za-z_][\w-]*)", protected)
    elem_id = element.attrs.get("id", "")
    for ident in ids_req:
        if ident != elem_id:
            return False
    for _index, _attr in enumerate(held_attrs):
        protected = protected.replace("__HALLMARK_ATTR_%d__" % _index, _attr)
    cleaned = protected
    attr_pattern = re.compile(r"\[([a-zA-Z_:][\w:.-]*)(?:([*^$~|]?=)\s*(?:\"([^\"]*)\"|'([^']*)'|([^\]\s]+)))?\]")
    remainder = attr_pattern.sub("", cleaned)
    if "[" in remainder or "]" in remainder:
        return False
    for attr_match in attr_pattern.finditer(cleaned):
        name = attr_match.group(1).lower()
        if name in ("class", "classname"):
            actual = " ".join(classes)
        else:
            actual = element.attrs.get(name)
        if actual is None:
            return False
        op = attr_match.group(2)
        if op:
            expected = next((g for g in attr_match.groups()[2:] if g is not None), "")
            if op == "=" and actual != expected:
                return False
            if op == "*=" and expected not in actual:
                return False
            if op == "^=" and not actual.startswith(expected):
                return False
            if op == "$=" and not actual.endswith(expected):
                return False
            if op == "~=" and expected not in actual.split():
                return False
            if op == "|=" and not (actual == expected or actual.startswith(expected + "-")):
                return False
    if not (tag_match or classes_req or ids_req or "[" in cleaned or pseudo_names):
        return False
    return True


def _selector_parts(selector: str):
    parts = []
    buf = []
    depth = 0
    quote = None
    comb = " "
    index = 0
    length = len(selector)
    while index < length:
        char = selector[index]
        if quote:
            buf.append(char)
            if char == quote:
                quote = None
            index += 1
            continue
        if char in ('"', "'"):
            quote = char
            buf.append(char)
            index += 1
            continue
        if char in "([":
            depth += 1
            buf.append(char)
            index += 1
            continue
        if char in ")]":
            depth = max(0, depth - 1)
            buf.append(char)
            index += 1
            continue
        if depth == 0 and char in ">+~":
            text = "".join(buf).strip()
            if text:
                parts.append((comb, text))
                buf = []
            comb = char
            index += 1
            while index < length and selector[index] in " \t\r\n":
                index += 1
            continue
        if depth == 0 and char in " \t\r\n":
            text = "".join(buf).strip()
            if text:
                parts.append((comb, text))
                buf = []
            comb = " "
            index += 1
            while index < length and selector[index] in " \t\r\n":
                index += 1
            continue
        buf.append(char)
        index += 1
    text = "".join(buf).strip()
    if text:
        parts.append((comb, text))
    return parts


def _strip_focus_visible_outside_not(compound: str) -> str:
    saved = []
    def hold(match):
        saved.append(match.group(0))
        return "__HALLMARK_NOT_%d__" % (len(saved) - 1)
    temp = re.sub(r":not\([^)]*\)", hold, compound or "", flags=re.I)
    temp = re.sub(r":focus-visible\b", "", temp, flags=re.I)
    for index, value in enumerate(saved):
        temp = temp.replace("__HALLMARK_NOT_%d__" % index, value)
    return temp


def _compound_matches_selector(compound: str, element, classes=None) -> bool:
    raw = compound or ""
    subject = re.sub(r"\[[^\]]*\]", "", raw)
    if re.search(r"::|[^:]:\s*(?:before|after|first-line|first-letter)\b", subject, flags=re.I):
        return False
    outside_not = re.sub(r":not\([^)]*\)", "", raw, flags=re.I)
    if re.search(r":focus-visible\b", raw, flags=re.I) and not re.search(r":focus-visible\b", outside_not, flags=re.I):
        return False
    cleaned = _strip_focus_visible_outside_not(raw).strip()
    if not cleaned or cleaned == "*":
        return True
    return _compound_matches(cleaned, element, classes)


def _match_selector_index(parts, index, element) -> bool:
    if index < 0:
        return True
    if element is None or getattr(element, "tag", "#document") == "#document":
        return False
    comb, compound = parts[index]
    if not _compound_matches_selector(compound, element):
        return False
    if index == 0:
        return True
    if comb == ">":
        parent = element.parent
        if parent is None or parent.tag == "#document":
            return False
        return _match_selector_index(parts, index - 1, parent)
    if comb == " ":
        for ancestor in ancestors(element):
            if ancestor.tag == "#document":
                break
            if _match_selector_index(parts, index - 1, ancestor):
                return True
        return False
    if comb in ("+", "~"):
        parent = element.parent
        if parent is None:
            return False
        try:
            position = parent.children.index(element)
        except ValueError:
            return False
        previous = parent.children[:position]
        if comb == "+":
            return bool(previous) and _match_selector_index(parts, index - 1, previous[-1])
        return any(_match_selector_index(parts, index - 1, sibling) for sibling in reversed(previous))
    return False


def _selector_matches_element(selector: str, element) -> bool:
    for part in _split_top_level(selector or "", ","):
        part = part.strip()
        if not part:
            continue
        parts = _selector_parts(part)
        if not parts or parts[0][0] != " ":
            continue
        if _match_selector_index(parts, len(parts) - 1, element):
            return True
    return False


def _tw_width_kind(value: str):
    low = value.strip().lower().replace("_", " ")
    for prefix in ("length:", "width:"):
        if low.startswith(prefix):
            low = low.split(":", 1)[1].strip()
    if low in ("none", "0"):
        return "zero"
    if low in ("thin", "medium", "thick"):
        return "positive"
    match = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+))(px|rem|em)?", low)
    if match:
        number = float(match.group(1))
        if match.group(2) in ("rem", "em"):
            number *= 16.0
        return "positive" if number > 0 else "zero"
    words = re.findall(r"[a-z-]+", low)
    if any(word in ("none", "hidden") for word in words):
        return "none"
    numbers = re.findall(r"([+-]?(?:\d+\.?\d*|\.\d+))(px|rem|em)?", low)
    if numbers:
        positive = False
        for number, unit in numbers:
            value_px = float(number) * (16.0 if unit in ("rem", "em") else 1.0)
            if value_px > 0:
                positive = True
        return "positive" if positive else "zero"
    return None


def _tw_color_kind(value: str, vars_map=None):
    low = value.strip().lower().replace("_", " ")
    if low.startswith("color:"):
        low = low.split(":", 1)[1].strip()
    if low.startswith("var("):
        resolved = expand_vars(low, vars_map or {}, depth=2).strip().lower().replace("_", " ")
        if resolved == low:
            return "unknown"
        return _tw_color_kind(resolved, vars_map)
    if low in ("none", "hidden"):
        return "none"
    if low == "transparent":
        return "zero"
    if low in ("currentcolor", "current", "inherit"):
        return "nonzero"
    if low.startswith("#"):
        return "zero" if _alpha_zero_color(low) else "nonzero"
    if re.match(r"(?:rgba?|hsla?|oklch|oklab|lch|lab|hwb|color)\(", low):
        return "zero" if _alpha_zero_color(low) else "nonzero"
    match = re.fullmatch(r"([a-z][a-z0-9-]*)(?:/(\d+(?:\.\d+)?)(%?))?", low)
    if match:
        base = match.group(1)
        alpha = match.group(2)
        if alpha is not None:
            try:
                if float(alpha) == 0.0:
                    return "zero"
            except ValueError:
                pass
            if base in CSS_NAMED_COLORS or base in ("current", "inherit") or re.fullmatch(r"[a-z]+(?:-\d{2,3})?", base):
                return "nonzero"
            return None
        if base in CSS_NAMED_COLORS or base in ("current", "inherit"):
            return "nonzero"
        if re.fullmatch(r"[a-z]+(?:-\d{2,3})?", base):
            return "nonzero"
    return None


def _tailwind_focus_state(element, vars_map=None):
    ring_base_width = None
    ring_base_color = None
    ring_focus_positive = False
    ring_focus_bad = False
    ring_focus_color_nonzero = False
    outline_base_width = None
    outline_base_color = None
    outline_base_style_none = False
    outline_base_style_positive = False
    outline_focus_positive = False
    outline_focus_bad = False
    outline_focus_color_nonzero = False
    outline_focus_style_positive = False

    for token in node_classes(element):
        low = token.lower().lstrip("!")
        segments = []
        start = 0
        depth = 0
        for idx, char in enumerate(low):
            if char in "([":
                depth += 1
            elif char in ")]":
                depth = max(0, depth - 1)
            elif char == ":" and depth == 0:
                segments.append(low[start:idx])
                start = idx + 1
        segments.append(low[start:])
        if "focus-visible" in segments[:-1] and segments.index("focus-visible") == len(segments) - 2:
            variant = "focus"
            rest = segments[-1].strip()
        elif len(segments) > 1:
            continue
        else:
            variant = "base"
            rest = low
        rest = rest.strip().lstrip("!")
        if not rest or rest.startswith(("ring-offset-", "outline-offset-")) or rest == "ring-inset":
            continue
        if re.fullmatch(r"(?:ring|outline)-opacity-(?:0|0\.0+|0%)", rest):
            if rest.startswith("ring-"):
                if variant == "focus":
                    ring_focus_bad = True
            else:
                if variant == "focus":
                    outline_focus_bad = True
                else:
                    outline_base_style_none = True
            continue
        if rest == "ring" or rest.startswith("ring-"):
            if rest == "ring":
                width_kind = "positive"
                color_kind = None
            else:
                value = rest[len("ring-"):]
                if value.startswith("opacity-"):
                    continue
                if value.startswith("["):
                    if not value.endswith("]"):
                        continue
                    inner = value[1:-1].replace("_", " ").strip().lower()
                    color_kind = _tw_color_kind(inner, vars_map)
                    width_kind = None if color_kind else _tw_width_kind(inner)
                else:
                    color_kind = _tw_color_kind(value, vars_map)
                    width_kind = None if color_kind else _tw_width_kind(value)
            if variant == "base":
                if width_kind is not None:
                    ring_base_width = "positive" if width_kind == "positive" else "zero"
                if color_kind is not None:
                    ring_base_color = color_kind
            else:
                if width_kind in ("zero", "none") or color_kind in ("zero", "none", "unknown"):
                    ring_focus_bad = True
                if width_kind == "positive":
                    ring_focus_positive = True
                if color_kind == "nonzero":
                    ring_focus_color_nonzero = True
            continue
        if rest == "outline" or rest.startswith("outline-"):
            if rest == "outline":
                width_kind = "positive"
                color_kind = None
                style_kind = "solid"
            else:
                value = rest[len("outline-"):]
                if value in ("none", "hidden"):
                    width_kind = "none"
                    color_kind = None
                    style_kind = "none"
                elif value.startswith("["):
                    if not value.endswith("]"):
                        continue
                    inner = value[1:-1].replace("_", " ").strip().lower()
                    words = re.findall(r"[a-z-]+", inner)
                    if any(word in ("none", "hidden") for word in words):
                        width_kind = "none"
                        color_kind = None
                        style_kind = "none"
                    else:
                        color_kind = _tw_color_kind(inner, vars_map)
                        width_kind = None if color_kind else _tw_width_kind(inner)
                        style_kind = "solid" if any(word in _OUTLINE_VISIBLE_STYLES for word in words) else None
                elif value in _OUTLINE_VISIBLE_STYLES:
                    width_kind = None
                    color_kind = None
                    style_kind = value
                else:
                    color_kind = _tw_color_kind(value, vars_map)
                    width_kind = None if color_kind else _tw_width_kind(value)
                    style_kind = None
            if variant == "base":
                if width_kind is not None:
                    outline_base_width = "positive" if width_kind == "positive" else "zero"
                if color_kind is not None:
                    outline_base_color = color_kind
                if style_kind == "none":
                    outline_base_style_none = True
                    outline_base_style_positive = False
                elif style_kind:
                    outline_base_style_none = False
                    outline_base_style_positive = True
            else:
                if width_kind in ("zero", "none") or color_kind in ("zero", "none", "unknown") or style_kind == "none":
                    outline_focus_bad = True
                if width_kind == "positive":
                    outline_focus_positive = True
                if style_kind and style_kind != "none":
                    outline_focus_style_positive = True
                if color_kind == "nonzero":
                    outline_focus_color_nonzero = True
            continue

    ring_width_ok = ring_focus_positive or ring_base_width == "positive"
    ring_color_zero = ring_base_color == "zero" and not ring_focus_color_nonzero
    ring_has_focus_signal = ring_focus_positive or ring_focus_color_nonzero
    ring_visible = ring_has_focus_signal and ring_width_ok and not ring_focus_bad and not ring_color_zero

    outline_width_ok = outline_focus_positive or outline_focus_style_positive or outline_base_width == "positive"
    outline_style_ok = (not outline_base_style_none) or outline_focus_style_positive
    outline_color_zero = outline_base_color == "zero" and not outline_focus_color_nonzero
    outline_has_focus_signal = outline_focus_positive or outline_focus_style_positive or outline_focus_color_nonzero
    outline_visible = (outline_has_focus_signal and outline_width_ok and outline_style_ok
                       and not outline_focus_bad and not outline_color_zero)
    return ring_visible, outline_visible


def _tailwind_focus_on(element, vars_map=None) -> bool:
    ring_visible, outline_visible = _tailwind_focus_state(element, vars_map)
    return ring_visible or outline_visible


def _alpha_zero_color(token: str) -> bool:
    low = token.lower().strip()
    if low in ("transparent", "none"):
        return True
    match = re.fullmatch(r"#([0-9a-f]{4}|[0-9a-f]{8})", low)
    if match:
        digits = match.group(1)
        return digits[-1] == "0" if len(digits) == 4 else digits[-2:] == "00"
    match = re.match(r"(?:rgba?|hsla?|oklch|oklab|lch|lab|hwb|color)\(([^)]*)\)", low)
    if match:
        body = match.group(1)
        if "/" in body:
            alpha = body.rsplit("/", 1)[1].strip().rstrip("%")
            try:
                return float(alpha) == 0.0
            except ValueError:
                return False
        parts = [part.strip() for part in body.split(",")]
        if len(parts) >= 4:
            try:
                return float(parts[3].rstrip("%")) == 0.0
            except ValueError:
                return False
    return False


def _color_tokens_in(value: str):
    return re.findall(r"transparent|#[0-9a-fA-F]{3,8}|(?:rgba?|hsla?|oklch|oklab|lch|lab|hwb|color)\([^)]*\)", value)


def _box_shadow_visible(value: str) -> bool:
    low = value.strip().lower()
    if not low or low == "none":
        return False
    if "var(" in low:
        return False
    for part in _split_top_level(low, ","):
        cleaned = strip_vars(part)
        if not cleaned.strip():
            return True
        colors = _color_tokens_in(cleaned)
        if colors and all(_alpha_zero_color(token) for token in colors):
            continue
        lengths = re.findall(r"(?<![\w#-])-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em)?\b", cleaned)
        if lengths and any(abs(float(re.sub(r"[a-z]+$", "", item))) > 0 for item in lengths):
            return True
        if not lengths and not colors:
            continue
    return False


def _is_display_heading(element) -> bool:
    if element.tag in ("h1", "h2"):
        return True
    for node in [element] + list(ancestors(element)):
        if node.tag == "#document":
            continue
        for token in node_classes(node):
            if re.search(r"(hero|display|headline|masthead)", token.lower()):
                return True
    return False


def check_global_rules(ctx: AuditContext):
    # focus-visible rules (per interactive element coverage, cascade-aware, per document)
    external_css = [(sf, doc) for sf, doc in ctx.all_css if sf.ext in CSS_EXTS]
    focus_cache = {}
    ordered_cache = {}
    vars_cache = {}

    def _ordered_css_for(sf):
        return ctx.ordered_css_for(sf)

    def _vars_for(sf):
        return ctx.vars_for(sf)

    def _focus_rules_for(sf):
        key = id(sf)
        if key in focus_cache:
            return focus_cache[key]
        order = 0
        rules = []
        for _rsf, doc in _ordered_css_for(sf):
            for rule in doc.rules:
                order += 1
                if rule.kind in ("keyframes", "font-face", "property", "theme", "at"):
                    continue
                if _rule_counts_as_focus_coverage(rule):
                    rules.append((order, rule))
        focus_cache[key] = rules
        return rules

    markup_files = [sf for sf in ctx.files if sf.markup is not None]

    def _visible_focus_for(sf):
        vars_map = _vars_for(sf)
        for _rsf, doc in _ordered_css_for(sf):
            for rule in doc.rules:
                if _selector_has_focus_visible(rule.selector) and _rule_counts_as_focus_coverage(rule):
                    if _rule_has_visible_focus(rule, vars_map):
                        return True
        return False

    def _tailwind_focus_for(sf):
        vars_map = _vars_for(sf)
        for element in sf.markup.elements:
            if _tailwind_focus_on(element, vars_map):
                return True
        return False

    def _css_only_visible_focus(sf_rem):
        vals = ctx.vars_for(sf_rem)
        for doc in sf_rem.css_docs:
            for rule in doc.rules:
                if _selector_has_focus_visible(rule.selector) and _rule_counts_as_focus_coverage(rule):
                    if _rule_has_visible_focus(rule, vals):
                        return True
        return False

    def _removal_has_replacement(sf_rem):
        if sf_rem.markup is not None:
            return _visible_focus_for(sf_rem) or _tailwind_focus_for(sf_rem)
        affected = [d for d in markup_files if any(rsf is sf_rem for rsf, _ in _ordered_css_for(d))]
        if not affected:
            if markup_files:
                return False
            return _css_only_visible_focus(sf_rem)
        return all(_visible_focus_for(d) or _tailwind_focus_for(d) for d in affected)

    removals = []
    for sf, decl in ctx.iter_decls():
        if decl.kind not in ("font-face", "property", "keyframes") and _outline_removal(decl):
            removals.append((sf, decl))
    interactive_all = []
    for sf in ctx.files:
        if sf.markup is None:
            continue
        framework = sf.ext in FRAMEWORK_EXTS
        for element in sf.markup.elements:
            if is_interactive(element, framework=framework):
                interactive_all.append((sf, element))

    def _focus_covered(sf, element):
        focus_rules = _focus_rules_for(sf)
        vars_map = _vars_for(sf)
        raw_style = element.attrs.get("style")
        inline_decls = parse_inline_decls(raw_style, element.line, element.col) if raw_style and raw_style.strip() else []
        entries = []
        focus_props = ("outline", "outline-style", "outline-width", "outline-color", "box-shadow")
        for seq, rule in focus_rules:
            infos = _matched_selector_info(rule.selector, element)
            if not infos:
                continue
            matched_spec = max(spec for spec, _ in infos)
            is_focus = any(flag for _, flag in infos)
            for decl in rule.decls:
                if decl.prop.lower() in focus_props:
                    entries.append((1 if decl.important else 0, 0, matched_spec, seq, decl, is_focus))
        for decl in inline_decls:
            if decl.prop.lower() in focus_props:
                entries.append((1 if decl.important else 0, 1, (0, 0, 0), 0, decl, True))
        entries.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
        eff_decls = []

        def _apply_focus_decl(decl, is_focus):
            prop = decl.prop.lower()
            if prop == "outline":
                eff_decls[:] = [d for d in eff_decls if d[0].prop.lower() not in ("outline", "outline-style", "outline-width", "outline-color")]
                eff_decls.append((decl, is_focus))
            elif prop in ("outline-style", "outline-width", "outline-color", "box-shadow"):
                eff_decls[:] = [d for d in eff_decls if d[0].prop.lower() != prop]
                eff_decls.append((decl, is_focus))

        for _, _, _, _, decl, is_focus in entries:
            _apply_focus_decl(decl, is_focus)
        outline_decls = [d for d, _ in eff_decls]
        saw, style, width_px, color_zero = _outline_state_from_decls(outline_decls, vars_map)
        if saw and style in _OUTLINE_VISIBLE_STYLES and width_px != 0 and not color_zero:
            if any(is_focus for d, is_focus in eff_decls
                   if d.prop.lower() in ("outline", "outline-style", "outline-width", "outline-color")):
                return True
        shadow_decl = None
        shadow_is_focus = False
        for d, is_focus in eff_decls:
            if d.prop.lower() == "box-shadow":
                shadow_decl = d
                shadow_is_focus = is_focus
        if shadow_decl is not None and shadow_is_focus:
            value = expand_vars(shadow_decl.value.strip().lower(), vars_map, depth=2).strip().lower()
            if value and _box_shadow_visible(value):
                return True
        if _tailwind_focus_on(element, vars_map):
            ring_visible, outline_visible_tw = _tailwind_focus_state(element, vars_map)
            inline_outline = [d for d in inline_decls if d.prop.lower() in ("outline", "outline-style", "outline-width", "outline-color")]
            if inline_outline:
                i_saw, i_style, i_width, i_zero = _outline_state_from_decls(inline_outline, vars_map)
                if i_saw and not (i_style in _OUTLINE_VISIBLE_STYLES and i_width != 0 and not i_zero):
                    outline_visible_tw = False
            inline_shadow = None
            for d in inline_decls:
                if d.prop.lower() == "box-shadow":
                    inline_shadow = d
            if inline_shadow is not None:
                value = expand_vars(inline_shadow.value.strip().lower(), vars_map, depth=2).strip().lower()
                if not (value and _box_shadow_visible(value)):
                    ring_visible = False
            if ring_visible or outline_visible_tw:
                return True
        return False

    reported_outline_files = set()
    for sf_rem, decl in removals:
        if sf_rem.display in reported_outline_files:
            continue
        matched = [(sf, element) for sf, element in interactive_all if _selector_matches_element(decl.selector, element)]
        if matched:
            uncovered = [(sf, element) for sf, element in matched if not _focus_covered(sf, element)]
            if uncovered:
                ctx.add("floor-focus-outline-removed", sf_rem.display, decl.line, decl.col,
                        "%s: %s removes focus outline for %d interactive element(s) with no matching visible :focus-visible replacement" % (
                            decl.prop, _truncate(decl.value, 60), len(uncovered)))
                reported_outline_files.add(sf_rem.display)
        elif not _removal_has_replacement(sf_rem):
            ctx.add("floor-focus-outline-removed", sf_rem.display, decl.line, decl.col,
                    "%s: %s with no visible replacement" % (decl.prop, _truncate(decl.value, 80)))
            reported_outline_files.add(sf_rem.display)
    for sf in ctx.files:
        if sf.markup is None:
            continue
        uncovered = []
        framework = sf.ext in FRAMEWORK_EXTS
        for element in sf.markup.elements:
            if not is_interactive(element, framework=framework):
                continue
            if not _focus_covered(sf, element):
                uncovered.append(element)
        if uncovered:
            first = uncovered[0]
            ctx.add("floor-focus-visible-missing", sf.display, first.line, first.col,
                    "%s interactive element has no matching visible :focus-visible outline or ring (%d uncovered)" % (first.tag, len(uncovered)))

    # overflow-x on html and body (per document: shared external CSS + own <style>)
    full_docs = [sf for sf in ctx.files if sf.markup is not None and any(el.tag in ("html", "body") for el in sf.markup.elements)]
    for sf in full_docs:
        html_ok = False
        body_ok = False
        doc_css = _ordered_css_for(sf)
        html_element = next((el for el in sf.markup.elements if el.tag == "html"), None)
        body_element = next((el for el in sf.markup.elements if el.tag == "body"), None)
        for _rsf, doc in doc_css:
            for rule in doc.rules:
                if not _rule_is_plain_screen(rule):
                    continue
                for decl in rule.decls:
                    if not _decl_sets_overflow_x_clip(decl):
                        continue
                    if html_element is not None and _selector_matches_element(rule.selector, html_element):
                        html_ok = True
                    if body_element is not None and _selector_matches_element(rule.selector, body_element):
                        body_ok = True
        for element in sf.markup.elements:
            if element.tag == "html" and _element_overflow_x_clip(element):
                html_ok = True
            if element.tag == "body" and _element_overflow_x_clip(element):
                body_ok = True
        if not (html_ok and body_ok):
            ctx.add("floor-overflow-x-missing", sf.display, 1, 1,
                    "html overflow-x clip: %s; body overflow-x clip: %s" % (html_ok, body_ok))

    # reduced motion per stylesheet source group
    for sf in ctx.files:
        docs = sf.css_docs
        if not docs:
            continue
        reduced_rules = _reduced_motion_rules(docs)
        has_keyframes = False
        keyframe_loc = None
        unmatched = []
        for doc_index, doc in enumerate(docs):
            for rule in doc.rules:
                if any(_is_reduced_motion_at_rule(at_rule) for at_rule in rule.at_stack):
                    continue
                if rule.kind == "keyframes" or any("@keyframes" in item.lower() for item in rule.at_stack):
                    has_keyframes = True
                    if keyframe_loc is None:
                        keyframe_loc = (rule.line, rule.col, "@keyframes motion")
                    continue
                for decl in rule.decls:
                    if not _decl_is_motion(decl):
                        continue
                    if not _reduce_rules_cover_decl(reduced_rules, doc_index, rule, decl):
                        unmatched.append((decl.line, decl.col, "%s: %s" % (decl.prop, _truncate(decl.value, 80))))
        if has_keyframes and not reduced_rules and not unmatched:
            unmatched.append(keyframe_loc)
        if unmatched:
            line, col, ev = unmatched[0]
            ctx.add("floor-reduced-motion-missing", sf.display, line, col,
                    ev + " (no matching prefers-reduced-motion: reduce fallback)")
    for sf in ctx.files:
        if sf.markup is None:
            continue
        reduced_rules = _reduced_motion_rules(sf.css_docs)
        for element in sf.markup.elements:
            raw_style = element.attrs.get("style")
            if not raw_style or not raw_style.strip():
                continue
            decls = parse_inline_decls(raw_style, element.line, element.col)
            for decl in decls:
                if not _decl_is_motion(decl):
                    continue
                needed = _decl_motion_families(decl)
                covered = False
                if not getattr(decl, "important", False):
                    covered = any(
                        _selector_matches_element(rule.selector, element) and bool(important_families & needed)
                        for _, rule, _, important_families in reduced_rules
                    )
                if not covered:
                    ctx.add("floor-reduced-motion-missing", sf.display, decl.line, decl.col,
                            "inline %s: %s with no matched prefers-reduced-motion fallback" % (decl.prop, _truncate(decl.value, 70)))
                    break

    # two sticky top:0 rules in one stylesheet
    for sf, doc in ctx.all_css:
        count = 0
        for rule in doc.rules:
            sticky = any(d.prop == "position" and "sticky" in d.value.lower() for d in rule.decls)
            top0 = any(d.prop in ("top", "inset-block-start") and re.fullmatch(r"0(?:px|rem|em|%)?", d.value.strip().lower()) for d in rule.decls)
            if sticky and top0:
                count += 1
                if count == 2:
                    ctx.add("floor-two-sticky", sf.display, rule.line, rule.col,
                            "second position: sticky; top: 0 rule (%s)" % _truncate(rule.selector, 80))

    # more than three font families
    unique_fonts = []
    occurrences = []
    stop_fonts = False
    for sf in ctx.files:
        if stop_fonts:
            break
        ordered = []
        for doc in sf.css_docs:
            ordered.extend(doc.decls)
        ordered.extend(sf.inline_decls)
        for decl in ordered:
            prop = decl.prop
            if prop == "font-family" or (prop.startswith("--font") and not re.search(r"(size|weight|style|variant|stretch|line|tracking|height|leading|smooth|feature|variation|optical)", prop)):
                for family in extract_font_families(decl.value):
                    key = family.strip().strip("\"'").lower()
                    if key and key not in GENERIC_FONTS and key not in unique_fonts:
                        unique_fonts.append(key)
                        occurrences.append((sf, decl, family))
                        if len(unique_fonts) > 3:
                            sf_bad, decl_bad, family_bad = occurrences[3]
                            ctx.add("reflex-many-fonts", sf_bad.display, decl_bad.line, decl_bad.col,
                                    "font family %s is the fourth distinct family (%s)" % (family_bad, ", ".join(unique_fonts)))
                            stop_fonts = True
                            break
                if stop_fonts:
                    break

    # generic display face
    for sf, decl in ctx.iter_decls():
        prop = decl.prop
        is_display = False
        if prop == "--font-display" or (prop.startswith("--font") and any(key in prop for key in ("display", "heading", "title", "hero"))):
            is_display = True
        elif prop == "font-family" and _selector_is_display(decl.selector):
            is_display = True
        if not is_display or decl.kind == "font-face":
            continue
        value = expand_vars(decl.value, ctx.vars_for(sf), depth=2)
        first = _first_family_name(value)
        if first and first in SYSTEM_DISPLAY_FONTS:
            ctx.add("reflex-generic-display", sf.display, decl.line, decl.col,
                    "display face %s in %s" % (first, _truncate(decl.selector, 60)))

    # glow / blur wash
    for sf, decl in ctx.iter_decls():
        sel = decl.selector.lower()
        if decl.prop == "filter":
            for match in re.finditer(r"blur\(\s*([0-9.]+)\s*(px|rem)?", decl.value, re.I):
                size = float(match.group(1))
                if (match.group(2) or "px").lower() == "rem":
                    size *= 16.0
                if size >= 16 or re.search(r"blob|orb|aurora|mesh|glow|halo|spotlight", sel):
                    ctx.add("reflex-glow-blur", sf.display, decl.line, decl.col,
                            "filter blur on %s: %s" % (_truncate(decl.selector, 60), _truncate(decl.value, 80)))
                    break
        elif decl.prop in ("background", "background-image") and "radial-gradient" in decl.value.lower():
            if re.search(r"blob|orb|aurora|mesh|glow|halo|spotlight", sel):
                ctx.add("reflex-glow-blur", sf.display, decl.line, decl.col,
                        "radial-gradient wash on %s" % _truncate(decl.selector, 70))

    # display head with a long unbreakable token (per-heading coverage)
    break_word_selectors = []
    for sf, doc in ctx.all_css:
        for rule in doc.rules:
            for decl in rule.decls:
                if decl.prop in ("overflow-wrap", "word-wrap") and "break-word" in decl.value.lower():
                    break_word_selectors.append(rule.selector)
    for sf in ctx.files:
        if sf.markup is None:
            continue
        for element in sf.markup.elements:
            if element.tag not in ("h1", "h2", "h3", "h4", "h5", "h6"):
                continue
            if not _is_display_heading(element):
                continue
            text = element_visible_text(element)
            tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9_./:-]{19,}", text)
            if not tokens:
                continue
            chain = [element] + [anc for anc in ancestors(element) if anc.tag != "#document"]
            covered = any(_selector_matches_element(selector, node) for selector in break_word_selectors for node in chain)
            if not covered:
                ctx.add("floor-display-head-unbreakable", sf.display, element.line, element.col,
                        "long unbreakable heading token: %s (no applicable overflow-wrap: break-word)" % _truncate(tokens[0], 60))

    # optional stamp check (mirrors upstream sloplint check20)
    if ctx.require_stamp:
        all_css = list(ctx.all_css)
        if all_css:
            for sf, doc in all_css:
                if not doc.raw.strip():
                    continue
                if not _css_has_stamp(doc.raw):
                    ctx.add("floor-stamp-missing", sf.display, 1, 1,
                            "first non-empty CSS line (after @charset) must start with a /* Hallmark ... */ stamp comment")
        elif ctx.files:
            ctx.add("floor-stamp-missing", ctx.files[0].display, 1, 1,
                    "no CSS stamp found")


def run_all_checks(ctx: AuditContext):
    check_decl_rules(ctx)
    check_rule_rules(ctx)
    check_markup_rules(ctx)
    check_global_rules(ctx)


LIMITS = [
    "Static heuristics only: no browser rendering, no computed-style resolution, no contrast measurement.",
    "Not checked here (render or judge only): contrast ratios (gate 40), 1280x800 hero fold (44b), 320-1920 wrapping (49a), 900px word density (58), repeat fact across sections (69), empty data-slots (68), section head sizes (78), stock close (85), and all 26 Finish checks.",
    "Rules are matched on CSS text and parsed markup; CSS-in-JS objects, dynamic template strings, shadow DOM, CSS nesting edge cases and runtime class names can be missed.",
    "A page-wide pass means none of the implemented static rules fired; it does not certify the design is distinctive or accessible.",
]


def collect_files(paths, max_bytes=MAX_FILE_BYTES):
    files = []
    skipped = []
    seen = set()
    targets = []
    multi = len(paths) > 1
    used_labels = set()
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise AuditError("path does not exist: %s" % raw)
        targets.append(str(raw))
        label = path.name or "target"
        if multi:
            base_label = label
            suffix = 2
            while label in used_labels:
                label = "%s-%d" % (base_label, suffix)
                suffix += 1
            used_labels.add(label)
        candidates = []
        base_root = path.parent if path.is_file() else path
        if path.is_file():
            candidates = [(path, label)]
        elif path.is_dir():
            children = []
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = sorted(name for name in dirnames if name not in SKIP_DIRS)
                for filename in filenames:
                    child = Path(dirpath) / filename
                    children.append((child, child.relative_to(path)))
            children.sort(key=lambda item: item[1].as_posix().lower())
            for child, rel in children:
                rel_display = rel.as_posix()
                candidates.append((child, (label + "/" + rel_display) if multi else rel_display))
        else:
            raise AuditError("not a file or directory: %s" % raw)
        for child, display in candidates:
            ext = child.suffix.lower()
            if ext not in TEXT_EXTS:
                if path.is_file():
                    raise AuditError("unsupported file extension %s: %s" % (ext or "(none)", raw))
                continue
            try:
                resolved = str(child.resolve())
            except OSError:
                resolved = str(child)
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                size = child.stat().st_size
            except OSError as exc:
                raise AuditError("cannot stat %s: %s" % (display, exc)) from exc
            if size > max_bytes:
                skipped.append({"file": display, "reason": "too-large (%d bytes > %d)" % (size, max_bytes)})
                continue
            try:
                data = child.read_bytes()
            except OSError as exc:
                raise AuditError("cannot read %s: %s" % (display, exc)) from exc
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise AuditError("file is not UTF-8: %s (%s)" % (display, exc)) from exc
            files.append(ScannedFile(display=display, path=child, ext=ext, text=text, root=base_root))
    if not files:
        raise AuditError("no supported files found (extensions: %s)" % ", ".join(sorted(TEXT_EXTS)))
    files.sort(key=lambda sf: sf.display.lower())
    return files, skipped, targets


def audit_paths(paths, accept=None, strict=False, require_stamp=False, max_bytes=MAX_FILE_BYTES):
    try:
        cat.load_catalog(cat.ROOT)
    except cat.CatalogError as exc:
        raise AuditError("snapshot check failed: %s" % exc) from exc
    accept_values = accept or []
    if isinstance(accept_values, str):
        accept_values = [accept_values]
    accept_ids = []
    for item in accept_values:
        for part in str(item).split(","):
            rule_id = part.strip()
            if not rule_id:
                continue
            if rule_id not in RULE_META:
                raise AuditError("unknown --accept rule id: %s" % rule_id)
            if RULE_META[rule_id]["severity"] == "error":
                raise AuditError("cannot accept Floor error rule %s: Floor gates are never waived; fix it instead" % rule_id)
            if rule_id not in accept_ids:
                accept_ids.append(rule_id)
    if not isinstance(max_bytes, int) or max_bytes <= 0:
        raise AuditError("max_bytes must be a positive integer")
    files, skipped, targets = collect_files(paths, max_bytes=max_bytes)
    try:
        ctx = AuditContext(files, require_stamp=require_stamp)
        run_all_checks(ctx)
    except ValueError as exc:
        raise AuditError("parse error: %s" % exc) from exc
    for finding in ctx.findings:
        if finding["rule"] in accept_ids:
            finding["accepted"] = True
    ordered = sorted(ctx.findings, key=lambda item: (item["file"].lower(), item["line"], item["column"], item["rule"], item["evidence"]))
    deduped = []
    seen_keys = set()
    for finding in ordered:
        key = (finding["rule"], finding["file"], finding["line"], finding["column"], finding["evidence"])
        if key in seen_keys:
            continue
        seen_keys.add(key)
        deduped.append(finding)
    unaccepted_errors = sum(1 for f in deduped if f["severity"] == "error" and not f["accepted"])
    unaccepted_warnings = sum(1 for f in deduped if f["severity"] == "warn" and not f["accepted"])
    accepted_count = sum(1 for f in deduped if f["accepted"])
    verdict = "FAIL" if (skipped or unaccepted_errors > 0 or (strict and unaccepted_warnings > 0)) else "PASS"
    return {
        "schema": SCHEMA,
        "tool": {"name": "anti-slop-design-gates", "version": TOOL_VERSION},
        "targets": targets,
        "files_scanned": [sf.display for sf in files],
        "files_skipped": skipped,
        "findings": deduped,
        "summary": {
            "errors": unaccepted_errors,
            "warnings": unaccepted_warnings,
            "accepted": accepted_count,
            "files": len(files),
            "total": len(deduped),
        },
        "strict": bool(strict),
        "require_stamp": bool(require_stamp),
        "accept": sorted(accept_ids),
        "verdict": verdict,
        "limits": list(LIMITS),
    }


def render_markdown(report):
    lines = []
    lines.append("# Anti-Slop Audit — %s" % report["verdict"])
    summary = report["summary"]
    lines.append("")
    lines.append("Files: %d · errors: %d · warnings: %d · accepted: %d · strict: %s · stamp required: %s" % (
        summary["files"], summary["errors"], summary["warnings"], summary["accepted"],
        "yes" if report["strict"] else "no", "yes" if report["require_stamp"] else "no"))
    lines.append("")
    lines.append("Targets: %s" % ", ".join(report["targets"]))
    lines.append("")
    lines.append("Scanned: %s" % (", ".join(report["files_scanned"]) or "(none)"))
    lines.append("")
    if report["files_skipped"]:
        lines.append("Skipped:")
        for item in report["files_skipped"]:
            lines.append("- %s — %s" % (item["file"], item["reason"]))
        lines.append("")
    if not report["findings"]:
        lines.append("No findings.")
        lines.append("")
    else:
        current_file = None
        for finding in report["findings"]:
            if finding["file"] != current_file:
                current_file = finding["file"]
                lines.append("## %s" % current_file)
                lines.append("")
            accepted = " [accepted]" if finding["accepted"] else ""
            lines.append("- [%s] %s — %s (%s, %s) at line %d, col %d%s" % (
                finding["severity"], finding["rule"], finding["title"], finding["tier"],
                finding["cite"], finding["line"], finding["column"], accepted))
            lines.append("  - Evidence: %s" % finding["evidence"])
            lines.append("  - Fix: %s" % finding["fix"])
        lines.append("")
    lines.append("## Limits")
    lines.append("")
    for limit in report["limits"]:
        lines.append("- " + limit)
    lines.append("")
    return "\n".join(lines)


def _reconfigure_stdout():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def main(argv=None) -> int:
    _reconfigure_stdout()
    parser = argparse.ArgumentParser(description="Static anti-slop audit for HTML/CSS/JSX/TSX/Vue/Svelte/Astro.")
    parser.add_argument("paths", nargs="*", help="files or directories to scan")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of Markdown")
    parser.add_argument("--strict", action="store_true", help="fail on unaccepted warnings as well as errors")
    parser.add_argument("--accept", action="append", default=[], help="comma-separated rule ids to accept")
    parser.add_argument("--require-stamp", action="store_true", help="enable the opt-in floor-stamp-missing rule")
    parser.add_argument("--list-rules", action="store_true", help="list implemented rule ids and exit")
    parser.add_argument("--max-file-bytes", type=int, default=MAX_FILE_BYTES, help="skip files larger than this")
    args = parser.parse_args(argv)
    if args.list_rules:
        try:
            cat.load_catalog(cat.ROOT)
        except cat.CatalogError as exc:
            print("AUDIT ERROR: snapshot check failed: %s" % exc, file=sys.stderr)
            return 2
        for rule_id, meta in RULE_META.items():
            print("%s | %s | %s | %s | %s" % (rule_id, meta["severity"], meta["tier"], meta["cite"], meta["title"]))
        return 0
    if not args.paths:
        print("AUDIT ERROR: at least one path is required (or use --list-rules)", file=sys.stderr)
        return 2
    try:
        report = audit_paths(args.paths, accept=args.accept, strict=args.strict,
                             require_stamp=args.require_stamp, max_bytes=args.max_file_bytes)
    except (AuditError, cat.CatalogError) as exc:
        print("AUDIT ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write(render_markdown(report))
    if report["files_skipped"]:
        return 2
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
