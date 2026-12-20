#!/usr/bin/env python3
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INIT = ROOT / "init_wiki.py"
INVENTORY = ROOT / "inventory_sources.py"
AUDIT = ROOT / "audit_wiki.py"


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8")


def expect(name, condition, detail):
    if not condition:
        print(f"FAIL {name}: {detail}")
        raise SystemExit(1)
    print(f"PASS {name}: {detail}")


def body_hash(text):
    if text.startswith("---"):
        parts = text.split("---", 2)
        body = parts[2] if len(parts) == 3 else text
    else:
        body = text
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def init_wiki(path):
    result = run(INIT, "--root", str(path), "--domain", "selftest research")
    expect("init", result.returncode == 0, result.stdout.strip())


def append_index(wiki, slug, summary):
    index = wiki / "index.md"
    with index.open("a", encoding="utf-8") as handle:
        handle.write(f"\n- [[{slug}]] — {summary}\n")


def append_log(wiki, subject):
    log = wiki / "log.md"
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"\n## [2026-01-01] ingest | {subject}\n\n- Created: selftest\n")


def write_sidecar(wiki, source, fields=None, bom=False):
    sidecar = source.with_suffix(".md")
    metadata = {
        "source_kind": "paper",
        "source_url": "https://example.org/selftest",
        "captured": "2026-01-01",
        "sha256": file_sha(source),
        "extraction_method": "direct",
        "confidence": "high",
    }
    if fields:
        metadata.update(fields)
    lines = ["---"] + [f"{key}: {value}" for key, value in metadata.items() if value is not None] + ["---", "", "# Extract", "", "A selftest source.", ""]
    text = "\n".join(lines)
    sidecar.write_text(("\ufeff" if bom else "") + text, encoding="utf-8")
    return sidecar


def write_page(wiki, layer, slug, citation, title=None, index_summary="selftest page", add_index=True):
    page = wiki / layer / f"{slug}.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        f"---\ntitle: {title or slug}\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\ntags: [method]\nsources: [{citation}]\nconfidence: high\n---\n\n# {title or slug}\n\nA supported claim. ^[{citation}]\n",
        encoding="utf-8",
    )
    if add_index:
        append_index(wiki, slug, index_summary)
    return page


def audit(wiki):
    result = run(AUDIT, "--root", str(wiki), "--json")
    return result, json.loads(result.stdout)


def codes(payload):
    return {finding["code"] for finding in payload["findings"]}


