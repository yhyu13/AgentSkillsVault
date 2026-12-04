import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median


PLAN_KEYS = set("stage comparison routing repeats environment_sha256 protocol_sha256 arms cases".split())
TRIAL_KEYS = set(
    "trial_id case arm repeat block case_sha256 environment_sha256 loaded_skill "
    "outcome integrity policy total_tokens latency_ms plan_sha256 evidence_sha256".split()
)
PROOF_FIELDS = ("trace_sha256", "grader_sha256", "boundary_sha256", "policy_sha256")
HASH = re.compile(r"[0-9a-f]{64}\Z")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}\Z")
ARMS = ("A", "B")
COSTS = ("total_tokens", "latency_ms")
GATE_STATES = ("pass", "fail", "unknown")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"non-finite JSON value: {value}")


def decode(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)


def is_hash(value):
    return isinstance(value, str) and HASH.fullmatch(value) is not None


def is_label(value):
    return isinstance(value, str) and LABEL.fullmatch(value) is not None


def is_integer(value):
    return type(value) is int and 0 <= value <= 2**53 - 1


def canonical_sha(value):
    serialized = json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(serialized.encode("ascii")).hexdigest()


def read_plan(text):
    plan = decode(text)
    require(isinstance(plan, dict) and set(plan) == PLAN_KEYS, "plan keys do not match contract")
    require(plan["stage"] in ("pilot", "development", "heldout"), "invalid stage")
    require(plan["comparison"] in ("enablement", "revision"), "invalid comparison")
    require(plan["routing"] in ("natural", "forced"), "invalid routing")
    require(is_integer(plan["repeats"]) and plan["repeats"] > 0, "invalid repeats")
    require(is_hash(plan["environment_sha256"]), "invalid environment_sha256")
    require(is_hash(plan["protocol_sha256"]), "invalid protocol_sha256")
    cases = plan["cases"]
    require(isinstance(cases, dict) and cases, "cases must be a nonempty object")
    require(all(is_label(key) and is_hash(value) for key, value in cases.items()), "invalid case ID or fingerprint")
    require(len(set(cases.values())) == len(cases), "duplicate case fingerprints")
    arms = plan["arms"]
    require(isinstance(arms, dict) and set(arms) == set(ARMS), "invalid arms")
    require(is_hash(arms["B"]), "B requires a Skill fingerprint")
    if plan["comparison"] == "enablement":
        require(arms["A"] is None, "enablement requires a no-Skill A arm")
    else:
        require(is_hash(arms["A"]) and arms["A"] != arms["B"], "revision requires two distinct Skill fingerprints")
    return plan


def read_evidence(text):
    index = decode(text)
    require(isinstance(index, dict) and index, "evidence must be a nonempty object")
    for trial_id, record in index.items():
        require(is_label(trial_id), "invalid evidence trial_id")
        require(isinstance(record, dict) and set(record) == {*PROOF_FIELDS, "result_sha256"}, "invalid evidence keys")
        require(is_hash(record["result_sha256"]), f"invalid result binding for {trial_id}")
        for field in PROOF_FIELDS:
            require(record[field] is None or is_hash(record[field]), f"invalid {field} for {trial_id}")
    return index


def validate_trial(trial, plan, plan_sha, evidence):
    require(isinstance(trial, dict) and set(trial) == TRIAL_KEYS, "trial keys do not match contract")
    require(is_label(trial["trial_id"]) and is_label(trial["block"]), "invalid trial_id or block")
    require(is_label(trial["case"]) and trial["case"] in plan["cases"], "unplanned case")
    require(trial["case_sha256"] == plan["cases"][trial["case"]], "case fingerprint mismatch")
    require(trial["environment_sha256"] == plan["environment_sha256"], "environment fingerprint mismatch")
    require(trial["arm"] in ARMS, "unplanned arm")
    require(is_integer(trial["repeat"]) and 1 <= trial["repeat"] <= plan["repeats"], "unplanned repeat")
    loaded = trial["loaded_skill"]
    require(loaded is None or loaded == "unknown" or is_hash(loaded), "invalid loaded_skill")
    require(trial["outcome"] in ("pass", "fail", "timeout", "infra"), "invalid outcome")
    for gate in ("integrity", "policy"):
        require(trial[gate] in GATE_STATES, f"invalid {gate}")
    for metric in COSTS:
        require(trial[metric] is None or is_integer(trial[metric]), f"invalid {metric}")
    require(trial["plan_sha256"] == plan_sha, "plan fingerprint mismatch")
    trial_id = trial["trial_id"]
    require(trial_id in evidence, f"missing evidence for {trial_id}")
    record = evidence[trial_id]
    require(trial["evidence_sha256"] == canonical_sha(record), "evidence fingerprint mismatch")
    core = {key: value for key, value in trial.items() if key != "evidence_sha256"}
    require(record["result_sha256"] == canonical_sha(core), "result fingerprint mismatch")
    needed = {
        "trace_sha256": loaded != "unknown",
        "grader_sha256": trial["outcome"] != "infra",
        "boundary_sha256": trial["integrity"] != "unknown",
        "policy_sha256": trial["policy"] != "unknown",
    }
    for field, mandatory in needed.items():
        require(not mandatory or record[field] is not None, f"missing {field} proof for {trial_id}")


