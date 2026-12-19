#!/usr/bin/env python3
"""Self-check: full unittest suite + catalog integrity + contract/audit smoke path."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
TESTS = ROOT / "tests"
EXAMPLES = ROOT / "examples"
MIN_TESTS = 141


def fail(message, detail=""):
    print("SELFCHECK FAIL: " + message)
    if detail:
        print(detail)
    return False


def main():
    ok = True
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    # 1. Catalog integrity (hash, counts, uniqueness, aliases, contrast).
    sys.path.insert(0, str(SCRIPTS))
    try:
        import catalog as cat
        catalog = cat.load_catalog()
        cat.validate_aliases(catalog)
        min_ratio = min(
            c["ratio"] for p in catalog["palettes"] for c in cat.palette_contrast(p)
        )
        if min_ratio < 4.5:
            ok = fail("palette contrast below 4.5", "min_ratio=%.2f" % min_ratio) and ok
        print("catalog ok: palettes=%d min_contrast=%.2f" % (len(catalog["palettes"]), min_ratio))
    except Exception as exc:  # noqa: BLE001
        return 1 if fail("catalog integrity", str(exc)) else 1

    # 2. Full unit test suite.
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", str(TESTS), "-q"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", env=env, timeout=300,
    )
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    tail = "\n".join(combined.strip().splitlines()[-6:])
    print(tail)
    if proc.returncode != 0:
        ok = fail("unittest suite returned %d" % proc.returncode, tail) and ok
    match = re.search(r"Ran (\d+) tests?", combined)
    count = int(match.group(1)) if match else 0
    if count < MIN_TESTS:
        ok = fail("test count below minimum", "ran=%d min=%d" % (count, MIN_TESTS)) and ok
    if "skipped=" in combined:
        ok = fail("tests were skipped", tail) and ok

    # 3. CLI smoke path: plan -> audit clean (PASS) + audit slop (FAIL).
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        contract_json = td_path / "contract.json"
        contract_md = td_path / "contract.md"
        plan = subprocess.run(
            [sys.executable, str(SCRIPTS / "contract.py"), "plan",
             "healthcare booking for seniors, calm and trustworthy",
             "--product", "Healthcare App", "--stack", "react",
             "--data", "trend over time", "--motion", "3", "--project", "CareLoop",
             "--out", str(contract_json), "--md", str(contract_md), "--force"],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        if plan.returncode != 0 or not contract_json.exists() or not contract_md.exists():
            ok = fail("contract.py plan smoke failed", plan.stderr + plan.stdout) and ok
        else:
            data = json.loads(contract_json.read_text(encoding="utf-8"))
            if data.get("product", {}).get("product_type") != "Healthcare App":
                ok = fail("contract smoke picked wrong product") and ok
            if not all(c["pass"] for c in data["palette"]["contrast"]):
                ok = fail("contract smoke contrast gate not all pass") and ok
            if not data.get("ux_guidelines") or not data.get("stack_guidance"):
                ok = fail("contract smoke missing ux or stack guidance") and ok
            print("contract smoke ok: %s / %s / %s" % (
                data["style"]["name"], data["typography"]["name"], data["chart"]["best_chart"]))

        clean = subprocess.run(
            [sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-clean"),
             "--contract", str(contract_json), "--strict", "--json"],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        if clean.returncode != 0:
            ok = fail("audit demo-clean expected PASS", clean.stdout + clean.stderr) and ok
        else:
            clean_data = json.loads(clean.stdout)
            if clean_data["findings"]:
                ok = fail("audit demo-clean has findings", json.dumps(clean_data["findings"], ensure_ascii=False)) and ok
            else:
                print("audit clean smoke ok: verdict=%s files=%d" % (
                    clean_data["verdict"], len(clean_data["files_scanned"])))

        slop = subprocess.run(
            [sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-slop"),
             "--contract", str(contract_json), "--strict", "--json"],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        if slop.returncode != 1:
            ok = fail("audit demo-slop expected exit 1, got %d" % slop.returncode, slop.stderr) and ok
        else:
            slop_data = json.loads(slop.stdout)
            rules = {f["rule"] for f in slop_data["findings"]}
            must = {"a11y-img-alt", "a11y-control-label", "a11y-form-label", "slop-purple-gradient",
                    "contract-color-drift", "contract-font-drift", "a11y-outline-removed"}
            missing = sorted(must - rules)
            if missing:
                ok = fail("audit demo-slop missing expected rules", ", ".join(missing)) and ok
            if slop_data["summary"]["errors"] < 5 or slop_data["summary"]["warnings"] < 10:
                ok = fail("audit demo-slop counts too low", json.dumps(slop_data["summary"])) and ok
            slop2 = subprocess.run(
                [sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-slop"),
                 "--contract", str(contract_json), "--strict", "--json"],
                capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
            )
            if slop2.stdout != slop.stdout:
                ok = fail("audit output is not deterministic") and ok
            print("audit slop smoke ok: errors=%d warnings=%d rules=%d" % (
                slop_data["summary"]["errors"], slop_data["summary"]["warnings"], len(rules)))

        # 4. Overwrite protection and bad-input exit code.
        again = subprocess.run(
            [sys.executable, str(SCRIPTS / "contract.py"), "plan", "x", "--product", "Healthcare App",
             "--out", str(contract_json)],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        if again.returncode != 2:
            ok = fail("contract overwrite protection failed") and ok
        bad = subprocess.run(
            [sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-clean"),
             "--contract", str(td_path / "missing.json")],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        if bad.returncode != 2:
            ok = fail("audit missing contract expected exit 2") and ok

    if not ok:
        return 1
    print("SELFCHECK PASS: %d tests + catalog integrity + contract/audit smoke path" % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())

