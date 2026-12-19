#!/usr/bin/env python3
"""Dry-run planner for the skill store cutover.

This script never moves files. For an approved, transactional cutover use
scripts/install-skill-hubs.py --apply ... (with --archive-mode and --set-hub-mode).
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

def read_first_field(path: Path) -> set[str]:
    names: set[str] = set()
    if not path.exists():
        return names
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            names.add(line.split("|")[0].strip())
    return names

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--store", default=str(Path.home() / ".agents" / "skills"))
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--out-md", default=None)
    args = ap.parse_args()
    vault = Path(args.vault).resolve()
    store = Path(args.store).expanduser()
    manifest = read_first_field(vault / "scripts" / "install-manifest.txt")
    holdback = read_first_field(vault / "scripts" / "install-holdback.txt")
    retired = read_first_field(vault / ".kilo" / "removed-skills.txt")
    vault_owned = manifest | holdback | retired
    catalog = json.loads((vault / "docs" / "skill-consolidation" / "hub-catalog.json").read_text(encoding="utf-8"))
    hubs = {h["id"] for h in catalog["hubs"]}
    present = sorted(p.name for p in store.iterdir() if p.is_dir() and not p.name.startswith(".")) if store.exists() else []
    to_archive = [n for n in present if n in vault_owned and n not in hubs]
    external = [n for n in present if n not in vault_owned and n not in hubs]
    plan = {"store": str(store), "present_dirs": len(present), "vault_archive_candidates": len(to_archive),
            "external_kept": len(external), "hubs_to_install": len(hubs),
            "strict_22_requires_external_archive": len(external) > 0,
            "to_archive": to_archive, "external_sample": external[:30]}
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    if args.out_md:
        lines = ["# Store cutover plan (dry-run)", "",
                 f"- Store: {store}", f"- Present top-level dirs: {len(present)}",
                 f"- Vault archive candidates: {len(to_archive)}",
                 f"- External dirs kept: {len(external)}",
                 f"- Hubs to install: {len(hubs)}",
                 f"- Strict 22 requires archiving external dirs: {len(external) > 0}", "",
                 "This planner never moves files. Use install-skill-hubs.py --apply --archive-mode all --confirm-archive --set-hub-mode for the approved strict cutover.", ""]
        Path(args.out_md).write_text(chr(10).join(lines), encoding="utf-8")
    print(json.dumps({k: v for k, v in plan.items() if k != "to_archive"}, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