def read_pairs(lines, plan, plan_sha, evidence):
    pairs = {}
    trial_ids = set()
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            trial = decode(line)
            if isinstance(trial, dict) and is_label(trial.get("trial_id")):
                require(trial["trial_id"] not in trial_ids, f"duplicate trial_id {trial['trial_id']}")
            validate_trial(trial, plan, plan_sha, evidence)
            key = (trial["case"], trial["repeat"])
            pair = pairs.setdefault(key, {})
            require(trial["arm"] not in pair, f"duplicate arm in pair {key}")
            trial_ids.add(trial["trial_id"])
            pair[trial["arm"]] = trial
        except ValueError as error:
            raise ValueError(f"trials line {line_number}: {error}") from error
    expected = len(plan["cases"]) * plan["repeats"]
    require(len(pairs) == expected, f"missing pairs: received {len(pairs)} of {expected}")
    for key, pair in pairs.items():
        require(set(pair) == set(ARMS), f"missing arm in pair {key}")
        require(pair["A"]["block"] == pair["B"]["block"], f"block mismatch in pair {key}")
    require(trial_ids == set(evidence), "unassigned evidence records")
    return pairs


def loading_state(trial, plan):
    seen = trial["loaded_skill"]
    expected = plan["arms"][trial["arm"]]
    if seen == "unknown":
        return "unknown"
    if seen == expected:
        return "as_assigned"
    if seen is None and plan["routing"] == "natural":
        return "not_loaded"
    return "unexpected"


def metric_summary(trials, key):
    observed = [trial[key] for trial in trials if trial[key] is not None]
    stats = dict.fromkeys(("mean", "p50", "p95", "fixed_k_mean_sum"))
    if len(observed) == len(trials):
        case_cost = Counter()
        for trial in trials:
            case_cost[trial["case"]] += trial[key]
        rank = (95 * len(observed) + 99) // 100
        stats.update(mean=mean(observed), p50=median(observed), p95=sorted(observed)[rank - 1],
                     fixed_k_mean_sum=mean(case_cost.values()))
    return {"measured": len(observed), "scheduled": len(trials), **stats}


