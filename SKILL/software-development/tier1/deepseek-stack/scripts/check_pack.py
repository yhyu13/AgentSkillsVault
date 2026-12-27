# -*- coding: utf-8 -*-
"""Fail unless this parent pack names exactly its child directories.

Exit 0 when every child has SKILL.md, frontmatter name matches the directory,
and references/children.md lists the same names. Exit 1 otherwise.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHILDREN = ROOT / "children"
INDEX = ROOT / "references" / "children.md"


def skill_dirs():
    by_name = {}
    for folder in (CHILDREN, ROOT / "skills"):
        if folder.is_dir():
            for p in sorted(folder.iterdir()):
                if p.is_dir() and p.name.startswith("ds-") and (p / "SKILL.md").is_file():
                    by_name[p.name] = p
    # Union standalone high-leverage ds-* siblings beside this parent
    for p in sorted(ROOT.parent.iterdir()):
        if p.is_dir() and p.name.startswith("ds-") and (p / "SKILL.md").is_file():
            by_name[p.name] = p
    return [by_name[k] for k in sorted(by_name)]


def names_on_disk():
    return [p.name for p in skill_dirs()]


def names_in_index():
    if not INDEX.is_file():
        return []
    found = []
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("| `ds-"):
            found.append(line.split("`")[1])
    return found


def frontmatter_name(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return ""
    block = text.split("---", 2)[1]
    for line in block.splitlines():
        if line.startswith("name:"):
            return line.split(":", 1)[1].strip().strip('"')
    return ""


def main():
    errors = []
    disk = names_on_disk()
    index = names_in_index()
    if len(disk) != 29:
        errors.append("expected 29 children, found %d" % len(disk))
    if disk != index:
        errors.append("index %s != disk %s" % (index, disk))
    for name in disk:
        skill = next(p for p in skill_dirs() if p.name==name) / "SKILL.md"
        got = frontmatter_name(skill)
        if got != name:
            errors.append("%s frontmatter name %r" % (name, got))
        text = skill.read_text(encoding="utf-8")
        if "## Boundary" not in text:
            errors.append("%s has no ## Boundary heading" % name)
        if "## Stop" not in text and "## Stop when" not in text:
            errors.append("%s has no ## Stop heading" % name)
        if "Misuse delivers" not in text:
            errors.append("%s has no misuse line" % name)
        if "Use this skill when the user asks for this loop by name" in text:
            errors.append("%s still has shared boilerplate" % name)
    parent = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    if "references/children.md" not in parent:
        errors.append("parent does not point at references/children.md")
    if "../" in parent:
        errors.append("parent uses a parent-directory path")
    for name in disk:
        child_text = (next(p for p in skill_dirs() if p.name == name) / "SKILL.md").read_text(encoding="utf-8")
        if "../" in child_text:
            errors.append("%s uses a parent-directory path" % name)
    if errors:
        print("\n".join(errors))
        return 1
    print("OK children=%d" % len(disk))
    return 0


if __name__ == "__main__":
    sys.exit(main())
