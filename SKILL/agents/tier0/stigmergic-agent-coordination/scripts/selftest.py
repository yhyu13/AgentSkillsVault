#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Behavioural self-test for the stigmergic-agent-coordination scripts.

Runs real subprocesses against temporary SQLite databases and temporary
design files. No network, no third-party packages. Prints `ALL PASS n/n`
and exits 0 only if every check passes.
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
LEDGER = SCRIPTS / "ledger.py"
CHECK = SCRIPTS / "check_design.py"
GOOD = ROOT / "examples" / "designs" / "good.json"
BAD_CHAT = ROOT / "examples" / "designs" / "bad-group-chat.json"
BAD_EVIDENCE = ROOT / "examples" / "designs" / "bad-no-evidence.json"
POLICY = ROOT / "templates" / "policy.json"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", LEDGER_TEST_CLOCK="1")
ENV_NO_CLOCK = {k: v for k, v in ENV.items() if k != "LEDGER_TEST_CLOCK"}


class Harness:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: list[str] = []

    def check(self, name: str, cond: bool, detail: str = "") -> None:
        if cond:
            self.passed += 1
            print(f"ok   {name}")
        else:
            self.failed.append(name)
            print(f"FAIL {name}" + (f" :: {detail}" if detail else ""))

    def run(self, args: list[str], env: dict | None = None, timeout: int = 60) -> subprocess.CompletedProcess:
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=env or ENV, timeout=timeout)


def ledger(db: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(LEDGER), args[0], "--db", db, *args[1:]], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env or ENV, timeout=60)


