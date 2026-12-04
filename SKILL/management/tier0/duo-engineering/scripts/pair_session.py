#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record a pairing session against a duo charter.

    python pair_session.py start --duo duo.json --out sessions/2026-12-01.json
    python pair_session.py swap --session sessions/2026-12-01.json
    python pair_session.py pain --session sessions/2026-12-01.json --what "manual retry logic"
    python pair_session.py resolve --session sessions/2026-12-01.json --what "manual retry logic" --kind primitive --note "RetryPolicy"
    python pair_session.py decide --session sessions/2026-12-01.json --what "one branch" --why "shared context"
    python pair_session.py stop-used --session sessions/2026-12-01.json
    python pair_session.py end --session sessions/2026-12-01.json --shared-minutes 75 --duration-min 90
    python pair_session.py status --session sessions/2026-12-01.json

The tool only records. It does not decide whether the pairing was good; that is
duo_audit.py's job, and even that only checks the record, not the relationship.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

VERSION = 1


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        print("not found: %s" % path, file=sys.stderr)
        raise SystemExit(2)
    except json.JSONDecodeError as exc:
        print("not valid JSON: %s (%s)" % (path, exc), file=sys.stderr)
        raise SystemExit(2)


def save(path, doc):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print("wrote %s" % path)


def read_session(path):
    if not os.path.exists(path):
        print("session not found: %s (run start first)" % path, file=sys.stderr)
        raise SystemExit(2)
    return load(path)


def cmd_start(args):
    duo = load(args.duo)
    ids = [m.get("id") for m in duo.get("members") or []]
    if len(ids) != 2:
        raise SystemExit("duo.json must contain exactly two members")
    if os.path.exists(args.out) and not args.force:
        raise SystemExit("%s exists; pass --force to overwrite" % args.out)
    doc = {
        "version": VERSION,
        "session_id": os.path.splitext(os.path.basename(args.out))[0],
        "date": datetime.now().strftime("%Y-%m-%d"),
        "duo": duo.get("duo", {}).get("name", ""),
        "members": ids,
        "started_at": now(),
        "ended_at": "",
        "duration_min": 0,
        "shared_minutes": 0,
        "driver_swaps": 0,
        "stop_used": 0,
        "pain_points": [],
        "decisions": [],
    }
    save(args.out, doc)
    print("driver now: %s. log a swap at least once per the charter swap_min (default 60 minutes)." % ids[0])
    return 0


def cmd_swap(args):
    doc = read_session(args.session)
    doc["driver_swaps"] = int(doc.get("driver_swaps") or 0) + 1
    save(args.session, doc)
    print("driver_swaps=%d" % doc["driver_swaps"])
    return 0


