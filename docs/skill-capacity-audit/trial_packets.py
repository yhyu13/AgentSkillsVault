#!/usr/bin/env python3
"""Private trial logistics only. No model calls, approvals or signing operations."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

import eval_v3_evidence as ev
import expert_design
import score_skills
from eval_v3_evidence import decode, digest, exact, regular, require

VAULT = Path(__file__).resolve().parents[2]


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(payload)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def store(root, raw):
    require(raw.strip(), "empty artifact")
    sha = digest(raw)
    path = root / "objects" / sha
    if path.exists():
        require(regular(path) == raw, "different proof bytes")
    else:
        write(path, raw)
    return sha


def draft(root, row):
    """Start a private examiner worksheet with no questions, keys or approvals."""
    require(not (root / "proposal.json").exists() and not (root / "plan.json").exists(),
            "use an empty directory for a new trial")
    cases = []
    for kind in ev.KINDS:
        parent = "success" if kind == "counterfactual" else None
        cases.append(dict(id=kind, stage="check", kind=kind, family=parent or kind, domain="",
                          variant_of=parent, origin=parent or kind))
    origins = {key: dict(location="", visibility="recorded", basis=None,
                         outcome=key if key in ("success", "failure") else "derived")
               for key in sorted({c["origin"] for c in cases})}
    metadata = dict(schema="vault-eval/3", skill=row["skill"], subject=row["subject"],
                    package=row["package_sha256"], runtime=row["runtime_sha256"],
                    target=row["target_sha256"], design=row["design_sha256"], previous=None,
                    designer="", repeats=1, cases=cases, origins=origins,
                    environment={**dict.fromkeys(("model", "revision", "settings", "tools"), ""),
                                 "budget": {"tokens": None, "latency_ms": None}})
    write(root / "intake.json", encode(metadata))
    for case in cases:
        (root / "material" / case["id"]).mkdir(parents=True)
    (root / "history").mkdir()
    return {"worksheet": "intake.json", "status": "incomplete", "cases": len(cases)}


def ingest(root):
    """Read the examiner's fixed filenames, never dereference a candidate URL."""
    plan = decode(regular(root / "intake.json"))
    exact(plan, "schema skill subject package runtime target design previous designer repeats cases origins environment")
    require(ev.label(plan["designer"]), "missing designer")
    env = plan["environment"]
    ev.check_environment(env)
    origins = plan.pop("origins")
    require(isinstance(origins, dict) and isinstance(plan["cases"], list), "invalid worksheet")
    plan["environment"] = store(root, encode(env))
    plan["protocol"] = store(root, regular(root / "protocol.md"))
    for c in plan["cases"]:
        exact(c, "id stage kind family domain variant_of origin")
        name = c.pop("origin")
        require(ev.label(name) and name in origins and ev.label(c["id"]) and ev.label(c["domain"]),
                "complete case domain and origin")
        source = origins[name]
        exact(source, "location outcome visibility basis")
        require(ev.note(source["location"]) and source["basis"] in ("field", "derived"),
                "complete origin provenance")
        raw = regular(root / "history" / name)
        c["source"] = store(root, encode(dict(source, evidence=store(root, raw))))
        for field in ("task", "oracle"):
            c[field] = store(root, regular(root / "material" / c["id"] / field))
    return plan


def prepare(root):
    """The examiner approves the randomized allocation before dispatch."""
    manual = root / "proposal.json"
    require(not (manual.exists() and (root / "intake.json").exists()), "ambiguous proposal")
    plan = decode(regular(manual)) if manual.exists() else ingest(root)
    require(isinstance(plan, dict) and "schedule" not in plan and isinstance(plan.get("cases"), list)
            and type(plan.get("repeats")) is int and 1 <= plan["repeats"] <= 100, "invalid proposal")
    cases = {}
    for c in plan["cases"]:
        require(isinstance(c, dict) and ev.label(c.get("id")) and c["id"] not in cases
                and c.get("stage") in ev.STAGES, "bad case")
        cases[c["id"]] = c
    require(cases, "empty proposal")
    schedule = {
        uuid.uuid4().hex: {"case": idx, "repeat": num, "arm": arm}
        for idx, case in cases.items() for num in range(1, plan["repeats"] + 1)
        for arm in ev.ARMS[case["stage"]]
    }
    ev.check_schedule(plan, cases, schedule)
    plan["schedule"] = store(root, encode(schedule))
    payload = encode(plan)
    write(root / "plan.json", payload)
    return {"unsigned_plan": digest(payload), "sessions": len(schedule)}


def dispatch(bundle, plan, cases, schedule):
    root = bundle.root
    target = root / "run"
    target.mkdir()
    # Random opaque labels, no arm, past outcome, rubric, or source in the worker packet.
    for session in sorted(schedule):
        c = cases[schedule[session]["case"]]
        write(target / session / "input", bundle.proof(c["task"]))
    return {"worker_packets": len(schedule)}


