"""Validate evidence records for product-film reviews with the standard library."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

CONTROLS = ("brief", "assets", "runtime", "output", "clock", "retry_budget")
KINDS = ("carry", "replacement", "intentional_cut", "unclear")
PHASES = ("end_to_end", "first_draft", "first_acceptable", "render_only", "unspecified")
OUTCOMES = ("failed", "rejected", "accepted", "timeout")


def number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def text(value):
    return isinstance(value, str) and bool(value.strip())


def elapsed_valid(item):
    return (isinstance(item, dict)
            and number(item.get("seconds")) and item["seconds"] > 0
            and item.get("qualifier") in ("exact", "approx", "lower_bound")
            and item.get("basis") in ("author", "measured")
            and item.get("phase", "unspecified") in PHASES
            and text(item.get("locator")))


def attempt_valid(item):
    return (isinstance(item, dict) and item.get("kind") in ("first", "rebuild")
            and item.get("outcome") in OUTCOMES and text(item.get("locator"))
            and "seconds" in item
            and (item["seconds"] is None or (number(item["seconds"]) and item["seconds"] > 0)))


def boundary_counts(handoffs, duration, label, errors):
    counts, times = Counter(), set()
    if not isinstance(handoffs, list):
        errors.append(f"{label}: handoffs must be an array")
        return counts
    for i, handoff in enumerate(handoffs):
        edge = f"{label}.handoffs[{i}]"
        if not isinstance(handoff, dict):
            errors.append(f"{edge}: needs an object")
            continue
        status, samples, t = (handoff.get(k) for k in ("status", "samples", "time"))
        if status not in KINDS:
            errors.append(f"{edge}: invalid status")
            continue
        required = ("before", "after", "locator", "object") if status == "carry" else ("before", "after", "locator")
        if not all(text(handoff.get(k)) for k in required):
            errors.append(f"{edge}: needs " + ", ".join(required))
            continue
        has_samples = (isinstance(samples, list) and len(samples) == 3
                       and all(number(x) for x in samples))
        if not has_samples or not number(t) or not number(duration):
            errors.append(f"{edge}: needs boundary time, three samples and known reel duration")
            continue
        a, b, c = samples
        if not (0 <= a < b < c < duration and a < t < c):
            errors.append(f"{edge}: samples must bracket the boundary and occur before reel EOF")
            continue
        if t in times:
            errors.append(f"{edge}: duplicate boundary time {t}")
            continue
        times.add(t)
        counts[status] += 1
    return counts


def validate(document):
    if not isinstance(document, dict):
        return ["root must be an object"], {}
    errors = []

    def check(condition, message):
        if not condition:
            errors.append(message)

    mode = document.get("mode")
    check(mode in ("reported", "rerun"), "mode must be reported or rerun")
    check(text(document.get("source")), "source must locate the material or common input")
    shared_duration = document.get("source_duration_s")
    if shared_duration is not None:
        check(number(shared_duration) and shared_duration > 0, "invalid source_duration_s")

    controls, evidence = document.get("controls"), document.get("control_evidence", {})
    if not isinstance(controls, dict) or not isinstance(evidence, dict):
        return errors + ["controls and control_evidence must be objects"], {}
    for key in CONTROLS:
        status = controls.get(key)
        check(status in ("same", "mixed", "unknown"), f"{key}: invalid or missing control")
        if status in ("same", "mixed"):
            check(text(evidence.get(key)), f"{key}: declared control needs a locator")

    runs = document.get("runs")
    if not isinstance(runs, list) or not runs:
        return errors + ["runs must contain at least one review"], {}
    tools = Counter(run["tool"].strip().casefold() for run in runs
                    if isinstance(run, dict) and text(run.get("tool")))
    seen_ids, phases, results = set(), set(), []
    all_exact_with_reels = True
    for index, run in enumerate(runs):
        name = f"runs[{index}]"
        if not isinstance(run, dict):
            errors.append(f"{name}: needs an object")
            continue
        tool = run.get("tool")
        check(text(tool), f"{name}: tool is needed")
        if text(tool) and tools[tool.strip().casefold()] > 1:
            check(text(run.get("run_id")), f"{name}: repeated tool needs a run_id")
        if "run_id" in run:
            run_id = run["run_id"]
            if text(run_id) and run_id.strip() not in seen_ids:
                seen_ids.add(run_id.strip())
            else:
                errors.append(f"{name}: missing or duplicate run_id")

        has_reel = text(run.get("reel"))
        if "reel" in run or "duration_s" in run:
            duration = run.get("duration_s")
            check(has_reel and number(duration) and duration > 0,
                  f"{name}: own timeline needs reel and positive duration_s")
        else:
            duration = shared_duration

        elapsed = run.get("elapsed")
        valid_elapsed = elapsed_valid(elapsed)
        if elapsed is not None:
            check(valid_elapsed, f"{name}: elapsed needs seconds, qualifier, basis, valid phase and locator")
        if valid_elapsed:
            phases.add(elapsed.get("phase", "unspecified"))
        exact_measured = valid_elapsed and elapsed["basis"] == "measured" and elapsed["qualifier"] == "exact"
        all_exact_with_reels &= exact_measured and has_reel

        attempts = run.get("attempts")
        if attempts is not None:
            valid_attempts = isinstance(attempts, list) and all(attempt_valid(item) for item in attempts)
            check(valid_attempts, f"{name}: invalid attempt record")
            if valid_attempts and attempts and exact_measured and elapsed.get("phase") == "first_acceptable":
                check(any(item["outcome"] == "accepted" for item in attempts),
                      f"{name}: first_acceptable contradicts the recorded attempts")
        metric = run.get("tool_metric")
        if metric is not None:
            check(isinstance(metric, dict) and text(metric.get("metric"))
                  and number(metric.get("value")) and text(metric.get("locator"))
                  and "passed" not in metric and "total" not in metric,
                  f"{name}: tool metric needs a name, value and locator (use verifier_result for counts)")
        verifier = run.get("verifier_result")
        if verifier is not None:
            passed, total = (verifier.get(k) for k in ("passed", "total")) if isinstance(verifier, dict) else (None, None)
            check(type(passed) is int and type(total) is int and 0 <= passed <= total and total > 0
                  and text(verifier.get("scope")) and text(verifier.get("locator")),
                  f"{name}: verifier_result needs valid counts, scope and locator")

        counts = boundary_counts(run.get("handoffs"), duration, name, errors)
        results.append({"tool": tool, "run_id": run.get("run_id"), "elapsed": elapsed,
                        "tool_metric": metric, "verifier_result": verifier,
                        "reviewed_boundaries": sum(counts.values()), "handoffs": dict(counts)})

    missing_controls = [key for key in CONTROLS if controls.get(key) != "same"]
    limits = []
    if mode != "rerun":
        limits.append("not a rerun")
    if len(tools) < 2:
        limits.append("fewer than two distinct tools")
    if missing_controls:
        limits.append("unmatched conditions")
    if not all_exact_with_reels:
        limits.append("missing exact measured timings or output references")
    if len(phases) != 1 or "unspecified" in phases:
        limits.append("timing phase differs or is unspecified")
    return errors, {
        "scope": "controlled_trials" if not errors and not limits else "observations_only",
        "scope_limits": limits,
        "controls_needing_attention": missing_controls,
        "runs": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        document = json.loads(args.record.read_text(encoding="utf-8-sig"))
        errors, report = validate(document)
    except (OSError, ValueError) as exc:
        errors, report = [str(exc)], {}
    print(json.dumps({"status": "fail" if errors else "pass", "errors": errors, **report},
                     ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
