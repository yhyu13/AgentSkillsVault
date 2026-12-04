#!/usr/bin/env python3
"""Decide whether a change may ship automatically, needs a human, or is frozen.

Rules come from ../references/ship-gate.md. The script never decides what counts
as a core screen - it only applies the path lists you wrote down.

Two deliberate defaults:

* Tests are fail-closed. Only a value listed in `passing_tests` (default: "pass")
  lets a non-doc change through; "failed", "error", "skipped", "" and anything
  unrecognised all hold it.
* Path matching works on whole path segments, so `auth/` also freezes
  `src/auth/session.ts` and `packages/auth/x.ts`. A nested match is a freeze, not
  a miss - the expensive direction to be wrong in is shipping.

Usage:
  python ship_gate.py --change examples/change.json
  python ship_gate.py --change my.json --policy my-policy.json --json
  python ship_gate.py --self-test

Exit codes: 0 auto-merge, 2 needs a human, 3 frozen, 4 malformed input or policy.
"""
from __future__ import annotations

import argparse
import json
import posixpath
import sys
from pathlib import Path

DEFAULT_POLICY = {
    "freeze_paths": ["infra", "migrations", "auth", "billing", "pricing", "secrets", "github"],
    "core_paths": ["ui", "components", "theme", "onboarding"],
    "internal_days_min": 7,
    "passing_verdicts": ["positive"],
    "reverts_downgrade": 2,
    "passing_tests": ["pass"],
    "review_budget_tokens": 10_000_000,
    "on_exceed": "stop_and_encode",
}

AUTO, SIGN, FREEZE, BAD = 0, 2, 3, 4


class InputError(Exception):
    pass


def norm(p: str) -> str:
    q = posixpath.normpath(str(p).replace("\\", "/").strip())
    # `.github` -> `github` so a key of `github` still matches a dot directory
    segs = [seg.lstrip(".") or seg for seg in q.split("/")]
    return "/".join(segs).lstrip("/").casefold()


def matches(paths, keys) -> list[str]:
    """Whole-segment match: `auth` hits `auth/x` and `src/auth/x`, not `author/`.

    `.github/workflows/x.yml` is matched as `github/workflows/x.yml` after
    normalisation, so a key of `github` still hits it.
    """
    found = []
    for raw in paths:
        if not isinstance(raw, str) or not raw.strip():
            raise InputError("paths 里每一项都要是非空字符串")
        q = norm(raw)
        segs = q.split("/")
        for key in keys:
            k = norm(key).rstrip("/")
            if not k:
                continue
            ksegs = k.split("/")
            if q == k or q.startswith(k + "/"):
                found.append(raw)
                break
            if len(ksegs) > 1 and ("/" + k) in ("/" + q):
                found.append(raw)
                break
            if len(ksegs) == 1:
                # `auth` has to catch `src/auth.ts`, `auth-service/`, `auth_v2/`, `billing-x/`
                for seg in segs:
                    stem = seg.split(".")[0]
                    if stem == k or stem.startswith(k + "-") or stem.startswith(k + "_"):
                        found.append(raw)
                        break
                else:
                    pass
                if raw in found:
                    break
    return found


KIND_FREEZE = {"high-risk", "highrisk", "high_risk", "freeze", "frozen"}
KIND_CORE = {"core", "core-experience", "core_experience", "ux", "interface"}


