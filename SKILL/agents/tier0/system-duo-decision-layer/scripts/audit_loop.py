#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""审查 System Duo 风格的双层代理 loop，只读 JSON，不调用任何模型。

用法：
  python scripts/audit_loop.py examples/support-desk/loop.json
  python scripts/audit_loop.py --selftest

退出码 0 表示结构契约通过；警告仍需人读。它验证的是设计声明是否一致，
不验证模型准确率、提示词质量、线上可用性或数据合规。
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

KIND_HOOK = {
    "triage": "request",
    "guard": "pre_tool",
    "shield": "post_tool",
    "privacy": "post_tool",
    "done_check": "turn_end",
    "batch": "batch",
    "screen": "screen",
    "custom": "custom",
}
REQUIRED = ("triage", "guard", "shield", "privacy", "done_check")
OPTIONAL = ("batch", "screen")
ROUTES = {"fast", "slow", "human", "fast+human", "fast+slow"}
RISK_LEVELS = {"low", "medium", "high", "critical"}
TYPED = {"choice", "noul", "score", "box", "span", "router_signal"}
ON_ERROR = {"allow_with_notice", "deny", "ask", "retry_then_allow", "retry_then_deny"}
VERIFICATION = {"tool_output", "test_result", "source_span", "screen_comparison", "human_review"}
ID_RE = re.compile(r"^d\d{2}$")


def base_decision(kind: str, ident: str) -> dict:
    route = "fast+human" if kind == "guard" else ("fast+slow" if kind == "done_check" else "fast")
    decision = {
        "id": ident,
        "kind": kind,
        "hook": KIND_HOOK[kind],
        "question": "这个输入是否适合当前动作？",
        "typed_question": "noul",
        "route": route,
        "input": "当前请求或工具结果",
        "output": "带概率的结构化判断与依据",
        "on_error": "deny" if kind in {"guard", "privacy"} else "allow_with_notice",
        "evidence": "来自当前请求、工具输出或验收材料的原文区间",
        "verification": ["source_span", "tool_output"],
    }
    if kind == "guard":
        decision["risk"] = "high"
    return decision


def good_spec() -> dict:
    kinds = [*REQUIRED, "batch", "screen"]
    decisions = [base_decision(k, f"d{i + 1:02d}") for i, k in enumerate(kinds)]
    return {
        "subject": "客服代理：分流、工具防护、脱敏与完成检查",
        "mode": "loop",
        "slow_model": {"name": "vllm-sr/auto", "external": True},
        "data_class": "sensitive",
        "decisions": decisions,
    }


