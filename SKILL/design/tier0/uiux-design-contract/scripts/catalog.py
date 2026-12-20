#!/usr/bin/env python3
"""Catalog loader, integrity verification, and deterministic matching helpers.

Stdlib only, Python 3.9+. The bundled catalog is a normalized snapshot of the
MIT-licensed UI UX Pro Max data files; see NOTICE.md and LICENSE-UPSTREAM.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CATALOG_PATH = DATA_DIR / "catalog.json"
MANIFEST_PATH = DATA_DIR / "manifest.json"

REQUIRED_LIST_COLLECTIONS = (
    "styles", "products", "palettes", "typography", "charts",
    "motion", "ux", "app_interface", "landing", "reasoning",
)

ALIASES = {
    "医疗": "Healthcare App",
    "远程医疗": "Telemedicine Platform",
    "在线问诊": "Telemedicine Platform",
    "电商": "E-commerce",
    "网上商城": "E-commerce",
    "商城": "E-commerce",
    "金融": "Fintech/Crypto",
    "个人理财": "Personal Finance Tracker",
    "记账": "Personal Finance Tracker",
    "仪表盘": "Analytics Dashboard",
    "数据分析": "Analytics Dashboard",
    "后台": "Analytics Dashboard",
    "saas": "SaaS (General)",
    "教育": "Educational App",
    "在线课程": "Online Course/E-learning",
    "在线学习": "Online Course/E-learning",
    "设计系统": "Design System/Component Library",
    "design system": "Design System/Component Library",
    "component library": "Design System/Component Library",
    "组件库": "Design System/Component Library",
    "数据看板": "Analytics Dashboard",
    "管理后台": "Analytics Dashboard",
    "人工智能": "AI/Chatbot Platform",
    "聊天机器人": "AI/Chatbot Platform",
    "ai 对话": "AI/Chatbot Platform",
    "portfolio": "Portfolio/Personal",
    "作品集": "Portfolio/Personal",
    "餐厅": "Restaurant/Food Service",
    "餐饮": "Restaurant/Food Service",
    "外卖": "Food Delivery / On-Demand",
    "旅行": "Travel/Tourism Agency",
    "旅游": "Travel/Tourism Agency",
    "酒店": "Hotel/Hospitality",
    "房地产": "Real Estate/Property",
    "房产": "Real Estate/Property",
    "播客": "Podcast Platform",
    "健身": "Fitness/Gym App",
    "冥想": "Meditation & Mindfulness",
    "笔记": "Notes & Writing App",
    "日历": "Calendar & Scheduling App",
    "预约": "Booking & Appointment App",
    "预约挂号": "Booking & Appointment App",
    "物流": "Logistics/Delivery",
    "快递": "Logistics/Delivery",
    "游戏": "Gaming",
    "宠物": "Pet Tech App",
    "智能家居": "Smart Home/IoT Dashboard",
    "在线音乐": "Music Streaming",
    "视频流媒体": "Video Streaming/OTT",
    "社交": "Social Media App",
    "博客": "Magazine/Blog",
    "新闻媒体": "News/Media Platform",
    "自由职业": "Freelancer Platform",
    "营销": "Marketing Agency",
    "招聘": "Job Board/Recruitment",
    "法律": "Legal Services",
    "保险": "Insurance Platform",
    "银行": "Banking/Traditional Finance",
    "加密货币": "Fintech/Crypto",
    "网络安全": "Cybersecurity Platform",
    "开发者工具": "Developer Tool / IDE",
    "协作": "Remote Work/Collaboration Tool",
    "求职": "Job Board/Recruitment",
    "nonprofit": "Non-profit/Charity",
    "non-profit": "Non-profit/Charity",
}

PRODUCT_NAME_STOP = frozenset({
    "app", "platform", "tool", "system", "service", "site", "website",
    "online", "general", "software", "interface", "web",
})
KEYWORD_STOP = frozenset({
    "app", "tool", "platform", "system", "service", "site", "website",
    "online", "general", "software", "interface", "web", "application",
    "digital", "solution",
})
STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "your",
    "you", "are", "not", "use", "using", "can", "will", "should", "must",
    "need", "needs", "when", "where", "what", "how", "all", "any", "every",
    "each", "its", "their", "has", "have", "been", "being", "more", "most",
    "less", "than", "only", "also", "but", "avoid", "never", "always",
    "every", "other", "such", "via", "per", "without", "within", "about",
    "after", "before", "while", "over", "under", "between", "through",
})

CONTRAST_PAIRS = (
    ("primary", "on_primary", 4.5),
    ("secondary", "on_secondary", 4.5),
    ("accent", "on_accent", 4.5),
    ("background", "foreground", 4.5),
    ("card", "card_foreground", 4.5),
    ("muted", "muted_foreground", 4.5),
    ("destructive", "on_destructive", 4.5),
)


class CatalogError(ValueError):
    """Raised when the snapshot is corrupt, mismatched, or a query cannot be grounded."""


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normalize(text):
    s = unicodedata.normalize("NFKC", str(text or "")).casefold()
    s = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def phrase_in(query_norm, phrase):
    p = normalize(phrase)
    if not p:
        return False
    pat = re.escape(p)
    if re.match(r"[0-9a-z]", p):
        pat = r"(?<![0-9a-z])" + pat
    if re.search(r"[0-9a-z]$", p):
        pat = pat + r"(?![0-9a-z])"
    return re.search(pat, query_norm) is not None


def split_terms(raw, stop=frozenset()):
    out = []
    seen = set()
    for chunk in re.split(r"[,;|]+", str(raw or "")):
        t = normalize(chunk)
        if not t or t in stop:
            continue
        if len(t) < 2 and not re.search(r"[\u4e00-\u9fff]", t):
            continue
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def significant_tokens(text, stop=frozenset()):
    tokens = set()
    for tok in normalize(text).split():
        if tok in STOPWORDS or tok in stop:
            continue
        if re.search(r"[\u4e00-\u9fff]", tok):
            if len(tok) >= 2:
                tokens.add(tok)
            for i in range(len(tok) - 1):
                tokens.add(tok[i:i + 2])
        elif len(tok) >= 3 and not tok.isdigit():
            tokens.add(tok)
    return tokens


def load_manifest(path=None):
    p = Path(path) if path else MANIFEST_PATH
    try:
        manifest = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError("cannot read manifest: %s" % exc)
    if not isinstance(manifest, dict):
        raise CatalogError("manifest root must be a JSON object")
    if manifest.get("schema") != 1 or not isinstance(manifest.get("counts"), dict):
        raise CatalogError("unsupported or malformed manifest schema")
    digest = manifest.get("catalog_sha256", "")
    if not isinstance(digest, str) or len(digest) != 64:
        raise CatalogError("manifest catalog_sha256 is malformed")
    return manifest


def validate_catalog_shape(data, manifest=None):
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise CatalogError("catalog schema must be 1")
    source = data.get("source")
    if not isinstance(source, dict):
        raise CatalogError("catalog source metadata is missing")
    for field in ("repository", "upstream_version", "license", "snapshot_date", "verified_at"):
        if not isinstance(source.get(field), str) or not source[field].strip():
            raise CatalogError("catalog source.%s is missing" % field)
    counts = manifest["counts"] if manifest else None
    required_fields = {
        "styles": (
            "id", "name", "type", "status", "keywords", "primary_colors", "secondary_colors",
            "effects", "best_for", "do_not_use_for", "light_mode", "dark_mode", "performance",
            "accessibility", "mobile_friendly", "conversion_focused", "framework_compatibility",
            "complexity", "css_keywords", "checklist", "rtl_level", "aliases",
        ),
        "products": (
            "no", "product_type", "keywords", "primary_style", "secondary_styles",
            "landing_pattern", "dashboard_style", "palette_focus", "key_considerations", "rtl_level",
        ),
        "palettes": (
            "no", "product_type", "primary", "on_primary", "secondary", "on_secondary",
            "accent", "on_accent", "background", "foreground", "card", "card_foreground",
            "muted", "muted_foreground", "border", "destructive", "on_destructive", "ring", "notes",
        ),
        "typography": (
            "no", "name", "category", "heading", "body", "mood", "best_for",
            "google_fonts_url", "css_import", "tailwind_config", "notes",
        ),
        "charts": (
            "no", "data_type", "keywords", "best_chart", "secondary", "when_to_use",
            "when_not_to_use", "volume_threshold", "color_guidance", "accessibility_grade",
            "accessibility_risk", "accessibility_notes", "a11y_fallback", "library_recommendation",
            "interactive_level",
        ),
        "motion": (
            "no", "category", "tier", "keywords", "trigger", "duration", "easing",
            "gsap", "framework_notes", "do", "dont", "performance",
        ),
        "ux": (
            "no", "category", "issue", "platform", "description", "do", "dont",
            "good", "bad", "severity",
        ),
        "app_interface": (
            "no", "category", "issue", "keywords", "platform", "description", "do", "dont",
            "good", "bad", "severity",
        ),
        "landing": (
            "no", "name", "keywords", "sections", "cta_placement", "color_strategy",
            "effects", "conversion", "pattern_id", "aliases",
        ),
        "reasoning": (
            "no", "category", "pattern", "style_priority", "color_mood", "typography_mood",
            "key_effects", "decision_rules", "anti_patterns", "severity", "reasoning", "confidence",
        ),
    }
    for name in REQUIRED_LIST_COLLECTIONS:
        rows = data.get(name)
        if not isinstance(rows, list) or not rows:
            raise CatalogError("catalog collection %s is missing or empty" % name)
        if counts is not None and len(rows) != counts.get(name):
            raise CatalogError(
                "count mismatch for %s: catalog=%d manifest=%s"
                % (name, len(rows), counts.get(name))
            )
        for idx, row in enumerate(rows):
            if not isinstance(row, dict):
                raise CatalogError("%s row %d is not an object" % (name, idx))
            for field in required_fields[name]:
                if field not in row:
                    raise CatalogError("%s row %d is missing field %s" % (name, idx, field))
                value = row[field]
                if field == "no":
                    if not isinstance(value, int) or isinstance(value, bool):
                        raise CatalogError("%s row %d field no must be an integer" % (name, idx))
                elif not isinstance(value, str):
                    raise CatalogError("%s row %d field %s must be a string" % (name, idx, field))
    stacks = data.get("stacks")
    if not isinstance(stacks, dict) or not stacks:
        raise CatalogError("catalog stacks are missing")
    if counts is not None:
        if len(stacks) != counts.get("stacks"):
            raise CatalogError("count mismatch for stacks")
        if sum(len(v) for v in stacks.values() if isinstance(v, list)) != counts.get("stack_guidelines"):
            raise CatalogError("count mismatch for stack_guidelines")
    for stack, rows in stacks.items():
        if not isinstance(rows, list) or not rows:
            raise CatalogError("stack %s is empty" % stack)
        for idx, row in enumerate(rows):
            if not isinstance(row, dict):
                raise CatalogError("stack %s row %d is not an object" % (stack, idx))
            for field in ("no", "category", "guideline", "description", "do", "dont", "severity", "docs_url"):
                if field not in row:
                    raise CatalogError("stack %s row %d is missing field %s" % (stack, idx, field))
                value = row[field]
                if field == "no":
                    if not isinstance(value, int) or isinstance(value, bool):
                        raise CatalogError("stack %s row %d field no must be an integer" % (stack, idx))
                elif not isinstance(value, str):
                    raise CatalogError("stack %s row %d field %s must be a string" % (stack, idx, field))

    def unique(values, label):
        try:
            if len(set(values)) != len(values):
                raise CatalogError("duplicate %s entries in catalog" % label)
        except TypeError:
            raise CatalogError("non-scalar key in %s" % label)

    unique([r["no"] for r in data["styles"]], "styles.no")
    unique([r["id"] for r in data["styles"]], "styles.id")
    unique([normalize(r["name"]) for r in data["styles"]], "styles.name")
    unique([normalize(r["product_type"]) for r in data["products"]], "products.product_type")
    unique([normalize(r["product_type"]) for r in data["palettes"]], "palettes.product_type")
    unique([normalize(r["name"]) for r in data["typography"]], "typography.name")
    unique([normalize(r["category"]) for r in data["reasoning"]], "reasoning.category")
    if {normalize(p["product_type"]) for p in data["products"]} != {
        normalize(p["product_type"]) for p in data["palettes"]
    }:
        raise CatalogError("products and palettes are not 1:1 by product_type")
    if {normalize(p["product_type"]) for p in data["products"]} != {
        normalize(p["category"]) for p in data["reasoning"]
    }:
        raise CatalogError("products and reasoning are not 1:1 by product_type")
    return True


def load_catalog(path=None, verify=True, manifest_path=None, check_sha=True):
    manifest = load_manifest(manifest_path)
    p = Path(path) if path else CATALOG_PATH
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError("cannot read catalog: %s" % exc)
    if verify:
        if check_sha:
            actual = sha256_file(p)
            if actual != manifest["catalog_sha256"]:
                raise CatalogError(
                    "catalog sha256 mismatch: %s != manifest %s"
                    % (actual[:12], manifest["catalog_sha256"][:12])
                )
        validate_catalog_shape(data, manifest)
        validate_contrast_gate(data)
    return data


def validate_aliases(catalog):
    products = {p["product_type"] for p in catalog["products"]}
    missing = sorted({target for target in ALIASES.values() if target not in products})
    if missing:
        raise CatalogError("aliases point to unknown products: %s" % ", ".join(missing))
    return True


def _keyword_hits(query_norm, raw_keywords):
    hits = []
    for term in split_terms(raw_keywords, KEYWORD_STOP):
        if phrase_in(query_norm, term):
            hits.append(term)
    return hits


def score_products(query, catalog):
    q = normalize(query)
    if not q:
        return []
    products = catalog["products"]
    by_name = {normalize(p["product_type"]): p for p in products}
    boosts = {}
    evidence = {}
    matched_aliases = []
    for alias in sorted(ALIASES, key=lambda a: (-len(normalize(a)), normalize(a))):
        if not phrase_in(q, alias):
            continue
        an = normalize(alias)
        if any(an in prev for prev in matched_aliases):
            continue
        matched_aliases.append(an)
        target = ALIASES[alias]
        key = normalize(target)
        boosts[key] = boosts.get(key, 0) + 70
        evidence.setdefault(key, []).append("alias:%s" % alias)
    ranked = []
    for p in products:
        key = normalize(p["product_type"])
        score = boosts.get(key, 0)
        ev = list(evidence.get(key, []))
        name_norm = normalize(p["product_type"])
        if phrase_in(q, p["product_type"]):
            score += 100
            ev.append("name-exact")
        else:
            for tok in name_norm.split():
                if tok in PRODUCT_NAME_STOP or len(tok) < 3:
                    continue
                if phrase_in(q, tok):
                    score += 10
                    ev.append("name-token:%s" % tok)
        hits = _keyword_hits(q, p.get("keywords", ""))
        if hits:
            score += 5 * len(hits)
            ev.extend("keyword:%s" % h for h in hits)
        if score > 0:
            ranked.append({
                "product": p,
                "score": score,
                "evidence": ev,
                "alternatives": [],
            })
    ranked.sort(key=lambda x: (-x["score"], x["product"]["no"]))
    return ranked


def find_product(query, catalog, explicit=None):
    if explicit:
        want = normalize(explicit)
        for p in catalog["products"]:
            if normalize(p["product_type"]) == want or normalize(str(p["no"])) == want:
                return {
                    "product": p,
                    "score": 100,
                    "evidence": ["explicit --product"],
                    "alternatives": [],
                }
        ranked = score_products(explicit, catalog)[:5]
        names = ", ".join(x["product"]["product_type"] for x in ranked) or "(none)"
        raise CatalogError(
            "unknown --product %r; nearest catalog entries: %s" % (explicit, names)
        )
    ranked = [x for x in score_products(query, catalog) if x["score"] >= 10]
    if not ranked:
        raise CatalogError(
            "no product profile matched %r; pass --product \"<Product Type>\" explicitly"
            % query
        )
    top = ranked[0]
    if len(ranked) > 1 and top["score"] - ranked[1]["score"] < 5:
        cands = ", ".join(
            "%s (%d)" % (x["product"]["product_type"], x["score"]) for x in ranked[:3]
        )
        raise CatalogError(
            "ambiguous product match; pass --product explicitly. Candidates: %s" % cands
        )
    top = dict(top)
    top["alternatives"] = [
        {"product_type": x["product"]["product_type"], "score": x["score"]}
        for x in ranked[1:4]
    ]
    return top


def find_palette(product_type, catalog):
    want = normalize(product_type)
    for p in catalog["palettes"]:
        if normalize(p["product_type"]) == want:
            return p
    raise CatalogError("no palette for product %r" % product_type)


def resolve_style(ref, catalog):
    want = normalize(ref)
    if not want:
        return None
    for s in catalog["styles"]:
        names = [normalize(s["id"]), normalize(s["name"])]
        if s.get("aliases"):
            names.extend(normalize(a) for a in s["aliases"].split("|") if a.strip())
        if want in names:
            return s
    return None


def split_style_chain(raw):
    return [part.strip() for part in re.split(r"[+,]", str(raw or "")) if part.strip()]


def find_reasoning(product_type, catalog):
    want = normalize(product_type)
    for r in catalog["reasoning"]:
        if normalize(r["category"]) == want:
            return r
    raise CatalogError("no reasoning profile for product %r" % product_type)


def _hex_to_rgb(hexv):
    h = str(hexv or "").strip().lstrip("#")
    if len(h) == 3 and re.fullmatch(r"[0-9a-fA-F]{3}", h):
        h = "".join(c * 2 for c in h)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise CatalogError("invalid hex color: %r" % hexv)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def relative_luminance(hexv):
    r, g, b = _hex_to_rgb(hexv)

    def channel(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(fg, bg):
    la, lb = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def palette_contrast(palette):
    checks = []
    for surface_key, text_key, required in CONTRAST_PAIRS:
        ratio = contrast_ratio(palette[text_key], palette[surface_key])
        checks.append({
            "pair": "%s/%s" % (surface_key, text_key),
            "text": palette[text_key].upper(),
            "surface": palette[surface_key].upper(),
            "fg": palette[text_key].upper(),
            "bg": palette[surface_key].upper(),
            "ratio": round(ratio, 2),
            "required": required,
            "pass": ratio >= required,
        })
    return checks


def validate_contrast_gate(catalog):
    failures = []
    for p in catalog["palettes"]:
        for check in palette_contrast(p):
            if not check["pass"]:
                failures.append("%s %s %.2f" % (p["product_type"], check["pair"], check["ratio"]))
    if failures:
        raise CatalogError("palette contrast gate failed (< 4.5:1): " + "; ".join(failures[:8]))
    return True


def pick_typography(query, product, style, reasoning, catalog, explicit=None):
    if explicit:
        want = normalize(explicit)
        for row in catalog["typography"]:
            if normalize(row["name"]) == want:
                return dict(row, selection="explicit", score=100, evidence=["explicit --typography"], warnings=[])
        raise CatalogError("unknown --typography %r" % explicit)
    q = normalize(query)
    product_text = normalize(" ".join([
        product.get("product_type", ""), product.get("keywords", ""),
        product.get("palette_focus", ""), product.get("key_considerations", ""),
    ]))
    style_text = normalize(" ".join([
        style.get("name", ""), style.get("type", ""), style.get("keywords", ""),
        style.get("best_for", ""), style.get("effects", ""),
    ]))
    mood_text = normalize(reasoning.get("typography_mood", ""))
    ranked = []
    for row in catalog["typography"]:
        score = 0
        ev = []
        if phrase_in(q, row["heading"]) or phrase_in(q, row["body"]):
            score += 15
            ev.append("font-name-in-brief")
        for term in split_terms(row.get("mood", ""), STOPWORDS):
            hit = False
            if phrase_in(q, term):
                score += 6
                ev.append("mood-in-brief:%s" % term)
                hit = True
            if phrase_in(mood_text, term):
                score += 4
                ev.append("mood-in-reasoning:%s" % term)
                hit = True
            if phrase_in(product_text, term):
                score += 2
                ev.append("mood-in-product:%s" % term)
                hit = True
            if phrase_in(style_text, term):
                score += 1
                ev.append("mood-in-style:%s" % term)
                hit = True
        for term in split_terms(row.get("best_for", ""), STOPWORDS):
            if phrase_in(q, term):
                score += 4
                ev.append("best-for-in-brief:%s" % term)
            elif phrase_in(product_text, term):
                score += 2
                ev.append("best-for-in-product:%s" % term)
        if score > 0:
            ranked.append({
                "row": row, "score": score, "evidence": ev[:8], "warnings": [],
            })
    ranked.sort(key=lambda x: (-x["score"], x["row"]["no"]))
    if ranked and ranked[0]["score"] > 0:
        top = ranked[0]
        return dict(top["row"], selection="scored", score=top["score"], evidence=top["evidence"], warnings=[])
    fallback = next((r for r in catalog["typography"] if normalize(r["name"]) == normalize("Modern Professional")), catalog["typography"][0])
    return dict(
        fallback, selection="fallback", score=0,
        evidence=["no typography row matched the brief; deterministic neutral fallback"],
        warnings=["typography-fallback"],
    )


def pick_chart(query, catalog, explicit=None):
    if explicit:
        want = normalize(explicit)
        for row in catalog["charts"]:
            if want in (normalize(row["data_type"]), normalize(row["best_chart"])):
                return dict(row, selection="explicit", score=100, evidence=["explicit --chart-type"])
        raise CatalogError("unknown --chart-type %r" % explicit)
    q = normalize(query)
    if not q:
        return None
    ranked = []
    for row in catalog["charts"]:
        score = 0
        ev = []
        if phrase_in(q, row["data_type"]):
            score += 30
            ev.append("data_type-exact")
        if phrase_in(q, row["best_chart"]):
            score += 20
            ev.append("best_chart-exact")
        hits = _keyword_hits(q, row.get("keywords", ""))
        if hits:
            score += 4 * len(hits)
            ev.extend("keyword:%s" % h for h in hits)
        name_hits = sorted(t for t in significant_tokens(row["data_type"]) if phrase_in(q, t))
        if name_hits:
            score += 3 * len(name_hits)
            ev.extend("data_type-token:%s" % t for t in name_hits)
        if score > 0:
            ranked.append({"row": row, "score": score, "evidence": ev})
    ranked.sort(key=lambda x: (-x["score"], x["row"]["no"]))
    if not ranked:
        raise CatalogError(
            "no chart type matched data description %r; pass --chart-type explicitly"
            % query
        )
    if len(ranked) > 1 and ranked[0]["score"] - ranked[1]["score"] < 4:
        cands = ", ".join(
            "%s (%d)" % (x["row"]["data_type"], x["score"]) for x in ranked[:3]
        )
        raise CatalogError("ambiguous chart match; pass --chart-type explicitly. Candidates: %s" % cands)
    top = ranked[0]
    return dict(top["row"], selection="scored", score=top["score"], evidence=top["evidence"])


MOTION_TIERS = ((1, 4, "Subtle"), (5, 7, "Standard"), (8, 10, "Complex"))


def pick_motion(intensity, query, catalog):
    if intensity is None:
        return None
    if not isinstance(intensity, int) or not 1 <= intensity <= 10:
        raise CatalogError("--motion must be an integer from 1 to 10")
    tier = next(t for lo, hi, t in MOTION_TIERS if lo <= intensity <= hi)
    rows = [r for r in catalog["motion"] if normalize(r["tier"]) == normalize(tier)]
    if not rows:
        raise CatalogError("catalog has no motion rows for tier %s" % tier)
    q = normalize(query)
    ranked = []
    for row in rows:
        score = 0
        ev = ["tier:%s" % tier]
        for term in split_terms(row.get("keywords", ""), STOPWORDS):
            if phrase_in(q, term):
                score += 4
                ev.append("keyword:%s" % term)
        if phrase_in(q, row["category"]):
            score += 8
            ev.append("category-exact")
        ranked.append({"row": row, "score": score, "evidence": ev})
    ranked.sort(key=lambda x: (-x["score"], x["row"]["no"]))
    top = ranked[0]
    return dict(top["row"], selection="intensity-tier", score=top["score"], evidence=top["evidence"], tier_requested=tier)


def pick_landing_reference(pattern_request, catalog):
    want = str(pattern_request or "").strip()
    if not want or normalize(want).startswith("n a"):
        return None
    wq = normalize(want)
    best = None
    for row in catalog["landing"]:
        exact = wq == normalize(row["name"])
        hints = normalize(" ".join([row["name"], row.get("aliases", ""), row.get("keywords", "")]))
        tokens = sorted(t for t in significant_tokens(want, frozenset({"focused", "optimized", "driven", "showcase"})) if len(t) >= 3)
        hits = [t for t in tokens if phrase_in(hints, t)]
        score = (100 if exact else 0) + 4 * len(hits)
        if not exact and len(hits) == 0:
            continue
        candidate = (score, -row["no"], row, hits, exact)
        if best is None or candidate[:2] > best[:2]:
            best = candidate
    if best is None:
        return None
    score, neg_no, row, hits, exact = best
    return dict(
        row, selection="exact" if exact else "token-match", score=score,
        evidence=(["name-exact"] if exact else []) + ["token:%s" % h for h in hits],
        requested=want,
    )


def _score_guideline_rows(query_norm, haystack_norm, rows, title_fields, body_fields, stop=frozenset(), budget=5):
    q_words = significant_tokens(query_norm)
    h_words = significant_tokens(haystack_norm)
    ranked = []
    for row in rows:
        score = 0
        ev = []
        for field in title_fields:
            val = row.get(field, "")
            if not val:
                continue
            if phrase_in(query_norm, val) or phrase_in(haystack_norm, val):
                score += 6
                ev.append("%s-exact" % field)
            else:
                hits = significant_tokens(val, stop) & (q_words | h_words)
                if hits:
                    score += 2 * min(len(hits), 4)
                    ev.extend("%s:%s" % (field, h) for h in sorted(hits)[:3])
        for field in body_fields:
            val = row.get(field, "")
            if not val:
                continue
            hits = significant_tokens(val, stop) & (q_words | h_words)
            if hits:
                score += min(len(hits), 3)
                ev.extend("%s:%s" % (field, h) for h in sorted(hits)[:2])
        if score > 0:
            ranked.append({"row": row, "score": score, "evidence": ev[:8]})
    ranked.sort(key=lambda x: (-x["score"], x["row"]["no"]))
    return ranked[:budget]


def pick_ux(query, product, style, pattern, catalog, budget=5):
    q = normalize(" ".join([
        query,
        product.get("product_type", ""), product.get("keywords", ""),
        product.get("key_considerations", ""), style.get("keywords", ""),
        (pattern or {}).get("name", ""),
    ]))
    ranked = _score_guideline_rows(
        q, "",
        catalog["ux"],
        title_fields=("issue", "category"),
        body_fields=("description", "do", "dont"),
        stop=frozenset({"guideline", "user", "users", "element", "elements", "component", "components"}),
        budget=budget,
    )
    return [
        {
            "no": x["row"]["no"], "category": x["row"]["category"], "issue": x["row"]["issue"],
            "severity": x["row"]["severity"], "description": x["row"]["description"],
            "do": x["row"]["do"], "dont": x["row"]["dont"], "score": x["score"],
            "evidence": x["evidence"],
        }
        for x in ranked
    ]


def pick_stack_rules(stack, query, product, style, catalog, budget=5):
    if stack is None:
        return []
    if stack not in catalog["stacks"]:
        valid = ", ".join(sorted(catalog["stacks"]))
        raise CatalogError("unknown --stack %r; available: %s" % (stack, valid))
    q = normalize(" ".join([
        query, product.get("product_type", ""), product.get("keywords", ""),
        product.get("key_considerations", ""), style.get("keywords", ""),
    ]))
    ranked = _score_guideline_rows(
        q, "",
        catalog["stacks"][stack],
        title_fields=("guideline", "category"),
        body_fields=("description", "do", "dont"),
        stop=frozenset({"component", "components", "state", "props", "prop", "render"}),
        budget=budget,
    )
    return [
        {
            "no": x["row"]["no"], "category": x["row"]["category"], "guideline": x["row"]["guideline"],
            "severity": x["row"]["severity"], "description": x["row"]["description"],
            "do": x["row"]["do"], "dont": x["row"]["dont"], "score": x["score"],
            "evidence": x["evidence"], "docs_url": x["row"].get("docs_url", ""),
        }
        for x in ranked
    ]


def cmd_verify(args):
    try:
        manifest = load_manifest()
        catalog = load_catalog()
        validate_aliases(catalog)
        validate_contrast_gate(catalog)
    except (CatalogError, KeyError, TypeError, AttributeError) as exc:
        print("CATALOG FAIL: %s" % exc, file=sys.stderr)
        return 2
    counts = manifest["counts"]
    print("catalog ok sha256=%s commit=%s" % (
        manifest["catalog_sha256"][:16], manifest.get("upstream_commit", "unknown")[:12]))
    print("counts " + " ".join("%s=%s" % (k, counts[k]) for k in sorted(counts)))
    min_ratio = min(
        min(c["ratio"] for c in palette_contrast(p)) for p in catalog["palettes"]
    )
    print("palettes=%d min_text_contrast=%.2f" % (len(catalog["palettes"]), min_ratio))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify or inspect the bundled UI UX Pro Max catalog snapshot.")
    parser.add_argument("command", choices=["verify", "stats"], help="verify checks integrity; stats prints counts")
    parser.add_argument("--json", action="store_true", help="machine-readable output for stats")
    args = parser.parse_args(argv)
    if args.command == "verify":
        return cmd_verify(args)
    try:
        manifest = load_manifest()
        catalog = load_catalog()
        validate_aliases(catalog)
    except (CatalogError, KeyError, TypeError, AttributeError) as exc:
        print("CATALOG FAIL: %s" % exc, file=sys.stderr)
        return 2
    payload = {
        "snapshot_date": catalog["source"].get("snapshot_date"),
        "commit": manifest.get("upstream_commit"),
        "catalog_sha256": manifest["catalog_sha256"],
        "counts": manifest["counts"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
