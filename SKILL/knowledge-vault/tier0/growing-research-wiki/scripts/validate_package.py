#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SKILL_MD = SKILL / "SKILL.md"
FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
PATH_REF = re.compile(r"`((?:references|scripts|assets|agents)/[A-Za-z0-9_.\-/]+)`")


def main():
    if not SKILL_MD.is_file():
        print("SKILL.md missing", file=sys.stderr)
        return 2
    text = SKILL_MD.read_text(encoding="utf-8-sig")
    match = FRONTMATTER.match(text)
    if not match:
        print("frontmatter missing", file=sys.stderr)
        return 1
    metadata = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            metadata[key.strip()] = value.strip().strip("\"'")
    problems = []
    name = metadata.get("name", "")
    if name != SKILL.name:
        problems.append(f"name mismatch: {name or '<missing>'} != {SKILL.name}")
    if len(metadata.get("description", "")) < 80:
        problems.append("description is too short")
    if not metadata.get("license"):
        problems.append("license missing")
    if not re.search(r"^metadata:", match.group(1), re.M):
        problems.append("metadata block missing")
    for relative in sorted(set(PATH_REF.findall(text))):
        if not (SKILL / relative).exists():
            problems.append(f"missing referenced path: {relative}")
    for script in sorted((SKILL / "scripts").glob("*.py")):
        source = script.read_text(encoding="utf-8-sig")
        try:
            compile(source, str(script), "exec")
        except SyntaxError as error:
            problems.append(f"syntax error in {script.name}: {error}")
    result = {"skill": name, "root": str(SKILL), "problems": problems, "ok": not problems}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
