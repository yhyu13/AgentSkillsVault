#!/usr/bin/env python3
"""Build aggregated skill hubs (front door) from the curated vault.

The vault stays the source of truth for leaf skills. This script assigns every
SKILL/**/SKILL.md leaf to exactly one primary hub, emits one installable
SKILL.md per hub, and returns a non-zero exit code if any leaf is orphaned or
assigned twice.
"""
from __future__ import annotations

import argparse
import json
import re
try:
    import yaml
except ImportError:
    yaml = None
import shutil
import sys
from collections import Counter
from pathlib import Path


HUBS = [
    {
        "id": "hub-video-code",
        "title": "Code-to-video and motion graphics",
        "description": "Code-to-video, motion graphics, explainers, Remotion, Manim, HyperFrames, HTML/CSS animation, prompt-to-video. Use for programmable or generated video. Not for editing existing footage (hub-video-edit) or 3D asset scenes (hub-video-3d).",
        "use_when": "The user wants an explainer video, animated charts, or video generated from Remotion, code, HTML, prompts, or slides.",
        "not_for": "Editing existing footage, repacking long videos, or building 3D asset scenes.",
        "include": [r"video/(manim|remotion|hyperframes|optimize-web-animations|video-to-superprompt|video-to-deck-reel|h3-seedance|opus-video|lemo-opuscar|ai-video-production|anidoodle|guizang-product-video-skill|motion-showreel)", r"design/video-production"],
    },
    {
        "id": "hub-video-3d",
        "title": "3D video scenes and asset looks",
        "description": "3D video scenes, underwater/sky/terrain worlds, volumetric lighting, materials, water, sky, textures, camera tours, Three.js/Blender looks. Use for a 3D visual built for video. Not for game 3D assets (hub-game-cg) or 2D motion graphics (hub-video-code).",
        "use_when": "The deliverable is a procedural 3D flythrough, Three.js forest/terrain tour, scene, material look, or animation for video.",
        "not_for": "Game systems, gameplay logic, or 2D code-to-video edits.",
        "include": [r"video/3d-"],
    },
    {
        "id": "hub-video-edit",
        "title": "Video editing, repacking, and showreels",
        "description": "Video editing, repacking, course/film cut-downs, showreels, subtitles, TTS, ffmpeg, briefs, audits, and long-to-short workflows. Use for existing footage or a finished video workflow. Not for code-generated motion graphics (hub-video-code).",
        "use_when": "The user has footage or a video brief and needs edit, repack, subtitle, voice, or showreel work.",
        "not_for": "Generating a new 3D scene or a code-driven motion graphic.",
        "default_for": ["video"],
    },
    {
        "id": "hub-game-ue",
        "title": "Unreal Engine and RenderDoc",
        "description": "Unreal Engine, UE MCP, RenderDoc capture, UE shaders, engine project setup, and UE specialist roles. Use for UE editor, blueprint/C++, shader, or capture work. Not for H5/Phaser games (hub-game-h5) or Blender asset creation (hub-game-cg).",
        "use_when": "The project runs in Unreal Engine or needs UE-specific debugging, capture, or production roles.",
        "not_for": "Web/HTML games, Go servers, or generic Blender modeling.",
        "include": [r"game-dev/(ue|unreal|engine-project)", r"agents/colleague-ue"],
    },
    {
        "id": "hub-game-h5",
        "title": "H5, HTML, and Phaser games",
        "description": "H5/HTML5 games, Phaser, single-file HTML games, web game prototypes, grid logic, platformer/tower-defense/top-down patterns, and web game testing. Use for browser games. Not for UE (hub-game-ue) or 3D asset production (hub-game-cg).",
        "use_when": "The game runs in a browser and can be built with HTML, Canvas, Phaser, or a tiny web runtime.",
        "not_for": "Native engine projects, heavy 3D art pipelines, or backend-only servers.",
        "include": [r"game-dev/(single-file-html-game|phaser|webapp-testing|game-grid|game-platformer|game-tower-defense|game-top-down|game-ui-heavy|cat-game|game-template|game-archetype|game-proto-validation|game-build-verification|game-debug)"],
    },
    {
        "id": "hub-game-cg",
        "title": "Game CG, Blender, 3D art, and audio",
        "description": "Game CG, Blender, 3D modeling, game 3D environment, sculpting, rigging, UV, texture, hard-surface, lighting, rendering, VFX, animation, audio, procedural scenes. Use for game art/CG assets. Not for H5 gameplay (hub-game-h5) or GDD/design docs (hub-game-design).",
        "use_when": "The task is game art, 3D/CG production, animation, VFX, lighting, or audio asset creation.",
        "not_for": "Gameplay code, GDD/production planning, or marketing video editing.",
        "include": [r"game-dev/(3d|ai-3d|blender|animation|rigging|retopology|texture|sculpting|hard-surface|environment-artist|prop-artist|lighting|rendering|compositing|vfx|geometry-nodes|hair-groom|physics-sim|procedural|three-|reference-to-playable|collision-proxy|uv-workflow|lod-pipeline|scene-assembly|game-art-director|game-asset-art|game-audio|horror-style)"],
    },
    {
        "id": "hub-game-design",
        "title": "Game design, production, QA, and live ops",
        "description": "Game GDD, one-page GDD, game plan, production plan, design strategy, live ops, QA, release, studio leadership, technical design docs, AI behavior trees. Use for game planning. Not for UE (hub-game-ue), H5 code (hub-game-h5), or CG assets (hub-game-cg).",
        "use_when": "The user needs game design, production planning, QA, release, or live-ops work.",
        "not_for": "Hands-on UE/H5 implementation or 3D asset creation.",
        "default_for": ["game-dev"],
    },
    {
        "id": "hub-design-ui",
        "title": "UI/UX, web interfaces, and visual taste",
        "description": "UI/UX design, web interfaces, Linear-style UI, anti-slop design gates, prototypes, visual feedback, and design systems. Use for product or web UI design. Not for slide decks (hub-design-presentation) or standalone illustrations (hub-design-visual).",
        "use_when": "The task is interface design, UX critique, prototype polish, or a design system.",
        "not_for": "Presentation decks, document formats, or generative video.",
        "include": [r"design/(uiux|linear-style|anti-slop|huashu|web-prototype|uiverse|doubaofeishu|taste-redesign|taste-stitch|edithere|ui-mockups)", r"video/make-interfaces-feel-better"],
    },
    {
        "id": "hub-design-presentation",
        "title": "Slides, decks, and branded documents",
        "description": "Slides, PPT/PPTX, HTML decks, pitch decks, presentation design, brand-docx/xlsx/pptx, and kiosk decks. Use for a presentation or deck. Not for general Word/PDF files (hub-content-docs) or UI design (hub-design-ui).",
        "use_when": "The user needs slides, a pitch deck, a presentation, or a branded document set.",
        "not_for": "General document conversion, code, or web UI.",
        "include": [r"(design|content|management)/(ppt|pptx|brand-pptx|brand-docx|brand-xlsx|html-ppt|presentation-skill|opendeck|stageshow|slideshow|hands-on-deck|booth-kiosk-deck|pitch-book|hackathon-pitch)"],
    },
    {
        "id": "hub-design-visual",
        "title": "Visual design, illustration, and image direction",
        "description": "Visual design, anatomy, explainer visuals, visual learning, image direction, brand kits, mockups, and illustration systems. Use for a visual artifact that is not UI or slides. Not for UI/UX (hub-design-ui) or video (hub-video-code).",
        "use_when": "The deliverable is an illustration, visual explanation, image system, brand kit, or art direction.",
        "not_for": "Product UI, slide decks, or video editing.",
        "default_for": ["design"],
    },
    {
        "id": "hub-content-docs",
        "title": "Documents, PDF, Excel, and office files",
        "description": "DOCX, PDF, Excel hygiene, office file conversion, Feishu/KDocs documents, spreadsheets, and document QA. Use for document or spreadsheet work. Not for slides (hub-design-presentation) or long-form social writing (hub-content-writing).",
        "use_when": "The user needs Word/PDF/Excel/Feishu document creation, cleanup, or conversion.",
        "not_for": "Slides, video, or code tasks.",
        "include": [r"content/(docx|pdf|excel-hygiene)", r"devops/feishu-kdocs-cli"],
    },
    {
        "id": "hub-content-media",
        "title": "AI image/video assets and browser capture",
        "description": "AI image/video asset generation, image controls, browser capture, hyperframes assets, and visual media sourcing. Use for generated media assets. Not for editing footage (hub-video-edit) or building UI (hub-design-ui).",
        "use_when": "The task is generating or collecting image/video assets for another deliverable.",
        "not_for": "Full video editing, 3D modeling, or code tasks.",
        "include": [r"content/(aigc|agent-browser|hyperframes)", r"video/(aura-asset-images|unsplash-asset-images)"],
    },
    {
        "id": "hub-content-writing",
        "title": "Writing, repurposing, and content strategy",
        "description": "Long-form writing, blog-to-social repurposing, Chinese style craft, technical posts, newsletters, content strategy, and personal writing voice. Use for copy or content. Not for formal office documents (hub-content-docs) or decks (hub-design-presentation).",
        "use_when": "The user wants an article, post, rewrite, content system, or writing critique.",
        "not_for": "Word/PDF conversion, slide decks, or code changes.",
        "include": [r"video/html-to-interaction-prompts"], "default_for": ["content", "writing"],
    },
    {
        "id": "hub-software-core",
        "title": "Software engineering: code, debug, test, ship",
        "description": "Coding, debugging, code review, architecture, TDD, implementation, verification, Git worktrees, handoff, shipping. 修复失败测试、代码审查. Use for writing or fixing code. Not for planning/prompt refactors (hub-software-planning) or agent design (hub-agents).",
        "use_when": "The user wants code implemented, debugged, reviewed, tested, or shipped.",
        "not_for": "Pure writing, strategy, or prompt/spec planning without code.",
        "include": [r"software-development/(diagnosing|systematic|code-review|codebase|domain-modeling|receiving-code|software-dev-loop|using-git|improve-codebase|journey|prototype|tdd|verification-before|implement|resolving-merge|handoff|pstack|deep-learning-experiment|ai-coding-pilot|software-factory|apk-ndk|technical-research-analysis|stream-moderation)", r"video/(iterate-until-verified|audit-verify-explain-grade-5)"],
    },
    {
        "id": "hub-agents",
        "title": "Agent systems, skills, and orchestration",
        "description": "Agent loops, guardrails, review capacity, harness slimming, repo governance, skill inspection/distillation, self-improvement, and multi-agent coordination. Use to design or improve agents and skills. Not for app code (hub-software-core).",
        "use_when": "The task is agent architecture, skill maintenance, orchestration, or agent quality.",
        "not_for": "Application feature work, game code, or writing tasks.",
        "include": [r"software-development/(multi-agent-repo-governance|skill-inspector|skill-distill|skillopt-sleep|self-improvement|plugin-capability-brief)", r"video/(article-prompts-to-skills|web-technique-to-skill)"],
        "default_for": ["agents"],
    },
    {
        "id": "hub-software-planning",
        "title": "Specs, prompts, research, and decisions before code",
        "description": "Spec writing, prompt refactoring, rewrite rough request into executable prompt, prompt-pro, brainstorming, grilling, wayfinding, tickets, triage, truth-seeking research. Use before implementation or when requirements are unclear. Not for direct code changes (hub-software-core).",
        "use_when": "The user needs a spec, prompt, plan, research note, or structured decision before building.",
        "not_for": "Already-scoped implementation, debugging, or deployment.",
        "default_for": ["software-development"],
    },
    {
        "id": "hub-strategy",
        "title": "Business strategy, finance, and decision analysis",
        "description": "Business strategy, finance, valuation, deal structuring, market/sector analysis, executive advisors, company styles, and decision critique. Use for strategy/finance questions. Not for team execution rituals (hub-execution) or personal wellbeing (hub-wellbeing).",
        "use_when": "The user asks for strategy, valuation, finance, market analysis, or a high-stakes decision.",
        "not_for": "Weekly reports, meeting notes, or game design.",
        "include": [r"management/(cofounder|private-club|bezos|renzhengfei|zhangyiming|protracted|mass-line|spark|criticism|contradiction|investigation|comparable|sector|pitch-book|deal-|dcf|lbo|earnings|finance|hgb|ifrs|revenue|lease|precedent|style-|industry-analysis|doubaofeishu_industry-analysis)"],
    },
    {
        "id": "hub-wellbeing",
        "title": "Wellbeing, attention, and learning practice",
        "description": "Anxiety regulation, compulsion plans, attention and habit design, deliberate practice, identity work, and gamified family learning. Use for personal regulation or learning practice. Not for business strategy (hub-strategy) or game production (hub-game-design).",
        "use_when": "The user wants help with wellbeing, focus, habits, or learning practice.",
        "not_for": "Company strategy, code, or game production.",
        "include": [r"(management|content|knowledge-vault)/(huberman|anxiety|practice-cognition|deliberate|identity-deconstruction|family-edu|game-anything-learning|arming-thought)"],
    },
    {
        "id": "hub-execution",
        "title": "Team execution, management, and reports",
        "description": "Project planning, management loops, one-on-ones, performance reviews, weekly reports, meeting summaries, process design, proposals, and PRDs. Use for team execution. Not for strategy/finance (hub-strategy) or code (hub-software-core).",
        "use_when": "The user needs a one-on-one, performance review plan, weekly report, project planning, management process, or team coordination.",
        "not_for": "Valuation, market strategy, or personal wellbeing.",
        "include": [r"content/okr-planner"],
        "default_for": ["management"],
    },
    {
        "id": "hub-devops",
        "title": "Observability, Grafana, and incident response",
        "description": "Grafana, Prometheus, Loki, Tempo, Mimir, Alloy, OpenTelemetry, alerting, cardinality, dashboards, profiling, and incident investigations. Use for observability or production monitoring. Not for Feishu docs (hub-content-docs) or code features (hub-software-core).",
        "use_when": "The task is monitoring, observability, dashboards, alerts, or incident diagnosis.",
        "not_for": "Application feature code, document conversion, or strategy.",
        "default_for": ["devops"],
    },
    {
        "id": "hub-knowledge",
        "title": "Knowledge vaults and research synthesis",
        "description": "Turning analyses/books/files into durable notes, graph knowledge, growing research wikis, and a filesystem system of record. Use to capture or synthesize knowledge. Not for one-off chat answers or code (hub-software-core).",
        "use_when": "The user wants durable notes, a knowledge graph, or a research wiki.",
        "not_for": "Temporary brainstorming or application code.",
        "default_for": ["knowledge-vault"],
    },
    {
        "id": "hub-math-data",
        "title": "Mathematics, proofs, and data reasoning",
        "description": "Rigorous proofs, neural-manifold geometry, mathematical modeling, and data reasoning. Use for math or proof-heavy analysis. Not for business finance (hub-strategy) or routine spreadsheet cleanup (hub-content-docs).",
        "use_when": "The task needs mathematical reasoning, proof checking, or data/model analysis.",
        "not_for": "Office spreadsheet formatting, valuation, or code implementation.",
        "default_for": ["math"],
    },
]

