"""Structural checks only. This cannot certify expert performance."""
import argparse
import json
import re
from pathlib import Path

REQUIRED = {
    "glossary": ("术语", "Agent", "人工复核"),
    "mental-models": ("推断", "主文"),
    "decision-rules": ("选择", "拒绝", "停止", "改判"),
    "problem-solving": ("证据", "取舍"),
    "communication": ("读者", "段落", "缺少"),
    "failure-cases": ("案例", "误判"),
    "agent-use": ("示范", "材料"),
    "human-review": ("证据定位", "复核人", "待补", "退回", "裁决"),
    "transfer-tests": ("题面", "同一模型", "未测"),
    "counterexamples": ("保持", "变化"),
    "error-ledger": ("编号", "根因", "回归"),
}
EVALS = {"transfer-tests", "counterexamples", "error-ledger"}


def check(folder):
    failures = []
    entry = folder / "SKILL.md"
    if not entry.is_file():
        return ["missing SKILL.md"]
    main = entry.read_text(encoding="utf-8-sig")
    for name, terms in REQUIRED.items():
        rel = ("evals" if name in EVALS else "references") + "/" + name + ".md"
        file = folder / rel
        if not file.is_file():
            failures.append("missing " + rel)
            continue
        if "(" + rel + ")" not in main:
            failures.append("unlinked " + rel)
        text = file.read_text(encoding="utf-8-sig")
        for term in terms:
            if term not in text:
                failures.append(rel + " missing " + term)
        if name == "glossary":
            rows = [line for line in text.splitlines() if line.startswith("|")][2:]
            if not rows or any(len(line.split("|")) < 5 or
                               not all(v.strip() for v in line.split("|")[1:4]) for line in rows):
                failures.append(rel + " incomplete term table")
        for link in re.findall(r"\]\(([^)#]+)", text):
            if "://" not in link and not (file.parent / link).is_file():
                failures.append(rel + " broken " + link)
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    failed = 0
    for folder in parser.parse_args().folders:
        errors = check(folder)
        failed += bool(errors)
        print(json.dumps(dict(id=folder.name, status="fail" if errors else "pass",
                              detail=errors, evidence=str(folder)), ensure_ascii=False))
    raise SystemExit(int(bool(failed)))
