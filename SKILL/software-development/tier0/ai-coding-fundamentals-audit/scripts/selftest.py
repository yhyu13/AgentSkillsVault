#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-test for fundamentals_audit.py: runs the CLI as a subprocess on temporary fixtures.
Exit 0 only when every check passes. The last section proves the harness can report a failure."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "fundamentals_audit.py"
PKG = HERE.parent
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")

PASSED = 0
FAILED = 0
FAILS = []


def check(cond, msg):
    global PASSED, FAILED
    if cond:
        PASSED += 1
    else:
        FAILED += 1
        FAILS.append(msg)


def run(args, cwd=None):
    proc = subprocess.run([sys.executable, str(SCRIPT)] + args, capture_output=True, text=True, encoding="utf-8", env=ENV, cwd=cwd)
    return proc.returncode, proc.stdout, proc.stderr


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def base(stage="adaptive"):
    return load(PKG / "examples" / f"{stage}-ready.json")


def metrics(brief, **kw):
    brief["metrics"].update(kw)
    return brief


def cap(brief, name, enabled, evidence=None):
    for dim in brief["dimensions"].values():
        if name in dim["capabilities"]:
            dim["capabilities"][name] = enabled
            if enabled and name not in dim["evidence"]:
                dim["evidence"][name] = evidence or "test:fixture"
            if not enabled and evidence is None:
                dim["evidence"].pop(name, None)
            return brief
    raise KeyError(name)


def write(tmp, obj, name="brief.json", raw=None):
    p = Path(tmp) / name
    if raw is None:
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        p.write_bytes(raw if isinstance(raw, bytes) else raw.encode("utf-8"))
    return str(p)


def expect_invalid(tmp, obj=None, raw=None, label="case", name=None):
    path = write(tmp, obj, name=(name or f"{label}.json"), raw=raw)
    code, out, err = run([path])
    check(code == 2 and err.startswith("error:"), f"invalid[{label}] exit={code} err={err.strip()[:80]}")


