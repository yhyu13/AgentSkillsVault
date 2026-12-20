"""Summarize accepted matched tasks and their separately tracked release cohorts."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from statistics import median
import sys


ARMS = ("baseline", "pilot")
PHASES = ("implementation_min", "review_min", "rework_min")


def number(value, label, minimum=0, maximum=1_000_000_000):
    if type(value) not in (int, Decimal) or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be a number in [{minimum}, {maximum}]")
    return Decimal(value)


def count(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")
    return value


def measured_count(value, label):
    return count(value, label) if value is not None else None


def nonempty(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value.strip()


def flag(value, label):
    if not isinstance(value, bool):
        raise ValueError(f"{label} must be true or false")
    return value


def as_number(value):
    return float(round(value, 3)) if value is not None else None


def elapsed_and_hours(row, label):
    elapsed = number(row["elapsed_min"], f"{label}.elapsed_min", minimum=Decimal("0.001"))
    human = sum(number(row[k], f"{label}.{k}") for k in PHASES)
    if human == 0:
        raise ValueError(f"{label} needs measured human time greater than zero")
    return elapsed, human


def matched_summary(rows):
    if not isinstance(rows, list):
        raise ValueError("pairs must be an array")
    seen = set()
    elapsed = []
    human = []
    for row in rows:
        pair_id = nonempty(row["id"], "pair.id")
        if pair_id in seen:
            raise ValueError(f"duplicate pair ID: {pair_id}")
        seen.add(pair_id)
        b, a = (elapsed_and_hours(row[arm], f"{pair_id}.{arm}") for arm in ARMS)
        elapsed.append((b[0], a[0]))
        human.append((b[1], a[1]))

    def stats(pairs):
        if not pairs:
            return {"baseline_median_min": None, "pilot_median_min": None,
                    "paired_median_change_pct": None}, None
        baseline, pilot = zip(*pairs)
        change = median((a - b) / b * 100 for b, a in pairs)
        return {"baseline_median_min": as_number(median(baseline)),
                "pilot_median_min": as_number(median(pilot)),
                "paired_median_change_pct": as_number(change)}, change

    return stats(elapsed), stats(human)


def release_summary(row, arm):
    values = {k: measured_count(row[k], f"{arm}.{k}")
              for k in ("mature", "failed", "pending", "pending_failed")}
    mature, failed, pending, early_failed = values.values()
    for numerator, denominator, label in ((failed, mature, "failed"),
                                           (early_failed, pending, "pending_failed")):
        if None not in (numerator, denominator) and numerator > denominator:
            raise ValueError(f"{arm}.{label} exceeds its release count")
    rate = Decimal(failed) / mature * 100 if mature and failed is not None else None
    return {**values, "failure_rate_pct": as_number(rate)}, rate


def cohort_bounds(summary):
    """Lowest and highest eventual failure rate in a closed release cohort."""
    mature, failed, pending, early_failed = (
        summary[k] for k in ("mature", "failed", "pending", "pending_failed")
    )
    if None in (mature, pending) or mature + pending == 0:
        return None
    size = mature + pending
    known_failed = (failed or 0) + (early_failed or 0)
    possible_failed = (mature if failed is None else failed) + pending
    return Decimal(known_failed) / size * 100, Decimal(possible_failed) / size * 100


def evaluate(data):
    study = data["study"]
    comparable = flag(study["comparable"], "study.comparable")
    coverage = flag(study["complete_task_coverage"], "study.complete_task_coverage")
    release_closed = flag(study["release_cohort_closed"], "study.release_cohort_closed")
    endpoint = nonempty(study["endpoint"], "study.endpoint")
    days = count(study["observation_days"], "study.observation_days", 1)
    severe = data["severe_events"]
    if not isinstance(severe, list):
        raise ValueError("severe_events must be an array")
    severe = [nonempty(event, "severe_events item") for event in severe]

    rules = data["thresholds"]
    min_pairs = count(rules["min_pairs"], "thresholds.min_pairs", 1)
    min_releases = count(rules["min_mature_per_arm"], "thresholds.min_mature_per_arm", 1)
    min_gain = number(rules["min_elapsed_gain_pct"], "thresholds.min_elapsed_gain_pct", 0, 100)
    max_human = number(rules["max_human_delta_pct"], "thresholds.max_human_delta_pct", -100)
    max_fail = number(rules["max_failure_delta_pp"], "thresholds.max_failure_delta_pp", -100, 100)
    max_absolute = number(rules["max_pilot_failure_pct"], "thresholds.max_pilot_failure_pct", 0, 100)

    elapsed, human = matched_summary(data["pairs"])
    b, a = (release_summary(data["releases"][arm], arm) for arm in ARMS)
    failure_delta = a[1] - b[1] if b[1] is not None and a[1] is not None else None
    unresolved = {arm: measured_count(study["unaccepted"][arm], f"{arm}.unaccepted") for arm in ARMS}
    release_ready = comparable and release_closed and all(
        rate is not None and summary["mature"] >= min_releases and summary["pending"] == 0
        for summary, rate in (a, b)
    )
    control_bounds = cohort_bounds(b[0]) if release_closed else None
    pilot_bounds = cohort_bounds(a[0]) if release_closed else None
    release_breaches = []
    if pilot_bounds and pilot_bounds[0] > max_absolute:
        release_breaches.append("pilot_failure_rate_above_absolute_ceiling")
    if comparable and pilot_bounds and control_bounds and pilot_bounds[0] - control_bounds[1] > max_fail:
        release_breaches.append("pilot_failure_delta_above_baseline_ceiling")
    if any(summary["pending_failed"] for summary, _ in (a, b)):
        release_note = "failures_already_observed_on_pending_releases"
    else:
        release_note = None
    gaps = []
    if not comparable:
        gaps.append("cohorts_not_comparable")
    if not coverage or any(value != 0 for value in unresolved.values()):
        gaps.append("check_unaccepted_or_unmeasured_tasks")
    pair_count = len(data["pairs"])
    if pair_count < min_pairs:
        gaps.append("more_accepted_pairs_needed")
    if not release_ready:
        gaps.append("release_observation_incomplete")

    timing_flags = []
    if comparable and pair_count >= min_pairs:
        if elapsed[1] > -min_gain:
            timing_flags.append("elapsed_gain_below_target")
        if human[1] > max_human:
            timing_flags.append("human_time_above_budget")
    if severe:
        signal = "pause_observed_severe_event"
    elif release_breaches:
        signal = "pause_release_guardrail"
    elif gaps:
        signal = "observe"
    elif timing_flags:
        signal = "adjust"
    else:
        signal = "consider_limited_expansion"

    return {
        "signal": signal,
        "data_gaps": gaps,
        "timing_flags": timing_flags,
        "release_breaches": release_breaches,
        "endpoint": endpoint,
        "accepted_pairs": pair_count,
        "unaccepted": unresolved,
        "elapsed": elapsed[0],
        "human": human[0],
        "releases": {"observation_days": days, "cohort_closed": release_closed,
                     "baseline": b[0], "pilot": a[0], "failure_delta_pp": as_number(failure_delta),
                     "guardrail_ready": release_ready, "observation_note": release_note},
        "severe_events": severe,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        text = args.input.read_text(encoding="utf-8-sig")
        result = evaluate(json.loads(text, parse_float=Decimal))
    except (OSError, UnicodeError, KeyError, TypeError, ValueError, InvalidOperation) as exc:
        parser.exit(2, f"Invalid pilot data: {exc}\n")
    json.dump(result, sys.stdout, ensure_ascii=True, indent=2)
    print()


if __name__ == "__main__":
    main()
