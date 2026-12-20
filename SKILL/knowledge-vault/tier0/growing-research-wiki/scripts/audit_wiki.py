#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

LAYER_DIRS = ("entities", "concepts", "comparisons", "queries")
REQUIRED_DIRS = ("raw",) + LAYER_DIRS
REQUIRED_FILES = ("SCHEMA.md", "index.md", "log.md")
TEXT_HASH_SUFFIXES = {".md", ".txt"}
TEXT_SCAN_SUFFIXES = {".md", ".txt", ".html", ".htm", ".json", ".yaml", ".yml", ".csv", ".xml", ".svg"}
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")
CITATION = re.compile(r"\^\[([^\]]+)\]")
INDEX_ENTRY = re.compile(r"^\s*[-*]\s+\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]\s*(?:[—–:-]\s*(.+))?$")
URL = re.compile(r"https?://[^\s)>\]]+")
LOG_ENTRY = re.compile(r"^## \[\d{4}-\d{2}-\d{2}\]\s+\w+\s+\|", re.M)
LOG_HEADING = re.compile(r"^## \[", re.M)
FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
REQUIRED_SIDECAR_FIELDS = ("source_kind", "captured", "sha256", "extraction_method", "confidence")
CONFIDENCE_VALUES = {"high", "medium", "low"}
PLACEHOLDERS = {"", "[]", "null", "none", "tbd", "todo", "placeholder", "待补充", "待完善"}
MAX_SCAN_BYTES = 5 * 1024 * 1024
SECRET_RULES = (
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("openai-token", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("connection-string", re.compile(r"(?i)\b(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|redis)://[^\s\"<>]+")),
    ("cookie-header", re.compile(r"(?i)\bcookie\s*:\s*[^\n]{20,}")),
    ("bearer-header", re.compile(r"(?i)\bauthorization\s*:\s*bearer\s+[A-Za-z0-9._~+/=-]{20,}")),
)


def read_text(path):
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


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
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return hashlib.sha256(raw).hexdigest()
        _, body = split_frontmatter(text)
        body = body.replace("\r\n", "\n").replace("\r", "\n")
        return hashlib.sha256(body.encode("utf-8")).hexdigest()
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_citation(value):
    cleaned = value.strip().strip("<>").strip()
    if cleaned.casefold() in PLACEHOLDERS:
        return None, "placeholder"
    cleaned = re.sub(r"#.*$", "", cleaned)
    cleaned = re.sub(r"\s+(?:p\.?|page)\s*\d+.*$", "", cleaned, flags=re.I)
    cleaned = re.sub(r":p\.?\d+$", "", cleaned)
    if URL.match(cleaned):
        return cleaned, None
    if not cleaned.startswith("raw/"):
        return None, "not-raw"
    return cleaned, None


def relative(path, root):
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def add(findings, severity, code, path, message, line=None):
    finding = {"severity": severity, "code": code, "path": path, "message": message}
    if line is not None:
        finding["line"] = line
    findings.append(finding)


def page_title(path, text, metadata):
    if metadata.get("title"):
        return metadata["title"]
    match = re.search(r"^#\s+(.+)$", text, re.M)
    return match.group(1).strip() if match else path.stem


def sidecar_path(source):
    return source.with_suffix(".md") if source.suffix.lower() != ".md" else None


def is_sidecar(path, files):
    if path.suffix.lower() != ".md":
        return False
    return any(candidate != path and candidate.stem == path.stem and candidate.suffix.lower() != ".md" for candidate in path.parent.iterdir() if candidate.is_file())


def raw_reference(root, value):
    raw_root = (root / "raw").resolve()
    cleaned = value.strip().strip("<>")
    if not cleaned.startswith("raw/"):
        return None, "not-raw"
    if ".." in Path(cleaned).parts:
        return None, "parent-traversal"
    candidate = (root / cleaned).resolve()
    if raw_root not in candidate.parents and candidate != raw_root:
        return None, "outside-raw"
    if not candidate.exists():
        return None, "missing"
    if not candidate.is_file():
        return None, "not-file"
    return candidate, None


def parse_index(text):
    entries = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        match = INDEX_ENTRY.match(line)
        if match:
            entries.append({"slug": match.group(1).strip(), "summary": (match.group(2) or "").strip(), "line": line_number})
    return entries


def parse_sources(value):
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        parts = value[1:-1].split(",")
    else:
        parts = [value]
    return [part.strip().strip("\"'") for part in parts if part.strip().strip("\"'")]


def resolve_link(root, target, page_by_stem):
    cleaned = target.strip().strip("/")
    if not cleaned:
        return None
    if ".." in Path(cleaned).parts:
        return None
    lowered = cleaned.lower()
    if lowered.endswith(".md"):
        lowered = lowered[:-3]
    stem = Path(lowered).name
    matches = page_by_stem.get(stem, [])
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        return None
    for candidate in (root / cleaned, root / f"{cleaned}.md"):
        if candidate.exists():
            return candidate
    return None


def main():
    parser = argparse.ArgumentParser(description="Audit a growing research wiki without modifying it.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--fail-on-warning", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"wiki root not found: {root}", file=sys.stderr)
        return 2

    findings = []
    command_error = False
    for name in REQUIRED_DIRS:
        if not (root / name).is_dir():
            add(findings, "blocking", "missing-directory", name, "required directory is missing")
    for name in REQUIRED_FILES:
        if not (root / name).is_file():
            add(findings, "blocking", "missing-file", name, "required file is missing")

    pages = []
    for directory in LAYER_DIRS:
        layer = root / directory
        if layer.is_dir():
            pages.extend(sorted(path for path in layer.rglob("*.md") if path.is_file()))

    page_text = {}
    page_by_stem = {}
    for path in pages:
        page_text[path] = read_text(path)
        page_by_stem.setdefault(path.stem.casefold(), []).append(path)
    for stem, paths in page_by_stem.items():
        if len(paths) > 1:
            add(findings, "blocking", "duplicate-page-stem", relative(paths[0], root), "multiple wiki pages share the same stem; qualify links or rename pages")

    index_text = read_text(root / "index.md") if (root / "index.md").is_file() else ""
    index_entries = parse_index(index_text)
    index_by_slug = {}
    for entry in index_entries:
        index_by_slug.setdefault(entry["slug"].casefold(), []).append(entry)

    inbound = {path: 0 for path in pages}
    titles = {}
    cited_raw = set()
    for path in pages:
        text = page_text[path]
        metadata = split_frontmatter(text)[0]
        title = page_title(path, text, metadata)
        normalized = re.sub(r"\s+", " ", title).strip().casefold()
        titles.setdefault(normalized, []).append(path)
        rel = relative(path, root)
        entries = index_by_slug.get(path.stem.casefold(), [])
        if not entries:
            add(findings, "blocking", "missing-index-entry", rel, "page is not listed in index.md by exact [[slug]]")
        else:
            if len(entries) > 1:
                add(findings, "blocking", "duplicate-index-entry", rel, "page appears more than once in index.md")
            if not any(entry["summary"] for entry in entries):
                add(findings, "blocking", "missing-index-summary", rel, "index entry needs a non-empty one-line summary")
        for target in WIKILINK.findall(text):
            resolved = resolve_link(root, target, page_by_stem)
            if resolved is None:
                add(findings, "blocking", "broken-wikilink", rel, f"wikilink target does not exist or is ambiguous: {target}")
            elif resolved in inbound and resolved != path:
                inbound[resolved] += 1
        citations = {value.strip() for value in CITATION.findall(text)}
        valid_citations = []
        for citation in citations:
            normalized_citation, reason = normalize_citation(citation)
            if reason == "placeholder":
                add(findings, "blocking", "placeholder-provenance", rel, f"citation is a placeholder: {citation}")
                continue
            if reason == "not-raw":
                add(findings, "blocking", "invalid-provenance", rel, f"citation is not a raw/ path: {citation}")
                continue
            if URL.match(normalized_citation):
                valid_citations.append(normalized_citation)
                continue
            _, error = raw_reference(root, normalized_citation)
            if error in {"parent-traversal", "outside-raw"}:
                add(findings, "blocking", "outside-raw-source", rel, f"citation escapes raw/: {citation}")
            elif error == "missing":
                add(findings, "blocking", "missing-raw-source", rel, f"citation does not resolve: {citation}")
            elif error == "not-file":
                add(findings, "blocking", "not-file-source", rel, f"citation points to a directory, not a file: {citation}")
            else:
                valid_citations.append(normalized_citation)
                cited_raw.add(normalized_citation)
        source_values = parse_sources(metadata.get("sources", ""))
        valid_source_values = []
        for value in source_values:
            lowered = value.casefold()
            if lowered in PLACEHOLDERS:
                continue
            if value.startswith("raw/"):
                _, error = raw_reference(root, value)
                if error is None:
                    valid_source_values.append(value)
            elif URL.match(value):
                valid_source_values.append(value)
        if not valid_citations and not valid_source_values:
            add(findings, "blocking", "missing-provenance", rel, "page needs a valid raw citation or a non-placeholder raw path/URL in sources")

    for path, count in inbound.items():
        if count == 0:
            add(findings, "warning", "orphan-page", relative(path, root), "page has no inbound wikilink from another wiki page")
    for normalized, paths in titles.items():
        if len(paths) > 1:
            add(findings, "warning", "duplicate-title", relative(paths[0], root), "normalized title is shared by multiple pages")

    raw_root = root / "raw"
    raw_files = sorted(path for path in raw_root.rglob("*") if path.is_file()) if raw_root.is_dir() else []
    raw_set = set(raw_files)
    for source in raw_files:
        if is_sidecar(source, raw_set):
            continue
        rel = relative(source, root)
        cited = rel in cited_raw
        try:
            actual_hash = source_hash(source)
        except OSError as error:
            add(findings, "blocking", "unreadable-source", rel, f"source cannot be read: {error}")
            command_error = True
            continue
        if source.suffix.lower() == ".md":
            metadata = split_frontmatter(read_text(source))[0]
            recorded = metadata.get("sha256", "")
            ingested = metadata.get("ingested", "").lower() == "true"
            if recorded and recorded != actual_hash:
                add(findings, "blocking", "source-hash-mismatch", rel, "recorded body sha256 does not match current Markdown body")
            elif not recorded and (ingested or cited):
                add(findings, "blocking", "missing-source-hash", rel, "ingested or cited Markdown source has no body sha256")
            continue
        sidecar = source.with_suffix(".md")
        if sidecar not in raw_set:
            severity = "blocking" if cited else "warning"
            add(findings, severity, "missing-sidecar", rel, "non-Markdown source has no same-stem Markdown sidecar")
            continue
        sidecar_text = read_text(sidecar)
        metadata = split_frontmatter(sidecar_text)[0]
        for field in REQUIRED_SIDECAR_FIELDS:
            if not metadata.get(field):
                severity = "blocking" if cited else "warning"
                add(findings, severity, "missing-sidecar-field", relative(sidecar, root), f"sidecar is missing {field}")
        confidence = metadata.get("confidence", "").casefold()
        if confidence and confidence not in CONFIDENCE_VALUES:
            add(findings, "warning", "invalid-confidence", relative(sidecar, root), "confidence must be high, medium, or low")
        recorded = metadata.get("sha256", "")
        if recorded and recorded != actual_hash:
            add(findings, "blocking", "source-hash-mismatch", rel, "recorded sha256 does not match current source bytes")
        elif not recorded and cited:
            add(findings, "blocking", "missing-source-hash", relative(sidecar, root), "cited source has no recorded sha256")

    for citation in sorted(cited_raw):
        _, error = raw_reference(root, citation)
        if error == "missing":
            add(findings, "blocking", "missing-raw-source", citation, "citation path does not exist")
        elif error in {"outside-raw", "parent-traversal"}:
            add(findings, "blocking", "outside-raw-source", citation, "citation must stay under raw/")

    log_path = root / "log.md"
    if log_path.is_file():
        log_text = read_text(log_path)
        valid = len(LOG_ENTRY.findall(log_text))
        headings = len(LOG_HEADING.findall(log_text))
        if headings == 0:
            add(findings, "warning", "empty-log", "log.md", "log has no dated entries")
        elif valid != headings:
            add(findings, "warning", "malformed-log", "log.md", f"{headings - valid} dated heading(s) do not match the log format")

    scan_files = [path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in TEXT_SCAN_SUFFIXES]
    for path in scan_files:
        try:
            if path.stat().st_size > MAX_SCAN_BYTES:
                add(findings, "warning", "secret-scan-skipped", relative(path, root), "file exceeds 5 MiB secret-scan limit; inspect separately")
                continue
            text = read_text(path)
        except OSError as error:
            add(findings, "blocking", "unreadable-text", relative(path, root), f"text file cannot be read: {error}")
            command_error = True
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in SECRET_RULES:
                if pattern.search(line):
                    add(findings, "blocking", "secret-pattern", relative(path, root), f"high-signal {rule} pattern detected; value withheld", line_number)

    counts = {"blocking": 0, "warning": 0, "info": 0}
    for finding in findings:
        counts[finding["severity"]] += 1
    exit_code = 2 if command_error else (1 if counts["blocking"] or (args.fail_on_warning and counts["warning"]) else 0)
    result = {
        "root": str(root),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {"pages": len(pages), "raw_files": len(raw_files), "findings": counts},
        "findings": findings,
        "exit_code": exit_code,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"pages={len(pages)} raw_files={len(raw_files)} blocking={counts['blocking']} warning={counts['warning']} info={counts['info']}")
        for finding in findings:
            location = finding["path"]
            if "line" in finding:
                location += f":{finding['line']}"
            print(f"{finding['severity'].upper():8} {finding['code']:24} {location} - {finding['message']}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
