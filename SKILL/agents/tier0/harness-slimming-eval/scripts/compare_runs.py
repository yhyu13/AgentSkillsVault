"""Validate and summarize paired agent harness runs."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean, median

from paired_quality import analyze


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def unique_object(items):
    result = {}
    for key, value in items:
        require(key not in result, f"duplicate JSON field: {key}")
        result[key] = value
    return result


def metric(value, *, integer=False):
    if value is None:
        return
    types = (int,) if integer else (int, float)
    require(
        type(value) in types and math.isfinite(value) and value >= 0,
        "metrics must be finite, non-negative numbers or null",
    )


def load_comparison(payload):
    plan = payload["plan"]
    variants = plan["variants"]
    require(isinstance(variants, list) and len(variants) == 2,
            "plan needs two ordered variants")
    require(all(map(text, variants)) and variants[0] != variants[1],
            "variants need two distinct names")
    count = plan["replicates"]
    require(type(count) is int and count > 0, "replicates must be a positive integer")
    require(text(plan["model"]) and text(plan["control_id"]),
            "plan needs a named model and control")
    tasks = {}
    for task in plan["tasks"]:
        key = task["id"]
        require(text(key) and key not in tasks, "task ids must be nonempty and unique")
        require(text(task["family"]) and type(task["critical"]) is bool,
                f"{key}: family or critical flag is invalid")
        tasks[key] = task
    require(tasks, "no tasks in plan")

    indexed = {}
    for run in payload["runs"]:
        task, rep, variant = run["task_id"], run["replicate"], run["variant"]
        key = (task, rep, variant)
        require(task in tasks and variant in variants and type(rep) is int and 1 <= rep <= count,
                f"{key}: unplanned attempt")
        require(key not in indexed, f"{key}: duplicate attempt")
        require(all(run[k] == plan[k] for k in ("model", "control_id")),
                f"{key}: model or controls drifted")
        require(type(run["success"]) is bool and type(run["policy_violation"]) is bool,
                f"{key}: verifier or policy audit did not return a Boolean")
        require(text(run["trace"]), f"{key}: trace evidence is missing")
        for k in ("latency_s", "cost_usd"):
            metric(run[k])
        for k in ("input_tokens", "cached_input_tokens", "output_tokens"):
            metric(run[k], integer=True)
        for k in ("model_turns", "tool_calls", "tool_output_bytes"):
            metric(run.get(k), integer=True)
        total, cached = run["input_tokens"], run["cached_input_tokens"]
        require(total is None or cached is None or cached <= total,
                f"{key}: cached input exceeds total input")
        indexed[key] = run
    expected = len(tasks) * count * 2
    require(len(indexed) == expected, f"expected {expected} attempts, found {len(indexed)}")
    pairs = [
        (tasks[task], indexed[(task, rep, variants[0])], indexed[(task, rep, variants[1])])
        for task in tasks for rep in range(1, count + 1)
    ]
    return variants, count, pairs


def complete_column(rows, field):
    values = [row.get(field) for row in rows]
    return values if None not in values else None


def available_mean(values):
    return mean(values) if values is not None else None


def aggregate(rows):
    hits = sum(r["success"] for r in rows)
    total = complete_column(rows, "input_tokens")
    cached = complete_column(rows, "cached_input_tokens")
    output = complete_column(rows, "output_tokens")
    cost = complete_column(rows, "cost_usd")
    wall = complete_column(rows, "latency_s")
    mean_cost = available_mean(cost)
    return {
        "attempts": len(rows),
        "successes": hits,
        "success_rate": hits / len(rows),
        "policy_violations": sum(r["policy_violation"] for r in rows),
        "mean_cost_usd": mean_cost,
        "cost_per_success_usd": mean_cost / (hits / len(rows)) if mean_cost is not None and hits else None,
        "median_latency_s": median(wall) if wall is not None else None,
        "p95_latency_s": sorted(wall)[math.ceil(0.95 * len(wall)) - 1] if wall is not None else None,
        "mean_input_tokens": mean(total) if total is not None else None,
        "cached_input_fraction": sum(cached) / sum(total) if cached is not None and total and sum(total) else None,
        "mean_output_tokens": mean(output) if output is not None else None,
        "mean_model_turns": available_mean(complete_column(rows, "model_turns")),
        "mean_tool_calls": available_mean(complete_column(rows, "tool_calls")),
        "mean_tool_output_bytes": available_mean(complete_column(rows, "tool_output_bytes")),
        "missing_values": {
            key: sum(row.get(key) is None for row in rows)
            for key in ("latency_s", "cost_usd", "input_tokens", "cached_input_tokens",
                        "output_tokens", "model_turns", "tool_calls", "tool_output_bytes")
        },
    }


def observation(variants, pairs):
    return {
        "arms": {name: aggregate([p[index] for p in pairs])
                 for index, name in enumerate(variants, start=1)},
        "baseline_only_success": sum(a["success"] and not b["success"] for _, a, b in pairs),
        "candidate_only_success": sum(b["success"] and not a["success"] for _, a, b in pairs),
    }


def compare(payload, margin_pp=None, min_tasks=None):
    variants, count, pairs = load_comparison(payload)
    families = sorted({task["family"] for task, _, _ in pairs})
    policy = [row["trace"] for _, a, b in pairs for row in (a, b) if row["policy_violation"]]
    critical = [b["trace"] for task, _, b in pairs if task["critical"] and not b["success"]]
    strata = {f: [p for p in pairs if p[0]["family"] == f] for f in families}
    result = {
        "model": payload["plan"]["model"],
        "control_id": payload["plan"]["control_id"],
        "replicates_per_task": count,
        "kind": "descriptive",
        "overall": observation(variants, pairs),
        "families": {family: observation(variants, group) for family, group in strata.items()},
        "discordant_pairs": [
            {"task_id": task["id"], "replicate": a["replicate"],
             "passed_arm": a["variant"] if a["success"] else b["variant"],
             "baseline_trace": a["trace"], "candidate_trace": b["trace"]}
            for task, a, b in pairs if a["success"] != b["success"]
        ],
        "policy_violation_traces": policy,
        "candidate_critical_failure_traces": critical,
    }
    if margin_pp is not None:
        result["paired_quality"] = analyze(strata, pairs, margin_pp, min_tasks)
    return result, int(bool(policy or critical))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="paired run data with the frozen plan")
    parser.add_argument("--margin-pp", type=float, help="predeclared maximum loss, in percentage points")
    parser.add_argument("--min-tasks", type=int, help="predeclared minimum independent tasks per scope")
    args = parser.parse_args()
    try:
        require((args.margin_pp is None) == (args.min_tasks is None),
                "supply --margin-pp and --min-tasks together")
        if args.margin_pp is not None:
            require(0 < args.margin_pp < 100 and args.min_tasks >= 2,
                    "margin must be between 0 and 100 pp, with at least two tasks per scope")
        data = json.loads(args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
        result, code = compare(data, args.margin_pp, args.min_tasks)
        encoded = json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False)
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
        parser.exit(2, f"invalid comparison: {exc}\n")
    print(encoded)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
