#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local stigmergy ledger: tasks, shared memory, gate decisions and a hash-chained audit log.

Pure standard library (sqlite3). Every mutating command is a single SQLite
transaction, so two processes claiming the same task cannot both win.

Exit codes (referenced by SKILL.md):
  0  success
  2  validation error (bad input, unknown object, forbidden action, invalid gate ref)
  3  coordination conflict (already leased, not owner, dependency open, expired lease)
  4  integrity failure (`verify`)
  5  gate required (budget would be exceeded and no valid --gate-ref was supplied)

Security boundary: agent names, approvers and actors are self-reported strings.
The separation-of-duty checks (author != verifier, approver != executor) are
fool-proofing against accidental self-approval, not authentication.

Test hook: `--now` is accepted only when the environment variable
LEDGER_TEST_CLOCK=1 is set. It exists for the deterministic self-test and
walkthrough scripts; production callers must omit it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from typing import Any, Iterable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
STATES = ("open", "claimed", "in_progress", "blocked", "done", "cancelled")
MEM_STATES = ("proposed", "verified", "deprecated")
EFFECTIVE_MEM_STATES = ("proposed", "verified", "deprecated", "needs_review")
GATE_TYPES = ("ambiguous_goal", "tradeoff", "budget_overrun", "conflict",
              "final_acceptance", "permission", "external_write")
RESERVED_ACTION_PREFIXES = ("task.", "gate.", "memory.", "ledger.", "usage.")
DEFAULT_TASK_BUDGET = 10000
DEFAULT_LEASE = 300
DEFAULT_REVIEW_DAYS = 30
MAX_LEASE_SECONDS = 315360000
MAX_REVIEW_DAYS = 36500
MAX_TOKENS = 10**12
SCHEMA_VERSION = "2"
GENESIS_HASH = "GENESIS"