def decide(change: dict, policy: dict) -> dict:
    """Every gate runs in a fixed order; none of them can be skipped by an earlier one."""
    if not isinstance(change, dict):
        raise InputError("change 必须是 JSON 对象")
    paths = change.get("paths")
    if not isinstance(paths, list) or not paths:
        raise InputError("change 里缺少 paths 列表")

    # what the author says about the change is a claim: it can only make the verdict
    # more conservative, never less
    kind = str(change.get("kind") or "").strip().lower()
    if kind in KIND_FREEZE:
        return {"verdict": "frozen", "code": FREEZE,
                "reason": f"改动自述 kind={kind}，按高风险处理，需要人签字与回滚方案",
                "rule": "kind"}

    frozen = matches(paths, policy["freeze_paths"])
    if frozen:
        return {"verdict": "frozen", "code": FREEZE,
                "reason": f"命中冻结路径 {frozen}，需要人签字并附回滚方案",
                "rule": "freeze_paths"}

    core = matches(paths, policy["core_paths"])
    if kind in KIND_CORE and not core:
        core = [f"kind={kind}"]

    # 1) internal verdict (whitelist)
    verdict = str(change.get("internal_verdict") or "unknown").strip().lower()
    if verdict not in policy["passing_verdicts"]:
        return {"verdict": "hold", "code": SIGN,
                "reason": f"内部评价是 {verdict!r}，不在通过名单 {policy['passing_verdicts']}，按不发处理",
                "rule": "passing_verdicts"}

    # 2) tests (fail-closed; docs-only may report none)
    tests = str(change.get("tests") or "none").strip().lower()
    is_docs = all(norm(p).startswith(("docs/", "doc/")) or norm(p).endswith(".md")
                  for p in paths)
    allowed = list(policy["passing_tests"]) + (["none"] if is_docs else [])
    if tests not in allowed:
        return {"verdict": "hold", "code": SIGN,
                "reason": f"测试结果 {tests!r} 不在允许名单 {allowed}，按失败处理",
                "rule": "passing_tests"}

    # 3) reverts: a missing field is not a zero - it is unknown, and unknown is worse
    raw_reverts = change.get("reverts")
    if raw_reverts is None:
        return {"verdict": "hold", "code": SIGN,
                "reason": "change.json 没有 reverts 字段，回滚历史未知；先把它填成真实次数（没有就写 0）",
                "rule": "reverts_missing"}
    try:
        reverts = int(raw_reverts)
    except (TypeError, ValueError):
        raise InputError("reverts 必须是整数")
    if reverts >= int(policy["reverts_downgrade"]):
        return {"verdict": "sign-off", "code": SIGN,
                "reason": f"30 天内同类回滚 {reverts} 次，降级为人工", "rule": "reverts_downgrade"}

    # 4) core experience still needs a sign-off, after all of the above passed
    if core:
        try:
            days = int(change.get("internal_days") or 0)
        except (TypeError, ValueError):
            raise InputError("internal_days 必须是整数")
        if days < int(policy["internal_days_min"]):
            return {"verdict": "hold", "code": SIGN,
                    "reason": f"核心体验改动只自用了 {days} 天，少于 {policy['internal_days_min']} 天",
                    "rule": "internal_days_min"}
        out = {"verdict": "sign-off", "code": SIGN,
               "reason": f"命中核心体验路径 {core}，需要人签字", "rule": "core_paths"}
    else:
        out = {"verdict": "auto-merge", "code": AUTO,
               "reason": "维护类改动，评价、测试与回滚都通过，允许自动合并", "rule": "default"}

    return out


