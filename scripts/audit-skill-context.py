#!/usr/bin/env python3
"""Audit the always-visible skill surface and estimate its context cost.

Heuristic token counts are chars/3.5 (dense English/Chinese mix) and chars/4
(prose English). They are estimates, not provider tokenizer output.
"""
from __future__ import annotations

import argparse
import json
import os
import re
try:
    import yaml
except ImportError:
    yaml = None
import sys
from collections import Counter, defaultdict
from pathlib import Path


def parse_frontmatter(path: Path) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    frontmatter = match.group(1) if match else ""
    if yaml is not None and frontmatter:
        try:
            data = yaml.safe_load(frontmatter) or {}
            if isinstance(data, dict):
                name = str(data.get("name") or path.parent.name).strip()
                desc = str(data.get("description") or "").strip().strip('"').strip("'")
                desc = re.sub(r"\s+", " ", desc)
                return name, desc
        except Exception:
            pass
    name_match = re.search(r'^name:\s*["\']?(.+?)["\']?\s*$', frontmatter, re.M)
    desc_match = re.search(r"^description:\s*(.*?)(?=\n[A-Za-z_][A-Za-z0-9_-]*:|\Z)", frontmatter, re.M | re.S)
    name = name_match.group(1).strip() if name_match else path.parent.name
    desc = desc_match.group(1).strip().strip('"').strip("'") if desc_match else ""
    desc = re.sub(r'^[>|][-+]?\s*', '', desc).strip()
    desc = re.sub(r'\s+', ' ', desc)
    return name, desc


def read_manifest(path: Path) -> dict[str, dict]:
    entries: dict[str, dict] = {}
    if not path.exists():
        return entries
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2:
            continue
        entries[parts[0]] = {
            "source": parts[1],
            "tier": parts[2].upper() if len(parts) > 2 and parts[2] else "A",
        }
    return entries


def read_names(path: Path) -> set[str]:
    names: set[str] = set()
    if not path.exists():
        return names
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        names.add(line.split("|")[0].strip())
    return names