class Exit(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def die(code: int, message: str) -> None:
    raise Exit(code, message)


def test_clock() -> bool:
    return os.environ.get("LEDGER_TEST_CLOCK") == "1"


def connect(db_path: str, create: bool = False) -> sqlite3.Connection:
    if not create and not os.path.isfile(db_path):
        die(2, f"database does not exist: {db_path} (run `init` first)")
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def begin(conn: sqlite3.Connection) -> None:
    conn.execute("BEGIN IMMEDIATE")


def commit(conn: sqlite3.Connection) -> None:
    conn.execute("COMMIT")


def rollback(conn: sqlite3.Connection) -> None:
    try:
        conn.execute("ROLLBACK")
    except sqlite3.Error:
        pass


def now_of(args: argparse.Namespace) -> float:
    raw = getattr(args, "now", None)
    if raw is None:
        return time.time()
    if not test_clock():
        die(2, "--now is a test hook and requires LEDGER_TEST_CLOCK=1 in the environment")
    value = float(raw)
    if not math.isfinite(value):
        die(2, "--now must be a finite number")
    return value


def require_finite(value: Any, name: str) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        die(2, f"{name} must be a number")
    if not math.isfinite(v):
        die(2, f"{name} must be a finite number")
    return v


def require_lease(value: Any, ts: float, name: str = "--lease") -> float:
    lease = require_finite(value, name)
    if lease <= 0:
        die(2, f"{name} must be positive seconds")
    if lease > MAX_LEASE_SECONDS:
        die(2, f"{name} must be <= {MAX_LEASE_SECONDS} seconds (10 years)")
    if not math.isfinite(ts + lease):
        die(2, "lease end overflows the timestamp range")
    return lease


def require_review_days(value: Any, ts: float, name: str = "--review-after-days") -> float:
    days = require_finite(value, name)
    if days <= 0:
        die(2, f"{name} must be positive")
    if days > MAX_REVIEW_DAYS:
        die(2, f"{name} must be <= {MAX_REVIEW_DAYS} days (100 years)")
    if not math.isfinite(ts + days * 86400):
        die(2, "review_after overflows the timestamp range")
    return days


def norm_ts(ts: float) -> float:
    return round(float(ts), 3)


def event_payload(ts: float, actor: str, action: str, object_type: str, object_id: str, detail: str) -> str:
    return json.dumps(
        {
            "ts": norm_ts(ts), "actor": actor, "action": action,
            "type": object_type or "", "id": object_id or "", "detail": detail or "",
        },
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )


def event_hash(prev_hash: str, payload: str) -> str:
    return hashlib.sha256((prev_hash + "|" + payload).encode("utf-8")).hexdigest()


def append_event(conn: sqlite3.Connection, ts: float, actor: str, action: str,
                 object_type: str, object_id: str, detail: str) -> int:
    row = conn.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    prev = row["hash"] if row else GENESIS_HASH
    payload = event_payload(ts, actor, action, object_type, object_id, detail)
    h = event_hash(prev, payload)
    cur = conn.execute(
        "INSERT INTO events(ts, actor, action, object_type, object_id, detail, prev_hash, hash) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (norm_ts(ts), actor, action, object_type, object_id, detail, prev, h),
    )
    count = conn.execute("SELECT COUNT(*) AS c FROM events").fetchone()["c"]
    conn.execute("UPDATE meta SET value=? WHERE key='last_hash'", (h,))
    conn.execute("UPDATE meta SET value=? WHERE key='event_count'", (str(count),))
    return int(cur.lastrowid)


def require_text(value: Any, name: str) -> str:
    if value is None:
        die(2, f"{name} is required")
    text = str(value).strip()
    if not text:
        die(2, f"{name} must not be empty")
    return text


def require_id(value: str, kind: str) -> str:
    value = require_text(value, kind)
    if not ID_RE.match(value):
        die(2, f"{kind} must match {ID_RE.pattern}: {value!r}")
    return value


def meta_get(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def meta_float(conn: sqlite3.Connection, key: str, fallback: float) -> float:
    raw = meta_get(conn, key, "")
    try:
        return float(raw) if raw != "" else fallback
    except ValueError:
        return fallback


def meta_int(conn: sqlite3.Connection, key: str, fallback: int) -> int:
    raw = meta_get(conn, key, "")
    try:
        return int(raw) if raw != "" else fallback
    except ValueError:
        return fallback


def ensure_schema(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='meta'").fetchone()
    if not row:
        die(2, "database is not initialised; run `init` first")
    ver = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    if ver is None:
        die(4, "database has no schema_version; cannot verify compatibility")
    if ver["value"] != SCHEMA_VERSION:
        die(4, f"unsupported schema version {ver['value']!r}; this tool expects {SCHEMA_VERSION}")


def read_policy(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError as exc:
        die(2, f"cannot read policy file {path}: {exc}")
    except json.JSONDecodeError as exc:
        die(2, f"invalid JSON in policy file {path}: {exc}")
    if not isinstance(data, dict):
        die(2, "policy file must contain a JSON object")
    out: dict[str, Any] = {}
    for key in ("lease_seconds", "task_budget_tokens", "total_budget_tokens", "memory_review_days"):
        if key in data:
            val = data[key]
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                die(2, f"policy.{key} must be a finite number")
            if key == "total_budget_tokens":
                if val < 0 or val > 10**12 or not (isinstance(val, int) or float(val).is_integer()):
                    die(2, "policy.total_budget_tokens must be an integer between 0 and 10^12 (0 means no global cap)")
                out[key] = int(val)
            elif key == "task_budget_tokens":
                if val <= 0 or val > 10**12 or not (isinstance(val, int) or float(val).is_integer()):
                    die(2, "policy.task_budget_tokens must be an integer between 1 and 10^12")
                out[key] = int(val)
            else:
                if val <= 0:
                    die(2, f"policy.{key} must be a positive number")
                if key == "lease_seconds" and val > 315360000:
                    die(2, "policy.lease_seconds must be <= 315360000 (10 years)")
                if key == "memory_review_days" and val > 36500:
                    die(2, "policy.memory_review_days must be <= 36500")
                out[key] = val
    return out


def cmd_init(args: argparse.Namespace) -> int:
    db_path = args.db
    ts = norm_ts(now_of(args))
    policy = read_policy(args.policy) if args.policy else {}
    if args.total_budget is not None and (args.total_budget < 0 or args.total_budget > MAX_TOKENS):
        die(2, f"--total-budget must be between 0 and {MAX_TOKENS} (0 means no global cap)")
    total_budget = args.total_budget
    if total_budget is None:
        total_budget = int(policy.get("total_budget_tokens", 0))
    lease = float(policy.get("lease_seconds", DEFAULT_LEASE))
    task_budget = int(policy.get("task_budget_tokens", DEFAULT_TASK_BUDGET))
    review_days = float(policy.get("memory_review_days", DEFAULT_REVIEW_DAYS))

    if os.path.exists(db_path):
        if not args.force:
            die(2, f"database already exists: {db_path} (use --force only after reading the warning)")
        if not args.confirm_erase_audit_log:
            die(2, "refusing to erase an existing audit log: pass --confirm-erase-audit-log with --force")
        if args.backup:
            b_abs = os.path.abspath(args.backup)
            d_abs = os.path.abspath(db_path)
            forbidden = {os.path.normcase(d_abs + sfx) for sfx in ("", "-wal", "-shm", "-journal")}
            if os.path.normcase(b_abs) in forbidden or (
                    os.path.exists(b_abs) and os.path.exists(d_abs) and os.path.samefile(b_abs, d_abs)):
                die(2, "refusing to write a backup over the ledger database or its -wal/-shm/-journal files")
            bdir = os.path.dirname(b_abs)
            if bdir:
                os.makedirs(bdir, exist_ok=True)
            src = dst = None
            try:
                src = sqlite3.connect(db_path)
                dst = sqlite3.connect(b_abs)
                src.backup(dst)  # consistent snapshot, includes committed WAL content
            except sqlite3.Error as exc:
                die(2, f"backup failed: {exc}")
            finally:
                if dst is not None:
                    dst.close()
                if src is not None:
                    src.close()
            print(f"backed up existing database to {args.backup} (sqlite backup API)")
        for suffix in ("", "-wal", "-shm", "-journal"):
            try:
                os.remove(db_path + suffix)
            except FileNotFoundError:
                pass

    conn = connect(db_path, create=True)
    try:
        conn.executescript(
            """
            CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE tasks(
              id TEXT PRIMARY KEY,
              title TEXT NOT NULL,
              state TEXT NOT NULL CHECK(state IN ('open','claimed','in_progress','blocked','done','cancelled')),
              owner TEXT,
              lease_until REAL,
              version INTEGER NOT NULL DEFAULT 0,
              budget_tokens INTEGER NOT NULL,
              spent_tokens INTEGER NOT NULL DEFAULT 0,
              done_when TEXT NOT NULL,
              evidence TEXT,
              priority INTEGER NOT NULL DEFAULT 2,
              created_at REAL NOT NULL,
              updated_at REAL NOT NULL
            );
            CREATE TABLE task_deps(
              task_id TEXT NOT NULL,
              depends_on TEXT NOT NULL,
              PRIMARY KEY(task_id, depends_on)
            );
            CREATE TABLE memories(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              key TEXT NOT NULL UNIQUE,
              content TEXT NOT NULL,
              status TEXT NOT NULL CHECK(status IN ('proposed','verified','deprecated')),
              scope TEXT NOT NULL DEFAULT 'project',
              source TEXT NOT NULL,
              created_by TEXT NOT NULL,
              created_at REAL NOT NULL,
              verified_by TEXT,
              verified_at REAL,
              review_after REAL,
              version INTEGER NOT NULL DEFAULT 0,
              note TEXT
            );
            CREATE TABLE usage(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL NOT NULL,
              agent TEXT NOT NULL,
              task_id TEXT,
              tokens INTEGER NOT NULL,
              note TEXT
            );
            CREATE TABLE gate_decisions(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL NOT NULL,
              gate TEXT NOT NULL,
              task_id TEXT NOT NULL DEFAULT 'global',
              approver TEXT NOT NULL,
              record TEXT NOT NULL,
              extra_tokens INTEGER NOT NULL DEFAULT 0,
              reason TEXT NOT NULL DEFAULT '',
              used INTEGER NOT NULL DEFAULT 0,
              used_by TEXT,
              used_at REAL
            );
            CREATE TABLE events(
              seq INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL NOT NULL,
              actor TEXT NOT NULL,
              action TEXT NOT NULL,
              object_type TEXT,
              object_id TEXT,
              detail TEXT NOT NULL,
              prev_hash TEXT NOT NULL,
              hash TEXT NOT NULL
            );
            """
        )
        begin(conn)
        conn.executemany(
            "INSERT INTO meta(key, value) VALUES(?,?)",
            [
                ("schema_version", SCHEMA_VERSION),
                ("created_at", str(ts)),
                ("last_hash", GENESIS_HASH),
                ("event_count", "0"),
                ("total_budget_tokens", str(int(total_budget))),
                ("default_lease_seconds", str(lease)),
                ("default_task_budget", str(task_budget)),
                ("default_memory_review_days", str(review_days)),
            ],
        )
        append_event(conn, ts, "system", "ledger.initialised", "ledger", "root",
                     json.dumps({"total_budget_tokens": int(total_budget), "policy": bool(args.policy),
                                 "default_lease_seconds": lease, "default_task_budget": task_budget,
                                 "default_memory_review_days": review_days}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"initialised {db_path}")
    print(f"defaults: total_budget={total_budget} lease={lease}s task_budget={task_budget} review_days={review_days}")
    return 0


def cmd_add_task(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_id(args.id, "task id")
    title = require_text(args.title, "title")
    done_when = require_text(args.done_when, "--done-when")
    budget = int(args.budget) if args.budget is not None else meta_int(conn, "default_task_budget", DEFAULT_TASK_BUDGET)
    if budget <= 0 or budget > MAX_TOKENS:
        die(2, f"--budget must be an integer between 1 and {MAX_TOKENS}")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        if conn.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone():
            die(2, f"task already exists: {task_id}")
        deps = [d.strip() for d in (args.depends_on or "").split(",") if d.strip()]
        if len(set(deps)) != len(deps):
            die(2, "duplicate dependency in --depends-on; list each dependency once")
        for d in deps:
            if d == task_id:
                die(2, "a task cannot depend on itself")
            if not conn.execute("SELECT 1 FROM tasks WHERE id=?", (d,)).fetchone():
                die(2, f"unknown dependency: {d}")
        conn.execute(
            "INSERT INTO tasks(id, title, state, owner, lease_until, version, budget_tokens, spent_tokens, "
            "done_when, evidence, priority, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (task_id, title, "open", None, None, 0, budget, 0, done_when, None, int(args.priority), ts, ts),
        )
        for d in deps:
            conn.execute("INSERT INTO task_deps(task_id, depends_on) VALUES(?,?)", (task_id, d))
        append_event(conn, ts, args.actor, "task.added", "task", task_id,
                     json.dumps({"title": title, "budget_tokens": budget, "done_when": done_when,
                                 "depends_on": deps}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"added {task_id}: {title} (budget {budget} tokens)")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    sql = "SELECT * FROM tasks"
    params: list[Any] = []
    if args.ready:
        sql += (" WHERE state='open' AND NOT EXISTS (SELECT 1 FROM task_deps d JOIN tasks t ON t.id=d.depends_on "
                "WHERE d.task_id=tasks.id AND t.state!='done')")
    elif args.state:
        sql += " WHERE state=?"
        params.append(args.state)
    sql += " ORDER BY priority, id"
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("(no tasks)")
        return 0
    print(f"{'ID':<14}{'STATE':<12}{'OWNER':<12}{'LEASE_UNTIL':<16}{'SPENT/BUDGET':<16}TITLE")
    for r in rows:
        lease = "-" if r["lease_until"] is None else str(norm_ts(r["lease_until"]))
        print(f"{r['id']:<14}{r['state']:<12}{(r['owner'] or '-'):<12}{lease:<16}"
              f"{str(r['spent_tokens']) + '/' + str(r['budget_tokens']):<16}{r['title']}")
    return 0


def load_task(conn: sqlite3.Connection, task_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        die(2, f"unknown task: {task_id}")
    return row


def expire_if_stale(conn: sqlite3.Connection, row: sqlite3.Row, now: float) -> sqlite3.Row:
    if row["state"] in ("claimed", "in_progress") and row["lease_until"] is not None and row["lease_until"] <= now:
        conn.execute(
            "UPDATE tasks SET state='open', owner=NULL, lease_until=NULL, version=version+1, updated_at=? WHERE id=?",
            (now, row["id"]),
        )
        append_event(conn, now, "system", "task.lease_expired", "task", row["id"],
                     json.dumps({"previous_owner": row["owner"], "expired_at": norm_ts(row["lease_until"])}))
        return conn.execute("SELECT * FROM tasks WHERE id=?", (row["id"],)).fetchone()
    return row


def safe_int(value: Any, default: int = 0) -> int:
    try:
        if isinstance(value, bool):
            return default
        if isinstance(value, float) and not math.isfinite(value):
            return default
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def total_spent(conn: sqlite3.Connection) -> int:
    return sum(int(r["tokens"]) for r in conn.execute("SELECT tokens FROM usage").fetchall())


def total_budget(conn: sqlite3.Connection) -> int:
    return meta_int(conn, "total_budget_tokens", 0)


def total_would_exceed(conn: sqlite3.Connection, tokens: int) -> bool:
    cap = total_budget(conn)
    return cap > 0 and total_spent(conn) + max(0, int(tokens)) > cap


def task_would_exceed(row: sqlite3.Row, tokens: int) -> bool:
    return int(row["spent_tokens"]) + max(0, int(tokens)) > int(row["budget_tokens"])


def gate_hint(conn: sqlite3.Connection, task_id: str, over_task: bool, over_total: bool) -> str:
    parts: list[str] = []
    if over_task:
        parts.append(f"task-scoped decision: decide --gate budget_overrun --task {task_id} --by <approver> "
                     f"--record <ADR-or-ticket> --extra-tokens <N>")
    if over_total:
        cap = total_budget(conn)
        used = total_spent(conn)
        parts.append(f"global-scoped decision: decide --gate budget_overrun --task global --by <approver> "
                     f"--record <ADR-or-ticket> --extra-tokens <N> (global used {used}/{cap})")
    if over_task and over_total:
        parts.append("combine both ids with a comma: --gate-ref <task-decision-id>,<global-decision-id>")
    return "; ".join(parts) + "; then retry with --gate-ref <id>"


def apply_gate(conn: sqlite3.Connection, ref_raw: Any, gate: str, task_id: str, agent: str, ts: float) -> sqlite3.Row:
    """Validate and consume a gate decision inside the current transaction."""
    try:
        ref = int(str(ref_raw).lstrip("#"))
    except (TypeError, ValueError):
        die(2, f"invalid --gate-ref {ref_raw!r}; expected a decision id printed by `decide`")
    row = conn.execute("SELECT * FROM gate_decisions WHERE id=?", (ref,)).fetchone()
    if not row:
        die(2, f"unknown gate decision #{ref}; create one with `decide`")
    if row["gate"] != gate:
        die(2, f"gate decision #{ref} is for `{row['gate']}`, not `{gate}`")
    if row["task_id"] not in (task_id, "global"):
        die(2, f"gate decision #{ref} covers task {row['task_id']!r}, not {task_id!r}")
    if row["approver"] == agent:
        die(2, f"separation of duty: gate decision #{ref} was approved by {agent!r}, who cannot also execute it")
    if row["used"]:
        die(2, f"gate decision #{ref} was already used by {row['used_by']} at {norm_ts(row['used_at'])}")
    extra = int(row["extra_tokens"])
    if gate == "budget_overrun":
        if extra <= 0:
            die(2, f"gate decision #{ref} has no token amount; budget gates need --extra-tokens > 0")
        # Least privilege: task-scoped decision raises only that task's budget;
        # global-scoped decision raises only the global cap. Each scope keeps
        # its original ceiling unless that scope is the one approved.
        if row["task_id"] != "global":
            conn.execute("UPDATE tasks SET budget_tokens=budget_tokens+?, version=version+1, updated_at=? WHERE id=?",
                         (extra, ts, task_id))
        else:
            cap = total_budget(conn)
            if cap <= 0:
                die(2, "global cap is disabled (total_budget_tokens=0); a global-scoped budget decision has no effect and was not consumed")
            conn.execute("UPDATE meta SET value=? WHERE key='total_budget_tokens'", (str(cap + extra),))
    conn.execute("UPDATE gate_decisions SET used=1, used_by=?, used_at=? WHERE id=?", (agent, ts, ref))
    append_event(conn, ts, agent, "gate.applied", "gate", str(ref),
                 json.dumps({"gate": gate, "task": task_id, "extra_tokens": extra, "approver": row["approver"],
                             "record": row["record"]}, ensure_ascii=False))
    return conn.execute("SELECT * FROM gate_decisions WHERE id=?", (ref,)).fetchone()


def parse_gate_refs(raw: Any) -> list[str]:
    if not raw:
        return []
    return [x.strip() for x in str(raw).split(",") if x.strip()]


def apply_gates(conn: sqlite3.Connection, refs: list[str], gate: str, task_id: str, agent: str, ts: float) -> None:
    """Consume one or more decision ids in the current transaction (all-or-nothing)."""
    for ref in refs:
        apply_gate(conn, ref, gate, task_id, agent, ts)


def cmd_decide(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    gate = args.gate
    by = require_text(args.by, "--by")
    record = require_text(args.record, "--record")
    task_id = (args.task or "global").strip()
    extra = int(args.extra_tokens or 0)
    if gate == "budget_overrun" and extra <= 0:
        die(2, "--extra-tokens must be a positive integer for a budget_overrun decision")
    if extra < 0 or extra > MAX_TOKENS:
        die(2, f"--extra-tokens must be between 0 and {MAX_TOKENS}")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        if task_id != "global" and not conn.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone():
            die(2, f"unknown task for gate decision: {task_id}")
        cur = conn.execute(
            "INSERT INTO gate_decisions(ts, gate, task_id, approver, record, extra_tokens, reason) VALUES(?,?,?,?,?,?,?)",
            (ts, gate, task_id, by, record, extra, args.reason or ""),
        )
        did = int(cur.lastrowid)
        append_event(conn, ts, by, "gate.decided", "gate", str(did),
                     json.dumps({"gate": gate, "task": task_id, "approver": by, "record": record,
                                 "extra_tokens": extra, "reason": args.reason or ""}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    tail = f" (+{extra} tokens)" if extra else ""
    print(f"gate decision #{did}: {gate} for {task_id} by {by}, record={record}{tail}")
    return 0


def cmd_claim(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    agent = require_text(args.agent, "agent")
    ts = norm_ts(now_of(args))
    lease = require_lease(args.lease, ts) if args.lease is not None else meta_float(conn, "default_lease_seconds", DEFAULT_LEASE)
    try:
        begin(conn)
        row = expire_if_stale(conn, load_task(conn, task_id), ts)
        if row["state"] in ("done", "cancelled"):
            die(3, f"task {task_id} is already {row['state']}")
        if row["state"] == "blocked":
            die(3, f"task {task_id} is blocked; unblock it or resolve the blocker first")
        if row["state"] in ("claimed", "in_progress"):
            until = norm_ts(row["lease_until"]) if row["lease_until"] is not None else "an unknown time"
            die(3, f"task {task_id} is leased by {row['owner']} until {until}")
        open_deps = conn.execute(
            "SELECT d.depends_on FROM task_deps d JOIN tasks t ON t.id=d.depends_on "
            "WHERE d.task_id=? AND t.state!='done' ORDER BY d.depends_on",
            (task_id,),
        ).fetchall()
        if open_deps:
            die(3, "dependencies not done: " + ", ".join(r["depends_on"] for r in open_deps))
        est = int(args.tokens_estimate) if args.tokens_estimate is not None else 0
        if est < 0 or est > MAX_TOKENS:
            die(2, f"--tokens-estimate must be between 0 and {MAX_TOKENS}")
        over_task = int(row["spent_tokens"]) >= int(row["budget_tokens"]) or task_would_exceed(row, est)
        over_total = total_would_exceed(conn, est)
        cap_now = total_budget(conn)
        used_now = total_spent(conn)
        refs = parse_gate_refs(args.gate_ref)
        if over_task or over_total:
            if not refs:
                die(5, f"claim {task_id} budget check failed: task spent {int(row['spent_tokens'])}/{int(row['budget_tokens'])}, "
                       f"estimate {est}; global used {used_now}/{cap_now if cap_now > 0 else 'no cap'}; {gate_hint(conn, task_id, over_task, over_total)}")
            apply_gates(conn, refs, "budget_overrun", task_id, agent, ts)
            row = load_task(conn, task_id)
            still_task = int(row["spent_tokens"]) >= int(row["budget_tokens"]) or task_would_exceed(row, est)
            still_total = total_would_exceed(conn, est)
            if still_task or still_total:
                detail = []
                if still_task:
                    detail.append(f"task {task_id} still over ({int(row['spent_tokens'])}/{int(row['budget_tokens'])}, estimate {est})")
                if still_total:
                    cap2 = total_budget(conn); used2 = total_spent(conn)
                    detail.append(f"global cap still over ({used2}+{est} > {cap2 if cap2 > 0 else 'no cap'})")
                die(2, f"gate decision(s) {','.join(refs)} do not cover the remaining overrun: " + "; ".join(detail)
                       + "; request a larger or missing-scope decision and combine ids with --gate-ref a,b")
        elif refs:
            die(2, "--gate-ref was supplied but this claim does not exceed a budget; remove --gate-ref")
        lease_until = norm_ts(ts + lease)
        if not math.isfinite(ts + lease):
            die(2, "lease end overflows the timestamp range")
        conn.execute(
            "UPDATE tasks SET state='claimed', owner=?, lease_until=?, version=version+1, updated_at=? WHERE id=?",
            (agent, lease_until, ts, task_id),
        )
        append_event(conn, ts, agent, "task.claimed", "task", task_id,
                     json.dumps({"lease_until": lease_until, "tokens_estimate": est,
                                 "gate_ref": args.gate_ref or None}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"claimed {task_id} for {agent} until {lease_until}")
    return 0


def require_owner(row: sqlite3.Row, agent: str, ts: float) -> None:
    if row["state"] not in ("claimed", "in_progress"):
        die(3, f"task {row['id']} is {row['state']}, not claimed")
    if row["owner"] != agent:
        die(3, f"task {row['id']} is owned by {row['owner']}, not {agent}")
    if row["lease_until"] is None or row["lease_until"] <= ts:
        die(3, f"lease on {row['id']} expired at {row['lease_until']}; reclaim before acting")


def cmd_start(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    agent = require_text(args.agent, "agent")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = load_task(conn, task_id)
        require_owner(row, agent, ts)
        if row["state"] == "in_progress":
            die(3, f"task {task_id} is already in_progress")
        conn.execute("UPDATE tasks SET state='in_progress', version=version+1, updated_at=? WHERE id=?", (ts, task_id))
        append_event(conn, ts, agent, "task.started", "task", task_id, "")
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"started {task_id} by {agent}")
    return 0


def cmd_heartbeat(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    agent = require_text(args.agent, "agent")
    ts = norm_ts(now_of(args))
    lease = require_lease(args.lease, ts) if args.lease is not None else meta_float(conn, "default_lease_seconds", DEFAULT_LEASE)
    try:
        begin(conn)
        row = load_task(conn, task_id)
        require_owner(row, agent, ts)
        lease_until = norm_ts(ts + lease)
        conn.execute("UPDATE tasks SET lease_until=?, version=version+1, updated_at=? WHERE id=?",
                     (lease_until, ts, task_id))
        append_event(conn, ts, agent, "task.heartbeat", "task", task_id,
                     json.dumps({"lease_until": lease_until}))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"renewed {task_id} for {agent} until {lease_until}")
    return 0


def cmd_reap(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    ts = norm_ts(now_of(args))
    reaped: list[str] = []
    try:
        begin(conn)
        rows = conn.execute(
            "SELECT * FROM tasks WHERE state IN ('claimed','in_progress') AND lease_until IS NOT NULL AND lease_until <= ?",
            (ts,),
        ).fetchall()
        for row in rows:
            conn.execute(
                "UPDATE tasks SET state='open', owner=NULL, lease_until=NULL, version=version+1, updated_at=? WHERE id=?",
                (ts, row["id"]),
            )
            append_event(conn, ts, "system", "task.lease_expired", "task", row["id"],
                         json.dumps({"previous_owner": row["owner"], "expired_at": norm_ts(row["lease_until"])}))
            reaped.append(row["id"])
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print("reaped: " + (", ".join(reaped) if reaped else "none"))
    return 0


def cmd_release(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    agent = require_text(args.agent, "agent")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = load_task(conn, task_id)
        require_owner(row, agent, ts)
        conn.execute(
            "UPDATE tasks SET state='open', owner=NULL, lease_until=NULL, version=version+1, updated_at=? WHERE id=?",
            (ts, task_id),
        )
        append_event(conn, ts, agent, "task.released", "task", task_id,
                     json.dumps({"reason": args.reason or ""}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"released {task_id}")
    return 0


def cmd_block(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    agent = require_text(args.agent, "agent")
    reason = require_text(args.reason, "--reason")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = load_task(conn, task_id)
        require_owner(row, agent, ts)
        conn.execute(
            "UPDATE tasks SET state='blocked', owner=NULL, lease_until=NULL, version=version+1, updated_at=? WHERE id=?",
            (ts, task_id),
        )
        append_event(conn, ts, agent, "task.blocked", "task", task_id,
                     json.dumps({"reason": reason}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"blocked {task_id}: {reason}")
    return 0


def cmd_unblock(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    actor = require_text(args.actor, "--actor")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = load_task(conn, task_id)
        if row["state"] != "blocked":
            die(3, f"task {task_id} is not blocked")
        last = conn.execute(
            "SELECT actor FROM events WHERE action='task.blocked' AND object_id=? ORDER BY seq DESC LIMIT 1",
            (task_id,),
        ).fetchone()
        if last is not None and last["actor"] == actor:
            die(2, "separation of duty: the actor who blocked a task cannot unblock it; ask another actor")
        conn.execute("UPDATE tasks SET state='open', version=version+1, updated_at=? WHERE id=?", (ts, task_id))
        append_event(conn, ts, actor, "task.unblocked", "task", task_id,
                     json.dumps({"note": args.note or ""}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"unblocked {task_id}")
    return 0


def cmd_cancel(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    actor = require_text(args.actor, "--actor")
    reason = require_text(args.reason, "--reason")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = load_task(conn, task_id)
        if row["state"] in ("done", "cancelled"):
            die(3, f"task {task_id} is already {row['state']}")
        dependents = conn.execute(
            "SELECT task_id FROM task_deps WHERE depends_on=? AND task_id!=? ORDER BY task_id",
            (task_id, task_id),
        ).fetchall()
        if row["state"] in ("claimed", "in_progress"):
            require_owner(row, actor, ts)
        conn.execute(
            "UPDATE tasks SET state='cancelled', owner=NULL, lease_until=NULL, version=version+1, updated_at=? WHERE id=?",
            (ts, task_id),
        )
        append_event(conn, ts, actor, "task.cancelled", "task", task_id,
                     json.dumps({"reason": reason}, ensure_ascii=False))
        commit(conn)
        if dependents:
            print("warning: cancelled task " + task_id + " is a dependency of "
                  + ", ".join(r["task_id"] for r in dependents)
                  + "; those dependents will never satisfy their dependency check unless cancelled or rewired",
                  file=sys.stderr)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"cancelled {task_id}: {reason}")
    return 0


def cmd_complete(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    task_id = require_text(args.task, "task")
    agent = require_text(args.agent, "agent")
    evidence = require_text(args.evidence, "--evidence")
    tokens_used = int(args.tokens_used)
    if tokens_used < 0 or tokens_used > MAX_TOKENS:
        die(2, f"--tokens-used must be between 0 and {MAX_TOKENS}")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = load_task(conn, task_id)
        require_owner(row, agent, ts)
        over_task = int(row["spent_tokens"]) + tokens_used > int(row["budget_tokens"])
        over_total = total_would_exceed(conn, tokens_used)
        cap_now = total_budget(conn); used_now = total_spent(conn)
        refs = parse_gate_refs(args.gate_ref)
        if over_task or over_total:
            if not refs:
                task_part = (f"task {int(row['spent_tokens'])} + {tokens_used} > {int(row['budget_tokens'])}"
                             if over_task else
                             f"task {int(row['spent_tokens'])}/{int(row['budget_tokens'])} ok with tokens_used {tokens_used}")
                die(5, f"complete {task_id} budget check failed: {task_part}; "
                       f"global used {used_now}/{cap_now if cap_now > 0 else 'no cap'}; "
                       f"{gate_hint(conn, task_id, over_task, over_total)}")
            apply_gates(conn, refs, "budget_overrun", task_id, agent, ts)
            row = load_task(conn, task_id)
            still_task = int(row["spent_tokens"]) + tokens_used > int(row["budget_tokens"])
            still_total = total_would_exceed(conn, tokens_used)
            if still_task or still_total:
                detail = []
                if still_task:
                    detail.append(f"task {task_id} still over ({int(row['spent_tokens']) + tokens_used} > {int(row['budget_tokens'])})")
                if still_total:
                    cap2 = total_budget(conn); used2 = total_spent(conn)
                    detail.append(f"global cap still over ({used2}+{tokens_used} > {cap2 if cap2 > 0 else 'no cap'})")
                die(2, f"gate decision(s) {','.join(refs)} do not cover the remaining overrun: " + "; ".join(detail)
                       + "; request a larger or missing-scope decision and combine ids with --gate-ref a,b")
        elif refs:
            die(2, "--gate-ref was supplied but this completion does not exceed a budget; remove --gate-ref")
        new_spent = int(row["spent_tokens"]) + tokens_used
        conn.execute(
            "UPDATE tasks SET state='done', evidence=?, spent_tokens=?, lease_until=NULL, "
            "version=version+1, updated_at=? WHERE id=?",
            (evidence, new_spent, ts, task_id),
        )
        if tokens_used:
            conn.execute("INSERT INTO usage(ts, agent, task_id, tokens, note) VALUES(?,?,?,?,?)",
                         (ts, agent, task_id, tokens_used, "completion"))
        append_event(conn, ts, agent, "task.completed", "task", task_id,
                     json.dumps({"evidence": evidence, "tokens_used": tokens_used,
                                 "gate_ref": args.gate_ref or None}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"completed {task_id} by {agent} (evidence recorded)")
    return 0


def cmd_usage(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    agent = require_text(args.agent, "agent")
    tokens = int(args.tokens)
    if tokens < 0 or tokens > MAX_TOKENS:
        die(2, f"--tokens must be between 0 and {MAX_TOKENS}")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = None
        if args.task:
            row = load_task(conn, args.task)
            require_owner(row, agent, ts)
        target = args.task or "global"
        over_task = row is not None and int(row["spent_tokens"]) + tokens > int(row["budget_tokens"])
        over_total = total_would_exceed(conn, tokens)
        cap_now = total_budget(conn); used_now = total_spent(conn)
        refs = parse_gate_refs(args.gate_ref)
        if over_task or over_total:
            if not refs:
                task_part = (f"task {int(row['spent_tokens'])}/{int(row['budget_tokens'])}" if row is not None else "no task budget")
                die(5, f"record-usage on {target} budget check failed: tokens {tokens}; {task_part}; "
                       f"global used {used_now}/{cap_now if cap_now > 0 else 'no cap'}; {gate_hint(conn, target, over_task, over_total)}")
            apply_gates(conn, refs, "budget_overrun", target, agent, ts)
            if row is not None:
                row = load_task(conn, args.task)
            still_task = row is not None and int(row["spent_tokens"]) + tokens > int(row["budget_tokens"])
            still_total = total_would_exceed(conn, tokens)
            if still_task or still_total:
                detail = []
                if still_task:
                    detail.append(f"task {target} still over ({int(row['spent_tokens']) + tokens} > {int(row['budget_tokens'])})")
                if still_total:
                    cap2 = total_budget(conn); used2 = total_spent(conn)
                    detail.append(f"global cap still over ({used2}+{tokens} > {cap2 if cap2 > 0 else 'no cap'})")
                die(2, f"gate decision(s) {','.join(refs)} do not cover the remaining overrun: " + "; ".join(detail)
                       + "; request a larger or missing-scope decision and combine ids with --gate-ref a,b")
        elif refs:
            die(2, "--gate-ref was supplied but this usage does not exceed a budget; remove --gate-ref")
        if row is not None:
            conn.execute("UPDATE tasks SET spent_tokens=spent_tokens+?, version=version+1, updated_at=? WHERE id=?",
                         (tokens, ts, args.task))
        conn.execute("INSERT INTO usage(ts, agent, task_id, tokens, note) VALUES(?,?,?,?,?)",
                     (ts, agent, args.task, tokens, args.note or ""))
        append_event(conn, ts, agent, "usage.recorded", "task" if args.task else "ledger", target,
                     json.dumps({"tokens": tokens, "note": args.note or "", "gate_ref": args.gate_ref or None}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"recorded {tokens} tokens for {agent}" + (f" on {args.task}" if args.task else ""))
    return 0


def cmd_add_memory(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    key = require_id(args.key, "memory key")
    content = require_text(args.content, "--content")
    source = require_text(args.source, "--source")
    by = require_text(args.by, "--by")
    ts = norm_ts(now_of(args))
    days = require_review_days(args.review_after_days, ts) if args.review_after_days is not None else meta_float(conn, "default_memory_review_days", DEFAULT_REVIEW_DAYS)
    try:
        begin(conn)
        if conn.execute("SELECT 1 FROM memories WHERE key=?", (key,)).fetchone():
            die(2, f"memory key already exists: {key} (use verify-memory to renew an expired entry, or deprecate it)")
        review_ts = ts + days * 86400
        if not math.isfinite(review_ts):
            die(2, "review_after overflows the timestamp range")
        conn.execute(
            "INSERT INTO memories(key, content, status, scope, source, created_by, created_at, review_after) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (key, content, "proposed", args.scope, source, by, ts, norm_ts(review_ts)),
        )
        append_event(conn, ts, by, "memory.proposed", "memory", key,
                     json.dumps({"source": source, "scope": args.scope}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"proposed memory {key}; needs verification by someone other than {by}")
    return 0


def load_memory(conn: sqlite3.Connection, key: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM memories WHERE key=?", (key,)).fetchone()
    if not row:
        die(2, f"unknown memory: {key}")
    return row


def effective_memory_status(row: sqlite3.Row, ts: float) -> str:
    if row["status"] == "verified" and (row["review_after"] is None or row["review_after"] <= ts):
        return "needs_review"
    return row["status"]


def cmd_verify_memory(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    key = require_text(args.key, "memory key")
    by = require_text(args.by, "--by")
    ts = norm_ts(now_of(args))
    days = require_review_days(args.review_after_days, ts) if args.review_after_days is not None else meta_float(conn, "default_memory_review_days", DEFAULT_REVIEW_DAYS)
    try:
        begin(conn)
        row = load_memory(conn, key)
        eff = effective_memory_status(row, ts)
        if eff in ("proposed", "needs_review"):
            if row["created_by"] == by:
                die(2, "separation of duty: the author of a memory cannot verify it; ask another agent or human")
            renewed = eff == "needs_review"
            review_ts = ts + days * 86400
            if not math.isfinite(review_ts):
                die(2, "review_after overflows the timestamp range")
            conn.execute(
                "UPDATE memories SET status='verified', verified_by=?, verified_at=?, review_after=?, "
                "version=version+1 WHERE key=?",
                (by, ts, norm_ts(review_ts), key),
            )
            append_event(conn, ts, by, "memory.reverified" if renewed else "memory.verified", "memory", key,
                         json.dumps({"review_after": norm_ts(review_ts), "renewed": renewed}, ensure_ascii=False))
            commit(conn)
            print(("renewed" if renewed else "verified") + f" memory {key} by {by}")
            return 0
        if eff == "deprecated":
            die(2, f"memory {key} is deprecated; propose a new key instead")
        die(2, f"memory {key} is verified and not due for review until {norm_ts(row['review_after'])}")
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    return 0


def cmd_deprecate_memory(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    key = require_text(args.key, "memory key")
    by = require_text(args.by, "--by")
    reason = require_text(args.reason, "--reason")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        row = load_memory(conn, key)
        if row["status"] == "deprecated":
            die(2, f"memory {key} is already deprecated")
        conn.execute(
            "UPDATE memories SET status='deprecated', note=?, version=version+1 WHERE key=?",
            (json.dumps({"deprecated_by": by, "reason": reason, "at": ts}, ensure_ascii=False), key),
        )
        append_event(conn, ts, by, "memory.deprecated", "memory", key,
                     json.dumps({"reason": reason}, ensure_ascii=False))
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"deprecated memory {key}")
    return 0


def cmd_list_memory(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    ts = norm_ts(now_of(args))
    rows = []
    for r in conn.execute("SELECT * FROM memories ORDER BY id").fetchall():
        d = dict(r)
        d["effective_status"] = effective_memory_status(r, ts)
        rows.append(d)
    if args.status:
        rows = [r for r in rows if r["effective_status"] == args.status]
    conn.close()
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("(no memories)")
        return 0
    for r in rows:
        due = "" if r["review_after"] is None else f" review_after={norm_ts(r['review_after'])}"
        extra = "" if r["effective_status"] == r["status"] else f" (db status={r['status']})"
        print(f"[{r['effective_status']}{extra}] {r['key']} by {r['created_by']} <- {r['source']}{due}\n    {r['content']}")
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    actor = require_text(args.actor, "actor")
    action = require_text(args.action, "--action")
    if action.startswith(RESERVED_ACTION_PREFIXES):
        die(2, f"action {action!r} is reserved for ledger commands; use the matching command or a custom prefix like note.*")
    ts = norm_ts(now_of(args))
    try:
        begin(conn)
        seq = append_event(conn, ts, actor, action, args.object_type or "", args.object_id or "", args.detail or "")
        commit(conn)
    except Exit:
        rollback(conn)
        raise
    except sqlite3.Error as exc:
        rollback(conn)
        die(2, f"database error: {exc}")
    finally:
        conn.close()
    print(f"logged event #{seq}: {actor} {action}")
    return 0


def cmd_events(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    ensure_schema(conn)
    if int(args.limit) < 0:
        die(2, "--limit must be >= 0")
    rows = [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY seq DESC LIMIT ?", (int(args.limit),)).fetchall()]
    conn.close()
    if args.json:
        print(json.dumps(list(reversed(rows)), ensure_ascii=False, indent=2))
        return 0
    for r in reversed(rows):
        detail = r["detail"]
        if len(detail) > 110:
            detail = detail[:107] + "..."
        print(f"#{r['seq']:<4} {norm_ts(r['ts']):<14} {r['actor']:<12} {r['action']:<20} "
              f"{r['object_type']}:{r['object_id']} {detail}")
    return 0


def md_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("\\", "\\\\").replace("|", "\\|")
    return text.replace("\r\n", "<br>").replace("\n", "<br>").replace("\r", "<br>")


def begin_read_snapshot(conn: sqlite3.Connection) -> None:
    try:
        conn.execute("BEGIN")
    except sqlite3.Error as exc:
        try:
            conn.close()
        except sqlite3.Error:
            pass
        die(2, f"cannot start read snapshot: {exc}")


def cmd_export(args: argparse.Namespace) -> int:
    if args.out:
        out_abs = os.path.abspath(args.out)
        db_abs = os.path.abspath(args.db)
        forbidden = {os.path.normcase(db_abs + s) for s in ("", "-wal", "-shm", "-journal")}
        if os.path.normcase(out_abs) in forbidden or (
                os.path.exists(out_abs) and os.path.exists(db_abs) and os.path.samefile(out_abs, db_abs)):
            die(2, "refusing to write an export over the ledger database or its journal files")
    ts = norm_ts(now_of(args))
    conn = connect(args.db)
    ensure_schema(conn)
    begin_read_snapshot(conn)  # one read snapshot across all tables
    try:
        memories = []
        for r in conn.execute("SELECT * FROM memories ORDER BY id").fetchall():
            d = dict(r)
            d["effective_status"] = effective_memory_status(r, ts)
            memories.append(d)
        data = {
            "exported_at": ts,
            "meta": {r["key"]: r["value"] for r in conn.execute("SELECT * FROM meta").fetchall()},
            "tasks": [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY id").fetchall()],
            "task_deps": [dict(r) for r in conn.execute("SELECT * FROM task_deps ORDER BY task_id, depends_on").fetchall()],
            "memories": memories,
            "usage": [dict(r) for r in conn.execute("SELECT * FROM usage ORDER BY id").fetchall()],
            "gate_decisions": [dict(r) for r in conn.execute("SELECT * FROM gate_decisions ORDER BY id").fetchall()],
            "events": [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY seq").fetchall()],
        }
    finally:
        conn.execute("ROLLBACK")
        conn.close()
    if args.format == "json":
        text = json.dumps(data, ensure_ascii=False, indent=2)
    else:
        lines = ["# Coordination ledger export", "", f"- exported_at: {data['exported_at']}", ""]
        lines += ["## Tasks", "", "| id | title | state | owner | spent/budget | done_when | evidence |", "|---|---|---|---|---|---|---|"]
        for t in data["tasks"]:
            lines.append(f"| {md_cell(t['id'])} | {md_cell(t['title'])} | {md_cell(t['state'])} | {md_cell(t['owner'] or '-')} | "
                         f"{t['spent_tokens']}/{t['budget_tokens']} | {md_cell(t['done_when'])} | {md_cell(t['evidence'] or '-')} |")
        lines += ["", "## Shared memory", "", "| key | effective_status | db_status | created_by | verified_by | source | content |", "|---|---|---|---|---|---|---|"]
        for m in data["memories"]:
            lines.append(f"| {md_cell(m['key'])} | {md_cell(m['effective_status'])} | {md_cell(m['status'])} | {md_cell(m['created_by'])} | "
                         f"{md_cell(m['verified_by'] or '-')} | {md_cell(m['source'])} | {md_cell(m['content'])} |")
        lines += ["", "## Gate decisions", "", "| id | gate | task | approver | extra_tokens | used_by | record |", "|---|---|---|---|---|---|---|"]
        for g in data["gate_decisions"]:
            lines.append(f"| {g['id']} | {md_cell(g['gate'])} | {md_cell(g['task_id'])} | {md_cell(g['approver'])} | "
                         f"{g['extra_tokens']} | {md_cell(g['used_by'] or '-')} | {md_cell(g['record'])} |")
        lines += ["", "## Events (hash-chained)", ""]
        for e in data["events"]:
            lines.append(f"- #{e['seq']} {md_cell(e['actor'])} {md_cell(e['action'])} {md_cell(e['object_type'])}:{md_cell(e['object_id'])} "
                         f"hash={e['hash'][:12]} {md_cell(e['detail'])}")
        text = "\n".join(lines) + "\n"
    if args.out:
        parent = os.path.dirname(os.path.abspath(args.out))
        if parent:
            os.makedirs(parent, exist_ok=True)
        out_abs = os.path.abspath(args.out)
        out_dir = os.path.dirname(out_abs) or "."
        os.makedirs(out_dir, exist_ok=True)
        db_abs = os.path.abspath(args.db)
        forbidden = {os.path.normcase(db_abs + s) for s in ("", "-wal", "-shm", "-journal")}
        fd, tmp_out = tempfile.mkstemp(prefix=".ledger-export-", suffix=".tmp", dir=out_dir)
        try:
            tmp_norm = os.path.normcase(os.path.abspath(tmp_out))
            if tmp_norm in forbidden or (os.path.exists(tmp_out) and os.path.exists(db_abs) and os.path.samefile(tmp_out, db_abs)):
                raise Exit(2, "refusing to write an export temporary file over the ledger database")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.replace(tmp_out, out_abs)
        except Exit:
            try:
                os.unlink(tmp_out)
            except OSError:
                pass
            raise
        except OSError as exc:
            try:
                os.unlink(tmp_out)
            except OSError:
                pass
            die(2, f"failed to write export {args.out}: {exc}")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    now = now_of(args)
    conn = connect(args.db)
    ensure_schema(conn)
    begin_read_snapshot(conn)  # one read snapshot across all tables
    problems: list[str] = []
    rows = conn.execute("SELECT * FROM events ORDER BY seq").fetchall()
    prev = GENESIS_HASH
    for r in rows:
        payload = event_payload(r["ts"], r["actor"], r["action"], r["object_type"] or "", r["object_id"] or "",
                                r["detail"] or "")
        expect = event_hash(prev, payload)
        if r["prev_hash"] != prev:
            problems.append(f"event #{r['seq']}: prev_hash mismatch")
        if r["hash"] != expect:
            problems.append(f"event #{r['seq']}: hash mismatch")
        if not test_clock() and r["ts"] > norm_ts(now):
            problems.append(f"event #{r['seq']}: timestamp is in the future")
        prev = r["hash"]
    meta = {r["key"]: r["value"] for r in conn.execute("SELECT * FROM meta").fetchall()}
    if rows:
        if meta.get("last_hash") != rows[-1]["hash"]:
            problems.append("meta.last_hash does not match the last event (tail removal?)")
    elif meta.get("last_hash") != GENESIS_HASH:
        problems.append("event table is empty but last_hash is not GENESIS")
    if meta.get("event_count") != str(len(rows)):
        problems.append(f"meta.event_count={meta.get('event_count')} but {len(rows)} events present")

    gate_rows = {g["id"]: g for g in conn.execute("SELECT * FROM gate_decisions").fetchall()}

    # event-derived usage and budgets: catches deleting usage rows or editing budget tables directly
    ev_task_usage: dict[str, int] = {}
    ev_total_usage = 0
    init_total_budget = 0
    ev_task_budget: dict[str, int] = {}
    applied_extra_total = 0
    applied_counts: dict[str, int] = {}
    for e in rows:
        try:
            detail_obj = json.loads(e["detail"]) if e["detail"] else {}
        except (json.JSONDecodeError, TypeError):
            detail_obj = {}
        if not isinstance(detail_obj, dict):
            detail_obj = {}
        if e["action"] == "ledger.initialised" and e["object_type"] == "ledger":
            init_total_budget = safe_int(detail_obj.get("total_budget_tokens", 0), 0)
        elif e["action"] == "task.added":
            ev_task_budget[e["object_id"] or ""] = safe_int(detail_obj.get("budget_tokens", 0), 0)
        elif e["action"] == "task.completed":
            tok = safe_int(detail_obj.get("tokens_used", 0), 0)
            ev_total_usage += tok
            ev_task_usage[e["object_id"] or ""] = ev_task_usage.get(e["object_id"] or "", 0) + tok
        elif e["action"] == "usage.recorded":
            tok = safe_int(detail_obj.get("tokens", 0), 0)
            ev_total_usage += tok
            if e["object_type"] == "task" and e["object_id"]:
                ev_task_usage[e["object_id"]] = ev_task_usage.get(e["object_id"], 0) + tok
        elif e["action"] == "gate.applied":
            oid = str(e["object_id"] or "")
            applied_counts[oid] = applied_counts.get(oid, 0) + 1
            extra = safe_int(detail_obj.get("extra_tokens", 0), 0)
            try:
                gid = int(oid)
            except ValueError:
                gid = -1
            grow = gate_rows.get(gid)
            tscope = detail_obj.get("task")
            if grow is not None and grow["task_id"] == "global":
                applied_extra_total += extra
            elif grow is not None and grow["task_id"] == tscope and tscope in ev_task_budget:
                ev_task_budget[tscope] += extra

    tasks = conn.execute("SELECT * FROM tasks").fetchall()
    for t in tasks:
        if t["state"] not in STATES:
            problems.append(f"task {t['id']}: unknown state {t['state']}")
        if t["state"] == "done":
            if not (t["evidence"] or "").strip():
                problems.append(f"task {t['id']}: done without evidence")
            if t["lease_until"] is not None:
                problems.append(f"task {t['id']}: done with an active lease")
            if not t["owner"]:
                problems.append(f"task {t['id']}: done without a recorded owner")
            ev = conn.execute(
                "SELECT actor FROM events WHERE action='task.completed' AND object_id=? ORDER BY seq DESC LIMIT 1",
                (t["id"],),
            ).fetchone()
            if ev is None:
                problems.append(f"task {t['id']}: done without a task.completed event")
            elif ev["actor"] != t["owner"]:
                problems.append(f"task {t['id']}: task.completed actor {ev['actor']} != owner {t['owner']}")
        elif t["state"] in ("claimed", "in_progress"):
            if not t["owner"] or t["lease_until"] is None:
                problems.append(f"task {t['id']}: active claim without owner/lease")
        else:
            if t["owner"] is not None or t["lease_until"] is not None:
                problems.append(f"task {t['id']}: {t['state']} task still has owner/lease")
        if t["lease_until"] is not None and (not isinstance(t["lease_until"], (int, float)) or not math.isfinite(float(t["lease_until"]))):
            problems.append(f"task {t['id']}: lease_until is not a finite number")
        if safe_int(t["budget_tokens"], 0) <= 0:
            problems.append(f"task {t['id']}: invalid budget")
        usage_sum = sum(int(r["tokens"]) for r in conn.execute("SELECT tokens FROM usage WHERE task_id=?", (t["id"],)).fetchall())
        if safe_int(t["spent_tokens"], 0) != safe_int(usage_sum, 0):
            problems.append(f"task {t['id']}: spent_tokens {t['spent_tokens']} != usage sum {int(usage_sum)}")
        if safe_int(t["spent_tokens"], 0) != safe_int(ev_task_usage.get(t["id"], 0), 0):
            problems.append(f"task {t['id']}: spent_tokens {t['spent_tokens']} != event-derived usage {int(ev_task_usage.get(t['id'], 0))}")
        if t["id"] not in ev_task_budget:
            problems.append(f"task {t['id']}: no task.added event for this task")
        elif safe_int(t["budget_tokens"], 0) != safe_int(ev_task_budget[t["id"]], 0):
            problems.append(f"task {t['id']}: budget_tokens {t['budget_tokens']} != event-derived budget {safe_int(ev_task_budget[t['id']], 0)}")

    task_map = {t["id"]: t for t in tasks}
    for d in conn.execute("SELECT task_id, depends_on FROM task_deps ORDER BY task_id, depends_on").fetchall():
        if d["task_id"] not in task_map:
            problems.append(f"task_deps: row for unknown task {d['task_id']}")
        if d["depends_on"] not in task_map:
            problems.append(f"task_deps: {d['task_id']} depends on unknown task {d['depends_on']}")
    for t in tasks:
        if t["state"] == "done":
            unfinished = conn.execute(
                "SELECT d.depends_on FROM task_deps d JOIN tasks x ON x.id=d.depends_on "
                "WHERE d.task_id=? AND x.state!='done' ORDER BY d.depends_on", (t["id"],)
            ).fetchall()
            if unfinished:
                problems.append(f"task {t['id']}: done but depends on unfinished task(s): "
                                + ", ".join(r["depends_on"] for r in unfinished))

    used_total = sum(int(r["tokens"]) for r in conn.execute("SELECT tokens FROM usage").fetchall())
    if used_total != ev_total_usage:
        problems.append(f"usage total {used_total} != event-derived total {ev_total_usage}")
    cap_raw = meta.get("total_budget_tokens", "0")
    cap = safe_int(cap_raw, -1)
    if cap < 0:
        problems.append(f"meta.total_budget_tokens is not a valid non-negative integer: {cap_raw!r}")
    expected_cap = init_total_budget + (applied_extra_total if init_total_budget > 0 else 0)
    if cap != expected_cap:
        problems.append(f"total_budget_tokens {cap} != event-derived budget {expected_cap}")
    if cap > 0 and used_total > cap:
        problems.append(f"usage {used_total} exceeds total budget {cap}")

    for m in conn.execute("SELECT * FROM memories").fetchall():
        if m["status"] == "verified":
            if not m["verified_by"]:
                problems.append(f"memory {m['key']}: verified without verifier")
            if m["review_after"] is None:
                problems.append(f"memory {m['key']}: verified without review_after")
            elif not isinstance(m["review_after"], (int, float)) or not math.isfinite(float(m["review_after"])):
                problems.append(f"memory {m['key']}: review_after is not a finite number")
            if m["verified_by"] == m["created_by"]:
                problems.append(f"memory {m['key']}: self-verified")
    for e in rows:
        if e["action"] in ("gate.decided", "gate.applied"):
            try:
                gid = int(str(e["object_id"]))
            except (TypeError, ValueError):
                problems.append(f"event #{e['seq']}: {e['action']} has a non-numeric gate id")
                continue
            if gid not in gate_rows:
                problems.append(f"event #{e['seq']}: {e['action']} references missing gate_decisions row #{gid}")
    for g in gate_rows.values():
        if g["task_id"] != "global" and g["task_id"] not in task_map:
            problems.append(f"gate #{g['id']}: task_id {g['task_id']!r} is neither global nor a known task")
        decided_rows = conn.execute(
            "SELECT detail FROM events WHERE action='gate.decided' AND object_id=? ORDER BY seq", (str(g["id"]),)
        ).fetchall()
        if decided_rows:
            try:
                dd = json.loads(decided_rows[-1]["detail"]) if decided_rows[-1]["detail"] else {}
            except (json.JSONDecodeError, TypeError):
                dd = {}
            if not isinstance(dd, dict):
                dd = {}
            if dd.get("task") != g["task_id"]:
                problems.append(f"gate #{g['id']}: task_id {g['task_id']!r} != gate.decided task {dd.get('task')!r}")
            if dd.get("approver") != g["approver"]:
                problems.append(f"gate #{g['id']}: approver {g['approver']!r} != gate.decided approver {dd.get('approver')!r}")
            if dd.get("gate") != g["gate"]:
                problems.append(f"gate #{g['id']}: gate {g['gate']!r} != gate.decided gate {dd.get('gate')!r}")
            if safe_int(dd.get("extra_tokens", 0), -1) != safe_int(g["extra_tokens"], -2):
                problems.append(f"gate #{g['id']}: extra_tokens {g['extra_tokens']} != gate.decided extra_tokens {dd.get('extra_tokens')!r}")
            if dd.get("record") != g["record"]:
                problems.append(f"gate #{g['id']}: record {g['record']!r} != gate.decided record {dd.get('record')!r}")
            if (dd.get("reason") or "") != (g["reason"] or ""):
                problems.append(f"gate #{g['id']}: reason differs from gate.decided event")
        if len(decided_rows) != 1:
            problems.append(f"gate #{g['id']}: expected exactly one gate.decided event, found {len(decided_rows)}")
        if g["used"]:
            applied_rows = conn.execute(
                "SELECT actor, detail FROM events WHERE action='gate.applied' AND object_id=? ORDER BY seq", (str(g["id"]),)
            ).fetchall()
            if applied_rows:
                if applied_rows[-1]["actor"] != g["used_by"]:
                    problems.append(f"gate #{g['id']}: used_by {g['used_by']!r} != gate.applied actor {applied_rows[-1]['actor']!r}")
        if not g["approver"] or not g["record"]:
            problems.append(f"gate #{g['id']}: missing approver or record")
        if safe_int(g["extra_tokens"], -1) < 0:
            problems.append(f"gate #{g['id']}: extra_tokens is not a valid non-negative integer")
        elif g["gate"] == "budget_overrun" and safe_int(g["extra_tokens"], 0) <= 0:
            problems.append(f"gate #{g['id']}: budget gate without extra_tokens")
        if g["used"]:
            if not g["used_by"] or g["used_by"] == g["approver"]:
                problems.append(f"gate #{g['id']}: used by missing or same approver")
        decided = conn.execute("SELECT 1 FROM events WHERE action='gate.decided' AND object_id=?", (str(g["id"]),)).fetchone()
        if not decided:
            problems.append(f"gate #{g['id']}: no gate.decided event")
        want_applied = 1 if g["used"] else 0
        got_applied = int(applied_counts.get(str(g["id"]), 0))
        if got_applied != want_applied:
            problems.append(f"gate #{g['id']}: used={g['used']} but {got_applied} gate.applied events")
    conn.execute("ROLLBACK")
    conn.close()
    if test_clock():
        print("note: LEDGER_TEST_CLOCK=1 is set; future-timestamp check is skipped (never set it in production)",
              file=sys.stderr)
    if problems:
        print("INTEGRITY FAILED", file=sys.stderr)
        for p in problems:
            print(" - " + p, file=sys.stderr)
        return 4
    print(f"OK events={len(rows)} tasks={len(tasks)} integrity=hash-chain+state-invariants")
    return 0


def add_db(p: argparse.ArgumentParser) -> None:
    p.add_argument("--db", required=True, help="path to the SQLite ledger file")
    p.add_argument("--now", type=float, default=None,
                   help="test clock override (seconds); accepted only when LEDGER_TEST_CLOCK=1")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="ledger.py",
        description="Local stigmergy ledger: task claims, shared memory, gate decisions and a hash-chained audit log.",
        epilog="Exit codes: 0 ok, 2 validation, 3 conflict, 4 integrity, 5 gate required.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="create a new ledger")
    add_db(p)
    p.add_argument("--policy", default=None, help="JSON policy file with default lease/budget/review settings")
    p.add_argument("--total-budget", type=int, default=None, help="optional total token ceiling (0 = no global cap)")
    p.add_argument("--force", action="store_true", help="recreate an existing database (destructive)")
    p.add_argument("--confirm-erase-audit-log", action="store_true", help="required with --force")
    p.add_argument("--backup", default=None, help="copy the existing database here before --force removes it")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("add-task", help="add an open task")
    add_db(p)
    p.add_argument("--id", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--done-when", required=True, help="verifiable completion condition")
    p.add_argument("--budget", type=int, default=None, help="token budget for this task (default: policy)")
    p.add_argument("--depends-on", default="", help="comma-separated task ids that must be done first")
    p.add_argument("--priority", type=int, default=2)
    p.add_argument("--actor", default="lead")
    p.set_defaults(func=cmd_add_task)

    p = sub.add_parser("list", help="list tasks")
    add_db(p)
    p.add_argument("--state", choices=STATES, default=None)
    p.add_argument("--ready", action="store_true", help="only open tasks whose dependencies are all done")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("claim", help="claim a task with a lease (compare-and-set); budget overruns need a gate ref")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--agent", required=True)
    p.add_argument("--lease", type=float, default=None, help="lease seconds (default: policy)")
    p.add_argument("--tokens-estimate", type=int, default=None)
    p.add_argument("--gate-ref", default=None, help="decision id(s) from `decide --gate budget_overrun`; comma-separate task and global decisions")
    p.set_defaults(func=cmd_claim)

    p = sub.add_parser("decide", help="record an explicit top-down gate decision")
    add_db(p)
    p.add_argument("--gate", required=True, choices=GATE_TYPES)
    p.add_argument("--by", required=True, help="approver name/role (self-reported)")
    p.add_argument("--record", required=True, help="where the decision is recorded: ADR, ticket, message id")
    p.add_argument("--task", default="global", help="task id affected, or global")
    p.add_argument("--extra-tokens", type=int, default=0, help="additional tokens granted (required for budget_overrun)")
    p.add_argument("--reason", default="")
    p.set_defaults(func=cmd_decide)

    p = sub.add_parser("start", help="mark a claimed task in_progress")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--agent", required=True)
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("heartbeat", help="extend a live lease")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--agent", required=True)
    p.add_argument("--lease", type=float, default=None)
    p.set_defaults(func=cmd_heartbeat)

    p = sub.add_parser("reap", help="return expired leases to open")
    add_db(p)
    p.set_defaults(func=cmd_reap)

    p = sub.add_parser("release", help="release a claim back to open")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--agent", required=True)
    p.add_argument("--reason", default="")
    p.set_defaults(func=cmd_release)

    p = sub.add_parser("block", help="mark a task blocked and release its lease")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--agent", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_block)

    p = sub.add_parser("unblock", help="return a blocked task to open (a different actor than the blocker)")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--actor", required=True)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_unblock)

    p = sub.add_parser("cancel", help="cancel an open/blocked task (owner may cancel their active task)")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--actor", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_cancel)

    p = sub.add_parser("complete", help="complete a task with evidence; budget overruns need a gate ref")
    add_db(p)
    p.add_argument("--task", required=True)
    p.add_argument("--agent", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--tokens-used", type=int, default=0)
    p.add_argument("--gate-ref", default=None, help="decision id(s) from `decide --gate budget_overrun`; comma-separate task and global decisions")
    p.set_defaults(func=cmd_complete)

    p = sub.add_parser("record-usage", help="record token usage (task usage requires the live owner)")
    add_db(p)
    p.add_argument("--agent", required=True)
    p.add_argument("--tokens", type=int, required=True)
    p.add_argument("--task", default=None)
    p.add_argument("--note", default="")
    p.add_argument("--gate-ref", default=None)
    p.set_defaults(func=cmd_usage)

    p = sub.add_parser("add-memory", help="propose a shared memory entry")
    add_db(p)
    p.add_argument("--key", required=True)
    p.add_argument("--content", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--by", required=True)
    p.add_argument("--scope", default="project")
    p.add_argument("--review-after-days", type=float, default=None)
    p.set_defaults(func=cmd_add_memory)

    p = sub.add_parser("verify-memory", help="verify a proposed memory, or renew an expired one (not the author)")
    add_db(p)
    p.add_argument("--key", required=True)
    p.add_argument("--by", required=True)
    p.add_argument("--review-after-days", type=float, default=None)
    p.set_defaults(func=cmd_verify_memory)

    p = sub.add_parser("deprecate-memory", help="deprecate a memory entry")
    add_db(p)
    p.add_argument("--key", required=True)
    p.add_argument("--by", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_deprecate_memory)

    p = sub.add_parser("list-memory", help="list shared memory entries with effective status")
    add_db(p)
    p.add_argument("--status", choices=EFFECTIVE_MEM_STATES, default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list_memory)

    p = sub.add_parser("log", help="append a custom audit event (reserved ledger action prefixes are refused)")
    add_db(p)
    p.add_argument("--actor", required=True)
    p.add_argument("--action", required=True)
    p.add_argument("--object-type", default="")
    p.add_argument("--object-id", default="")
    p.add_argument("--detail", default="")
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("events", help="show audit events")
    add_db(p)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_events)

    p = sub.add_parser("export", help="export tasks, memory, usage, gates and events")
    add_db(p)
    p.add_argument("--format", choices=("json", "md"), default="md")
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("verify", help="verify hash chain, task/memory/usage invariants and gate decisions")
    add_db(p)
    p.set_defaults(func=cmd_verify)

    return ap


def main(argv: Iterable[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(list(argv) if argv is not None else None)
    try:
        if getattr(args, "now", None) is not None:
            if not test_clock():
                die(2, "--now is a test hook and requires LEDGER_TEST_CLOCK=1 in the environment")
            if not math.isfinite(float(args.now)):
                die(2, "--now must be a finite number")
        return int(args.func(args))
    except Exit as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        return exc.code
    except KeyboardInterrupt:
        return 130
    except (sqlite3.Error, OSError, ValueError, TypeError, OverflowError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
