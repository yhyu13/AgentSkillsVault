#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SUPPORTED = {
    ".md", ".txt", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif",
    ".mp3", ".m4a", ".wav", ".ogg", ".flac", ".html", ".htm", ".json", ".csv",
}
TEXT_HASH_SUFFIXES = {".md", ".txt"}
FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


def read_text(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def split_frontmatter(text):
    text = text.lstrip("\ufeff")
    match = FRONTMATTER.match(text)
    if not match:
        return {}, text
    data = {}
    for line in match.group(1).splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip().lower()] = value.strip().strip("\"'")
    return data, text[match.end():]


def source_hash(path):
    if path.suffix.lower() in TEXT_HASH_SUFFIXES:
        _, body = split_frontmatter(read_text(path))
        body = body.replace("\r\n", "\n").replace("\r", "\n")
        return hashlib.sha256(body.encode("utf-8")).hexdigest()
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative(path, root):
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def is_sidecar(path, files):
    if path.suffix.lower() != ".md":
        return False
    return any(candidate != path and candidate.stem == path.stem and candidate.suffix.lower() != ".md" for candidate in path.parent.iterdir() if candidate.is_file())


def main():
    parser = argparse.ArgumentParser(description="Inventory raw wiki sources without modifying them.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    raw_root = root / "raw"
    if not raw_root.is_dir():
        print(f"raw directory not found: {raw_root}", file=sys.stderr)
        return 2

    files = sorted(path for path in raw_root.rglob("*") if path.is_file())
    file_set = set(files)
    items = []
    for source in files:
        if is_sidecar(source, file_set):
            continue
        extension = source.suffix.lower()
        sidecar = None
        metadata = {}
        current_hash = None
        unreadable = None
        try:
            current_hash = source_hash(source)
        except OSError as error:
            unreadable = str(error)
        if extension == ".md":
            metadata = split_frontmatter(read_text(source))[0]
        else:
            candidate = source.with_suffix(".md")
            if candidate in file_set:
                sidecar = candidate
                metadata = split_frontmatter(read_text(candidate))[0]
        recorded_hash = metadata.get("sha256", "")
        ingested = metadata.get("ingested", "").lower() == "true"
        if unreadable:
            status = "unreadable"
        elif extension not in SUPPORTED:
            status = "unsupported"
        elif recorded_hash and recorded_hash != current_hash:
            status = "drifted"
        elif extension in TEXT_HASH_SUFFIXES:
            status = "ingested" if ingested else ("extracted" if recorded_hash else "new")
        elif sidecar is None:
            status = "new"
        elif not recorded_hash:
            status = "missing_hash"
        else:
            status = "ingested" if ingested else "extracted"
        items.append({
            "path": relative(source, root),
            "kind": extension.lstrip(".") or "file",
            "bytes": source.stat().st_size,
            "sha256": current_hash,
            "sidecar": relative(sidecar, root) if sidecar else None,
            "recorded_sha256": recorded_hash or None,
            "status": status,
            "supported": extension in SUPPORTED,
            "error": unreadable,
        })

    counts = {}
    for item in items:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    result = {
        "root": str(root),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {"sources": len(items), "status_counts": counts},
        "items": items,
        "exit_code": 0,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"sources={len(items)} status={json.dumps(counts, ensure_ascii=False)}")
        for item in items:
            print(f"{item['status']:12} {item['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
