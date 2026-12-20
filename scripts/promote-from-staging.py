#!/usr/bin/env python3
"""Approval-gated promotion of one staged coarse-vault skill into SKILL/."""
from __future__ import annotations
import argparse, datetime, json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def frontmatter(md: Path):
    text = md.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    fm = m.group(1) if m else ""
    nm = re.search(r"^name:\s*(.+?)\s*$", fm, re.M)
    ds = re.search(r"^description:\s*(.*?)(?=\n[A-Za-z_][A-Za-z0-9_-]*:|\Z)", fm, re.M | re.S)
    name = nm.group(1).strip().strip('"').strip("'") if nm else ""
    desc = ds.group(1).strip().strip('"').strip("'") if ds else ""
    return name, re.sub(r"\s+", " ", desc)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--category", required=True)
    ap.add_argument("--tier", default="tier2")
    ap.add_argument("--staged-dir", default=str(ROOT / "docs" / "coarse-vault" / "staging"))
    ap.add_argument("--receipt", required=True)
    ap.add_argument("--approved-by", required=True)
    ap.add_argument("--approval-note", default="")
    ap.add_argument("--source-url", default="")
    ap.add_argument("--commit", default="")
    ap.add_argument("--allow-static", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    staged = Path(args.staged_dir) / args.name
    md = staged / "SKILL.md"
    receipt = json.loads(Path(args.receipt).read_text(encoding="utf-8"))
    problems = []
    if not md.exists():
        problems.append("staged SKILL.md missing")
    else:
        name, _ = frontmatter(md)
        if name != args.name:
            problems.append(f"staged frontmatter name mismatch: {name!r}")
    if not receipt.get("ok"):
        problems.append("verification receipt is not ok")
    if receipt.get("runtime_verified") is False and not args.allow_static:
        problems.append("receipt is static-only; pass --allow-static with an explicit approval note")
    target = ROOT / "SKILL" / args.category / args.tier / args.name
    if target.exists():
        problems.append(f"target already exists: {target}")
    if problems:
        print(json.dumps({"ok": False, "problems": problems}, ensure_ascii=False, indent=2))
        return 1
    record = {
        "name": args.name,
        "category": args.category,
        "tier": args.tier,
        "staged_source": staged.as_posix(),
        "target": target.relative_to(ROOT).as_posix(),
        "receipt": args.receipt,
        "approved_by": args.approved_by,
        "approval_note": args.approval_note,
        "source_url": args.source_url,
        "commit": args.commit,
        "allow_static": args.allow_static,
        "promoted_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }
    print(json.dumps({"ok": True, "dry_run": not args.apply, **record}, ensure_ascii=False, indent=2))
    if not args.apply:
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(staged, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    promo_dir = ROOT / "docs" / "coarse-vault" / "promotions"
    promo_dir.mkdir(parents=True, exist_ok=True)
    (promo_dir / f"{args.name}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    instruction = ROOT / "INSTRUCTION.md"
    section = (
        "\n## 2026-12-18 · " + args.name + "\n\n"
        "| Skill | 来源 | 说明 |\n|---|---|---|\n"
        "| " + args.name + " | repo (" + (args.source_url or "coarse export") + (", " + args.commit if args.commit else "") + ") | "
        "由粗 vault staged promotion 引入；approved_by=" + args.approved_by + "; receipt=" + args.receipt + "; " + (args.approval_note or "") + " |\n"
    )
    with instruction.open("a", encoding="utf-8") as fh:
        fh.write(section)
    print(f"promoted -> {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
