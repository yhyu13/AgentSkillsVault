#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Measure structural features of a leaked system-prompt corpus.

Reads markdown prompt files (never executes anything from the corpus) and emits
a per-file CSV, a per-vendor JSON summary, and a markdown table. Deterministic:
same inputs -> same numbers.

Usage:
    python -I analyze_corpus.py <corpus_root> <out_dir>

The percentages answer exactly one question: in what share of files does a line
match this pattern. They say nothing about whether the rule works. Both the
English and the Chinese phrasing of each pattern are probed, so a Chinese
translation of this skill reports the same kind of number.
"""
import csv
import json
import os
import re
import statistics
import sys

# Every top-level directory in the checkout that holds prompts. Listed
# explicitly so a stray folder cannot silently change the denominator.
VENDOR_DIRS = ["Anthropic", "OpenAI", "Google", "Meta", "xAI", "GLM",
               "Cursor", "Microsoft", "Qwen", "Kimi", "Mistral",
               "DeepSeek", "MiniMax", "Notion", "Perplexity", "Pi", "Misc"]

PROBES = [
    ("identity", "身份句", r"(you are\b|you're\b|the assistant is|your name is|你是|你的名字)"),
    ("precedence", "优先级/覆盖类措辞",
     r"(take[s]? precedence|take priority|outranks|trumps|higher priority than|"
     r"override[sd]?|优先于|优先级)"),
    ("precedence_exact", "字面 takes precedence", r"takes? precedence"),
    ("clarify", "澄清规则", r"(clarify|clarifying question|澄清|追问)"),
    ("unknown", "不确定策略",
     r"(don'?t know|do not know|not sure|unsure|uncertain|cannot verify|"
     r"不知道|不确定|查不到|无法核实)"),
    ("refusal", "拒绝规则", r"(refuse|decline|拒绝|不提供)"),
    ("copyright", "版权规则", r"(copyright|版权)"),
    ("tool", "工具段", r"(<tool|\btool\b|\bfunction\b|工具)"),
    ("format", "格式词", r"(format|markdown|bullet|json|table|格式|列表|表格)"),
    ("cite", "引用/出处", r"(cite|citation|link to|reference the|引用|出处)"),
    ("xml_tag", "XML 标签", r"<[a-zA-Z][a-zA-Z0-9_:-]{1,40}>"),
]


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def measure(text):
    lines = text.splitlines()
    row = {"chars": len(text), "lines": len(lines)}
    for key, _label, pattern in PROBES:
        rx = re.compile(pattern, re.IGNORECASE)
        row[key] = sum(1 for ln in lines if rx.search(ln))
    return row


def pct(values, q):
    """Nearest-rank percentile over a sorted list."""
    if not values:
        return 0
    k = max(1, min(len(values), int(round(q * len(values) + 0.5))))
    return sorted(values)[k - 1]


def main():
    root, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            vendor = rel.split("/")[0] if "/" in rel else "(root)"
            if vendor not in VENDOR_DIRS and vendor != "(root)":
                continue
            if os.path.basename(rel) == "README.md" and "/" not in rel:
                continue          # the repo README is an index, not a prompt
            text = read_text(path)
            row = measure(text)
            row["vendor"] = vendor
            row["path"] = rel
            rows.append(row)

    cols = ["vendor", "path", "chars", "lines"] + [k for k, _l, _p in PROBES]
    with open(os.path.join(out_dir, "corpus_metrics.csv"), "w", newline="",
              encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    agg = {}
    for r in rows:
        if r["chars"] < 2001:      # strict: the report says "> 2,000 字符"
            continue
        a = agg.setdefault(r["vendor"], {"n": 0, "chars": [], "keys": {}})
        a["n"] += 1
        a["chars"].append(r["chars"])
        for k, _l, _p in PROBES:
            a["keys"][k] = a["keys"].get(k, 0) + (1 if r[k] > 0 else 0)

    summary = {}
    for vendor, a in sorted(agg.items()):
        summary[vendor] = {
            "files": a["n"],
            "chars_median": int(statistics.median(a["chars"])),
            "chars_p90": pct(a["chars"], 0.9),
            "pct_with": {k: round(100.0 * v / a["n"], 1)
                         for k, v in sorted(a["keys"].items())},
        }
    summary["_totals"] = {
        "md_files": len(rows),
        "vendors": len(agg),
        "files_gt_2000": sum(a["n"] for a in agg.values()),
    }
    with open(os.path.join(out_dir, "corpus_summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    # markdown table, generated from the same numbers so the doc cannot drift
    big = [(v, a) for v, a in summary.items() if v != "_totals" and a["files"] >= 10]
    small = [(v, a) for v, a in summary.items() if v != "_totals" and a["files"] < 10]
    out = ["| 厂商 | 文件数 | 字符中位数 | 字符 p90 | " +
           " | ".join(l for _k, l, _p in PROBES) + " |",
           "|---|---|---|---|" + "---|" * len(PROBES)]
    for v, a in big:
        out.append("| %s | %d | %d | %d | %s |" % (
            v, a["files"], a["chars_median"], a["chars_p90"],
            " | ".join("%.1f" % a["pct_with"].get(k, 0) for k, _l, _p in PROBES)))
    out.append("")
    if small:
        out.append("样本数小于 10、比例不稳定的目录（只列文件数，不参与结论）："
                   + "、".join("%s %d" % (v, a["files"]) for v, a in small) + "。")
    with open(os.path.join(out_dir, "corpus_table.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    print("files=%d vendors=%d 表已写入 %s" % (
        summary["_totals"]["md_files"], summary["_totals"]["vendors"],
        os.path.join(out_dir, "corpus_table.md")))


if __name__ == "__main__":
    main()
