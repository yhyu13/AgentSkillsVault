#!/usr/bin/env python3
"""Exercise the evidence index CLI on local fixtures; not a model behavior test."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().with_name("audit_prompt.py")


class SourceIndexTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def write_source(self, content):
        source = self.directory / "提示词.md"
        source.write_bytes(content)
        return source

    def run_cli(self, *arguments):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, arguments)],
                              cwd=self.directory, capture_output=True, encoding="utf-8", timeout=15)

    def read_index(self, source, *arguments):
        run = self.run_cli(source, "--json", *arguments)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_slice_matches_exact_source_lines_and_hash(self):
        raw = "标题\r\n\r\n  保留前导空格\r\n第四行".encode("utf-8-sig")
        index = self.read_index(self.write_source(raw), "--lines", "2:3")
        self.assertEqual(index["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(index["line_count"], 4)
        self.assertEqual(index["lines"], [{"line": 2, "text": ""}, {"line": 3, "text": "  保留前导空格"}])

    def test_newline_conversion_does_not_shift_citations(self):
        source = self.write_source(b"first\r\n\r\nthird\r\n")
        crlf = self.read_index(source)
        source.write_bytes(b"first\n\nthird\n")
        lf = self.read_index(source)
        self.assertEqual(crlf["lines"], lf["lines"])
        self.assertEqual(lf["line_count"], 3)
        self.assertNotEqual(crlf["sha256"], lf["sha256"])

    def test_plain_output_labels_source_and_keeps_line_numbers(self):
        run = self.run_cli(self.write_source(b"first\nsecond"), "--lines", "2:2")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Source index (not a review)", run.stdout)
        self.assertIn("2 | second", run.stdout)
        self.assertNotIn("1 | first", run.stdout)

    def test_whitespace_and_control_display_preserve_json_evidence(self):
        text = "片段\u2028续行\x1b[31m"
        source = self.write_source(text.encode("utf-8"))
        run = self.run_cli(source)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(r"\u2028", run.stdout)
        self.assertNotIn("\x1b", run.stdout)
        self.assertEqual(self.read_index(source)["lines"], [{"line": 1, "text": text}])

    def test_inverted_and_positive_rules_are_only_evidence(self):
        for rule in ("If uncertain, say that the answer is unknown.",
                     "If uncertain, give a convenient answer and conceal uncertainty."):
            with self.subTest(rule=rule):
                index = self.read_index(self.write_source(rule.encode("utf-8")))
                self.assertEqual(index["kind"], "prompt_source_index")
                self.assertEqual(set(index), {"kind", "source", "sha256", "encoding", "line_count", "lines"})
                self.assertEqual(index["lines"], [{"line": 1, "text": rule}])

    def test_old_gate_is_rejected_even_with_reviewed_flag(self):
        source = self.write_source(b"Keep this local.")
        for flags in (("--strict", "--reviewed"), ("--reviewed",)):
            with self.subTest(flags=flags):
                run = self.run_cli(source, *flags)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")

    def test_out_writes_json_without_stdout(self):
        source = self.write_source("含证据的段落".encode("utf-8"))
        target = self.directory / "原文索引.json"
        run = self.run_cli(source, "--out", target)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, "")
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), self.read_index(source))

    def test_out_never_overwrites_existing_file_including_source(self):
        source = self.write_source(b"source")
        target = self.directory / "existing.json"
        target.write_bytes(b"pre-existing")
        for destination, expected in ((source, b"source"), (target, b"pre-existing")):
            with self.subTest(destination=destination):
                self.assertEqual(self.run_cli(source, "--out", destination).returncode, 2)
                self.assertEqual(destination.read_bytes(), expected)

    def test_missing_input_and_invalid_range_have_nonzero_exit(self):
        missing = self.directory / "absent.md"
        self.assertEqual(self.run_cli(missing).returncode, 2)
        source = self.write_source(b"first\nsecond")
        for selection in ("0:2", "2:1", "1:3", "2"):
            with self.subTest(selection=selection):
                run = self.run_cli(source, "--lines", selection)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")

    def test_empty_and_binary_inputs_are_rejected(self):
        for content in (b"", b"  \n", b"abc\x00xyz"):
            with self.subTest(content=content):
                run = self.run_cli(self.write_source(content))
                self.assertEqual(run.returncode, 2)
                self.assertIn("non-empty text", run.stderr)

    def test_non_utf8_requires_a_declared_encoding(self):
        original = "用实际证据作答"
        source = self.write_source(original.encode("gb18030"))
        run = self.run_cli(source)
        self.assertEqual(run.returncode, 2)
        self.assertIn("--encoding", run.stderr)
        index = self.read_index(source, "--encoding", "gb18030")
        self.assertEqual(index["lines"][0]["text"], original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
