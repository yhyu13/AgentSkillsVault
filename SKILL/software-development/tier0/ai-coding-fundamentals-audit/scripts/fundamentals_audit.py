#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ai-coding-fundamentals-audit: score an AI-assisted coding workflow against five software
fundamentals (shared design concept, ubiquitous language, feedback loops + TDD, deep modules,
interface-first delegation). Pure standard library. Reads one JSON brief; never reads a repo."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import OrderedDict
from pathlib import Path

VERSION = "2027.01.02"
MAX_BYTES = 2 * 1024 * 1024

DIMENSIONS = OrderedDict([
    ("shared_design_concept", "共享设计概念：先被追问到共识，再允许出计划"),
    ("ubiquitous_language", "通用语言：人与 AI 用同一份术语表说话"),
    ("feedback_loops_and_tdd", "反馈循环与 TDD：类型、运行环境、测试、小步走"),
    ("deep_modules", "深模块：少而深的模块，接口简单，边界可测"),
    ("interface_first_delegation", "设计接口、委托实现：人管边界与接口，AI 管实现"),
])

CAPABILITIES = OrderedDict([
    ("shared_design_concept", ["interrogation_before_plan", "design_tree_walk", "concept_handoff_artifact", "no_eager_plan_mode"]),
    ("ubiquitous_language", ["glossary_generated_from_code", "glossary_in_context", "term_discipline", "glossary_maintenance"]),
    ("feedback_loops_and_tdd", ["static_types", "runtime_access", "automated_tests", "small_steps_tdd"]),
    ("deep_modules", ["module_map_known", "few_deep_modules", "interface_tests", "architecture_refactor_routine"]),
    ("interface_first_delegation", ["interface_designed_by_human", "implementation_delegated_with_boundary", "prd_specifies_module_changes", "daily_design_investment"]),
])

CRITICAL = {
    "baseline": ["interrogation_before_plan", "automated_tests", "static_types", "module_map_known"],
    "structured": ["interrogation_before_plan", "automated_tests", "static_types", "module_map_known",
                   "glossary_in_context", "small_steps_tdd", "few_deep_modules", "interface_tests"],
    "adaptive": ["interrogation_before_plan", "automated_tests", "static_types", "module_map_known",
                 "glossary_in_context", "small_steps_tdd", "few_deep_modules", "interface_tests",
                 "concept_handoff_artifact", "term_discipline", "architecture_refactor_routine", "interface_designed_by_human"],
}
FLOORS = {"baseline": 40, "structured": 65, "adaptive": 85}
POINTS_PER_CAPABILITY = 5

COUNT_METRICS = ["questions_before_plan", "glossary_terms", "glossary_terms_in_code", "lines_per_feedback_event",
                 "module_total", "shallow_modules", "critical_modules_total", "critical_modules_delegated_unreviewed",
                 "plans_without_interview"]
BOOL_METRICS = ["regenerates_without_reading"]

LINES_PER_FEEDBACK_LIMIT = 300
GLOSSARY_COVERAGE_FLOOR = 0.5
SHALLOW_SHARE_LIMIT = 0.6
MIN_QUESTIONS_HINT = 10

KIND_RE_OK = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+.-")


def _has_bad_char(text, allow_newline=False):
    allowed = (chr(10), chr(9)) if allow_newline else ()
    for ch in text:
        code = ord(ch)
        if (code < 32 and ch not in allowed) or 127 <= code <= 160 or 0xD800 <= code <= 0xDFFF:
            return True
        if unicodedata.category(ch) in ("Cf", "Zl", "Zp"):
            return True
        if 0xFDD0 <= code <= 0xFDEF or (code & 0xFFFE) == 0xFFFE:
            return True
    return False


class BriefError(ValueError):
    pass


def _no_dupes(pairs):
    out = OrderedDict()
    for key, value in pairs:
        if key in out:
            raise BriefError(f"duplicate key: {key}")
        out[key] = value
    return out


def load_brief(path: Path) -> dict:
    if not path.is_file():
        raise BriefError(f"not a file: {path}")
    size = path.stat().st_size
    if size == 0:
        raise BriefError("empty file")
    if size > MAX_BYTES:
        raise BriefError(f"file too large: {size} bytes (max {MAX_BYTES})")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise BriefError(f"not utf-8: {exc}") from exc
    except OSError as exc:
        raise BriefError(f"cannot read file: {exc}") from exc
    try:
        data = json.loads(text, object_pairs_hook=_no_dupes)
    except BriefError:
        raise
    except RecursionError as exc:
        raise BriefError("invalid json: nesting too deep") from exc
    except (json.JSONDecodeError, ValueError) as exc:
        raise BriefError(f"invalid json: {exc}") from exc
    if not isinstance(data, dict):
        raise BriefError("brief must be a JSON object")
    return data


