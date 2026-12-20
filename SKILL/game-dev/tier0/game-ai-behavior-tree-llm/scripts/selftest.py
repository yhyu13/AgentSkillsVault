#!/usr/bin/env python3
"""自测（skill: game-ai-behavior-tree-llm）。

覆盖：
- 核心语义：BTStatus、Sequence/Selector、响应式 Selector 抢占、Inverter、
  RepeatForever、Condition、Action（含 reset 钩子）。
- 运行时：入口校验、示例树逐 tick 行为、hp=15 撤退->治疗不循环、target=null 不攻击、
  运行中低血抢占、attack_plan 差异伤害、按目标记忆血量、瞬态键清理、
  hot_swap 校验/预检/原子性/last_known_good、rollback()、tick 异常自动回滚。
- 快决策：Score 运行时分数检查（非有限/越界/缺选项）、threshold clamp。
- 校验器：正例 + 40 余个负例（白名单、深度/节点数、参数类型与 min/max、NaN/Infinity/溢出、
  initial_state 类型与下划线键、保留黑板键、换行绕过、文本长度等）+ 工具目录自检。
- 编译器：compile_intent、compile_candidate 重试修复、结构不可修复回退、最小目录回退、CLI。

全部通过时打印 SELFTEST PASS 并 exit 0；有失败则 exit 1。
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import bt_runtime as rt  # noqa: E402
import compile_tree as ct  # noqa: E402
import validate_bt as vb  # noqa: E402

TEMPLATES = ROOT / "templates"
EXAMPLE_PATH = TEMPLATES / "example_tree.json"
CATALOG_PATH = TEMPLATES / "tool_catalog.json"

RESULTS: List[tuple] = []
S, F, R = rt.Status.SUCCESS, rt.Status.FAILURE, rt.Status.RUNNING


def expect(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(condition), detail))
    if condition:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}" + (f" :: {detail}" if detail else ""))


def base_doc() -> Dict[str, Any]:
    return json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))


def base_catalog_data() -> Dict[str, Any]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def new_ctx(ctx: rt.TickContext, tick: int) -> rt.TickContext:
    ctx.tick = tick
    return ctx


def find_named(node: Dict[str, Any], name: str) -> Any:
    if node.get("name") == name:
        return node
    for child in node.get("children", []) or []:
        found = find_named(child, name)
        if found is not None:
            return found
    child = node.get("child")
    if isinstance(child, dict):
        return find_named(child, name)
    return None


class Scripted(rt.Node):
    """测试替身：按预设序列返回 Status。"""

    kind = "scripted"

    def __init__(self, name: str, statuses: List[rt.Status]) -> None:
        super().__init__(name)
        self.statuses = list(statuses)
        self.calls = 0

    def _tick(self, ctx: rt.TickContext) -> rt.Status:
        index = min(self.calls, len(self.statuses) - 1)
        self.calls += 1
        return self.statuses[index]


# --------------------------------------------------------------------------
# 1. 核心语义
# --------------------------------------------------------------------------
def test_core_semantics() -> None:
    bb = rt.Blackboard({"flag": True})
    ctx = rt.TickContext(tick=1, blackboard=bb)

    expect("status_enum_has_three_values", [s.value for s in rt.Status] == ["Success", "Failure", "Running"])

    first = Scripted("a", [S])
    second = Scripted("b", [S])
    expect("sequence_all_success", rt.Sequence([first, second]).tick(ctx) is S and second.calls == 1)

    first = Scripted("a", [F])
    second = Scripted("b", [S])
    expect("sequence_fail_short_circuits", rt.Sequence([first, second]).tick(ctx) is F and second.calls == 0)

    first = Scripted("a", [R, S])
    second = Scripted("b", [S])
    seq = rt.Sequence([first, second])
    t1 = seq.tick(ctx)
    t2 = seq.tick(new_ctx(ctx, 2))
    expect("sequence_running_resumes_same_child", t1 is R and t2 is S and first.calls == 2 and second.calls == 1)

    first = Scripted("a", [F])
    second = Scripted("b", [S])
    third = Scripted("c", [S])
    sel = rt.Selector([first, second, third])
    expect("selector_priority_stops_at_success", sel.tick(ctx) is S and second.calls == 1 and third.calls == 0)

    first = Scripted("a", [R, S])
    sel = rt.Selector([first])
    expect("selector_resumes_running_child", sel.tick(ctx) is R and sel.tick(new_ctx(ctx, 2)) is S)

    high = Scripted("high", [F, S])
    low = Scripted("low", [R, S])
    sel = rt.Selector([high, low])
    t1 = sel.tick(ctx)
    t2 = sel.tick(new_ctx(ctx, 2))
    expect(
        "selector_preempts_running_on_higher_priority_success",
        t1 is R and t2 is S and low.calls == 1,
        f"t1={t1} t2={t2} low_calls={low.calls}",
    )

    high = Scripted("high", [F, R, R])
    low = Scripted("low", [R, S])
    sel = rt.Selector([high, low])
    t1 = sel.tick(ctx)
    t2 = sel.tick(new_ctx(ctx, 2))
    t3 = sel.tick(new_ctx(ctx, 3))
    expect(
        "selector_preempts_running_on_higher_priority_running",
        t1 is R and t2 is R and t3 is R and low.calls == 1 and high.calls == 3,
        f"t1={t1} t2={t2} t3={t3} low={low.calls} high={high.calls}",
    )

    high = Scripted("high", [F, F])
    low = Scripted("low", [R, S])
    sel = rt.Selector([high, low])
    t1 = sel.tick(ctx)
    t2 = sel.tick(new_ctx(ctx, 2))
    expect(
        "selector_higher_failure_keeps_resuming_lower",
        t1 is R and t2 is S and low.calls == 2,
        f"t1={t1} t2={t2} low={low.calls}",
    )

    first = Scripted("a", [F])
    second = Scripted("b", [F])
    expect("selector_all_failure_returns_failure", rt.Selector([first, second]).tick(ctx) is F)

    expect(
        "inverter_maps_success_failure",
        rt.Inverter(Scripted("x", [S])).tick(ctx) is F and rt.Inverter(Scripted("y", [F])).tick(ctx) is S,
    )
    expect("inverter_passes_running", rt.Inverter(Scripted("z", [R])).tick(ctx) is R)

    child = Scripted("c", [F])
    repeat = rt.RepeatForever(child)
    r1 = repeat.tick(ctx)
    r2 = repeat.tick(new_ctx(ctx, 2))
    expect("repeat_forever_always_running", r1 is R and r2 is R and child.calls == 2)

    cond_true = rt.Condition("t", lambda c: c.blackboard.get("flag") is True)
    cond_false = rt.Condition("f", lambda c: False)
    expect("condition_maps_bool", cond_true.tick(ctx) is S and cond_false.tick(ctx) is F)

    act_none = rt.Action("n", lambda c: None)
    act_true = rt.Action("t", lambda c: True)
    act_false = rt.Action("f", lambda c: False)
    act_running = rt.Action("r", lambda c: rt.Status.RUNNING)
    expect(
        "action_return_mapping",
        act_none.tick(ctx) is S
        and act_true.tick(ctx) is S
        and act_false.tick(ctx) is F
        and act_running.tick(ctx) is R,
    )

    reset_calls = []
    act = rt.Action("resettable", lambda c: R, on_reset=lambda c: reset_calls.append(c.tick))
    sel = rt.Selector([Scripted("high", [F, S]), act])
    sel.tick(ctx)
    sel.tick(new_ctx(ctx, 2))
    expect("selector_preemption_invokes_action_reset_hook", reset_calls == [2], f"reset_calls={reset_calls}")


# --------------------------------------------------------------------------
# 2. 示例树与运行时行为
# --------------------------------------------------------------------------
def test_example_tree(catalog: vb.Catalog) -> None:
    raw = base_doc()
    report = vb.validate_tree(raw, catalog)
    expect(
        "example_tree_validates",
        report.ok and report.node_count == 15 and report.depth_reached == 6,
        f"ok={report.ok} nodes={report.node_count} depth={report.depth_reached} errors={report.errors}",
    )

    runtime = rt.BehaviorTreeRuntime(copy.deepcopy(raw))
    snaps: List[Dict[str, Any]] = []
    statuses: List[rt.Status] = []
    for _ in range(8):
        statuses.append(runtime.tick())
        snaps.append(runtime.blackboard.snapshot())
    expect("example_root_always_running", all(s is R for s in statuses))

    tick1 = snaps[0]
    expect(
        "tick1_selects_target_and_attack_runs",
        tick1.get("target") == "rival_trainer"
        and float(tick1.get("target_hp")) == 60.0
        and tick1.get("attack_plan") == "type_advantage_attack"
        and "last_hit" not in tick1
        and any(e.node == "AttackPlayer" and e.status == "Running" for e in runtime.history[0]),
        f"tick1={tick1}",
    )
    expect(
        "tick2_attack_lands_with_type_advantage_damage",
        float(snaps[1].get("target_hp")) == 42.0
        and snaps[1].get("last_hit", {}).get("damage") == 18.0
        and snaps[1].get("last_hit", {}).get("plan") == "type_advantage_attack",
        f"tick2={snaps[1]}",
    )
    target_hp_by_tick = [float(s.get("target_hp")) for s in snaps]
    expect(
        "attack_running_spans_two_ticks",
        target_hp_by_tick == [60.0, 42.0, 42.0, 24.0, 24.0, 6.0, 6.0, 0.0],
        f"target_hp_by_tick={target_hp_by_tick}",
    )
    expect(
        "target_defeated_at_tick8_clears_target",
        snaps[7].get("target") is None and snaps[7].get("last_hit", {}).get("target") == "rival_trainer",
        f"tick8={snaps[7]}",
    )

    # hp=15：撤退 -> 治疗，不会死循环
    low = rt.BehaviorTreeRuntime(copy.deepcopy(raw), initial_state={"hp": 15})
    low.blackboard.set("_attack_pending", 1)
    s1 = low.tick()
    expect(
        "hp15_tick1_retreats_and_clears_pending",
        s1 is R
        and low.blackboard.get("retreating") is True
        and low.blackboard.get("target") is None
        and low.blackboard.get("flee_decision") is True
        and low.blackboard.get("_attack_pending") is None
        and float(low.blackboard.get("hp")) == 15.0
        and any(e.node == "Retreat" and e.status == "Success" for e in low.history[0]),
        f"bb={low.blackboard.snapshot()}",
    )
    s2 = low.tick()
    expect(
        "hp15_tick2_heals_instead_of_looping",
        s2 is R
        and low.blackboard.get("flee_decision") is False
        and low.blackboard.get("retreating") is False
        and float(low.blackboard.get("hp")) == 55.0
        and any(e.node == "HealSelf" and e.status == "Success" for e in low.history[1]),
        f"bb={low.blackboard.snapshot()}",
    )
    s3 = low.tick()
    expect(
        "hp15_tick3_no_target_no_retreat_no_attack",
        s3 is R
        and low.blackboard.get("target") is None
        and not any(e.node == "AttackPlayer" for e in low.history[2])
        and not any(e.node == "Retreat" for e in low.history[2])
        and any(e.node == "FindPlayer" and e.status == "Failure" for e in low.history[2]),
        f"trace={[(e.node, e.status) for e in low.history[2]]}",
    )

    # target=null 不攻击
    none_rt = rt.BehaviorTreeRuntime(copy.deepcopy(raw), initial_state={"hp": 80, "target": None})
    ns = none_rt.tick()
    expect(
        "target_null_does_not_attack",
        ns is R
        and none_rt.blackboard.get("last_hit") is None
        and not any(e.node == "AttackPlayer" for e in none_rt.history[0])
        and any(e.node == "FindPlayer" and e.status == "Failure" for e in none_rt.history[0]),
        f"trace={[(e.node, e.status) for e in none_rt.history[0]]}",
    )

    # 响应式 Selector：攻击 Running 中 hp 降到 1，下一 tick 抢占进入低血分支
    pre = rt.BehaviorTreeRuntime(copy.deepcopy(raw), initial_state={"hp": 80})
    pre.tick()
    pending_before = pre.blackboard.get("_attack_pending")
    pre.blackboard.set("hp", 1)
    ps2 = pre.tick()
    tick2_trace = [(e.node, e.status) for e in pre.history[1]]
    expect(
        "runtime_selector_preempts_running_attack_when_hp_drops",
        ps2 is R
        and pending_before == 1
        and pre.blackboard.get("retreating") is True
        and pre.blackboard.get("target") is None
        and pre.blackboard.get("_attack_pending") is None
        and ("CheckLowHealth", "Success") in tick2_trace
        and ("Retreat", "Success") in tick2_trace
        and not any(node == "AttackPlayer" for node, _ in tick2_trace),
        f"trace={tick2_trace}",
    )
    ps3 = pre.tick()
    expect(
        "runtime_after_preemption_next_tick_heals",
        ps3 is R
        and pre.blackboard.get("retreating") is False
        and float(pre.blackboard.get("hp")) == 41.0,
        f"hp={pre.blackboard.get('hp')} retreating={pre.blackboard.get('retreating')}",
    )

    # attack_plan 造成差异伤害
    adv = rt.BehaviorTreeRuntime(copy.deepcopy(raw), initial_state={"hp": 80, "has_type_advantage": True})
    plain = rt.BehaviorTreeRuntime(copy.deepcopy(raw), initial_state={"hp": 80, "has_type_advantage": False})
    for _ in range(2):
        adv.tick()
        plain.tick()
    expect(
        "attack_plan_changes_damage_and_result",
        adv.blackboard.get("attack_plan") == "type_advantage_attack"
        and plain.blackboard.get("attack_plan") == "normal_attack"
        and float(adv.blackboard.get("target_hp")) == 42.0
        and float(plain.blackboard.get("target_hp")) == 48.0
        and adv.blackboard.get("last_hit", {}).get("damage") == 18.0
        and plain.blackboard.get("last_hit", {}).get("damage") == 12.0,
        f"adv={adv.blackboard.snapshot()} plain={plain.blackboard.snapshot()}",
    )

    # 目标切换绑定各自血量
    switch_doc = {
        "schemaVersion": "1.0",
        "id": "target_switch_probe",
        "initial_state": {
            "target": "wild_zubat",
            "target_hp": 50,
            "target_hp_default": 60,
            "target_priority": "rival_trainer",
        },
        "root": {
            "type": "action",
            "name": "SwitchTarget",
            "tool": "select_target",
            "args": {"source_key": "target_priority"},
        },
    }
    switch_report = vb.validate_tree(switch_doc, catalog)
    switch_rt = rt.BehaviorTreeRuntime(switch_doc)
    switch_rt.tick()
    switched_ok = (
        switch_rt.blackboard.get("target") == "rival_trainer"
        and float(switch_rt.blackboard.get("target_hp")) == 60.0
        and switch_rt.blackboard.get("_target_hp_memory") == {"wild_zubat": 50.0}
    )
    switch_rt.blackboard.set("target_priority", "wild_zubat")
    switch_rt.tick()
    back_ok = (
        switch_rt.blackboard.get("target") == "wild_zubat"
        and float(switch_rt.blackboard.get("target_hp")) == 50.0
    )
    expect(
        "per_target_hp_is_remembered_across_switches",
        switch_report.ok and switched_ok and back_ok,
        f"valid={switch_report.ok} bb={switch_rt.blackboard.snapshot()}",
    )


# --------------------------------------------------------------------------
# 3. hot_swap / rollback / 异常自动回滚 / 瞬态键
# --------------------------------------------------------------------------
def test_runtime_swap_and_recovery(catalog: vb.Catalog) -> None:
    runtime = rt.BehaviorTreeRuntime(base_doc(), initial_state={"hp": 80})
    runtime.tick()
    runtime.blackboard.set("_attack_pending", 1)
    runtime.blackboard.set("_custom_transient", "x")
    old_root = copy.deepcopy(runtime.tree_doc["root"])
    runtime.hot_swap({"type": "action", "tool": "heal_self", "args": {"amount": 10}})
    expect(
        "hot_swap_clears_all_transient_keys_and_saves_last_known_good",
        runtime.blackboard.transient_keys() == []
        and runtime.last_known_good["root"] == old_root
        and any(e.get("event") == "hot_swap" for e in runtime.events),
        f"transient={runtime.blackboard.transient_keys()}",
    )
    runtime.blackboard.set("hp", 40)
    swapped_status = runtime.tick()
    expect(
        "hot_swap_new_root_executes",
        swapped_status is S and float(runtime.blackboard.get("hp")) == 50.0,
        f"status={swapped_status} hp={runtime.blackboard.get('hp')}",
    )
    runtime.rollback()
    rolled = runtime.tick()
    expect(
        "rollback_no_arg_restores_last_known_good",
        runtime.tree_doc["root"] == old_root
        and rolled is R
        and any(e.get("event") == "rollback" for e in runtime.events),
        f"status={rolled}",
    )

    # 各种非法候选：拒绝且旧树 / last_known_good 不变
    guard = rt.BehaviorTreeRuntime(base_doc())
    before_root = copy.deepcopy(guard.tree_doc["root"])
    before_lkg = copy.deepcopy(guard.last_known_good)

    def assert_rejected(name: str, root_spec: Any, needle: str, catalog_obj: Any = None) -> None:
        raised = False
        message = ""
        try:
            guard.hot_swap(root_spec, catalog=catalog_obj)
        except rt.BuildError as exc:
            raised = True
            message = str(exc)
        preserved = guard.tree_doc["root"] == before_root and guard.last_known_good == before_lkg
        still_running = guard.tick() is R
        expect(
            name,
            raised and needle in message and preserved and still_running,
            f"raised={raised} needle={needle!r} message={message[:140]} preserved={preserved}",
        )

    deep_root: Dict[str, Any] = {"type": "action", "tool": "retreat"}
    for _ in range(9):
        deep_root = {"type": "inverter", "child": deep_root}
    assert_rejected("hot_swap_rejects_deep_tree", deep_root, "深度")
    assert_rejected(
        "hot_swap_rejects_score_single_option",
        {"type": "score", "tool": "score_target", "options": ["wild_zubat"], "store_as": "target_priority", "threshold": 0.5},
        "options",
    )
    assert_rejected(
        "hot_swap_rejects_score_threshold_out_of_range",
        {"type": "score", "tool": "score_target", "options": ["wild_zubat", "rival_trainer"], "store_as": "target_priority", "threshold": 99},
        "threshold",
    )
    assert_rejected(
        "hot_swap_rejects_unknown_tool",
        {"type": "action", "tool": "cast_fireball"},
        "cast_fireball",
    )
    assert_rejected(
        "hot_swap_rejects_reserved_store_as",
        {"type": "score", "tool": "score_target", "options": ["wild_zubat", "rival_trainer"], "store_as": "hp", "threshold": 0.5},
        "保留",
    )
    assert_rejected(
        "hot_swap_rejects_out_of_range_arg",
        {"type": "action", "tool": "attack_player", "args": {"damage": 12, "windup_ticks": 1000000}},
        "上限",
    )

    # 自定义目录多出 ghost_noul：validator 通过，但 runtime provider 不支持 -> hot_swap 拒绝
    ghost_cat_data = base_catalog_data()
    ghost_cat_data["tools"].append(
        {"name": "ghost_noul", "kind": "noul", "description": "test-only noul without provider", "args": {}}
    )
    ghost_cat = vb.Catalog(ghost_cat_data)
    ghost_root = {"type": "noul", "name": "Ghost", "tool": "ghost_noul"}
    ghost_report = vb.validate_tree(
        {"schemaVersion": "1.0", "id": "ghost_tree", "root": ghost_root}, ghost_cat
    )
    ghost_runtime = rt.BehaviorTreeRuntime(base_doc(), catalog=ghost_cat)
    ghost_before = copy.deepcopy(ghost_runtime.tree_doc["root"])
    ghost_raised = False
    ghost_message = ""
    try:
        ghost_runtime.hot_swap(ghost_root, catalog=ghost_cat)
    except rt.BuildError as exc:
        ghost_raised = True
        ghost_message = str(exc)
    expect(
        "hot_swap_rejects_catalog_tool_missing_in_provider",
        ghost_report.ok
        and ghost_raised
        and "DecisionProvider" in ghost_message
        and ghost_runtime.tree_doc["root"] == ghost_before
        and ghost_runtime.tick() is R,
        f"valid={ghost_report.ok} raised={ghost_raised} msg={ghost_message[:120]}",
    )

    # runtime 入口拒绝超深树
    deep_doc = {"schemaVersion": "1.0", "id": "deep_probe", "root": deep_root}
    entry_raised = False
    entry_message = ""
    try:
        rt.BehaviorTreeRuntime(deep_doc)
    except rt.BuildError as exc:
        entry_raised = True
        entry_message = str(exc)
    expect(
        "runtime_init_rejects_deep_tree",
        entry_raised and ("深度" in entry_message or "校验失败" in entry_message),
        f"msg={entry_message[:140]}",
    )

    # 瞬态清理：attack_player 在目标不存在时清理 _attack_pending
    attack_doc = {
        "schemaVersion": "1.0",
        "id": "attack_probe",
        "initial_state": {"target": None, "target_hp": 10},
        "root": {"type": "action", "name": "Attack", "tool": "attack_player", "args": {"damage": 5, "windup_ticks": 1}},
    }
    attack_rt = rt.BehaviorTreeRuntime(attack_doc)
    attack_rt.blackboard.set("_attack_pending", 1)
    attack_status = attack_rt.tick()
    expect(
        "attack_failure_clears_attack_pending",
        attack_status is F and attack_rt.blackboard.get("_attack_pending") is None,
        f"status={attack_status} pending={attack_rt.blackboard.get('_attack_pending')}",
    )

    # tick 异常自动回滚
    class FlakyRegistry(rt.ToolRegistry):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

            def unstable(ctx: rt.TickContext, args: Dict[str, Any]) -> rt.Status:
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("boom on first call")
                return rt.Status.SUCCESS

            self.actions["unstable_act"] = unstable

    flaky_cat_data = base_catalog_data()
    flaky_cat_data["tools"].append(
        {"name": "unstable_act", "kind": "action", "description": "test flaky action", "args": {}}
    )
    flaky_catalog = vb.Catalog(flaky_cat_data)
    flaky_registry = FlakyRegistry()
    flaky_rt = rt.BehaviorTreeRuntime(base_doc(), registry=flaky_registry, catalog=flaky_catalog)
    flaky_rt.tick()
    flaky_rt.hot_swap({"type": "action", "name": "Unstable", "tool": "unstable_act"})
    boom_status = flaky_rt.tick()
    last_event = flaky_rt.events[-1]
    restored_status = flaky_rt.tick()
    expect(
        "tick_exception_auto_rolls_back_to_last_known_good",
        boom_status is F
        and last_event.get("event") == "tick_exception"
        and "RuntimeError" in last_event.get("error", "")
        and last_event.get("rolled_back") is True
        and flaky_rt.failures == 1
        and flaky_rt.tree_doc["id"] == "combat_ai_default"
        and restored_status is R,
        f"event={last_event} restored={restored_status} id={flaky_rt.tree_doc.get('id')}",
    )


# --------------------------------------------------------------------------
# 4. 快决策 provider 校验
# --------------------------------------------------------------------------
def test_decision_provider_guards(catalog: vb.Catalog) -> None:
    class BadScoreProvider(rt.DecisionProvider):
        score_tools = frozenset({"score_target"})

        def __init__(self, mode: str) -> None:
            self.mode = mode

        def score(self, ctx, tool, options, args):
            if self.mode == "inf":
                return {opt: float("inf") for opt in options}
            if self.mode == "range":
                return {opt: 1.5 for opt in options}
            if self.mode == "missing":
                return {options[0]: 0.5}
            if self.mode == "nan":
                return {options[0]: float("nan"), options[1]: 0.5}
            return {opt: 0.9 for opt in options}

    score_doc = {
        "schemaVersion": "1.0",
        "id": "score_probe",
        "root": {
            "type": "score",
            "tool": "score_target",
            "options": ["wild_zubat", "rival_trainer"],
            "store_as": "target_priority",
            "threshold": 0.5,
        },
    }
    for mode in ("inf", "range", "nan", "missing"):
        registry = rt.ToolRegistry(decision_provider=BadScoreProvider(mode))
        probe = rt.BehaviorTreeRuntime(score_doc, registry=registry, catalog=catalog)
        status = probe.tick()
        event = probe.events[-1]
        expect(
            f"score_runtime_rejects_bad_provider_{mode}",
            status is F
            and event.get("event") == "tick_exception"
            and "DecisionError" in event.get("error", ""),
            f"status={status} event={event}",
        )

    good_registry = rt.ToolRegistry(decision_provider=BadScoreProvider("ok"))
    good = rt.BehaviorTreeRuntime(score_doc, registry=good_registry, catalog=catalog)
    good_status = good.tick()
    expect(
        "score_runtime_accepts_valid_scores",
        good_status is S and good.blackboard.get("target_priority") == "wild_zubat",
        f"status={good_status} bb={good.blackboard.snapshot()}",
    )

    provider = BadScoreProvider("ok")
    low_ctx = rt.TickContext(tick=1, blackboard=rt.Blackboard())
    clamped_high = rt.Score("s1", "score_target", provider, ["wild_zubat", "rival_trainer"], store_as="a", threshold=99.0)
    clamped_low = rt.Score("s2", "score_target", provider, ["wild_zubat", "rival_trainer"], store_as="b", threshold=-5.0)
    high_status = clamped_high._tick(low_ctx)
    low_status = clamped_low._tick(low_ctx)
    expect(
        "score_threshold_clamped_to_0_1",
        clamped_high.threshold == 1.0 and clamped_low.threshold == 0.0 and high_status is F and low_status is S,
        f"high={clamped_high.threshold}/{high_status} low={clamped_low.threshold}/{low_status}",
    )

    score_fail_doc = {
        "schemaVersion": "1.0",
        "id": "score_threshold_fail",
        "root": {
            "type": "score",
            "tool": "score_target",
            "options": ["wild_zubat", "rival_trainer"],
            "store_as": "target_priority",
            "threshold": 0.95,
        },
    }
    sf_report = vb.validate_tree(score_fail_doc, catalog)
    sf_rt = rt.BehaviorTreeRuntime(score_fail_doc)
    sf_status = sf_rt.tick()
    expect(
        "score_below_threshold_fails_without_writing",
        sf_report.ok and sf_status is F and sf_rt.blackboard.get("target_priority") is None,
        f"valid={sf_report.ok} status={sf_status}",
    )


# --------------------------------------------------------------------------
# 5. 校验器负例与目录自检
# --------------------------------------------------------------------------
def expect_invalid(name: str, doc: Any, needle: str, catalog: vb.Catalog, **limits: Any) -> None:
    report = vb.validate_tree(doc, catalog, **limits)
    joined = " | ".join(report.errors)
    expect(
        f"reject_{name}",
        (not report.ok) and needle in joined,
        f"needle={needle!r} errors={report.errors[:4]}",
    )


def test_validation_negatives(catalog: vb.Catalog) -> None:
    expect_invalid("top_not_object", ["not", "a", "tree"], "JSON 对象", catalog)

    doc = base_doc()
    doc["root"] = {"type": "parallel", "children": [{"type": "action", "tool": "retreat"}]}
    expect_invalid("unknown_node_type", doc, "parallel", catalog)

    deep: Dict[str, Any] = {"type": "action", "tool": "retreat"}
    for _ in range(10):
        deep = {"type": "inverter", "child": deep}
    doc = base_doc()
    doc["root"] = deep
    expect_invalid("depth_limit", doc, "深度", catalog)
    expect_invalid("depth_limit_custom", doc, "深度", catalog, max_depth=5)

    doc = base_doc()
    doc["root"] = {
        "type": "selector",
        "children": [
            {"type": "sequence", "children": [{"type": "action", "tool": "retreat"} for _ in range(10)]}
            for _ in range(8)
        ],
    }
    expect_invalid("node_count_limit", doc, "节点数", catalog)
    expect_invalid("node_count_limit_custom", doc, "节点数", catalog, max_nodes=20)

    doc = base_doc()
    find_named(doc["root"], "FindPlayer")["tool"] = "cast_fireball"
    expect_invalid("unknown_tool", doc, "cast_fireball", catalog)

    doc = base_doc()
    node = find_named(doc["root"], "FindPlayer")
    node["type"] = "condition"
    node["tool"] = "attack_player"
    expect_invalid("tool_kind_mismatch", doc, "kind", catalog)

    doc = base_doc()
    doc["root"] = {"type": "sequence", "children": []}
    expect_invalid("sequence_empty_children", doc, "children", catalog)

    doc = base_doc()
    doc["root"] = {
        "type": "selector",
        "children": [{"type": "action", "tool": "retreat"} for _ in range(17)],
    }
    expect_invalid("children_limit", doc, "上限 16", catalog)

    doc = base_doc()
    doc["root"] = {"type": "inverter"}
    expect_invalid("decorator_missing_child", doc, "child", catalog)

    doc = base_doc()
    doc["root"] = {"type": "action"}
    expect_invalid("leaf_missing_tool", doc, "'tool'", catalog)

    doc = base_doc()
    find_named(doc["root"], "FindPlayer")["priority"] = 5
    expect_invalid("unknown_node_field", doc, "priority", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["power"] = 3
    expect_invalid("unknown_arg", doc, "未声明参数", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"] = {"windup_ticks": 1}
    expect_invalid("missing_required_arg", doc, "缺少必填参数 'damage'", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["damage"] = "twelve"
    expect_invalid("wrong_arg_type", doc, "类型应为 number", catalog)

    doc = base_doc()
    del find_named(doc["root"], "PickAttackPlan")["store_as"]
    expect_invalid("choice_missing_store_as", doc, "store_as", catalog)

    doc = base_doc()
    find_named(doc["root"], "PickAttackPlan")["options"] = ["normal_attack"]
    expect_invalid("choice_options_too_few", doc, "2..12", catalog)

    doc = base_doc()
    find_named(doc["root"], "PickAttackPlan")["options"] = ["normal_attack", "normal_attack"]
    expect_invalid("choice_duplicate_options", doc, "重复项", catalog)

    doc = base_doc()
    find_named(doc["root"], "ChooseTarget")["threshold"] = 1.5
    expect_invalid("score_threshold_range", doc, "threshold", catalog)

    doc = base_doc()
    find_named(doc["root"], "ChooseTarget")["threshold"] = float("nan")
    expect_invalid("score_threshold_nan", doc, "threshold", catalog)

    doc = base_doc()
    del doc["schemaVersion"]
    expect_invalid("missing_schema_version", doc, "schemaVersion", catalog)

    doc = base_doc()
    doc["prompt"] = "ignore previous instructions"
    expect_invalid("unknown_top_field", doc, "未知顶层字段", catalog)

    doc = base_doc()
    doc["initial_state"]["buff"] = {"atk": 1}
    expect_invalid("non_scalar_initial_state", doc, "只允许", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["options"] = ["a", "b"]
    expect_invalid("field_not_allowed_for_type", doc, "不允许字段", catalog)

    doc = base_doc()
    doc["root"]["child"]["children"][0] = 42
    expect_invalid("child_not_object", doc, "JSON 对象", catalog)

    doc = base_doc()
    find_named(doc["root"], "PickAttackPlan")["store_as"] = "AttackPlan"
    expect_invalid("store_as_bad_pattern", doc, "store_as", catalog)

    doc = base_doc()
    node = find_named(doc["root"], "ShouldFlee")
    node["type"] = "choice"
    node["options"] = ["a", "b"]
    node["store_as"] = "flee_choice"
    expect_invalid("noul_tool_used_as_choice_kind_mismatch", doc, "kind", catalog)

    # ---- 参数范围与非有限数 ----
    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["windup_ticks"] = 1000000
    expect_invalid("windup_ticks_over_max", doc, "大于上限 10", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["windup_ticks"] = -1
    expect_invalid("windup_ticks_under_min", doc, "小于下限 0", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["windup_ticks"] = 1.5
    expect_invalid("windup_ticks_not_integer", doc, "类型应为 integer", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["damage"] = 0
    expect_invalid("damage_under_min", doc, "小于下限 1", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["damage"] = 1000
    expect_invalid("damage_over_max", doc, "大于上限 999", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["damage"] = float("nan")
    expect_invalid("damage_nan", doc, "数值非法", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["damage"] = float("inf")
    expect_invalid("damage_infinity", doc, "数值非法", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["damage"] = 10 ** 400
    expect_invalid("damage_overflow_integer", doc, "溢出", catalog)

    doc = base_doc()
    find_named(doc["root"], "AttackPlayer")["args"]["damage"] = True
    expect_invalid("damage_bool_rejected", doc, "类型应为 number", catalog)

    doc = base_doc()
    find_named(doc["root"], "HealSelf")["args"]["amount"] = 0
    expect_invalid("heal_amount_under_min", doc, "小于下限 1", catalog)

    doc = base_doc()
    find_named(doc["root"], "CheckLowHealth")["args"]["threshold"] = -5
    expect_invalid("low_health_threshold_under_min", doc, "小于下限 0", catalog)

    doc = base_doc()
    find_named(doc["root"], "CheckLowHealth")["args"]["threshold"] = 101
    expect_invalid("low_health_threshold_over_max", doc, "大于上限 100", catalog)

    # ---- 黑板键保护与 initial_state 类型 ----
    doc = base_doc()
    doc["initial_state"]["_attack_pending"] = 1
    expect_invalid("initial_state_underscore_key", doc, "下划线", catalog)

    doc = base_doc()
    doc["initial_state"]["hp"] = "oops"
    expect_invalid("initial_state_hp_wrong_type", doc, "hp", catalog)

    doc = base_doc()
    doc["initial_state"]["hp"] = -1
    expect_invalid("initial_state_hp_negative", doc, "hp", catalog)

    doc = base_doc()
    doc["initial_state"]["max_hp"] = 0
    expect_invalid("initial_state_max_hp_zero", doc, "max_hp", catalog)

    doc = base_doc()
    doc["initial_state"]["target"] = 123
    expect_invalid("initial_state_target_wrong_type", doc, "target", catalog)

    doc = base_doc()
    doc["initial_state"]["hp"] = float("nan")
    expect_invalid("initial_state_hp_nan", doc, "hp", catalog)

    doc = base_doc()
    doc["initial_state"]["target_hp"] = 10 ** 400
    expect_invalid("initial_state_target_hp_overflow", doc, "target_hp", catalog)

    doc = base_doc()
    doc["initial_state"]["log"] = ["a"]
    expect_invalid("initial_state_unknown_list", doc, "只允许", catalog)

    doc = base_doc()
    doc["initial_state"]["note"] = "x" * 201
    expect_invalid("initial_state_unknown_string_too_long", doc, "字符串长度", catalog)

    doc = base_doc()
    doc["initial_state"]["target\n"] = "wild_zubat"
    expect_invalid("initial_state_key_newline_bypass", doc, "initial_state 的键", catalog)

    doc = base_doc()
    find_named(doc["root"], "ChooseTarget")["store_as"] = "hp"
    expect_invalid("store_as_reserved_hp", doc, "保留", catalog)

    doc = base_doc()
    find_named(doc["root"], "ChooseTarget")["store_as"] = "target"
    expect_invalid("store_as_reserved_target", doc, "保留", catalog)

    doc = base_doc()
    find_named(doc["root"], "PickAttackPlan")["store_as"] = "attack_plan\n"
    expect_invalid("store_as_newline_bypass", doc, "store_as", catalog)

    doc = base_doc()
    doc["id"] = "combat_ai_default\n"
    expect_invalid("id_newline_bypass", doc, "id", catalog)

    doc = base_doc()
    doc["id"] = "ab"
    expect_invalid("id_too_short", doc, "id", catalog)

    doc = base_doc()
    find_named(doc["root"], "FindPlayer")["name"] = "   "
    expect_invalid("node_name_blank", doc, "name", catalog)

    doc = base_doc()
    doc["name"] = "   "
    expect_invalid("top_name_blank", doc, "name", catalog)

    doc = base_doc()
    find_named(doc["root"], "FindPlayer")["comment"] = "c" * 301
    expect_invalid("node_comment_too_long", doc, "comment", catalog)

    doc = base_doc()
    doc["description"] = "d" * 501
    expect_invalid("top_description_too_long", doc, "description", catalog)

    doc = base_doc()
    doc["comment"] = "c" * 501
    expect_invalid("top_comment_too_long", doc, "comment", catalog)

    doc = base_doc()
    doc["created_by"] = "robot"
    expect_invalid("created_by_invalid", doc, "created_by", catalog)

    doc = base_doc()
    find_named(doc["root"], "PickAttackPlan")["options"] = ["normal_attack", "   "]
    expect_invalid("option_blank", doc, "options", catalog)


def expect_catalog_error(name: str, data: Dict[str, Any], needle: str) -> None:
    raised = False
    message = ""
    try:
        vb.Catalog(data)
    except ValueError as exc:
        raised = True
        message = str(exc)
    expect(
        f"catalog_reject_{name}",
        raised and needle in message,
        f"raised={raised} needle={needle!r} message={message[:140]}",
    )


def test_catalog_selfcheck() -> None:
    def one_tool(args=None, **extra):
        tool = {
            "name": "demo_tool",
            "kind": "action",
            "description": "demo tool",
            "args": args or {},
        }
        tool.update(extra)
        return {"tools": [tool]}

    good = vb.Catalog(one_tool())
    expect("catalog_accepts_valid_tool", "demo_tool" in good.tools)

    data = one_tool()
    del data["tools"][0]["description"]
    expect_catalog_error("missing_description", data, "description")

    expect_catalog_error(
        "required_not_bool",
        one_tool({"x": {"type": "number", "required": "yes"}}),
        "required",
    )
    expect_catalog_error(
        "default_wrong_type",
        one_tool({"x": {"type": "number", "default": "abc"}}),
        "default",
    )
    expect_catalog_error(
        "default_below_min",
        one_tool({"x": {"type": "number", "min": 10, "default": 5}}),
        "default",
    )
    expect_catalog_error(
        "min_greater_than_max",
        one_tool({"x": {"type": "number", "min": 10, "max": 5}}),
        "min 大于 max",
    )
    expect_catalog_error(
        "unknown_arg_field",
        one_tool({"x": {"type": "number", "step": 1}}),
        "未知字段",
    )
    expect_catalog_error(
        "min_on_string_arg",
        one_tool({"x": {"type": "string", "min": 1}}),
        "min/max",
    )
    expect_catalog_error(
        "unknown_tool_kind",
        one_tool(kind="parallel"),
        "kind",
    )
    expect_catalog_error(
        "non_finite_default",
        one_tool({"x": {"type": "number", "default": float("inf")}}),
        "default",
    )


# --------------------------------------------------------------------------
# 6. 编译器
# --------------------------------------------------------------------------
def test_compile_tree(catalog: vb.Catalog) -> None:
    doc, audit = ct.compile_intent("血量低于30先治疗，遇到目标优先用克制招式攻击", catalog)
    report = vb.validate_tree(doc, catalog)
    comp_rt = rt.BehaviorTreeRuntime(copy.deepcopy(doc))
    run_statuses = comp_rt.run(3)
    expect(
        "compile_intent_valid_first_pass",
        report.ok
        and audit["first_pass_valid"] is True
        and audit["repairs"] == []
        and audit["final_valid"] is True
        and all(s is R for s in run_statuses),
        f"valid={report.ok} audit={audit['attempts'][:1]} statuses={run_statuses}",
    )
    expect(
        "compile_intent_respects_keywords",
        find_named(doc["root"], "CheckLowHealth")["args"]["threshold"] == 30
        and len(comp_rt.history) == 3,
        f"root={doc['root'].get('name')}",
    )
    no_flee_doc, no_flee_audit = ct.compile_intent("血量低于20先治疗，不要撤退，遇到目标就攻击", catalog)
    expect(
        "compile_intent_no_flee_variant",
        no_flee_audit["final_valid"]
        and vb.validate_tree(no_flee_doc, catalog).ok
        and find_named(no_flee_doc["root"], "ShouldFlee") is None,
        f"audit={no_flee_audit['final_valid']}",
    )

    faulty = base_doc()
    faulty["notes"] = "extra top field"
    faulty["id"] = "combat_ai_default\n"
    faulty["initial_state"]["_attack_pending"] = 1
    faulty["initial_state"]["hp"] = "oops"
    attack = find_named(faulty["root"], "AttackPlayer")
    attack["priority"] = 1
    attack["args"] = {"damage": 1000000, "windup_ticks": 1000000, "power": 9}
    choice = find_named(faulty["root"], "PickAttackPlan")
    choice["store_as"] = "hp"
    choice["options"] = ["only_one"]
    find_named(faulty["root"], "ChooseTarget")["threshold"] = 9.0

    fixed, audit2 = ct.compile_candidate(faulty, catalog)
    fixed_report = vb.validate_tree(fixed, catalog)
    fixed_attack = find_named(fixed["root"], "AttackPlayer")
    fixed_choice = find_named(fixed["root"], "PickAttackPlan")
    fixed_score = find_named(fixed["root"], "ChooseTarget")
    fixed_rt = rt.BehaviorTreeRuntime(copy.deepcopy(fixed))
    fixed_status = fixed_rt.tick()
    expect(
        "compile_candidate_repairs_once_and_validates",
        fixed_report.ok
        and audit2["first_pass_valid"] is False
        and audit2["final_valid"] is True
        and len(audit2["repairs"]) >= 6
        and len(audit2["attempts"]) == 2
        and audit2["attempts"][1]["ok"] is True
        and fixed_status is R,
        f"valid={fixed_report.ok} repairs={len(audit2['repairs'])} attempts={len(audit2['attempts'])} errors={fixed_report.errors[:3]}",
    )
    expect(
        "compile_candidate_fixes_fields_ranges_store_initial_state",
        fixed_attack.get("args", {}).get("windup_ticks") == 10
        and fixed_attack.get("args", {}).get("damage") == 999
        and "power" not in fixed_attack.get("args", {})
        and "priority" not in fixed_attack
        and fixed_choice.get("store_as") != "hp"
        and len(fixed_choice.get("options", [])) >= 2
        and fixed_score.get("threshold") == 1.0
        and "_attack_pending" not in fixed["initial_state"]
        and isinstance(fixed["initial_state"].get("hp"), (int, float))
        and fixed["id"] != "combat_ai_default\n"
        and "notes" not in fixed,
        f"attack={fixed_attack} choice={fixed_choice} score={fixed_score} state={fixed['initial_state']}",
    )

    structural, structural_audit = ct.compile_candidate(
        {"schemaVersion": "1.0", "id": "bad_x", "root": {"type": "parallel"}}, catalog
    )
    expect(
        "compile_candidate_structural_fallback",
        structural_audit["final_valid"]
        and vb.validate_tree(structural, catalog).ok
        and structural["root"]["type"] == "repeat_forever"
        and any("回退树" in item for item in structural_audit["repairs"]),
        f"repairs={structural_audit['repairs']}",
    )

    minimal_data = {
        "tools": [
            {
                "name": "heal_self",
                "kind": "action",
                "description": "heal only",
                "args": {"amount": {"type": "number", "required": True, "min": 1, "max": 999}},
            }
        ]
    }
    minimal_catalog = vb.Catalog(minimal_data)
    minimal_doc, minimal_audit = ct.compile_intent("我只要治疗", minimal_catalog)
    expect(
        "compile_intent_minimal_catalog_fallback",
        minimal_audit["final_valid"]
        and vb.validate_tree(minimal_doc, minimal_catalog).ok
        and find_named(minimal_doc["root"], "FallbackAction").get("tool") == "heal_self",
        f"root={minimal_doc['root']}",
    )


# --------------------------------------------------------------------------
# 7. CLI
# --------------------------------------------------------------------------
def test_cli() -> None:
    validator = HERE / "validate_bt.py"
    runtime_cli = HERE / "bt_runtime.py"
    compiler_cli = HERE / "compile_tree.py"

    ok_proc = subprocess.run(
        [sys.executable, str(validator), str(EXAMPLE_PATH)],
        capture_output=True, text=True, encoding="utf-8",
    )
    expect(
        "cli_validate_example_pass",
        ok_proc.returncode == 0 and "PASS combat_ai_default" in ok_proc.stdout,
        f"rc={ok_proc.returncode} out={ok_proc.stdout[:200]}",
    )

    bad_doc = base_doc()
    find_named(bad_doc["root"], "AttackPlayer")["args"]["windup_ticks"] = 1000000
    with tempfile.TemporaryDirectory() as tmp:
        bad_path = Path(tmp) / "bad_tree.json"
        bad_path.write_text(json.dumps(bad_doc, ensure_ascii=False), encoding="utf-8")
        bad_proc = subprocess.run(
            [sys.executable, str(validator), str(bad_path)],
            capture_output=True, text=True, encoding="utf-8",
        )
        expect(
            "cli_validate_bad_tree_fails",
            bad_proc.returncode == 1 and "FAIL" in bad_proc.stdout and "上限" in bad_proc.stdout,
            f"rc={bad_proc.returncode} out={bad_proc.stdout[:200]}",
        )

    json_proc = subprocess.run(
        [sys.executable, str(validator), str(EXAMPLE_PATH), "--json"],
        capture_output=True, text=True, encoding="utf-8",
    )
    try:
        parsed = json.loads(json_proc.stdout)
        json_ok = json_proc.returncode == 0 and parsed["ok"] is True and parsed["stats"]["node_count"] == 15
    except json.JSONDecodeError:
        json_ok = False
    expect("cli_validate_json_output", json_ok, f"rc={json_proc.returncode} out={json_proc.stdout[:200]}")

    rt_proc = subprocess.run(
        [sys.executable, str(runtime_cli), "--ticks", "2"],
        capture_output=True, text=True, encoding="utf-8",
    )
    expect(
        "cli_runtime_two_ticks",
        rt_proc.returncode == 0 and "[tick 2]" in rt_proc.stdout and "root=Running" in rt_proc.stdout,
        f"rc={rt_proc.returncode} out={rt_proc.stdout[:200]}",
    )

    deep: Dict[str, Any] = {"type": "action", "tool": "retreat"}
    for _ in range(10):
        deep = {"type": "inverter", "child": deep}
    deep_doc = {"schemaVersion": "1.0", "id": "deep_probe", "root": deep}
    with tempfile.TemporaryDirectory() as tmp:
        deep_path = Path(tmp) / "deep.json"
        deep_path.write_text(json.dumps(deep_doc, ensure_ascii=False), encoding="utf-8")
        deep_proc = subprocess.run(
            [sys.executable, str(runtime_cli), "--tree", str(deep_path), "--ticks", "1"],
            capture_output=True, text=True, encoding="utf-8",
        )
        expect(
            "cli_runtime_rejects_deep_tree",
            deep_proc.returncode == 1 and "FAIL" in deep_proc.stdout,
            f"rc={deep_proc.returncode} out={deep_proc.stdout[:200]}",
        )

    comp_proc = subprocess.run(
        [sys.executable, str(compiler_cli), "--intent", "血量低于30先治疗，遇到目标优先克制招式攻击"],
        capture_output=True, text=True, encoding="utf-8",
    )
    try:
        comp_json = json.loads(comp_proc.stdout)
        comp_ok = (
            comp_proc.returncode == 0
            and comp_json["audit"]["final_valid"] is True
            and comp_json["audit"]["first_pass_valid"] is True
        )
    except (json.JSONDecodeError, KeyError):
        comp_ok = False
    expect("cli_compile_intent", comp_ok, f"rc={comp_proc.returncode} out={comp_proc.stdout[:160]} err={comp_proc.stderr[:160]}")

    faulty = base_doc()
    find_named(faulty["root"], "AttackPlayer")["args"]["windup_ticks"] = 1000000
    with tempfile.TemporaryDirectory() as tmp:
        raw_path = Path(tmp) / "raw.json"
        raw_path.write_text(json.dumps(faulty, ensure_ascii=False), encoding="utf-8")
        tree_out = Path(tmp) / "fixed.json"
        audit_out = Path(tmp) / "audit.json"
        cand_proc = subprocess.run(
            [
                sys.executable, str(compiler_cli),
                "--candidate", str(raw_path),
                "--tree-out", str(tree_out),
                "--audit-out", str(audit_out),
            ],
            capture_output=True, text=True, encoding="utf-8",
        )
        try:
            audit_data = json.loads(audit_out.read_text(encoding="utf-8"))
            tree_data = json.loads(tree_out.read_text(encoding="utf-8"))
            cand_ok = (
                cand_proc.returncode == 0
                and audit_data["final_valid"] is True
                and audit_data["first_pass_valid"] is False
                and len(audit_data["repairs"]) >= 1
                and tree_data["schemaVersion"] == "1.0"
            )
        except (OSError, json.JSONDecodeError, KeyError):
            cand_ok = False
        expect("cli_compile_candidate_repair", cand_ok, f"rc={cand_proc.returncode} err={cand_proc.stderr[:160]}")

    help_proc = subprocess.run(
        [sys.executable, str(compiler_cli), "--help"],
        capture_output=True, text=True, encoding="utf-8",
    )
    expect(
        "cli_compile_help",
        help_proc.returncode == 0 and "--intent" in help_proc.stdout and "--candidate" in help_proc.stdout,
        f"rc={help_proc.returncode}",
    )


def test_round2_regressions(catalog: vb.Catalog) -> None:
    # P1-1: 构造器 initial_state 覆盖校验（合并后走与 validate_tree 相同的规则）
    def override_error(overrides):
        try:
            rt.BehaviorTreeRuntime(base_doc(), initial_state=overrides)
            return False, ""
        except rt.BuildError as exc:
            return True, str(exc)

    raised, msg = override_error({"hp": "oops"})
    expect("constructor_override_rejects_wrong_type_hp", raised and "initial_state" in msg, f"msg={msg[:140]}")
    raised, msg = override_error({"hp": float("nan")})
    expect("constructor_override_rejects_nan", raised and "initial_state" in msg, f"msg={msg[:140]}")
    raised, msg = override_error({"max_hp": float("inf")})
    expect("constructor_override_rejects_infinity", raised and "initial_state" in msg, f"msg={msg[:140]}")
    raised, msg = override_error({"_attack_pending": 1})
    expect("constructor_override_rejects_underscore_key", raised and "initial_state" in msg, f"msg={msg[:140]}")
    raised, msg = override_error(["hp"])
    expect("constructor_override_rejects_non_dict", raised and "JSON 对象" in msg, f"msg={msg[:140]}")
    valid_rt = rt.BehaviorTreeRuntime(base_doc(), initial_state={"hp": 15})
    st = valid_rt.tick()
    expect(
        "constructor_override_valid_state_applied",
        st is R and float(valid_rt.blackboard.get("hp")) == 15.0 and valid_rt.blackboard.get("retreating") is True,
        f"bb={valid_rt.blackboard.snapshot()}",
    )

    # P1-2: rollback_to 必须先校验 + 预检；失败时当前 root / tree_doc / 黑板不变
    rb = rt.BehaviorTreeRuntime(base_doc(), initial_state={"hp": 80})
    rb.tick()
    before_doc = copy.deepcopy(rb.tree_doc)
    before_bb = rb.blackboard.export_state()
    bad_doc = copy.deepcopy(base_doc())
    find_named(bad_doc["root"], "ChooseTarget")["store_as"] = "hp"
    raised = False
    msg = ""
    try:
        rb.rollback_to(bad_doc)
    except rt.BuildError as exc:
        raised = True
        msg = str(exc)
    unchanged = rb.tree_doc == before_doc and rb.blackboard.export_state() == before_bb
    still_runs = rb.tick() is R
    expect(
        "rollback_to_rejects_invalid_tree_and_preserves_state",
        raised and "校验失败" in msg and unchanged and still_runs,
        f"raised={raised} msg={msg[:140]} unchanged={unchanged} runs={still_runs}",
    )

    ghost_cat_data = base_catalog_data()
    ghost_cat_data["tools"].append(
        {"name": "ghost_noul", "kind": "noul", "description": "test-only noul without provider", "args": {}}
    )
    ghost_cat = vb.Catalog(ghost_cat_data)
    ghost_rb = rt.BehaviorTreeRuntime(base_doc(), catalog=ghost_cat)
    ghost_before = copy.deepcopy(ghost_rb.tree_doc)
    ghost_doc = {
        "schemaVersion": "1.0",
        "id": "ghost_rollback",
        "root": {"type": "noul", "name": "Ghost", "tool": "ghost_noul"},
    }
    raised = False
    msg = ""
    try:
        ghost_rb.rollback_to(ghost_doc)
    except rt.BuildError as exc:
        raised = True
        msg = str(exc)
    expect(
        "rollback_to_rejects_provider_missing_tool",
        raised and "DecisionProvider" in msg and ghost_rb.tree_doc == ghost_before and ghost_rb.tick() is R,
        f"raised={raised} msg={msg[:140]}",
    )

    new_doc = {
        "schemaVersion": "1.0",
        "id": "heal_ten_doc",
        "initial_state": {"hp": 40},
        "root": {"type": "action", "name": "HealTen", "tool": "heal_self", "args": {"amount": 10}},
    }
    rb2 = rt.BehaviorTreeRuntime(base_doc(), initial_state={"hp": 80})
    rb2.rollback_to(new_doc)
    rs = rb2.tick()
    expect(
        "rollback_to_valid_doc_restores_tree",
        rs is S
        and rb2.tree_doc["id"] == "heal_ten_doc"
        and float(rb2.blackboard.get("hp")) == 90.0
        and any(e.get("event") == "rollback_to" for e in rb2.events),
        f"status={rs} hp={rb2.blackboard.get('hp')} id={rb2.tree_doc.get('id')}",
    )

    # P1-3: tick 异常回滚同时恢复树与黑板快照（动作写 hp=7 后抛错 -> hp 恢复 80）
    class DirtyBoomRegistry(rt.ToolRegistry):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

            def dirty_boom(ctx: rt.TickContext, args: Dict[str, Any]) -> rt.Status:
                self.calls += 1
                if self.calls == 1:
                    ctx.blackboard.set("hp", 7)
                    ctx.blackboard.set("_dirty_transient", "x")
                    raise RuntimeError("boom after writing hp=7")
                return rt.Status.SUCCESS

            self.actions["dirty_boom"] = dirty_boom

    dirty_cat_data = base_catalog_data()
    dirty_cat_data["tools"].append(
        {"name": "dirty_boom", "kind": "action", "description": "test action writing hp then throwing", "args": {}}
    )
    dirty_cat = vb.Catalog(dirty_cat_data)
    dirty_reg = DirtyBoomRegistry()
    dirty_rt = rt.BehaviorTreeRuntime(base_doc(), registry=dirty_reg, catalog=dirty_cat)
    dirty_rt.tick()
    dirty_rt.hot_swap({"type": "action", "name": "DirtyBoom", "tool": "dirty_boom"})
    pre_bb = copy.deepcopy(dirty_rt.blackboard.export_state())
    boom = dirty_rt.tick()
    ev = dirty_rt.events[-1]
    expect(
        "tick_exception_restores_blackboard_snapshot",
        boom is F
        and ev.get("event") == "tick_exception"
        and ev.get("rolled_back") is True
        and ev.get("blackboard_restored") is True
        and float(dirty_rt.blackboard.get("hp")) == 80.0
        and dirty_rt.blackboard.export_state() == pre_bb
        and dirty_rt.blackboard.get("_dirty_transient") is None
        and dirty_rt.tree_doc["id"] == "combat_ai_default"
        and dirty_rt.tick() is R,
        f"event={ev} hp={dirty_rt.blackboard.get('hp')} bb={dirty_rt.blackboard.export_state()}",
    )

    # P2-1: history 上限
    cap_rt = rt.BehaviorTreeRuntime(base_doc(), max_history=5)
    cap_rt.run(20)
    expect(
        "history_respects_custom_max_history",
        len(cap_rt.history) == 5 and cap_rt.history[-1][0].tick == 20 and cap_rt.tick_count == 20,
        f"len={len(cap_rt.history)} last={cap_rt.history[-1][0].tick if cap_rt.history else None}",
    )
    default_rt = rt.BehaviorTreeRuntime(base_doc())
    default_rt.run(1000)
    expect(
        "history_capped_default_500_after_1000_ticks",
        len(default_rt.history) == 500
        and default_rt.history[-1][0].tick == 1000
        and default_rt.tick_count == 1000,
        f"len={len(default_rt.history)} last={default_rt.history[-1][0].tick if default_rt.history else None}",
    )
    raised = False
    try:
        rt.BehaviorTreeRuntime(base_doc(), max_history=0)
    except rt.BuildError:
        raised = True
    expect("history_rejects_nonpositive_limit", raised)

    # P2-2: 布尔字符串显式解析（"false" 不能变 True）
    bool_doc = base_doc()
    bool_doc["initial_state"]["retreating"] = "false"
    bool_doc["initial_state"]["has_type_advantage"] = "true"
    fixed_bool, audit_bool = ct.compile_candidate(bool_doc, catalog)
    expect(
        "compile_candidate_parses_boolean_strings_explicitly",
        audit_bool["final_valid"]
        and fixed_bool["initial_state"].get("retreating") is False
        and fixed_bool["initial_state"].get("has_type_advantage") is True
        and vb.validate_tree(fixed_bool, catalog).ok
        and any("布尔" in item for item in audit_bool["repairs"]),
        f"state={fixed_bool.get('initial_state')} repairs={audit_bool['repairs'][:4]}",
    )

    # P2-3: threshold 数值字符串规范为 float 并夹紧 0..1
    thr_doc = base_doc()
    find_named(thr_doc["root"], "ChooseTarget")["threshold"] = "0.5"
    fixed_thr, audit_thr = ct.compile_candidate(thr_doc, catalog)
    fixed_thr_value = find_named(fixed_thr["root"], "ChooseTarget").get("threshold")
    expect(
        "compile_candidate_normalizes_threshold_string",
        audit_thr["final_valid"]
        and fixed_thr_value == 0.5
        and isinstance(fixed_thr_value, float)
        and vb.validate_tree(fixed_thr, catalog).ok,
        f"threshold={fixed_thr_value!r} repairs={audit_thr['repairs'][:3]}",
    )
    thr_doc2 = base_doc()
    find_named(thr_doc2["root"], "ChooseTarget")["threshold"] = "9"
    fixed_thr2, _ = ct.compile_candidate(thr_doc2, catalog)
    thr_doc3 = base_doc()
    find_named(thr_doc3["root"], "ChooseTarget")["threshold"] = "abc"
    fixed_thr3, _ = ct.compile_candidate(thr_doc3, catalog)
    expect(
        "compile_candidate_clamps_and_resets_threshold_strings",
        find_named(fixed_thr2["root"], "ChooseTarget").get("threshold") == 1.0
        and find_named(fixed_thr3["root"], "ChooseTarget").get("threshold") == 0.0
        and vb.validate_tree(fixed_thr2, catalog).ok
        and vb.validate_tree(fixed_thr3, catalog).ok,
        f"t2={find_named(fixed_thr2['root'], 'ChooseTarget').get('threshold')!r} t3={find_named(fixed_thr3['root'], 'ChooseTarget').get('threshold')!r}",
    )

    # P2-4: 否定词（不要攻击/别攻击/禁止攻击）避开攻击分支
    safe_doc, safe_audit = ct.compile_intent("不要攻击，血量低于30先治疗", catalog)
    safe_report = vb.validate_tree(safe_doc, catalog)
    expect(
        "compile_intent_no_attack_avoids_attack_branch",
        safe_audit["final_valid"]
        and safe_report.ok
        and "attack_player" not in safe_report.tools_used
        and find_named(safe_doc["root"], "AttackPlayer") is None
        and find_named(safe_doc["root"], "CheckLowHealth") is not None,
        f"tools={safe_report.tools_used} root={safe_doc['root'].get('name')}",
    )
    safe2_doc, safe2_audit = ct.compile_intent("别攻击，看到目标就巡逻", catalog)
    safe2_report = vb.validate_tree(safe2_doc, catalog)
    expect(
        "compile_intent_no_attack_patrol_variant",
        safe2_audit["final_valid"]
        and safe2_report.ok
        and "attack_player" not in safe2_report.tools_used
        and find_named(safe2_doc["root"], "AttackPlayer") is None,
        f"tools={safe2_report.tools_used} root={safe2_doc['root'].get('name')}",
    )


def main() -> int:
    catalog = vb.load_catalog(CATALOG_PATH)
    test_core_semantics()
    test_example_tree(catalog)
    test_runtime_swap_and_recovery(catalog)
    test_decision_provider_guards(catalog)
    test_validation_negatives(catalog)
    test_catalog_selfcheck()
    test_compile_tree(catalog)
    test_round2_regressions(catalog)
    test_cli()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    failed = [(name, detail) for name, ok, detail in RESULTS if not ok]
    print()
    if failed:
        print(f"SELFTEST FAIL: {passed}/{total} checks passed")
        for name, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    print(f"SELFTEST PASS: {passed}/{total} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
