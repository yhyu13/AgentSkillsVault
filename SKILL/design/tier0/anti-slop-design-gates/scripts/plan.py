#!/usr/bin/env python3
"""Build a traceable anti-slop design plan from a brief and the snapshot catalog."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as cat  # noqa: E402

SCHEMA = 1
TOOL_VERSION = "1.0.0"
BT = chr(96)
FENCE = BT * 3
STAMP_TEMPLATE = ("/* Hallmark · pre-emit critique: P# H# E# S# R# V# · weakest: <axis>, "
                  "<fix taken> */")


class PlanError(ValueError):
    """Raised when a plan cannot be grounded or cannot be written safely."""


def _gate_row(gate):
    return {
        "id": gate["id"],
        "section": gate["section"],
        "tier": gate["tier"],
        "class": gate["class"],
        "tell": gate["tell"],
        "fix": gate["fix"],
        "ref": "gates.md#" + gate["id"],
    }


def _theme_brief(theme, match=None):
    row = {
        "name": theme["name"],
        "slug": theme["slug"],
        "genre": theme["genre"],
        "posture": theme["posture"],
        "display": theme["display"],
        "paper": theme["paper"],
        "accent": theme["accent"],
        "material": theme["material"],
        "photo": theme.get("photo", ""),
        "pictured": theme.get("pictured", ""),
        "ref": "themes/index.json#" + theme["slug"],
    }
    if match is not None:
        row["score"] = match.get("score")
        row["matched_keywords"] = list(match.get("matched_keywords", []))
        row["rank"] = match.get("rank")
    return row


def _theme_full(theme, match):
    row = _theme_brief(theme, match)
    row["keywords"] = list(theme["keywords"])
    row["tokens_css"] = theme["tokens_css"]
    row["do_nots"] = theme["do_nots"]
    row["build_hint"] = theme["build_hint"]
    return row


def build_plan(brief, catalog, job=None, genre=None, seed="0", limit=3, project=None,
               audience=None, tone=None, pick=None, exclude=None):
    if not isinstance(brief, str) or not brief.strip():
        raise PlanError("brief must be a non-empty string")
    brief = brief.strip()
    job_match = cat.infer_job(brief, catalog, explicit=job)
    if pick == "custom":
        if not isinstance(limit, int) or limit < 1 or limit > 50:
            raise cat.CatalogError("limit must be an integer between 1 and 50")
        if genre is not None and genre not in cat.GENRE_SLUGS:
            raise cat.CatalogError("unknown genre %r; choose one of: %s" % (genre, ", ".join(cat.GENRE_SLUGS)))
        known_themes = {t["slug"] for t in catalog["themes"]}
        excluded = []
        for slug in exclude or []:
            if slug not in known_themes:
                raise cat.CatalogError("unknown theme in --exclude: %s" % slug)
            if slug not in excluded:
                excluded.append(slug)
        shortlist = {"excluded": excluded, "seed": seed, "genre_filter": genre, "mode": "custom", "picks": []}
    else:
        shortlist = cat.score_themes(brief, catalog, genre=genre, exclude=exclude, limit=limit, seed=seed)
    warnings = []

    selected_theme = None
    direction_mode = "shortlist_awaiting_pick"
    if pick is not None:
        if pick == "custom":
            direction_mode = "custom"
        else:
            theme = cat.get_theme(catalog, pick)
            if genre is not None and theme["genre"] != genre:
                raise PlanError("picked theme %r is in genre %r, not %r" % (pick, theme["genre"], genre))
            if pick in shortlist["excluded"]:
                raise PlanError("picked theme %r is also in --exclude" % pick)
            score, matched = cat.match_keywords(brief, theme["keywords"])
            selected_theme = _theme_full(theme, {"score": score, "matched_keywords": matched, "rank": None})
            direction_mode = "selected"
            if pick not in [p["theme"]["slug"] for p in shortlist["picks"]]:
                warnings.append({
                    "code": "pick-outside-shortlist",
                    "message": "picked theme %r is not among the %d dealt candidates; it is still a valid catalog theme" % (pick, len(shortlist["picks"])),
                })

    job = job_match["job"]
    job_block = {
        "slug": job["slug"],
        "title": job["title"],
        "action": job["action"],
        "sections": job["sections"],
        "ends": job["ends"],
        "ref": "anatomy.md#" + job["slug"],
        "inferred": job_match["inferred"],
        "inference_score": job_match["score"],
        "matched_keywords": list(job_match["matched"]),
    }
    if job_match["inferred"]:
        warnings.append({
            "code": "job-inferred",
            "message": "job %r inferred from brief keywords; pass --job to override" % job["slug"],
        })

    if shortlist["mode"] == "dealt_by_seed":
        warnings.append({
            "code": "themes-dealt-by-seed",
            "message": "no theme keywords matched the brief; candidates were dealt deterministically from seed %r" % shortlist["seed"],
        })

    ask_once = [
        {
            "id": "material",
            "question": "What real material can you supply: photos, product screenshots, real numbers, logos, copy?",
            "answer": None,
            "rule": "Nothing is invented. Missing content is built as a sample slot and marked in the handoff.",
        },
        {
            "id": "audience",
            "question": "Who reads this page, and what do they already know?",
            "answer": audience,
            "rule": "Audience shapes register and specificity, not decoration.",
        },
        {
            "id": "use",
            "question": "What must the visitor do, and is this job (%s) the right one?" % job["slug"],
            "answer": "job:%s" % job["slug"],
            "rule": "The page is built around the job and ends on it.",
        },
        {
            "id": "tone",
            "question": "Any tone words or references the page must follow?",
            "answer": tone,
            "rule": "If none are given, the selected theme's material or the custom direction sets the register.",
        },
    ]

    preflight = [
        {
            "id": "read-project-design",
            "prompt": "Read design.md / DESIGN.md / .hallmark/brand-spec.md if present; inherit locked decisions.",
        },
        {
            "id": "inventory-project",
            "prompt": "Inventory the framework, fonts, palette tokens and existing components before adding any new token.",
        },
        {
            "id": "real-material",
            "prompt": "Capture the product from a URL or dev server when available; use real supplied numbers, not demo metrics.",
        },
        {
            "id": "photo-policy",
            "prompt": "The upstream library lists 755 openly licensed photos (Wikimedia Commons). Credit each used photo with author, licence and page link; no photo binaries ship with this skill.",
        },
        {
            "id": "missing-facts",
            "prompt": "If content is missing, build a visible sample slot marked in the handoff; never state a price, date, person, count, review or client as fact.",
        },
        {
            "id": "repeat-memory",
            "prompt": "If the project already has earlier builds or review notes, choose a different composition or note the delta in the stamp; this package does not read or write .hallmark/log.json.",
        },
    ]

    gates = catalog["gates"]
    gates_block = {
        "floor": [_gate_row(g) for g in gates if g["tier"] == "Floor"],
        "reflex": [_gate_row(g) for g in gates if g["tier"] == "Reflex"],
        "ledger": [_gate_row(g) for g in gates if g["tier"] == "Ledger"],
        "finish_checks": [{"id": f["id"], "text": f["text"]} for f in catalog["finish_checks"]],
        "critique_axes": [dict(a) for a in catalog["critique_axes"]],
        "stamp": {
            "required": True,
            "first_non_empty_css_line": True,
            "charset_allowed_before": True,
            "template": STAMP_TEMPLATE,
            "rules": [
                "Write a /* Hallmark ... */ comment as the first non-empty CSS line (only @charset may precede it); score the planned page 1 to 5 on P, H, E, S, R and V before the sweep, and revise anything under 3 first.",
                "Name the weakest axis and the fix taken; straight 5s name what was cut to earn them.",
                "Waive a Reflex gate only below the critique line, on the record; more than three waivers reads as a house style.",
                "Floor gates are never waived. Finish checks are answered and never block.",
            ],
        },
        "ref": "gates.md snapshots mirrored in data/catalog.json",
    }

    shape_reference = [
        {"slug": m["slug"], "title": m["title"], "summary": m["summary"], "ref": "macrostructures/" + m["slug"] + ".md"}
        for m in catalog["macrostructures"]
    ]

    plan = {
        "schema": SCHEMA,
        "tool": {"name": "anti-slop-design-gates", "version": TOOL_VERSION},
        "brief": brief,
        "project": project,
        "snapshot": {
            "repository": catalog["source"]["repository"],
            "upstream_version": catalog["source"]["upstream_version"],
            "commit": catalog["source"]["commit"],
            "snapshot_date": catalog["source"]["snapshot_date"],
            "license": catalog["source"]["license"],
        },
        "job": job_block,
        "direction": {
            "mode": direction_mode,
            "seed": shortlist["seed"],
            "genre_filter": shortlist["genre_filter"],
            "excluded": shortlist["excluded"],
            "match_mode": shortlist["mode"],
            "custom_allowed": True,
            "custom_note": "Pass --pick custom to drop themes: no theme recipe, only the Floor, gates and a direction drawn from the brief.",
            "shortlist": [dict(_theme_brief(p["theme"]), score=p["score"], matched_keywords=p["matched_keywords"], rank=p["rank"])
                          for p in shortlist["picks"]],
            "selected_theme": selected_theme,
        },
        "ask_once": ask_once,
        "preflight": preflight,
        "shape_reference": {
            "instruction": "Write the page first, then name its shape from these 21 macrostructures; do not pick a shape before writing.",
            "macrostructures": shape_reference,
        },
        "gates": gates_block,
        "next_steps": [
            "Run the pre-flight checks and ask the four questions once.",
            "If direction mode is shortlist_awaiting_pick, choose a candidate slug or custom, then re-run with --pick.",
            "Build the hero first and make headline, lede, primary action and the visual focal point visible at 1280x800 without scrolling.",
            "Write a /* Hallmark ... */ comment as the first non-empty CSS line (only @charset may precede it) and keep colors, fonts and spacing in tokens.",
            "Run the static audit: python scripts/audit.py <page-dir> --strict. Fix every Floor finding; waive Reflex only on the record.",
            "Run render-dependent checks (contrast, 320-1920 wrapping, 900px density, hero fold, sloplint --render) in a real browser before shipping.",
            "Send the result to a fresh-context reviewer for the hero review and the finish review.",
        ],
        "audit_hint": "python scripts/audit.py <path> --strict",
        "warnings": warnings,
        "limits": [
            "This plan is a grounded checklist, not a finished page and not an official Hallmark artifact.",
            "The 50 themes are material recipes: tokens, do-nots and build hints. The upstream screenshot per theme is not bundled.",
            "The 755 photo records are metadata only; no images are bundled and attribution stays the builder's duty.",
            "Static audit cannot judge contrast, rendered line length, fold visibility or inventiveness; those stay render/reviewer work.",
        ],
    }
    return plan


def _fmt_display(display):
    if isinstance(display, dict):
        return "%s (%s)" % (display.get("face", ""), display.get("class", ""))
    return str(display)


def _fmt_paper(paper):
    if isinstance(paper, dict):
        return "%s / L%s / hue %s" % (paper.get("band", ""), paper.get("L", ""), paper.get("hue", ""))
    return str(paper)


def _fmt_accent(accent):
    if isinstance(accent, dict):
        return "%s / hue %s" % (accent.get("band", ""), accent.get("hue", ""))
    return str(accent)


def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def render_markdown(plan):
    lines = []
    title = plan["project"] or plan["brief"][:48]
    lines.append("# Anti-Slop Design Plan — %s" % title)
    lines.append("")
    lines.append("> Brief: %s" % plan["brief"])
    lines.append(">")
    lines.append("> Snapshot: %s @ %s (%s, %s) · tool %s" % (
        plan["snapshot"]["repository"], plan["snapshot"]["commit"][:12], plan["snapshot"]["snapshot_date"],
        plan["snapshot"]["license"], plan["tool"]["version"]))
    lines.append("")

    job = plan["job"]
    lines.append("## 1. The job")
    lines.append("")
    lines.append("**%s** — %s (inferred: %s)" % (job["slug"], job["title"], "yes" if job["inferred"] else "no"))
    lines.append("")
    lines.append("| Field | What the page does |")
    lines.append("|---|---|")
    lines.append("| Action | %s |" % _cell(job["action"]))
    lines.append("| Sections | %s |" % _cell(job["sections"]))
    lines.append("| Ends | %s |" % _cell(job["ends"]))
    lines.append("")
    lines.append("Source: %s" % job["ref"])
    lines.append("")

    lines.append("## 2. Ask once (four questions)")
    lines.append("")
    lines.append("| Question | Answer on record | Rule |")
    lines.append("|---|---|---|")
    for item in plan["ask_once"]:
        answer = item["answer"] if item["answer"] not in (None, "") else "— ask"
        lines.append("| %s | %s | %s |" % (_cell(item["question"]), _cell(answer), _cell(item["rule"])))
    lines.append("")

    lines.append("## 3. Pre-flight")
    lines.append("")
    for item in plan["preflight"]:
        lines.append("- **%s** — %s" % (item["id"], item["prompt"]))
    lines.append("")

    direction = plan["direction"]
    lines.append("## 4. Direction")
    lines.append("")
    lines.append("Mode: **%s** · match mode: **%s** · seed: %s%s" % (
        direction["mode"], direction["match_mode"], direction["seed"],
        " · genre filter: " + direction["genre_filter"] if direction["genre_filter"] else ""))
    lines.append("")
    if direction["excluded"]:
        lines.append("Excluded themes: %s" % ", ".join(direction["excluded"]))
        lines.append("")
    lines.append("### Candidates (%d)" % len(direction["shortlist"]))
    lines.append("")
    lines.append("| # | Theme | Genre | Posture | Display | Paper | Accent | Score | Material |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for item in direction["shortlist"]:
        lines.append("| %s | %s (%s) | %s | %s | %s | %s | %s | %s | %s |" % (
            item["rank"], _cell(item["name"]), item["slug"], item["genre"], item["posture"],
            _cell(_fmt_display(item["display"])), _cell(_fmt_paper(item["paper"])),
            _cell(_fmt_accent(item["accent"])), item["score"], _cell(item["material"])))
    lines.append("")
    for item in direction["shortlist"]:
        matched = ", ".join(item["matched_keywords"]) if item["matched_keywords"] else "none (dealt by seed)"
        lines.append("- **%s** keywords matched: %s · ref %s" % (item["slug"], matched, item["ref"]))
    lines.append("")
    selected = direction["selected_theme"]
    if selected:
        lines.append("### Selected theme: %s" % selected["name"])
        lines.append("")
        lines.append("**Material:** %s" % selected["material"])
        lines.append("")
        lines.append("- Display: %s" % _fmt_display(selected["display"]))
        lines.append("- Paper: %s" % _fmt_paper(selected["paper"]))
        lines.append("- Accent: %s" % _fmt_accent(selected["accent"]))
        lines.append("- Photo register: %s" % (selected.get("photo") or "—"))
        lines.append("- Pictured shapes: %s" % (selected.get("pictured") or "—"))
        lines.append("- Tokens and notes source: %s" % selected["ref"])
        lines.append("")
        lines.append("Tokens:")
        lines.append("")
        lines.append(FENCE + "css")
        lines.append(selected["tokens_css"])
        lines.append(FENCE)
        lines.append("")
        lines.append("Do-nots:")
        lines.append("")
        lines.append(selected["do_nots"])
        lines.append("")
        lines.append("Build hint:")
        lines.append("")
        lines.append(selected["build_hint"])
        lines.append("")
    elif direction["mode"] == "custom":
        lines.append("### Custom direction")
        lines.append("")
        lines.append("Themes dropped. Build from the brief under the Floor and gates; find one idea only this product has and let it run the page.")
        lines.append("")
    else:
        lines.append("### Awaiting a pick")
        lines.append("")
        lines.append("Choose one candidate slug (or custom), then re-run with %s--pick <slug>%s to load its tokens, do-nots and build hint." % (BT, BT))
        lines.append("")

    lines.append("## 5. Shape reference (write first, name after)")
    lines.append("")
    lines.append("| # | Macrostructure | What it is for |")
    lines.append("|---|---|---|")
    for index, macro in enumerate(plan["shape_reference"]["macrostructures"], start=1):
        lines.append("| %02d | %s | %s |" % (index, _cell(macro["title"]), _cell(macro["summary"])))
    lines.append("")

    gates = plan["gates"]
    lines.append("## 6. Gates")
    lines.append("")
    lines.append("### Floor (never waive) — %d" % len(gates["floor"]))
    lines.append("")
    lines.append("| ID | Section | Tell | Fix |")
    lines.append("|---|---|---|---|")
    for gate in gates["floor"]:
        lines.append("| %s | %s | %s | %s |" % (gate["id"], gate["section"], _cell(gate["tell"]), _cell(gate["fix"])))
    lines.append("")
    lines.append("### Reflex (default; waive only on the record) — %d" % len(gates["reflex"]))
    lines.append("")
    lines.append("| ID | Section | Tell | Fix |")
    lines.append("|---|---|---|---|")
    for gate in gates["reflex"]:
        lines.append("| %s | %s | %s | %s |" % (gate["id"], gate["section"], _cell(gate["tell"]), _cell(gate["fix"])))
    lines.append("")
    for gate in gates["ledger"]:
        lines.append("### Ledger — %s" % gate["id"])
        lines.append("")
        lines.append("%s → %s" % (gate["tell"], gate["fix"]))
        lines.append("")

    lines.append("### Pre-emit critique (six axes)")
    lines.append("")
    lines.append("| Axis | 3 | 5 |")
    lines.append("|---|---|---|")
    for axis in gates["critique_axes"]:
        lines.append("| **%s** %s | %s | %s |" % (axis["id"], axis["name"], _cell(axis["score3"]), _cell(axis["score5"])))
    lines.append("")
    lines.append("Stamp the first non-empty line of CSS (only @charset may precede it):")
    lines.append("")
    lines.append(FENCE + "css")
    lines.append(gates["stamp"]["template"])
    lines.append(FENCE)
    lines.append("")
    for rule in gates["stamp"]["rules"]:
        lines.append("- " + rule)
    lines.append("")

    lines.append("### Finish checks (F1–F26; report and answer, never block)")
    lines.append("")
    for item in gates["finish_checks"]:
        lines.append("- **%s** %s" % (item["id"], item["text"]))
    lines.append("")

    lines.append("## 7. Next steps")
    lines.append("")
    for index, step in enumerate(plan["next_steps"], start=1):
        lines.append("%d. %s" % (index, step))
    lines.append("")

    if plan["warnings"]:
        lines.append("## 8. Warnings")
        lines.append("")
        for warning in plan["warnings"]:
            lines.append("- **%s** — %s" % (warning["code"], warning["message"]))
        lines.append("")

    lines.append("## Limits")
    lines.append("")
    for limit in plan["limits"]:
        lines.append("- " + limit)
    lines.append("")
    return "\n".join(lines)


def _write_outputs(outputs, force=False):
    targets = []
    seen = set()
    for path, text in outputs.items():
        target = Path(path)
        if not target.name:
            raise PlanError("output path must name a file: %s" % path)
        key = os.path.normcase(str(target.resolve(strict=False)))
        if key in seen:
            raise PlanError("two outputs resolve to the same path: %s" % path)
        seen.add(key)
        if target.exists() and target.is_dir():
            raise PlanError("output path is a directory: %s" % path)
        if target.exists() and not force:
            raise PlanError("output exists (pass --force to overwrite): %s" % path)
        if target.parent.exists() and not target.parent.is_dir():
            raise PlanError("output parent is not a directory: %s" % target.parent)
        targets.append((target, text))

    created_dirs = []
    try:
        for target, _ in targets:
            if not target.parent.exists():
                missing = []
                cursor = target.parent
                while not cursor.exists():
                    missing.append(cursor)
                    if cursor.parent == cursor:
                        break
                    cursor = cursor.parent
                target.parent.mkdir(parents=True)
                for directory in missing:
                    if directory not in created_dirs:
                        created_dirs.append(directory)
    except OSError as exc:
        for directory in sorted(created_dirs, key=lambda path: len(path.parts), reverse=True):
            try:
                if directory.exists() and not any(directory.iterdir()):
                    directory.rmdir()
            except OSError:
                pass
        raise PlanError("cannot create output directory %s: %s" % (target.parent, exc)) from exc

    staged = []
    backups = {}
    replaced = []
    try:
        for index, (target, text) in enumerate(targets):
            fd, tmp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=str(target.parent))
            os.close(fd)
            tmp = Path(tmp_name)
            staged.append((tmp, target))
            with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
        for target, _ in targets:
            if target.exists():
                backups[target] = target.read_bytes()
        for tmp, target in staged:
            os.replace(tmp, target)
            replaced.append(target)
    except OSError as exc:
        rollback_errors = []
        for target in reversed(replaced):
            restore = None
            try:
                if target in backups:
                    fd, restore_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".restore", dir=str(target.parent))
                    os.close(fd)
                    restore = Path(restore_name)
                    with open(restore, "wb") as handle:
                        handle.write(backups[target])
                    os.replace(restore, target)
                elif target.exists():
                    target.unlink()
            except OSError as rollback_exc:
                rollback_errors.append("%s (%s)" % (target, rollback_exc))
                if restore is not None:
                    try:
                        if restore.exists():
                            restore.unlink()
                    except OSError:
                        pass
        for tmp, _ in staged:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
        for directory in sorted(created_dirs, key=lambda path: len(path.parts), reverse=True):
            try:
                if directory.exists() and not any(directory.iterdir()):
                    directory.rmdir()
            except OSError:
                pass
        message = "failed to write outputs: %s" % exc
        if rollback_errors:
            message += "; rollback incomplete, manual recovery needed for: " + "; ".join(rollback_errors)
        raise PlanError(message) from exc
    return [str(target) for target, _ in targets]


def _reconfigure_stdout():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def main(argv=None) -> int:
    _reconfigure_stdout()
    parser = argparse.ArgumentParser(description="Build a grounded anti-slop design plan.")
    parser.add_argument("brief", nargs="+", help="what the page must do / who it is for")
    parser.add_argument("--job", choices=cat.JOB_SLUGS, help="override the inferred job")
    parser.add_argument("--genre", choices=cat.GENRE_SLUGS, help="restrict candidate themes to one genre")
    parser.add_argument("--seed", default="0", help="deterministic tie-break seed for theme dealing")
    parser.add_argument("--limit", type=int, default=3, help="number of theme candidates (1-50)")
    parser.add_argument("--project", default=None, help="project name recorded in the plan")
    parser.add_argument("--audience", default=None, help="audience answer recorded in the plan")
    parser.add_argument("--tone", default=None, help="tone answer recorded in the plan")
    parser.add_argument("--pick", default=None, help="theme slug to finalize, or 'custom'")
    parser.add_argument("--exclude", default="", help="comma-separated theme slugs to avoid repeating")
    parser.add_argument("--out", default=None, help="write plan JSON to this path")
    parser.add_argument("--md", default=None, help="write plan Markdown to this path")
    parser.add_argument("--format", choices=("md", "json"), default="md", help="stdout format when no output paths are given")
    parser.add_argument("--force", action="store_true", help="overwrite existing output files")
    args = parser.parse_args(argv)

    try:
        catalog = cat.load_catalog(cat.ROOT)
        exclude = [item.strip() for item in args.exclude.split(",") if item.strip()]
        plan = build_plan(
            " ".join(args.brief), catalog, job=args.job, genre=args.genre, seed=args.seed,
            limit=args.limit, project=args.project, audience=args.audience, tone=args.tone,
            pick=args.pick, exclude=exclude,
        )
        json_text = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
        md_text = render_markdown(plan)
        if args.out and args.md and Path(args.out).resolve(strict=False) == Path(args.md).resolve(strict=False):
            raise PlanError("--out and --md resolve to the same path: %s" % args.out)
        outputs = {}
        if args.out:
            outputs[args.out] = json_text
        if args.md:
            outputs[args.md] = md_text
        if outputs:
            written = _write_outputs(outputs, force=args.force)
            print("PLAN OK: job=%s direction=%s theme=%s wrote=%s" % (
                plan["job"]["slug"], plan["direction"]["mode"],
                (plan["direction"]["selected_theme"] or {}).get("slug", "-"), ", ".join(written)))
        else:
            if args.format == "json":
                sys.stdout.write(json_text)
            else:
                sys.stdout.write(md_text)
    except (cat.CatalogError, PlanError) as exc:
        print("PLAN ERROR: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