def _check_bool(value, where):
    if not isinstance(value, bool):
        raise BriefError(f"{where} must be true or false")
    return value


def _check_int(value, where):
    if isinstance(value, bool) or not isinstance(value, int):
        raise BriefError(f"{where} must be an integer")
    if value < 0 or value > 1_000_000:
        raise BriefError(f"{where} out of range 0..1000000")
    return value


def _check_locator(value, where):
    if not isinstance(value, str):
        raise BriefError(f"{where} must be a string")
    parts = value.split(":", 1)
    if len(parts) != 2:
        raise BriefError(f"{where} must look like kind:id")
    kind, ident = parts
    if not (2 <= len(kind) <= 32) or any(ch not in KIND_RE_OK for ch in kind):
        raise BriefError(f"{where} kind must be 2-32 chars from letters, digits, + . -")
    if not ident or len(ident) > 200 or any(ord(ch) < 33 or ord(ch) > 126 for ch in ident):
        raise BriefError(f"{where} identifier must be 1-200 printable ASCII chars without spaces")
    if not (ident[0].isascii() and ident[0].isalnum()):
        raise BriefError(f"{where} identifier must start with an ASCII letter or digit")
    return value


def validate(data: dict) -> dict:
    unknown = set(data) - {"name", "stage_claim", "dimensions", "metrics", "notes"}
    if unknown:
        raise BriefError(f"unknown top-level keys: {sorted(unknown)}")
    name = data.get("name")
    if not isinstance(name, str) or not (1 <= len(name) <= 80) or name != name.strip():
        raise BriefError("name must be 1-80 characters without leading or trailing whitespace")
    if _has_bad_char(name):
        raise BriefError("name contains a control character, lone surrogate or noncharacter")
    stage = data.get("stage_claim")
    if not isinstance(stage, str) or stage not in FLOORS:
        raise BriefError(f"stage_claim must be one of {sorted(FLOORS)}")
    notes = data.get("notes", "")
    if not isinstance(notes, str) or len(notes) > 4000:
        raise BriefError("notes must be a string up to 4000 characters")
    if _has_bad_char(notes, allow_newline=True):
        raise BriefError("notes contains a control character, lone surrogate or noncharacter")

    dims = data.get("dimensions")
    if not isinstance(dims, dict):
        raise BriefError("dimensions must be an object")
    if set(dims) != set(DIMENSIONS):
        raise BriefError(f"dimensions must contain exactly {sorted(DIMENSIONS)}")
    caps_out = OrderedDict()
    evidence_out = OrderedDict()
    for dim, caps in CAPABILITIES.items():
        block = dims[dim]
        if not isinstance(block, dict):
            raise BriefError(f"dimensions.{dim} must be an object")
        if set(block) - {"capabilities", "evidence"}:
            raise BriefError(f"dimensions.{dim} has unknown keys: {sorted(set(block) - {'capabilities', 'evidence'})}")
        cap_block = block.get("capabilities")
        if not isinstance(cap_block, dict):
            raise BriefError(f"dimensions.{dim}.capabilities must be an object")
        if set(cap_block) != set(caps):
            raise BriefError(f"dimensions.{dim}.capabilities must contain exactly {caps}")
        if "evidence" not in block:
            raise BriefError("dimensions." + dim + ".evidence is required (an object, {} when no capability is enabled)")
        ev_block = block["evidence"]
        if not isinstance(ev_block, dict):
            raise BriefError(f"dimensions.{dim}.evidence must be an object")
        if set(ev_block) - set(caps):
            raise BriefError(f"dimensions.{dim}.evidence has unknown keys: {sorted(set(ev_block) - set(caps))}")
        for cap in caps:
            enabled = _check_bool(cap_block[cap], f"dimensions.{dim}.capabilities.{cap}")
            caps_out[cap] = enabled
            if enabled:
                if cap not in ev_block:
                    raise BriefError(f"enabled capability {cap} needs evidence in dimensions.{dim}.evidence")
                evidence_out[cap] = _check_locator(ev_block[cap], f"dimensions.{dim}.evidence.{cap}")
            elif cap in ev_block:
                _check_locator(ev_block[cap], f"dimensions.{dim}.evidence.{cap}")

    metrics = data.get("metrics")
    if not isinstance(metrics, dict):
        raise BriefError("metrics must be an object")
    if set(metrics) != set(COUNT_METRICS) | set(BOOL_METRICS):
        raise BriefError(f"metrics must contain exactly {sorted(COUNT_METRICS + BOOL_METRICS)}")
    m_out = {}
    for key in COUNT_METRICS:
        m_out[key] = _check_int(metrics[key], f"metrics.{key}")
    for key in BOOL_METRICS:
        m_out[key] = _check_bool(metrics[key], f"metrics.{key}")
    if m_out["glossary_terms_in_code"] > m_out["glossary_terms"]:
        raise BriefError("metrics.glossary_terms_in_code cannot exceed glossary_terms")
    if m_out["shallow_modules"] > m_out["module_total"]:
        raise BriefError("metrics.shallow_modules cannot exceed module_total")
    if m_out["critical_modules_delegated_unreviewed"] > m_out["critical_modules_total"]:
        raise BriefError("metrics.critical_modules_delegated_unreviewed cannot exceed critical_modules_total")
    return {"name": name, "stage_claim": stage, "capabilities": caps_out, "evidence": evidence_out,
            "metrics": m_out, "notes": notes}