def main():
    with tempfile.TemporaryDirectory(prefix="growing-wiki-selftest-") as temp:
        base = Path(temp)
        wiki = base / "wiki"
        init_wiki(wiki)
        expect("structure", all((wiki / name).exists() for name in ("SCHEMA.md", "index.md", "log.md", "raw", "entities", "concepts", "comparisons", "queries")), "required files and directories exist")

        conflict = run(INIT, "--root", str(wiki), "--domain", "selftest research")
        expect("no-overwrite", conflict.returncode == 1, "second initialization refuses to overwrite policy files")

        clean, clean_json = audit(wiki)
        expect("clean-audit", clean.returncode == 0 and clean_json["summary"]["findings"]["blocking"] == 0, "fresh wiki has no blocking findings")

        paper = wiki / "raw" / "papers" / "paper.pdf"
        paper.write_bytes(b"%PDF-1.4\nselftest\n")
        write_sidecar(wiki, paper)
        write_page(wiki, "entities", "paper", "raw/papers/paper.pdf", "Paper entity")
        append_log(wiki, "Paper source")

        inventory = run(INVENTORY, "--root", str(wiki), "--json")
        inventory_json = json.loads(inventory.stdout)
        statuses = {item["path"]: item["status"] for item in inventory_json["items"]}
        expect("inventory", inventory.returncode == 0 and statuses.get("raw/papers/paper.pdf") == "extracted", "inventory recognizes a sourced paper")

        healthy, healthy_json = audit(wiki)
        expect("provenance-audit", healthy.returncode == 0 and healthy_json["summary"]["findings"]["blocking"] == 0, "indexed page with matching source hash passes")

        paper.write_bytes(paper.read_bytes() + b"drift\n")
        drift, drift_json = audit(wiki)
        expect("binary-hash-drift", drift.returncode == 1 and "source-hash-mismatch" in codes(drift_json), "changed non-Markdown source is detected")
        paper.write_bytes(b"%PDF-1.4\nselftest\n")

        note = wiki / "raw" / "notes" / "field-notes.md"
        note_body = "# Field notes\n\nA stable Markdown source.\n"
        note.write_text(f"---\nsource_kind: note\ncaptured: 2026-01-01\nsha256: {body_hash(note_body)}\nextraction_method: direct\nconfidence: high\n---\n\n{note_body}", encoding="utf-8")
        write_page(wiki, "concepts", "field-notes", "raw/notes/field-notes.md", "Field notes")
        markdown_clean, markdown_clean_json = audit(wiki)
        expect("markdown-source", markdown_clean.returncode == 0 and markdown_clean_json["summary"]["findings"]["blocking"] == 0, "Markdown source with a body hash passes")
        note.write_text(note.read_text(encoding="utf-8") + "\nchanged\n", encoding="utf-8")
        markdown_drift, markdown_drift_json = audit(wiki)
        expect("markdown-hash-drift", markdown_drift.returncode == 1 and "source-hash-mismatch" in codes(markdown_drift_json), "changed Markdown body is detected")
        note.write_text(f"---\nsource_kind: note\ncaptured: 2026-01-01\nsha256: {body_hash(note_body)}\nextraction_method: direct\nconfidence: high\n---\n\n{note_body}", encoding="utf-8")

        bom_pdf = wiki / "raw" / "papers" / "bom.pdf"
        bom_pdf.write_bytes(b"%PDF-1.4\nbom\n")
        write_sidecar(wiki, bom_pdf, bom=True)
        write_page(wiki, "concepts", "bom", "raw/papers/bom.pdf", "BOM source")
        bom_clean, bom_clean_json = audit(wiki)
        expect("bom-sidecar", bom_clean.returncode == 0 and bom_clean_json["summary"]["findings"]["blocking"] == 0, "UTF-8 BOM sidecar still parses")
        bom_pdf.write_bytes(bom_pdf.read_bytes() + b"drift\n")
        bom_drift, bom_drift_json = audit(wiki)
        expect("bom-hash-drift", bom_drift.returncode == 1 and "source-hash-mismatch" in codes(bom_drift_json), "BOM does not hide drift")
        bom_pdf.write_bytes(b"%PDF-1.4\nbom\n")

        agent_page = write_page(wiki, "concepts", "agent", "raw/papers/paper.pdf", "Agent page", add_index=False)
        index = wiki / "index.md"
        index.write_text(index.read_text(encoding="utf-8") + "\n- [[hermes-agent]] — boundary page\n", encoding="utf-8")
        missing_index, missing_index_json = audit(wiki)
        expect("exact-index-entry", missing_index.returncode == 1 and "missing-index-entry" in codes(missing_index_json), "a substring of another index entry does not count")
        agent_page.unlink()
        index.write_text(index.read_text(encoding="utf-8").replace("\n- [[hermes-agent]] — boundary page\n", ""), encoding="utf-8")

        html = wiki / "raw" / "articles" / "page.html"
        html.write_text("<html><body>token=ghp_abcdefghijklmnopqrstuvwxyz123456</body></html>\n", encoding="utf-8")
        write_sidecar(wiki, html)
        secret, secret_json = audit(wiki)
        expect("html-secret-scan", secret.returncode == 1 and "secret-pattern" in codes(secret_json), "HTML captures are scanned for secrets")
        html.unlink()
        html.with_suffix(".md").unlink()

        spaced = wiki / "raw" / "papers" / "my paper.pdf"
        spaced.write_bytes(b"%PDF-1.4\nspaced\n")
        write_sidecar(wiki, spaced)
        write_page(wiki, "concepts", "spaced", "raw/papers/my paper.pdf", "Spaced path")
        spaced_audit, spaced_json = audit(wiki)
        expect("space-citation", spaced_audit.returncode == 0 and "missing-raw-source" not in codes(spaced_json), "citation paths with spaces resolve exactly")

        escape = write_page(wiki, "concepts", "escape", "raw/../../outside.md", "Escape page")
        escape_audit, escape_json = audit(wiki)
        expect("raw-containment", escape_audit.returncode == 1 and "outside-raw-source" in codes(escape_json), "citations cannot escape raw/")
        escape.unlink()

        no_summary = write_page(wiki, "concepts", "no-summary", "raw/papers/paper.pdf", "No summary")
        index = wiki / "index.md"
        index.write_text(index.read_text(encoding="utf-8").replace("- [[no-summary]] — selftest page", "- [[no-summary]]"), encoding="utf-8")
        summary_audit, summary_json = audit(wiki)
        expect("index-summary", summary_audit.returncode == 1 and "missing-index-summary" in codes(summary_json), "indexed pages need a one-line summary")
        no_summary.unlink()

        directory_page = wiki / "concepts" / "directory.md"
        directory_page.write_text("---\ntitle: Directory\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\nsources: [raw/papers]\nconfidence: high\n---\n\n# Directory\n\nDirectory is not evidence. ^[raw/papers]\n", encoding="utf-8")
        append_index(wiki, "directory", "directory page")
        directory_audit, directory_json = audit(wiki)
        expect("directory-citation", directory_audit.returncode == 1 and "not-file-source" in codes(directory_json), "directories do not satisfy provenance")
        directory_page.unlink()

        url_page = wiki / "concepts" / "url.md"
        url_page.write_text("---\ntitle: URL source\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\nsources: [https://example.org/paper]\nconfidence: high\n---\n\n# URL source\n\nA URL citation. ^[https://example.org/paper]\n", encoding="utf-8")
        append_index(wiki, "url", "url page")
        url_audit, url_json = audit(wiki)
        expect("url-citation", url_audit.returncode == 0 and "invalid-provenance" not in codes(url_json), "URLs remain valid evidence")
        url_page.unlink()

        placeholder_page = wiki / "concepts" / "placeholder.md"
        placeholder_page.write_text("---\ntitle: Placeholder\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\nsources: [raw/papers/paper.pdf]\nconfidence: high\n---\n\n# Placeholder\n\nClaim with no evidence. ^[todo]\n", encoding="utf-8")
        append_index(wiki, "placeholder", "placeholder page")
        placeholder_audit, placeholder_json = audit(wiki)
        expect("placeholder-citation", placeholder_audit.returncode == 1 and "placeholder-provenance" in codes(placeholder_json), "placeholder citations do not satisfy provenance")
        placeholder_page.unlink()

        anchored = wiki / "concepts" / "anchored.md"
        anchored.write_text("---\ntitle: Anchored\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\nsources: [raw/papers/paper.pdf]\nconfidence: high\n---\n\n# Anchored\n\nA page citation. ^[raw/papers/paper.pdf#p3]\n", encoding="utf-8")
        append_index(wiki, "anchored", "anchored citation")
        anchored_audit, anchored_json = audit(wiki)
        expect("anchored-citation", anchored_audit.returncode == 0 and "missing-raw-source" not in codes(anchored_json), "page anchors resolve to the raw file")
        anchored.unlink()

        duplicate = wiki / "concepts" / "paper.md"
        duplicate.write_text("---\ntitle: Duplicate stem\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\nsources: [raw/papers/paper.pdf]\nconfidence: high\n---\n\n# Duplicate stem\n\nA claim. ^[raw/papers/paper.pdf]\n", encoding="utf-8")
        append_index(wiki, "paper", "duplicate stem page")
        duplicate_audit, duplicate_json = audit(wiki)
        expect("duplicate-stem", duplicate_audit.returncode == 1 and "duplicate-page-stem" in codes(duplicate_json), "duplicate stems are blocking")
        duplicate.unlink()

        malformed = base / "malformed"
        malformed.mkdir()
        (malformed / "raw").write_text("not a directory", encoding="utf-8")
        malformed_result = run(INIT, "--root", str(malformed), "--domain", "bad")
        expect("malformed-init", malformed_result.returncode == 2 and not (malformed / "raw" / "articles").exists(), "blocked init returns 2 without creating a partial tree")

    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