def check(db: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return ledger(db, *args, env=env)


def check_design(h: Harness, path: Path | str, *extra: str) -> subprocess.CompletedProcess:
    return h.run([sys.executable, str(CHECK), str(path), *extra])


def export_json(db: str, now: float | None = None) -> dict:
    args = ["export", "--format", "json"]
    if now is not None:
        args += ["--now", str(now)]
    r = check(db, *args)
    return json.loads(r.stdout)


def gate_id(db: str) -> int:
    return int(export_json(db)["gate_decisions"][-1]["id"])


def task_of(db: str, tid: str) -> dict:
    return [t for t in export_json(db)["tasks"] if t["id"] == tid][0]


def write_design(tmp: str, name: str, mutate) -> Path:
    data = json.loads(GOOD.read_text(encoding="utf-8"))
    mutate(data)
    p = Path(tmp) / name
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


# ---------------------------------------------------------------- init / policy
def test_init_policy_errors(h: Harness, tmp: str) -> None:
    db = os.path.join(tmp, "policy.sqlite")
    r = check(db, "init", "--policy", str(POLICY), "--now", "1000")
    h.check("init --policy succeeds", r.returncode == 0 and "defaults" in r.stdout, r.stderr)
    r = check(db, "add-task", "--id", "P1", "--title", "policy default", "--done-when", "check passes",
              "--now", "1000")
    h.check("add-task uses policy task budget", r.returncode == 0, r.stderr)
    r = check(db, "claim", "--task", "P1", "--agent", "A", "--now", "1001")
    h.check("claim uses policy lease", r.returncode == 0, r.stderr)
    data = export_json(db)
    h.check("policy total budget stored as 100000", data["meta"]["total_budget_tokens"] == "100000", str(data["meta"]))
    h.check("policy task budget default is 10000", data["tasks"][0]["budget_tokens"] == 10000, str(data["tasks"][0]))
    h.check("policy lease default is 300s", data["tasks"][0]["lease_until"] == 1301.0, str(data["tasks"][0]))
    h.check("verify passes with policy defaults", check(db, "verify").returncode == 0)

    pol0 = os.path.join(tmp, "policy-zero.json")
    Path(pol0).write_text(json.dumps({"lease_seconds": 120, "task_budget_tokens": 2000, "total_budget_tokens": 0, "memory_review_days": 7}), encoding="utf-8")
    pzdb = os.path.join(tmp, "policy-zero.sqlite")
    rz = check(pzdb, "init", "--policy", pol0, "--now", "1000")
    h.check("policy total_budget_tokens=0 means no global cap and is accepted",
            rz.returncode == 0 and export_json(pzdb)["meta"]["total_budget_tokens"] == "0", rz.stderr)

    badinf = os.path.join(tmp, "policy-inf.json")
    Path(badinf).write_text('{"lease_seconds": 100, "task_budget_tokens": 1e999}', encoding="utf-8")
    r = check(os.path.join(tmp, "policy-inf.sqlite"), "init", "--policy", badinf, "--now", "1000")
    h.check("non-finite policy number rejected (exit 2) without creating db",
            r.returncode == 2 and not os.path.exists(os.path.join(tmp, "policy-inf.sqlite")), f"rc={r.returncode} {r.stderr}")

    r = check(os.path.join(tmp, "neg.sqlite"), "init", "--total-budget", "-5", "--now", "1000")
    h.check("negative total budget rejected (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    h.check("negative-budget init creates no file", not os.path.exists(os.path.join(tmp, "neg.sqlite")))

    r = check(db, "init", "--now", "2000")
    h.check("init refuses to overwrite existing db (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "init", "--force", "--now", "2000")
    h.check("--force without confirmation rejected (exit 2)", r.returncode == 2 and "confirm-erase-audit-log" in r.stderr, r.stderr)
    backup = os.path.join(tmp, "backup.sqlite")
    r = check(db, "init", "--force", "--confirm-erase-audit-log", "--backup", backup, "--now", "2000")
    h.check("--force with confirmation and backup succeeds", r.returncode == 0 and os.path.exists(backup), r.stderr)
    h.check("fresh ledger after --force has only the init event", len(export_json(db)["events"]) == 1)
    h.check("backup preserved old ledger events", len(export_json(backup)["events"]) >= 3)
    r = check(db, "init", "--now", "1000")
    check(db, "add-task", "--id", "BK1", "--title", "keep", "--done-when", "test passes", "--budget", "100", "--now", "1001")
    r = check(db, "init", "--force", "--confirm-erase-audit-log", "--backup", db + "-wal", "--now", "2000")
    h.check("backup path equal to a ledger sidecar rejected before deletion (exit 2)",
            r.returncode == 2 and "refusing" in r.stderr and task_of(db, "BK1")["id"] == "BK1", f"rc={r.returncode} {r.stderr}")

    clock_db = os.path.join(tmp, "clock.sqlite")
    r = ledger(clock_db, "init", "--now", "1000", env=ENV_NO_CLOCK)
    h.check("--now without LEDGER_TEST_CLOCK rejected (exit 2)", r.returncode == 2 and "LEDGER_TEST_CLOCK" in r.stderr, r.stderr)
    h.check("rejected test-clock init creates no file", not os.path.exists(clock_db))
    r = ledger(clock_db, "init", env=ENV_NO_CLOCK)
    h.check("normal init without --now works", r.returncode == 0, r.stderr)
    r = ledger(clock_db, "add-task", "--id", "N1", "--title", "x", "--done-when", "check passes", env=ENV_NO_CLOCK)
    r = ledger(clock_db, "claim", "--task", "N1", "--agent", "A", "--now", "9999999999", env=ENV_NO_CLOCK)
    h.check("claim --now without test clock rejected (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = ledger(clock_db, "verify", "--now", "9999999999", env=ENV_NO_CLOCK)
    h.check("verify --now without test clock rejected (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = ledger(clock_db, "list", "--now", "9999999999", env=ENV_NO_CLOCK)
    h.check("list --now without test clock rejected (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = ledger(clock_db, "list", "--now", "nan")
    h.check("list --now nan rejected even with test clock (exit 2)", r.returncode == 2 and "finite" in r.stderr, f"rc={r.returncode} {r.stderr}")

    corrupt = os.path.join(tmp, "corrupt.sqlite")
    Path(corrupt).write_text("this is not a sqlite database", encoding="utf-8")
    r = check(corrupt, "list")
    h.check("corrupt database fails cleanly with exit 2", r.returncode == 2 and "Traceback" not in r.stderr, r.stderr)


# ---------------------------------------------------------------- happy path
def test_happy_path(h: Harness, tmp: str) -> None:
    db = os.path.join(tmp, "happy.sqlite")
    check(db, "init", "--total-budget", "50000", "--now", "1000")
    check(db, "add-task", "--id", "T1", "--title", "contract", "--done-when", "contract commit exists",
          "--budget", "10000", "--now", "1000")
    check(db, "add-task", "--id", "T2", "--title", "tests", "--done-when", "tests pass",
          "--budget", "8000", "--depends-on", "T1", "--now", "1000")
    r = check(db, "add-task", "--id", "T1", "--title", "dup", "--done-when", "x", "--now", "1000")
    h.check("duplicate task id rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "list", "--ready", "--json")
    h.check("list --ready shows only tasks without open dependencies",
            [t["id"] for t in json.loads(r.stdout)] == ["T1"], r.stdout)
    r = check(db, "list", "--state", "open", "--json")
    h.check("list --state filters tasks", sorted(t["id"] for t in json.loads(r.stdout)) == ["T1", "T2"], r.stdout)
    r = check(db, "claim", "--task", "T2", "--agent", "A", "--lease", "100", "--now", "1000")
    h.check("claim blocked by open dependency (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "claim", "--task", "T1", "--agent", "A", "--lease", "100", "--tokens-estimate", "2000", "--now", "1000")
    h.check("claim T1 succeeds", r.returncode == 0, r.stderr)
    r = check(db, "claim", "--task", "T1", "--agent", "B", "--lease", "100", "--now", "1010")
    h.check("second claim while leased rejected (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "start", "--task", "T1", "--agent", "B", "--now", "1010")
    h.check("non-owner start rejected (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "heartbeat", "--task", "T1", "--agent", "B", "--lease", "100", "--now", "1030")
    h.check("non-owner heartbeat rejected (exit 3)", r.returncode == 3, f"rc={r.returncode}")
    r = check(db, "release", "--task", "T1", "--agent", "B", "--reason", "nope", "--now", "1031")
    h.check("non-owner release rejected (exit 3)", r.returncode == 3, f"rc={r.returncode}")
    r = check(db, "block", "--task", "T1", "--agent", "B", "--reason", "nope", "--now", "1032")
    h.check("non-owner block rejected (exit 3)", r.returncode == 3, f"rc={r.returncode}")
    r = check(db, "heartbeat", "--task", "T1", "--agent", "A", "--lease", "100", "--now", "1050")
    h.check("owner heartbeat succeeds", r.returncode == 0, r.stderr)
    r = check(db, "start", "--task", "T1", "--agent", "A", "--now", "1051")
    h.check("owner start succeeds", r.returncode == 0, r.stderr)
    r = check(db, "cancel", "--task", "T1", "--actor", "B", "--reason", "nope", "--now", "1052")
    h.check("non-owner cannot cancel an active task (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "complete", "--task", "T1", "--agent", "A", "--evidence", "   ", "--now", "1060")
    h.check("blank evidence rejected (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = check(db, "complete", "--task", "T1", "--agent", "A", "--evidence", "commit:abc123", "--tokens-used", "1500", "--now", "1060")
    h.check("complete with evidence succeeds", r.returncode == 0, r.stderr)
    t1 = task_of(db, "T1")
    h.check("completed task keeps evidence, owner and spend",
            t1["state"] == "done" and t1["evidence"] == "commit:abc123" and t1["owner"] == "A"
            and t1["spent_tokens"] == 1500 and t1["lease_until"] is None, str(t1))
    r = check(db, "claim", "--task", "T2", "--agent", "B", "--lease", "100", "--now", "1070")
    h.check("dependent task claimable after T1 done", r.returncode == 0, r.stderr)
    r = check(db, "complete", "--task", "T2", "--agent", "B", "--evidence", "pytest: 18 passed", "--now", "1080")
    h.check("claimed task may complete without start (start is optional)", r.returncode == 0, r.stderr)
    r = check(db, "verify")
    h.check("verify passes on happy path", r.returncode == 0 and "integrity=hash-chain+state-invariants" in r.stdout, r.stdout + r.stderr)
    data = export_json(db)
    h.check("export includes tasks, memory, usage, gates, events",
            len(data["tasks"]) == 2 and len(data["events"]) >= 5 and len(data["usage"]) == 1
            and data["gate_decisions"] == [], str(list(data)))
    r = check(db, "events", "--limit", "3")
    h.check("events prints audit trail", r.returncode == 0 and "task.completed" in r.stdout, r.stdout)
    r = check(db, "list", "--ready", "--json")
    h.check("list --ready empty when nothing is claimable", json.loads(r.stdout) == [], r.stdout)


# ---------------------------------------------------------------- leases, cancel, unblock
def test_lease_release_cancel(h: Harness, tmp: str) -> None:
    db = os.path.join(tmp, "lease.sqlite")
    check(db, "init", "--now", "1900")
    for tid in ("T1", "T2", "T3"):
        check(db, "add-task", "--id", tid, "--title", tid, "--done-when", "check passes", "--budget", "5000", "--now", "1999")
    check(db, "claim", "--task", "T1", "--agent", "A", "--lease", "100", "--now", "2000")
    r = check(db, "heartbeat", "--task", "T1", "--agent", "A", "--lease", "100", "--now", "2101")
    h.check("expired lease cannot heartbeat (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "claim", "--task", "T1", "--agent", "B", "--lease", "100", "--now", "2101")
    h.check("expired lease can be reclaimed by another agent", r.returncode == 0, r.stderr)
    r = check(db, "events", "--json", "--limit", "50")
    evs = json.loads(r.stdout)
    h.check("takeover writes lease_expired + claimed events",
            any(e["action"] == "task.lease_expired" for e in evs)
            and any(e["action"] == "task.claimed" and e["actor"] == "B" for e in evs))
    r = check(db, "release", "--task", "T1", "--agent", "B", "--reason", "handoff", "--now", "2102")
    h.check("owner release succeeds", r.returncode == 0, r.stderr)
    r = check(db, "claim", "--task", "T1", "--agent", "C", "--lease", "50", "--now", "2103")
    h.check("released task can be claimed", r.returncode == 0, r.stderr)
    r = check(db, "reap", "--now", "2200")
    h.check("reap returns expired leases to open", r.returncode == 0 and "T1" in r.stdout, r.stdout)
    r = check(db, "claim", "--task", "T1", "--agent", "D", "--lease", "50", "--now", "2201")
    h.check("reaped task can be claimed", r.returncode == 0, r.stderr)
    r = check(db, "block", "--task", "T1", "--agent", "D", "--reason", "waiting for API key", "--now", "2202")
    h.check("owner can block", r.returncode == 0, r.stderr)
    r = check(db, "claim", "--task", "T1", "--agent", "E", "--now", "2203")
    h.check("blocked task cannot be claimed (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "unblock", "--task", "T1", "--actor", "D", "--note", "self", "--now", "2204")
    h.check("blocker cannot unblock their own block (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = check(db, "unblock", "--task", "T1", "--actor", "lead", "--note", "key supplied", "--now", "2204")
    h.check("another actor can unblock", r.returncode == 0, r.stderr)
    r = check(db, "claim", "--task", "T1", "--agent", "E", "--lease", "50", "--now", "2205")
    h.check("unblocked task claimable", r.returncode == 0, r.stderr)
    r = check(db, "complete", "--task", "T1", "--agent", "E", "--evidence", "verified", "--now", "2210")
    h.check("task completes within lease", r.returncode == 0, r.stderr)

    check(db, "claim", "--task", "T3", "--agent", "A", "--lease", "100", "--now", "2300")
    r = check(db, "cancel", "--task", "T3", "--actor", "B", "--reason", "not mine", "--now", "2301")
    h.check("non-owner cannot cancel active task (exit 3)", r.returncode == 3, f"rc={r.returncode}")
    r = check(db, "cancel", "--task", "T3", "--actor", "A", "--reason", "no longer needed", "--now", "2302")
    h.check("owner can cancel an active task", r.returncode == 0, r.stderr)
    h.check("cancelled task has state cancelled, no owner, no lease",
            task_of(db, "T3")["state"] == "cancelled" and task_of(db, "T3")["owner"] is None
            and task_of(db, "T3")["lease_until"] is None)
    r = check(db, "claim", "--task", "T3", "--agent", "B", "--now", "2303")
    h.check("cancelled task cannot be claimed (exit 3)", r.returncode == 3, f"rc={r.returncode}")
    r = check(db, "cancel", "--task", "T2", "--actor", "lead", "--reason", "out of scope", "--now", "2304")
    h.check("open task can be cancelled", r.returncode == 0, r.stderr)
    r = check(db, "cancel", "--task", "T2", "--actor", "lead", "--reason", "again", "--now", "2305")
    h.check("cancelling twice rejected (exit 3)", r.returncode == 3, f"rc={r.returncode}")
    check(db, "add-task", "--id", "T4", "--title", "expired owner cancel", "--done-when", "check passes", "--budget", "5000", "--now", "2400")
    check(db, "claim", "--task", "T4", "--agent", "F", "--lease", "50", "--now", "2401")
    r = check(db, "cancel", "--task", "T4", "--actor", "F", "--reason", "late", "--now", "2460")
    h.check("expired owner cannot cancel (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "release", "--task", "T4", "--agent", "F", "--reason", "late", "--now", "2460")
    h.check("expired owner cannot release (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "claim", "--task", "T4", "--agent", "G", "--lease", "100", "--now", "2461")
    h.check("expired task can be reclaimed by another agent", r.returncode == 0, r.stderr)
    check(db, "add-task", "--id", "P1", "--title", "parent", "--done-when", "check passes", "--budget", "5000", "--now", "2470")
    check(db, "add-task", "--id", "P2", "--title", "child", "--done-when", "check passes", "--budget", "5000", "--depends-on", "P1", "--now", "2471")
    r = check(db, "cancel", "--task", "P1", "--actor", "lead", "--reason", "obsolete", "--now", "2472")
    h.check("cancelling a task with dependents warns on stderr", r.returncode == 0 and "dependency" in r.stderr and "P2" in r.stderr, r.stderr)
    h.check("verify passes after lease/cancel scenarios", check(db, "verify").returncode == 0, check(db, "verify").stderr)
    r = check(db, "add-task", "--id", "DUP1", "--title", "dup deps", "--done-when", "test passes", "--budget", "1000", "--depends-on", "T4,T4", "--now", "2480")
    h.check("duplicate --depends-on rejected explicitly (exit 2)", r.returncode == 2 and "duplicate dependency" in r.stderr, f"rc={r.returncode} {r.stderr}")
    r = check(db, "add-task", "--id", "BIG1", "--title", "big budget", "--done-when", "test passes", "--budget", "1000000000001", "--now", "2481")
    h.check("budget above MAX_TOKENS rejected explicitly (exit 2)", r.returncode == 2 and "between 1 and" in r.stderr, f"rc={r.returncode} {r.stderr}")


# ---------------------------------------------------------------- concurrency
def test_concurrent_claim(h: Harness, tmp: str) -> None:
    db = os.path.join(tmp, "race.sqlite")
    check(db, "init", "--now", "3000")
    check(db, "add-task", "--id", "R1", "--title", "race", "--done-when", "one winner", "--budget", "5000", "--now", "3000")
    procs = [
        subprocess.Popen([sys.executable, str(LEDGER), "claim", "--db", db, "--task", "R1", "--agent", a,
                          "--lease", "50", "--now", "3001"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace", env=ENV)
        for a in ("A", "B")
    ]
    outs = [p.communicate(timeout=60) for p in procs]
    codes = sorted(p.returncode for p in procs)
    h.check("two concurrent claims: exactly one wins, one conflict", codes == [0, 3], f"codes={codes} outs={outs}")
    h.check("ledger verifies after race", check(db, "verify").returncode == 0)


# ---------------------------------------------------------------- budgets & gates
def test_budgets_and_gates(h: Harness, tmp: str) -> None:
    db = os.path.join(tmp, "budget.sqlite")
    check(db, "init", "--total-budget", "6000", "--now", "4000")
    check(db, "add-task", "--id", "B1", "--title", "small budget", "--done-when", "test passes", "--budget", "1000", "--now", "4000")
    check(db, "claim", "--task", "B1", "--agent", "A", "--lease", "100", "--now", "4001")
    r = check(db, "record-usage", "--task", "B1", "--agent", "A", "--tokens", "1200", "--now", "4002")
    h.check("over-budget usage rejected without gate (exit 5)", r.returncode == 5, f"rc={r.returncode} {r.stderr}")
    r = check(db, "complete", "--task", "B1", "--agent", "A", "--evidence", "tests pass", "--tokens-used", "1500", "--now", "4003")
    h.check("over-budget completion rejected without gate (exit 5)", r.returncode == 5, f"rc={r.returncode} {r.stderr}")
    r = check(db, "decide", "--gate", "budget_overrun", "--task", "B1", "--by", "lead", "--record", "ADR-1", "--extra-tokens", "200", "--now", "4004")
    h.check("decide budget_overrun with extra tokens succeeds", r.returncode == 0, r.stderr)
    g_small = gate_id(db)
    r = check(db, "complete", "--task", "B1", "--agent", "A", "--evidence", "tests pass", "--tokens-used", "1500", "--gate-ref", str(g_small), "--now", "4005")
    h.check("too-small gate decision rejected (exit 2)", r.returncode == 2 and "do not cover" in r.stderr, f"rc={r.returncode} {r.stderr}")
    h.check("failed gate use is rolled back (decision unused, task still claimed)",
            task_of(db, "B1")["state"] == "claimed" and export_json(db)["gate_decisions"][-1]["used"] == 0)
    r = check(db, "decide", "--gate", "budget_overrun", "--task", "B1", "--by", "lead", "--record", "ADR-2", "--extra-tokens", "600", "--now", "4006")
    g_ok = gate_id(db)
    r = check(db, "complete", "--task", "B1", "--agent", "A", "--evidence", "tests pass", "--tokens-used", "1500", "--gate-ref", str(g_ok), "--now", "4007")
    h.check("over-budget completion allowed with a valid gate ref", r.returncode == 0, r.stderr)
    b1 = task_of(db, "B1")
    h.check("gate adds extra tokens to task budget and records usage",
            b1["state"] == "done" and b1["budget_tokens"] == 1600 and b1["spent_tokens"] == 1500, str(b1))
    h.check("task-scoped gate does not raise the global cap", export_json(db)["meta"]["total_budget_tokens"] == "6000")
    h.check("gate decision marked used by executor",
            export_json(db)["gate_decisions"][-1]["used"] == 1 and export_json(db)["gate_decisions"][-1]["used_by"] == "A")
    r = check(db, "record-usage", "--task", "T9", "--agent", "A", "--tokens", "1", "--gate-ref", str(g_ok), "--now", "4008")
    h.check("unknown task usage rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "log", "--actor", "A", "--action", "note.custom", "--detail", "x", "--now", "4009")
    h.check("custom audit event accepted", r.returncode == 0, r.stderr)
    h.check("verify passes after gate flow", check(db, "verify").returncode == 0, check(db, "verify").stderr)

    # self-approval cannot be used, then another approver works and gate cannot be reused
    check(db, "add-task", "--id", "B2", "--title", "self approval", "--done-when", "test passes", "--budget", "800", "--now", "4010")
    check(db, "claim", "--task", "B2", "--agent", "B", "--lease", "200", "--now", "4011")
    check(db, "decide", "--gate", "budget_overrun", "--task", "B2", "--by", "B", "--record", "SELF", "--extra-tokens", "2000", "--now", "4012")
    g_self = gate_id(db)
    r = check(db, "complete", "--task", "B2", "--agent", "B", "--evidence", "done", "--tokens-used", "900", "--gate-ref", str(g_self), "--now", "4013")
    h.check("approver cannot execute their own gate decision (exit 2)", r.returncode == 2 and "separation of duty" in r.stderr, f"rc={r.returncode} {r.stderr}")
    check(db, "decide", "--gate", "budget_overrun", "--task", "B2", "--by", "lead", "--record", "ADR-3", "--extra-tokens", "500", "--now", "4014")
    g_b2 = gate_id(db)
    r = check(db, "record-usage", "--task", "B2", "--agent", "B", "--tokens", "1000", "--gate-ref", str(g_b2), "--now", "4015")
    h.check("over-budget usage allowed with a valid gate ref", r.returncode == 0, r.stderr)
    r = check(db, "record-usage", "--task", "B2", "--agent", "B", "--tokens", "400", "--gate-ref", str(g_b2), "--now", "4016")
    h.check("reusing a consumed gate decision rejected (exit 2)", r.returncode == 2 and "already used" in r.stderr, f"rc={r.returncode} {r.stderr}")
    r = check(db, "complete", "--task", "B2", "--agent", "B", "--evidence", "done", "--now", "4017")
    h.check("normal completion after gate succeeds", r.returncode == 0, r.stderr)

    # claim recovery after a task exhausted its budget
    check(db, "add-task", "--id", "B3", "--title", "exhausted", "--done-when", "test passes", "--budget", "500", "--now", "4030")
    check(db, "claim", "--task", "B3", "--agent", "A", "--lease", "100", "--now", "4031")
    r = check(db, "record-usage", "--task", "B3", "--agent", "A", "--tokens", "500", "--now", "4032")
    h.check("exact-budget usage accepted", r.returncode == 0, r.stderr)
    check(db, "release", "--task", "B3", "--agent", "A", "--reason", "budget exhausted", "--now", "4033")
    r = check(db, "claim", "--task", "B3", "--agent", "B", "--now", "4034")
    h.check("claiming a budget-exhausted task needs a gate (exit 5)", r.returncode == 5 and "--gate-ref" in r.stderr, f"rc={r.returncode} {r.stderr}")
    check(db, "decide", "--gate", "budget_overrun", "--task", "B3", "--by", "lead", "--record", "ADR-4", "--extra-tokens", "300", "--now", "4035")
    g_b3 = gate_id(db)
    r = check(db, "claim", "--task", "B3", "--agent", "B", "--lease", "100", "--gate-ref", str(g_b3), "--now", "4036")
    h.check("exhausted task claimable again after a gate decision adds budget", r.returncode == 0, r.stderr)
    h.check("gate applied to exhausted task raises budget to 800", task_of(db, "B3")["budget_tokens"] == 800)

    check(db, "add-task", "--id", "B4", "--title", "estimate", "--done-when", "test passes", "--budget", "1000", "--now", "4040")
    check(db, "decide", "--gate", "budget_overrun", "--task", "B4", "--by", "lead", "--record", "ADR-5", "--extra-tokens", "500", "--now", "4041")
    g_b4 = gate_id(db)
    r = check(db, "claim", "--task", "B4", "--agent", "C", "--lease", "100", "--tokens-estimate", "100", "--gate-ref", str(g_b4), "--now", "4042")
    h.check("--gate-ref on a non-overrun claim rejected (exit 2)", r.returncode == 2 and "does not exceed" in r.stderr, f"rc={r.returncode} {r.stderr}")
    h.check("rejected non-overrun gate ref is not consumed", export_json(db)["gate_decisions"][-1]["used"] == 0)
    r = check(db, "claim", "--task", "B4", "--agent", "C", "--lease", "100", "--tokens-estimate", "1200", "--gate-ref", str(g_b4), "--now", "4043")
    h.check("claim with tokens-estimate above remaining needs and accepts a gate ref", r.returncode == 0, r.stderr)
    h.check("estimate gate raises B4 budget to 1500", task_of(db, "B4")["budget_tokens"] == 1500)

    # wrong gate type and wrong task scope
    check(db, "add-task", "--id", "B6", "--title", "wrong gate", "--done-when", "test passes", "--budget", "1000", "--now", "4044")
    check(db, "decide", "--gate", "conflict", "--task", "B6", "--by", "lead", "--record", "ADR-C", "--now", "4045")
    g_conflict = gate_id(db)
    r = check(db, "claim", "--task", "B6", "--agent", "D", "--tokens-estimate", "2000", "--gate-ref", str(g_conflict), "--now", "4046")
    h.check("wrong gate type rejected (exit 2)", r.returncode == 2 and "is for `conflict`" in r.stderr, f"rc={r.returncode} {r.stderr}")
    check(db, "decide", "--gate", "budget_overrun", "--task", "B2", "--by", "lead", "--record", "ADR-B2", "--extra-tokens", "5000", "--now", "4047")
    g_other = gate_id(db)
    r = check(db, "claim", "--task", "B6", "--agent", "D", "--tokens-estimate", "2000", "--gate-ref", str(g_other), "--now", "4048")
    h.check("gate decision scoped to another task rejected (exit 2)", r.returncode == 2 and "covers task" in r.stderr, f"rc={r.returncode} {r.stderr}")
    h.check("unused wrong-type/other-task decisions stay unused", export_json(db)["gate_decisions"][-1]["used"] == 0)

    # ownership, expiry requirements on record-usage
    check(db, "add-task", "--id", "B5", "--title", "owner check", "--done-when", "test passes", "--budget", "1000", "--now", "4050")
    check(db, "claim", "--task", "B5", "--agent", "A", "--lease", "50", "--now", "4051")
    r = check(db, "record-usage", "--task", "B5", "--agent", "B", "--tokens", "100", "--now", "4052")
    h.check("non-owner task usage rejected (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "record-usage", "--task", "B5", "--agent", "A", "--tokens", "100", "--now", "4102")
    h.check("expired owner task usage rejected (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    check(db, "claim", "--task", "B5", "--agent", "B", "--lease", "100", "--now", "4103")
    r = check(db, "record-usage", "--task", "B5", "--agent", "B", "--tokens", "100", "--now", "4104")
    h.check("new owner usage accepted", r.returncode == 0, r.stderr)
    r = check(db, "complete", "--task", "B5", "--agent", "B", "--evidence", "done", "--now", "4105")
    r = check(db, "record-usage", "--task", "B5", "--agent", "B", "--tokens", "1", "--now", "4106")
    h.check("usage on a done task rejected (exit 3)", r.returncode == 3, f"rc={r.returncode} {r.stderr}")
    r = check(db, "decide", "--gate", "budget_overrun", "--task", "B5", "--by", "lead", "--record", "BAD", "--now", "4107")
    h.check("budget gate without extra tokens rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "decide", "--gate", "budget_overrun", "--task", "NOPE", "--by", "lead", "--record", "BAD", "--extra-tokens", "1", "--now", "4108")
    h.check("gate for unknown task rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "complete", "--task", "B4", "--agent", "C", "--evidence", "x", "--tokens-used", "2000", "--gate-ref", "not-a-number", "--now", "4109")
    h.check("malformed gate ref rejected (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = check(db, "claim", "--task", "B6", "--agent", "D", "--lease", "nan", "--now", "4110")
    h.check("NaN lease rejected (exit 2)", r.returncode == 2 and "finite" in r.stderr, f"rc={r.returncode} {r.stderr}")
    r = check(db, "add-memory", "--key", "nan.mem", "--content", "x", "--source", "s", "--by", "A", "--review-after-days", "inf", "--now", "4111")
    h.check("infinite review window rejected (exit 2)", r.returncode == 2 and "finite" in r.stderr, f"rc={r.returncode} {r.stderr}")
    h.check("verify passes after budget suite", check(db, "verify").returncode == 0, check(db, "verify").stderr)

    # global-only overrun with --task must hint a global decision and succeed with one
    udb = os.path.join(tmp, "global-hint.sqlite")
    check(udb, "init", "--total-budget", "1000", "--now", "5300")
    check(udb, "add-task", "--id", "U1", "--title", "global hint", "--done-when", "test passes", "--budget", "500", "--now", "5301")
    check(udb, "record-usage", "--agent", "X", "--tokens", "800", "--now", "5302")
    check(udb, "claim", "--task", "U1", "--agent", "A", "--lease", "100", "--now", "5303")
    r = check(udb, "record-usage", "--task", "U1", "--agent", "A", "--tokens", "300", "--now", "5304")
    h.check("global-only overrun hints a global-scoped decision, not a task decision",
            r.returncode == 5 and "global-scoped decision" in r.stderr and "task-scoped decision" not in r.stderr, f"rc={r.returncode} {r.stderr}")
    check(udb, "decide", "--gate", "budget_overrun", "--by", "lead", "--record", "ADDR-G-ONLY", "--extra-tokens", "500", "--now", "5305")
    g_only = gate_id(udb)
    r = check(udb, "record-usage", "--task", "U1", "--agent", "A", "--tokens", "300", "--gate-ref", str(g_only), "--now", "5306")
    h.check("global decision resolves a global-only overrun on a task usage call",
            r.returncode == 0 and task_of(udb, "U1")["budget_tokens"] == 500
            and export_json(udb)["meta"]["total_budget_tokens"] == "1500", f"rc={r.returncode} {r.stderr}")
    h.check("global-hint ledger verifies", check(udb, "verify").returncode == 0, check(udb, "verify").stderr)

    # simultaneous task + global overrun needs two decisions combined via --gate-ref a,b
    ddb = os.path.join(tmp, "dual.sqlite")
    check(ddb, "init", "--total-budget", "1500", "--now", "5200")
    check(ddb, "record-usage", "--agent", "X", "--tokens", "1400", "--now", "5201")
    check(ddb, "add-task", "--id", "D1", "--title", "dual overrun", "--done-when", "test passes", "--budget", "500", "--now", "5202")
    check(ddb, "claim", "--task", "D1", "--agent", "A", "--lease", "200", "--now", "5203")
    check(ddb, "decide", "--gate", "budget_overrun", "--task", "D1", "--by", "lead", "--record", "TASK", "--extra-tokens", "200", "--now", "5204")
    g_task = gate_id(ddb)
    check(ddb, "decide", "--gate", "budget_overrun", "--by", "lead", "--record", "GLOBAL", "--extra-tokens", "1000", "--now", "5205")
    g_glob = gate_id(ddb)
    r = check(ddb, "record-usage", "--task", "D1", "--agent", "A", "--tokens", "600", "--gate-ref", str(g_task), "--now", "5206")
    h.check("single task-scoped gate cannot cover a simultaneous global overrun (exit 2 + rollback)",
            r.returncode == 2 and task_of(ddb, "D1")["budget_tokens"] == 500
            and all(g["used"] == 0 for g in export_json(ddb)["gate_decisions"]), f"rc={r.returncode} {r.stderr}")
    r = check(ddb, "record-usage", "--task", "D1", "--agent", "A", "--tokens", "600", "--gate-ref", f"{g_task},{g_glob}", "--now", "5207")
    h.check("combined task+global gate refs cover dual overrun in one transaction",
            r.returncode == 0 and task_of(ddb, "D1")["budget_tokens"] == 700
            and export_json(ddb)["meta"]["total_budget_tokens"] == "2500"
            and all(g["used"] == 1 for g in export_json(ddb)["gate_decisions"]), f"rc={r.returncode} {r.stderr}")
    h.check("dual-overrun ledger verifies after combined gate refs", check(ddb, "verify").returncode == 0, check(ddb, "verify").stderr)
    # a global-scoped decision with cap=0 has no effect and must not be consumed
    ncap = os.path.join(tmp, "nocap.sqlite")
    check(ncap, "init", "--now", "5240")
    check(ncap, "add-task", "--id", "N1", "--title", "no cap global gate", "--done-when", "test passes", "--budget", "100", "--now", "5240")
    check(ncap, "claim", "--task", "N1", "--agent", "A", "--lease", "100", "--now", "5241")
    check(ncap, "decide", "--gate", "budget_overrun", "--task", "N1", "--by", "lead", "--record", "T-N1", "--extra-tokens", "500", "--now", "5242")
    g_nt = gate_id(ncap)
    check(ncap, "decide", "--gate", "budget_overrun", "--by", "lead", "--record", "G-NONE", "--extra-tokens", "500", "--now", "5243")
    g_ng = gate_id(ncap)
    r = check(ncap, "record-usage", "--task", "N1", "--agent", "A", "--tokens", "200", "--gate-ref", f"{g_nt},{g_ng}", "--now", "5244")
    h.check("global decision with cap=0 is rejected instead of silently consumed (exit 2 + rollback)",
            r.returncode == 2 and "global cap is disabled" in r.stderr and task_of(ncap, "N1")["budget_tokens"] == 100
            and all(g["used"] == 0 for g in export_json(ncap)["gate_decisions"][-2:]), f"rc={r.returncode} {r.stderr}")
    # CLI lease / review limits must match policy limits
    r = check(db, "claim", "--task", "B5", "--agent", "A", "--lease", "315360001", "--now", "4120")
    h.check("CLI lease above policy maximum rejected (exit 2)", r.returncode == 2 and "315360000" in r.stderr, f"rc={r.returncode} {r.stderr}")
    r = check(db, "add-memory", "--key", "too.long.review", "--content", "x", "--source", "s", "--by", "A", "--review-after-days", "36501", "--now", "4121")
    h.check("CLI review window above policy maximum rejected (exit 2)", r.returncode == 2 and "36500" in r.stderr, f"rc={r.returncode} {r.stderr}")
    r = check(db, "heartbeat", "--task", "N1", "--agent", "A", "--lease", "inf", "--now", "4122")
    h.check("heartbeat with infinite lease rejected (exit 2)", r.returncode == 2 and "finite" in r.stderr, f"rc={r.returncode} {r.stderr}")

    # global budget gate
    gdb = os.path.join(tmp, "global.sqlite")
    check(gdb, "init", "--total-budget", "1500", "--now", "5000")
    r = check(gdb, "record-usage", "--agent", "A", "--tokens", "1000", "--now", "5001")
    h.check("global usage within cap accepted", r.returncode == 0, r.stderr)
    r = check(gdb, "record-usage", "--agent", "A", "--tokens", "600", "--now", "5002")
    h.check("global budget overrun rejected (exit 5)", r.returncode == 5, f"rc={r.returncode} {r.stderr}")
    check(gdb, "decide", "--gate", "budget_overrun", "--by", "lead", "--record", "ADR-G", "--extra-tokens", "200", "--now", "5003")
    g_global = gate_id(gdb)
    r = check(gdb, "record-usage", "--agent", "A", "--tokens", "600", "--gate-ref", str(g_global), "--now", "5004")
    h.check("global overrun accepted with a valid gate ref", r.returncode == 0, r.stderr)
    h.check("global gate raises total budget to 1700", export_json(gdb)["meta"]["total_budget_tokens"] == "1700")
    h.check("verify passes for global gate ledger", check(gdb, "verify").returncode == 0, check(gdb, "verify").stderr)
    check(gdb, "add-task", "--id", "G1", "--title", "global-scope gate", "--done-when", "test passes", "--budget", "100", "--now", "5010")
    check(gdb, "claim", "--task", "G1", "--agent", "A", "--lease", "100", "--now", "5011")
    check(gdb, "decide", "--gate", "budget_overrun", "--by", "lead", "--record", "ADR-H", "--extra-tokens", "600", "--now", "5012")
    g_h = gate_id(gdb)
    r = check(gdb, "complete", "--task", "G1", "--agent", "A", "--evidence", "ok", "--tokens-used", "600", "--gate-ref", str(g_h), "--now", "5013")
    h.check("global-scope gate raises global cap only, not a task's own cap (exit 2 + rollback)",
            r.returncode == 2 and task_of(gdb, "G1")["budget_tokens"] == 100
            and export_json(gdb)["gate_decisions"][-1]["used"] == 0, f"rc={r.returncode} {r.stderr}")


# ---------------------------------------------------------------- memory lifecycle
def test_memory(h: Harness, tmp: str) -> None:
    db = os.path.join(tmp, "memory.sqlite")
    check(db, "init", "--now", "6000")
    r = check(db, "add-memory", "--key", "api.rule", "--content", "Errors use problem+json", "--source", "docs/adr-001.md",
              "--by", "A", "--review-after-days", "10", "--now", "6001")
    h.check("add-memory creates a proposal", r.returncode == 0, r.stderr)
    r = check(db, "add-memory", "--key", "api.rule", "--content", "duplicate", "--source", "x", "--by", "B", "--now", "6002")
    h.check("duplicate memory key rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "add-memory", "--key", "no.source", "--content", "x", "--source", "  ", "--by", "A", "--now", "6003")
    h.check("memory without source rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "verify-memory", "--key", "api.rule", "--by", "A", "--now", "6004")
    h.check("author cannot verify own memory (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = check(db, "verify-memory", "--key", "api.rule", "--by", "B", "--review-after-days", "10", "--now", "6005")
    h.check("another agent can verify memory", r.returncode == 0, r.stderr)
    rows = json.loads(check(db, "list-memory", "--status", "verified", "--json", "--now", "6006").stdout)
    h.check("verified memory records verifier and review_after",
            len(rows) == 1 and rows[0]["verified_by"] == "B" and rows[0]["review_after"] == 6005 + 10 * 86400
            and rows[0]["effective_status"] == "verified", str(rows))
    r = check(db, "verify-memory", "--key", "api.rule", "--by", "C", "--now", "6007")
    h.check("re-verifying an unexpired memory rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    after = 6005 + 11 * 86400
    rows = json.loads(check(db, "list-memory", "--status", "verified", "--json", "--now", str(after)).stdout)
    h.check("expired verified memory is excluded from verified list", rows == [], str(rows))
    rows = json.loads(check(db, "list-memory", "--status", "needs_review", "--json", "--now", str(after)).stdout)
    h.check("expired memory appears as needs_review", len(rows) == 1 and rows[0]["effective_status"] == "needs_review", str(rows))
    r = check(db, "verify-memory", "--key", "api.rule", "--by", "B", "--review-after-days", "10", "--now", str(after))
    h.check("expired memory can be renewed by a non-author", r.returncode == 0, r.stderr)
    rows = json.loads(check(db, "list-memory", "--status", "verified", "--json", "--now", str(after + 1)).stdout)
    h.check("renewed memory returns to verified with new review_after",
            len(rows) == 1 and rows[0]["review_after"] == after + 10 * 86400, str(rows))
    r = check(db, "deprecate-memory", "--key", "api.rule", "--by", "lead", "--reason", "superseded", "--now", str(after + 2))
    h.check("memory can be deprecated", r.returncode == 0, r.stderr)
    rows = json.loads(check(db, "list-memory", "--status", "deprecated", "--json", "--now", str(after + 3)).stdout)
    h.check("deprecated state visible", len(rows) == 1 and rows[0]["effective_status"] == "deprecated", str(rows))
    r = check(db, "verify-memory", "--key", "api.rule", "--by", "B", "--now", str(after + 4))
    h.check("deprecated memory cannot be renewed (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    check(db, "add-memory", "--key", "second.rule", "--content", "x", "--source", "docs/x.md", "--by", "A", "--now", "7000")
    r = check(db, "verify-memory", "--key", "second.rule", "--by", "A", "--now", "7001")
    h.check("self-verification rejected on a second memory too", r.returncode == 2, f"rc={r.returncode}")
    h.check("verify passes after memory lifecycle", check(db, "verify").returncode == 0, check(db, "verify").stderr)

    edb = os.path.join(tmp, "memory-export.sqlite")
    check(edb, "init", "--now", "9000")
    check(edb, "add-memory", "--key", "export.rule", "--content", "x", "--source", "docs/x.md", "--by", "A", "--review-after-days", "10", "--now", "9001")
    check(edb, "verify-memory", "--key", "export.rule", "--by", "B", "--review-after-days", "10", "--now", "9002")
    later = "9002+11*86400"
    later_v = str(9002 + 11 * 86400)
    r = check(edb, "export", "--format", "json", "--now", later_v)
    ej = json.loads(r.stdout)
    h.check("export JSON carries exported_at and memory effective_status=needs_review after expiry",
            r.returncode == 0 and ej.get("exported_at") == float(later_v) and ej["memories"][0]["effective_status"] == "needs_review", r.stdout[:300])
    r = check(edb, "export", "--format", "md", "--now", later_v)
    h.check("markdown export shows effective needs_review instead of raw verified",
            r.returncode == 0 and "| export.rule | needs_review | verified |" in r.stdout, r.stdout[:400])


# ---------------------------------------------------------------- tamper, errors, export
def test_tamper_errors_export(h: Harness, tmp: str) -> None:
    def setup(name: str):
        db = os.path.join(tmp, name)
        check(db, "init", "--now", "8000")
        check(db, "add-task", "--id", "T1", "--title", "task", "--done-when", "check passes", "--budget", "5000", "--now", "8000")
        check(db, "claim", "--task", "T1", "--agent", "A", "--lease", "500", "--now", "8001")
        return db

    db = setup("tamper-event.sqlite")
    h.check("clean ledger verifies", check(db, "verify").returncode == 0)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE events SET detail='tampered' WHERE seq=2")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("tampered event detail detected (exit 4)", r.returncode == 4 and "hash mismatch" in r.stderr, r.stderr)

    db = setup("tamper-state.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE tasks SET state='done', evidence='ok' WHERE id='T1'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("direct done-state tamper without completion event detected (exit 4)",
            r.returncode == 4 and "done without a task.completed event" in r.stderr, r.stderr)

    db = setup("tamper-spent.sqlite")
    check(db, "record-usage", "--task", "T1", "--agent", "A", "--tokens", "100", "--now", "8002")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE tasks SET spent_tokens=999 WHERE id='T1'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("spent_tokens mismatch against usage detected (exit 4)",
            r.returncode == 4 and "!= usage sum" in r.stderr, r.stderr)

    db = setup("tamper-usage-event.sqlite")
    check(db, "record-usage", "--task", "T1", "--agent", "A", "--tokens", "100", "--now", "8002")
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM usage")
    conn.execute("UPDATE tasks SET spent_tokens=0 WHERE id='T1'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("deleted usage rows plus edited spent detected via event-derived usage (exit 4)",
            r.returncode == 4 and "event-derived" in r.stderr, r.stderr)

    db = setup("tamper-gate.sqlite")
    check(db, "decide", "--gate", "budget_overrun", "--task", "T1", "--by", "lead", "--record", "ADR-X", "--extra-tokens", "100", "--now", "8020")
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM gate_decisions")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("deleted gate_decisions row detected via reverse event check (exit 4)",
            r.returncode == 4 and "missing gate_decisions row" in r.stderr, r.stderr)

    db = setup("tamper-budget.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE tasks SET budget_tokens=99999 WHERE id='T1'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("direct task budget edit detected via event-derived budget (exit 4)",
            r.returncode == 4 and "event-derived budget" in r.stderr, r.stderr)

    db = setup("tamper-meta.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE meta SET value='999999' WHERE key='total_budget_tokens'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("direct global budget edit detected via event-derived budget (exit 4)",
            r.returncode == 4 and "event-derived budget" in r.stderr, r.stderr)

    db = setup("tamper-gate-used.sqlite")
    check(db, "decide", "--gate", "budget_overrun", "--task", "T1", "--by", "lead", "--record", "ADR-U", "--extra-tokens", "1000", "--now", "8030")
    g_u = gate_id(db)
    r = check(db, "complete", "--task", "T1", "--agent", "A", "--evidence", "ok", "--tokens-used", "6000", "--gate-ref", str(g_u), "--now", "8031")
    h.check("gate with 1000 extra tokens allows 6000 token completion on 5000 budget", r.returncode == 0, r.stderr)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE gate_decisions SET used=0 WHERE id=?", (g_u,))
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("gate used flag reset detected via applied event count (exit 4)",
            r.returncode == 4 and "gate.applied events" in r.stderr, r.stderr)

    db = os.path.join(tmp, "tamper-memory-review.sqlite")
    check(db, "init", "--now", "8100")
    check(db, "add-memory", "--key", "m.nullreview", "--content", "x", "--source", "s", "--by", "A", "--now", "8101")
    check(db, "verify-memory", "--key", "m.nullreview", "--by", "B", "--now", "8102")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE memories SET review_after=NULL WHERE key='m.nullreview'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("verified memory without review_after detected (exit 4)",
            r.returncode == 4 and "review_after" in r.stderr, r.stderr)

    db = setup("tamper-detail-type.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE events SET detail='{\"title\":\"x\",\"budget_tokens\":\"bad\",\"done_when\":\"y\",\"depends_on\":[]}' WHERE action='task.added'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("tampered non-numeric event detail reports INTEGRITY FAILED (exit 4) without traceback",
            r.returncode == 4 and "INTEGRITY FAILED" in r.stderr and "hash mismatch" in r.stderr and "Traceback" not in r.stderr, r.stderr)

    db = setup("tamper-lease-null.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE tasks SET lease_until=NULL WHERE id='T1'")
    conn.commit()
    conn.close()
    r = check(db, "claim", "--task", "T1", "--agent", "B", "--now", "8040")
    h.check("claim on corrupted claimed task (lease NULL) exits 3 without traceback",
            r.returncode == 3 and "Traceback" not in r.stderr, f"rc={r.returncode} {r.stderr}")
    r = check(db, "verify")
    h.check("corrupted claimed task without lease detected (exit 4)", r.returncode == 4, r.stderr)

    fdb = os.path.join(tmp, "future.sqlite")
    check(fdb, "init", "--now", "9999999999")
    check(fdb, "add-task", "--id", "F1", "--title", "future", "--done-when", "test passes", "--budget", "1000", "--now", "9999999999")
    r = check(fdb, "verify", env=ENV_NO_CLOCK)
    h.check("production-mode verify rejects future timestamps (exit 4)",
            r.returncode == 4 and "in the future" in r.stderr, f"rc={r.returncode} {r.stderr}")

    db = setup("tamper-meta-text.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE meta SET value='abc' WHERE key='total_budget_tokens'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("non-numeric meta total budget reports INTEGRITY FAILED (exit 4), not exit 2",
            r.returncode == 4 and "INTEGRITY FAILED" in r.stderr and "Traceback" not in r.stderr, f"rc={r.returncode} {r.stderr}")

    db = setup("tamper-dep-orphan.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO task_deps(task_id, depends_on) VALUES('T1','GHOST')")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("orphan dependency edge detected by verify (exit 4)",
            r.returncode == 4 and "depends on unknown task GHOST" in r.stderr, f"rc={r.returncode} {r.stderr}")

    sdb = os.path.join(tmp, "tamper-dep-unfinished.sqlite")
    check(sdb, "init", "--now", "8060")
    check(sdb, "add-task", "--id", "S1", "--title", "dep", "--done-when", "check passes", "--budget", "5000", "--now", "8060")
    check(sdb, "add-task", "--id", "S2", "--title", "parent", "--done-when", "check passes", "--budget", "5000", "--depends-on", "S1", "--now", "8061")
    check(sdb, "claim", "--task", "S1", "--agent", "A", "--lease", "100", "--now", "8062")
    check(sdb, "complete", "--task", "S1", "--agent", "A", "--evidence", "ok", "--now", "8063")
    check(sdb, "claim", "--task", "S2", "--agent", "B", "--lease", "100", "--now", "8064")
    check(sdb, "complete", "--task", "S2", "--agent", "B", "--evidence", "ok", "--now", "8065")
    conn = sqlite3.connect(sdb)
    conn.execute("UPDATE tasks SET state='open', owner=NULL, lease_until=NULL WHERE id='S1'")
    conn.commit()
    conn.close()
    r = check(sdb, "verify")
    h.check("done task with unfinished dependency detected by verify (exit 4)",
            r.returncode == 4 and "depends on unfinished task" in r.stderr, f"rc={r.returncode} {r.stderr}")


    gdb2 = os.path.join(tmp, "tamper-gate-cross.sqlite")
    check(gdb2, "init", "--total-budget", "1000", "--now", "8090")
    check(gdb2, "add-task", "--id", "G1", "--title", "gate cross", "--done-when", "test passes", "--budget", "100", "--now", "8091")
    check(gdb2, "claim", "--task", "G1", "--agent", "A", "--lease", "100", "--now", "8092")
    check(gdb2, "decide", "--gate", "budget_overrun", "--task", "G1", "--by", "lead", "--record", "ADR-XC", "--extra-tokens", "500", "--now", "8093")
    g_xc = gate_id(gdb2)
    check(gdb2, "record-usage", "--task", "G1", "--agent", "A", "--tokens", "200", "--gate-ref", str(g_xc), "--now", "8094")
    h.check("gate cross-check baseline verifies", check(gdb2, "verify").returncode == 0, check(gdb2, "verify").stderr)
    conn = sqlite3.connect(gdb2)
    conn.execute("UPDATE gate_decisions SET used_by='someone' WHERE id=?", (g_xc,))
    conn.commit()
    conn.close()
    r = check(gdb2, "verify")
    h.check("gate_decisions.used_by mismatch vs gate.applied actor detected (exit 4)",
            r.returncode == 4 and "gate.applied actor" in r.stderr, f"rc={r.returncode} {r.stderr}")
    conn = sqlite3.connect(gdb2)
    conn.execute("UPDATE gate_decisions SET used_by='A', task_id='GHOST' WHERE id=?", (g_xc,))
    conn.commit()
    conn.close()
    r = check(gdb2, "verify")
    h.check("gate_decisions.task_id outside global/known tasks detected (exit 4)",
            r.returncode == 4 and "neither global nor a known task" in r.stderr, f"rc={r.returncode} {r.stderr}")


    gc = os.path.join(tmp, "tamper-gate-content.sqlite")
    check(gc, "init", "--total-budget", "1000", "--now", "8110")
    check(gc, "add-task", "--id", "C1", "--title", "gate content", "--done-when", "test passes", "--budget", "100", "--now", "8111")
    check(gc, "decide", "--gate", "budget_overrun", "--task", "C1", "--by", "lead", "--record", "ADR-CC", "--extra-tokens", "100", "--now", "8112")
    g_cc = gate_id(gc)
    conn = sqlite3.connect(gc)
    conn.execute("UPDATE gate_decisions SET extra_tokens=100000 WHERE id=?", (g_cc,))
    conn.commit()
    conn.close()
    r = check(gc, "verify")
    h.check("gate_decisions extra_tokens mismatch vs gate.decided detected (exit 4)",
            r.returncode == 4 and "gate.decided extra_tokens" in r.stderr, f"rc={r.returncode} {r.stderr}")
    conn = sqlite3.connect(gc)
    conn.execute("UPDATE gate_decisions SET extra_tokens=100, record='CHANGED' WHERE id=?", (g_cc,))
    conn.commit()
    conn.close()
    r = check(gc, "verify")
    h.check("gate_decisions record mismatch vs gate.decided detected (exit 4)",
            r.returncode == 4 and "gate.decided record" in r.stderr, f"rc={r.returncode} {r.stderr}")

    db = setup("tamper-tail.sqlite")
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM events WHERE seq=(SELECT MAX(seq) FROM events)")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("deleted tail event detected (exit 4)", r.returncode == 4 and "event_count" in r.stderr, r.stderr)

    db = os.path.join(tmp, "tamper-memory.sqlite")
    check(db, "init", "--now", "8100")
    check(db, "add-memory", "--key", "m.rule", "--content", "x", "--source", "s", "--by", "A", "--now", "8101")
    check(db, "verify-memory", "--key", "m.rule", "--by", "B", "--now", "8102")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE memories SET verified_by='A' WHERE key='m.rule'")
    conn.commit()
    conn.close()
    r = check(db, "verify")
    h.check("self-verified memory tamper detected (exit 4)", r.returncode == 4 and "self-verified" in r.stderr, r.stderr)

    db = setup("errors.sqlite")
    r = check(db, "claim", "--task", "NOPE", "--agent", "A")
    h.check("unknown task rejected (exit 2)", r.returncode == 2, f"rc={r.returncode}")
    r = check(db, "log", "--actor", "A", "--action", "task.completed", "--object-id", "T1", "--detail", "fake", "--now", "8010")
    h.check("reserved audit action rejected on log (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    r = check(db, "log", "--actor", "A", "--action", "note.handoff", "--detail", "ok", "--now", "8011")
    h.check("non-reserved custom event accepted", r.returncode == 0, r.stderr)
    check(db, "add-task", "--id", "X1", "--title", "a|b", "--done-when", "line1\nline2|pipe", "--budget", "100", "--now", "8012")
    r = check(db, "export", "--format", "md", "--now", "8013")
    h.check("markdown export escapes pipe and newline in cells",
            r.returncode == 0 and "line1<br>line2\\|pipe" in r.stdout and "a\\|b" in r.stdout, r.stdout[:400])
    check(db, "log", "--actor", "A", "--action", "note.escape", "--detail", "ev1\nev2|pipe", "--now", "8014")
    check(db, "log", "--actor", "bad|actor\nline", "--action", "note.inject", "--object-id", "obj|id", "--detail", "d", "--now", "8014")
    out_md = os.path.join(tmp, "export.md")
    r = check(db, "export", "--format", "md", "--out", out_md, "--now", "8015")
    h.check("export --out writes a markdown file with escaped event detail",
            r.returncode == 0 and os.path.exists(out_md)
            and "# Coordination ledger export" in Path(out_md).read_text(encoding="utf-8")
            and "ev1<br>ev2\\|pipe" in Path(out_md).read_text(encoding="utf-8")
            and "bad\|actor<br>line" in Path(out_md).read_text(encoding="utf-8")
            and "obj\|id" in Path(out_md).read_text(encoding="utf-8"), r.stderr)
    r = check(db, "export", "--format", "md", "--out", db, "--now", "8016")
    h.check("export refuses to overwrite the ledger database (exit 2)", r.returncode == 2 and "refusing" in r.stderr, f"rc={r.returncode} {r.stderr}")
    h.check("ledger remains intact after refused export overwrite", check(db, "verify").returncode == 0)
    check(db, "add-task", "--id", "HTML1", "--title", "<img src=x>", "--done-when", "check passes", "--budget", "100", "--now", "8017")
    r = check(db, "export", "--format", "md", "--now", "8018")
    h.check("markdown export strips raw HTML from free-text fields",
            r.returncode == 0 and "&lt;img src=x&gt;" in r.stdout and "<img src=x>" not in r.stdout, r.stdout[:200])
    alias_db = os.path.join(tmp, "report.md.tmp")
    check(alias_db, "init", "--now", "8070")
    check(alias_db, "add-task", "--id", "A1", "--title", "alias", "--done-when", "test passes", "--budget", "1000", "--now", "8071")
    alias_out = os.path.join(tmp, "report.md")
    r = check(alias_db, "export", "--format", "md", "--out", alias_out, "--now", "8072")
    h.check("export temp file never aliases the database (db named out+'.tmp')",
            r.returncode == 0 and os.path.exists(alias_out) and check(alias_db, "verify").returncode == 0, f"rc={r.returncode} {r.stderr}")
    never = os.path.join(tmp, "never.sqlite")
    r = check(never, "verify")
    h.check("verify on missing database fails cleanly (exit 2)", r.returncode == 2, f"rc={r.returncode} {r.stderr}")
    h.check("missing database is not silently created", not os.path.exists(never))
    r = check(db, "verify")
    h.check("ledger verifies after custom events and escaped export task", r.returncode == 0, r.stderr)


# ---------------------------------------------------------------- design checker
def test_design_checker(h: Harness, tmp: str) -> None:
    bad_policy = os.path.join(tmp, "bad-policy.json")
    Path(bad_policy).write_text("{not json", encoding="utf-8")
    bad_policy_db = os.path.join(tmp, "bad-policy.sqlite")
    r = check(bad_policy_db, "init", "--policy", bad_policy, "--now", "1000")
    h.check("malformed policy JSON rejected (exit 2) without creating db",
            r.returncode == 2 and not os.path.exists(bad_policy_db), f"rc={r.returncode} {r.stderr}")

    r = check_design(h, GOOD)
    h.check("good design passes (exit 0)", r.returncode == 0 and "PASS" in r.stdout, r.stdout + r.stderr)
    r = check_design(h, GOOD, "--json")
    rep = json.loads(r.stdout)
    h.check("good design has only the hybrid warning", r.returncode == 0 and rep["errors"] == [] and len(rep["warnings"]) == 1, r.stdout)
    r = check_design(h, BAD_CHAT, "--json")
    rep = json.loads(r.stdout)
    codes = {e["code"] for e in rep["errors"]}
    h.check("group-chat design fails", r.returncode == 1 and not rep["ok"], f"rc={r.returncode}")
    h.check("group-chat design flags chat medium, missing verification and gates",
            {"chat_medium", "missing_gate", "missing_verification", "vague_done_when", "audit_log_hash_chain"} <= codes,
            str(sorted(codes)))
    r = check_design(h, BAD_EVIDENCE, "--json")
    rep = json.loads(r.stdout)
    codes = {e["code"] for e in rep["errors"]}
    h.check("bad-no-evidence fails for verification and contract reasons",
            r.returncode == 1 and {"missing_verification", "vague_done_when", "audit_log_hash_chain",
                                   "budget_sum_exceeds_total", "missing_gate"} <= codes, str(sorted(codes)))
    h.check("bad-no-evidence does not fail for unrelated reasons only (has verification errors)",
            any(e["path"].endswith(".verification") for e in rep["errors"]))

    def expect_error(name: str, mutate, code: str) -> None:
        p = write_design(tmp, name + ".json", mutate)
        rr = check_design(h, p, "--json")
        rr_rep = json.loads(rr.stdout)
        c = {e["code"] for e in rr_rep["errors"]}
        h.check(f"design checker catches {code} ({name})", rr.returncode == 1 and code in c, f"rc={rr.returncode} codes={sorted(c)}")

    expect_error("mem-chat", lambda d: d["surfaces"]["memory"].update({"kind": "wechat"}), "chat_medium")
    expect_error("mem-wechat-cn", lambda d: d["surfaces"]["memory"].update({"kind": "微信"}), "chat_medium")
    expect_error("ledger-group-cn", lambda d: d["surfaces"]["ledger"].update({"kind": "群聊"}), "chat_medium")
    expect_error("audit-feishu-cn", lambda d: d["surfaces"]["audit_log"].update({"kind": "飞书"}), "chat_medium")
    expect_error("memory-dingtalk-cn", lambda d: d["surfaces"]["memory"].update({"kind": "钉钉"}), "chat_medium")
    expect_error("message-board-kind", lambda d: d["surfaces"]["memory"].update({"kind": "message_board"}), "chat_medium")
    expect_error("cn-chat-key", lambda d: d["surfaces"]["ledger"].update({"群聊": "产品群"}), "chat_field")
    expect_error("audit-plain", lambda d: d["surfaces"]["audit_log"].update({"fields": ["seq", "actor"]}), "audit_log_hash_chain")
    expect_error("audit-not-append", lambda d: d["surfaces"]["audit_log"].update({"append_only": False}), "audit_log_hash_chain")
    expect_error("task-id-space", lambda d: d["tasks"][0].update({"id": "T 1"}), "task_id_format")
    expect_error("no-verification", lambda d: d["tasks"][0].pop("verification"), "missing_verification")
    expect_error("self-reviewer", lambda d: d["tasks"][0]["verification"].update({"reviewer": "owner"}), "verification_reviewer")
    expect_error("vague-done", lambda d: d["tasks"][0].update({"done_when": "文档写完"}), "vague_done_when")
    expect_error("memory-rule", lambda d: d["memory_rule"].update({"verified_by": "author"}), "memory_verification")
    expect_error("missing-ledger-fields", lambda d: d["surfaces"]["ledger"].update({"fields": ["id", "state"]}), "ledger_fields")
    p = write_design(tmp, "channel-path.json", lambda d: d["surfaces"]["ledger"].update({"path": ".coord/channel/events.log"}))
    rr = check_design(h, p, "--json")
    h.check("a path containing 'channel' is not mistaken for a chat medium", rr.returncode == 0, rr.stdout)
    p = write_design(tmp, "redis-kind.json", lambda d: d["surfaces"]["memory"].update({"kind": "redis_channel"}))
    rr = check_design(h, p, "--json")
    h.check("a typed redis_channel medium is not mistaken for group chat", rr.returncode == 0, rr.stdout)
    p = write_design(tmp, "message-queue-field.json", lambda d: d["surfaces"]["ledger"].update({"message_queue": "typed queue"}))
    rr = check_design(h, p, "--json")
    h.check("a message_queue field is not mistaken for a chat field", rr.returncode == 0, rr.stdout)
    p = write_design(tmp, "dup-dependency.json", lambda d: d["tasks"][1].update({"depends_on": ["T1", "T1"]}))
    rr = check_design(h, p, "--json")
    c = {e["code"] for e in json.loads(rr.stdout)["errors"]}
    h.check("duplicate dependency rejected by design checker", rr.returncode == 1 and "duplicate_dependency" in c, str(sorted(c)))

    def make_cycle(d):
        d["tasks"][0]["depends_on"] = ["T4"]
        return d
    p = write_design(tmp, "cycle.json", make_cycle)
    rr = check_design(h, p, "--json")
    c = {e["code"] for e in json.loads(rr.stdout)["errors"]}
    h.check("dependency cycle rejected", rr.returncode == 1 and "dependency_cycle" in c, str(sorted(c)))
    p = write_design(tmp, "missing-gate.json", lambda d: d.update({"escalation": [g for g in d["escalation"] if g["trigger"] != "conflict"]}))
    rr = check_design(h, p, "--json")
    c = {e["code"] for e in json.loads(rr.stdout)["errors"]}
    h.check("missing conflict gate rejected", rr.returncode == 1 and "missing_gate" in c, str(sorted(c)))

    root_arr = os.path.join(tmp, "root-array.json")
    Path(root_arr).write_text("[1,2,3]", encoding="utf-8")
    r = check_design(h, root_arr)
    h.check("JSON array root exits 2", r.returncode == 2 and "object" in r.stderr, f"rc={r.returncode} {r.stderr}")
    bad_json = os.path.join(tmp, "bad.json")
    Path(bad_json).write_text("{not json", encoding="utf-8")
    r = check_design(h, bad_json)
    h.check("malformed JSON exits 2", r.returncode == 2, r.stderr)
    r = check_design(h, os.path.join(tmp, "no-such-design.json"))
    h.check("missing design file exits 2", r.returncode == 2, r.stderr)
    p = Path(tmp) / "inf-review.json"
    d = json.loads(GOOD.read_text(encoding="utf-8"))
    d["memory_rule"]["review_after_days"] = float("inf")
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    rr = check_design(h, p, "--json")
    c = {e["code"] for e in json.loads(rr.stdout)["errors"]}
    h.check("non-finite memory review window rejected", rr.returncode == 1 and "memory_review_window" in c, str(sorted(c)))
    huge_path = Path(tmp) / "huge-int.json"
    d = json.loads(GOOD.read_text(encoding="utf-8"))
    d["budget_total_tokens"] = 10**400
    d["tasks"][0]["budget_tokens"] = 10**400
    d["memory_rule"]["review_after_days"] = 10**400
    huge_path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    rr = check_design(h, huge_path, "--json")
    c = {e["code"] for e in json.loads(rr.stdout)["errors"]}
    h.check("huge integers in design produce structured errors instead of crashing",
            rr.returncode == 1 and {"total_budget", "task_budget", "memory_review_window"} <= c, f"rc={rr.returncode} {rr.stderr} {sorted(c)}")
    r = check_design(h, GOOD, "--strict")
    h.check("--strict turns the hybrid warning into failure", r.returncode == 1, f"rc={r.returncode}")


def main() -> int:
    h = Harness()
    tmp = tempfile.mkdtemp(prefix="stigmergy-selftest-")
    try:
        test_init_policy_errors(h, tmp)
        test_happy_path(h, tmp)
        test_lease_release_cancel(h, tmp)
        test_concurrent_claim(h, tmp)
        test_budgets_and_gates(h, tmp)
        test_memory(h, tmp)
        test_tamper_errors_export(h, tmp)
        test_design_checker(h, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    total = h.passed + len(h.failed)
    if h.failed:
        print(f"\nFAILED {len(h.failed)}/{total}: " + ", ".join(h.failed))
        return 1
    print(f"\nALL PASS {h.passed}/{total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
