"""Check the reachability and example traces of a small composer state machine."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path


def nonempty_strings(value, field):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{field} must be a nonempty list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError(f"{field} entries must be nonempty strings")
    return value


def validate(machine):
    names = nonempty_strings(machine["states"], "states")
    states = set(names)
    if len(states) != len(names):
        raise ValueError("state names must be unique")
    initial = machine["initial"]
    if initial not in states:
        raise ValueError(f"unknown initial state: {initial}")
    rules = machine["transitions"]
    if not isinstance(rules, list) or not rules:
        raise ValueError("transitions must be a nonempty list")

    edges = defaultdict(dict)
    for rule in rules:
        before, event, after = rule["from"], rule["event"], rule["to"]
        if before not in states or after not in states:
            raise ValueError(f"unknown state in transition {rule}")
        if not isinstance(event, str) or not event.strip():
            raise ValueError(f"missing event in transition {rule}")
        if event in edges[before]:
            raise ValueError(f"ambiguous event {event!r} from {before!r}")
        edges[before][event] = after

    reachable = {initial}
    todo = deque([initial])
    while todo:
        current = todo.popleft()
        for next_state in edges[current].values():
            if next_state not in reachable:
                reachable.add(next_state)
                todo.append(next_state)
    if unreachable := states - reachable:
        raise ValueError(f"unreachable states: {', '.join(sorted(unreachable))}")

    cases = machine["scenarios"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("scenarios must be a nonempty list")
    case_names = set()
    for case in cases:
        label = case["name"]
        if not isinstance(label, str) or not label.strip() or label in case_names:
            raise ValueError(f"missing or duplicate scenario name: {label!r}")
        case_names.add(label)
        current = case.get("initial", initial)
        if current not in states:
            raise ValueError(f"{label}: unknown initial state {current!r}")
        for event in nonempty_strings(case["events"], f"{label}.events"):
            if event not in edges[current]:
                raise ValueError(f"{label}: {event!r} is unavailable from {current!r}")
            current = edges[current][event]
        if current != case["expect"]:
            raise ValueError(f"{label}: ended at {current!r}, expected {case['expect']!r}")
    return len(states), len(rules), len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("machine", type=Path)
    args = parser.parse_args()
    try:
        machine = json.loads(args.machine.read_text(encoding="utf-8-sig"))
        states, edges, cases = validate(machine)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    print(f"PASS {states} reachable states, {edges} unique transitions, {cases} scenarios")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
