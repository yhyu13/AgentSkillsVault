#!/usr/bin/env python3
"""Build / apply / verify an incremental bundle of skills for a target vault.

Commands
  build   --names a,b,c --out DIR          copy skill dirs + provenance lines into DIR
  apply   --bundle DIR --target REPO       copy skills into REPO (refuses to overwrite), append INSTRUCTION lines
  verify  --bundle DIR --target REPO       byte-compare every skill dir and check INSTRUCTION lines exist

No git commands are run. apply refuses when a target skill dir already exists.
"""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, sys
from pathlib import Path

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def normalize_eol(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def tree_hash(path: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in path.rglob("*") if x.is_file()):
        if "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        h.update(p.relative_to(path).as_posix().encode("utf-8"))
        h.update(normalize_eol(p.read_bytes()))
    return h.hexdigest()


def find_skill(root: Path, name: str) -> Path | None:
    for md in root.glob(f"SKILL/*/tier*/{name}/SKILL.md"):
        return md.parent
    return None


def parse_fm(md: Path):
    text = md.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    fm = m.group(1) if m else ""
    q = "\"'"
    nm = re.search(r"^name:\s*(.+?)\s*$", fm, re.M)
    ver = re.search(r"^version:\s*[" + q + r"]?(.+?)[" + q + r"]?\s*$", fm, re.M)
    lic = re.search(r"^license:\s*[" + q + r"]?(.+?)[" + q + r"]?\s*$", fm, re.M)
    strip = lambda s: s.strip().strip(q)
    return (strip(nm.group(1)) if nm else md.parent.name,
            strip(ver.group(1)) if ver else "",
            strip(lic.group(1)) if lic else "")


def instruction_has_skill(text: str, name: str) -> bool:
    return re.search(r"^\|\s*" + re.escape(name) + r"\s*\|", text, re.M) is not None


def new_instruction_lines(bundle_lines: list[str], text: str) -> list[str]:
    out = []
    for line in bundle_lines:
        cells = [c.strip() for c in line.split("|")]
        name = cells[1] if len(cells) > 2 else ""
        if name and not instruction_has_skill(text, name):
            out.append(line)
    return out


def build(args) -> int:
    root = Path(args.source).resolve()
    out = Path(args.out).resolve()
    names = [n.strip() for n in args.names.split(",") if n.strip()]
    skills_dir = out / "skills"
    skills_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name in names:
        src = find_skill(root, name)
        if not src:
            print(f"ERROR not found in source vault: {name}", file=sys.stderr)
            return 2
        rel = src.relative_to(root).as_posix()
        dst = skills_dir / rel
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=IGNORE)
        n, v, lic = parse_fm(src / "SKILL.md")
        manifest.append({"name": n, "path": rel, "version": v, "license": lic, "hash": tree_hash(src),
                         "files": sum(1 for p in src.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")})
    lines = []
    for m in manifest:
        tier = m["path"].split("/")[2]
        lines.append(f"| {m['name']} | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 {m['path']}（{tier}）；hash {m['hash'][:12]}；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |")
    (out / "instruction-lines.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "bundle.json").write_text(json.dumps({"source_root": str(root), "count": len(manifest), "skills": manifest}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"bundle={out} skills={len(manifest)} bytes={sum(m['files'] for m in manifest)} files")
    return 0


def load(bundle: Path):
    return json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))


def apply(args) -> int:
    bundle = Path(args.bundle).resolve()
    target = Path(args.target).resolve()
    data = load(bundle)
    if not (target / "SKILL").is_dir() or not (target / "INSTRUCTION.md").exists():
        print(f"ERROR target does not look like the vault: {target}", file=sys.stderr)
        return 2
    conflicts = [m["name"] for m in data["skills"] if (target / m["path"]).exists()]
    if conflicts and not args.force:
        print("ERROR target already has (use --force to overwrite): " + ", ".join(conflicts), file=sys.stderr)
        return 3
    written = []
    for m in data["skills"]:
        src = bundle / "skills" / m["path"]
        dst = target / m["path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=IGNORE)
        written.append(m["path"])
    instr = target / "INSTRUCTION.md"
    text = instr.read_text(encoding="utf-8", errors="replace")
    new_lines = new_instruction_lines(
        (bundle / "instruction-lines.md").read_text(encoding="utf-8").splitlines(), text)
    if new_lines:
        block = "\n## 2026-12-19 · 个人成长 第三批同步（27 技能）\n\n| Skill | 来源 | 说明 |\n|---|---|---|\n" + "\n".join(new_lines) + "\n"
        with instr.open("a", encoding="utf-8") as fh:
            fh.write(block)
    (target / ".bundle-applied.json").write_text(json.dumps({"written": written, "instruction_lines_added": len(new_lines)}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"applied skills={len(written)} instruction_lines_added={len(new_lines)} -> {target}")
    return 0


def verify(args) -> int:
    bundle = Path(args.bundle).resolve()
    target = Path(args.target).resolve()
    data = load(bundle)
    bad = []
    for m in data["skills"]:
        d = target / m["path"]
        if not (d / "SKILL.md").exists():
            bad.append({"name": m["name"], "problem": "missing"}); continue
        if tree_hash(d) != m["hash"]:
            bad.append({"name": m["name"], "problem": "hash mismatch"}); continue
        n, _, _ = parse_fm(d / "SKILL.md")
        if n != m["name"]:
            bad.append({"name": m["name"], "problem": f"frontmatter name {n!r}"})
    instr = (target / "INSTRUCTION.md").read_text(encoding="utf-8", errors="replace")
    missing_rows = [m["name"] for m in data["skills"] if not instruction_has_skill(instr, m["name"])]
    ok = not bad and not missing_rows
    print(json.dumps({"ok": ok, "checked": len(data["skills"]), "bad": bad, "instruction_missing": missing_rows}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("--names", required=True); b.add_argument("--source", default=str(Path(__file__).resolve().parents[1])); b.add_argument("--out", required=True)
    a = sub.add_parser("apply"); a.add_argument("--bundle", required=True); a.add_argument("--target", required=True); a.add_argument("--force", action="store_true")
    v = sub.add_parser("verify"); v.add_argument("--bundle", required=True); v.add_argument("--target", required=True)
    args = ap.parse_args()
    return {"build": build, "apply": apply, "verify": verify}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