GAPS = [
    {
        "id": "hub-game-server-go",
        "title": "Game server / Go backend (gap)",
        "note": "No dedicated Go gameplay-server skill exists in the vault. Route server architecture to hub-software-core until a reviewed game-server-go leaf is added.",
    }
]

EXTERNAL_ROUTES = {
    "hub-video-code": [
        {
            "name": "mg-code-to-video",
            "path": "~/.agents/skills/mg-code-to-video/SKILL.md",
            "trigger": "Code-rendered motion-graphics short film; 15 MG styles, exact text/numbers, deterministic re-render. External skill: route only if installed.",
        }
    ]
}

# Leaf skills that live in another hub's main table but are also valid routes for
# this hub. Kept as a cross-reference (the leaf stays assigned to its owner hub).
RELATED_ROUTES = {
    "hub-video-3d": ["three-procedural-scenes", "three-clay-scenes"],
    "hub-video-code": ["hyperframes"],
}


def parse_frontmatter(path: Path) -> tuple[str, str]:
    # Deliberately no PyYAML: CI does not install it, and using it locally but
    # falling back to regex on CI made generated hubs differ between the two.
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    frontmatter = match.group(1) if match else ""
    name_match = re.search(r'^name:\s*["\']?(.+?)["\']?\s*$', frontmatter, re.M)
    desc_match = re.search(r"^description:\s*(.*?)(?=\n[A-Za-z_][A-Za-z0-9_-]*:|\Z)", frontmatter, re.M | re.S)
    name = name_match.group(1).strip() if name_match else path.parent.name
    desc = desc_match.group(1).strip().strip('"').strip("'") if desc_match else ""
    desc = re.sub(r'^[>|][-+]?\s*', '', desc).strip()
    desc = re.sub(r'\s+', ' ', desc)
    return name, desc