def evaluate(brief: dict) -> dict:
    caps = brief["capabilities"]
    m = brief["metrics"]
    score = POINTS_PER_CAPABILITY * sum(1 for v in caps.values() if v)
    by_dim = OrderedDict()
    for dim, cl in CAPABILITIES.items():
        got = sum(1 for c in cl if caps[c])
        by_dim[dim] = {"enabled": got, "total": len(cl), "points": got * POINTS_PER_CAPABILITY}

    blockers = []
    if m["plans_without_interview"] > 0:
        blockers.append(("plan_without_interview", f"{m['plans_without_interview']} plan(s) produced without a prior interview; the shared design concept was never established."))
    if m["glossary_terms"] > 0 and m["glossary_terms_in_code"] / m["glossary_terms"] < GLOSSARY_COVERAGE_FLOOR:
        blockers.append(("glossary_unused", f"only {m['glossary_terms_in_code']}/{m['glossary_terms']} glossary terms appear in code (floor {GLOSSARY_COVERAGE_FLOOR:.0%}); the shared language is a document, not a language."))
    if m["lines_per_feedback_event"] >= LINES_PER_FEEDBACK_LIMIT:
        blockers.append(("outrunning_headlights", f"{m['lines_per_feedback_event']} lines per feedback event (limit <{LINES_PER_FEEDBACK_LIMIT}); the rate of feedback is the speed limit."))
    if m["module_total"] > 0 and m["shallow_modules"] / m["module_total"] >= SHALLOW_SHARE_LIMIT and not caps["architecture_refactor_routine"]:
        blockers.append(("shallow_spaghetti", f"{m['shallow_modules']}/{m['module_total']} modules are shallow (limit <{SHALLOW_SHARE_LIMIT:.0%}) and no refactor routine is enabled; the AI cannot navigate this map."))
    if m["critical_modules_delegated_unreviewed"] > 0:
        blockers.append(("critical_delegated_unreviewed", f"{m['critical_modules_delegated_unreviewed']} critical module(s) delegated without review; gray-box delegation is only for non-critical modules."))
    if m["regenerates_without_reading"] and not caps["automated_tests"]:
        blockers.append(("spec_to_code_blind", "code is regenerated from the spec without reading it while no automated tests are enabled; this is vibe coding by another name."))

    warnings = []
    if caps["interrogation_before_plan"] and m["questions_before_plan"] < MIN_QUESTIONS_HINT:
        warnings.append(f"interrogation enabled but only {m['questions_before_plan']} question(s) before the plan; the speaker reports 40-100 (self-report).")
    if caps["runtime_access"] and not caps["small_steps_tdd"]:
        warnings.append("runtime access is enabled but steps are not constrained; access alone does not shorten the loop.")
    if caps["interface_tests"] and not caps["few_deep_modules"]:
        warnings.append("testing at interfaces without deep modules means testing many shallow surfaces.")
    if caps["glossary_generated_from_code"] and not caps["glossary_maintenance"]:
        warnings.append("glossary generated once but no maintenance; terms drift after the first rename.")
    if caps["interface_designed_by_human"] and not caps["prd_specifies_module_changes"]:
        warnings.append("interfaces are human-designed but plans do not name module changes; the map is not shared with the AI.")
    if caps["module_map_known"] and not caps["term_discipline"]:
        warnings.append("module map is known but terms are not used consistently; the map is outside the shared language.")
    if m["module_total"] == 0:
        warnings.append("module_total is 0; shallow-share and deep-module checks are vacuous for this brief.")
    if m["glossary_terms"] == 0 and any(caps[c] for c in ("glossary_generated_from_code", "glossary_in_context", "term_discipline", "glossary_maintenance")):
        warnings.append("glossary_terms is 0 while glossary capabilities are enabled; the coverage blocker is vacuous, so the shared language is unmeasured.")
    if caps["few_deep_modules"] and m["module_total"] > 0 and m["shallow_modules"] / m["module_total"] >= SHALLOW_SHARE_LIMIT:
        warnings.append("few_deep_modules is enabled while the shallow share is at or above the limit; the claim and the count disagree.")
    if caps["small_steps_tdd"] and m["lines_per_feedback_event"] >= LINES_PER_FEEDBACK_LIMIT:
        warnings.append("small_steps_tdd is enabled while lines per feedback event are at or above the limit; the claim and the count disagree.")

    stage = brief["stage_claim"]
    floor = FLOORS[stage]
    missing_critical = [c for c in CRITICAL[stage] if not caps[c]]
    reasons = []
    if score < floor:
        reasons.append(f"score {score} below {stage} floor {floor}")
    if missing_critical:
        reasons.append("critical capabilities not enabled: " + ", ".join(missing_critical))
    if blockers:
        reasons.append("blockers: " + ", ".join(b[0] for b in blockers))
    ready = not reasons
    next_actions = []
    for key, text in blockers:
        next_actions.append(f"fix blocker {key}: {text}")
    for cap in missing_critical:
        next_actions.append(f"enable {cap} and cite evidence")
    if score < floor:
        needed = -(-(floor - score) // POINTS_PER_CAPABILITY)
        extra = max(0, needed - len(missing_critical))
        if missing_critical and extra == 0:
            next_actions.append(f"enabling the {len(missing_critical)} missing critical capabilities adds {len(missing_critical) * POINTS_PER_CAPABILITY} points, enough to reach the {floor} floor")
        elif missing_critical:
            next_actions.append(f"enabling the {len(missing_critical)} missing critical capabilities adds {len(missing_critical) * POINTS_PER_CAPABILITY} points; enable {extra} more non-critical capabilit{'y' if extra == 1 else 'ies'} to reach the floor")
        else:
            next_actions.append(f"enable {extra} more non-critical capabilit{'y' if extra == 1 else 'ies'} to reach the floor")
    return {"score": score, "max": POINTS_PER_CAPABILITY * len(caps), "stage_claim": stage, "floor": floor,
            "by_dimension": by_dim, "blockers": blockers, "warnings": warnings, "missing_critical": missing_critical,
            "readiness": "READY" if ready else "NOT_READY", "reasons": reasons, "next_actions": next_actions}


def render_text(brief: dict, result: dict) -> str:
    lines = [f"ai-coding-fundamentals-audit {VERSION}",
             f"brief: {brief['name']}  stage: {result['stage_claim']} (floor {result['floor']})",
             f"score: {result['score']}/{result['max']}",
             "dimensions:"]
    for dim, info in result["by_dimension"].items():
        marks = "".join("+" if brief["capabilities"][c] else "-" for c in CAPABILITIES[dim])
        lines.append(f"  {dim:<28} {marks}  {info['points']:>3}  {DIMENSIONS[dim]}")
    lines.append("blockers:" if result["blockers"] else "blockers: none")
    for key, text in result["blockers"]:
        lines.append(f"  - {key}: {text}")
    lines.append("warnings:" if result["warnings"] else "warnings: none")
    for text in result["warnings"]:
        lines.append(f"  - {text}")
    if result["missing_critical"]:
        lines.append("critical missing: " + ", ".join(result["missing_critical"]))
    lines.append(f"readiness: {result['readiness']}" + (f"  ({'; '.join(result['reasons'])})" if result["reasons"] else ""))
    lines.append("next actions:")
    if not result["next_actions"]:
        advice = "already at the highest stage; keep evidence current and re-audit after changes" if result["stage_claim"] == "adaptive" else "raise the stage claim and re-audit"
        lines.append(f"  - {advice}")
    for text in result["next_actions"]:
        lines.append(f"  - {text}")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="fundamentals_audit.py", description="Audit an AI coding workflow against five software fundamentals.")
    parser.add_argument("brief", nargs="?", help="path to the JSON brief")
    parser.add_argument("--strict", action="store_true", help="exit 1 when readiness is NOT_READY")
    parser.add_argument("--json", action="store_true", dest="as_json", help="print the result as JSON")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if not args.brief:
        parser.print_usage(sys.stderr)
        print("error: brief path is required", file=sys.stderr)
        return 2
    try:
        raw = load_brief(Path(args.brief))
        brief = validate(raw)
        result = evaluate(brief)
        if args.as_json:
            print(json.dumps({"brief": raw, "normalized": brief, "result": result}, ensure_ascii=False, indent=2))
        else:
            print(render_text(brief, result))
    except BriefError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (ValueError, RecursionError, UnicodeError, OSError, TypeError, KeyError, AttributeError) as exc:
        print(f"error: malformed brief: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if args.strict and result["readiness"] != "READY":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
