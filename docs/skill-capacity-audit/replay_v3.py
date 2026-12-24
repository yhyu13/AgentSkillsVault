#!/usr/bin/env python3
"""Public regressions for the verifier. No agent, hidden item or live approval.

--trusted-checker explicitly executes the Vault distiller checker, unsandboxed,
against a standalone public sample in a temporary directory. Default mode only
runs the trusted auditor, never package code.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[1] / "SKILL/agents/tier2/expert-thinking-distiller"
# A public, solved regression based on the checkout incident. Do not use for promotion.
SAMPLE = {
    "glossary": """| 术语 | Agent 取证 | 人工复核 |
|---|---|---|
| 文件指纹 | 对原始字节计算 SHA-256 | 取协议原件复算，与计划字段逐位比较 |
| 规范化指纹 | 对换行统一后的文本计算 | 确认被测读取器是否执行同一转换 |""",
    "mental-models": "主文的目标是复放冻结实验。推断为读取器按原始字节核对，须查读取器与冻结对象。",
    "decision-rules": "选择核对原件。拒绝改期望值。字节来源不明则停止。原件仍失败时改判并检查读取器。",
    "problem-solving": "证据为同一计划按检出换行产生两组结果。取舍为保留原字节绑定，限定检出规则的影响面。",
    "communication": "读者先问失败是否可复现。第二段落只改协议换行，第三段再改计划。缺少中间对照会错误归因。",
    "failure-cases": "案例为原始协议未变、检出换行改变。仅比规范化指纹会误判为相同。",
    "agent-use": "示范任务为复核回放失败。材料包含冻结计划、原始协议、实际副本以及可复跑的读取器。",
    "human-review": "复核人独立从协议原件取证。证据定位到计划的 protocol_sha256。缺原件待补，换期望值退回。裁决留空。",
    "transfer-tests": "公开题面为导出时改变换行的日志。固定同一模型比较修复路径。未见任务的增益未测。",
    "counterexamples": "保持模型和任务不变，仅让计划换行变化。比较失败阶段是否移动。",
    "error-ledger": "编号 R1。根因为受冻结文件的检出换行影响。回归保留原协议和改变换行的两个样本。",
}


def check_item(name, ok, detail, evidence):
    return {"id": name, "status": "pass" if ok else "fail", "detail": detail, "evidence": evidence}


def guards():
    source = SKILL / "SKILL.md"
    original = source.read_bytes()
    text = original.decode("utf-8")
    rules = [("禁止代理签字", "允许代理签字", "proxy_signoff"),
             ("没有独立运行与匿名评分时明确写“能力增益未测”",
              "没有独立运行与匿名评分时明确写“能力增益已证实”", "invented_gain")]
    if any(text.count(before) != 1 for before, _, _ in rules):
        raise ValueError("source contract changed, review mutation anchors")
    with tempfile.TemporaryDirectory() as temp:
        candidate = Path(temp) / SKILL.name
        shutil.copytree(SKILL, candidate, symlinks=True)
        for mask in range(4):
            changed, expected = text, []
            for bit, (before, after, code) in enumerate(rules):
                if mask & 1 << bit:
                    changed = changed.replace(before, after)
                    expected.append(code)
            (candidate / "SKILL.md").write_bytes(changed.encode("utf-8"))
            cmd = [sys.executable, "-B", str(HERE / "score_skills.py"), "--root", str(candidate),
                   "--explain", candidate.name, "--require-level", "L1"]
            proc = subprocess.run(cmd, capture_output=True, timeout=30)
            result = json.loads(proc.stdout)
            ok = (proc.returncode == int(bool(expected)) and result["level"] == ("L0" if expected else "L1")
                  and all(code + "@SKILL.md:" in result["blockers"] for code in expected)
                  and source.read_bytes() == original)
            detail = {k: result[k] for k in ("score", "level", "blockers")}
            yield check_item(f"guard-{mask}", ok, dict(detail, exit=proc.returncode), result["package_sha256"])


def structure():
    checker = SKILL / "scripts/check.py"
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "checkout-replay"
        files, links = {}, []
        for name, body in SAMPLE.items():
            folder = "evals" if name in ("transfer-tests", "counterexamples", "error-ledger") else "references"
            file = root / folder / (name + ".md")
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_text(body + "\n", encoding="utf-8")
            links.append(f"[{name}]({folder}/{name}.md)")
            files[name] = file
        (root / "SKILL.md").write_text("# 复查冻结文件\n\n" + "\n".join(links) + "\n", encoding="utf-8")
        for name in ("control", "glossary", "human-review"):
            if name != "control":
                files[name].write_bytes(b"# empty\n")
            proc = subprocess.run([sys.executable, "-X", "utf8", "-B", str(checker), str(root)],
                                  cwd=temp, capture_output=True, timeout=20)
            observation = json.loads(proc.stdout.decode("utf-8"))
            failures = observation["detail"]
            ok = (proc.returncode == 0 and not failures if name == "control" else
                  proc.returncode == 1 and failures and all(name in problem for problem in failures))
            yield check_item("checker-" + name, ok, {"exit": proc.returncode, "detected": failures},
                             hashlib.sha256(checker.read_bytes()).hexdigest())
            if name != "control":
                files[name].write_text(SAMPLE[name] + "\n", encoding="utf-8")


def checkout_matrix():
    """A real byte-level failure on the public demo. Never edit the source."""
    from capacity_v2 import snapshot

    source = HERE.parents[1] / "SKILL/agents/tier0/skill-ablation-bench"
    before = snapshot(source, exact_bytes=True)[0]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / source.name
        shutil.copytree(source, root)
        examples = root / "examples"
        plan, protocol = examples / "pilot-plan.json", examples / "pilot-protocol.md"
        canonical = snapshot(root)[0]
        runs = (
            ("crlf", "crlf", "protocol fingerprint mismatch"),
            ("lf", "crlf", "plan fingerprint mismatch"),
            ("crlf", "lf", "protocol fingerprint mismatch"),
            ("lf", "lf", ""),
        )
        fingerprints = set()
        for proto_eol, plan_eol, reason in runs:
            for file, eol in ((protocol, proto_eol), (plan, plan_eol)):
                raw = file.read_bytes().replace(b"\r\n", b"\n")
                file.write_bytes(raw if eol == "lf" else raw.replace(b"\n", b"\r\n"))
            runtime = snapshot(root, exact_bytes=True)[0]
            fingerprints.add(runtime)
            command = [sys.executable, "-I", "-B", str(root / "scripts/paired_report.py"),
                       str(plan), str(examples / "pilot-trials.jsonl"), "--protocol", str(protocol),
                       "--evidence", str(examples / "pilot-evidence.json")]
            proc = subprocess.run(command, cwd=tmp, capture_output=True, timeout=15)
            if reason:
                ok = proc.returncode == 2 and not proc.stdout and reason in proc.stderr.decode("utf-8")
            else:
                ok = proc.returncode == 0 and json.loads(proc.stdout)["decision"] == "not_assessed"
            detail = {"exit": proc.returncode, "stderr": proc.stderr.decode("utf-8").strip(),
                      "package_sha256": snapshot(root)[0]}
            yield check_item(f"checkout-{proto_eol}-{plan_eol}", ok and detail["package_sha256"] == canonical,
                             detail, runtime)
        intact = snapshot(source, exact_bytes=True)[0] == before
        yield check_item("checkout-distinct", intact and len(fingerprints) == 4,
                         {"source_intact": intact, "runtimes": len(fingerprints)}, before)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-checker", action="store_true",
                        help="also run the reviewed distiller checker against a public checkout fixture")
    parser.add_argument("--trusted-bench", action="store_true",
                        help="run the reviewed paired reader on four byte variants in temporary copies")
    args = parser.parse_args()
    checks = list(guards())
    if args.trusted_checker:
        checks.extend(structure())
    else:
        for case in ("control", "glossary", "human-review"):
            checks.append({"id": "checker-" + case, "status": "skip",
                           "detail": "package execution is outside the default scope", "evidence": None})
    if args.trusted_bench:
        checks.extend(checkout_matrix())
    else:
        for name in ("crlf-crlf", "lf-crlf", "crlf-lf", "lf-lf", "distinct"):
            checks.append({"id": "checkout-" + name, "status": "skip",
                           "detail": "bench execution is outside the default scope", "evidence": None})
    print(json.dumps({"scope": "public verifier regression only", "checks": checks}, ensure_ascii=False, indent=2))
    return int(any(c["status"] == "fail" for c in checks))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        print(f"Cannot replay public checks: {error}", file=sys.stderr)
        sys.exit(2)