def cmd_pain(args):
    what = (args.what or "").strip()
    if not what:
        raise SystemExit("--what cannot be empty")
    doc = read_session(args.session)
    pains = doc.setdefault("pain_points", [])
    hit = None
    for p in pains:
        if (p.get("what") or "").strip().lower() == what.lower():
            hit = p
            break
    if hit is None:
        hit = {"id": "p%d" % (len(pains) + 1), "what": what, "count": 0,
               "first_seen": now(), "resolution": {"kind": "none", "note": ""}}
        pains.append(hit)
    hit["count"] = int(hit.get("count") or 0) + 1

    # The third occurrence is a property of the duo, not of one file. Count the
    # same pain in sibling session files so "day 1: 1, day 2: 2" still fires.
    prior = 0
    prior_decided = (hit.get("resolution") or {}).get("kind") in ("primitive", "scheduled")
    base = os.path.dirname(os.path.abspath(args.session))
    for name in sorted(os.listdir(base)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(base, name)
        if os.path.abspath(path) == os.path.abspath(args.session):
            continue
        try:
            other = load(path)
        except (OSError, ValueError):
            continue
        if "session_id" not in other:
            continue
        if other.get("duo") and doc.get("duo") and other.get("duo") != doc.get("duo"):
            continue
        if other.get("members") and doc.get("members") and set(other["members"]) != set(doc["members"]):
            continue
        for q in other.get("pain_points") or []:
            if (q.get("what") or "").strip().lower() == what.lower():
                prior += int(q.get("count") or 0)
                if (q.get("resolution") or {}).get("kind") in ("primitive", "scheduled"):
                    prior_decided = True
    total = prior + hit["count"]
    if prior_decided:
        print("本次 %d，以往 %d，累计 %d（以往已排期或已有原语，本次作为观察，不再要求命名）"
              % (hit["count"], prior, total))
    elif total >= 3:
        hit["needs_primitive"] = True
        print("本次 %d，以往 %d，累计 %d -> THIRD OCCURRENCE: "
              "stop patching. Name the primitive, write its input/output/failure "
              "behavior, then clear the gate with `resolve --kind primitive|scheduled`."
              % (hit["count"], prior, total))
    else:
        print("本次 %d，以往 %d，累计 %d" % (hit["count"], prior, total))
    save(args.session, doc)
    return 0


def cmd_decide(args):
    doc = read_session(args.session)
    if not (args.what or "").strip():
        raise SystemExit("--what cannot be empty")
    doc.setdefault("decisions", []).append({"at": now(), "what": args.what.strip(), "why": (args.why or "").strip()})
    save(args.session, doc)
    print("decisions=%d" % len(doc["decisions"]))
    return 0


def cmd_stop(args):
    doc = read_session(args.session)
    doc["stop_used"] = int(doc.get("stop_used") or 0) + 1
    save(args.session, doc)
    print("stop_used=%d" % doc["stop_used"])
    return 0


def cmd_end(args):
    doc = read_session(args.session)
    if args.duration_min is not None:
        duration = float(args.duration_min)
    else:
        started = datetime.fromisoformat(doc["started_at"])
        duration = (datetime.now(timezone.utc).astimezone() - started).total_seconds() / 60.0
        if duration < 5 or duration > 600:
            print(
                "wall-clock duration is %.1f min, outside 5..600; pass "
                "--duration-min explicitly (for a backfilled or quick-recorded session)"
                % duration, file=sys.stderr)
            return 2
    if not (30 <= duration <= 600):
        print("duration must be 30..600 minutes, got %.1f" % duration, file=sys.stderr)
        return 2
    if float(args.shared_minutes) > duration:
        print("shared-minutes cannot exceed duration (%.1f > %.1f)"
              % (float(args.shared_minutes), duration), file=sys.stderr)
        return 2
    doc["duration_min"] = round(duration, 1)
    doc["shared_minutes"] = round(float(args.shared_minutes), 1)
    doc["ended_at"] = now()
    save(args.session, doc)
    ratio = doc["shared_minutes"] / duration if duration else 0
    print("duration=%.1f min, shared=%.1f min, ratio=%.2f" % (duration, doc["shared_minutes"], ratio))
    if ratio < 0.6:
        print("WARN  shared ratio below 0.60: the record says this was parallel work, not pairing.")
    return 0


def cmd_resolve(args):
    what = (args.what or "").strip().lower()
    if not what:
        raise SystemExit("--what cannot be empty")
    doc = read_session(args.session)
    hit = None
    for p in doc.get("pain_points") or []:
        if (p.get("what") or "").strip().lower() == what:
            hit = p
            break
    if hit is None:
        raise SystemExit("no pain point named %r; log it with `pain` first" % args.what)
    hit["resolution"] = {"kind": args.kind, "note": (args.note or "").strip()}
    save(args.session, doc)
    print("resolved %r as %s" % (hit["what"], args.kind))
    return 0


def cmd_status(args):
    doc = read_session(args.session)
    pains = doc.get("pain_points") or []
    print("session %s  date=%s  duration=%s min  shared=%s min  swaps=%s  stops=%s" % (
        doc.get("session_id"), doc.get("date"), doc.get("duration_min"),
        doc.get("shared_minutes"), doc.get("driver_swaps"), doc.get("stop_used")))
    print("decisions=%d  pain_points=%d" % (len(doc.get("decisions") or []), len(pains)))
    for p in pains:
        kind = (p.get("resolution") or {}).get("kind")
        if kind == "primitive":
            mark = "PRIMITIVE"
        elif kind == "scheduled":
            mark = "SCHEDULED"
        elif p.get("count", 0) >= 3:
            mark = "NEEDS PRIMITIVE"
        else:
            mark = "observing"
        print("  - %s x%d  [%s]" % (p.get("what"), p.get("count", 0), mark))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("start")
    p.add_argument("--duo", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_start)

    p = sub.add_parser("swap")
    p.add_argument("--session", required=True)
    p.set_defaults(fn=cmd_swap)

    p = sub.add_parser("pain")
    p.add_argument("--session", required=True)
    p.add_argument("--what", required=True)
    p.set_defaults(fn=cmd_pain)

    p = sub.add_parser("decide")
    p.add_argument("--session", required=True)
    p.add_argument("--what", required=True)
    p.add_argument("--why", default="")
    p.set_defaults(fn=cmd_decide)

    p = sub.add_parser("stop-used")
    p.add_argument("--session", required=True)
    p.set_defaults(fn=cmd_stop)

    p = sub.add_parser("end")
    p.add_argument("--session", required=True)
    p.add_argument("--shared-minutes", type=float, required=True)
    p.add_argument("--duration-min", type=float, default=None)
    p.set_defaults(fn=cmd_end)

    p = sub.add_parser("resolve")
    p.add_argument("--session", required=True)
    p.add_argument("--what", required=True)
    p.add_argument("--kind", required=True, choices=["primitive", "scheduled", "patched"])
    p.add_argument("--note", default="")
    p.set_defaults(fn=cmd_resolve)

    p = sub.add_parser("status")
    p.add_argument("--session", required=True)
    p.set_defaults(fn=cmd_status)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