def audit(spec: dict) -> tuple[list[str], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    if not isinstance(spec, dict):
        return ["根节点必须是对象"], warnings, notes
    subject = spec.get("subject", "")
    if not isinstance(subject, str) or len(subject.strip()) < 6:
        errors.append("subject 必须写清代办对象与场景")
    if spec.get("mode") != "loop":
        errors.append("mode 必须是 loop；批量工具作为 loop 的扩展，不冒充完整代理循环")
    slow = spec.get("slow_model")
    if not isinstance(slow, dict) or not str(slow.get("name", "")).strip():
        errors.append("slow_model.name 必须写出慢模型或路由名称")
        slow = slow if isinstance(slow, dict) else {}
    # P1-1：external 必须是显式 JSON 布尔。字符串 "true"、数字或漏写都不能让出域闸门静默关闭。
    if "external" in slow and not isinstance(slow["external"], bool):
        errors.append("slow_model.external 必须是 JSON true/false；字符串或数字会让出域闸门失效")
    if "external" not in slow:
        if spec.get("data_class") == "sensitive":
            errors.append("sensitive 场景必须显式声明 slow_model.external 是 true 还是 false")
        else:
            warnings.append("未声明 slow_model.external，无法判断数据是否出域")
    if spec.get("data_class") not in {"public", "internal", "sensitive"}:
        errors.append("data_class 必须是 public / internal / sensitive")
    decisions = spec.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        errors.append("decisions 必须是非空数组")
        return errors, warnings, notes

    seen: set[str] = set()
    kinds: dict[str, int] = {}
    for i, d in enumerate(decisions):
        label = f"decisions[{i}]"
        if not isinstance(d, dict):
            errors.append(f"{label} 必须是对象")
            continue
        ident = d.get("id", "")
        kind = d.get("kind", "")
        label = str(ident) if isinstance(ident, str) and ident else label
        if not isinstance(ident, str) or not ID_RE.match(ident):
            errors.append(f"{label} 的 id 必须是 d01 这种格式")
        if ident in seen:
            errors.append(f"{label} id 重复")
        seen.add(str(ident))
        if kind not in KIND_HOOK:
            errors.append(f"{label} kind 未知：{kind!r}")
            continue
        kinds[kind] = kinds.get(kind, 0) + 1
        if d.get("hook") != KIND_HOOK[kind]:
            errors.append(f"{label} {kind} 应放在 {KIND_HOOK[kind]}，不是 {d.get('hook')!r}")
        route = d.get("route")
        if route not in ROUTES:
            errors.append(f"{label} route 非法：{route!r}")
        if kind in {"triage", "shield", "privacy", "batch", "screen"} and route != "fast":
            errors.append(f"{label} {kind} 的快速判断应走 fast；慢模型负责后续推理，不替代这个判断")
        if kind == "done_check" and route not in {"fast+slow", "fast+human"}:
            errors.append(f"{label} done_check 必须让慢模型或人处理未完成项，不能只打分后结束")
        if kind == "guard":
            risk = d.get("risk")
            if risk not in RISK_LEVELS:
                errors.append(f"{label} guard 必须声明 risk 为 low/medium/high/critical，当前是 {risk!r}")
            if risk in {"high", "critical"} and route != "fast+human":
                errors.append(f"{label} 高风险 guard 必须 fast+human，概率不能代替人工批准")
            if risk in {"high", "critical"} and d.get("on_error") not in {"deny", "ask"}:
                errors.append(f"{label} 高风险 guard 在快速模型不可用时必须 deny 或 ask")
        if route in {"fast", "fast+human", "fast+slow"} and d.get("typed_question") not in TYPED:
            errors.append(f"{label} 走 fast 时必须给出 choice/noul/score/box/span/router_signal 类型")
        for field in ("question", "input", "output", "evidence"):
            if not isinstance(d.get(field), str) or len(d.get(field, "").strip()) < 8:
                errors.append(f"{label} 缺 {field}，或写得不足以复核")
        on_error = d.get("on_error")
        if on_error not in ON_ERROR:
            errors.append(f"{label} on_error 非法：{on_error!r}")
        if on_error in {"allow_with_notice", "retry_then_allow"}:
            warnings.append(f"{label} 快速层失败后会放行：必须保留未检查提示，并接受这段残余风险")
        if kind == "privacy" and spec.get("data_class") == "sensitive" and slow.get("external") is True:
            if on_error not in {"deny", "ask"}:
                errors.append(f"{label} 敏感数据交给外部慢模型时，privacy 失败不得放行未脱敏内容")
        if kind == "shield" and on_error in {"allow_with_notice", "retry_then_allow"}:
            warnings.append(f"{label} shield 失败放行意味着未筛查文本可进入慢模型，不能写成已安全")
        verification = d.get("verification")
        if not isinstance(verification, list) or not verification or any(v not in VERIFICATION for v in verification):
            errors.append(f"{label} verification 只能由 tool_output/test_result/source_span/screen_comparison/human_review 组成")
        if kind == "done_check" and verification and not (set(verification) - {"human_review"}):
            errors.append(f"{label} done_check 不能只有人看一句完成，需要工具、测试、来源或前后画面证据")
        thresholds = d.get("thresholds")
        if thresholds is not None:
            if not isinstance(thresholds, dict) or not thresholds:
                errors.append(f"{label} thresholds 必须是非空对象")
            else:
                for name, value in thresholds.items():
                    if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= 1:
                        errors.append(f"{label} 阈值 {name} 必须在 0 到 1 之间")
                calibration = d.get("calibration")
                if not isinstance(calibration, dict):
                    errors.append(f"{label} 写了阈值就必须给 calibration，不能拍脑袋设分界线")
                else:
                    if not str(calibration.get("dataset", "")).strip() or not str(calibration.get("metric", "")).strip():
                        errors.append(f"{label} calibration 缺 dataset 或 metric")
                    size = calibration.get("sample_size")
                    if not isinstance(size, int) or isinstance(size, bool) or size < 1:
                        errors.append(f"{label} calibration.sample_size 必须是正整数")
    for required in REQUIRED:
        if kinds.get(required, 0) != 1:
            errors.append(f"完整 loop 必须且只能有一个 {required}，当前是 {kinds.get(required, 0)} 个")
    for optional in OPTIONAL:
        if kinds.get(optional, 0) > 1:
            errors.append(f"{optional} 扩展至多一个，当前是 {kinds[optional]} 个")
    if kinds.get("batch", 0) == 0:
        notes.append("没有批量判断扩展；只有需要逐条评分、分类或抽取时才添加 batch")
    if kinds.get("screen", 0) == 0:
        notes.append("没有屏幕判断扩展；只有桌面或图片任务才添加 screen")
    return errors, warnings, notes


def render(spec, errors: list[str], warnings: list[str], notes: list[str]) -> str:
    # P2-2：根节点不是对象时也要能渲染审查结论，而不是抛 traceback。
    if isinstance(spec, dict):
        lines = [f"对象：{spec.get('subject', '<缺>')}", f"数据级别：{spec.get('data_class', '<缺>')}"]
        decisions = spec.get("decisions")
        for d in decisions if isinstance(decisions, list) else []:
            if isinstance(d, dict):
                lines.append(f"{d.get('id', '?'):>4}  {d.get('kind', '?'):<10} {d.get('hook', '?'):<10} → {d.get('route', '?')} / 失败={d.get('on_error', '?')}")
    else:
        lines = [f"对象：<根节点不是对象，而是 {type(spec).__name__}>"]
    lines.extend(f"ERROR {msg}" for msg in errors)
    lines.extend(f"WARN  {msg}" for msg in warnings)
    lines.extend(f"NOTE  {msg}" for msg in notes)
    lines.append(f"错误 {len(errors)} / 警告 {len(warnings)} / 提示 {len(notes)}")
    lines.append("PASS" if not errors else "FAIL")
    return "\n".join(lines)


def _selftest() -> int:
    assertions = []

    def expect(name: str, condition: bool):
        assertions.append((name, bool(condition)))

    good = good_spec()
    e, w, _ = audit(good)
    expect("基准算例无错误", not e)
    expect("基准算例保留失败放行警告", any("放行" in x for x in w))
    expect("基准算例有七个判断", len(good["decisions"]) == 7)

    def variant(name: str, path: tuple, value, needle: str, remove: bool = False):
        spec = copy.deepcopy(good)
        cur = spec
        for part in path[:-1]:
            cur = cur[part]
        if remove:
            cur.pop(path[-1], None)
        else:
            cur[path[-1]] = value
        errors, _, _ = audit(spec)
        expect(name, any(needle in msg for msg in errors))

    variant("缺主体", ("subject",), "", "subject")
    variant("模式不能是纯批量", ("mode",), "batch", "mode")
    variant("缺慢模型", ("slow_model", "name"), "", "slow_model.name")
    variant("非法数据级别", ("data_class",), "secret", "data_class")
    variant("id 格式", ("decisions", 0, "id"), "first", "id 必须")
    variant("重复 id", ("decisions", 1, "id"), "d01", "id 重复")
    variant("triage 钩子错位", ("decisions", 0, "hook"), "post_tool", "应放在 request")
    guard_spec = copy.deepcopy(good)
    guard_spec["decisions"][1].update({"risk": "high", "route": "fast"})
    errors, _, _ = audit(guard_spec)
    expect("guard 高风险不能全自动", any("fast+human" in msg for msg in errors))
    guard_spec = copy.deepcopy(good)
    guard_spec["decisions"][1].update({"risk": "high", "on_error": "allow_with_notice"})
    errors, _, _ = audit(guard_spec)
    expect("guard 高风险失败不能放行", any("deny 或 ask" in msg for msg in errors))
    variant("快速判断必须定型", ("decisions", 0, "typed_question"), "essay", "走 fast")
    variant("缺证据", ("decisions", 0, "evidence"), "短", "evidence")
    variant("敏感数据失败裸奔", ("decisions", 3, "on_error"), "allow_with_notice", "不得放行未脱敏")
    variant("完成检查要有后续处理", ("decisions", 4, "route"), "fast", "不能只打分后结束")
    variant("完成检查不能只有人看", ("decisions", 4, "verification"), ["human_review"], "不能只有人看")
    variant("缺五类反射之一", ("decisions", 2, "kind"), "custom", "必须且只能有一个 shield")
    variant("阈值不能越界", ("decisions", 1, "thresholds"), {"danger": 1.2}, "0 到 1")
    variant("阈值必须有校准", ("decisions", 1, "thresholds"), {"danger": 0.9}, "calibration")
    calibration_spec = copy.deepcopy(good)
    calibration_spec["decisions"][1].update({
        "thresholds": {"danger": 0.9},
        "calibration": {"dataset": "x", "metric": "y", "sample_size": 0},
    })
    errors, _, _ = audit(calibration_spec)
    expect("校准样本不能为空", any("sample_size" in msg for msg in errors))
    variant("屏幕扩展位置", ("decisions", 6, "hook"), "batch", "应放在 screen")
    variant("批量扩展位置", ("decisions", 5, "hook"), "request", "应放在 batch")
    variant("非法失败策略", ("decisions", 0, "on_error"), "ignore", "on_error")
    variant("未知验证类型", ("decisions", 0, "verification"), ["vibes"], "verification")
    variant("缺决策数组", ("decisions",), [], "非空数组", remove=False)

    # r2 负例：r1 独立评审实测的静默绕过路径，逐条必须被硬错误拦下。
    variant("external 字符串不算声明", ("slow_model", "external"), "true", "external 必须是 JSON")
    variant("external 数字不算声明", ("slow_model", "external"), 1, "external 必须是 JSON")
    variant("sensitive 漏写 external", ("slow_model", "external"), None, "必须显式声明", remove=True)
    local_spec = copy.deepcopy(good)
    local_spec["slow_model"]["external"] = False
    local_spec["decisions"][3]["on_error"] = "allow_with_notice"
    errors, _, _ = audit(local_spec)
    expect("本地慢模型不适用出域硬闸门", not any("不得放行未脱敏" in x for x in errors))
    internal_spec = copy.deepcopy(good)
    internal_spec["data_class"] = "internal"
    del internal_spec["slow_model"]["external"]
    errors, warnings, _ = audit(internal_spec)
    expect("非敏感漏写 external 是警告不是错误",
           not any("external" in x for x in errors) and any("无法判断数据是否出域" in x for x in warnings))
    variant("guard 缺 risk", ("decisions", 1, "risk"), None, "必须声明 risk", remove=True)
    variant("guard 大写 risk", ("decisions", 1, "risk"), "HIGH", "必须声明 risk")
    variant("guard 拼错 risk", ("decisions", 1, "risk"), "highest", "必须声明 risk")
    dup_batch = copy.deepcopy(good)
    dup_batch["decisions"].append({**copy.deepcopy(dup_batch["decisions"][5]), "id": "d08"})
    errors, _, _ = audit(dup_batch)
    expect("batch 至多一个", any("batch 扩展至多一个" in x for x in errors))
    dup_screen = copy.deepcopy(good)
    dup_screen["decisions"].append({**copy.deepcopy(dup_screen["decisions"][6]), "id": "d08"})
    errors, _, _ = audit(dup_screen)
    expect("screen 至多一个", any("screen 扩展至多一个" in x for x in errors))
    variant("screen 必须走 fast", ("decisions", 6, "route"), "fast+human", "应走 fast")
    list_errors, _, _ = audit([])
    expect("非对象根节点报错", list_errors == ["根节点必须是对象"])
    rendered = render([], list_errors, [], [])
    expect("非对象根节点可渲染", "FAIL" in rendered and "根节点必须是对象" in rendered)

    failures = [name for name, ok in assertions if not ok]
    for name, ok in assertions:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    print(f"SELFTEST {'PASS' if not failures else 'FAIL'} {len(assertions) - len(failures)}/{len(assertions)}")
    return 1 if failures else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", nargs="?", help="loop.json")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not args.spec:
        parser.error("缺少 loop.json；或用 --selftest")
    path = Path(args.spec)
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"READ ERROR {exc}")
        return 2
    errors, warnings, notes = audit(spec)
    print(render(spec, errors, warnings, notes))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
