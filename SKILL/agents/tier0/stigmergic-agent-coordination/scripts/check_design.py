#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mechanical review of a stigmergic coordination design (JSON).

Usage:
    python scripts/check_design.py examples/designs/good.json
    python scripts/check_design.py examples/designs/bad-group-chat.json --json

Exit codes:
    0  no errors (warnings may be printed)
    1  at least one error (or a warning with --strict)
    2  the file could not be read, is not valid JSON, or the root is not an object
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REQUIRED_GATES = ("ambiguous_goal", "tradeoff", "budget_overrun", "conflict", "final_acceptance")
RECOMMENDED_GATES = ("permission", "external_write")
TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
CHAT_TOKENS = {"chat", "slack", "discord", "wechat", "feishu", "qq", "message_board", "messages",
               "im", "meeting", "meeting_notes", "teams", "telegram", "whatsapp", "messenger"}
VAGUE_DONE = {"写完", "完成", "功能完成", "基本可用", "大概做完了", "讨论通过", "差不多好了",
              "已处理", "ok", "done", "finished", "tested", "大概完成", "写好了",
              "文档写完", "代码写完", "做完了", "开发完成", "测试通过"}


CHAT_WORDS_CN = ("群聊", "聊天", "微信", "企业微信", "飞书", "钉钉", "QQ群", "微信群", "公众号")


