#!/usr/bin/env python3
"""Read-only curated manifest consistency check for CI.

Does not regenerate the manifest and does not touch user skill stores.
Vendor/host rows are validated structurally; vendor submodule contents are not
required for this curated-only gate.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git",
    ".github",
    ".changeset",
    ".claude-plugin",
    ".out-of-scope",
    ".cindy-worktrees",
    ".worktrees",
    ".scratch",
    "node_modules",
    "archived",
    "vendor",
    "docs",
    # `examples/` is a skill PAYLOAD dir (AGENTS.md): a SKILL.md inside it is a
    # worked example attached to its parent skill, not a peer skill. Mirrors the
    # same entry in build-manifest.ps1's $skipDirs.
    "examples",
}
VALID_TIERS = {"A", "B", "C"}
HUB_SOURCE_PREFIX = "docs/skill-consolidation/hubs/"


def is_hub_source(rel_src: str) -> bool:
    return rel_src.startswith(HUB_SOURCE_PREFIX) and rel_src.count("/") == 3

# A "lead" skill may carry the team it orchestrates under `skills/`:
# `SKILL/<category>/tier<N>/<leaf>/skills/<sub>/SKILL.md`. Those sub-skills are
# PAYLOAD, not peers — same rule build-manifest.ps1 applies via
# `[\\/]tier\d[\\/][^\\/]+[\\/]skills[\\/]`. Anchored on purpose: a generic
# `skills` skip would swallow real paths (`software-development/mattpocock/skills/…`,
# `video/tier2/video-use/skills/…`, `…/references/upstream/…/skills/`).
NESTED_SKILLS_RE = re.compile(r"(?:^|/)tier\d+/[^/]+/skills/")


def is_nested_payload(rel: str) -> bool:
    return bool(NESTED_SKILLS_RE.search(rel + "/"))


def is_template_dir(name: str) -> bool:
    return name.startswith("TEMPLATE")


def parse_manifest(path: Path) -> tuple[dict[str, tuple[str, str]], list[str]]:
    rows: dict[str, tuple[str, str]] = {}
    errors: list[str] = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) != 3:
            errors.append(f"manifest line {line_number}: expected name|path|tier")
            continue
        name, source, tier = (part.strip() for part in parts)
        if not name or not source or tier not in VALID_TIERS:
            errors.append(f"manifest line {line_number}: invalid name/path/tier")
            continue
        if name in rows:
            errors.append(f"manifest duplicate skill name: {name}")
            continue
        rows[name] = (source, tier)
    return rows, errors


def parse_tiers(path: Path) -> dict[str, str]:
    tiers: dict[str, str] = {}
    if not path.exists():
        return tiers
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        name, tier = (part.strip() for part in line.split("|", 1))
        if name:
            tiers[name] = tier.upper()
    return tiers


def frontmatter_fields(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.DOTALL)
    if not match:
        return {}
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        field_match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if field_match:
            fields[field_match.group(1)] = field_match.group(2).strip()
    return fields


def scan_curated(root: Path) -> tuple[dict[str, str], list[str]]:
    curated: dict[str, str] = {}
    errors: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name
            for name in dirnames
            if name not in SKIP_DIRS and not is_template_dir(name)
        ]
        if "SKILL.md" not in filenames:
            continue
        skill_file = Path(dirpath) / "SKILL.md"
        rel = Path(dirpath).relative_to(root).as_posix()
        if is_nested_payload(rel):
            continue
        leaf = Path(dirpath).name
        if leaf in curated:
            errors.append(f"duplicate curated leaf name: {leaf} ({curated[leaf]} and {rel})")
            continue
        fields = frontmatter_fields(skill_file)
        if not fields.get("name"):
            errors.append(f"{rel}/SKILL.md: missing frontmatter name")
        elif fields["name"] != leaf:
            errors.append(f"{rel}/SKILL.md: frontmatter name {fields['name']} != leaf {leaf}")
        if not fields.get("description"):
            errors.append(f"{rel}/SKILL.md: missing frontmatter description")
        curated[leaf] = rel
    return curated, errors


def submodule_paths(root: Path) -> list[str]:
    """Paths declared in .gitmodules; CI checks out without submodules, so a
    declared path may legitimately have no SKILL.md on disk."""
    gm = root / ".gitmodules"
    if not gm.exists():
        return []
    paths: list[str] = []
    for raw in gm.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line.startswith("path") and "=" in line:
            paths.append(line.split("=", 1)[1].strip().replace("\\", "/").rstrip("/"))
    return paths


def check(root: Path) -> list[str]:
    manifest_path = root / "scripts/install-manifest.txt"
    rows, errors = parse_manifest(manifest_path)
    tiers = parse_tiers(root / "scripts/skill-tiers.txt")
    curated, scan_errors = scan_curated(root)
    errors.extend(scan_errors)

    removed_path = root / ".kilo/removed-skills.txt"
    removed: set[str] = set()
    if removed_path.exists():
        for raw in removed_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if line and not line.startswith("#"):
                removed.add(line.split("|", 1)[0].strip())
    for name in rows:
        if name in removed:
            errors.append(f"retired skill present in manifest: {name}")

    # Skills held back by scripts/install-scope.json are curated but deliberately
    # not installed. They must be listed here, and must NOT be in the manifest.
    holdback_path = root / "scripts/install-holdback.txt"
    holdback: set[str] = set()
    if holdback_path.exists():
        for raw in holdback_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if line and not line.startswith("#"):
                holdback.add(line.split("|", 1)[0].strip())
    for name in rows:
        if name in holdback:
            errors.append(f"held-back skill present in manifest: {name}")
    for name in sorted(holdback & removed):
        errors.append(f"skill is both retired and held back: {name}")

    for name, rel in curated.items():
        if name not in rows:
            if name in holdback:
                continue
            errors.append(f"curated skill missing from manifest: {name} ({rel})")
            continue
        source, tier = rows[name]
        if source != rel:
            errors.append(f"manifest path mismatch for {name}: {source} != {rel}")
        expected_tier = tiers.get(name, "A")
        if tier != expected_tier:
            errors.append(f"tier mismatch for {name}: {tier} != {expected_tier}")

    subs = submodule_paths(root)
    for name, (source, tier) in rows.items():
        if source == "HOST":
            continue
        if source.startswith("vendor/"):
            continue
        rel_src = source.replace("\\", "/").rstrip("/")
        if any(rel_src == s or rel_src.startswith(s + "/") for s in subs):
            # Declared submodule: the gitlink is the source of truth, and CI does
            # not initialise it, so "not in tree" here is expected, not an error.
            continue
        if is_hub_source(rel_src):
            hub_md = root / rel_src / "SKILL.md"
            if not hub_md.is_file():
                errors.append(f"manifest hub source not found in tree: {name} ({source})")
            elif frontmatter_fields(hub_md).get("name") != name:
                errors.append(f"manifest hub name mismatch for {name}: {source}")
            expected_tier = tiers.get(name, "A")
            if tier != expected_tier:
                errors.append(f"tier mismatch for {name}: {tier} != {expected_tier}")
            continue
        if name not in curated:
            errors.append(f"manifest curated source not found in tree: {name} ({source})")
        expected_tier = tiers.get(name, "A")
        if tier != expected_tier:
            errors.append(f"tier mismatch for {name}: {tier} != {expected_tier}")

    return sorted(set(errors))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    errors = check(root)
    if errors:
        print("manifest-consistency: FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print("manifest-consistency: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
