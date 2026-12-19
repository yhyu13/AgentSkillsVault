#!/usr/bin/env python3
"""Print or save a markdown/JSON digest of the live wall state."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wall_core import atomic_write_bytes, load_state, parse_ts, state_to_markdown, validate_stale_after  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Summarize live wall state for an orchestrator.")
    parser.add_argument("--state-dir", default="wall-state")
    parser.add_argument("--stale-after", type=float, default=120.0)
    parser.add_argument("--json", action="store_true", help="emit JSON instead of markdown")
    parser.add_argument("--out", default=None, help="also write output to this file")
    parser.add_argument(
        "--fail-on",
        default="none",
        help="comma-separated gates: none, any, stale, blocked, errors",
    )
    parser.add_argument("--now", default=None, help="ISO-8601 timestamp override (testing)")
    args = parser.parse_args(argv)

    try:
        validate_stale_after(args.stale_after)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    gates = [part.strip().lower() for part in str(args.fail_on).split(",") if part.strip()]
    if not gates:
        gates = ["none"]
    allowed_gates = {"none", "any", "stale", "blocked", "errors"}
    unknown = [g for g in gates if g not in allowed_gates]
    if unknown:
        print("error: unknown --fail-on value(s): %s" % ", ".join(unknown), file=sys.stderr)
        return 2
    now_ts = None
    if args.now is not None and args.now.strip().lower() != "now":
        now_ts = parse_ts(args.now)
        if now_ts is None:
            print("error: --now must be an ISO-8601 timestamp or 'now'", file=sys.stderr)
            return 2

    state = load_state(Path(args.state_dir), stale_after=args.stale_after, now=now_ts)
    if args.json:
        output = json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    else:
        output = state_to_markdown(state)

    if args.out:
        try:
            atomic_write_bytes(Path(args.out), output.encode("utf-8"))
        except OSError as exc:
            print("error: cannot write --out (%s)" % exc, file=sys.stderr)
            return 1

    sys.stdout.write(output)

    triggered = []
    summary = state["summary"]
    if summary["stale"] > 0:
        triggered.append("stale")
    if summary["blocked"] > 0:
        triggered.append("blocked")
    if summary["errors"] > 0:
        triggered.append("errors")
    active_gates = set(gates)
    failed = False
    if "any" in active_gates and triggered:
        failed = True
    for gate in ("stale", "blocked", "errors"):
        if gate in active_gates and summary[gate] > 0:
            failed = True
    if failed:
        print(
            "digest gate failed: --fail-on %s (triggered: %s)"
            % (",".join(gates), ",".join(triggered) or "none"),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
