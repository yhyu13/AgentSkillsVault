#!/usr/bin/env python3
"""Audit an authorized document archive before building a system of record.

This tool is deterministic and local. It does not call an LLM, upload files,
or print file contents. It measures the cheapest pipeline gates first:
inventory, magic-byte type detection, SHA-256 exact duplicates, version
candidates, five-word MinHash/LSH near-duplicate candidates on small text-like
files, sensitive-file isolation, and a routing preview.

Near-duplicate detection is a stdlib approximation for triage; production
archives should replace it with a scalable MinHash/LSH service and PDF-aware
extraction while keeping the same review gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.1.0"
DEFAULT_EXCLUDE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", ".idea", ".vscode", ".next", ".cache", "target",
}
TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".rst", ".json", ".jsonl", ".yaml", ".yml",
    ".toml", ".ini", ".cfg", ".xml", ".html", ".htm", ".csv", ".tsv", ".sql",
}
SKIP_EXTS = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".go",
    ".rs", ".c", ".cpp", ".h", ".hpp", ".cs", ".rb", ".php", ".sh", ".ps1",
    ".bat", ".cmd", ".exe", ".dll", ".so", ".dylib", ".bin", ".lock",
    ".log", ".tmp", ".bak", ".class", ".jar", ".wasm", ".map",
}
OFFICE_EXTS = {".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif"}
SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".kdbx", ".keystore"}
SENSITIVE_NAMES = {
    ".env", ".env.local", ".env.production", "id_rsa", "id_ed25519",
    "credentials", "credentials.json", "secrets.json", "netrc", ".netrc",
}
SECRET_PATTERNS = [
    re.compile(r"(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|password|passwd|client[_-]?secret)[ ]*[:=][ ]*[A-Za-z0-9_-]{12,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?:sk|ghp|xox[baprs])[-_][A-Za-z0-9_-]{16,}"),
    re.compile(r"(?i)bearer[ ]+[A-Za-z0-9._~+/=-]{20,}"),
    re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    re.compile(r"(?i)(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s]+"),
]
VERSION_RE = re.compile(
    r"(?i)(?:[\s._-]*(?:final|draft|copy|rev\d+|v\d+|20\d{6}|20\d{2}[-_]\d{2}[-_]\d{2}))+$"
)
COPY_RE = re.compile(r"(?i)(?:\s*\(\d+\)|\s*-\s*copy(?:\s*\d+)?)$")
TOKEN_RE = re.compile(r"[a-z0-9]+")
PRIME = (1 << 61) - 1
NUM_PERM = 32
BANDS = 16
ROWS = NUM_PERM // BANDS
SHINGLE_SIZE = 5


def is_sensitive(name: str) -> bool:
    lower = name.lower()
    if lower in SENSITIVE_NAMES or lower.startswith(".env."):
        return True
    if lower.startswith("id_rsa") or lower.startswith("id_ed25519"):
        return True
    return Path(lower).suffix in SENSITIVE_SUFFIXES


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_stem(name: str) -> str:
    stem = Path(name).stem.lower()
    previous = None
    while previous != stem:
        previous = stem
        stem = VERSION_RE.sub("", stem)
        stem = COPY_RE.sub("", stem)
        stem = re.sub(r"[\s._-]+$", "", stem)
    return stem or Path(name).stem.lower()


def sniff_type(path: Path) -> str:
    """Classify a file from magic bytes and printable-text heuristics."""
    try:
        with path.open("rb") as handle:
            head = handle.read(4096)
    except OSError:
        return "unreadable"
    if not head:
        return "empty"
    if head.lstrip(b"\x00\t\n\r ").startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(path) as archive:
                names = set(archive.namelist())
        except Exception:
            return "zip_archive"
        if "xl/workbook.xml" in names:
            return "zip_ooxml_xlsx"
        if "word/document.xml" in names:
            return "zip_ooxml_docx"
        if "ppt/presentation.xml" in names:
            return "zip_ooxml_pptx"
        return "zip_archive"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image_png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image_jpeg"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "image_gif"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        try:
            with path.open("rb") as handle:
                ole = handle.read(1024 * 1024)
        except OSError:
            return "ole_office"
        if "PowerPoint Document".encode("utf-16le") in ole:
            return "ole_ppt"
        if "WordDocument".encode("utf-16le") in ole:
            return "ole_doc"
        if "Workbook".encode("utf-16le") in ole or b"B\x00o\x00o\x00k\x00" in ole:
            return "ole_xls"
        return "ole_office"
    if head.startswith(b"MZ"):
        return "binary_pe"
    if head.startswith(b"\x7fELF"):
        return "binary_elf"
    sample = head[:2048]
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "text"
    if b"\x00" in sample:
        trimmed = sample[: len(sample) // 2 * 2]
        for enc in ("utf-16-le", "utf-16-be"):
            try:
                decoded = trimmed.decode(enc)
            except UnicodeDecodeError:
                continue
            if decoded and len(decoded) >= 4:
                printable = sum(1 for ch in decoded if ch.isprintable() or ch in "\r\n\t") / len(decoded)
                if printable >= 0.85:
                    return "text"
        return "binary"
    try:
        text = sample.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = sample.decode("latin-1")
        except UnicodeDecodeError:
            return "binary"
    printable = sum(1 for ch in text if ch.isprintable() or ch in "\r\n\t")
    if text and printable / len(text) >= 0.85:
        return "text"
    return "binary"


def route_for(path: Path, size: int, min_bytes: int, detected: str) -> str:
    suffix = path.suffix.lower()
    if size < min_bytes:
        return "skip_small"
    if detected in {"zip_ooxml_xlsx", "ole_xls"}:
        return "spreadsheet_sheet_route"
    if detected == "pdf" or detected in {"zip_ooxml_docx", "zip_ooxml_pptx", "ole_doc", "ole_ppt"}:
        return "page_level_parse"
    if detected == "ole_office":
        return "unknown_manual_route"
    if detected in {"binary", "binary_pe", "binary_elf", "zip_archive"} or suffix in SKIP_EXTS:
        return "skip_code_or_binary"
    if detected.startswith("image_"):
        return "vision_or_ocr"
    if detected == "text":
        return "spreadsheet_sheet_route" if suffix in {".csv", ".tsv"} else "text_extract"
    if suffix in {".xlsx", ".xls", ".csv", ".tsv"}:
        return "spreadsheet_sheet_route"
    if suffix in {".pdf", ".pptx", ".ppt", ".docx", ".doc"}:
        return "page_level_parse"
    if suffix in IMAGE_EXTS:
        return "vision_or_ocr"
    if suffix in TEXT_EXTS:
        return "text_extract"
    return "unknown_manual_route"


def looks_like_secret(path: Path, detected: str, suffix: str) -> bool:
    try:
        with path.open("rb") as handle:
            tail = b""
            while True:
                chunk = handle.read(1024 * 1024)
                if not chunk:
                    break
                data = tail + chunk
                texts = [data.decode("utf-8", errors="ignore")]
                if data.startswith(b"\xfe\xff"):
                    texts.append(data.decode("utf-16-be", errors="ignore"))
                elif data.startswith(b"\xff\xfe"):
                    texts.append(data.decode("utf-16-le", errors="ignore"))
                elif b"\x00" in data[:4096]:
                    texts.append(data.decode("utf-16-le", errors="ignore"))
                    texts.append(data.decode("utf-16-be", errors="ignore"))
                if any(pattern.search(text) for text in texts for pattern in SECRET_PATTERNS):
                    return True
                tail = data[-1024:]
    except OSError:
        return False
    return False


def extension_mismatch(suffix: str, detected: str) -> str | None:
    if not suffix:
        return None
    if suffix == ".pdf" and detected not in {"pdf", "unreadable", "empty"}:
        return f"declared .pdf but detected {detected}"
    legacy_expected = {".doc": "ole_doc", ".xls": "ole_xls", ".ppt": "ole_ppt"}
    if suffix in legacy_expected and detected not in {legacy_expected[suffix], "ole_office", "unreadable", "empty"}:
        return f"declared {suffix} but detected {detected}"
    ooxml_expected = {".xlsx": "zip_ooxml_xlsx", ".docx": "zip_ooxml_docx", ".pptx": "zip_ooxml_pptx"}
    if suffix in ooxml_expected and detected not in {ooxml_expected[suffix], "zip_ooxml", "unreadable", "empty"}:
        return f"declared {suffix} but detected {detected}"
    if suffix in IMAGE_EXTS and not detected.startswith("image_"):
        return f"declared {suffix} but detected {detected}"
    if suffix in TEXT_EXTS and detected not in {"text", "empty", "unreadable"}:
        return f"declared {suffix} but detected {detected}"
    if suffix in {".exe", ".dll", ".so"} and detected not in {"binary", "binary_pe", "binary_elf"}:
        return f"declared {suffix} but detected {detected}"
    return None


def shingles_for_text(text: str, shingle_size: int = SHINGLE_SIZE) -> set[str]:
    tokens = TOKEN_RE.findall(text.lower())
    if not tokens:
        return set()
    if len(tokens) < shingle_size:
        return {" ".join(tokens)}
    return {" ".join(tokens[i:i + shingle_size]) for i in range(len(tokens) - shingle_size + 1)}


def minhash_signature(shingles: set[str]) -> tuple[int, ...]:
    if not shingles:
        return tuple([0] * NUM_PERM)
    base_hashes = [
        int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")
        for s in shingles
    ]
    sig = []
    for i in range(NUM_PERM):
        a = 48271 * (i + 1) + 1
        b = 69621 * (i + 1) + 7
        sig.append(min(((a * h + b) % PRIME) for h in base_hashes))
    return tuple(sig)


def jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def near_duplicate_groups(text_items, threshold: float) -> list[dict]:
    buckets: dict[tuple, list[int]] = defaultdict(list)
    signatures = []
    sets = []
    for idx, (_path, _size, shingles, _digest) in enumerate(text_items):
        sig = minhash_signature(shingles)
        signatures.append(sig)
        sets.append(shingles)
        for band in range(BANDS):
            key = (band, sig[band * ROWS:(band + 1) * ROWS])
            buckets[key].append(idx)

    seen_pairs: set[tuple[int, int]] = set()
    groups: list[dict] = []
    for members in buckets.values():
        if len(members) < 2:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                pair = (min(members[i], members[j]), max(members[i], members[j]))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                left, right = pair
                if text_items[left][3] == text_items[right][3]:
                    continue  # exact duplicates are reported in their own section
                score = jaccard(sets[left], sets[right])
                if score >= threshold:
                    groups.append({
                        "score": round(score, 3),
                        "files": [
                            {"path": str(text_items[left][0]), "bytes": text_items[left][1], "sha256": text_items[left][3]},
                            {"path": str(text_items[right][0]), "bytes": text_items[right][1], "sha256": text_items[right][3]},
                        ],
                    })
    groups.sort(key=lambda item: (-item["score"], item["files"][0]["path"]))
    return groups


def audit_archive(root: str, args) -> dict:
    root_label = Path(root).as_posix()
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise SystemExit(f"root is not a directory: {root_path}")
    excluded_dirs = set(DEFAULT_EXCLUDE_DIRS)
    for name in (getattr(args, "exclude_dir", None) or []):
        excluded_dirs.add(name)
    max_files = int(args.max_files)
    min_bytes = int(args.min_bytes)
    text_max_bytes = int(args.text_max_bytes)

    files = []
    skipped_symlinks = 0
    remaining_unscanned = 0
    skipped_symlink_dirs = 0
    pruned_excluded_dirs = 0
    skipped_sensitive = []
    unreadable = []
    excluded_hit = Counter()
    truncated = False

    def _on_walk_error(exc):
        bad = Path(getattr(exc, "filename", None) or root_path)
        try:
            rel = bad.relative_to(root_path)
        except ValueError:
            rel = bad
        unreadable.append({"path": str(rel), "error": f"{type(exc).__name__}: {exc}"})

    for dirpath, dirnames, filenames in os.walk(root_path, followlinks=False, onerror=_on_walk_error):
        kept_dirs = []
        for name in list(dirnames):
            candidate = Path(dirpath) / name
            if candidate.is_symlink():
                skipped_symlink_dirs += 1
                continue
            if name in excluded_dirs:
                excluded_hit[name] += 1
                pruned_excluded_dirs += 1
                continue
            kept_dirs.append(name)
        dirnames[:] = sorted(kept_dirs)

        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if path.is_symlink():
                skipped_symlinks += 1
                continue
            rel = path.relative_to(root_path)
            if is_sensitive(filename):
                skipped_sensitive.append({"path": str(rel), "reason": "sensitive_filename"})
                continue
            if len(files) >= max_files:
                truncated = True
                remaining_unscanned += 1
                continue
            try:
                stat = path.stat()
            except OSError as exc:
                unreadable.append({"path": str(rel), "error": str(exc)})
                continue
            detected = sniff_type(path)
            suffix = path.suffix.lower()
            if looks_like_secret(path, detected, suffix):
                skipped_sensitive.append({"path": str(rel), "reason": "secret_content_pattern"})
                continue
            mismatch = extension_mismatch(suffix, detected)
            files.append({
                "path": rel,
                "abs": path,
                "bytes": stat.st_size,
                "mtime_utc": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                "suffix": suffix,
                "detected_type": detected,
                "extension_mismatch": mismatch,
                "route": route_for(path, stat.st_size, min_bytes, detected),
            })

    hashes: dict[str, list[dict]] = defaultdict(list)
    for item in files:
        try:
            digest = sha256_file(item["abs"])
        except OSError as exc:
            unreadable.append({"path": str(item["path"]), "error": str(exc)})
            continue
        item["sha256"] = digest
        hashes[digest].append(item)

    exact_groups = []
    for digest, members in hashes.items():
        if len(members) > 1:
            exact_groups.append({
                "sha256": digest,
                "bytes_each": members[0]["bytes"],
                "count": len(members),
                "reclaimable_bytes": members[0]["bytes"] * (len(members) - 1),
                "files": [str(m["path"]) for m in sorted(members, key=lambda x: str(x["path"]))],
            })
    exact_groups.sort(key=lambda g: (-g["reclaimable_bytes"], g["files"][0]))

    version_candidates: dict[str, list[dict]] = defaultdict(list)
    for item in files:
        version_candidates[normalize_stem(item["path"].name)].append(item)
    superseded_groups = []
    for base, members in sorted(version_candidates.items()):
        unique_hashes = {m.get("sha256") for m in members}
        if len(members) > 1 and len(unique_hashes) > 1:
            superseded_groups.append({
                "normalized_stem": base,
                "count": len(members),
                "files": [
                    {"path": str(m["path"]), "bytes": m["bytes"], "sha256": m.get("sha256")}
                    for m in sorted(members, key=lambda x: str(x["path"]))
                ],
            })

    duplicate_hashes = {g["sha256"] for g in exact_groups}
    text_items = []
    for item in files:
        if item["suffix"] not in TEXT_EXTS or item["bytes"] > text_max_bytes:
            continue
        if item.get("sha256") in duplicate_hashes:
            continue  # avoid double-counting exact duplicates as near duplicates
        try:
            text = item["abs"].read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            unreadable.append({"path": str(item["path"]), "error": str(exc)})
            continue
        shingles = shingles_for_text(text, SHINGLE_SIZE)
        if shingles:
            text_items.append((item["path"], item["bytes"], shingles, item.get("sha256", "")))
    near_groups = near_duplicate_groups(text_items, float(args.near_threshold))

    if truncated:
        unreadable.append({"path": ".", "error": f"max_files_limit_reached:remaining={remaining_unscanned}"})

    route_counts = Counter(item["route"] for item in files)
    detected_counts = Counter(item["detected_type"] for item in files)
    ext_counts = Counter(item["suffix"] or "(none)" for item in files)
    mismatches = [
        {"path": str(item["path"]), "suffix": item["suffix"],
         "detected_type": item["detected_type"], "issue": item["extension_mismatch"]}
        for item in files if item["extension_mismatch"]
    ]
    total_bytes = sum(item["bytes"] for item in files)
    duplicate_files = sum(g["count"] - 1 for g in exact_groups)
    duplicate_bytes = sum(g["reclaimable_bytes"] for g in exact_groups)

    signals = []
    if skipped_sensitive:
        signals.append({
            "severity": "high",
            "code": "SENSITIVE_FILES_ISOLATED",
            "message": f"{len(skipped_sensitive)} secret-like files were isolated and not read.",
            "action": "Exclude or relocate these paths before any extraction run; never send them to a model.",
        })
    if truncated:
        signals.append({
            "severity": "high",
            "code": "SCAN_TRUNCATED",
            "message": f"Scan stopped at max_files={max_files}; {remaining_unscanned} eligible files remain unscanned.",
            "action": "Increase --max-files or split the archive into smaller authorized roots; do not treat this inventory as complete.",
        })
    real_unreadable = [
        item for item in unreadable
        if not str(item.get("error", "")).startswith("max_files_limit_reached")
    ]
    if real_unreadable:
        signals.append({
            "severity": "high",
            "code": "UNREADABLE_PATHS",
            "message": f"{len(real_unreadable)} paths could not be read.",
            "action": "Resolve access errors before calling the inventory complete.",
        })
    if mismatches:
        signals.append({
            "severity": "medium",
            "code": "EXTENSION_MISMATCH",
            "message": f"{len(mismatches)} files have magic bytes inconsistent with their extension.",
            "action": "Route by detected type, not extension; review mislabeled files before parsing.",
        })
    if exact_groups:
        signals.append({
            "severity": "medium",
            "code": "EXACT_DUPLICATES_FOUND",
            "message": f"{duplicate_files} redundant files reclaim {duplicate_bytes} bytes.",
            "action": "Quarantine after owner approval; keep one canonical path and catalog every copy.",
        })
    if superseded_groups:
        signals.append({
            "severity": "medium",
            "code": "VERSION_CANDIDATES_FOUND",
            "message": f"{len(superseded_groups)} filename groups look like competing versions.",
            "action": "Resolve effective version and effective date explicitly before loading rows.",
        })
    if near_groups:
        signals.append({
            "severity": "low",
            "code": "NEAR_DUPLICATES_FOUND",
            "message": f"{len(near_groups)} text pairs exceed Jaccard {args.near_threshold} on the sampled scope.",
            "action": "Review merge candidates; do not treat a text score alone as authoritative.",
        })
    if any(x["route"] == "skip_small" for x in files):
        count_small = sum(1 for x in files if x["route"] == "skip_small")
        signals.append({
            "severity": "low",
            "code": "SMALL_FILES_REMAIN",
            "message": f"{count_small} files are below {min_bytes} bytes and routed to skip_small.",
            "action": "Confirm that small files are boilerplate or metadata, not high-value one-page memos.",
        })

    next_steps = []
    if skipped_sensitive:
        next_steps.append("Move secret-like files outside the authorized extraction root.")
    if truncated:
        next_steps.append("Re-run the inventory with a higher max_files or a narrower root.")
    if mismatches:
        next_steps.append("Route mismatched-extension files by their magic-byte detected type.")
    if exact_groups:
        next_steps.append("Create a quarantine list from exact_duplicates; keep one canonical copy per hash.")
    if superseded_groups:
        next_steps.append("Ask the archive owner to confirm effective versions for superseded_candidates.")
    next_steps.append("Route page-level documents through text-layer → OCR → small-VLM triage.")
    next_steps.append("Attach source_doc, source_page, confidence, and extraction_run to every extracted field.")
    next_steps.append("Hold gray-band entity merges for human review and write every merge to a reversible log.")

    manifest = []
    for item in sorted(files, key=lambda x: str(x["path"])):
        manifest.append({
            "path": str(item["path"]),
            "bytes": item["bytes"],
            "sha256": item.get("sha256"),
            "detected_type": item["detected_type"],
            "extension_mismatch": item["extension_mismatch"],
            "route": item["route"],
        })
    manifest_sha256 = hashlib.sha256(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    generated_at = getattr(args, "generated_at", None) or os.environ.get("AUDIT_GENERATED_AT") or None
    return {
        "tool": "filesystem-to-system-of-record/audit_archive.py",
        "version": VERSION,
        "generated_at": generated_at,
        "root": str(root),
        "root_label": root_label,
        "parameters": {
            "min_bytes": min_bytes,
            "max_files": max_files,
            "text_max_bytes": text_max_bytes,
            "near_threshold": float(args.near_threshold),
            "near_shingle_words": SHINGLE_SIZE,
            "excluded_dirs": sorted(excluded_dirs),
            "num_perm": NUM_PERM,
            "bands": BANDS,
            "rows": ROWS,
        },
        "summary": {
            "files_scanned": len(files),
            "total_bytes": total_bytes,
            "route_counts": dict(sorted(route_counts.items())),
            "detected_type_counts": dict(sorted(detected_counts.items())),
            "extension_mismatches": len(mismatches),
            "extension_top": ext_counts.most_common(12),
            "excluded_dirs_hit": dict(excluded_hit),
            "pruned_excluded_dirs": pruned_excluded_dirs,
            "skipped_symlink_files": skipped_symlinks,
            "skipped_symlink_dirs": skipped_symlink_dirs,
            "sensitive_files": len(skipped_sensitive),
            "unreadable": len(unreadable),
            "scan_truncated": truncated,
            "remaining_unscanned": remaining_unscanned,
            "unreadable_or_truncated": len(unreadable),
            "exact_duplicate_groups": len(exact_groups),
            "exact_duplicate_redundant_files": duplicate_files,
            "exact_duplicate_reclaimable_bytes": duplicate_bytes,
            "exact_duplicate_ratio_by_bytes": round(duplicate_bytes / total_bytes, 4) if total_bytes else 0.0,
            "superseded_candidate_groups": len(superseded_groups),
            "near_duplicate_pairs": len(near_groups),
            "near_duplicate_scope": f"text-like files <= {text_max_bytes} bytes; {SHINGLE_SIZE}-word shingles; exact duplicates excluded",
        },
        "signals": signals,
        "next_steps": next_steps,
        "manifest_sha256": manifest_sha256,
        "files": manifest,
        "exact_duplicates": exact_groups,
        "superseded_candidates": superseded_groups,
        "near_duplicates": near_groups,
        "extension_mismatch_files": mismatches,
        "sensitive_paths": skipped_sensitive,
        "unreadable": unreadable,
    }


def render_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# Archive Audit — System of Record Readiness",
        "",
        (f"Generated: {report['generated_at']}" if report.get("generated_at") else "Generated: deterministic (set --generated-at or AUDIT_GENERATED_AT for a run timestamp)"),
        f"Root: `{report.get('root_label', report['root'])}`",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Files scanned | {s['files_scanned']} |",
        f"| Total bytes | {s['total_bytes']} |",
        f"| Scan truncated | {s['scan_truncated']} (remaining {s.get('remaining_unscanned', 0)}) |",
        f"| Exact duplicate groups | {s['exact_duplicate_groups']} |",
        f"| Redundant exact copies | {s['exact_duplicate_redundant_files']} |",
        f"| Reclaimable bytes | {s['exact_duplicate_reclaimable_bytes']} |",
        f"| Superseded candidate groups | {s['superseded_candidate_groups']} |",
        f"| Near-duplicate pairs | {s['near_duplicate_pairs']} |",
        f"| Extension mismatches | {s['extension_mismatches']} |",
        f"| Sensitive files isolated | {s['sensitive_files']} |",
        f"| Unreadable / truncated markers | {s['unreadable_or_truncated']} |",
        f"| Skipped symlink dirs / files | {s['skipped_symlink_dirs']} / {s['skipped_symlink_files']} |",
        "",
        "## Routing Preview",
        "",
        "| Route | Files |",
        "|---|---:|",
    ]
    for key, value in s["route_counts"].items():
        lines.append(f"| {key} | {value} |")
    lines += ["", "## Signals", ""]
    if not report["signals"]:
        lines.append("- No blocking signals in this scan.")
    for item in report["signals"]:
        lines.append(f"- **{item['severity'].upper()} / {item['code']}**: {item['message']} Action: {item['action']}")
    lines += ["", "## Exact Duplicate Groups (top 10)", ""]
    if not report["exact_duplicates"]:
        lines.append("- None")
    for group in report["exact_duplicates"][:10]:
        lines.append(f"- {group['count']} copies · {group['bytes_each']} bytes each · reclaim {group['reclaimable_bytes']} bytes")
        for name in group["files"][:6]:
            lines.append(f"  - `{name}`")
    lines += ["", "## Superseded Candidate Groups (top 10)", ""]
    if not report["superseded_candidates"]:
        lines.append("- None")
    for group in report["superseded_candidates"][:10]:
        lines.append(f"- stem `{group['normalized_stem']}` · {group['count']} files")
        for member in group["files"][:6]:
            lines.append(f"  - `{member['path']}` ({member['bytes']} bytes)")
    lines += ["", "## Near-Duplicate Pairs (top 10)", ""]
    if not report["near_duplicates"]:
        lines.append(f"- None above threshold {report['parameters']['near_threshold']} in scope: {s['near_duplicate_scope']}")
    for pair in report["near_duplicates"][:10]:
        lines.append(f"- Jaccard {pair['score']}")
        for member in pair["files"]:
            lines.append(f"  - `{member['path']}`")
    lines += ["", "## Extension Mismatches", ""]
    if not report.get("extension_mismatch_files"):
        lines.append("- None")
    for item in report.get("extension_mismatch_files", [])[:20]:
        lines.append(f"- `{item['path']}`: {item['issue']}")
    lines += ["", "## Sensitive Paths (isolated, content not printed)", ""]
    if not report.get("sensitive_paths"):
        lines.append("- None")
    for item in report.get("sensitive_paths", [])[:30]:
        lines.append(f"- `{item['path']}` — {item['reason']}")
    lines += ["", "## Unreadable / Truncated", ""]
    if not report.get("unreadable"):
        lines.append("- None")
    for item in report.get("unreadable", [])[:30]:
        lines.append(f"- `{item['path']}`: {item['error']}")
    lines += ["", "## File Manifest", ""]
    lines.append(f"- Files in manifest: {s['files_scanned']}")
    lines.append(f"- Manifest SHA-256: `{report.get('manifest_sha256','')}`")
    lines += ["", "## Next Steps", ""]
    for step in report["next_steps"]:
        lines.append(f"- {step}")
    lines += [
        "",
        "## Acceptance Boundary",
        "",
        "This audit proves only local inventory, hashing, magic-byte detection, candidate signals, and routing preview. It does not prove extraction accuracy, entity-resolution correctness, or schema completeness.",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Audit a document archive for system-of-record readiness.")
    parser.add_argument("root", help="Authorized archive root to scan")
    parser.add_argument("--out", required=True, help="Path to JSON report")
    parser.add_argument("--md", default="", help="Path to Markdown report (default: alongside JSON)")
    parser.add_argument("--min-bytes", type=int, default=2000, help="Route smaller files to skip_small")
    parser.add_argument("--max-files", type=int, default=5000, help="Hard cap for one scan")
    parser.add_argument("--text-max-bytes", type=int, default=262144, help="Max text file size for near-duplicate check")
    parser.add_argument("--near-threshold", type=float, default=0.55, help="Jaccard threshold for near-duplicate candidates")
    parser.add_argument("--exclude-dir", action="append", default=[], help="Extra directory name to exclude")
    parser.add_argument("--fail-on-sensitive", action="store_true", help="Exit 2 if secret-like files are found")
    parser.add_argument("--fail-on-duplicates", action="store_true", help="Exit 3 if exact duplicates are found")
    parser.add_argument("--allow-truncated", action="store_true", help="Exit 0 even when max_files truncated the scan")
    parser.add_argument("--generated-at", default="", help="Optional run timestamp for report metadata; omit for byte-deterministic output")
    args = parser.parse_args(argv)

    report = audit_archive(args.root, args)
    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path = Path(args.md).expanduser().resolve() if args.md else out_path.with_suffix(".md")
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(render_markdown(report), encoding="utf-8")

    print(f"audit: files={report['summary']['files_scanned']} exact_groups={report['summary']['exact_duplicate_groups']} "
          f"sensitive={report['summary']['sensitive_files']} truncated={report['summary']['scan_truncated']} -> {out_path}")
    print(f"near_scope: {report['summary']['near_duplicate_scope']}")
    if args.fail_on_sensitive and report["summary"]["sensitive_files"]:
        return 2
    if args.fail_on_duplicates and report["summary"]["exact_duplicate_groups"]:
        return 3
    if report["summary"]["scan_truncated"] and not args.allow_truncated:
        return 4
    real_unreadable = [
        item for item in report.get("unreadable", [])
        if not str(item.get("error", "")).startswith("max_files_limit_reached")
    ]
    if real_unreadable:
        return 5
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
