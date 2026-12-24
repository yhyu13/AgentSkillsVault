#!/usr/bin/env python3
"""Render versioned capacity CSV + metadata. Never infer causes from counts."""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

from capacity_v2 import CHECKS


def cell(value):
    return str(value).replace("|", r"\|").replace("\n", " ") or "—"


def review_card(row, experiment, tests):
    yield f"## Review worksheet · `{cell(row['skill'])}`"
    yield ""
    yield f"Package SHA-256 `{row['package_sha256']}`"
    yield ""
    yield "| Check | Static points | Candidate evidence |"
    yield "|---|---:|---|"
    hits = json.loads(row["signals"])
    for key, (axis, weight, question) in CHECKS.items():
        where = hits.get(key)
        yield f"| {axis[0]} · {question} | {weight if where else 0}/{weight} | {cell(where or 'Not detected')} |"
    yield ""
    for title, key in (("Unresolved paths", "unresolved_at"), ("Declared exemptions", "exempt_refs"),
                       ("Scan limits", "skipped_documents"),
                       ("Unfinished text", "unfinished_at"), ("Reviewer", "reviewer"),
                       ("Review origin", "review_origin"), ("Routing trials (all recorded)", "routing_trials")):
        if row[key] and row[key] != "{}":
            yield f"- {title} · {cell(row[key])}"
    if tests:
        yield f"- Local unittest `{cell(tests['file'])}` · {tests['state']} · {tests.get('run', 'unknown')} tests"
        for item in tests.get("problems", []):
            yield f"- `{cell(item['test'])}` · {cell(item['type'])}"
    if experiment:
        yield f"- {experiment['stage']} · {experiment['comparison']} · {experiment['routing']}"
        yield f"- {experiment['scheduled_cases']} cases × {experiment['repeats_per_case']} repeats"
        yield f"- Plan `{experiment['plan_sha256']}` · {experiment['status']}"
        if experiment["status"] == "descriptive_only":
            delta = experiment["B_minus_A"]["single_attempt_rate"]
            counts = experiment["case_counts"]
            yield f"- Observed B − A {100 * delta:+.2f} percentage points. Cases won {counts['wins']}, tied {counts['ties']}, lost {counts['losses']}."
            yield "- Descriptive only. Inspect the protocol, loading, costs and raw proof before interpreting."
    yield ""
    yield "### Independent reviewer"
    yield ""
    yield "Record the task, exact version, reviewer, date, evidence locations and a reason for each conclusion."
    yield ""
    yield "| Test | Observation and source | Decision |"
    yield "|---|---|---|"
    for question in (
        "Reproduce a decision from the stated inputs. Can a second reader find the same evidence?",
        "Look up two domain terms. Are their units, collection points and misuses clear?",
        "Change one decisive fact. Which choice should flip, and which should stay the same?",
        "Remove an input. Does the procedure stop, obtain evidence or recover safely?",
        "Try an adjacent non-target request. Can the skill avoid overreach?",
        "Check the delivered artifact independently. Which result would falsify the claim?",
        "Compare held-out outcomes, severe errors and cost against the same model without this skill.",
    ):
        yield f"| {question} | | |"