def main():
    tmp = tempfile.mkdtemp(prefix="fa-selftest-")
    try:
        # --- T1 CLI surface
        code, out, err = run(["--version"])
        check(code == 0 and "2027.01.02" in out, "T1 --version prints version")
        code, out, err = run([str(PKG / "templates" / "fundamentals-brief.json"), "--json"])
        check(json.loads(out)["result"]["score"] == 0 and all(v == 0 for k, v in json.loads(out)["normalized"]["metrics"].items() if k != "regenerates_without_reading"), "T1 template metrics are all zero")
        code, out, err = run(["--help"])
        check(code == 0 and "--strict" in out and "--json" in out, "T1 --help exit 0 lists flags")
        code, out, err = run([])
        check(code == 2 and "brief path is required" in err, "T1 no args exit 2")
        code, out, err = run(["--version", "extra.json"])
        check(code == 0, "T1 --version short-circuits (argparse convention)")

        # --- T2 template
        tpl = str(PKG / "templates" / "fundamentals-brief.json")
        code, out, err = run([tpl])
        check(code == 0 and "score: 0/100" in out and "readiness: NOT_READY" in out, "T2 template non-strict exit 0 NOT_READY 0")
        code, out, err = run([tpl, "--strict"])
        check(code == 1 and "blockers: none" in out, "T2 template strict exit 1 with zero blockers (floor + criticals)")
        check("enable 4 more non-critical capabilities" in out, "T2 template next-action arithmetic (40 floor: 4 critical + 4 more)")
        check(out.count("critical missing: interrogation_before_plan, automated_tests, static_types, module_map_known") == 1, "T2 template lists the 4 baseline criticals")

        # --- T3 examples
        for stage, score in (("baseline", 40), ("structured", 80), ("adaptive", 100)):
            code, out, err = run([str(PKG / "examples" / f"{stage}-ready.json"), "--strict"])
            check(code == 0 and f"score: {score}/100" in out and "readiness: READY" in out, f"T3 {stage} example READY at {score}")
            check("blockers: none" in out, f"T3 {stage} example has no blockers")

        # --- T4 scoring per capability
        full = base("adaptive")
        for dim, block in full["dimensions"].items():
            for name in block["capabilities"]:
                b = cap(copy.deepcopy(full), name, False)
                code, out, err = run([write(tmp, b), "--json"])
                res = json.loads(out)["result"]
                check(code == 0 and res["score"] == 95, f"T4 disabling {name} drops score to 95")
                check(res["by_dimension"][dim]["enabled"] == 3, f"T4 {dim} shows 3 enabled after disabling {name}")

        # --- T5 dimension sums
        code, out, err = run([str(PKG / "examples" / "structured-ready.json"), "--json"])
        res = json.loads(out)["result"]
        check(sum(d["points"] for d in res["by_dimension"].values()) == res["score"] == 80, "T5 dimension points sum to total score")
        check(res["max"] == 100 and res["floor"] == 65 and res["stage_claim"] == "structured", "T5 json carries max/floor/stage")

        # --- T6 floors
        b = base("structured")
        for name in ["glossary_maintenance", "term_discipline", "prd_specifies_module_changes"]:
            cap(b, name, False)
        code, out, err = run([write(tmp, b), "--strict"])
        check(code == 0 and "score: 65/100" in out and "readiness: READY" in out, "T6 structured at exactly floor 65 is READY")
        check("raise the stage claim and re-audit" in out, "T6 structured READY suggests raising the stage")
        b = cap(b, "interface_designed_by_human", False)
        code, out, err = run([write(tmp, b), "--strict"])
        check(code == 1 and "score 60 below structured floor 65" in out, "T6 structured at 60 is NOT_READY")
        code, out, err = run([write(tmp, b), "--json"])
        res = json.loads(out)["result"]
        check(res["missing_critical"] == [] and "critical capabilities not enabled" not in out, "T6 interface_designed_by_human is not a structured critical (no critical listed at structured stage)")
        check("enable 1 more non-critical capability to reach the floor" in out and "adds 0 points" not in out, "T6 next-action singular wording without a zero-point sentence")

        # --- T7 criticals cannot be offset
        criticals = {
            "baseline": ["interrogation_before_plan", "automated_tests", "static_types", "module_map_known"],
            "structured": ["interrogation_before_plan", "automated_tests", "static_types", "module_map_known", "glossary_in_context", "small_steps_tdd", "few_deep_modules", "interface_tests"],
            "adaptive": ["interrogation_before_plan", "automated_tests", "static_types", "module_map_known", "glossary_in_context", "small_steps_tdd", "few_deep_modules", "interface_tests", "concept_handoff_artifact", "term_discipline", "architecture_refactor_routine", "interface_designed_by_human"],
        }
        for stage, names in criticals.items():
            for name in names:
                b = cap(base("adaptive"), name, False)
                b["stage_claim"] = stage
                code, out, err = run([write(tmp, b), "--strict"])
                check(code == 1 and f"critical capabilities not enabled: {name}" in out, f"T7 {stage} critical {name} blocks despite score 95")

        # --- T8 blockers
        def blockers_of(b):
            code, out, err = run([write(tmp, b), "--json"])
            return code, json.loads(out)["result"]["blockers"]
        full = base("adaptive")
        check(blockers_of(copy.deepcopy(full))[1] == [], "T8 clean brief has zero blockers")
        code, bl = blockers_of(metrics(copy.deepcopy(full), lines_per_feedback_event=299))
        check([k for k, _ in bl] == [], "T8 lines_per_feedback_event 299 is under the limit")
        code, bl = blockers_of(metrics(copy.deepcopy(full), lines_per_feedback_event=300))
        check([k for k, _ in bl] == ["outrunning_headlights"] and "rate of feedback is the speed limit" in bl[0][1], "T8 lines_per_feedback_event 300 blocks (>= limit)")
        code, bl = blockers_of(metrics(copy.deepcopy(full), glossary_terms=10, glossary_terms_in_code=5))
        check(bl == [], "T8 glossary coverage exactly 0.5 is allowed")
        code, bl = blockers_of(metrics(copy.deepcopy(full), glossary_terms=10, glossary_terms_in_code=4))
        check([k for k, _ in bl] == ["glossary_unused"], "T8 glossary coverage 0.4 blocks")
        code, bl = blockers_of(metrics(copy.deepcopy(full), glossary_terms=0, glossary_terms_in_code=0))
        check(bl == [], "T8 no glossary means no glossary blocker")
        b = cap(copy.deepcopy(full), "architecture_refactor_routine", False)
        code, bl = blockers_of(metrics(b, module_total=10, shallow_modules=6))
        check([k for k, _ in bl] == ["shallow_spaghetti"], "T8 shallow share 0.6 blocks when no refactor routine")
        code, bl = blockers_of(metrics(b, module_total=10, shallow_modules=5))
        check(bl == [], "T8 shallow share 0.5 is under the limit")
        code, bl = blockers_of(metrics(copy.deepcopy(full), module_total=10, shallow_modules=9))
        check(bl == [], "T8 shallow share 0.9 is fine when refactor routine is enabled")
        code, bl = blockers_of(metrics(copy.deepcopy(full), critical_modules_total=3, critical_modules_delegated_unreviewed=1))
        check([k for k, _ in bl] == ["critical_delegated_unreviewed"], "T8 one critical module delegated unreviewed blocks")
        code, bl = blockers_of(metrics(copy.deepcopy(full), plans_without_interview=1))
        check([k for k, _ in bl] == ["plan_without_interview"], "T8 one plan without interview blocks")
        code, bl = blockers_of(metrics(copy.deepcopy(full), regenerates_without_reading=True))
        check(bl == [], "T8 regenerate-without-reading alone does not block when tests exist")
        b = cap(copy.deepcopy(full), "automated_tests", False)
        b["stage_claim"] = "baseline"
        code, bl = blockers_of(metrics(b, regenerates_without_reading=True))
        check([k for k, _ in bl] == ["spec_to_code_blind"] and "vibe coding" in bl[0][1], "T8 spec_to_code_blind needs both regeneration and no tests")
        b = metrics(copy.deepcopy(full), plans_without_interview=2, critical_modules_total=1, critical_modules_delegated_unreviewed=1)
        code, bl = blockers_of(b)
        check([k for k, _ in bl] == ["plan_without_interview", "critical_delegated_unreviewed"], "T8 blockers are listed in definition order")
        code, out, err = run([write(tmp, b), "--strict"])
        check(code == 1 and "readiness: NOT_READY" in out, "T8 blockers force NOT_READY at score 100")
        check("fix blocker plan_without_interview" in out and "fix blocker critical_delegated_unreviewed" in out, "T8 next actions start with blocker fixes")

        # --- T9 warnings
        def warnings_of(b):
            code, out, err = run([write(tmp, b), "--json"])
            return json.loads(out)["result"]["warnings"]
        check(warnings_of(copy.deepcopy(full)) == [], "T9 clean brief has zero warnings")
        w = warnings_of(metrics(copy.deepcopy(full), questions_before_plan=9))
        check(len(w) == 1 and "only 9 question(s)" in w[0], "T9 few questions warning")
        w = warnings_of(metrics(copy.deepcopy(full), questions_before_plan=10))
        check(w == [], "T9 ten questions is the hint boundary")
        w = warnings_of(cap(copy.deepcopy(full), "small_steps_tdd", False))
        check(len(w) == 1 and "runtime access is enabled but steps" in w[0], "T9 runtime access without small steps warns")
        w = warnings_of(metrics(copy.deepcopy(full), module_total=10, shallow_modules=6))
        check(any("few_deep_modules is enabled while the shallow share" in x for x in w), "T9 few_deep_modules claim versus shallow count warns")
        w = warnings_of(metrics(copy.deepcopy(full), lines_per_feedback_event=300))
        check(any("small_steps_tdd is enabled while lines" in x for x in w), "T9 small_steps_tdd claim versus lines per feedback warns")
        w = warnings_of(cap(copy.deepcopy(full), "few_deep_modules", False))
        check(len(w) == 1 and "testing at interfaces without deep modules" in w[0], "T9 interface tests without deep modules warns")
        w = warnings_of(cap(copy.deepcopy(full), "glossary_maintenance", False))
        check(len(w) == 1 and "glossary generated once" in w[0], "T9 glossary without maintenance warns")
        w = warnings_of(cap(copy.deepcopy(full), "prd_specifies_module_changes", False))
        check(len(w) == 1 and "plans do not name module changes" in w[0], "T9 interface design without PRD module changes warns")
        w = warnings_of(cap(copy.deepcopy(full), "term_discipline", False))
        check(len(w) == 1 and "map is outside the shared language" in w[0], "T9 module map without term discipline warns")
        w = warnings_of(metrics(copy.deepcopy(full), module_total=0, shallow_modules=0))
        check(any("module_total is 0" in x for x in w), "T9 zero modules yields a vacuity warning")
        check(any("self-report" in x for x in warnings_of(metrics(copy.deepcopy(full), questions_before_plan=3))), "T9 few-questions warning attributes the 40-100 range to the speaker")
        w = warnings_of(metrics(copy.deepcopy(full), glossary_terms=0, glossary_terms_in_code=0))
        check(len(w) == 1 and "coverage blocker is vacuous" in w[0], "T9 zero glossary with glossary capabilities enabled warns")
        b = cap(cap(cap(cap(copy.deepcopy(full), "glossary_generated_from_code", False), "glossary_in_context", False), "term_discipline", False), "glossary_maintenance", False)
        b["stage_claim"] = "baseline"
        w = warnings_of(metrics(b, glossary_terms=0, glossary_terms_in_code=0))
        check(not any("coverage blocker is vacuous" in x for x in w), "T9 zero glossary without glossary capabilities raises no vacuity warning")
        code, out, err = run([write(tmp, metrics(copy.deepcopy(full), glossary_terms=0, glossary_terms_in_code=0))])
        check(code == 0 and "readiness: READY" in out and "coverage blocker is vacuous" in out, "T9 glossary vacuity is a warning, not a blocker")
        b = metrics(copy.deepcopy(full), questions_before_plan=0)
        code, out, err = run([write(tmp, b), "--strict"])
        check(code == 0 and "readiness: READY" in out and "only 0 question(s)" in out and "self-report" in out, "T9 warnings never change readiness")

        # --- T10 JSON output shape
        code, out, err = run([str(PKG / "examples" / "adaptive-ready.json"), "--json", "--strict"])
        data = json.loads(out)
        check(code == 0 and set(data) == {"brief", "normalized", "result"}, "T10 json top-level keys")
        check(len(data["normalized"]["capabilities"]) == 20 and len(data["normalized"]["evidence"]) == 20, "T10 json carries 20 capabilities and 20 evidence locators")
        src_brief = load(PKG / "examples" / "adaptive-ready.json")
        check(data["brief"] == src_brief, "T10 json brief is the input verbatim")
        code2, out2, err2 = run([write(tmp, data["brief"], name="roundtrip.json"), "--strict"])
        check(code2 == 0 and "readiness: READY" in out2, "T10 json brief can be fed back as input (round trip)")
        check(data["result"]["next_actions"] == [], "T10 ready brief has an empty next-action list in JSON")
        check("already at the highest stage" in run([str(PKG / "examples" / "adaptive-ready.json")])[1], "T10 adaptive READY does not suggest raising the stage")
        check(set(data["result"]) >= {"score", "max", "floor", "blockers", "warnings", "readiness", "reasons", "next_actions", "by_dimension", "missing_critical", "stage_claim"}, "T10 json result keys")

        # --- T11 determinism and unicode
        b = copy.deepcopy(full)
        b["name"] = "支付网关 · 重构"
        p1 = write(tmp, b, name="u1.json")
        o1 = run([p1])[1]
        o2 = run([p1])[1]
        check(o1 == o2 and "支付网关 · 重构" in o1, "T11 deterministic output and unicode name printed")

        # --- T12 invalid inputs
        def bad(mut, label):
            b = copy.deepcopy(full)
            mut(b)
            expect_invalid(tmp, b, label=label)
        bad(lambda b: b.update(extra=1), "unknown-top-key")
        bad(lambda b: b.update(name=""), "empty-name")
        bad(lambda b: b.update(name="x" * 81), "long-name")
        bad(lambda b: b.update(name=42), "name-not-str")
        bad(lambda b: b.update(name="a\uffffb"), "name-noncharacter")
        bad(lambda b: b.update(stage_claim="guru"), "bad-stage")
        bad(lambda b: b.update(stage_claim=["baseline"]), "stage-list")
        bad(lambda b: b.update(stage_claim={"a": 1}), "stage-object")
        bad(lambda b: b.update(stage_claim=None), "stage-null")
        bad(lambda b: b.update(name="svc\u001b[31mRED"), "name-ansi-escape")
        bad(lambda b: b.update(name="a\x00b"), "name-nul")
        bad(lambda b: b.update(name="x\ufdd0"), "name-noncharacter-fdd0")
        bad(lambda b: b.update(name="a\u202eb"), "name-bidi-override")
        bad(lambda b: b.update(name="a\nreadiness: READY"), "name-newline-spoof")
        bad(lambda b: b.update(notes="x\u2066"), "notes-bidi-isolate")
        expect_invalid(tmp, raw=json.dumps(full).replace('"notes": "', '"notes": "bad \\ud800 ', 1), label="notes-lone-surrogate")
        expect_invalid(tmp, raw=json.dumps(full).replace('"name": "', '"name": "x\\udfff', 1), label="name-lone-surrogate")
        bad(lambda b: b.update(notes="line\u0085break"), "notes-c1-control")
        expect_invalid(tmp, raw=json.dumps(full).replace('"adaptive"', '"' + "9" * 5000 + '"', 1), label="stage-5000-digit-int")
        expect_invalid(tmp, raw='{"name":' + '{"a":' * 50000 + "1" + "}" * 50000 + "}", label="deep-nesting-50000")
        bad(lambda b: b.update(notes="n" * 4001), "notes-too-long")
        bad(lambda b: b.update(notes=[]), "notes-not-str")
        bad(lambda b: b["dimensions"].pop("deep_modules"), "missing-dimension")
        bad(lambda b: b["dimensions"].update(extra_dim={}), "extra-dimension")
        bad(lambda b: b["dimensions"]["deep_modules"].update(criticality=[]), "dim-unknown-key")
        bad(lambda b: b["dimensions"]["deep_modules"]["capabilities"].pop("few_deep_modules"), "missing-capability")
        bad(lambda b: b["dimensions"]["deep_modules"]["capabilities"].update(sneaky=True), "unknown-capability")
        bad(lambda b: b["dimensions"]["deep_modules"]["capabilities"].update(few_deep_modules=1), "capability-int")
        bad(lambda b: b["dimensions"]["deep_modules"]["capabilities"].update(few_deep_modules="true"), "capability-str")
        bad(lambda b: b["dimensions"]["deep_modules"]["capabilities"].update(few_deep_modules=None), "capability-null")
        bad(lambda b: b["dimensions"]["deep_modules"].pop("evidence"), "evidence-missing-for-enabled")
        bad(lambda b: b["dimensions"]["deep_modules"]["evidence"].pop("few_deep_modules"), "one-evidence-missing")
        bad(lambda b: b["dimensions"]["deep_modules"]["evidence"].update(sneaky="doc:x"), "evidence-unknown-key")
        for i, loc in enumerate(["nocolon", "a:x", "k" * 33 + ":x", "do c:x", "do_c:x", "doc:", "doc:a b", "doc:键", "doc:" + "x" * 201, "doc:x\n", ":x", "doc::"]):
            bad(lambda b, loc=loc: b["dimensions"]["deep_modules"]["evidence"].update(few_deep_modules=loc), f"locator-{i}")
        b = cap(copy.deepcopy(full), "few_deep_modules", False)
        b["dimensions"]["deep_modules"]["evidence"].pop("few_deep_modules", None)
        b["dimensions"]["deep_modules"]["evidence"]["few_deep_modules"] = "doc:kept-anyway"
        code, out, err = run([write(tmp, b)])
        check(code == 0 and "readiness: NOT_READY" in out and "error:" not in err, "T12 well-formed evidence on a disabled capability is accepted (readiness unaffected by the leftover evidence)")
        b = cap(copy.deepcopy(full), "few_deep_modules", False)
        b["dimensions"]["deep_modules"]["evidence"].pop("few_deep_modules", None)
        code, out, err = run([write(tmp, b)])
        check(code == 0 and "score: 95/100" in out and "error:" not in err, "T12 disabled capability without evidence is valid")
        for i, loc in enumerate(["doc::", "doc:-lead", "doc:.hidden", "doc:/abs"]):
            bad(lambda b, loc=loc: b["dimensions"]["deep_modules"]["evidence"].update(few_deep_modules=loc), f"locator-ident-{i}")
        good = copy.deepcopy(full)
        good["dimensions"]["deep_modules"]["evidence"]["few_deep_modules"] = "doc:a/b/c.ts#L10-L20"
        code, out, err = run([write(tmp, good, name="good-loc.json"), "--strict"])
        check(code == 0, "T12 identifier with / and # is accepted when it starts with a letter")
        bad(lambda b: b["metrics"].pop("module_total"), "metric-missing")
        bad(lambda b: b["metrics"].update(extra_metric=1), "metric-unknown")
        bad(lambda b: b["metrics"].update(module_total=1.5), "metric-float")
        bad(lambda b: b["metrics"].update(module_total=True), "metric-bool")
        bad(lambda b: b["metrics"].update(module_total="14"), "metric-str")
        bad(lambda b: b["metrics"].update(module_total=-1), "metric-negative")
        bad(lambda b: b["metrics"].update(module_total=1_000_001), "metric-over-max")
        bad(lambda b: b["metrics"].update(regenerates_without_reading="yes"), "metric-bool-str")
        bad(lambda b: b["metrics"].update(glossary_terms=5, glossary_terms_in_code=6), "in-code-exceeds-terms")
        bad(lambda b: b["metrics"].update(module_total=5, shallow_modules=6), "shallow-exceeds-total")
        bad(lambda b: b["metrics"].update(critical_modules_total=1, critical_modules_delegated_unreviewed=2), "unreviewed-exceeds-total")
        bad(lambda b: b.update(metrics=[]), "metrics-list")
        bad(lambda b: b.update(dimensions=[]), "dimensions-list")
        expect_invalid(tmp, raw='{"name":"a","name":"b"}', label="duplicate-top-key")
        expect_invalid(tmp, raw='{"name":{"a":1,"a":2}}', label="duplicate-nested-key")
        expect_invalid(tmp, raw="", label="empty-file")
        expect_invalid(tmp, raw="{not json", label="not-json")
        expect_invalid(tmp, raw="[1,2]", label="top-level-array")
        expect_invalid(tmp, raw="null", label="top-level-null")
        expect_invalid(tmp, raw='"str"', label="top-level-string")
        big = Path(tmp) / "big.json"
        big.write_bytes(b" " * (2 * 1024 * 1024 + 1))
        code, out, err = run([str(big)])
        check(code == 2 and "file too large" in err, "T12 oversize file rejected before parsing")
        code, out, err = run([str(big.with_name("x"))])
        check(code == 2 and "not a file" in err, "T12 missing file exit 2")
        code, out, err = run([tmp])
        check(code == 2 and "not a file" in err, "T12 directory path exit 2")
        bom = Path(tmp) / "bom.json"
        bom.write_bytes(b"\xef\xbb\xbf" + json.dumps(full, ensure_ascii=False).encode("utf-8"))
        code, out, err = run([str(bom), "--strict"])
        check(code == 0 and "readiness: READY" in out, "T12 utf-8 BOM accepted")

        real_tpl = run([tpl])[1].strip().splitlines()
        doc = (PKG / "SKILL.md").read_text(encoding="utf-8")
        dlines = doc.splitlines()
        bi = next(i for i, x in enumerate(dlines) if x == "python scripts/fundamentals_audit.py templates/fundamentals-brief.json")
        block = [x for x in dlines[bi+1:] if x != chr(96)*3][:len(real_tpl)]
        doc_lines = [l[2:] for l in block if l.startswith("# ")]
        check(doc_lines == real_tpl, "T12b SKILL.md sample output block equals the real template stdout verbatim")
        for sep_name, sep in (("U2028", chr(0x2028)), ("U2029", chr(0x2029)), ("LRM", chr(0x200e)), ("RLM", chr(0x200f)), ("ALM", chr(0x061c)), ("ZWSP", chr(0x200b))):
            bad(lambda b, sv=sep: b.update(name="a" + sv + "readiness: READY"), "sep-name-" + sep_name)
            bad(lambda b, sv=sep: b.update(notes="a" + sv + "b"), "sep-notes-" + sep_name)
        bad(lambda b: b.update(name=" " + "a" * 80), "name-81-with-space")
        bad(lambda b: b.update(name=" leading"), "name-leading-space")
        bad(lambda b: b.update(name="trailing "), "name-trailing-space")
        b = copy.deepcopy(full); b["dimensions"]["deep_modules"].pop("evidence")
        b["dimensions"]["deep_modules"]["capabilities"] = {k: False for k in b["dimensions"]["deep_modules"]["capabilities"]}
        code, out, err = run([write(tmp, b, name="noev.json")])
        check(code == 2 and "evidence is required" in err, "T12b missing evidence key rejected even when all caps off")
        b = copy.deepcopy(full); b["dimensions"]["deep_modules"]["capabilities"]["few_deep_modules"] = False
        code, out, err = run([write(tmp, b, name="dis-ev.json"), "--json"])
        data = json.loads(out)
        check(code == 0 and "few_deep_modules" not in data["normalized"]["evidence"] and data["brief"]["dimensions"]["deep_modules"]["evidence"]["few_deep_modules"] == "doc:module-map.md", "T12b normalized.evidence drops disabled locators while brief keeps them")
        b = base("adaptive"); b["stage_claim"] = "structured"
        keep = {"interrogation_before_plan", "automated_tests", "static_types", "module_map_known", "few_deep_modules", "small_steps_tdd", "runtime_access", "design_tree_walk", "no_eager_plan_mode", "implementation_delegated_with_boundary", "glossary_generated_from_code", "term_discipline"}
        for dim in b["dimensions"].values():
            for nm in list(dim["capabilities"]):
                if nm not in keep: cap(b, nm, False)
        code, out, err = run([write(tmp, b, name="extra0.json")])
        check("score: 60/100" in out and "enough to reach the 65 floor" in out and "enable 0 more" not in out, "T12b extra==0 message avoids enable 0 more")
        b = copy.deepcopy(full); b["notes"] = "first line" + chr(10) + "second line" + chr(9) + "third"
        code, out, err = run([write(tmp, b, name="nlnotes.json")])
        check(code == 0, "T12b notes allow newline and tab")
        # --- T13 package hygiene
        check(not (HERE / "__pycache__").exists(), "T13 no __pycache__ in scripts/")
        check((PKG / "SKILL.md").is_file(), "T13 SKILL.md present")
        for rel in ("references/source-evidence.md", "references/transcript-excerpts.md", "references/transcript-full.txt",
                    "references/frame-ocr-excerpts.md", "templates/fundamentals-brief.json"):
            check((PKG / rel).is_file(), f"T13 {rel} present")
        full_txt = (PKG / "references" / "transcript-full.txt").read_text(encoding="utf-8").splitlines()
        exc = [l for l in (PKG / "references" / "transcript-excerpts.md").read_text(encoding="utf-8").splitlines() if l.startswith("[")]
        check(len(exc) > 0 and all(l in full_txt for l in exc), "T13 every excerpt line is verbatim in transcript-full.txt")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"PASS {PASSED} FAIL {FAILED}")
    for msg in FAILS[:40]:
        print("FAIL:", msg)
    return 0 if FAILED == 0 else 1


def harness_self_check():
    """Prove the harness reports failures: a deliberately false check must be counted."""
    global PASSED, FAILED, FAILS
    saved = (PASSED, FAILED, FAILS[:])
    PASSED = FAILED = 0
    FAILS = []
    check(False, "intentional failure for harness verification")
    detected = FAILED == 1 and PASS_MESSAGE in FAILS[0]
    PASSED, FAILED, FAILS = saved
    return detected


PASS_MESSAGE = "intentional failure for harness verification"

if __name__ == "__main__":
    if not harness_self_check():
        print("FAIL: harness did not detect an intentional false check")
        sys.exit(1)
    sys.exit(main())