def first_sentence(text: str, limit: int = 100) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""
    sentence = re.split(r"(?<=[.!?。！？])\s+", text)[0]
    return sentence[:limit].rstrip()


def submodule_paths(vault: Path) -> list[str]:
    gm = vault / ".gitmodules"
    if not gm.exists():
        return []
    out = []
    for line in gm.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.startswith("path") and "=" in s:
            out.append(s.split("=", 1)[1].strip().replace("\\", "/").strip("/"))
    return out


def scan_leaves(vault: Path) -> list[dict]:
    leaves = []
    subs = submodule_paths(vault)
    for md in sorted((vault / "SKILL").rglob("SKILL.md")):
        vpath = md.relative_to(vault).as_posix()
        if any(vpath == s or vpath.startswith(s + "/") for s in subs):
            # A skill directory that is itself a git submodule: CI checkouts do
            # not initialise submodules, so including it makes the generated
            # catalog differ between local and CI. Keep hubs deterministic.
            continue
        rel = md.relative_to(vault / "SKILL")
        tier_idx = next((i for i, part in enumerate(rel.parts) if part.startswith("tier")), None)
        # Only canonical leaves: SKILL/<cat>/tier<N>/<leaf>/SKILL.md. Nested
        # payload skills (e.g. <leaf>/skills/<sub>/SKILL.md) are payload, not peers.
        if tier_idx is None or tier_idx == 0 or len(rel.parts) != tier_idx + 3:
            continue
        category, band = rel.parts[tier_idx - 1], rel.parts[tier_idx]
        name, desc = parse_frontmatter(md)
        leaves.append({
            "name": name,
            "category": category,
            "band": band,
            "path": md.relative_to(vault).as_posix(),
            "description": desc,
            "trigger": first_sentence(desc),
        })
    return leaves