def load_policy(path: str | None) -> dict:
    policy = dict(DEFAULT_POLICY)
    if not path:
        return policy
    p = Path(path)
    if not p.is_file():
        raise InputError(f"找不到政策文件：{p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InputError(f"政策文件不是合法 JSON：{exc}")
    if not isinstance(data, dict):
        raise InputError("政策文件必须是 JSON 对象")
    for key in ("freeze_paths", "core_paths", "passing_verdicts", "passing_tests"):
        if key in data and not isinstance(data[key], list):
            raise InputError(f"政策字段 {key} 必须是数组，不能是标量")
    for key in ("internal_days_min", "reverts_downgrade", "review_budget_tokens"):
        if key in data:
            try:
                data[key] = int(data[key])
            except (TypeError, ValueError):
                raise InputError(f"政策字段 {key} 必须是整数，收到 {data[key]!r}")
    if "on_exceed" in data and not isinstance(data["on_exceed"], str):
        raise InputError("政策字段 on_exceed 必须是字符串")
    policy.update(data)
    return policy


CASES = [
    ({"paths": ["src/login.js"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, AUTO, "维护类放行"),
    ({"paths": ["ui/button.css"], "tests": "pass", "reverts": 0, "internal_days": 9, "internal_verdict": "positive"}, SIGN, "核心界面要人签字"),
    ({"paths": ["ui/button.css"], "tests": "pass", "reverts": 0, "internal_days": 2}, SIGN, "核心界面自用期不足"),
    ({"paths": ["ui/button.css"], "tests": "failed", "reverts": 0, "internal_days": 9, "internal_verdict": "positive"}, SIGN, "核心界面测试失败也拦住"),
    ({"paths": ["ui/button.css"], "tests": "pass", "reverts": 0, "internal_days": 9, "internal_verdict": "mixed"}, SIGN, "核心界面评价 mixed 也拦住"),
    ({"paths": ["auth/session.ts"], "tests": "pass", "reverts": 0}, FREEZE, "顶层冻结路径"),
    ({"paths": ["src/auth/session.ts"], "tests": "pass", "reverts": 0}, FREEZE, "嵌套冻结路径"),
    ({"paths": ["packages/billing/charge.ts"], "tests": "pass", "reverts": 0}, FREEZE, "包内冻结路径"),
    ({"paths": [".github/workflows/ci.yml"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, FREEZE, "CI 工作流默认冻结"),
    ({"paths": ["docs/x.yaml"], "tests": "pass", "reverts": 0, "internal_verdict": "positive",
      "policy_note": "no-github"}, AUTO, "政策去掉 github 后 CI 目录不冻结"),
    ({"paths": ["src/author.ts"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, AUTO, "author 不是 auth"),
    ({"paths": ["src/a.js"], "tests": "failed", "reverts": 0}, SIGN, "tests=failed 挂起"),
    ({"paths": ["src/a.js"], "tests": "error", "reverts": 0}, SIGN, "tests=error 挂起"),
    ({"paths": ["src/a.js"], "tests": "skipped", "reverts": 0}, SIGN, "tests=skipped 挂起"),
    ({"paths": ["src/a.js"], "tests": "", "reverts": 0}, SIGN, "空 tests 挂起"),
    ({"paths": ["docs/guide.md"], "tests": "none", "reverts": 0}, SIGN, "文档也要给 pass 才放行"),
    ({"paths": ["docs/guide.md"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, AUTO, "文档 pass 放行"),
    ({"paths": ["src/a.js"], "tests": "pass", "reverts": 0, "internal_verdict": "mixed"}, SIGN, "mixed 不发"),
    ({"paths": ["src/a.js"], "tests": "pass", "reverts": 0, "internal_verdict": "n/a"}, SIGN, "未知 verdict 不放行"),
    ({"paths": ["Src/Auth/session.ts"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, FREEZE, "大小写不影响冻结"),
    ({"paths": ["src/billing.ts"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, FREEZE, "单文件敏感模块也冻结"),
    ({"paths": ["src/auth.ts"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, FREEZE, "单文件 auth 也冻结"),
    ({"paths": ["docs/guide.md"], "tests": "none", "reverts": 0, "internal_verdict": "positive"}, AUTO, "文档可以报 none"),
    ({"paths": ["src/a.js"], "kind": "high-risk", "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, FREEZE, "自述高风险就冻结"),
    ({"paths": ["src/a.js"], "kind": "core-experience", "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, SIGN, "自述核心体验要签字"),
    ({"paths": ["services/auth-service/session.ts"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, FREEZE, "auth-service 也冻结"),
    ({"paths": ["src/billing_v2/x.ts"], "tests": "pass", "reverts": 0, "internal_verdict": "positive"}, FREEZE, "billing_v2 也冻结"),
    ({"paths": ["src/a.js"], "tests": "pass", "reverts": 0}, SIGN, "未评估按 unknown 处理"),
    ({"paths": ["src/a.js"], "tests": "pass", "reverts": 0, "internal_verdict": "positive", "reverts": 2}, SIGN, "回滚过多降级"),
    ({"paths": [], "tests": "pass", "reverts": 0}, BAD, "空 paths 是坏输入"),
    ({"paths": ["ui/a.css"], "tests": "pass", "reverts": 0, "internal_verdict": "positive", "internal_days": "9 天"}, BAD, "类型错不崩栈"),
]


def self_test() -> int:
    failures = 0
    for change, want, label in CASES:
        policy = dict(DEFAULT_POLICY)
        if change.get("policy_note") == "no-github":
            policy["freeze_paths"] = [f for f in policy["freeze_paths"] if f != "github"]
        try:
            got = decide(change, policy)["code"]
        except InputError:
            got = BAD
        if got == want:
            print(f"self-test ok: {label} -> {got}")
        else:
            print(f"self-test FAIL: {label} -> {got}, want {want}")
            failures += 1

    # a policy that is not a list must be rejected, not silently coerced
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "p.json"
        bad.write_text('{"passing_verdicts": "positive"}', encoding="utf-8")
        try:
            load_policy(str(bad))
            print("self-test FAIL: 标量 passing_verdicts 被接受了")
            failures += 1
        except InputError:
            print("self-test ok: 标量 passing_verdicts 被拒绝")

        badnum = Path(tmp) / "n.json"
        badnum.write_text('{"internal_days_min": "七天"}', encoding="utf-8")
        try:
            load_policy(str(badnum))
            print("self-test FAIL: 非整数 internal_days_min 被接受了")
            failures += 1
        except InputError:
            print("self-test ok: 非整数政策值被拒绝")
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="AI 同事工厂的发布门")
    ap.add_argument("--change", help="改动描述 JSON")
    ap.add_argument("--policy", help="发布政策 JSON（可选，见 templates/ship-policy.json）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if not args.change:
        ap.print_usage()
        return BAD

    try:
        change_path = Path(args.change)
        if not change_path.is_file():
            raise InputError(f"找不到改动文件：{change_path}")
        change = json.loads(change_path.read_text(encoding="utf-8"))
        policy = load_policy(args.policy)
        result = decide(change, policy)
    except (InputError, json.JSONDecodeError) as exc:
        payload = {"verdict": "malformed", "code": BAD, "reason": str(exc), "rule": "input"}
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=1))
        else:
            print(f"输入有误：{exc}")
        return BAD

    result["review_budget_tokens"] = policy["review_budget_tokens"]
    result["on_exceed"] = policy["on_exceed"]
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"判定：{result['verdict']}（{result['rule']}）")
        print(f"理由：{result['reason']}")
        print(f"审查预算：{policy['review_budget_tokens']:,} token，超了就 {policy['on_exceed']}")
        print({AUTO: "→ 允许自动合并", SIGN: "→ 需要人签字", FREEZE: "→ 冻结"}.get(result["code"], ""))
    return result["code"]


if __name__ == "__main__":
    sys.exit(main())
