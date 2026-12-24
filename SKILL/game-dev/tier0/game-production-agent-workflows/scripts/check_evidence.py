"""Check a local run record against a separately frozen release-review policy."""
import argparse
import hashlib
import json
import re
from pathlib import Path

STATUSES = {"pass", "fail", "unknown"}


def read_json(path):
    def unique_fields(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON field: {key}")
            result[key] = value
        return result

    result = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(result, dict) or type(result.get("schema_version")) is not int or result["schema_version"] != 1:
        raise ValueError(f"{path.name} must be a JSON object with schema_version 1")
    return result


def require_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value


def verify_artifact(item, root, check_id, snapshot, catalog):
    if not isinstance(item, dict):
        raise ValueError("evidence entry must be an object")
    name = require_text(item.get("file"), "evidence file")
    path = Path(name)
    digest = require_text(item.get("sha256"), "evidence sha256")
    if path.anchor or ".." in path.parts or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("evidence must use a local relative path and lowercase SHA-256")
    binding = catalog.get(name)
    if not isinstance(binding, dict) or binding.get("check_id") != check_id or binding.get("snapshot") != snapshot:
        raise ValueError(f"evidence catalog has no matching check and snapshot: {check_id} {path}")
    if binding.get("sha256") != digest:
        raise ValueError(f"evidence digest differs from catalog: {path}")
    real_path = (root / path).resolve(strict=True)
    if not real_path.is_relative_to(root) or not real_path.is_file():
        raise ValueError("evidence must resolve to a file under the run folder")
    checksum = hashlib.sha256()
    with real_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            checksum.update(chunk)
    if checksum.hexdigest() != digest:
        raise ValueError(f"evidence digest mismatch: {path}")


def check(policy_path, run_path):
    policy, run = read_json(policy_path), read_json(run_path)
    root = run_path.resolve().parent
    run_id = require_text(run.get("run_id"), "run_id")
    snapshot = require_text(policy.get("snapshot"), "policy snapshot")
    if run.get("snapshot") != snapshot:
        raise ValueError("run snapshot differs from policy snapshot")
    required = policy.get("required_checks")
    if not isinstance(required, list) or not required:
        raise ValueError("policy required_checks must be a nonempty list")
    required_ids = {require_text(item, "required check ID") for item in required}
    if len(required) != len(required_ids):
        raise ValueError("duplicate policy check ID")
    trusted = policy.get("trusted_statuses")
    if not isinstance(trusted, dict) or set(trusted) != required_ids:
        raise ValueError("policy trusted_statuses must cover exactly the required checks")
    for key, status in trusted.items():
        if require_text(status, f"trusted {key} status") not in STATUSES:
            raise ValueError(f"invalid trusted status: {key}")
    catalog = policy.get("evidence_catalog")
    if not isinstance(catalog, dict):
        raise ValueError("policy evidence_catalog must be an object")
    checks = run.get("checks")
    if not isinstance(checks, list):
        raise ValueError("run checks must be a list")

    found = {}
    for item in checks:
        if not isinstance(item, dict):
            raise ValueError("check record must be an object")
        key = require_text(item.get("id"), "check ID")
        if key not in required_ids or key in found:
            raise ValueError(f"unexpected or repeated check: {key}")
        status = require_text(item.get("status"), f"{key} status")
        evidence = item.get("evidence")
        if status not in STATUSES or not isinstance(evidence, list):
            raise ValueError(f"{key} has invalid status or evidence")
        if status != trusted[key]:
            raise ValueError(f"reported status for {key} disagrees with trusted status {trusted[key]}")
        if status != "unknown" and not evidence:
            raise ValueError(f"{key} needs evidence for {status}")
        for artifact in evidence:
            verify_artifact(artifact, root, key, snapshot, catalog)
        found[key] = status
    if required_ids != set(found):
        raise ValueError(f"missing check records: {', '.join(sorted(required_ids - set(found)))}")

    if "fail" in found.values():
        verdict = "blocked"
    elif "unknown" in found.values():
        verdict = "needs_evidence"
    else:
        verdict = "ready_for_review"
    if run.get("verdict") != verdict:
        raise ValueError(f"verdict mismatch: expected {verdict}")
    return {"ok": True, "run_id": run_id, "snapshot": snapshot, "checks": len(found), "verdict": verdict}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    try:
        result = check(args.policy, args.run)
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=True))
        return 1
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