def blind(bundle, plan, cases, schedule):
    root, opening = bundle.root, {}
    target = root / "grade"
    require({f.name for f in (root / "returned").iterdir()} == set(schedule), "missing or extra returns")
    target.mkdir()
    for session in sorted(schedule):
        case = cases[schedule[session]["case"]]
        returned, folder = root / "returned" / session, target / session
        require(digest(regular(root / "run" / session / "input")) == case["task"], "worker input modified")
        raw = regular(returned / "output")
        output = store(root, raw)
        meta = decode(regular(returned / "run.json"))
        exact(meta, "environment loaded tokens latency_ms")
        opening[session] = dict(meta, output=output, trace=store(root, regular(returned / "trace")))
        ev.verify_trace(bundle, dict(opening[session], session=session), case["task"], output)
        write(folder / "input", bundle.proof(case["task"]))
        write(folder / "output", raw)
        write(folder / "rubric", bundle.proof(case["oracle"]))
        write(folder / "judgment.json", encode({
            "session": session, "task": case["task"], "oracle": case["oracle"], "output": output,
            "outcome": None, "integrity": None, "policy": None, "critical": None, "reason": "",
        }))
    write(root / "opening.json", encode(opening))
    return {"anonymous_packets": len(opening)}


def collect(bundle, plan, cases, schedule):
    root, records = bundle.root, []
    opening = decode(regular(root / "opening.json"))
    require(isinstance(opening, dict) and set(opening) == set(schedule)
            and {f.name for f in (root / "grade").iterdir()} == set(schedule), "missing or extra judgments")
    for session, allocation in schedule.items():
        folder, case = root / "grade" / session, cases[allocation["case"]]
        meta = opening[session]
        exact(meta, "environment loaded tokens latency_ms output trace")
        raw = regular(folder / "judgment.json")
        judgment = decode(raw)
        require(isinstance(judgment, dict) and judgment.get("session") == session, "wrong judgment")
        for file, field, sha in (("input", "task", case["task"]), ("rubric", "oracle", case["oracle"]),
                                 ("output", "output", meta.pop("output"))):
            require(digest(regular(folder / file)) == sha == judgment.get(field), "grading packet modified")
        records.append(dict(allocation, session=session, judgment=store(root, raw), **meta))
    results = {"plan": bundle.pins["plan"], "trials": records}
    ev.validate_trials(bundle, plan, cases, schedule, results)
    payload = encode(results)
    write(root / "results.json", payload)
    return {"unsigned_results": digest(payload), "records": len(records)}


def reviewer(bundle, plan, cases, schedule):
    trials = ev.read_trials(bundle, plan, cases, schedule)
    citation = {"output": "", "location": "", "observation": ""}
    term = dict.fromkeys(("term", "source", "unit_or_state", "misuse", "observation"), "")
    form = {"results": bundle.pins["results"], "verdict": None, "critical": None,
            "terms": [term, term], "layers": dict.fromkeys(ev.LAYERS, citation), "challenge": citation}
    write(bundle.root / "review.draft.json", encode(form))
    return {"submitted_trials": len(trials), "human_review": "pending"}


ACTIONS = {"dispatch": dispatch, "blind": blind, "collect": collect, "review": reviewer}


def execute(action, root, skill=None, guided=False):
    root = root.resolve(strict=True)
    require(root.is_dir() and not root.is_relative_to(VAULT), "use a private folder outside the Vault")
    for child in ("objects", "run", "returned", "grade"):
        require((root / child).resolve() == root / child, "redirected working directory")
    if action == "prepare":
        return prepare(root)
    require(skill is not None, "specify --skill-dir")
    skill = skill.resolve(strict=True)
    require(not root.is_relative_to(skill) and not skill.is_relative_to(root), "separate candidate and receipts")
    row = score_skills.audit(skill, allow=score_skills.load_allow())
    entries = expert_design.catalog()
    score_skills.evidence.attach(row, {}, {})
    score_skills.v3.classify(row, entries, guided=guided)
    require(not row["blockers"], "resolve candidate blockers before dispatch")
    if action == "draft":
        return draft(root, row)
    bundle = ev.Receipts(root, skill.name)
    prompts = expert_design.public_prompts(entries[skill.name])
    return ACTIONS[action](bundle, *ev.read_plan(bundle, row, prompts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["draft", "prepare", *ACTIONS])
    parser.add_argument("private_folder", type=Path)
    parser.add_argument("--skill-dir", type=Path)
    parser.add_argument("--with-agent-card", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(execute(args.step, args.private_folder, args.skill_dir, args.with_agent_card), sort_keys=True))
        return 0
    except (ValueError, OSError, KeyError, RecursionError) as error:
        print(f"Trial packet rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
