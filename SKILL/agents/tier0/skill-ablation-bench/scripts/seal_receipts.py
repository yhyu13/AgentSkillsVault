import argparse
import json
import sys
from pathlib import Path

from paired_report import (
    PROOF_FIELDS, TRIAL_KEYS, canonical_sha, decode, is_label, load_frozen_plan,
    read_evidence, read_pairs, require, verify_proof_objects,
)


RAW_KEYS = (TRIAL_KEYS - {"evidence_sha256"}) | {"proofs"}


def seal(lines, plan, plan_sha):
    trials = []
    evidence = {}
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            trial = decode(line)
            require(isinstance(trial, dict) and set(trial) == RAW_KEYS, "runner export keys do not match contract")
            trial_id = trial["trial_id"]
            require(is_label(trial_id) and trial_id not in evidence, "invalid or duplicate trial_id")
            proofs = trial.pop("proofs")
            require(isinstance(proofs, dict) and set(proofs) == set(PROOF_FIELDS), "invalid proof keys")
            require(trial["plan_sha256"] == plan_sha, "runner used a different frozen plan")
            record = {**proofs, "result_sha256": canonical_sha(trial)}
            trial["evidence_sha256"] = canonical_sha(record)
            evidence[trial_id] = record
            trials.append(json.dumps(trial, ensure_ascii=True, sort_keys=True, separators=(",", ":")))
        except ValueError as error:
            raise ValueError(f"runner export line {line_number}: {error}") from error
    read_evidence(json.dumps(evidence, ensure_ascii=True))
    read_pairs(trials, plan, plan_sha, evidence)
    return trials, evidence


def main(argv=None):
    parser = argparse.ArgumentParser(description="Bind a trusted runner export to frozen experiment files and proof bytes")
    parser.add_argument("plan", type=Path)
    parser.add_argument("runner_export", type=Path)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--objects", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="a new directory under an existing parent")
    args = parser.parse_args(argv)
    try:
        plan, plan_sha = load_frozen_plan(args.plan, args.protocol)
        with args.runner_export.open(encoding="utf-8-sig") as lines:
            trials, evidence = seal(lines, plan, plan_sha)
        object_count = verify_proof_objects(evidence, args.objects)
        args.out.mkdir(exist_ok=False)
        for name, text in (
            ("trials.jsonl", "\n".join(trials) + "\n"),
            ("evidence.json", json.dumps(evidence, ensure_ascii=True, sort_keys=True, indent=2) + "\n"),
        ):
            with (args.out / name).open("x", encoding="utf-8", newline="\n") as destination:
                destination.write(text)
    except (OSError, ValueError, RecursionError) as error:
        print(f"Cannot seal receipts: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"trials": len(trials), "proof_objects": object_count, "directory": str(args.out)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
