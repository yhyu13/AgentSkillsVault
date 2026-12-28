#!/usr/bin/env python3
"""Verify the visible skill store against the 22-hub target including payloads."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

def parse_frontmatter(path: Path) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    fm = m.group(1) if m else ""
    nm = re.search(r"^name:\s*(.+?)\s*$", fm, re.M)
    ds = re.search(r"^description:\s*(.*?)(?=\n[A-Za-z_][A-Za-z0-9_-]*:|\Z)", fm, re.M | re.S)
    name = nm.group(1).strip().strip('"').strip("'") if nm else ""
    desc = ds.group(1).strip().strip('"').strip("'") if ds else ""
    desc = re.sub(r"^[>|][-+]?\s*", "", desc).strip()
    return name, re.sub(r"\s+", " ", desc)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=None)
    ap.add_argument("--preview-store", default=None)
    ap.add_argument("--catalog", default=str(Path(__file__).resolve().parents[1] / "docs" / "skill-consolidation" / "hub-catalog.json"))
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    vault = Path(__file__).resolve().parents[1]
    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    hub_defs = {h["id"]: h for h in catalog["hubs"]}
    store = Path(args.preview_store or args.store or (Path.home() / ".agents" / "skills")).expanduser()
    is_preview = args.preview_store is not None
    if not store.exists():
        print(f"ERROR store missing: {store}", file=sys.stderr)
        return 1
    all_top_dirs = sorted(p.name for p in store.iterdir() if p.is_dir())
    hidden_dirs = [n for n in all_top_dirs if n.startswith(".")]
    acl_locked_dirs = []
    top_dirs = []
    for n in all_top_dirs:
        if n.startswith("."):
            continue
        try:
            _ = list((store / n).iterdir())
            top_dirs.append(n)
        except OSError:
            acl_locked_dirs.append(n)
    allow_file = store / ".external-allow.txt"
    allowed_ext: set[str] = set()
    if allow_file.exists():
        for raw_line in allow_file.read_text(encoding="utf-8-sig").splitlines():
            entry = raw_line.strip()
            if not entry or entry.startswith("#"):
                continue
            if "/" in entry or "\\" in entry or entry in (".", "..") or entry.startswith("."):
                continue
            allowed_ext.add(entry)
    present_hubs = [n for n in top_dirs if n in hub_defs]
    allowlisted_dirs = [n for n in top_dirs if n not in hub_defs and n in allowed_ext]
    non_hubs = [n for n in top_dirs if n not in hub_defs and n not in allowed_ext]
    missing_hubs = sorted(set(hub_defs) - set(present_hubs))
    invalid_hubs = []
    for hub_id in sorted(set(hub_defs) & set(present_hubs)):
        hub_dir = store / hub_id
        md = hub_dir / "SKILL.md"
        if not md.exists():
            invalid_hubs.append({"hub": hub_id, "reason": "SKILL.md missing"})
            continue
        name, desc = parse_frontmatter(md)
        if name != hub_id:
            invalid_hubs.append({"hub": hub_id, "reason": f"frontmatter name mismatch: {name!r}"})
        if desc != hub_defs[hub_id]["description"]:
            invalid_hubs.append({"hub": hub_id, "reason": "frontmatter description mismatch"})
        canonical = vault / "docs" / "skill-consolidation" / "hubs" / hub_id / "SKILL.md"
        if canonical.exists() and md.read_bytes() != canonical.read_bytes():
            invalid_hubs.append({"hub": hub_id, "reason": "SKILL.md differs from generated hub"})
        if not is_preview:
            pointer = hub_dir / "vault-root.txt"
            if not pointer.exists():
                invalid_hubs.append({"hub": hub_id, "reason": "vault-root.txt missing"})
            elif not Path(pointer.read_text(encoding="utf-8").strip()).exists():
                invalid_hubs.append({"hub": hub_id, "reason": "vault-root.txt target missing"})
    chars = 0
    entries = 0
    import os
    for root_dir, dirnames, filenames in os.walk(store, onerror=lambda _e: None):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        if "SKILL.md" not in filenames:
            continue
        md = Path(root_dir) / "SKILL.md"
        rel = md.relative_to(store)
        if rel.parts and rel.parts[0].startswith("."):
            continue
        try:
            name, desc = parse_frontmatter(md)
        except OSError:
            continue
        chars += len(name) + len(desc) + 4
        entries += 1
    ok = not missing_hubs and not invalid_hubs and (not args.strict or not non_hubs)
    print(json.dumps({
        "store": str(store), "hubs_expected": len(hub_defs), "hubs_present": len(present_hubs),
        "missing_hubs": missing_hubs, "invalid_hubs": invalid_hubs,
        "non_hub_dirs": len(non_hubs), "non_hub_sample": non_hubs[:20],
        "allowlisted_dirs": allowlisted_dirs,
        "acl_locked_dirs": acl_locked_dirs,
        "hidden_dirs": hidden_dirs,
        "entries_measured": entries, "chars": chars, "tokens_3_5": round(chars/3.5), "tokens_4": round(chars/4),
        "strict_ok": ok,
    }, ensure_ascii=False, indent=2))
    if missing_hubs or invalid_hubs:
        return 1
    if args.strict and non_hubs:
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
