#!/usr/bin/env python3
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
ASSETS = SKILL_ROOT / "assets"
DIRECTORIES = (
    "raw/articles",
    "raw/papers",
    "raw/screenshots",
    "raw/transcripts",
    "raw/notes",
    "entities",
    "concepts",
    "comparisons",
    "queries",
)
FILES = {
    "SCHEMA.md": "SCHEMA.template.md",
    "index.md": "index.template.md",
    "log.md": "log.template.md",
}


def render(template_name, domain, date_text):
    template = (ASSETS / template_name).read_text(encoding="utf-8-sig")
    return template.replace("{{DOMAIN}}", domain).replace("{{DATE}}", date_text)


def path_blocked(root, relative):
    current = root
    for part in Path(relative).parts:
        current = current / part
        if current.exists() and not current.is_dir():
            return current
    return None


def main():
    parser = argparse.ArgumentParser(description="Initialize a growing research wiki without overwriting files.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--domain", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    domain = args.domain.strip()
    if not domain:
        print("domain must not be empty", file=sys.stderr)
        return 2
    if root.exists() and not root.is_dir():
        print(f"root is not a directory: {root}", file=sys.stderr)
        return 2

    conflicts = [name for name in FILES if (root / name).exists()]
    blocked = []
    for name in DIRECTORIES:
        hit = path_blocked(root, name)
        if hit is not None:
            blocked.append({"path": name, "existing_file": str(hit)})
    planned_dirs = [name for name in DIRECTORIES if not (root / name).is_dir()]
    planned_files = [name for name in FILES if not (root / name).exists()]
    result = {
        "root": str(root),
        "domain": domain,
        "dry_run": args.dry_run,
        "planned_directories": planned_dirs,
        "planned_files": planned_files,
        "conflicts": conflicts,
        "blocked_paths": blocked,
    }

    if conflicts or blocked:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if conflicts else 2
    if args.dry_run:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    date_text = datetime.now(timezone.utc).date().isoformat()
    try:
        root.mkdir(parents=True, exist_ok=True)
        for name in planned_dirs:
            (root / name).mkdir(parents=True, exist_ok=True)
        for name in planned_files:
            content = render(FILES[name], domain, date_text)
            (root / name).write_text(content, encoding="utf-8", newline="\n")
    except OSError as error:
        result["created"] = False
        result["error"] = str(error)
        print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2

    result["created"] = True
    result["date"] = date_text
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