def token_estimates(chars: int) -> dict[str, int]:
    return {"at_3_5_chars_per_token": round(chars / 3.5), "at_4_chars_per_token": round(chars / 4)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vault", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--store", default=str(Path.home() / ".agents" / "skills"))
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--holdback", default=None)
    parser.add_argument("--out-json", default=None)
    parser.add_argument("--out-md", default=None)
    args = parser.parse_args()

    vault = Path(args.vault).resolve()
    store = Path(args.store).expanduser()
    manifest_path = Path(args.manifest) if args.manifest else vault / "scripts" / "install-manifest.txt"
    holdback_path = Path(args.holdback) if args.holdback else vault / "scripts" / "install-holdback.txt"

    manifest = read_manifest(manifest_path)
    holdback = read_names(holdback_path)

    # Curated vault leaves (every SKILL.md under SKILL/<cat>/tierN/...).
    leaves = []
    leaf_meta_chars = 0
    categories: dict[str, dict] = defaultdict(lambda: {"leaves": 0, "bands": Counter(), "manifest": 0})
    for md in sorted((vault / "SKILL").rglob("SKILL.md")):
        rel = md.relative_to(vault / "SKILL")
        if len(rel.parts) < 3:
            continue
        tier_idx = next((i for i, part in enumerate(rel.parts) if part.startswith("tier")), None)
        if tier_idx is None or tier_idx == 0 or len(rel.parts) != tier_idx + 3:
            continue
        category, band = rel.parts[tier_idx - 1], rel.parts[tier_idx]
        name, desc = parse_frontmatter(md)
        chars = len(name) + len(desc) + 4
        leaf_meta_chars += chars
        categories[category]["leaves"] += 1
        categories[category]["bands"][band] += 1
        if name in manifest:
            categories[category]["manifest"] += 1
        leaves.append({"name": name, "path": md.relative_to(vault).as_posix(), "category": category, "band": band, "chars": chars})

    # Installed store surface.
    buckets = {
        "manifest_A": {"files": 0, "chars": 0},
        "manifest_B": {"files": 0, "chars": 0},
        "holdback": {"files": 0, "chars": 0},
        "other": {"files": 0, "chars": 0},
    }
    store_names = []
    unique_chars = 0
    seen_store_names = set()
    store_rows = []
    if store.exists():
        for root_dir, dirnames, filenames in os.walk(store, onerror=lambda _e: None):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            if "SKILL.md" not in filenames:
                continue
            md = Path(root_dir) / "SKILL.md"
            try:
                name, desc = parse_frontmatter(md)
            except OSError:
                continue
            chars = len(name) + len(desc) + 4
            store_names.append(name)
            if name not in seen_store_names:
                seen_store_names.add(name)
                unique_chars += chars
            if name in manifest:
                bucket = "manifest_A" if manifest[name]["tier"] == "A" else "manifest_B"
            elif name in holdback:
                bucket = "holdback"
            else:
                bucket = "other"
            buckets[bucket]["files"] += 1
            buckets[bucket]["chars"] += chars
            store_rows.append({"name": name, "bucket": bucket, "chars": chars, "path": md.relative_to(store).as_posix()})

    # Host listing approximation for Cindy (name + file path, no description).
    cindy_entries = []
    cindy_root = Path(os.environ.get("APPDATA", "")) / "Cindy" / "codex-home" / "skills"
    if cindy_root.exists():
        for child in sorted(cindy_root.iterdir()):
            if child.name.startswith("."):
                continue
            try:
                if (child / "SKILL.md").exists():
                    cindy_entries.append((child.name, f"r0/{child.name}/SKILL.md"))
                elif child.is_dir():
                    for sub in sorted(child.iterdir()):
                        try:
                            if (sub / "SKILL.md").exists():
                                cindy_entries.append((sub.name, f"r0/{child.name}/{sub.name}/SKILL.md"))
                        except OSError:
                            continue
            except OSError:
                continue
    cindy_lines = [f"- {n}: (file: {p})" for n, p in cindy_entries]
    cindy_chars = sum(len(line) + 1 for line in cindy_lines)

    total_store_chars = sum(b["chars"] for b in buckets.values())
    total_vault_chars = sum(l["chars"] for l in leaves)
    hub_listing_path = vault / "docs" / "skill-consolidation" / "hub-listing.txt"
    hub_chars = sum(len(line) + 1 for line in hub_listing_path.read_text(encoding="utf-8").splitlines()) if hub_listing_path.exists() else 0
    claude_budget_chars = 200_000 * 0.01 * 3.6  # 7,200 chars
    codex_known_budget_chars = 200_000 * 0.02 * 3.6  # 14,400 chars
    codex_unknown_budget_chars = 8_000

    result = {
        "generated_for": "2026-12-18",
        "vault": str(vault),
        "store": str(store),
        "manifest_active": len(manifest),
        "manifest_tiers": dict(Counter(v["tier"] for v in manifest.values())),
        "vault_leaves": len(leaves),
        "vault_categories": {
            k: {"leaves": v["leaves"], "manifest": v["manifest"], "bands": dict(sorted(v["bands"].items()))}
            for k, v in sorted(categories.items())
        },
        "vault_metadata": {"chars": total_vault_chars, **token_estimates(total_vault_chars)},
        "store_unique_names": len(set(store_names)),
        "store_files": len(store_names),
        "store_duplicate_names": {k: v for k, v in Counter(store_names).items() if v > 1},
        "store_buckets": {k: {"files": v["files"], "chars": v["chars"], **token_estimates(v["chars"])} for k, v in buckets.items()},
        "store_metadata_total": {"chars": total_store_chars, **token_estimates(total_store_chars)},
        "store_unique_metadata": {"chars": unique_chars, **token_estimates(unique_chars)},
        "hub_listing": {"chars": hub_chars, **token_estimates(hub_chars)} if hub_chars else None,
        "cindy_listing": {
            "entries": len(cindy_entries),
            "chars": cindy_chars,
            **token_estimates(cindy_chars),
            "format": "name + path only (no descriptions)",
        },
        "budgets": {
            "claude_200k_1pct_chars": round(claude_budget_chars),
            "codex_200k_2pct_chars": round(codex_known_budget_chars),
            "codex_unknown_chars": codex_unknown_budget_chars,
            "store_vs_claude_budget": round(total_store_chars / claude_budget_chars, 2),
        },
        "ten_turn_math": {
            "example_listing_tokens": 20_000,
            "uncached_total_input_tokens": 200_000,
            "cached_illustrative_equivalent_tokens": round(20_000 * 1.25 + 9 * 20_000 * 0.1),
            "measured_store_3_5": {"per_turn": round(total_store_chars/3.5), "uncached_10_turns": round(total_store_chars/3.5*10), "cached_10_turns_equiv": round(total_store_chars/3.5*2.15)},
            "measured_hub_listing_3_5": {"per_turn": round(hub_chars/3.5), "uncached_10_turns": round(hub_chars/3.5*10), "cached_10_turns_equiv": round(hub_chars/3.5*2.15)},
            "note": "Caching depends on provider/harness. 1.25x write and 0.1x read are illustrative; 2.15x is 1.25 + 9*0.1.",
        },
        "store_rows": store_rows,
    }

    print(json.dumps({k: v for k, v in result.items() if k != "store_rows"}, ensure_ascii=False, indent=2))
    if args.out_json:
        out = Path(args.out_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Skill context audit — 2026-12-18",
        "",
        f"- Vault leaves: **{len(leaves)}** across {len(categories)} categories",
        f"- Manifest active: **{len(manifest)}** ({dict(Counter(v['tier'] for v in manifest.values()))})",
        f"- Primary store: **{len(set(store_names))} unique names / {len(store_names)} SKILL.md files**",
        f"- Store metadata (name+description, all {len(store_names)} files): **{total_store_chars:,} chars ≈ {round(total_store_chars/4):,}–{round(total_store_chars/3.5):,} tokens**",
        f"- Store metadata (unique names only): **{round(unique_chars):,} chars ≈ {round(unique_chars/4):,}–{round(unique_chars/3.5):,} tokens**",
        f"- Cindy host listing (name+path): **{len(cindy_entries)} entries, {cindy_chars:,} chars ≈ {round(cindy_chars/4):,}–{round(cindy_chars/3.5):,} tokens**",
        f"- Hub listing: **{hub_chars:,} chars ≈ {round(hub_chars/4):,}–{round(hub_chars/3.5):,} tokens**" if hub_chars else "- Hub listing: not generated yet",
        f"- Ratio to Claude 1% budget (7,200 chars): **{total_store_chars/claude_budget_chars:.2f}×**",
        "",
        "## Store buckets",
        "",
        "| bucket | files | chars | tokens (3.5 c/t) | tokens (4 c/t) |",
        "|---|---:|---:|---:|---:|",
    ]
    for k, v in buckets.items():
        md_lines.append(f"| {k} | {v['files']} | {v['chars']:,} | {round(v['chars']/3.5):,} | {round(v['chars']/4):,} |")
    md_lines += [
        "",
        "## Categories",
        "",
        "| category | vault leaves | in manifest | bands |",
        "|---|---:|---:|---|",
    ]
    for k, v in result["vault_categories"].items():
        md_lines.append(f"| {k} | {v['leaves']} | {v['manifest']} | {v['bands']} |")
    md_lines += [
        "",
        "## 10-turn arithmetic",
        "",
        "| listing regime | per turn (3.5 c/t) | uncached 10 turns | cached 10 turns (illustrative) |",
        "|---|---:|---:|---:|",
        "| 20k example | 20,000 | 200,000 | 43,000 equiv |",
        f"| Measured full store | {round(total_store_chars/3.5):,} | {round(total_store_chars/3.5*10):,} | {round(total_store_chars/3.5*2.15):,} equiv |",
        f"| Hub listing | {round(hub_chars/3.5):,} | {round(hub_chars/3.5*10):,} | {round(hub_chars/3.5*2.15):,} equiv |",
        "",
        "> Token counts are heuristic. The exact number depends on provider tokenizer and harness caching.",
        "",
    ]
    if args.out_md:
        out = Path(args.out_md)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(md_lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