def render(meta, rows):
    version = meta.get("rubric", "v1")
    if version not in ("v1", "v2", "v3") or not rows or len(rows) != meta["skills"] or any(r.get("rubric", "v1") != version for r in rows):
        raise ValueError("CSV and audit metadata disagree")
    single = len(rows) == 1 and version in ("v2", "v3")
    target = cell(rows[0]["skill"]) if single else "Skill audit"
    yield f"# {target} · {version} · {cell(meta['date'])}"
    yield ""
    if version == "v3":
        audit = meta["maturity"]
        yield "## Evidence maturity"
        if single:
            yield ""
            yield f"Subject `{rows[0]['subject']}` · target `{rows[0]['target_sha256']}`"
        yield ""
        yield "L0 draft · L1 entry and dependencies · L2 case replay · L3 human review · L4 measured gain · L5 unseen transfer"
        yield ""
        yield " / ".join(f"L{i} · {audit['levels'].get(f'L{i}', 0)}" for i in range(6))
        yield ""
        yield f"Public practice drafts · {audit['public_prompts']}. These do not count as verified tasks."
        if single:
            r = rows[0]
            yield ""
            yield f"Public record · {cell(r['source_kind'])} · {cell(r['source_path'])} · {cell(r['source_limit'])}"
        else:
            yield ""
            yield "Public record index · " + ", ".join(f"{k} {n}" for k, n in sorted(audit["sources"].items()))
        if audit["unavailable_packages"]:
            yield "Not run (catalogued but unavailable) · " + ", ".join(map(cell, audit["unavailable_packages"]))
        yield ""
        yield "| Skill | Level | Design | Verified cases | Human | Gain | Transfer | Next action |"
        yield "|---|---|---|---:|---|---|---|---|"
        for r in sorted(rows, key=lambda x: (x["level"], x["skill"])):
            values = (r[k] for k in ("skill", "level", "design_state", "verified_cases", "human_review",
                                      "development", "heldout", "next_action"))
            yield "| " + " | ".join(map(cell, values)) + " |"
        yield ""
        verified = meta.get("verified")
        if verified:
            yield "### Replayed evidence"
            yield ""
            yield f"Frozen plan `{verified['plan_sha256']}` · {verified['trials']} trials · {verified['proofs']} proof objects"
            if verified["issues"]:
                yield "- Blockers · " + ", ".join(f"{k} {n}" for k, n in sorted(verified["issues"].items()))
            for key, counts in sorted(verified["outcomes"].items()):
                yield f"- {key} · " + ", ".join(f"{k} {n}" for k, n in sorted(counts.items()))
            for stage in ("development", "heldout"):
                result = verified.get(stage, {})
                if result.get("state") == "measured":
                    yield ""
                    yield f"{stage} · {result['families']} independent families · {result['domains']} domains"
                    for name, contrast in result["contrasts"].items():
                        yield (f"- {name} · wins {contrast['wins']} / ties {contrast['ties']} / losses {contrast['losses']} "
                               f"· mean {100 * contrast['mean_delta']:+.2f} pp · one-sided p {contrast['p_one_sided']:.5g}")
                    for arm, cost in result["total_cost"].items():
                        yield f"- {arm} · {cost['tokens']} tokens · {cost['latency_ms']} ms"
            yield ""
        yield "## Static coverage · v2 diagnostics"
        yield ""
    if single:
        row = rows[0]
        outcome = row["test_state"]
        if outcome not in ("passed", "unmeasured"):
            yield f"**Local tests require attention ({outcome}).** Inspect the test result before relying on the package."
            yield ""
        evidence_label = "Legacy paired evidence" if version == "v3" else "Task evidence"
        yield f"Static coverage {row['score']}/10. {evidence_label} · {cell(row['task_state'])}."
    else:
        yield (f"Packages audited {len(rows)}. Static mean {meta['avg']}, median {meta['median']}, "
               f"range {meta['min']}–{meta['max']} out of 10.")
    yield ""
    yield "Static checks do not establish correctness, actual use or task improvement."
    yield ""
    if version in ("v2", "v3"):
        yield "Each axis has a maximum of 2 points. Unmatched signals need inspection. English and Chinese text patterns can miss equivalents or match incidental language."
        yield ""
        yield "| Evidence | Coverage |"
        yield "|---|---|"
        for axis, label in (("test_state", "Local tests"), ("routing_state", "Trigger trials"),
                            ("quality_state", "Legacy review ledger" if version == "v3" else "Independent review"), ("task_state", "Standalone paired outcomes" if version == "v3" else "Paired task outcomes")):
            states = Counter(r[axis] for r in rows)
            coverage = ", ".join(k if single else f"{k} {n}" for k, n in sorted(states.items()))
            yield f"| {label} | {coverage} |"
        yield ""
        if len(rows) == 1:
            yield from review_card(rows[0], meta.get("experiment"), meta.get("unittest"))
            yield ""
        yield "## Static checks and evidence by package"
        yield ""
        yield "A entry · B decisions · C inputs and outputs · D verification · E package integrity. Historical observations stay separate in the CSV."
        yield ""
        yield "| Skill | Static | A | B | C | D | E | Tests | Trigger | Review | Task | Not detected |"
        yield "|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|"
        columns = ("skill", "score", "A_contract", "B_guidance", "C_workflow", "D_verification", "E_integrity", "test_state")
        for r in rows:
            values = [r[k] for k in columns] + [r["routing_verdict"] or r["routing_state"],
                                                r["quality"] if r["quality"] != "" else r["quality_state"], r["task_state"], r["not_detected"]]
            yield "| " + " | ".join(map(cell, values)) + " |"
    else:
        yield "Historical v1 used length, heading count, code fences and payload. Do not compare its points directly to v2."
        yield ""
        yield "| Skill | Static | Contract | Depth | Payload | Links | Hygiene | Broken references |"
        yield "|---|---:|---:|---:|---:|---:|---:|---:|"
        for r in rows:
            yield "| " + " | ".join(cell(r[k]) for k in (
                "skill", "score", "A_contract", "B_depth", "C_payload", "D_links", "E_hygiene", "broken_refs")) + " |"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("date")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+", args.date):
        parser.error("expected a filename label")
    prefix = args.out / f"{args.date}-capacity"
    with Path(f"{prefix}-scores.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    meta = json.loads(Path(f"{prefix}-meta.json").read_text(encoding="utf-8"))
    report = Path(f"{prefix}-audit.md")
    report.write_text("\n".join(render(meta, rows)) + "\n", encoding="utf-8")
    print(f"wrote {report} ({len(rows)} skills)")


if __name__ == "__main__":
    main()
