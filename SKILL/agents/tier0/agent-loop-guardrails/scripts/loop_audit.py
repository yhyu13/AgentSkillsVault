#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit, rank, and decide for an autonomous coding-agent loop.

Distilled from Duolingo's iOS unit-test pipeline (AI Engineer Code Summit 2026):
Identify -> Write -> Verify -> Resolve -> Iterate.

Subcommands:
    python loop_audit.py audit  <spec.json> [--json]
    python loop_audit.py rank   <spec.json> <candidates.json> [--today YYYY-MM-DD] [--json]
    python loop_audit.py decide <spec.json> <pr_state.json> [--json]
    python loop_audit.py template [out.json]

Exit codes:
    0  PASS / success
    1  FAIL (audit) or no rule matched (decide)
    2  usage / invalid input
"""
import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

REQUIRED_STAGES = ["identify", "write", "verify", "resolve", "iterate"]
KNOWN_ACTIONS = {"close", "skip", "assign_reviewer", "fix_ci", "apply_pre_commit", "cooldown"}
UNASSIGNED = ("", "none", "unassigned", "false", "null")


class InputError(Exception):
    pass


def num(value, name):
    if value is None:
        return 0.0
    if isinstance(value, bool):
        raise InputError("invalid numeric value for %s: %r" % (name, value))
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise InputError("invalid numeric value for %s: %r" % (name, value))
    if out != out or out in (float("inf"), float("-inf")):
        raise InputError("invalid numeric value for %s: %r" % (name, value))
    return out


def as_int(value, name, minimum=None):
    number = num(value, name)
    if number != int(number):
        raise InputError("%s must be an integer" % name)
    out = int(number)
    if minimum is not None and out < minimum:
        raise InputError("%s must be >= %d" % (name, minimum))
    return out


def as_bool(value, name):
    if isinstance(value, bool):
        return value
    raise InputError("%s must be a boolean" % name)


def state_bool(value, name):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "yes", "1"):
            return True
        if text in ("false", "no", "0", ""):
            return False
    raise InputError("%s must be a boolean" % name)


def as_dict(value, name):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise InputError("%s must be an object" % name)
    return value


def as_list(value, name):
    if value is None:
        return []
    if not isinstance(value, list):
        raise InputError("%s must be a list" % name)
    return value


def default_spec():
    return {
        "name": "duolingo-ios-tests",
        "source": "How AI Agents Shipped over 200k Lines of Tests on a 1.8M Line codebase (Kush Agrawal, Duolingo)",
        "stages": list(REQUIRED_STAGES),
        "trigger": {
            "label": "trigger:write-tests",
            "generated_label": "generated-test",
            "draft_pr": True,
            "pr_comment_links_source": True,
        },
        "scoring": {
            "file_type": {"weight": 2.5, "preferred": ["ViewModel", "Repository", "DataSource"]},
            "coverage_gap": {"weight": 0.5},
            "size": {"weight": -0.3},
            "module_priority": {"weight": 0.5,
                                "priorities": {"Feature": 1.0, "Legacy": 1.0, "Core": 0.3}},
        },
        "filters": {
            "skip_open_pr": True,
            "skip_existing_test": True,
            "cooldown_days": 30,
            "top_n": 5,
            "exclude_file_types": ["View"],
        },
        "lifecycle": {
            "stale_days": 14,
            "max_retries": 5,
            "reviewer_assignment": "git_blame_top_contributor",
            "rules": [
                {"when": {"merge_conflict": True}, "action": "close", "cooldown": False},
                {"when": {"age_days_gt": 14}, "action": "close", "cooldown": True},
                {"when": {"ci": "pending"}, "action": "skip"},
                {"when": {"reviewer_decision": "rejected"}, "action": "cooldown", "cooldown": True},
                {"when": {"pre_commit": "failed"}, "action": "apply_pre_commit"},
                {"when": {"ci": "red", "retries_gte": 5}, "action": "close", "cooldown": True},
                {"when": {"ci": "red"}, "action": "fix_ci"},
                {"when": {"ci": "green", "reviewer": "none"}, "action": "assign_reviewer", "auto_merge": True},
                {"when": {"ci": "green", "reviewer": "assigned"}, "action": "skip"},
            ],
        },
        "guardrails": {
            "rule_based_filter": True,
            "bot_comment_resolver": True,
            "llm_judge": True,
            "scope_limit": True,
            "ci_autofix_scope": "test_only",
            "max_retries": 5,
            "cooldown_days": 30,
        },
        "state_store": {
            "type": "s3-json",
            "per_file": True,
            "per_pr": True,
            "tracks": ["prs", "retries", "actions", "cooldown_until"],
        },
    }


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError("cannot read JSON %s: %s" % (path, exc))


def _cond_match(when, state):
    if not isinstance(when, dict):
        return False
    for key, want in when.items():
        if key == "merge_conflict":
            if state_bool(state.get("merge_conflict", False), "state.merge_conflict") != as_bool(want, "rule.merge_conflict"):
                return False
        elif key == "age_days_gte":
            if num(state.get("age_days", 0), "state.age_days") < num(want, "rule.age_days_gte"):
                return False
        elif key == "age_days_gt":
            if num(state.get("age_days", 0), "state.age_days") <= num(want, "rule.age_days_gt"):
                return False
        elif key == "retries_gte":
            if num(state.get("retries", 0), "state.retries") < num(want, "rule.retries_gte"):
                return False
        elif key == "ci":
            if str(state.get("ci", "")).strip().lower() != str(want).strip().lower():
                return False
        elif key == "reviewer":
            raw = state.get("reviewer")
            text = "" if raw is None else str(raw).strip().lower()
            target = str(want).strip().lower()
            if target in ("assigned", "none", "unassigned"):
                assigned = text not in UNASSIGNED
                if assigned != (target == "assigned"):
                    return False
            else:
                if text != target:
                    return False
        elif key == "pre_commit":
            if str(state.get("pre_commit", "ok")).strip().lower() != str(want).strip().lower():
                return False
        elif key == "reviewer_decision":
            if str(state.get("reviewer_decision", "pending")).strip().lower() != str(want).strip().lower():
                return False
        else:
            if state.get(key) != want:
                return False
    return True


def decide(spec, state):
    spec = as_dict(spec, "spec")
    state = as_dict(state, "state")
    lifecycle = as_dict(spec.get("lifecycle"), "lifecycle")
    rules = as_list(lifecycle.get("rules"), "lifecycle.rules")
    guardrails = as_dict(spec.get("guardrails"), "guardrails")
    filters = as_dict(spec.get("filters"), "filters")
    cooldown_days = guardrails.get("cooldown_days")
    if cooldown_days is None:
        cooldown_days = filters.get("cooldown_days")
    if cooldown_days is None:
        cooldown_days = 30
    cooldown_days = as_int(cooldown_days, "cooldown_days", 1)
    validated = []
    for idx, rule in enumerate(rules):
        rule = as_dict(rule, "lifecycle.rules[%d]" % idx)
        when = rule.get("when")
        if not isinstance(when, dict) or not when:
            raise InputError("lifecycle.rules[%d].when must be a non-empty object" % idx)
        action = rule.get("action")
        if not isinstance(action, str) or action not in KNOWN_ACTIONS:
            raise InputError("lifecycle.rules[%d].action must be one of %s" % (idx, ", ".join(sorted(KNOWN_ACTIONS))))
        if "cooldown" in rule:
            as_bool(rule["cooldown"], "lifecycle.rules[%d].cooldown" % idx)
        if "auto_merge" in rule:
            as_bool(rule["auto_merge"], "lifecycle.rules[%d].auto_merge" % idx)
        validated.append((idx, rule, when, action))
    for idx, rule, when, action in validated:
        if _cond_match(when, state):
            out = {"action": action, "rule_index": idx, "when": when}
            if as_bool(rule.get("cooldown", False), "lifecycle.rules[%d].cooldown" % idx):
                out["cooldown_days"] = as_int(cooldown_days, "cooldown_days", 1)
            if "auto_merge" in rule:
                out["auto_merge"] = as_bool(rule["auto_merge"], "lifecycle.rules[%d].auto_merge" % idx)
            return out
    return None


def score_candidate(spec, cand):
    spec = as_dict(spec, "spec")
    cand = as_dict(cand, "candidate")
    scoring = as_dict(spec.get("scoring"), "scoring")
    weights = {}
    for key in ("file_type", "coverage_gap", "size", "module_priority"):
        conf = as_dict(scoring.get(key), "scoring.%s" % key)
        weights[key] = num(conf.get("weight", 0), "scoring.%s.weight" % key)
    ft = as_dict(scoring.get("file_type"), "scoring.file_type")
    preferred = as_list(ft.get("preferred"), "scoring.file_type.preferred")
    mp = as_dict(scoring.get("module_priority"), "scoring.module_priority")
    priorities = as_dict(mp.get("priorities"), "scoring.module_priority.priorities")
    file_type = cand.get("file_type", "")
    if not isinstance(file_type, str):
        raise InputError("candidate.file_type must be a string")
    type_hit = 1.0 if file_type in preferred else 0.0
    gap = num(cand.get("uncovered_lines", 0), "candidate.uncovered_lines")
    size = num(cand.get("size", 0), "candidate.size")
    module = cand.get("module", "")
    if not isinstance(module, str):
        raise InputError("candidate.module must be a string")
    priority = num(priorities.get(module, 0.5), "priority for %s" % module)
    return {
        "file_type": round(weights["file_type"] * type_hit, 3),
        "coverage_gap": round(weights["coverage_gap"] * gap, 3),
        "size": round(weights["size"] * size, 3),
        "module_priority": round(weights["module_priority"] * priority, 3),
        "total": round(weights["file_type"] * type_hit + weights["coverage_gap"] * gap
                       + weights["size"] * size + weights["module_priority"] * priority, 3),
    }


def rank(spec, candidates, today=None):
    spec = as_dict(spec, "spec")
    candidates = as_list(candidates, "candidates")
    filters = as_dict(spec.get("filters"), "filters")
    skip_open_pr = as_bool(filters.get("skip_open_pr", False), "filters.skip_open_pr")
    skip_existing_test = as_bool(filters.get("skip_existing_test", False), "filters.skip_existing_test")
    cooldown_days = as_int(filters.get("cooldown_days", 30), "filters.cooldown_days", 1)
    top_n = as_int(filters.get("top_n", 5), "filters.top_n", 1)
    today = today or _dt.date.today().isoformat()
    try:
        today_date = _dt.date.fromisoformat(today)
    except ValueError:
        raise InputError("--today must be YYYY-MM-DD")
    scored = []
    skipped = []
    excluded_types = filters.get("exclude_file_types")
    if excluded_types is None:
        excluded_types = ["View"]
    if not isinstance(excluded_types, list) or any(not isinstance(x, str) for x in excluded_types):
        raise InputError("filters.exclude_file_types must be a list of strings")
    for cand in candidates:
        cand = as_dict(cand, "candidate")
        path = cand.get("path")
        if not isinstance(path, str) or not path.strip():
            raise InputError("candidate.path must be a non-empty string")
        file_type = cand.get("file_type", "")
        if not isinstance(file_type, str):
            raise InputError("candidate.file_type must be a string")
        module = cand.get("module", "")
        if not isinstance(module, str):
            raise InputError("candidate.module must be a string")
        cd = cand.get("cooldown_until")
        if cd is not None and not isinstance(cd, str):
            raise InputError("candidate.cooldown_until must be a string or null")
        reasons = []
        if file_type in excluded_types:
            reasons.append("excluded_file_type")
        if skip_open_pr and as_bool(cand.get("has_open_pr", False), "candidate.has_open_pr"):
            reasons.append("open_pr")
        if skip_existing_test and as_bool(cand.get("has_test_file", False), "candidate.has_test_file"):
            reasons.append("existing_test")
        if cooldown_days and cd:
            try:
                if _dt.date.fromisoformat(str(cd)) >= today_date:
                    reasons.append("cooldown")
            except ValueError:
                reasons.append("bad_cooldown_date")
        if reasons:
            skipped.append({"path": path, "reasons": reasons})
            continue
        sc = score_candidate(spec, cand)
        scored.append({"path": path, "score": sc})
    scored.sort(key=lambda x: (-x["score"]["total"], x["path"]))
    for i, item in enumerate(scored, 1):
        item["rank"] = i
    selected = scored[:top_n]
    return {"today": today, "selected": selected, "deferred": scored[top_n:], "skipped": skipped}


def audit(spec):
    spec = as_dict(spec, "spec")
    checks = []

    def add(cid, points, ok, detail, critical=False):
        checks.append({"id": cid, "points": points if ok else 0.0, "max": points,
                       "ok": bool(ok), "critical": critical, "detail": detail})

    stages = [str(s).strip().lower() for s in as_list(spec.get("stages"), "stages")]
    missing_stages = [s for s in REQUIRED_STAGES if s not in stages]
    extra_stages = [s for s in stages if s not in REQUIRED_STAGES]
    dup_stages = sorted({s for s in stages if stages.count(s) > 1})
    stages_ok = stages == REQUIRED_STAGES
    stage_detail = "all 5 stages present in order"
    if not stages_ok:
        bits = []
        if missing_stages:
            bits.append("missing: " + ", ".join(missing_stages))
        if extra_stages:
            bits.append("unexpected: " + ", ".join(extra_stages))
        if dup_stages:
            bits.append("duplicate: " + ", ".join(dup_stages))
        if not bits:
            bits.append("wrong order: " + ", ".join(stages))
        stage_detail = "; ".join(bits)
    add("stages_complete", 15, stages_ok, stage_detail, True)

    trig = as_dict(spec.get("trigger"), "trigger")
    label_ok = isinstance(trig.get("label"), str) and bool(trig.get("label").strip())
    gen_ok = isinstance(trig.get("generated_label"), str) and bool(trig.get("generated_label").strip())
    draft_ok = as_bool(trig.get("draft_pr", False), "trigger.draft_pr")
    comment_ok = as_bool(trig.get("pr_comment_links_source", False), "trigger.pr_comment_links_source")
    ok_trig = label_ok and gen_ok and draft_ok and comment_ok
    add("trigger_defined", 10, ok_trig,
        "label=%s generated_label=%s draft_pr=%s pr_comment_links_source=%s" % (
            trig.get("label"), trig.get("generated_label"), draft_ok, comment_ok), True)

    scoring = as_dict(spec.get("scoring"), "scoring")
    sig = {k: as_dict(scoring.get(k), "scoring.%s" % k).get("weight") for k in ("file_type", "coverage_gap", "size", "module_priority")}
    as_list(as_dict(scoring.get("file_type"), "scoring.file_type").get("preferred"), "scoring.file_type.preferred")
    as_dict(as_dict(scoring.get("module_priority"), "scoring.module_priority").get("priorities"), "scoring.module_priority.priorities")
    ok_sig = (num(sig["file_type"], "scoring.file_type.weight") > 0
              and num(sig["coverage_gap"], "scoring.coverage_gap.weight") > 0
              and num(sig["size"], "scoring.size.weight") < 0
              and num(sig["module_priority"], "scoring.module_priority.weight") > 0)
    add("scoring_signals", 15, ok_sig, "weights=%s" % sig, True)

    filters = as_dict(spec.get("filters"), "filters")
    f_skip_open = as_bool(filters.get("skip_open_pr", False), "filters.skip_open_pr")
    f_skip_test = as_bool(filters.get("skip_existing_test", False), "filters.skip_existing_test")
    f_cd = as_int(filters.get("cooldown_days", 0), "filters.cooldown_days", 0)
    as_int(filters.get("top_n", 5), "filters.top_n", 1)
    f_excl = filters.get("exclude_file_types")
    if f_excl is None:
        f_excl = ["View"]
    if not isinstance(f_excl, list) or any(not isinstance(x, str) for x in f_excl):
        raise InputError("filters.exclude_file_types must be a list of strings")
    ok_filters = f_skip_open and f_skip_test and f_cd > 0
    add("filters_defined", 15, ok_filters,
        "skip_open_pr=%s skip_existing_test=%s cooldown_days=%s exclude_file_types=%s" % (
            f_skip_open, f_skip_test, f_cd, f_excl), True)

    lifecycle_cfg = as_dict(spec.get("lifecycle"), "lifecycle")
    probe_stale = lifecycle_cfg.get("stale_days")
    probe_retries = lifecycle_cfg.get("max_retries")
    probe_stale_age = (as_int(probe_stale, "lifecycle.stale_days", 1) if probe_stale is not None else 14) + 1
    probe_retry_limit = as_int(probe_retries, "lifecycle.max_retries", 1) if probe_retries is not None else 5
    probes = {
        "merge_conflict": ({"merge_conflict": True}, "close"),
        "stale": ({"age_days": probe_stale_age}, "close"),
        "ci_pending": ({"ci": "pending"}, "skip"),
        "ci_green_no_reviewer": ({"ci": "green", "reviewer": "none"}, "assign_reviewer"),
        "ci_green_reviewer": ({"ci": "green", "reviewer": "alice"}, "skip"),
        "ci_red_retries_exhausted": ({"ci": "red", "retries": probe_retry_limit}, "close"),
        "ci_red": ({"ci": "red", "retries": 1}, "fix_ci"),
        "pre_commit_failed": ({"ci": "green", "reviewer": "alice", "pre_commit": "failed"}, "apply_pre_commit"),
        "reviewer_rejected": ({"ci": "green", "reviewer": "alice", "reviewer_decision": "rejected"}, "cooldown"),
    }
    covered = []
    missing_rules = []
    lifecycle = as_dict(spec.get("lifecycle"), "lifecycle")
    rules_list = as_list(lifecycle.get("rules"), "lifecycle.rules")
    stale_days = lifecycle.get("stale_days")
    max_retries = lifecycle.get("max_retries")
    if stale_days is not None:
        stale_days = as_int(stale_days, "lifecycle.stale_days", 1)
    if max_retries is not None:
        max_retries = as_int(max_retries, "lifecycle.max_retries", 1)
    for name, (state, expect_action) in probes.items():
        res = decide(spec, state)
        ok = bool(res) and res.get("action") == expect_action
        if ok and name in ("stale", "ci_red_retries_exhausted", "reviewer_rejected"):
            ok = bool(res.get("cooldown_days"))
        if ok and name == "merge_conflict":
            ok = not res.get("cooldown_days")
        if ok and name == "ci_green_no_reviewer":
            ok = bool(res.get("auto_merge"))
        if ok and name in ("stale", "ci_red_retries_exhausted"):
            matched = rules_list[res["rule_index"]]
            if name == "stale" and stale_days is not None:
                ok = as_int(matched["when"].get("age_days_gt"), "rule.age_days_gt") == stale_days
            if name == "ci_red_retries_exhausted" and max_retries is not None:
                ok = as_int(matched["when"].get("retries_gte"), "rule.retries_gte") == max_retries
        (covered if ok else missing_rules).append(name)
    add("lifecycle_coverage", 20, not missing_rules,
        "covered %d/%d%s" % (len(covered), len(probes), "" if not missing_rules else "; missing: " + ", ".join(missing_rules)), True)

    g = as_dict(spec.get("guardrails"), "guardrails")
    g_items = {
        "rule_based_filter": as_bool(g.get("rule_based_filter", False), "guardrails.rule_based_filter"),
        "bot_comment_resolver": as_bool(g.get("bot_comment_resolver", False), "guardrails.bot_comment_resolver"),
        "llm_judge": as_bool(g.get("llm_judge", False), "guardrails.llm_judge"),
        "scope_limit": as_bool(g.get("scope_limit", False), "guardrails.scope_limit"),
        "ci_autofix_scope_test_only": str(g.get("ci_autofix_scope", "")).strip().lower() == "test_only",
        "max_retries": as_int(g.get("max_retries", 0), "guardrails.max_retries", 0) > 0,
        "cooldown_days": as_int(g.get("cooldown_days", 0), "guardrails.cooldown_days", 0) > 0,
    }
    g_ok = [k for k, v in g_items.items() if v]
    g_missing = [k for k, v in g_items.items() if not v]
    g_cd = as_int(g.get("cooldown_days", 0), "guardrails.cooldown_days", 0)
    if f_cd and g_cd and f_cd != g_cd:
        g_missing = list(g_missing) + ["cooldown_days_mismatch"]
    g_retries = as_int(g.get("max_retries", 0), "guardrails.max_retries", 0)
    lc_retries = as_dict(spec.get("lifecycle"), "lifecycle").get("max_retries")
    if lc_retries is not None and g_retries and as_int(lc_retries, "lifecycle.max_retries", 1) != g_retries:
        g_missing = list(g_missing) + ["max_retries_mismatch"]
    add("guardrails_present", 15, not g_missing,
        "ok=%d/%d%s" % (len(g_ok), len(g_items), "" if not g_missing else "; missing: " + ", ".join(g_missing)))

    st = as_dict(spec.get("state_store"), "state_store")
    tracks = as_list(st.get("tracks"), "state_store.tracks")
    ok_state = (isinstance(st.get("type"), str) and bool(st.get("type").strip())
                and as_bool(st.get("per_file", False), "state_store.per_file")
                and as_bool(st.get("per_pr", False), "state_store.per_pr")
                and ("cooldown_until" in tracks or "cooldown" in tracks))
    add("state_store_defined", 10, ok_state,
        "type=%s per_file=%s per_pr=%s tracks=%s" % (st.get("type"), st.get("per_file"), st.get("per_pr"), tracks), True)

    score = round(sum(c["points"] for c in checks) / 10.0, 2)
    failed_critical = [c["id"] for c in checks if c["critical"] and not c["ok"]]
    verdict = "PASS" if (score >= 9.0 and not failed_critical) else "FAIL"
    return {
        "tool": "loop_audit", "version": "2026.12.17",
        "name": spec.get("name"), "score": score, "max_score": 10.0,
        "verdict": verdict, "checks": checks, "failed_critical": failed_critical,
    }


def render_audit(rep):
    lines = ["loop_audit: %s  score %.2f/10  (%s)" % (rep["verdict"], rep["score"], rep["name"])]
    for c in rep["checks"]:
        mark = "ok" if c["ok"] else "MISSING"
        lines.append("- [%s] %s (%.0f/%.0f) %s" % (mark, c["id"], c["points"], c["max"], c["detail"]))
    return chr(10).join(lines)


def _utf8_stdio():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass


def main(argv=None):
    _utf8_stdio()
    ap = argparse.ArgumentParser(description="Audit, rank, and decide for an autonomous coding-agent loop")
    sub = ap.add_subparsers(dest="cmd")
    p_audit = sub.add_parser("audit"); p_audit.add_argument("spec"); p_audit.add_argument("--json", action="store_true")
    p_rank = sub.add_parser("rank"); p_rank.add_argument("spec"); p_rank.add_argument("candidates")
    p_rank.add_argument("--today"); p_rank.add_argument("--json", action="store_true", help="JSON is always printed; flag kept for symmetry")
    p_decide = sub.add_parser("decide"); p_decide.add_argument("spec"); p_decide.add_argument("state"); p_decide.add_argument("--json", action="store_true", help="JSON is always printed; flag kept for symmetry")
    p_tpl = sub.add_parser("template"); p_tpl.add_argument("out", nargs="?")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "template":
            text = json.dumps(default_spec(), ensure_ascii=False, indent=2) + chr(10)
            if args.out:
                try:
                    Path(args.out).write_text(text, encoding="utf-8")
                except OSError as exc:
                    raise InputError("cannot write %s: %s" % (args.out, exc))
                print("wrote %s" % args.out)
            else:
                print(text, end="")
            return 0
        if args.cmd == "audit":
            rep = audit(load_json(args.spec))
            print(json.dumps(rep, ensure_ascii=False, indent=2) if args.json else render_audit(rep))
            return 0 if rep["verdict"] == "PASS" else 1
        if args.cmd == "rank":
            out = rank(load_json(args.spec), load_json(args.candidates), today=args.today)
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "decide":
            spec = load_json(args.spec)
            state = load_json(args.state)
            out = decide(spec, state)
            if out is None:
                print(json.dumps({"action": None, "error": "no rule matched"}, ensure_ascii=False))
                return 1
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0
        ap.print_help()
        return 2
    except InputError as exc:
        print("loop_audit: invalid input: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())