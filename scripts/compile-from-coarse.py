#!/usr/bin/env python3
"""Compile coarse-vault exports into a staging area in the fine vault.

Dry-run + staging only by default. It never installs or edits SKILL/ automatically;
promotion into SKILL/<category>/tierN/<name> needs a separate reviewed change.
"""
from __future__ import annotations
import argparse, datetime, hashlib, json, os, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def frontmatter(md: Path):
    text = md.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    fm = m.group(1) if m else ""
    nm = re.search(r"^name:\s*(.+?)\s*$", fm, re.M)
    ds = re.search(r"^description:\s*(.*?)(?=\n[A-Za-z_][A-Za-z0-9_-]*:|\Z)", fm, re.M | re.S)
    if not nm or not ds:
        return None, None
    name = nm.group(1).strip().strip('"').strip("'")
    desc = ds.group(1).strip().strip('"').strip("'")
    return name, re.sub(r"\s+", " ", desc)


def tree_hash(path: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(path).as_posix().encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()


def existing_names() -> set[str]:
    names = set()
    for md in (ROOT / "SKILL").rglob("SKILL.md"):
        name, _ = frontmatter(md)
        if name:
            names.add(name)
    return names


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", required=True, help="coarse vault exports/export-*.json")
    ap.add_argument("--coarse-root", default=os.environ.get("COARSE_VAULT_ROOT", ""))
    ap.add_argument("--stage-dir", default=str(ROOT / "docs" / "coarse-vault" / "staging"))
    ap.add_argument("--out", default=str(ROOT / "docs" / "coarse-vault" / "compile-plan.json"))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    bundle = json.loads(Path(args.export).read_text(encoding="utf-8"))
    coarse_root = Path(args.coarse_root).expanduser() if args.coarse_root else Path(bundle.get("source_root", ""))
    stage = Path(args.stage_dir)
    existing = existing_names()
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    plan = []
    seen = set()
    for item in bundle.get("skills", []):
        name = item.get("name", "")
        staged_path = item.get("staged_path") or ""
        src = (coarse_root / staged_path) if staged_path and not Path(staged_path).is_absolute() else Path(staged_path)
        row = {"name": name, "id": item.get("id"), "repo": item.get("repo"), "commit": item.get("commit"), "source": str(src)}
        if name in existing or name in seen:
            row["action"] = "skip-duplicate"
            row["reason"] = "name already exists in fine vault or bundle"
            plan.append(row)
            continue
        seen.add(name)
        md = src / "SKILL.md"
        if not src.exists() or not md.exists():
            row["action"] = "invalid"
            row["reason"] = "SKILL.md missing in staged source"
            plan.append(row)
            continue
        parsed_name, parsed_desc = frontmatter(md)
        if parsed_name != name or not parsed_desc:
            row["action"] = "invalid"
            row["reason"] = "frontmatter name/description mismatch or missing"
            plan.append(row)
            continue
        row["content_hash"] = tree_hash(src)
        row["description"] = parsed_desc
        row["action"] = "staged" if args.apply else "would-stage"
        if args.apply:
            dst = stage / name
            if dst.exists():
                shutil.rmtree(dst)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            row["staged_at"] = dst.relative_to(ROOT).as_posix() if dst.is_relative_to(ROOT) else dst.as_posix()
        plan.append(row)
    result = {"generated_at": now, "export": str(args.export), "coarse_root": str(coarse_root), "count": len(plan), "items": plan}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts = {}
    for row in plan:
        counts[row["action"]] = counts.get(row["action"], 0) + 1
    print(json.dumps({"count": len(plan), "actions": counts, "plan": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
