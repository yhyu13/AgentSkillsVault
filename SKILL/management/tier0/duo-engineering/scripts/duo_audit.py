#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit a two-person engineering duo: charter, sessions, and the pairing report.

    python duo_audit.py init --out duo.json --names "A,B" --mission "..."
    python duo_audit.py check duo.json
    python duo_audit.py session sessions/2026-12-01.json --duo duo.json
    python duo_audit.py report sessions/ --duo duo.json --out audit.md
    python duo_audit.py --selftest

Exit codes
  0  all gates passed
  1  at least one blocking problem (printed as FAIL)
  2  wrong usage / unreadable file

The gates check that the *record* exists and the mechanisms were executed.
They cannot check whether two people actually shared one mental model. That is
stated in references/caveats.md and must not be papered over here.
"""
import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

VERSION = 1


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


def is_text(v, minimum=1):
    return isinstance(v, str) and len(v.strip()) >= minimum


def check_charter(doc):
    fails, warns = [], []
    if doc.get("version") != VERSION:
        fails.append("version must be %d" % VERSION)
    duo = doc.get("duo") or {}
    if not is_text(duo.get("name")):
        fails.append("duo.name is empty")
    if not is_text(duo.get("mission"), 8):
        fails.append("duo.mission needs at least 8 characters")
    horizon = duo.get("horizon_months")
    if not isinstance(horizon, int) or not (1 <= horizon <= 120):
        fails.append("duo.horizon_months must be an integer in 1..120")

    members = doc.get("members") or []
    if len(members) != 2:
        fails.append("members must contain exactly two people, found %d" % len(members))
    else:
        ids = [m.get("id") for m in members]
        if len(set(ids)) != 2 or not all(is_text(i) for i in ids):
            fails.append("members need two unique non-empty ids")
        primaries = [m.get("primary") for m in members]
        if len({p for p in primaries if is_text(p)}) < 2:
            fails.append("the two members must declare different primary roles")
        for m in members:
            mid = m.get("id", "?")
            if not is_text(m.get("secondary")):
                fails.append("member %s has no secondary role" % mid)
            owns = m.get("owns") or []
            if not isinstance(owns, list) or not owns:
                fails.append("member %s owns nothing" % mid)
            if not m.get("deep_skills"):
                warns.append("member %s lists no deep skill; complementarity is unproven" % mid)

    if not is_text(doc.get("shared_artifact")):
        fails.append("shared_artifact is empty (one machine / one repo / one branch)")

    stop = doc.get("stop_protocol") or {}
    if not is_text(stop.get("signal")):
        fails.append("stop_protocol.signal is empty")
    if not is_text(stop.get("meaning"), 6):
        fails.append("stop_protocol.meaning needs at least 6 characters")
    cooldown = stop.get("cooldown_min")
    if not isinstance(cooldown, int) or not (1 <= cooldown <= 15):
        fails.append("stop_protocol.cooldown_min must be an integer in 1..15")

    cadence = doc.get("cadence") or {}
    if not isinstance(cadence.get("pair_days_per_week"), int) or not (1 <= cadence.get("pair_days_per_week", 0) <= 7):
        fails.append("cadence.pair_days_per_week must be an integer in 1..7")
    if not isinstance(cadence.get("session_min"), int) or not (45 <= cadence.get("session_min", 0) <= 480):
        fails.append("cadence.session_min must be an integer in 45..480")
    if not isinstance(cadence.get("swap_min"), int) or not (10 <= cadence.get("swap_min", 0) <= 120):
        fails.append("cadence.swap_min must be an integer in 10..120")
    elif isinstance(cadence.get("session_min"), int) and cadence["swap_min"] > cadence["session_min"]:
        fails.append("cadence.swap_min cannot exceed session_min")

    if doc.get("no_blame") is not True:
        fails.append("no_blame must be true; blame turns the stop protocol into avoidance")

    log = doc.get("decision_log")
    if log:
        base = os.path.dirname(os.path.abspath(doc.get("_path", "duo.json")))
        if not os.path.exists(os.path.join(base, log)):
            warns.append("decision_log %s does not exist yet" % log)
    else:
        warns.append("decision_log is not set; decisions will have nowhere to live")
    return fails, warns


def check_session(doc, charter=None):
    fails, warns = [], []
    if doc.get("version") != VERSION:
        fails.append("version must be %d" % VERSION)
    duration = doc.get("duration_min")
    if not isinstance(duration, (int, float)) or not (30 <= duration <= 600):
        fails.append("duration_min must be 30..600")
        duration = 0
    shared = doc.get("shared_minutes")
    if not isinstance(shared, (int, float)) or shared < 0:
        fails.append("shared_minutes must be a non-negative number")
        shared = 0
    if duration and shared > duration:
        fails.append("shared_minutes cannot exceed duration_min")
    elif duration and shared / duration < 0.5:
        fails.append("shared-minute ratio %.2f < 0.50: this is not a pairing session" % (shared / duration))
    elif duration and shared / duration < 0.6:
        warns.append("shared-minute ratio %.2f < 0.60: this is parallel work, not pairing" % (shared / duration))

    swaps = doc.get("driver_swaps")
    # The charter's swap_min is the contract; every session swaps at least once.
    swap_min = 60
    if charter:
        raw = ((charter.get("cadence") or {}).get("swap_min"))
        if isinstance(raw, int) and 10 <= raw <= 120:
            swap_min = raw
    need_swaps = max(1, -(-int(duration) // swap_min)) if duration else 1
    if not isinstance(swaps, int) or swaps < need_swaps:
        fails.append("driver_swaps must be >= %d for a %.0f-minute session at swap_min=%d"
                     % (need_swaps, duration, swap_min))

    if not isinstance(doc.get("stop_used", 0), int) or doc.get("stop_used", 0) < 0:
        fails.append("stop_used must be a non-negative integer")

    pains = doc.get("pain_points") or []
    if not isinstance(pains, list):
        fails.append("pain_points must be a list")
        pains = []
    for p in pains:
        count = p.get("count")
        what = p.get("what")
        if not is_text(what):
            fails.append("a pain point has no description")
            continue
        if not isinstance(count, int) or count < 1:
            fails.append("pain point %r has an invalid count" % what)
            continue
        res = p.get("resolution") or {}
        kind = res.get("kind")
        if count >= 3 and kind not in ("primitive", "scheduled"):
            fails.append(
                "pain point %r reached %d occurrences but resolution is %r; "
                "third occurrence must schedule or build a primitive" % (what, count, kind)
            )

    decisions = doc.get("decisions")
    if decisions is None:
        warns.append("no decisions list; a long session with zero decisions is suspicious")
    elif not isinstance(decisions, list):
        fails.append("decisions must be a list")

    if charter:
        ids = [m.get("id") for m in charter.get("members") or []]
        present = doc.get("members") or []
        if isinstance(present, list) and all(isinstance(x, str) for x in present) and present and set(present) != set(ids):
            fails.append("session members %s do not match charter members %s" % (present, ids))
        elif present and not (isinstance(present, list) and all(isinstance(x, str) for x in present)):
            fails.append("session members must be a list of member ids")
    return fails, warns


def cmd_check(args):
    doc = load(args.charter)
    doc["_path"] = args.charter
    fails, warns = check_charter(doc)
    return report("charter", args.charter, fails, warns)


def cmd_session(args):
    charter = load(args.duo) if args.duo else None
    doc = load(args.session)
    fails, warns = check_session(doc, charter)
    return report("session", args.session, fails, warns)


def report(kind, path, fails, warns):
    print("== %s: %s" % (kind, path))
    for w in warns:
        print("WARN  " + w)
    for f in fails:
        print("FAIL  " + f)
    if fails:
        print("RESULT  FAIL  %d blocking, %d warning" % (len(fails), len(warns)))
        return 1
    print("RESULT  PASS  0 blocking, %d warning" % len(warns))
    return 0


def cmd_init(args):
    names = [n.strip() for n in args.names.split(",") if n.strip()]
    if len(names) != 2:
        print("--names needs exactly two comma-separated ids", file=sys.stderr)
        return 2
    doc = {
        "version": VERSION,
        "duo": {"name": args.duo_name or "unnamed duo", "mission": args.mission, "horizon_months": 12},
        "members": [
            {"id": names[0], "primary": "generator", "secondary": "stabilizer",
             "owns": ["prototype", "framing"], "deep_skills": []},
            {"id": names[1], "primary": "stabilizer", "secondary": "generator",
             "owns": ["interfaces", "hardening"], "deep_skills": []},
        ],
        "shared_artifact": "one repository, one branch, one screen",
        "stop_protocol": {"signal": "hands off keyboard, five fingers open",
                          "meaning": "we are not solving the same problem; pause for two minutes",
                          "cooldown_min": 2},
        "cadence": {"pair_days_per_week": 1, "session_min": 120, "swap_min": 60},
        "decision_log": "decisions.md",
        "no_blame": True,
    }
    if os.path.exists(args.out) and not args.force:
        print("%s exists; pass --force to overwrite" % args.out, file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print("wrote %s" % args.out)
    print("next: fill members[].deep_skills and owners, then run: python duo_audit.py check %s" % args.out)
    return 0


def chart_duo_mismatch(doc, charter_duo, charter_ids):
    duo = (doc.get("duo") or "").strip()
    if duo and charter_duo and duo != charter_duo:
        return True
    members = doc.get("members") or []
    if members and charter_ids and set(members) != charter_ids:
        return True
    return False


def cmd_report(args):
    charter = load(args.duo)
    files = []
    if os.path.isdir(args.sessions):
        files = sorted(
            os.path.join(args.sessions, f) for f in os.listdir(args.sessions)
            if f.endswith(".json")
        )
    else:
        files = [args.sessions]
    rows, pains, primitives, scheduled, skipped = [], {}, [], [], []
    charter_duo = ((charter.get("duo") or {}).get("name") or "").strip()
    charter_ids = {m.get("id") for m in charter.get("members") or []}
    for path in files:
        doc = load(path)
        if "session_id" not in doc:
            continue  # a charter or unrelated JSON sitting in the same folder
        if chart_duo_mismatch(doc, charter_duo, charter_ids):
            skipped.append(os.path.basename(path))
            continue
        fails, warns = check_session(doc, charter)
        rows.append({
            "file": os.path.basename(path),
            "date": doc.get("date", ""),
            "duration": doc.get("duration_min", 0),
            "shared": doc.get("shared_minutes", 0),
            "swaps": doc.get("driver_swaps", 0),
            "stop_used": doc.get("stop_used", 0),
            "fails": len(fails),
            "warns": len(warns),
        })
        for p in doc.get("pain_points") or []:
            key = (p.get("what") or "").strip().lower()
            if not key:
                continue
            pains[key] = pains.get(key, 0) + int(p.get("count") or 0)
            res = p.get("resolution") or {}
            if res.get("kind") == "primitive":
                if key not in {k for k, _ in primitives}:
                    primitives.append((key, res.get("note") or ""))
            elif res.get("kind") == "scheduled":
                if key not in {k for k, _ in scheduled}:
                    scheduled.append((key, res.get("note") or ""))

    lines = ["# Duo audit", "", "Generated: %s" % datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
             "Sessions for other duos skipped: %d" % len(skipped), ""]
    lines += ["## Sessions", "", "| file | date | minutes | shared | swaps | stops | gate |",
              "|---|---|---|---|---|---|---|"]
    for r in rows:
        gate = "PASS" if r["fails"] == 0 else "FAIL(%d)" % r["fails"]
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["file"], r["date"], r["duration"], r["shared"], r["swaps"], r["stop_used"], gate))
    lines += ["", "## Recurring pain points", "", "| pain | occurrences | state |", "|---|---|---|"]
    if pains:
        for key, count in sorted(pains.items(), key=lambda kv: -kv[1]):
            if any(k == key for k, _ in primitives):
                state = "primitive"
            elif any(k == key for k, _ in scheduled):
                state = "scheduled"
            elif count >= 3:
                state = "needs primitive"
            else:
                state = "observing"
            lines.append("| %s | %d | %s |" % (key, count, state))
    else:
        lines.append("| (none recorded) | 0 | - |")
    lines += ["", "## Scheduled (pending)", ""]
    if scheduled:
        for key, note in scheduled:
            lines.append("- **%s** — %s" % (key, note or "(no note)"))
    else:
        lines.append("- none")
    lines += ["", "## Primitives", ""]
    if primitives:
        for key, note in primitives:
            lines.append("- **%s** — %s" % (key, note or "(no note)"))
    else:
        lines.append("- none yet")

    decided = {k for k, _ in primitives} | {k for k, _ in scheduled}
    unresolved = [(k, c) for k, c in sorted(pains.items(), key=lambda kv: -kv[1])
                  if c >= 3 and k not in decided]
    if unresolved:
        lines += ["", "## Blocking", ""]
        for k, c in unresolved:
            lines.append("- %r reached %d occurrences across sessions with no primitive" % (k, c))

    text = "\n".join(lines) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote %s (%d sessions)" % (args.out, len(rows)))
    else:
        print(text)
    return 1 if (any(r["fails"] for r in rows) or unresolved) else 0


def good_charter():
    return {
        "version": 1,
        "duo": {"name": "index-core", "mission": "共同拥有索引重建这条链路", "horizon_months": 12},
        "members": [
            {"id": "a", "primary": "generator", "secondary": "stabilizer",
             "owns": ["prototype"], "deep_skills": ["distributed storage"]},
            {"id": "b", "primary": "stabilizer", "secondary": "generator",
             "owns": ["interfaces"], "deep_skills": ["compiler"]},
        ],
        "shared_artifact": "one repository, one branch",
        "stop_protocol": {"signal": "hands off keyboard", "meaning": "pause and restate the shared goal", "cooldown_min": 2},
        "cadence": {"pair_days_per_week": 1, "session_min": 120, "swap_min": 60},
        "decision_log": "decisions.md",
        "no_blame": True,
    }


def good_session():
    return {
        "version": 1, "session_id": "s1", "date": "2026-12-01",
        "duration_min": 120, "shared_minutes": 100, "driver_swaps": 2,
        "stop_used": 1, "members": ["a", "b"], "decisions": [{"what": "use one branch", "why": "share context"}],
        "pain_points": [{"id": "p1", "what": "manual retry logic", "count": 3,
                         "resolution": {"kind": "primitive", "note": "RetryPolicy"}}],
    }


def run_selftest():
    cases = []

    def add(name, fn, expect):
        cases.append((name, fn, expect))

    add("good charter", lambda: check_charter(good_charter())[0], [])
    add("good session", lambda: check_session(good_session(), good_charter())[0], [])

    def mutate(base, path, value):
        doc = json.loads(json.dumps(base))
        cur = doc
        for key in path[:-1]:
            cur = cur[key]
        cur[path[-1]] = value
        return doc

    bad = [
        ("one member", mutate(good_charter(), ["members"], good_charter()["members"][:1])),
        ("same primary", mutate(good_charter(), ["members"], [
            dict(good_charter()["members"][0], primary="stabilizer"), good_charter()["members"][1]])),
        ("no stop signal", mutate(good_charter(), ["stop_protocol"], {"signal": "", "meaning": "pause", "cooldown_min": 2})),
        ("blame allowed", mutate(good_charter(), ["no_blame"], False)),
        ("no shared artifact", mutate(good_charter(), ["shared_artifact"], "")),
        ("no mission", mutate(good_charter(), ["duo", "mission"], "")),
    ]
    for name, doc in bad:
        add(name, lambda d=doc: check_charter(d)[0], "nonempty")

    sbad = [
        ("no swaps", mutate(good_session(), ["driver_swaps"], 0)),
        ("low shared ratio", mutate(good_session(), ["shared_minutes"], 40)),
        ("third pain patched", mutate(good_session(), ["pain_points"], [
            {"id": "p1", "what": "manual retry", "count": 3, "resolution": {"kind": "patched"}}])),
        ("wrong members", mutate(good_session(), ["members"], ["a", "c"])),
    ]
    for name, doc in sbad:
        add(name, lambda d=doc: check_session(d, good_charter())[0], "nonempty")

    failed = []
    for name, fn, expect in cases:
        got = fn()
        if expect == []:
            ok = got == []
        else:
            ok = bool(got)
        if not ok:
            failed.append(name)
    if failed:
        print("SELFTEST FAIL: " + ", ".join(failed), file=sys.stderr)
        return 1
    print("SELFTEST PASS: %d cases (%d good, %d negative)" % (
        len(cases), sum(1 for _, _, e in cases if e == []), sum(1 for _, _, e in cases if e != [])))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("init")
    p.add_argument("--out", required=True)
    p.add_argument("--names", required=True)
    p.add_argument("--mission", required=True)
    p.add_argument("--duo-name", default="")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("check")
    p.add_argument("charter")
    p = sub.add_parser("session")
    p.add_argument("session")
    p.add_argument("--duo", default="")
    p = sub.add_parser("report")
    p.add_argument("sessions")
    p.add_argument("--duo", required=True)
    p.add_argument("--out", default="")
    args = ap.parse_args()

    if args.selftest:
        return run_selftest()
    if args.cmd == "init":
        return cmd_init(args)
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "session":
        return cmd_session(args)
    if args.cmd == "report":
        return cmd_report(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
