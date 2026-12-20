#!/usr/bin/env python3
"""Check a trial record and suggest the next bounded action."""

import argparse
from datetime import date
import json
import math
from pathlib import Path


def mapping(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} requires text")
    return value.strip()


def number(value, label, minimum=0, integer=False):
    allowed = (int,) if integer else (int, float)
    if type(value) not in allowed or (isinstance(value, float) and not math.isfinite(value)) or value < minimum:
        raise ValueError(f"{label} must be a finite {'integer' if integer else 'number'} >= {minimum}")
    return value


def measure_units(units):
    if not isinstance(units, list):
        raise ValueError("result.units must be an array")
    seen = set()
    counted = {"hit": 0, "miss": 0, "unobserved": 0}
    for i, item in enumerate(units):
        name = f"result.units[{i}]"
        entry = mapping(item, name)
        unit_id = required_text(entry.get("id"), f"{name}.id").casefold()
        if unit_id in seen:
            raise ValueError(f"duplicate trial unit: {unit_id}")
        seen.add(unit_id)
        outcome = required_text(entry.get("outcome"), f"{name}.outcome")
        if outcome not in counted:
            raise ValueError(f"{name}.outcome must be hit, miss, or unobserved")
        required_text(entry.get("ref"), f"{name}.ref")
        counted[outcome] += 1
    return counted


def collaboration_status(value):
    indicators = mapping(value, "result.collaboration")
    statuses = {}
    for indicator in ("handoff", "decision", "willingness"):
        label = f"result.collaboration.{indicator}"
        row = mapping(indicators.get(indicator), label)
        status = required_text(row.get("status"), f"{label}.status")
        if status not in ("pass", "fail", "unknown"):
            raise ValueError(f"{label}.status must be pass, fail, or unknown")
        if status != "unknown":
            required_text(row.get("ref"), f"{label}.ref")
        statuses[indicator] = status
    return statuses


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def stop_record(reason, exceeded=()):
    return {
        "action": "end_trial", "evidence_status": "not_assessed", "stop_reason": reason,
        "exceeded_limits": list(exceeded),
    }


def review_limits(plan, result):
    limits = (
        ("elapsed_days", "window_days", 1),
        ("person_hours", "max_person_hours", 0),
        ("spend", "max_spend", 0),
    )
    remaining = {}
    errors = []
    for actual, limit, minimum in limits:
        try:
            actual_value = number(result.get(actual), f"result.{actual}")
            cap = number(plan.get(limit), f"plan.{limit}", minimum)
            remaining[limit] = cap - actual_value
        except ValueError as exc:
            errors.append(str(exc))
    return remaining, errors


def check_trial(value):
    record = mapping(value, "record")
    result = mapping(record.get("result"), "result")
    stop_ref = result.get("stop_ref", "")
    if not isinstance(stop_ref, str):
        raise ValueError("result.stop_ref must be text")
    if stop_ref.strip():
        return stop_record(stop_ref.strip())
    collaboration = result.get("collaboration")
    willingness = collaboration.get("willingness") if isinstance(collaboration, dict) else None
    if isinstance(willingness, dict) and willingness.get("status") == "fail":
        reason = required_text(willingness.get("ref"), "result.collaboration.willingness.ref")
        return stop_record(reason)

    plan = mapping(record.get("plan"), "plan")
    remaining, errors = review_limits(plan, result)
    exceeded = [label for label, amount in remaining.items() if amount < 0]
    if exceeded:
        return stop_record("agreed limit exceeded", exceeded)
    if errors:
        raise ValueError("; ".join(errors))

    for key in ("currency", "cohort", "unit", "behavior"):
        required_text(plan.get(key), f"plan.{key}")
    date.fromisoformat(required_text(plan.get("checkpoint"), "plan.checkpoint"))
    minimum_observed = number(plan.get("minimum_observed"), "plan.minimum_observed", 1, integer=True)
    minimum_hits = number(plan.get("minimum_hits"), "plan.minimum_hits", 1, integer=True)
    if minimum_hits > minimum_observed:
        raise ValueError("minimum_hits cannot exceed the planned sample floor")

    units = measure_units(result.get("units"))
    statuses = collaboration_status(collaboration)
    observed = units["hit"] + units["miss"]
    eligible = observed + units["unobserved"]
    market = "insufficient" if observed < minimum_observed else ("pass" if units["hit"] >= minimum_hits else "fail")

    if "fail" in statuses.values():
        action = "review_collaboration_failure"
    elif statuses["willingness"] == "unknown":
        action = "confirm_willingness"
    elif market == "fail":
        action = "redesign_market_test"
    elif "unknown" in statuses.values() or market == "insufficient":
        action = "collect_evidence"
    else:
        action = "plan_next_stage"
    at_limit = [label for label, amount in remaining.items() if amount == 0]
    preliminary_action = action
    if action == "collect_evidence" and at_limit:
        action = "review_or_replan"
    return {
        "action": action, "preliminary_action": preliminary_action,
        "evidence_status": "references_unverified", "action_requires_human_check": True,
        "market": market, "observed": observed, "eligible": eligible, "outcomes": units,
        "unobserved_fraction": round(units["unobserved"] / eligible, 4) if eligible else None,
        "collaboration": statuses, "remaining": remaining, "at_limit": at_limit,
        "exceeded_limits": [],
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("record", type=Path)
    args = cli.parse_args()
    try:
        value = json.loads(args.record.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
        answer = check_trial(value)
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True))
        return 2
    print(json.dumps(answer, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
