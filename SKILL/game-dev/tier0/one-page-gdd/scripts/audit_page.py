#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Heuristic communication audit for a One-Page GDD spec.

Checks page-level communication hygiene from the One-Page Designs method:
subtitle presence (heuristic only, not semantic one-message judgment), text budget,
symbol legend, version/date. It does not replace a human read-through.
Exit codes: 0 no FAIL, 1 FAIL or invalid spec, 2 bad input.
"""
import argparse
import json
import sys

from onepage import SpecError, load_spec, validate_spec


def _pattern_text_chars(data):
    total = 0
    for key in ("stages", "nodes", "modules", "zones", "items", "panels", "phases", "events", "axes"):
        for item in data.get(key, []):
            if isinstance(item, dict):
                for field in ("label", "title", "caption", "note", "text", "low", "high"):
                    total += len(str(item.get(field, "")))
    for key in ("edges", "flows", "routes", "links", "pois", "cells"):
        for item in data.get(key, []):
            if isinstance(item, dict):
                total += len(str(item.get("label", "")))
                total += len(str(item.get("text", "")))
    for key in ("row_axis", "col_axis"):
        total += len(str(data.get(key, "")))
    for key in ("rows", "cols"):
        for item in data.get(key, []) or []:
            if isinstance(item, str):
                total += len(item)
    return total


def _meta_text_chars(meta):
    # Only what the header actually renders: version, date, and author-or-source.
    total = len(str(meta.get("version", ""))) + len(str(meta.get("date", "")))
    credit = meta.get("author") or meta.get("source") or ""
    total += len(str(credit))
    return total


def audit(spec):
    findings = []

    def add(level, code, message):
        findings.append({"level": level, "code": code, "message": message})

    if not spec["subtitle"].strip():
        add("WARN", "subtitle_present", "subtitle is empty; add one sentence stating what the page answers")
    else:
        add("PASS", "subtitle_present", "subtitle present (presence heuristic only; confirm the page answers one question)")

    pattern_chars = _pattern_text_chars(spec["pattern_data"])
    total_chars = (
        len(spec["title"]) + len(spec["subtitle"]) + len(spec["description"])
        + len(spec["sidebar"]["heading"])
        + sum(len(b) for b in spec["sidebar"]["bullets"])
        + sum(len(n) for n in spec["notes"])
        + sum(len(item["label"]) for item in spec["legend"])
        + _meta_text_chars(spec["meta"])
        + pattern_chars
    )
    if total_chars <= 900:
        add("PASS", "text_budget", "visible text is %d chars (budget 900)" % total_chars)
    elif total_chars <= 1400:
        add("WARN", "text_budget", "visible text is %d chars; consider trimming to 900 or fewer" % total_chars)
    else:
        add("FAIL", "text_budget", "visible text is %d chars (>1400); the page is becoming a design bible" % total_chars)

    symbolic = spec["pattern"] in ("flow-map", "zone-map", "system-diagram", "time-space-map")
    if symbolic and not spec["legend"]:
        add("WARN", "legend", "pattern uses symbols/regions but legend is empty")
    elif symbolic:
        add("PASS", "legend", "legend has %d entries" % len(spec["legend"]))
    else:
        add("PASS", "legend", "legend not required for %s" % spec["pattern"])

    if len(spec["meta"]["version"].strip()) >= 1 and spec["meta"]["date"]:
        add("PASS", "version_date", "version %s dated %s" % (spec["meta"]["version"], spec["meta"]["date"]))
    if spec["notes"]:
        add("PASS", "notes", "%d note(s) attached" % len(spec["notes"]))
    else:
        add("INFO", "notes", "no notes; add assumptions or open questions if the page has any")
    return findings, total_chars


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit a One-Page GDD spec for communication hygiene.")
    ap.add_argument("spec", help="path to page.json")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        for err in exc.errors:
            print("ERROR " + err, file=sys.stderr)
        return 2
    errors = validate_spec(spec)
    if errors:
        for err in errors:
            print("ERROR " + err, file=sys.stderr)
        return 1
    findings, total_chars = audit(spec)
    fails = sum(1 for f in findings if f["level"] == "FAIL")
    warns = sum(1 for f in findings if f["level"] == "WARN")
    score = max(0, 100 - 15 * fails - 5 * warns)
    if args.json:
        print(json.dumps({"ok": fails == 0, "score": score, "chars": total_chars, "findings": findings}, ensure_ascii=False))
    else:
        for f in findings:
            print("[%s] %s: %s" % (f["level"], f["code"], f["message"]))
        print("score: %d/100 (chars=%d, fail=%d, warn=%d)" % (score, total_chars, fails, warns))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
