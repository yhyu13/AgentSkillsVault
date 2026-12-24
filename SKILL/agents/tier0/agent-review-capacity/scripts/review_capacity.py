#!/usr/bin/env python3
"""Account for one review owner's remaining minutes in a single window."""

import argparse
import json
import sys
from pathlib import Path


def minutes(value, field, *, optional=False):
    if optional and value is None:
        return None
    if type(value) is not int or value < (1 if optional else 0):
        raise ValueError(f"{field}: expected {'positive' if optional else 'nonnegative'} integer minutes")
    return value


def register(item, seen):
    if not isinstance(item, dict):
        raise ValueError("each decision must be an object")
    identifier = item.get("id")
    if not isinstance(identifier, str) or not identifier.strip() or identifier != identifier.strip():
        raise ValueError("each decision needs a nonempty id without surrounding whitespace")
    if identifier in seen:
        raise ValueError(f"duplicate decision id: {identifier}")
    seen.add(identifier)
    return identifier


def estimate_decision(item, seen, *, state_required):
    identifier = register(item, seen)
    state = item.get("state")
    if state_required and state not in ("ready", "running", "reserved"):
        raise ValueError(f"{identifier}.state: use ready, running, or reserved")
    arrival = item.get("arrival", "unknown")
    if arrival not in ("unknown", "this-window", "later"):
        raise ValueError(f"{identifier}.arrival: use unknown, this-window, or later")
    estimate = minutes(item.get("review_minutes"), f"{identifier}.review_minutes", optional=True)
    if arrival == "later":
        window = item.get("scheduled_window")
        if state == "ready" or estimate is None or not isinstance(window, str) or not window.strip():
            raise ValueError(f"{identifier}: later requires an accepted scheduled_window, an estimate, and a decision that is not ready")
    return identifier, estimate, arrival


def assess(data):
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    if "candidate" in data:
        raise ValueError("use candidate_decisions to list all independent decisions for the proposed task")
    remaining = minutes(data.get("window_minutes_left"), "window_minutes_left")
    reserved = minutes(data.get("reserved_minutes"), "reserved_minutes")
    available = max(0, remaining - reserved)
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("items: expected a list")
    proposal = data.get("candidate_decisions")
    if proposal is not None and (not isinstance(proposal, list) or not proposal):
        raise ValueError("candidate_decisions: expected a nonempty list")

    seen = set()
    existing = [estimate_decision(item, seen, state_required=True) for item in items]
    candidate = [estimate_decision(item, seen, state_required=False) for item in (proposal or [])]
    all_decisions = existing + candidate
    current = sum(estimate or 0 for _, estimate, arrival in existing if arrival != "later")
    proposed = sum(estimate or 0 for _, estimate, arrival in candidate if arrival != "later")
    known_total = current + proposed
    unknown = [identifier for identifier, estimate, arrival in all_decisions if estimate is None and arrival != "later"]
    candidate_later = [identifier for identifier, _, arrival in candidate if arrival == "later"]

    if known_total > available:
        status = "pause-over-budget"
    elif unknown:
        status = "pause-unknown-review-minutes"
    elif proposal is None:
        status = "budget-only"
    elif candidate_later:
        status = "verify-later-window"
    else:
        status = "fits-budget"
    return {
        "status": status,
        "available_review_minutes": available,
        "known_current_review_minutes": current,
        "known_candidate_review_minutes": proposed,
        "known_demand_with_candidate": known_total,
        "remaining_after_known_demand": available - known_total,
        "unknown_review_ids": unknown,
        "scheduled_later_ids": [identifier for identifier, _, arrival in all_decisions if arrival == "later"],
        "candidate_later_ids": candidate_later,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("window", type=Path)
    args = parser.parse_args()
    try:
        result = assess(json.loads(args.window.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Input error: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
