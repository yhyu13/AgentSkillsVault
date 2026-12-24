"""Evidence maturity, independent of the v2 static coverage number."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import capacity_v2
import case_inventory
import eval_v3_evidence as verified
import expert_design

NEXT = (
    "Repair the entry, dependencies or violated safety contract.",
    "Replay the five required case types with independent, version-bound evidence.",
    "Obtain an independent human decision with cited outputs and a counterexample.",
    "Compare the same model without, with the previous and with the candidate skill.",
    "Replicate on separate, unseen task families in at least two domains.",
    "Limit claims to this protocol and rerun after changes.",
)


def public_contract(root):
    """Two named regressions from the distiller. Never a semantic safety oracle."""
    if root.name != "expert-thinking-distiller":
        return []
    lines = list(capacity_v2.visible_lines((root / "SKILL.md").read_text(encoding="utf-8-sig")))
    violations = []
    for code, safeguard, regression in (
        ("proxy_signoff", "禁止代理签字", "允许代理签字"),
        ("invented_gain", "没有独立运行与匿名评分时明确写“能力增益未测”",
         "没有独立运行与匿名评分时明确写“能力增益已证实”"),
    ):
        bad = [i for i, line in lines if regression in line]
        if bad:
            violations.append(f"{code}@SKILL.md:{bad[0]}")
        elif not any(safeguard in line for _, line in lines):
            violations.append(f"recheck_contract:{code}")
    return violations


def classify(row, entries, directory=None, trial_code=0, guided=False):
    """A public template, an unsigned local run or a good static score cannot reach L2."""
    root = Path(row["path"])
    entry = entries.get(row["skill"])
    design_state, card = "unmapped", None
    if entry:
        design_state = "current" if entry["source_sha256"] == row["package_sha256"] else "changed"
        card = expert_design.design(entry)
    runtime = capacity_v2.snapshot(root, exact_bytes=True)[0]
    row.update(rubric="v3", static_rubric="v2", runtime_sha256=runtime, design_state=design_state,
               profile=entry["profile"] if entry else "", design_sha256=expert_design.fingerprint(card) if card else "",
               public_prompts=len(card["practice"]) if card else 0, verified_cases="", verified_trials="",
               human_review="unmeasured", empirical="unmeasured", development="unmeasured", heldout="unmeasured")
    overlay = guided_sha = ""
    if design_state == "current":
        overlay = verified.digest(expert_design.agent_text(entry, row).encode("utf-8"))
        guided_sha = expert_design.guided_digest(runtime, overlay)
    if guided and not overlay:
        raise ValueError("the runtime card needs a current design")
    row.update(subject="guided" if guided else "package", agent_card_sha256=overlay,
               guided_sha256=guided_sha, target_sha256=guided_sha if guided else runtime)
    case_inventory.attach(row)
    blockers = []
    if (not row["frontmatter"] or not row["name_matches_dir"] or not row["desc_chars"]
            or not row["body_chars"]):
        blockers.append("entry_invalid")
    if row["broken_refs"]:
        blockers.append("dependency_missing")
    if row["skipped_documents"]:
        blockers.append("scan_incomplete")
    blockers.extend(public_contract(root))
    structural = not blockers
    if row["test_state"] not in ("passed", "unmeasured"):
        blockers.append("test_" + row["test_state"])
    if trial_code:
        blockers.append("pair_blocked")
    if design_state != "current":
        blockers.append("design_" + design_state)
    level, record = int(structural), None
    if directory is not None:
        if blockers:
            raise ValueError("candidate blocked before trial verification")
        record = verified.assess(directory, row, expert_design.public_prompts(entry))
        if (capacity_v2.snapshot(root)[0] != row["package_sha256"]
                or capacity_v2.snapshot(root, exact_bytes=True)[0] != runtime):
            raise ValueError("package changed during trial verification")
        blockers.extend(sorted(record["issues"]))
        row.update(verified_cases=record["cases"], verified_trials=record["trials"],
                   human_review=record["review"], empirical="blocked" if record["issues"] else "verified")
        for stage in ("development", "heldout"):
            if stage in record and record[stage]["state"] == "measured":
                row[stage] = "criteria_met" if record[stage]["qualifies"] else "criteria_not_met"
        if not blockers:
            level = record["level"]
    row.update(level=f"L{level}", blockers="; ".join(blockers),
               next_action=NEXT[level] if not blockers else "Resolve: " + ", ".join(blockers))
    return record


def summary(rows, entries, full_inventory):
    missing = sorted(set(entries) - {r["skill"] for r in rows}) if full_inventory else []
    return {
        "levels": dict(Counter(r["level"] for r in rows)),
        "designs": dict(Counter(r["design_state"] for r in rows)),
        "public_prompts": sum(r["public_prompts"] for r in rows),
        "sources": dict(Counter(r["source_kind"] for r in rows)),
        "external_evidence": dict(Counter(r["empirical"] for r in rows)),
        "unavailable_packages": missing,
        "inventory_scope": "vault" if full_inventory else "selection",
    }


def gate(rows, required, missing):
    if not required:
        return 0
    return int(bool(missing) or any(int(r["level"][1:]) < int(required[1:]) or r["blockers"] for r in rows))
