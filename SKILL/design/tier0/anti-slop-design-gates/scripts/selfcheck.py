#!/usr/bin/env python3
"""Self-check: catalog integrity + full unittest suite + plan/audit CLI smoke paths."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
TESTS = ROOT / "tests"
EXAMPLES = ROOT / "examples"
MIN_TESTS = 133


def fail(message, detail=""):
    print("SELFCHECK FAIL: " + message)
    if detail:
        print(detail)
    return False


def run(cmd, env, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=timeout)


def main():
    ok = True
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    # 1. Catalog integrity and citation resolution.
    sys.path.insert(0, str(SCRIPTS))
    try:
        import catalog as cat
        import audit
        catalog = cat.load_catalog(cat.ROOT)
        data = cat.stats(catalog)
        gate_ids = {gate["id"] for gate in catalog["gates"]}
        for rule_id, meta in audit.RULE_META.items():
            cite = meta.get("cite", "")
            if not cite.startswith("gates.md#") or cite.split("#", 1)[1] not in gate_ids:
                return 1 if fail("audit rule citation does not resolve", rule_id + " -> " + cite) else 1
        print("catalog ok: sha=%s gates=%d floor=%d reflex=%d themes=%d jobs=%d macros=%d photos=%d rules=%d" % (
            cat.load_manifest(cat.ROOT)["catalog_sha256"][:12], data["gates"], data["floor"],
            data["reflex"], data["themes"], data["jobs"], data["macrostructures"], data["photos"],
            len(audit.RULE_META)))
    except Exception as exc:  # noqa: BLE001
        return 1 if fail("catalog integrity", str(exc)) else 1

    # 2. Full unittest suite.
    proc = run([sys.executable, "-m", "unittest", "discover", "-s", str(TESTS), "-q"], env, timeout=300)
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    tail = "\n".join(combined.strip().splitlines()[-8:])
    print(tail)
    if proc.returncode != 0:
        ok = fail("unittest suite returned %d" % proc.returncode, tail) and ok
    match = re.search(r"Ran (\d+) tests?", combined)
    count = int(match.group(1)) if match else 0
    if count < MIN_TESTS:
        ok = fail("test count below minimum", "ran=%d min=%d" % (count, MIN_TESTS)) and ok
    if "skipped=" in combined:
        ok = fail("tests were skipped", tail) and ok

    # 3. plan smoke: deterministic files and selected theme tokens.
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        plan_json = td_path / "plan.json"
        plan_md = td_path / "plan.md"
        args = [
            sys.executable, str(SCRIPTS / "plan.py"),
            "clinic appointment booking for seniors, calm and trustworthy",
            "--job", "book", "--pick", "cobalt", "--project", "CareLoop",
            "--out", str(plan_json), "--md", str(plan_md), "--force",
        ]
        first = run(args, env)
        if first.returncode != 0 or not plan_json.exists() or not plan_md.exists():
            ok = fail("plan.py smoke failed", first.stderr + first.stdout) and ok
        else:
            first_json = plan_json.read_bytes()
            first_md = plan_md.read_bytes()
            data_plan = json.loads(first_json.decode("utf-8"))
            if data_plan["job"]["slug"] != "book" or data_plan["direction"]["selected_theme"]["slug"] != "cobalt":
                ok = fail("plan smoke picked wrong job or theme") and ok
            if "--color-accent" not in data_plan["direction"]["selected_theme"]["tokens_css"]:
                ok = fail("plan smoke selected theme lacks tokens") and ok
            second = run(args, env)
            if second.returncode != 0 or plan_json.read_bytes() != first_json or plan_md.read_bytes() != first_md:
                ok = fail("plan.py output is not deterministic") and ok
            print("plan smoke ok: job=%s theme=%s candidates=%d" % (
                data_plan["job"]["slug"], data_plan["direction"]["selected_theme"]["slug"],
                len(data_plan["direction"]["shortlist"])))

        # 4. audit clean smoke.
        clean = run([sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-clean"),
                     "--strict", "--require-stamp", "--json"], env)
        if clean.returncode != 0:
            ok = fail("audit demo-clean expected PASS", clean.stdout + clean.stderr) and ok
        else:
            clean_data = json.loads(clean.stdout)
            if clean_data["verdict"] != "PASS" or clean_data["findings"]:
                ok = fail("audit demo-clean has findings", json.dumps(clean_data["findings"], ensure_ascii=False)) and ok
            else:
                print("audit clean smoke ok: verdict=PASS files=%d" % len(clean_data["files_scanned"]))

        # 5. audit slop smoke: all rules, exit 1.
        slop = run([sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-slop"),
                    "--strict", "--require-stamp", "--json"], env)
        if slop.returncode != 1:
            ok = fail("audit demo-slop expected exit 1, got %d" % slop.returncode, slop.stderr) and ok
        else:
            slop_data = json.loads(slop.stdout)
            hit_rules = {finding["rule"] for finding in slop_data["findings"]}
            missing = sorted(set(audit.RULE_META) - hit_rules)
            if missing:
                ok = fail("audit demo-slop does not hit every rule", ", ".join(missing)) and ok
            else:
                print("audit slop smoke ok: rules=%d findings=%d errors=%d warnings=%d" % (
                    len(hit_rules), slop_data["summary"]["total"], slop_data["summary"]["errors"],
                    slop_data["summary"]["warnings"]))

        # 6. accept path: warnings-only page passes when its warn rules are accepted;
        # Floor error rules can never be accepted.
        warn_dir = td_path / "warn-only"
        warn_dir.mkdir()
        (warn_dir / "snippet.jsx").write_text(
            "<div className=\"bg-indigo-500\">All rights reserved.</div>", encoding="utf-8")
        accepted = run([sys.executable, str(SCRIPTS / "audit.py"), str(warn_dir), "--strict", "--json",
                        "--accept", "reflex-tailwind-swatch,reflex-stock-footer"], env)
        if accepted.returncode != 0 or json.loads(accepted.stdout)["verdict"] != "PASS":
            ok = fail("audit warn accept path did not pass", accepted.stderr + accepted.stdout) and ok
        else:
            print("audit accept smoke ok: accepted=%d" % json.loads(accepted.stdout)["summary"]["accepted"])
        floor_reject = run([sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-slop"),
                            "--accept", "floor-raw-color-literal"], env)
        if floor_reject.returncode != 2 or "cannot accept Floor error rule" not in floor_reject.stderr:
            ok = fail("audit Floor error accept expected exit 2", floor_reject.stderr) and ok

        unknown = run([sys.executable, str(SCRIPTS / "audit.py"), str(EXAMPLES / "demo-clean"),
                       "--accept", "made-up-rule"], env)
        if unknown.returncode != 2:
            ok = fail("audit unknown --accept expected exit 2", unknown.stderr) and ok

    if ok:
        print("SELFCHECK PASS: catalog + %d tests + plan/audit smoke path" % count)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
