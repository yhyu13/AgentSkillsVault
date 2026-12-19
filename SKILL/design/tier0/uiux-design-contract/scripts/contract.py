#!/usr/bin/env python3
"""Turn a product brief into a grounded, machine-checkable design contract."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as cat  # noqa: E402

SCHEMA = 1
TOOL_VERSION = "1.0.0"

PALETTE_KEYS = (
    "primary", "on_primary", "secondary", "on_secondary", "accent", "on_accent",
    "background", "foreground", "card", "card_foreground", "muted", "muted_foreground",
    "border", "destructive", "on_destructive", "ring",
)


class ContractError(ValueError):
    """Raised when a contract cannot be built from grounded catalog evidence."""


def _style_summary(style):
    return {
        "id": style["id"],
        "no": style["no"],
        "name": style["name"],
        "type": style["type"],
        "status": style["status"],
        "keywords": style["keywords"],
        "effects": style["effects"],
        "best_for": style["best_for"],
        "do_not_use_for": style["do_not_use_for"],
        "accessibility": style["accessibility"],
        "performance": style["performance"],
        "light_mode": style["light_mode"],
        "dark_mode": style["dark_mode"],
        "complexity": style["complexity"],
        "rtl_level": style["rtl_level"],
        "css_keywords": style["css_keywords"],
        "checklist": style["checklist"],
        "ref": "styles.csv#%s" % style["no"],
    }


def build_contract(query, catalog, product=None, stack=None, data_keywords=None,
                   chart_type=None, typography=None, motion=None, project_name=None):
    if not isinstance(query, str) or not query.strip():
        raise ContractError("brief must be a non-empty string")
    if stack is not None and stack not in catalog["stacks"]:
        cat.pick_stack_rules(stack, query, {"product_type": "", "keywords": ""}, {"keywords": ""}, catalog, budget=1)

    match = cat.find_product(query, catalog, explicit=product)
    prod = match["product"]
    style_refs = cat.split_style_chain(prod["primary_style"])
    if not style_refs:
        raise ContractError("product %r has no primary style recommendation" % prod["product_type"])
    warnings = []
    primary_style = cat.resolve_style(style_refs[0], catalog)
    if primary_style is None:
        raise ContractError("primary style %r cannot be resolved in catalog" % style_refs[0])
    style_chain_full = [primary_style]
    for ref in style_refs[1:]:
        found = cat.resolve_style(ref, catalog)
        if found is None:
            warnings.append("style-unresolved:%s" % ref)
        else:
            style_chain_full.append(found)
    style_chain = [_style_summary(x) for x in style_chain_full]
    for srow in style_chain_full:
        if srow.get("status") != "active":
            warnings.append("style-not-active:%s" % srow["id"])

    secondary_styles = []
    for ref in cat.split_style_chain(prod["secondary_styles"]):
        found = cat.resolve_style(ref, catalog)
        if found is None:
            warnings.append("secondary-style-unresolved:%s" % ref)
        else:
            secondary_styles.append({
                "id": found["id"], "no": found["no"], "name": found["name"],
                "type": found["type"], "status": found.get("status", ""),
                "ref": "styles.csv#%s" % found["no"],
            })
            if found.get("status") != "active":
                warnings.append("secondary-style-not-active:%s" % found["id"])
    boundary = str(primary_style.get("do_not_use_for", "")).casefold()
    product_notes = (str(prod.get("key_considerations", "")) + " " + str(prod.get("keywords", ""))).casefold()
    conflict_rules = (
        ("accessibility", ("critical accessibility", "accessibility-critical", "accessibility first",
                           "accessibility-first", "accessibility critical", "not accessible"),
         ("accessibility",)),
        ("high-contrast", ("high-contrast required", "high contrast required", "critical high contrast"),
         ("high-contrast", "high contrast")),
        ("data-heavy", ("data-heavy", "data heavy"), ("data-heavy", "data heavy", "dashboard")),
        ("complex-apps", ("complex apps", "complex application"),
         ("complex app", "complex application", "enterprise")),
    )
    if not (boundary.startswith("none") or "universal" in boundary or "n/a" in boundary):
        for key, prohibited, triggers in conflict_rules:
            if any(p in boundary for p in prohibited) and any(t in product_notes for t in triggers):
                warnings.append("style-boundary-conflict:%s" % key)

    palette_row = cat.find_palette(prod["product_type"], catalog)
    contrast = cat.palette_contrast(palette_row)
    failed = [c for c in contrast if not c["pass"]]
    if failed:
        detail = ", ".join("%s=%.2f" % (c["pair"], c["ratio"]) for c in failed)
        raise ContractError("palette contrast gate failed (need 4.5:1): %s" % detail)
    palette = {key: palette_row[key] for key in PALETTE_KEYS}
    palette["notes"] = palette_row.get("notes", "")
    palette["contrast"] = contrast
    palette["ref"] = "colors.csv#%s" % palette_row["no"]

    reasoning = cat.find_reasoning(prod["product_type"], catalog)
    pattern = cat.pick_landing_reference(prod["landing_pattern"], catalog)
    if pattern is not None:
        pattern = {
            "no": pattern["no"], "name": pattern["name"], "selection": pattern["selection"],
            "score": pattern["score"], "evidence": pattern["evidence"],
            "requested": pattern["requested"], "sections": pattern["sections"],
            "cta_placement": pattern["cta_placement"], "color_strategy": pattern["color_strategy"],
            "effects": pattern["effects"], "conversion": pattern["conversion"],
            "ref": "landing.csv#%s" % pattern["no"],
        }

    typo_row = cat.pick_typography(query, prod, primary_style, reasoning, catalog, explicit=typography)
    warnings.extend(typo_row.get("warnings", []))
    typography_section = {
        "no": typo_row["no"], "name": typo_row["name"], "category": typo_row["category"],
        "heading": typo_row["heading"], "body": typo_row["body"], "mood": typo_row["mood"],
        "best_for": typo_row["best_for"], "google_fonts_url": typo_row["google_fonts_url"],
        "css_import": typo_row["css_import"], "tailwind_config": typo_row["tailwind_config"],
        "selection": typo_row["selection"], "score": typo_row["score"],
        "evidence": typo_row["evidence"], "ref": "typography.csv#%s" % typo_row["no"],
    }

    chart_section = None
    if chart_type or data_keywords:
        chart_row = cat.pick_chart(data_keywords or query, catalog, explicit=chart_type)
        chart_section = {
            "no": chart_row["no"], "data_type": chart_row["data_type"],
            "best_chart": chart_row["best_chart"], "secondary": chart_row["secondary"],
            "when_to_use": chart_row["when_to_use"], "when_not_to_use": chart_row["when_not_to_use"],
            "accessibility_grade": chart_row["accessibility_grade"],
            "accessibility_risk": chart_row["accessibility_risk"],
            "accessibility_notes": chart_row["accessibility_notes"],
            "a11y_fallback": chart_row["a11y_fallback"],
            "library_recommendation": chart_row["library_recommendation"],
            "selection": chart_row["selection"], "score": chart_row["score"],
            "evidence": chart_row["evidence"], "ref": "charts.csv#%s" % chart_row["no"],
        }

    motion_section = None
    if motion is not None:
        motion_row = cat.pick_motion(motion, query, catalog)
        motion_section = {
            "no": motion_row["no"], "category": motion_row["category"], "tier": motion_row["tier"],
            "keywords": motion_row["keywords"], "trigger": motion_row["trigger"],
            "duration": motion_row["duration"], "easing": motion_row["easing"],
            "gsap": motion_row["gsap"], "do": motion_row["do"], "dont": motion_row["dont"],
            "performance": motion_row["performance"], "selection": motion_row["selection"],
            "score": motion_row["score"], "evidence": motion_row["evidence"],
            "intensity": motion, "ref": "motion.csv#%s" % motion_row["no"],
        }

    ux_rows = cat.pick_ux(query, prod, primary_style, pattern, catalog, budget=5)
    ux_guidelines = [
        {
            "no": x["no"], "category": x["category"], "issue": x["issue"],
            "severity": x["severity"], "description": x["description"],
            "do": x["do"], "dont": x["dont"], "score": x["score"],
            "evidence": x["evidence"], "ref": "ux-guidelines.csv#%s" % x["no"],
        }
        for x in ux_rows
    ]

    stack_rows = cat.pick_stack_rules(stack, query, prod, primary_style, catalog, budget=5)
    if stack and not stack_rows:
        warnings.append("stack-guidance-no-match")
    stack_guidance = [
        {
            "no": x["no"], "category": x["category"], "guideline": x["guideline"],
            "severity": x["severity"], "description": x["description"],
            "do": x["do"], "dont": x["dont"], "score": x["score"],
            "evidence": x["evidence"], "docs_url": x["docs_url"],
            "ref": "stacks/%s.csv#%s" % (stack, x["no"]),
        }
        for x in stack_rows
    ]

    anti_list = [
        p.strip() for p in str(reasoning.get("anti_patterns", "")).split("+")
        if p.strip()
    ]

    allowed_colors = sorted({
        palette[key].upper() for key in PALETTE_KEYS if str(palette[key]).startswith("#")
    })
    allowed_fonts = sorted({typography_section["heading"], typography_section["body"]})

    contract = {
        "schema": SCHEMA,
        "tool": "uiux-design-contract/contract.py",
        "tool_version": TOOL_VERSION,
        "brief": query,
        "project_name": project_name or "",
        "stack": stack,
        "catalog": {
            "snapshot_date": catalog["source"]["snapshot_date"],
            "verified_at": catalog["source"]["verified_at"],
            "upstream_version": catalog["source"]["upstream_version"],
            "upstream_commit": catalog["source"].get("commit", ""),
            "catalog_sha256": cat.sha256_file(cat.CATALOG_PATH),
        },
        "product": {
            "no": prod["no"], "product_type": prod["product_type"],
            "match": "explicit" if product else "scored",
            "score": match["score"], "evidence": match["evidence"],
            "alternatives": match["alternatives"], "keywords": prod["keywords"],
            "palette_focus": prod["palette_focus"],
            "key_considerations": prod["key_considerations"],
            "rtl_level": prod["rtl_level"],
            "landing_pattern_requested": prod["landing_pattern"],
            "reasoning": reasoning.get("reasoning", ""),
            "confidence": reasoning.get("confidence", ""),
            "ref": "products.csv#%s" % prod["no"],
        },
        "style": _style_summary(primary_style),
        "style_chain": style_chain,
        "secondary_styles": secondary_styles,
        "pattern": pattern,
        "palette": palette,
        "typography": typography_section,
        "chart": chart_section,
        "motion": motion_section,
        "ux_guidelines": ux_guidelines,
        "stack_guidance": stack_guidance,
        "anti_patterns": {
            "from_reasoning": anti_list,
            "from_style_do_not_use_for": primary_style.get("do_not_use_for", ""),
        },
        "allowed_colors": allowed_colors,
        "allowed_fonts": allowed_fonts,
        "warnings": sorted(set(warnings)),
    }
    return contract


def render_markdown(contract):
    lines = []
    title = contract.get("project_name") or ""
    lines.append(("# %s — UI Design Contract" % title) if title else "# UI Design Contract")
    lines.append("")
    lines.append("- Brief: %s" % contract["brief"])
    src = contract["catalog"]
    lines.append("- Catalog snapshot: UI UX Pro Max %s @ `%s` (%s), MIT; catalog sha256 `%s...`" % (
        src.get("upstream_version", ""), (src.get("upstream_commit") or "")[:12],
        src.get("snapshot_date", ""), (src.get("catalog_sha256") or "")[:16]))
    lines.append("- Stack: %s" % (contract.get("stack") or "not specified"))
    lines.append("- Enforce with: `python scripts/audit.py <project-dir> --contract <contract.json> --strict`")
    lines.append("")
    p = contract["product"]
    lines.append("## 1. Product profile")
    lines.append("")
    lines.append("**%s** (catalog row %s, match: %s, score %s)" % (
        p["product_type"], p["no"], p["match"], p["score"]))
    lines.append("")
    if p.get("key_considerations"):
        lines.append("- Key considerations: %s" % p["key_considerations"])
    if p.get("palette_focus"):
        lines.append("- Palette focus: %s" % p["palette_focus"])
    if p.get("rtl_level"):
        lines.append("- RTL level: %s" % p["rtl_level"])
    if p.get("alternatives"):
        lines.append("- Other candidates scored lower: %s" % ", ".join(
            "%s (%s)" % (a["product_type"], a["score"]) for a in p["alternatives"]))
    lines.append("")

    s = contract["style"]
    lines.append("## 2. Visual direction")
    lines.append("")
    lines.append("**%s** (%s, status: %s) — `styles.csv#%s`" % (s["name"], s["type"], s["status"], s["no"]))
    lines.append("")
    lines.append("- Keywords: %s" % s["keywords"])
    if s.get("effects"):
        lines.append("- Effects: %s" % s["effects"])
    if s.get("best_for"):
        lines.append("- Best for: %s" % s["best_for"])
    if s.get("do_not_use_for"):
        lines.append("- Do not use for: %s" % s["do_not_use_for"])
    lines.append("- Accessibility: %s" % s.get("accessibility", ""))
    lines.append("- Performance: %s" % s.get("performance", ""))
    lines.append("- Mode support: light=%s, dark=%s" % (s.get("light_mode", ""), s.get("dark_mode", "")))
    chain = contract.get("style_chain") or []
    if len(chain) > 1:
        lines.append("- Recommended style chain: %s" % " + ".join(x["name"] for x in chain))
    if contract["secondary_styles"]:
        lines.append("- Secondary directions: %s" % ", ".join(x["name"] for x in contract["secondary_styles"]))
    lines.append("")

    pal = contract["palette"]
    lines.append("## 3. Palette (contrast-gated)")
    lines.append("")
    lines.append("| Token | Value | | Token | Value |")
    lines.append("|---|---|---|---|---|")
    rows = [
        ("primary", pal["primary"], "on_primary", pal["on_primary"]),
        ("secondary", pal["secondary"], "on_secondary", pal["on_secondary"]),
        ("accent", pal["accent"], "on_accent", pal["on_accent"]),
        ("background", pal["background"], "foreground", pal["foreground"]),
        ("card", pal["card"], "card_foreground", pal["card_foreground"]),
        ("muted", pal["muted"], "muted_foreground", pal["muted_foreground"]),
        ("border", pal["border"], "destructive", pal["destructive"]),
        ("ring", pal["ring"], "on_destructive", pal["on_destructive"]),
    ]
    for a, av, b, bv in rows:
        lines.append("| `%s` | `%s` | | `%s` | `%s` |" % (a, av, b, bv))
    lines.append("")
    lines.append("| Text/background pair | Ratio | Required | Pass |")
    lines.append("|---|---|---|---|")
    for c in pal["contrast"]:
        lines.append("| %s | %.2f | %.1f | %s |" % (
            c["pair"], c["ratio"], c["required"], "yes" if c["pass"] else "NO"))
    lines.append("")
    if pal.get("notes"):
        lines.append("Palette notes: %s" % pal["notes"])
        lines.append("")

    t = contract["typography"]
    lines.append("## 4. Typography")
    lines.append("")
    lines.append("**%s** — %s · heading: **%s** · body: **%s** (`typography.csv#%s`, %s)" % (
        t["name"], t["category"], t["heading"], t["body"], t["no"], t["selection"]))
    lines.append("")
    if t.get("css_import"):
        lines.append("```css")
        lines.append(t["css_import"])
        lines.append("```")
        lines.append("")

    if contract.get("pattern"):
        pat = contract["pattern"]
        lines.append("## 5. Landing / flow pattern")
        lines.append("")
        lines.append("**%s** (%s) — `landing.csv#%s`" % (pat["name"], pat["selection"], pat["no"]))
        lines.append("")
        lines.append("- Requested by product row: %s" % pat.get("requested", ""))
        lines.append("- Section order: %s" % pat["sections"])
        lines.append("- Primary CTA placement: %s" % pat["cta_placement"])
        lines.append("- Color strategy: %s" % pat["color_strategy"])
        lines.append("")

    if contract.get("chart") or contract.get("motion"):
        lines.append("## 6. Data & motion")
        lines.append("")
        ch = contract.get("chart")
        if ch:
            lines.append("- Chart: **%s** for *%s* (`charts.csv#%s`) — use when: %s; avoid when: %s; a11y fallback: %s" % (
                ch["best_chart"], ch["data_type"], ch["no"], ch["when_to_use"],
                ch["when_not_to_use"], ch["a11y_fallback"]))
        mo = contract.get("motion")
        if mo:
            lines.append("- Motion: **%s / %s** (intensity %s, `motion.csv#%s`) — trigger: %s; duration: %s; easing: %s" % (
                mo["category"], mo["tier"], mo["intensity"], mo["no"], mo["trigger"],
                mo["duration"], mo["easing"]))
            if mo.get("dont"):
                lines.append("  - Avoid: %s" % mo["dont"])
        lines.append("")

    lines.append("## 7. Top UX guardrails (catalog-grounded)")
    lines.append("")
    if contract["ux_guidelines"]:
        for x in contract["ux_guidelines"]:
            lines.append("- **%s** (%s, %s) — Do: %s; Avoid: %s (`ux-guidelines.csv#%s`)" % (
                x["issue"], x["category"], x["severity"], x["do"], x["dont"], x["no"]))
    else:
        lines.append("- No matching guideline scored against this brief.")
    lines.append("")

    if contract.get("stack"):
        lines.append("## 8. Stack guidance — `%s`" % contract["stack"])
        lines.append("")
        if contract["stack_guidance"]:
            for x in contract["stack_guidance"]:
                lines.append("- **%s** (%s) — %s (`stacks/%s.csv#%s`)" % (
                    x["guideline"], x["category"], x["description"], contract["stack"], x["no"]))
        else:
            lines.append("- No stack guideline matched; check the stack file directly.")
        lines.append("")

    lines.append("## 9. Anti-patterns to avoid")
    lines.append("")
    for item in contract["anti_patterns"]["from_reasoning"]:
        lines.append("- %s" % item)
    if contract["anti_patterns"]["from_style_do_not_use_for"]:
        lines.append("- Style boundary: %s" % contract["anti_patterns"]["from_style_do_not_use_for"])
    lines.append("")
    if contract.get("warnings"):
        lines.append("## Warnings")
        lines.append("")
        for w in contract["warnings"]:
            lines.append("- `%s`" % w)
        lines.append("")
    lines.append("---")
    lines.append("Static contract only: visual quality, real screen-reader behavior, and responsive layout still require browser/manual verification.")
    return "\n".join(lines) + "\n"


def _preflight_output(path, force):
    p = Path(path)
    if p.exists() and p.is_dir():
        raise ContractError("output path is a directory: %s" % p)
    if p.exists() and not force:
        raise ContractError("output already exists (use --force): %s" % p)
    parent = p.parent
    if parent.exists() and not parent.is_dir():
        raise ContractError("output parent is not a directory: %s" % parent)
    return p


def write_texts_atomic(outputs, force=False):
    prepared = [(Path(path), str(text)) for path, text in outputs]
    if not prepared:
        return
    if len({p.resolve() for p, _ in prepared}) != len(prepared):
        raise ContractError("output paths must be distinct")
    for p, _ in prepared:
        _preflight_output(p, force)
    temps = []
    replaced = []
    backups = []
    try:
        for p, text in prepared:
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise ContractError("cannot create output directory: %s" % exc)
            fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".contract-", suffix=p.suffix)
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
            except OSError as exc:
                raise ContractError("cannot stage %s: %s" % (p, exc))
            temps.append((p, Path(tmp)))
        for p, tmp in temps:
            backup = None
            if p.exists():
                fd_b, bp = tempfile.mkstemp(dir=str(p.parent), prefix=".contract-bak-", suffix=p.suffix)
                with os.fdopen(fd_b, "wb") as bf:
                    bf.write(p.read_bytes())
                backup = Path(bp)
                backups.append(backup)
            os.replace(str(tmp), str(p))
            replaced.append((p, backup))
        for _, backup in replaced:
            if backup and backup.exists():
                try:
                    backup.unlink()
                except OSError:
                    pass
        temps = []
        backups = []
    except OSError as exc:
        failed_restores = []
        for p, backup in reversed(replaced):
            try:
                if backup and backup.exists():
                    os.replace(str(backup), str(p))
                elif p.exists():
                    p.unlink()
            except OSError as restore_exc:
                failed_restores.append((p, backup, str(restore_exc)))
        failed_backups = {b for _, b, _ in failed_restores if b is not None}
        backups = [b for b in backups if b not in failed_backups]
        detail = ""
        if failed_restores:
            detail = "; restore failed, backup kept: " + ", ".join(
                "%s (backup at %s: %s)" % (p, b, msg) for p, b, msg in failed_restores
            )
        raise ContractError("cannot write outputs: %s%s" % (exc, detail))
    finally:
        for _, tmp in temps:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
        for b in backups:
            try:
                if b.exists():
                    b.unlink()
            except OSError:
                pass


def write_text_atomic(path, text, force=False):
    write_texts_atomic([(path, text)], force=force)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Build a grounded UI design contract from a product brief (uses the bundled catalog snapshot)."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("plan", help="plan a design contract from a brief")
    plan.add_argument("brief", help="product brief, e.g. 'healthcare booking for seniors'")
    plan.add_argument("--product", help="explicit product type from catalog (skips matching, resolves ambiguity)")
    plan.add_argument("--stack", help="implementation stack key, e.g. react, nextjs, html-tailwind, flutter")
    plan.add_argument("--data", dest="data_keywords", help="data description for chart selection, e.g. 'trend over time'")
    plan.add_argument("--chart-type", help="explicit chart data type or best chart name")
    plan.add_argument("--typography", help="explicit font pairing name from catalog")
    plan.add_argument("--motion", type=int, help="motion intensity 1-10 (1-4 subtle, 5-7 standard, 8-10 complex)")
    plan.add_argument("--project", help="project name shown in the contract heading")
    plan.add_argument("--out", help="write contract JSON to this path")
    plan.add_argument("--md", help="write contract Markdown to this path")
    plan.add_argument("--format", choices=["md", "json"], default="md", help="stdout format when no file output is requested")
    plan.add_argument("--force", action="store_true", help="overwrite existing --out/--md files")
    plan.add_argument("--json", action="store_true", help="alias for --format json on stdout")
    args = parser.parse_args(argv)

    try:
        catalog = cat.load_catalog()
        cat.validate_aliases(catalog)
        contract = build_contract(
            args.brief, catalog, product=args.product, stack=args.stack,
            data_keywords=args.data_keywords, chart_type=args.chart_type,
            typography=args.typography, motion=args.motion, project_name=args.project,
        )
        if args.out and args.md and Path(args.out).resolve() == Path(args.md).resolve():
            raise ContractError("--out and --md must not be the same path")
        outputs = []
        if args.out:
            outputs.append((args.out, json.dumps(contract, ensure_ascii=False, indent=2) + "\n"))
        if args.md:
            outputs.append((args.md, render_markdown(contract)))
        wrote = []
        if outputs:
            write_texts_atomic(outputs, force=args.force)
            wrote = [str(p) for p, _ in outputs]
        if not wrote:
            if args.json or args.format == "json":
                print(json.dumps(contract, ensure_ascii=False, indent=2))
            else:
                sys.stdout.write(render_markdown(contract))
        else:
            print("contract written: %s" % ", ".join(wrote))
            if contract["warnings"]:
                print("warnings: %s" % ", ".join(contract["warnings"]))
        return 0
    except (cat.CatalogError, ContractError, KeyError, TypeError, AttributeError) as exc:
        print("CONTRACT ERROR: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
