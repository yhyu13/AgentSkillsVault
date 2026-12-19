#!/usr/bin/env python3
"""Self-test for audit_archive.py using only temporary fixtures."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

from audit_archive import audit_archive, main, render_markdown


def args_for(root: str, max_files: int = 100):
    return argparse.Namespace(
        root=root,
        out=str(Path(root) / "out.json"),
        md="",
        min_bytes=200,
        max_files=max_files,
        text_max_bytes=20000,
        near_threshold=0.55,
        exclude_dir=[],
        fail_on_sensitive=False,
        fail_on_duplicates=False,
        allow_truncated=False,
    )


def main_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "archive"
        root.mkdir()
        base = "Project Falcon investment committee memo. " * 30
        (root / "memo_v1.txt").write_text(base, encoding="utf-8")
        (root / "memo_copy.txt").write_text(base, encoding="utf-8")
        (root / "memo_v2.txt").write_text(base + "Updated ownership table and covenant schedule. " * 5, encoding="utf-8")
        near = "Acme Health sponsor lender covenant schedule revenue band customer concentration. " * 20
        (root / "note_a.txt").write_text(near + "alpha", encoding="utf-8")
        (root / "note_b.txt").write_text(near + "beta", encoding="utf-8")
        (root / "pipeline.py").write_text("print('route me to skip')\n" * 40, encoding="utf-8")
        (root / "tiny.txt").write_text("short", encoding="utf-8")
        (root / ".env").write_text("SECRET_SHOULD_NOT_BE_READ=1\n", encoding="utf-8")
        (root / "notes_secret.txt").write_text("API_KEY=abcdefghijklmnop1234\n", encoding="utf-8")
        (root / "deep_secret.txt").write_text("a" * 70000 + "\nAPI_KEY=abcdefghijklmnop1234\n", encoding="utf-8")
        with zipfile.ZipFile(root / "valid.xlsx", "w") as zf:
            zf.writestr("xl/workbook.xml", "<workbook/>")
            zf.writestr("xl/worksheets/sheet1.xml", "<x>" + "a" * 500 + "</x>")
        (root / "legacy.xls").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + "Workbook".encode("utf-16le") + b"x" * 600)
        (root / "fake.pdf").write_text("this is plain text mislabeled as pdf " * 20, encoding="utf-8")
        (root / "binary.txt").write_bytes(b"PK\x03\x04" + b"x" * 600)
        (root / "fake_image.txt").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 600)
        with zipfile.ZipFile(root / "mislabeled_xlsx.pdf", "w") as zf:
            zf.writestr("xl/workbook.xml", "<workbook/>")
            zf.writestr("xl/worksheets/sheet1.xml", "<x>" + "a" * 500 + "</x>")
        (root / "mislabeled_xls.doc").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + "Workbook".encode("utf-16le") + b"x" * 600)
        with zipfile.ZipFile(root / "mislabeled_ooxml.bin", "w") as zf:
            zf.writestr("xl/workbook.xml", "<workbook/>")
            zf.writestr("xl/worksheets/sheet1.xml", "<x>" + "a" * 500 + "</x>")
        (root / "mislabeled_ole.bin").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + "Workbook".encode("utf-16le") + b"x" * 600)
        (root / "ambiguous.doc").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"x" * 600)
        (root / "utf16_secret.txt").write_bytes(b"\xff\xfe" + ("a" * 70000 + "\nAPI_KEY=abcdefghijklmnop1234\n").encode("utf-16-le"))
        (root / "secret_no_bom_le.bin").write_bytes(("a" * 70000 + "\nAPI_KEY=abcdefghijklmnop1234\n").encode("utf-16-le"))
        (root / "secret_no_bom_be.dat").write_bytes(("a" * 70000 + "\nAPI_KEY=abcdefghijklmnop1234\n").encode("utf-16-be"))
        nested = root / "node_modules"
        nested.mkdir()
        (nested / "ignored.txt").write_text(base, encoding="utf-8")

        link_dir = root / "linked_dir"
        symlink_created = False
        try:
            os.symlink(nested, link_dir, target_is_directory=True)
            symlink_created = True
        except OSError:
            symlink_created = False

        report = audit_archive(str(root), args_for(str(root)))
        summary = report["summary"]
        assert summary["files_scanned"] == 17, summary
        assert summary["sensitive_files"] == 6, summary
        assert {x["reason"] for x in report["sensitive_paths"]} >= {"sensitive_filename", "secret_content_pattern"}
        assert {x["path"] for x in report["sensitive_paths"]} >= {"secret_no_bom_le.bin", "secret_no_bom_be.dat"}
        assert summary["exact_duplicate_groups"] >= 1, summary
        assert summary["exact_duplicate_redundant_files"] >= 1, summary
        assert summary["superseded_candidate_groups"] >= 1, summary
        assert summary["near_duplicate_pairs"] >= 1, summary
        assert summary["extension_mismatches"] >= 5, summary
        assert summary["route_counts"].get("skip_code_or_binary", 0) >= 2, summary
        assert summary["route_counts"].get("vision_or_ocr", 0) == 1, summary
        assert summary["route_counts"].get("skip_small", 0) == 1, summary
        assert summary["route_counts"].get("spreadsheet_sheet_route", 0) == 6, summary
        assert summary["route_counts"].get("unknown_manual_route", 0) == 1, summary
        assert report["sensitive_paths"][0]["path"] == ".env"
        assert len(report["files"]) == 17 and report["manifest_sha256"]
        assert not any("node_modules" in str(member["path"])
                       for pair in report["near_duplicates"] for member in pair["files"])
        for pair in report["near_duplicates"]:
            assert pair["files"][0]["sha256"] != pair["files"][1]["sha256"]
        if symlink_created:
            assert summary["skipped_symlink_dirs"] >= 1, summary
        md = render_markdown(report)
        for needle in ("Acceptance Boundary", "SENSITIVE_FILES_ISOLATED", "EXTENSION_MISMATCH",
                       "Sensitive Paths", "File Manifest", "Manifest SHA-256"):
            assert needle in md, needle

        again = audit_archive(str(root), args_for(str(root)))
        for key in (
            "files_scanned", "total_bytes", "exact_duplicate_groups",
            "exact_duplicate_redundant_files", "superseded_candidate_groups",
            "near_duplicate_pairs", "sensitive_files", "extension_mismatches",
        ):
            assert again["summary"][key] == summary[key], key
        assert again["manifest_sha256"] == report["manifest_sha256"]
        assert json.dumps(report, ensure_ascii=False, sort_keys=True) == json.dumps(again, ensure_ascii=False, sort_keys=True)
        assert render_markdown(report) == render_markdown(again)

        limited = audit_archive(str(root), args_for(str(root), max_files=3))
        assert limited["summary"]["scan_truncated"] is True
        assert limited["summary"]["remaining_unscanned"] >= 1
        assert any(s["code"] == "SCAN_TRUNCATED" for s in limited["signals"])

        boundary = Path(tmp) / "boundary"
        boundary.mkdir()
        for idx in range(2):
            (boundary / f"file{idx}.txt").write_text("boundary content " * 30, encoding="utf-8")
        exact_cap = audit_archive(str(boundary), args_for(str(boundary), max_files=2))
        assert exact_cap["summary"]["scan_truncated"] is False

        blocked_root = Path(tmp) / "blocked"
        blocked_root.mkdir()
        (blocked_root / "visible.txt").write_text("visible content " * 40, encoding="utf-8")
        denied = blocked_root / "denied"
        denied.mkdir()
        (denied / "hidden.txt").write_text("hidden content " * 40, encoding="utf-8")
        real_scandir = os.scandir

        def fake_scandir(path):
            if Path(path).resolve() == denied.resolve():
                raise PermissionError(13, "Permission denied", str(denied))
            return real_scandir(path)

        with mock.patch("audit_archive.os.scandir", side_effect=fake_scandir):
            blocked_report = audit_archive(str(blocked_root), args_for(str(blocked_root)))
        assert blocked_report["summary"]["unreadable"] >= 1, blocked_report["summary"]
        assert any(s["code"] == "UNREADABLE_PATHS" and s["severity"] == "high" for s in blocked_report["signals"])
        with mock.patch("audit_archive.os.scandir", side_effect=fake_scandir), contextlib.redirect_stdout(io.StringIO()):
            code_blocked = main([str(blocked_root), "--out", str(Path(tmp) / "blocked.json")])
        assert code_blocked == 5, code_blocked

        out_json = Path(tmp) / "cli.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code_sens = main([str(boundary), "--out", str(out_json), "--fail-on-sensitive"])
            code_fail = main([str(root), "--out", str(Path(tmp) / "f.json"), "--fail-on-sensitive"])
            code_trunc = main([str(root), "--out", str(Path(tmp) / "t.json"), "--max-files", "2"])
            code_allow = main([str(root), "--out", str(Path(tmp) / "a.json"), "--max-files", "2", "--allow-truncated"])
        assert code_sens == 2 or code_sens == 0  # boundary has no secrets -> 0
        assert code_sens == 0
        assert code_trunc == 4
        assert code_allow == 0
        assert code_fail == 2

        print("SELF-TEST PASS:", json.dumps({
            "files": summary["files_scanned"],
            "exact_groups": summary["exact_duplicate_groups"],
            "near_pairs": summary["near_duplicate_pairs"],
            "extension_mismatches": summary["extension_mismatches"],
            "sensitive": summary["sensitive_files"],
            "truncation_gate": limited["summary"]["scan_truncated"],
            "remaining": limited["summary"]["remaining_unscanned"],
            "symlink_dir_tested": symlink_created,
            "cli_codes": [code_sens, code_trunc, code_allow],
            "cli_unreadable_code": code_blocked,
        }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main_test())



