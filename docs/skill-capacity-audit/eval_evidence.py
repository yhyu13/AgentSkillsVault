"""Attach evidence to the exact package it measured, never to a name alone."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

VAULT = Path(__file__).resolve().parents[2]
BENCH = VAULT / "SKILL/agents/tier0/skill-ablation-bench/scripts/paired_report.py"
VERDICTS = {"PASS", "WRONG", "ABSTAIN", "TIMEOUT", "ERROR"}


def routing_result(row):
    """Keep all trials, including failures. A single success is not stability."""
    verdicts = row.get("verdicts", [row.get("verdict")])
    if (not isinstance(verdicts, list) or not verdicts
            or any(not isinstance(v, str) or v not in VERDICTS for v in verdicts)
            or type(row.get("runs", len(verdicts))) is not int
            or row.get("runs", len(verdicts)) != len(verdicts)):
        raise ValueError(f"{row.get('skill')}: invalid routing trials")
    result = verdicts[0] if len(set(verdicts)) == 1 else "MIXED"
    if row.get("verdict", result) not in [result, *verdicts]:
        raise ValueError(f"{row.get('skill')}: summary contradicts trial records")
    return result, verdicts


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate evidence field: {key}")
        result[key] = value
    return result


def load_records(path, key):
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
    if not isinstance(data, dict) or not isinstance(data.get(key), list):
        raise ValueError(f"{path}: expected a {key} array")
    out = {}
    for row in data[key]:
        name = row.get("skill") if isinstance(row, dict) else None
        if not isinstance(name, str) or not name.strip() or name in out:
            raise ValueError(f"{path}: missing or duplicate skill {name!r}")
        digest = row.get("package_sha256")
        if digest is not None and (not isinstance(digest, str) or not re.fullmatch("[0-9a-fA-F]{64}", digest)):
            raise ValueError(f"{name}: invalid package_sha256")
        if key == "results":
            verdict, trials = routing_result(row)
            row = dict(row, verdict=verdict, verdicts=trials)
        else:
            q = row.get("quality")
            if type(q) not in (int, float) or not 0 <= q <= 10 or not math.isfinite(q):
                raise ValueError(f"{name}: expected a finite review score in [0,10]")
            if digest:
                for field in ("reviewer", "date", "origin", "note", "verdict"):
                    if not isinstance(row.get(field), str) or not row[field].strip():
                        raise ValueError(f"{name}: versioned review needs {field}")
        out[name] = row
    return out


def binding(row, digest):
    if not row:
        return "unmeasured"
    if not row.get("package_sha256"):
        return "unversioned"
    return "current" if row["package_sha256"].lower() == digest else "stale"


def attach(row, routing, reviews):
    name, digest = row["skill"], row["package_sha256"]
    test, review = routing.get(name, {}), reviews.get(name, {})
    rb, qb = binding(test, digest), binding(review, digest)
    row.update(
        routing_state=rb, quality_state=qb,
        routing_sha256=test.get("package_sha256") or "",
        review_sha256=review.get("package_sha256") or "",
        routing_verdict=test.get("verdict", "") if rb == "current" else "",
        routing_history=test.get("verdict", "") if rb != "current" else "",
        routing_trials=json.dumps(dict(Counter(test.get("verdicts", []))), sort_keys=True),
        quality=review.get("quality", "") if qb == "current" else "",
        quality_verdict=review.get("verdict", "") if qb == "current" else "",
        quality_history=review.get("quality", "") if qb != "current" else "",
        reviewer=review.get("reviewer", ""), review_date=review.get("date", ""),
        review_origin=review.get("origin", ""),
        task_state="unmeasured", test_state="unmeasured",
    )


def paired(directory: Path, digest: str):
    """Only use the vault's trusted reader. Never execute code in the target."""
    spec = importlib.util.spec_from_file_location("vault_paired_report", BENCH)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    plan, plan_sha = bench.load_frozen_plan(directory / "plan.json", directory / "protocol.md")
    if plan["arms"]["B"] != digest:
        raise ValueError("experiment arm B does not match this package_sha256")
    index = (directory / "evidence.json").read_bytes()
    evidence = bench.read_evidence(index.decode("utf-8-sig"))
    trials_hash = hashlib.sha256()
    with (directory / "trials.jsonl").open("rb") as handle:
        pairs = bench.read_pairs(bench.hashed_lines(handle, trials_hash), plan, plan_sha, evidence)
    count = bench.verify_proof_objects(evidence, directory / "objects")
    code, result = bench.summarize(plan, pairs)
    result.update(plan_sha256=plan_sha, trials_sha256=trials_hash.hexdigest(),
                  evidence_index_sha256=hashlib.sha256(index).hexdigest(),
                  protocol_sha256=plan["protocol_sha256"], fingerprints=plan["arms"],
                  proof_objects_verified=count)
    if code:
        # Never display even a positive delta as a benefit when a guard failed.
        result.pop("B_minus_A", None)
        result.pop("case_B_minus_A", None)
    else:
        deltas = [case["single_attempt_rate"] for case in result["case_B_minus_A"].values()]
        result["case_counts"] = dict(wins=sum(x > 0 for x in deltas),
                                     ties=sum(x == 0 for x in deltas), losses=sum(x < 0 for x in deltas))
    return code, result


def _test_worker(path):
    """Isolate unittest imports and preserve the difference between a failure and a crash."""
    import contextlib
    import os
    import unittest

    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        suite = unittest.defaultTestLoader.discover(str(path.parent), pattern=path.name)
        result = unittest.TextTestRunner(stream=sink).run(suite)
    incomplete = bool(result.skipped or result.expectedFailures or not result.testsRun)
    state = ("error" if result.errors else "failed" if not result.wasSuccessful()
             else "incomplete" if incomplete else "passed")
    print(json.dumps({
        "state": state, "run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses),
        "problems": [{"test": test.id(), "type": trace.strip().splitlines()[-1].split(":")[0]}
                     for test, trace in result.errors + result.failures],
    }))


def run_tests(root, relative, digest, snapshot):
    """Only called on explicit --run-unittest. Isolation is NOT sandboxing."""
    root = root.resolve(strict=True)
    path = (root / relative).resolve(strict=True)
    if (Path(relative).is_absolute() or not path.is_relative_to(root)
            or not path.is_file() or not re.fullmatch(r"[a-zA-Z_]\w*\.py", path.name)):
        raise ValueError("specify one trusted Python unittest file inside the skill directory")
    result = {"file": path.relative_to(root).as_posix(), "package_sha256": digest}
    try:
        proc = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(path)],
                              cwd=root, capture_output=True, timeout=60)
        result["worker_exit"] = proc.returncode
        if proc.returncode:
            result["state"] = "worker_error"
        else:
            result.update(json.loads(proc.stdout))
    except subprocess.TimeoutExpired:
        result["state"] = "timeout"
    except (ValueError, TypeError):
        result["state"] = "worker_error"
    if snapshot(root)[0] != digest:
        result["state"] = "package_changed"
    return result


if __name__ == "__main__":
    _test_worker(Path(sys.argv[1]))
