# -*- coding: utf-8 -*-
"""Fail unless one child skill has a real stop heading and a misuse line.

    python check_child.py <child-dir>

Exit 0 when the heading and the misuse line are present.
Exit 1 when they are missing.
Exit 2 when the command is wrong or the file has no closing frontmatter.
"""
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 2:
        print("usage: check_child.py <child-dir>")
        return 2
    skill = Path(sys.argv[1]) / "SKILL.md"
    if not skill.is_file():
        print("MISSING SKILL.md")
        return 1
    text = skill.read_text(encoding="utf-8")
    if not text.startswith("---"):
        print("NO FRONTMATTER")
        return 1
    parts = text.split("---", 2)
    if len(parts) < 3:
        print("FRONTMATTER NOT CLOSED")
        return 2
    block, body = parts[1], parts[2]
    name = ""
    for line in block.splitlines():
        if line.startswith("name:"):
            name = line.split(":", 1)[1].strip().strip('"')
    errors = []
    if name != Path(sys.argv[1]).name:
        errors.append("name %r != directory" % name)
    if "## Boundary" not in body:
        errors.append("no ## Boundary heading")
    if "Misuse delivers" not in body:
        errors.append("no misuse line")
    if "## Stop" not in body and "## Stop when" not in body:
        errors.append("no ## Stop heading")
    boilerplate = "Use this skill when the user asks for this loop by name"
    if boilerplate in text:
        errors.append("shared boilerplate still present")
    if errors:
        print("\n".join(errors))
        return 1
    print("OK %s" % name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
