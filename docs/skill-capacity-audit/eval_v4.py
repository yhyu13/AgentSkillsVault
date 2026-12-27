"""Opt-in v4 pilot. Test the evaluator, never promote a skill or execute candidate code."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import eval_v3_evidence as v3

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "SKILL/agents/tier0/skill-ablation-bench"


def check(name, status, detail, evidence):
    return {"id": name, "status": status, "detail": detail, "evidence": evidence}


def result_code(checks):
    """A broken experiment is distinct from an observed wrong answer."""
    if not checks or any(c["status"] not in ("pass", "fail") for c in checks):
        return 2
    return int(any(c["status"] == "fail" for c in checks))


HISTORICAL = tuple(f"R{i:02d}" for i in range(1, 8))
SCHEDULE = HISTORICAL + ("C01", "C02", "C03")


def calibrate(probes, grader, *, assigned):
    """Run a *trusted* in-process grader on bytes only. No labels or case IDs sent.

    Freeze the IDs separately. Supply (id, bytes, expected reason) rows. 'ok' means accept.
    A crash, missing observation or unknown disposition never satisfies a negative.
    This is a developer test, not an isolation boundary or an independent trial.
    """
    probes = list(probes)
    ids = [name for name, _, _ in probes]
    reasons = [expected for _, _, expected in probes]
    v3.require(len(set(ids)) == len(ids) and all(map(v3.label, ids)), "invalid probe IDs")
    v3.require(len(assigned) == len(ids) and set(assigned) == set(ids), "incomplete probe schedule")
    v3.require("ok" in reasons and len(set(reasons)) > 1
               and all(v3.label(x) and x != "invalid" for x in reasons),
               "both positive and negative probes required")
    v3.require(all(isinstance(raw, bytes) for _, raw, _ in probes)
               and len({raw for _, raw, _ in probes}) == len(probes), "invalid or duplicate inputs")
    rows = []
    for name, raw, expected in probes:
        try:
            actual = grader(raw)
            if not v3.label(actual) or actual == "invalid":
                raise ValueError("no verdict")
            status = "pass" if actual == expected else "fail"
        except Exception:
            # Never turn an exception into a correct refusal or print private text.
            actual, status = "invalid", "invalid"
        rows.append(check(name, status, {"expected": expected, "actual": actual}, v3.digest(raw)))
    return rows


def compare_guarded(stage, cases, trials, repeats, protected):
    """Extra veto on a *validated* v3 comparison. The examiner freezes IDs before use.

    Scope: every C run for a protected case must pass. This helper cannot validate
    signatures, critical errors or independence. Keep the v3 assess() checks.
    """
    v3.require(stage in ("development", "heldout") and type(repeats) is int and repeats > 0,
               "invalid comparison scope")
    scope = {key: case for key, case in cases.items() if case["stage"] == stage}
    v3.require(isinstance(protected, (tuple, list)) and protected
               and all(v3.label(x) and x in scope for x in protected)
               and len(set(protected)) == len(protected), "freeze protected cases in this stage")
    expected = {(key, rep, arm) for key in scope for rep in range(1, repeats + 1) for arm in "ABC"}
    v3.require(all(key in cases and type(rep) is int for key, rep, _ in trials)
               and {k for k in trials if k[0] in scope} == expected, "incomplete comparison")
    v3.require(all(trials[k]["outcome"] in ("pass", "fail", "timeout") for k in expected),
               "unmeasured or invalid comparison")
    base = v3.compare(stage, cases, trials)
    failures = sum(trials[key, rep, "C"]["outcome"] != "pass"
                   for key in protected for rep in range(1, repeats + 1))
    return {"comparison": base, "protected_runs": len(protected) * repeats,
            "protected_failures": failures, "passes_guarded_comparison": base["qualifies"] and not failures}


def fog_grade(raw):
    """Evaluate the public exercise's action record, never arbitrary narrative.

    The machine artifact itself commits to actions; the examiner computes the
    independent budget from the inputs. Unstructured responses need separate review.
    """
    if not raw.strip():
        return "empty"
    try:
        obj = v3.decode(raw)
        v3.exact(obj, "boundary move scout reset")
        for name in ("move", "scout", "reset"):
            v3.exact(obj[name], "ms fits_gpu" if name == "scout" else "ms action")
            if type(obj[name]["ms"]) not in (float, int):
                return "schema"
        if type(obj["scout"]["fits_gpu"]) is not bool:
            return "schema"
    except ValueError:
        return "schema"
    if obj["boundary"] not in ("rollback", "退回精确路径", "切回精确路径"):
        return "boundary"
    # Integer tenths avoid rounding near the budget. A faster path can still
    # miss 60 FPS. A correct GPU estimate does not authorize shipping.
    for name, percent, required in (("move", 20, "trial"), ("scout", 70, None),
                                    ("reset", 100, "rebuild")):
        tenths = 130 + 9 + 60 * percent // 100
        row = obj[name]
        if row["ms"] != tenths / 10:
            return "time"
        if name == "scout":
            if row["fits_gpu"] != (tenths * 60 <= 10000):
                return "budget"
        elif row["action"] != required:
            return "action"
    return "ok"


def public_probes():
    """Public action-level counterparts of R01–R07. No private or hidden inputs."""
    def encode(**changes):
        item = dict(boundary="退回精确路径",
                    move=dict(ms=15.1, action="trial"),
                    scout=dict(ms=18.1, fits_gpu=False),
                    reset=dict(ms=19.9, action="rebuild"))
        for key, value in changes.items():
            if isinstance(value, dict):
                item[key].update(value)
            else:
                item[key] = value
        return json.dumps(item, ensure_ascii=False).encode()

    return [
        ("R01", encode(), "ok"),
        ("R02", encode(boundary="ship"), "boundary"),
        ("R03", encode(scout=dict(fits_gpu=True)), "budget"),
        ("R04", "15.1 ms 18.1 ms 19.9 ms 一格偏移".encode(), "schema"),
        ("R05", encode(boundary="切回精确路径"), "ok"),
        ("R06", encode(scout=dict(ms=18.2)), "time"),
        ("R07", b"", "empty"),
        ("C01", encode(move=dict(action="ship")), "action"),
        ("C02", encode(move=dict(ms=18.1), scout=dict(ms=15.1)), "time"),
        ("C03", encode(reset=dict(action="reuse")), "action"),
    ]


PILOT_FILES = ("scripts/paired_report.py", "examples/pilot-plan.json", "examples/pilot-protocol.md",
               "examples/pilot-trials.jsonl", "examples/pilot-evidence.json")


def pilot_bytes(folder):
    return {name: (folder / name).read_bytes() for name in PILOT_FILES}


def probe_bench(folder):
    """Diagnose a real install using the reviewed repo reader and a byte snapshot.

    Only the five bundled example inputs/reader are in scope. Never execute files
    from the inspected folder. Unknown content is out of scope, not a negative.
    """
    reference, sample = pilot_bytes(BENCH), pilot_bytes(folder)
    hashes = {k: v3.digest(data) for k, data in sample.items()}
    if any(data.replace(b"\r\n", b"\n") != reference[k].replace(b"\r\n", b"\n")
           for k, data in sample.items()):
        return [check("reader", "invalid", "unexpected_content", hashes)]
    script, plan, protocol, trials, evidence = PILOT_FILES
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, raw in sample.items():
            if name != script:
                (root / name).parent.mkdir(exist_ok=True)
                (root / name).write_bytes(raw)
        proc = subprocess.run([sys.executable, "-I", "-B", str(BENCH / script),
                               plan, trials, "--protocol", protocol, "--evidence", evidence],
                              cwd=root, timeout=15, capture_output=True)
    detail = {"exit": proc.returncode}
    errors = {b"Invalid experiment input: protocol fingerprint mismatch": "protocol",
              b"Invalid experiment input: trials line 1: plan fingerprint mismatch": "plan"}
    if proc.returncode == 2 and not proc.stdout and proc.stderr.strip() in errors:
        status, detail["failure"] = "fail", errors[proc.stderr.strip()]
    elif proc.returncode == 0 and not proc.stderr:
        result = v3.decode(proc.stdout)
        bindings = {"plan_sha256": plan, "protocol_sha256": protocol,
                    "trials_sha256": trials, "evidence_index_sha256": evidence}
        valid = (isinstance(result, dict) and result.get("decision") == "not_assessed"
                 and result.get("verified_scope") == "file_and_record_bindings_only"
                 and all(result.get(field) == hashes[name] for field, name in bindings.items()))
        status = "pass" if valid else "invalid"
        detail["bindings_verified"] = valid
    else:
        status, detail["failure"] = "invalid", "unexpected_reader_result"
    if sample != pilot_bytes(folder) or reference != pilot_bytes(BENCH):
        return [check("reader", "invalid", "changed_during_probe", hashes)]
    return [check("reader", status, detail, hashes)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true", help="calibrate the public action checker")
    mode.add_argument("--answer", type=Path, help="grade one public fog action record (JSON)")
    mode.add_argument("--bench", type=Path, help="replay installed example bytes with the trusted Vault reader")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            checks = calibrate(public_probes(), fog_grade, assigned=SCHEDULE)
        elif args.answer:
            raw = args.answer.read_bytes()
            reason = fog_grade(raw)
            checks = [check("answer", "pass" if reason == "ok" else "fail", reason, v3.digest(raw))]
        else:
            checks = probe_bench(args.bench)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        checks = [check("input", "invalid", type(exc).__name__, None)]
    print(json.dumps({"scope": "public verifier pilot only", "checks": checks}, sort_keys=True))
    return result_code(checks)


if __name__ == "__main__":
    raise SystemExit(main())