def chat_like(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    low = value.strip().lower()
    if any(w in value for w in CHAT_WORDS_CN):
        return True
    tokens = {t for t in re.split(r"[^a-z]+", low) if t}
    norm = low.replace("_", "").replace("-", "").replace(" ", "")
    if norm in ("messageboard", "groupchat", "meetingnotes"):
        return True
    return bool(tokens & CHAT_TOKENS) or "chat" in low


def chat_target(value: Any) -> bool:
    """True only when a value names a chat destination, not e.g. a path containing 'channel'."""
    if not isinstance(value, str):
        return False
    if any(w in value for w in CHAT_WORDS_CN):
        return True
    low = value.strip().lower()
    if low in CHAT_TOKENS:
        return True
    return low.startswith(("#", "chat:", "slack:", "discord:", "wechat:", "feishu:", "qq:"))


class Report:
    def __init__(self) -> None:
        self.errors: list[dict[str, str]] = []
        self.warnings: list[dict[str, str]] = []

    def error(self, code: str, path: str, message: str) -> None:
        self.errors.append({"code": code, "path": path, "message": message})

    def warn(self, code: str, path: str, message: str) -> None:
        self.warnings.append({"code": code, "path": path, "message": message})


def nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def fields_of(spec: dict, name: str) -> list[str]:
    f = spec.get("fields")
    if isinstance(f, list) and all(isinstance(x, str) for x in f):
        return [x.strip() for x in f]
    return []


def check_design(design: Any) -> Report:
    rep = Report()
    if not isinstance(design, dict):
        rep.error("root_not_object", "$", "the design must be a JSON object")
        return rep

    for key in ("title", "goal", "mode", "surfaces", "tasks", "escalation", "memory_rule", "budget_total_tokens"):
        if key not in design:
            rep.error("missing_field", f"$.{key}", f"required field `{key}` is missing")

    if "goal" in design and not nonempty_str(design.get("goal")):
        rep.error("empty_goal", "$.goal", "goal must be a non-empty string")

    mode = design.get("mode")
    if "mode" in design and mode not in ("stigmergic", "topdown", "hybrid"):
        rep.error("bad_mode", "$.mode", "mode must be stigmergic, topdown or hybrid; "
                                      "a group chat is not a coordination mode here")
    if mode == "hybrid":
        rep.warn("hybrid_mode", "$.mode", "name which decisions are top-down and which are traces; "
                                          "otherwise hybrid becomes an excuse for both")

    # ---- surfaces ---------------------------------------------------------
    surfaces = design.get("surfaces")
    if not isinstance(surfaces, dict):
        rep.error("bad_surfaces", "$.surfaces", "surfaces must be an object with ledger, memory and audit_log")
    else:
        for name in ("ledger", "memory", "audit_log"):
            if name not in surfaces:
                rep.error("missing_surface", f"$.surfaces.{name}", f"shared {name} surface is not declared")
            elif not isinstance(surfaces[name], dict) or not surfaces[name]:
                rep.error("empty_surface", f"$.surfaces.{name}", f"{name} surface must be a non-empty object")
        for name, spec in surfaces.items():
            if not isinstance(spec, dict):
                rep.error("bad_surface", f"$.surfaces.{name}", "surface must be a non-empty object")
                continue
            kind = spec.get("kind", "")
            if chat_like(kind) or chat_like(spec.get("source_of_truth", "")) or chat_like(spec.get("medium", "")):
                rep.error("chat_medium", f"$.surfaces.{name}.kind",
                          "a chat room/IM is not a shared state medium: use a ledger, table or append-only log")
            sot = spec.get("source_of_truth", "")
            if chat_like(sot):
                rep.error("chat_source_of_truth", f"$.surfaces.{name}.source_of_truth",
                          "chat cannot be the source of truth; store state in the declared shared medium")
            for bad_key, val in spec.items():
                key_tokens = {t for t in re.split(r"[^a-z]+", str(bad_key).lower()) if t}
                if (key_tokens & {"chat", "slack", "discord", "broadcast", "wechat", "feishu", "qq", "messages", "group", "channel", "im", "meeting"}
                        or any(w in str(bad_key) for w in CHAT_WORDS_CN)):
                    rep.error("chat_field", f"$.surfaces.{name}.{bad_key}", "chat-style fields do not belong in a shared record")
                if isinstance(val, str) and chat_target(val):
                    rep.error("chat_value", f"$.surfaces.{name}.{bad_key}", "a chat target cannot replace the shared medium")
            if name == "ledger":
                f = fields_of(spec, name)
                need = {"state", "owner", "budget_tokens", "evidence"}
                missing = sorted(need - set(f))
                if missing:
                    rep.error("ledger_fields", f"$.surfaces.ledger.fields",
                              "ledger fields must include " + ", ".join(missing))
            if name == "memory":
                f = fields_of(spec, name)
                need = {"status", "source", "verified_by", "review_after"}
                missing = sorted(need - set(f))
                if missing:
                    rep.error("memory_fields", f"$.surfaces.memory.fields",
                              "memory fields must include " + ", ".join(missing))
            if name == "audit_log":
                f = fields_of(spec, name)
                missing = sorted({"prev_hash", "hash"} - set(f))
                if missing or spec.get("append_only") is not True:
                    rep.error("audit_log_hash_chain", f"$.surfaces.audit_log",
                              "audit_log must set append_only=true and include prev_hash and hash fields")

    # ---- memory rule ------------------------------------------------------
    mr = design.get("memory_rule")
    if isinstance(mr, dict):
        if mr.get("verified_by") != "not_author":
            rep.error("memory_verification", "$.memory_rule.verified_by",
                      "verified_by must be `not_author` (a memory author cannot verify their own rule)")
        days = mr.get("review_after_days")
        bad_days = (not isinstance(days, (int, float)) or isinstance(days, bool) or days <= 0 or days > 36500
                    or (isinstance(days, float) and not math.isfinite(days)))
        if bad_days:
            rep.error("memory_review_window", "$.memory_rule.review_after_days",
                      "review_after_days must be a finite number between 0 and 36500")
    elif "memory_rule" in design:
        rep.error("bad_memory_rule", "$.memory_rule",
                  "memory_rule must be an object with verified_by and review_after_days")

    # ---- tasks ------------------------------------------------------------
    tasks = design.get("tasks")
    ids: list[str] = []
    task_budget_sum = 0
    if not isinstance(tasks, list) or not tasks:
        rep.error("no_tasks", "$.tasks", "declare at least one task")
        tasks = []
    for i, task in enumerate(tasks):
        p = f"$.tasks[{i}]"
        if not isinstance(task, dict):
            rep.error("bad_task", p, "task must be an object")
            continue
        tid = task.get("id")
        if not nonempty_str(tid):
            rep.error("task_id", f"{p}.id", "task id must be a non-empty string")
        elif not TASK_ID_RE.match(tid):
            rep.error("task_id_format", f"{p}.id", f"task id must match {TASK_ID_RE.pattern}")
        elif tid in ids:
            rep.error("duplicate_task_id", f"{p}.id", f"duplicate task id {tid!r}")
        else:
            ids.append(tid)
        if not nonempty_str(task.get("title")):
            rep.error("task_title", f"{p}.title", "task title must be a non-empty string")
        dw = task.get("done_when")
        if not nonempty_str(dw):
            rep.error("task_done_when", f"{p}.done_when", "done_when must be a verifiable, non-empty condition")
        elif dw.strip().lower() in VAGUE_DONE or len(dw.strip()) < (
                4 if any("一" <= ch <= "鿿" for ch in dw) else 6):
            rep.error("vague_done_when", f"{p}.done_when",
                      "done_when is too vague to verify; name the artifact, command, test or named reviewer")
        ver = task.get("verification")
        if not isinstance(ver, dict):
            rep.error("missing_verification", f"{p}.verification",
                      "declare how completion is verified: {check, evidence, reviewer}")
        else:
            for sub in ("check", "evidence", "reviewer"):
                if not nonempty_str(ver.get(sub)):
                    rep.error("verification_field", f"{p}.verification.{sub}",
                              f"verification.{sub} must be a non-empty string")
            if nonempty_str(ver.get("reviewer")) and str(ver.get("reviewer")).strip().lower() in (
                    "owner", "self", "author", "executor"):
                rep.error("verification_reviewer", f"{p}.verification.reviewer",
                          "the completion reviewer must not be the executor (use a named role or `non_author`)")
        b = task.get("budget_tokens")
        if not is_int(b) or b <= 0 or b > 10**12:
            rep.error("task_budget", f"{p}.budget_tokens", "budget_tokens must be an integer between 1 and 10^12")
        else:
            task_budget_sum += b
        for bad_key, val in task.items():
            if (any(tok in str(bad_key).lower() for tok in ("chat", "slack", "discord", "broadcast"))
                    or any(w in str(bad_key) for w in CHAT_WORDS_CN)):
                rep.error("chat_field_in_task", f"{p}.{bad_key}", "tasks coordinate through state, not chat broadcasts")
            if isinstance(val, str) and chat_like(val) and bad_key in ("medium", "source_of_truth"):
                rep.error("chat_field_in_task", f"{p}.{bad_key}", "tasks coordinate through state, not chat broadcasts")

    known = set(ids)
    graph: dict[str, list[str]] = {}
    for i, task in enumerate(tasks):
        if not isinstance(task, dict) or not isinstance(task.get("id"), str):
            continue
        deps = task.get("depends_on", [])
        if deps is None:
            deps = []
        if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
            rep.error("bad_depends_on", f"$.tasks[{i}].depends_on", "depends_on must be a list of task ids")
            continue
        graph[task["id"]] = deps
        seen_deps: set[str] = set()
        for d in deps:
            if d in seen_deps:
                rep.error("duplicate_dependency", f"$.tasks[{i}].depends_on", f"duplicate dependency {d!r}")
            seen_deps.add(d)
            if d not in known:
                rep.error("unknown_dependency", f"$.tasks[{i}].depends_on", f"unknown dependency {d!r}")
            if d == task["id"]:
                rep.error("self_dependency", f"$.tasks[{i}].depends_on", "a task cannot depend on itself")

    state: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if nxt not in graph:
                continue
            if state.get(nxt, 0) == 1:
                cycle = " -> ".join(stack[stack.index(nxt):] + [nxt])
                rep.error("dependency_cycle", "$.tasks", f"dependency cycle: {cycle}")
            elif state.get(nxt, 0) == 0:
                visit(nxt, stack)
        stack.pop()
        state[node] = 2

    for node in graph:
        if state.get(node, 0) == 0:
            visit(node, [])

    total = design.get("budget_total_tokens")
    if "budget_total_tokens" in design:
        if not is_int(total) or total <= 0 or total > 10**12:
            rep.error("total_budget", "$.budget_total_tokens", "budget_total_tokens must be an integer between 1 and 10^12")
        elif tasks and task_budget_sum > total:
            rep.error("budget_sum_exceeds_total", "$.budget_total_tokens",
                      f"phase budgets sum to {task_budget_sum}, above the total cap {total}")
        elif tasks and task_budget_sum * 10 > total * 9:
            rep.warn("budget_headroom", "$.budget_total_tokens",
                     f"phase budgets use {task_budget_sum}/{total}; leave headroom for integration and review")

    # ---- escalation gates -------------------------------------------------
    esc = design.get("escalation")
    if not isinstance(esc, list) or not esc:
        rep.error("no_escalation", "$.escalation", "declare at least the five required top-down gates")
        esc = []
    seen: list[str] = []
    for i, gate in enumerate(esc):
        p = f"$.escalation[{i}]"
        if not isinstance(gate, dict):
            rep.error("bad_gate", p, "gate must be an object")
            continue
        trig = gate.get("trigger")
        if not nonempty_str(trig):
            rep.error("gate_trigger", f"{p}.trigger", "gate trigger is missing")
            continue
        seen.append(trig)
        for field in ("to", "when", "decision_record"):
            if not nonempty_str(gate.get(field)):
                rep.error("gate_field", f"{p}.{field}", f"gate `{trig}` needs a non-empty {field}")
    for trig in REQUIRED_GATES:
        if trig not in seen:
            rep.error("missing_gate", "$.escalation", f"required top-down gate `{trig}` is not declared")
    for trig in RECOMMENDED_GATES:
        if trig not in seen:
            rep.warn("recommended_gate", "$.escalation", f"consider declaring the `{trig}` gate")

    # ---- parallelism & sensors -------------------------------------------
    if len(tasks) > 1:
        ow = design.get("one_writer_per")
        if not isinstance(ow, list) or not [x for x in ow if nonempty_str(x)]:
            rep.warn("one_writer_missing", "$.one_writer_per",
                     "multiple tasks declared; list the files/interfaces that must stay single-writer")
    sensors = design.get("sensors")
    if not isinstance(sensors, list) or not sensors:
        rep.warn("no_sensors", "$.sensors", "declare deterministic triggers that wake the next agent")
    else:
        for i, sensor in enumerate(sensors):
            if not isinstance(sensor, dict) or not nonempty_str(sensor.get("name")) or not nonempty_str(sensor.get("checks")):
                rep.error("bad_sensor", f"$.sensors[{i}]", "each sensor needs name and checks")

    return rep


def main() -> int:
    ap = argparse.ArgumentParser(description="Check a stigmergic coordination design (JSON).")
    ap.add_argument("design", help="path to the design JSON file")
    ap.add_argument("--json", action="store_true", help="print a JSON report")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    args = ap.parse_args()
    try:
        with open(args.design, "r", encoding="utf-8") as fh:
            design = json.load(fh)
    except OSError as exc:
        print(f"error: cannot read {args.design}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON in {args.design}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(design, dict):
        print("error: the design root must be a JSON object", file=sys.stderr)
        return 2
    try:
        rep = check_design(design)
    except (ValueError, TypeError, OverflowError) as exc:
        print(f"error: invalid design value: {exc}", file=sys.stderr)
        return 2
    failed = bool(rep.errors) or (args.strict and bool(rep.warnings))
    if args.json:
        print(json.dumps({"ok": not failed, "errors": rep.errors, "warnings": rep.warnings},
                         ensure_ascii=False, indent=2))
    else:
        for e in rep.errors:
            print(f"ERROR [{e['code']}] {e['path']}: {e['message']}")
        for w in rep.warnings:
            print(f"WARN  [{w['code']}] {w['path']}: {w['message']}")
        status = "FAIL" if failed else "PASS"
        print(f"{status}: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