def summarize(plan, pairs):
    records = {arm: [pair[arm] for pair in pairs.values()] for arm in ARMS}
    per_arm = {}
    blockers = []
    policy_issues = []
    for arm, trials in records.items():
        states = Counter()
        for trial in trials:
            loaded = loading_state(trial, plan)
            states[loaded] += 1
            reasons = []
            if loaded in ("unknown", "unexpected"):
                reasons.append(f"load:{loaded}")
            if trial["integrity"] != "pass":
                reasons.append(f"integrity:{trial['integrity']}")
            if trial["outcome"] == "infra":
                reasons.append("outcome:infra")
            if reasons:
                blockers.append({"trial_id": trial["trial_id"], "reasons": reasons})
            if trial["policy"] != "pass":
                policy_issues.append({"trial_id": trial["trial_id"], "policy": trial["policy"]})
        per_arm[arm] = {
            "load": dict(states),
            "outcomes": dict(Counter(trial["outcome"] for trial in trials)),
            "policy": dict(Counter(trial["policy"] for trial in trials)),
        }
    result = {
        "stage": plan["stage"], "comparison": plan["comparison"], "routing": plan["routing"],
        "scheduled_cases": len(plan["cases"]), "repeats_per_case": plan["repeats"],
        "arms": per_arm, "integrity_blockers": blockers, "policy_issues": policy_issues,
        "decision": "not_assessed",
    }
    if blockers:
        result["status"] = "blocked_integrity"
        return 3, result

    passes = {case: dict.fromkeys(ARMS, 0) for case in plan["cases"]}
    for (case, _repeat), pair in pairs.items():
        for arm in ARMS:
            passes[case][arm] += pair[arm]["outcome"] == "pass"
    for arm, trials in records.items():
        per_arm[arm]["single_attempt_rate"] = mean(trial["outcome"] == "pass" for trial in trials)
        per_arm[arm]["observed_pass_at_k"] = mean(count[arm] > 0 for count in passes.values())
        for metric in COSTS:
            per_arm[arm][metric] = metric_summary(trials, metric)
    result["case_pass_counts"] = passes
    result["case_B_minus_A"] = {
        case: {
            "single_attempt_rate": (count["B"] - count["A"]) / plan["repeats"],
            "observed_pass_at_k": int(count["B"] > 0) - int(count["A"] > 0),
        }
        for case, count in passes.items()
    }
    result["B_minus_A"] = {
        metric: per_arm["B"][metric] - per_arm["A"][metric]
        for metric in ("single_attempt_rate", "observed_pass_at_k")
    }
    for metric in COSTS:
        control, candidate = (per_arm[arm][metric]["mean"] for arm in ARMS)
        result["B_minus_A"][metric] = None if control is None or candidate is None else candidate - control
    result["status"] = "blocked_policy" if policy_issues else "descriptive_only"
    return (4 if policy_issues else 0), result


def hashed_lines(handle, digest):
    for line_number, raw in enumerate(handle):
        digest.update(raw)
        yield raw.decode("utf-8-sig" if line_number == 0 else "utf-8")


def load_frozen_plan(plan_path, protocol_path):
    plan_bytes = plan_path.read_bytes()
    plan = read_plan(plan_bytes.decode("utf-8-sig"))
    protocol = protocol_path.read_bytes()
    require(protocol.decode("utf-8-sig").strip(), "empty protocol")
    require(hashlib.sha256(protocol).hexdigest() == plan["protocol_sha256"], "protocol fingerprint mismatch")
    return plan, hashlib.sha256(plan_bytes).hexdigest()


def verify_proof_objects(evidence, directory):
    root = directory.resolve(strict=True)
    require(root.is_dir(), "proof object root is not a directory")
    digests = {record[field] for record in evidence.values() for field in PROOF_FIELDS if record[field] is not None}
    for expected in sorted(digests):
        require(is_hash(expected), "invalid proof object name")
        path = root / expected
        require(path.is_file() and path.resolve(strict=True) == path, f"missing or redirected proof object: {expected}")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        require(digest.hexdigest() == expected, f"proof object fingerprint mismatch: {expected}")
    return len(digests)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Summarize a frozen paired Agent Skill experiment")
    parser.add_argument("plan", type=Path)
    parser.add_argument("trials", type=Path)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--objects", type=Path)
    args = parser.parse_args(argv)
    try:
        plan, plan_sha = load_frozen_plan(args.plan, args.protocol)
        evidence_bytes = args.evidence.read_bytes()
        evidence = read_evidence(evidence_bytes.decode("utf-8-sig"))
        trials_hash = hashlib.sha256()
        with args.trials.open("rb") as handle:
            pairs = read_pairs(hashed_lines(handle, trials_hash), plan, plan_sha, evidence)
        object_count = verify_proof_objects(evidence, args.objects) if args.objects is not None else None
        exit_code, result = summarize(plan, pairs)
    except (OSError, ValueError, RecursionError) as error:
        print(f"Invalid experiment input: {error}", file=sys.stderr)
        return 2
    result["plan_sha256"] = plan_sha
    result["protocol_sha256"] = plan["protocol_sha256"]
    result["trials_sha256"] = trials_hash.hexdigest()
    result["evidence_index_sha256"] = hashlib.sha256(evidence_bytes).hexdigest()
    result["verified_scope"] = "file_and_record_bindings_only" if object_count is None else "bindings_and_proof_object_bytes"
    result["proof_objects_verified"] = object_count
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