def assign_hubs(leaves: list[dict]) -> tuple[dict[str, list[dict]], list[str]]:
    routes: dict[str, list[dict]] = {hub["id"]: [] for hub in HUBS}
    errors = []
    assigned = {}
    for leaf in leaves:
        key = f"{leaf['category']}/{leaf['name']}"
        path_key = leaf["path"]
        target = None
        for hub in HUBS:
            if any(re.search(pattern, key, re.I) for pattern in hub.get("include", [])):
                target = hub["id"]
                break
        if target is None:
            for hub in HUBS:
                if leaf["category"] in hub.get("default_for", []):
                    target = hub["id"]
                    break
        if target is None:
            errors.append(f"orphan: {key} ({leaf['path']})")
            continue
        if path_key in assigned:
            errors.append(f"duplicate: {path_key} -> {assigned[path_key]} and {target}")
            continue
        assigned[path_key] = target
        routes[target].append(leaf)
    for hub in HUBS:
        if not routes[hub["id"]]:
            errors.append(f"empty hub: {hub['id']}")
    return routes, errors


def render_hub(hub: dict, leaves: list[dict], related: list[dict] | None = None) -> str:
    lines = [
        "---",
        f"name: {hub['id']}",
        f"description: {hub['description']}",
        "version: 1.0.0",
        "---",
        "",
        f"# {hub['title']}",
        "",
        "## Use when",
        hub["use_when"],
        "",
        "## Do not use for",
        hub["not_for"],
        "",
        "## How to route",
        "MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.",
        "",
        f"Leaf count: {len(leaves)}",
        "",
        "| Leaf skill | Vault path | Trigger |",
        "|---|---|---|",
    ]
    name_counts = Counter(leaf["name"] for leaf in leaves)
    for leaf in sorted(leaves, key=lambda x: x["name"]):
        trigger = leaf["trigger"].replace("|", "/").replace("\n", " ")
        display = leaf["name"]
        if name_counts[leaf["name"]] > 1:
            tail = "/".join(leaf["path"].split("/")[-3:-1])
            display = leaf["name"] + " [" + tail + "]"
        lines.append("| <code>" + display + "</code> | <code>" + leaf["path"] + "</code> | " + trigger + " |")
    if related:
        lines.append("")
        lines.append("### Related leaves (owned by another hub; open only when the task needs them)")
        lines.append("")
        lines.append("| Leaf skill | Vault path | Trigger |")
        lines.append("|---|---|---|")
        for leaf in sorted(related, key=lambda x: x["name"]):
            trigger = leaf["trigger"].replace("|", "/").replace("\n", " ")
            lines.append("| <code>" + leaf["name"] + "</code> | <code>" + leaf["path"] + "</code> | " + trigger + " |")
    ext = EXTERNAL_ROUTES.get(hub["id"], [])
    if ext:
        lines.append("")
        lines.append("### External routes (optional; present only if installed)")
        lines.append("")
        lines.append("| Leaf skill | Path | Trigger |")
        lines.append("|---|---|---|")
        for item in ext:
            lines.append(f"| <code>{item['name']}</code> | <code>{item['path']}</code> | {item['trigger']} |")
    lines.append("")
    lines.append("## Escalate")
    lines.append("If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.")
    lines.append("")
    lines.append("## Gaps")
    if hub["id"] in ("hub-game-design", "hub-software-core"):
        lines.append("- Go game-server coverage is not in the vault yet; route backend/server architecture to <code>hub-software-core</code> until a reviewed <code>game-server-go</code> leaf exists.")
    else:
        lines.append("- None recorded for this hub.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vault", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--preview-store", default=None)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    vault = Path(args.vault).resolve()
    out_dir = Path(args.out_dir) if args.out_dir else vault / "docs" / "skill-consolidation"
    preview_store = Path(args.preview_store) if args.preview_store else vault / "docs" / "skill-consolidation" / "preview-store"
    hubs_dir = out_dir / "hubs"

    leaves = scan_leaves(vault)
    routes, errors = assign_hubs(leaves)
    by_name: dict[str, list[dict]] = {}
    for leaf in leaves:
        by_name.setdefault(leaf["name"], []).append(leaf)
    related_by_hub: dict[str, list[dict]] = {}
    for hub in HUBS:
        items = []
        for name in RELATED_ROUTES.get(hub["id"], []):
            matches = by_name.get(name, [])
            if len(matches) != 1:
                errors.append(f"related leaf {name}: expected 1 match, found {len(matches)}")
            else:
                items.append(matches[0])
        related_by_hub[hub["id"]] = items

    listing_lines = []
    for hub in HUBS:
        listing_lines.append(f"- {hub['id']}: {hub['description']}")
    listing_chars = sum(len(line) + 1 for line in listing_lines)
    max_desc = max(len(hub["description"]) for hub in HUBS)

    if errors:
        for error in errors:
            print(f"ERROR {error}", file=sys.stderr)
        return 1
    if listing_chars > 7200:
        print(f"ERROR hub listing {listing_chars} chars exceeds 7,200 char budget", file=sys.stderr)
        return 1
    if max_desc > 280:
        print(f"ERROR hub description {max_desc} chars exceeds 280 limit", file=sys.stderr)
        return 1

    if hubs_dir.exists():
        shutil.rmtree(hubs_dir)
    hubs_dir.mkdir(parents=True, exist_ok=True)
    for hub in HUBS:
        hub_dir = hubs_dir / hub["id"]
        hub_dir.mkdir(parents=True, exist_ok=True)
        (hub_dir / "SKILL.md").write_text(render_hub(hub, routes[hub["id"]], related_by_hub[hub["id"]]), encoding="utf-8")

    if preview_store.exists():
        shutil.rmtree(preview_store)
    preview_store.mkdir(parents=True, exist_ok=True)
    for hub in HUBS:
        dst = preview_store / hub["id"]
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(hubs_dir / hub["id"] / "SKILL.md", dst / "SKILL.md")

    catalog = {
        "generated_for": "2026-12-18",
        "hub_count": len(HUBS),
        "leaf_count": len(leaves),
        "assigned_leaf_count": sum(len(v) for v in routes.values()),
        "listing_chars": listing_chars,
        "listing_tokens_3_5": round(listing_chars / 3.5),
        "listing_tokens_4": round(listing_chars / 4),
        "max_description_chars": max_desc,
        "hubs": [
            {
                "id": hub["id"],
                "title": hub["title"],
                "description": hub["description"],
                "use_when": hub["use_when"],
                "not_for": hub["not_for"],
                "leaf_count": len(routes[hub["id"]]),
                "leaves": [{"name": leaf["name"], "path": leaf["path"], "category": leaf["category"], "band": leaf["band"]} for leaf in sorted(routes[hub["id"]], key=lambda x: x["name"])],
                "external_routes": EXTERNAL_ROUTES.get(hub["id"], []),
                "related_leaves": [
                    {"name": leaf["name"], "path": leaf["path"], "category": leaf["category"], "band": leaf["band"]}
                    for leaf in sorted(related_by_hub[hub["id"]], key=lambda x: x["name"])
                ],
            }
            for hub in HUBS
        ],
        "gaps": GAPS,
        "category_counts": dict(sorted(Counter(leaf["category"] for leaf in leaves).items())),
    }
    (out_dir / "hub-catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "hub-listing.txt").write_text("\n".join(listing_lines) + "\n", encoding="utf-8")
    (out_dir / "hub-index.md").write_text(
        "# Aggregated Skill Hubs\n\n"
        f"- Hubs: **{len(HUBS)}**\n- Leaves covered: **{len(leaves)}/{len(leaves)}**\n"
        f"- Simulated listing: **{listing_chars:,} chars ≈ {round(listing_chars/4):,}–{round(listing_chars/3.5):,} tokens**\n"
        f"- Max hub description: **{max_desc} chars**\n\n"
        + "\n".join(f"- <code>{hub['id']}</code> — {hub['title']} ({len(routes[hub['id']])} leaves)" for hub in HUBS)
        + "\n\n## Gaps\n\n" + "\n".join(f"- <code>{g['id']}</code> — {g['note']}" for g in GAPS) + "\n",
        encoding="utf-8",
    )

    if not args.quiet:
        print(f"hubs={len(HUBS)} leaves={len(leaves)} assigned={sum(len(v) for v in routes.values())} listing_chars={listing_chars} tokens~{round(listing_chars/3.5)}-{round(listing_chars/4)}")
        for hub in HUBS:
            print(f"  {hub['id']:24s} {len(routes[hub['id']]):3d} leaves")
    return 0


if __name__ == "__main__":
    sys.exit(main())
