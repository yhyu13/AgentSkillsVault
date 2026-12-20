#!/usr/bin/env python3
"""轻量行为树运行时（skill: game-ai-behavior-tree-llm）。

来源标注：
- BTStatus / BTNode / Sequence / Selector / Condition / Action /
  RepeatForever / Inverter / 定时脉冲驱动：原片 BV18BFKzDETh 的核心结构
  （[00:00-01:25] 内核，[01:25-02:09] CombatAI 与 setInterval）。
- 黑板、从 JSON 构建节点树、Jev 式 Choice/Noul/Score 快决策节点、
  逐 tick 跟踪日志、响应式 Selector 抢占、热插拔校验、last_known_good 回退、
  tick 异常自动回滚：本项目延伸设计。

用法：
  python scripts/bt_runtime.py                       # 运行示例树 8 个 tick
  python scripts/bt_runtime.py --tree my_tree.json --ticks 12
入口会先执行 validate_bt 全量校验，校验失败或构建失败退出码为 1。
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import validate_bt as vb  # noqa: E402

DEFAULT_TREE = HERE.parent / "templates" / "example_tree.json"
DEFAULT_CATALOG = HERE.parent / "templates" / "tool_catalog.json"
ATTACK_PLAN_MULTIPLIER = {
    "normal_attack": 1.0,
    "quick_attack": 0.75,
    "type_advantage_attack": 1.5,
}
DEFAULT_TARGET_HP = 60.0
MAX_NODES_DEFAULT = 64
MAX_DEPTH_DEFAULT = 8
MAX_HISTORY_DEFAULT = 500


class Status(Enum):
    SUCCESS = "Success"
    FAILURE = "Failure"
    RUNNING = "Running"


class BuildError(ValueError):
    """JSON 描述无法校验/构建成可执行节点时抛出。"""


class DecisionError(RuntimeError):
    """快决策 provider 返回非法结果（非有限数、越界、缺选项）时抛出。"""


def _finite(value: Any) -> Optional[float]:
    if not vb.is_number(value):
        return None
    try:
        as_float = float(value)
    except OverflowError:
        return None
    return as_float if math.isfinite(as_float) else None


class Blackboard:
    """键值黑板：节点之间只通过黑板共享状态，不直接互相调用。"""

    def __init__(self, initial: Optional[Dict[str, Any]] = None) -> None:
        self._data: Dict[str, Any] = dict(initial or {})

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def delete(self, key: str) -> bool:
        return self._data.pop(key, None) is not None

    def update(self, values: Dict[str, Any]) -> None:
        self._data.update(values)

    def snapshot(self) -> Dict[str, Any]:
        return {k: v for k, v in self._data.items() if not k.startswith("_")}

    def transient_keys(self) -> List[str]:
        return sorted(k for k in self._data if k.startswith("_"))

    def clear_transient(self) -> List[str]:
        """清理所有下划线前缀的运行时瞬态键，返回被清理的键列表。"""
        removed = sorted(k for k in self._data if k.startswith("_"))
        for key in removed:
            del self._data[key]
        return removed

    def export_state(self) -> Dict[str, Any]:
        """导出包含瞬态键在内的黑板完整深拷贝，用于 tick 异常回滚。"""
        return copy.deepcopy(self._data)

    def restore_state(self, state: Dict[str, Any]) -> None:
        """把黑板恢复到给定快照（深拷贝，避免共享引用）。"""
        self._data = copy.deepcopy(state)


@dataclass
class TraceEntry:
    tick: int
    node: str
    node_type: str
    status: str
    depth: int


@dataclass
class TickContext:
    tick: int
    blackboard: Blackboard
    trace: List[TraceEntry] = field(default_factory=list)
    depth: int = 0


class Node:
    """所有行为树节点的基类。tick() 是驱动整棵树的唯一入口。"""

    kind = "node"

    def __init__(self, name: Optional[str] = None) -> None:
        self.name = name or self.__class__.__name__

    def tick(self, ctx: TickContext) -> Status:
        ctx.depth += 1
        try:
            status = self._tick(ctx)
        finally:
            ctx.depth -= 1
        ctx.trace.append(TraceEntry(ctx.tick, self.name, self.kind, status.value, ctx.depth))
        return status

    def _tick(self, ctx: TickContext) -> Status:
        raise NotImplementedError

    def reset(self, ctx: Optional[TickContext] = None) -> None:
        """子树被抢占、替换或强制重规划时清理跨 tick 内部状态。"""


class Sequence(Node):
    """顺序器（逻辑与）：子节点依次执行，Failure 立即中断，全部 Success 才成功。"""

    kind = "sequence"

    def __init__(self, children: List[Node], name: Optional[str] = None) -> None:
        super().__init__(name)
        if not children:
            raise BuildError("Sequence 至少需要一个子节点")
        self.children = list(children)
        self._current = 0

    def reset(self, ctx: Optional[TickContext] = None) -> None:
        self._current = 0
        for child in self.children:
            child.reset(ctx)

    def _tick(self, ctx: TickContext) -> Status:
        while self._current < len(self.children):
            status = self.children[self._current].tick(ctx)
            if status is Status.RUNNING:
                return Status.RUNNING
            if status is Status.FAILURE:
                self._current = 0
                return Status.FAILURE
            self._current += 1
        self._current = 0
        return Status.SUCCESS


class Selector(Node):
    """响应式选择器（逻辑或 / 优先级）。

    - 遇 Success 立即成功并归零；遇 Running 保留当前索引。
    - 若上个 tick 停在某个 Running 子节点上（current > 0），本 tick 先重评
      它左侧所有更高优先级子节点：一旦有高优先级子节点返回 Success 或
      Running，立即抢占并重置被抢占的低优先级子树。
    """

    kind = "selector"

    def __init__(self, children: List[Node], name: Optional[str] = None) -> None:
        super().__init__(name)
        if not children:
            raise BuildError("Selector 至少需要一个子节点")
        self.children = list(children)
        self._current = 0

    def reset(self, ctx: Optional[TickContext] = None) -> None:
        self._current = 0
        for child in self.children:
            child.reset(ctx)

    def _reset_from(self, start: int, ctx: TickContext) -> None:
        for index in range(start, len(self.children)):
            self.children[index].reset(ctx)

    def _tick(self, ctx: TickContext) -> Status:
        if self._current > 0:
            for index in range(self._current):
                status = self.children[index].tick(ctx)
                if status is Status.RUNNING:
                    self._reset_from(index + 1, ctx)
                    self._current = index
                    return Status.RUNNING
                if status is Status.SUCCESS:
                    self._reset_from(index + 1, ctx)
                    self._current = 0
                    return Status.SUCCESS
        while self._current < len(self.children):
            status = self.children[self._current].tick(ctx)
            if status is Status.RUNNING:
                return Status.RUNNING
            if status is Status.SUCCESS:
                self._current = 0
                return Status.SUCCESS
            self._current += 1
        self._current = 0
        return Status.FAILURE


class Inverter(Node):
    """装饰器：交换 Success 与 Failure，Running 原样透传。"""

    kind = "inverter"

    def __init__(self, child: Node, name: Optional[str] = None) -> None:
        super().__init__(name)
        self.child = child

    def reset(self, ctx: Optional[TickContext] = None) -> None:
        self.child.reset(ctx)

    def _tick(self, ctx: TickContext) -> Status:
        status = self.child.tick(ctx)
        if status is Status.SUCCESS:
            return Status.FAILURE
        if status is Status.FAILURE:
            return Status.SUCCESS
        return Status.RUNNING


class RepeatForever(Node):
    """装饰器：每 tick 都驱动子节点，无视子节点结果，始终返回 Running。"""

    kind = "repeat_forever"

    def __init__(self, child: Node, name: Optional[str] = None) -> None:
        super().__init__(name)
        self.child = child

    def reset(self, ctx: Optional[TickContext] = None) -> None:
        self.child.reset(ctx)

    def _tick(self, ctx: TickContext) -> Status:
        self.child.tick(ctx)
        return Status.RUNNING


class Condition(Node):
    """叶子：布尔谓词映射为 Success / Failure。"""

    kind = "condition"

    def __init__(self, name: str, predicate: Callable[[TickContext], bool]) -> None:
        super().__init__(name)
        self._predicate = predicate

    def _tick(self, ctx: TickContext) -> Status:
        return Status.SUCCESS if self._predicate(ctx) else Status.FAILURE


class Action(Node):
    """叶子：执行动作。可返回 Status，也可返回 bool / None（None 与 True 视为 Success）。"""

    kind = "action"

    def __init__(
        self,
        name: str,
        behavior: Callable[[TickContext], Any],
        on_reset: Optional[Callable[[TickContext], Any]] = None,
    ) -> None:
        super().__init__(name)
        self._behavior = behavior
        self._on_reset = on_reset

    def reset(self, ctx: Optional[TickContext] = None) -> None:
        if self._on_reset is not None and ctx is not None:
            self._on_reset(ctx)

    def _tick(self, ctx: TickContext) -> Status:
        result = self._behavior(ctx)
        if isinstance(result, Status):
            return result
        if result is None or result is True:
            return Status.SUCCESS
        if result is False:
            return Status.FAILURE
        raise TypeError(f"动作 {self.name} 返回值非法: {result!r}")


class DecisionProvider:
    """快决策接口（Jev 式 Choice/Noul/Score 的本地确定性实现）。

    真实项目可替换为 Jev / Spring AI DecisionModel 的异步实现，
    但必须通过 supports() 声明支持的工具，并在热路径设置超时与规则回退。
    """

    noul_tools = frozenset({"should_flee"})
    choice_tools = frozenset({"pick_attack_plan"})
    score_tools = frozenset({"score_target"})

    def supports(self, kind: str, tool: str) -> bool:
        if kind == "noul":
            return tool in self.noul_tools
        if kind == "choice":
            return tool in self.choice_tools
        if kind == "score":
            return tool in self.score_tools
        return False

    def noul(self, ctx: TickContext, tool: str, args: Dict[str, Any]) -> bool:
        if tool == "should_flee":
            threshold = _finite(args.get("flee_threshold", 30))
            hp = _finite(ctx.blackboard.get("hp", 0))
            if threshold is None or hp is None:
                return False
            return (not bool(ctx.blackboard.get("retreating", False))) and hp <= threshold
        raise DecisionError(f"未注册的 noul 决策工具: {tool}")

    def choice(
        self,
        ctx: TickContext,
        tool: str,
        options: List[str],
        args: Dict[str, Any],
    ) -> Optional[str]:
        if tool == "pick_attack_plan":
            if ctx.blackboard.get("has_type_advantage") and "type_advantage_attack" in options:
                return "type_advantage_attack"
            hp = _finite(ctx.blackboard.get("hp", 100))
            if hp is not None and hp < 50 and "quick_attack" in options:
                return "quick_attack"
            if "normal_attack" in options:
                return "normal_attack"
            return options[0] if options else None
        raise DecisionError(f"未注册的 choice 决策工具: {tool}")

    def score(
        self,
        ctx: TickContext,
        tool: str,
        options: List[str],
        args: Dict[str, Any],
    ) -> Dict[str, float]:
        if tool == "score_target":
            weights = ctx.blackboard.get("threat_weights")
            if not isinstance(weights, dict):
                weights = {"wild_zubat": 0.55, "rival_trainer": 0.9, "gym_leader": 0.75}
            return {opt: float(weights.get(opt, 0.4)) for opt in options}
        raise DecisionError(f"未注册的 score 决策工具: {tool}")


class Noul(Node):
    """Jev 式 Noul（是/否）快决策节点：yes -> Success，no -> Failure。"""

    kind = "noul"

    def __init__(
        self,
        name: str,
        tool: str,
        provider: DecisionProvider,
        args: Optional[Dict[str, Any]] = None,
        store_as: Optional[str] = None,
    ) -> None:
        super().__init__(name)
        self.tool = tool
        self.provider = provider
        self.args = dict(args or {})
        self.store_as = store_as

    def _tick(self, ctx: TickContext) -> Status:
        value = bool(self.provider.noul(ctx, self.tool, self.args))
        if self.store_as:
            ctx.blackboard.set(self.store_as, value)
        return Status.SUCCESS if value else Status.FAILURE


class Choice(Node):
    """Jev 式 Choice（多选一）快决策节点：选中项写入黑板 store_as。"""

    kind = "choice"

    def __init__(
        self,
        name: str,
        tool: str,
        provider: DecisionProvider,
        options: List[str],
        args: Optional[Dict[str, Any]] = None,
        store_as: str = "decision_result",
    ) -> None:
        super().__init__(name)
        self.tool = tool
        self.provider = provider
        self.options = list(options)
        self.args = dict(args or {})
        self.store_as = store_as

    def _tick(self, ctx: TickContext) -> Status:
        picked = self.provider.choice(ctx, self.tool, self.options, self.args)
        if not isinstance(picked, str) or picked not in self.options:
            return Status.FAILURE
        ctx.blackboard.set(self.store_as, picked)
        return Status.SUCCESS


class Score(Node):
    """Jev 式 Score（评分）快决策节点：取最高分选项，低于阈值则 Failure。

    运行时检查 provider 返回的分数表：必须是 dict、覆盖全部 options、
    每个分数都是 0..1 之间的有限数，否则抛 DecisionError（由 tick 捕获并回滚）。
    threshold 在运行时夹紧到 [0, 1]。
    """

    kind = "score"

    def __init__(
        self,
        name: str,
        tool: str,
        provider: DecisionProvider,
        options: List[str],
        args: Optional[Dict[str, Any]] = None,
        store_as: str = "decision_result",
        threshold: float = 0.0,
    ) -> None:
        super().__init__(name)
        self.tool = tool
        self.provider = provider
        self.options = list(options)
        self.args = dict(args or {})
        self.store_as = store_as
        raw_threshold = _finite(threshold)
        self.threshold = 0.0 if raw_threshold is None else min(1.0, max(0.0, raw_threshold))

    def _tick(self, ctx: TickContext) -> Status:
        scores = self.provider.score(ctx, self.tool, self.options, self.args)
        if not isinstance(scores, dict):
            raise DecisionError(f"score 工具 {self.tool} 必须返回选项到分数的映射")
        validated: Dict[str, float] = {}
        for option in self.options:
            if option not in scores:
                raise DecisionError(f"score 工具 {self.tool} 缺少选项 {option!r} 的分数")
            raw = scores[option]
            if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                raise DecisionError(f"score 工具 {self.tool} 对 {option!r} 返回非数值 {raw!r}")
            try:
                value = float(raw)
            except OverflowError as exc:
                raise DecisionError(f"score 工具 {self.tool} 对 {option!r} 返回溢出数值") from exc
            if not math.isfinite(value) or not (0.0 <= value <= 1.0):
                raise DecisionError(
                    f"score 工具 {self.tool} 对 {option!r} 返回非法分数 {raw!r}（要求 0..1 有限数）"
                )
            validated[option] = value
        best = max(self.options, key=lambda option: validated[option])
        if validated[best] < self.threshold:
            return Status.FAILURE
        ctx.blackboard.set(self.store_as, best)
        ctx.blackboard.set(f"{self.store_as}_scores", dict(validated))
        return Status.SUCCESS


class ToolRegistry:
    """把工具目录里的名字绑定到可执行函数；未注册的工具在构建期就报错。"""

    def __init__(self, decision_provider: Optional[DecisionProvider] = None) -> None:
        self.conditions: Dict[str, Callable[[TickContext, Dict[str, Any]], bool]] = {}
        self.actions: Dict[str, Callable[[TickContext, Dict[str, Any]], Any]] = {}
        self.action_resets: Dict[str, Callable[[TickContext], Any]] = {}
        self.decision_provider = decision_provider or DecisionProvider()
        self._register_builtins()

    def _register_builtins(self) -> None:
        self.conditions["is_low_health"] = self._is_low_health
        self.conditions["find_player"] = lambda ctx, args: bool(ctx.blackboard.get("target"))
        self.actions["heal_self"] = self._heal_self
        self.actions["retreat"] = self._retreat
        self.actions["select_target"] = self._select_target
        self.actions["attack_player"] = self._attack_player
        self.action_resets["attack_player"] = lambda ctx: ctx.blackboard.delete("_attack_pending")

    def _is_low_health(self, ctx: TickContext, args: Dict[str, Any]) -> bool:
        threshold = _finite(args.get("threshold", 30))
        hp = _finite(ctx.blackboard.get("hp", 0))
        if threshold is None or hp is None:
            return False
        return hp <= threshold

    def _heal_self(self, ctx: TickContext, args: Dict[str, Any]) -> Status:
        amount = _finite(args.get("amount"))
        hp = _finite(ctx.blackboard.get("hp", 0))
        max_hp = _finite(ctx.blackboard.get("max_hp", 100))
        if amount is None or hp is None or max_hp is None:
            return Status.FAILURE
        ctx.blackboard.set("hp", min(max_hp, hp + amount))
        ctx.blackboard.set("retreating", False)
        return Status.SUCCESS

    def _retreat(self, ctx: TickContext, args: Dict[str, Any]) -> Status:
        ctx.blackboard.set("retreating", True)
        ctx.blackboard.set("target", None)
        ctx.blackboard.delete("_attack_pending")
        return Status.SUCCESS

    def _select_target(self, ctx: TickContext, args: Dict[str, Any]) -> Status:
        bb = ctx.blackboard
        source_key = args.get("source_key", "target_priority")
        if not isinstance(source_key, str) or not source_key:
            return Status.FAILURE
        new_target = bb.get(source_key)
        if not isinstance(new_target, str) or not new_target:
            return Status.FAILURE
        current = bb.get("target")
        if current == new_target:
            if _finite(bb.get("target_hp")) is None:
                default_hp = _finite(bb.get("target_hp_default"))
                bb.set("target_hp", default_hp if default_hp is not None else DEFAULT_TARGET_HP)
            return Status.SUCCESS
        memory = bb.get("_target_hp_memory")
        memory = dict(memory) if isinstance(memory, dict) else {}
        if isinstance(current, str) and current:
            current_hp = _finite(bb.get("target_hp"))
            if current_hp is not None:
                memory[current] = current_hp
        bb.set("_target_hp_memory", memory)
        default_hp = _finite(bb.get("target_hp_default"))
        if default_hp is None:
            default_hp = DEFAULT_TARGET_HP
        bb.set("target", new_target)
        saved = _finite(memory.get(new_target))
        bb.set("target_hp", saved if saved is not None else default_hp)
        bb.delete("_attack_pending")
        return Status.SUCCESS

    def _attack_player(self, ctx: TickContext, args: Dict[str, Any]) -> Status:
        bb = ctx.blackboard
        target = bb.get("target")
        if not target:
            bb.delete("_attack_pending")
            return Status.FAILURE
        windup_raw = args.get("windup_ticks", 1)
        windup = int(windup_raw) if isinstance(windup_raw, int) and not isinstance(windup_raw, bool) else 1
        pending_raw = bb.get("_attack_pending", 0)
        pending = pending_raw if isinstance(pending_raw, int) and not isinstance(pending_raw, bool) else 0
        if pending < windup:
            bb.set("_attack_pending", pending + 1)
            return Status.RUNNING
        damage = _finite(args.get("damage"))
        target_hp = _finite(bb.get("target_hp"))
        if damage is None or target_hp is None:
            bb.delete("_attack_pending")
            return Status.FAILURE
        plan = bb.get("attack_plan")
        plan_name = plan if isinstance(plan, str) else "normal_attack"
        multiplier = ATTACK_PLAN_MULTIPLIER.get(plan_name, 1.0)
        dealt = round(damage * multiplier, 4)
        remaining = round(target_hp - dealt, 4)
        bb.delete("_attack_pending")
        bb.set("target_hp", max(0.0, remaining))
        bb.set("last_hit", {"tick": ctx.tick, "target": target, "damage": dealt, "plan": plan_name})
        if remaining <= 0:
            bb.set("target", None)
        return Status.SUCCESS


def _build_node(
    spec: Any,
    registry: ToolRegistry,
    depth: int,
    counter: List[int],
    max_depth: int,
    max_nodes: int,
) -> Node:
    if not isinstance(spec, dict):
        raise BuildError("树节点必须是 JSON 对象")
    counter[0] += 1
    if counter[0] > max_nodes:
        raise BuildError(f"节点数超过上限 {max_nodes}")
    if depth > max_depth:
        raise BuildError(f"节点深度 {depth} 超过上限 {max_depth}")
    node_type = spec.get("type")
    if not isinstance(node_type, str) or node_type not in vb.ALLOWED_NODE_TYPES:
        raise BuildError(f"未知节点类型: {node_type!r}")
    name = spec.get("name")

    if node_type in ("sequence", "selector"):
        children = spec.get("children")
        if not isinstance(children, list) or not children:
            raise BuildError(f"{node_type} 需要非空 children 列表")
        if len(children) > 16:
            raise BuildError(f"{node_type} 子节点数超过上限 16")
        cls = Sequence if node_type == "sequence" else Selector
        built = [
            _build_node(child, registry, depth + 1, counter, max_depth, max_nodes)
            for child in children
        ]
        return cls(built, name=name)

    if node_type in ("inverter", "repeat_forever"):
        child = spec.get("child")
        if not isinstance(child, dict):
            raise BuildError(f"{node_type} 需要 child 对象")
        inner = _build_node(child, registry, depth + 1, counter, max_depth, max_nodes)
        cls = Inverter if node_type == "inverter" else RepeatForever
        return cls(inner, name=name)

    if node_type == "condition":
        tool = spec.get("tool")
        fn = registry.conditions.get(tool)
        if fn is None:
            raise BuildError(f"运行时未注册的 condition 工具: {tool}")
        args = dict(spec.get("args") or {})
        return Condition(name or tool, lambda ctx, fn=fn, args=args: fn(ctx, args))

    if node_type == "action":
        tool = spec.get("tool")
        fn = registry.actions.get(tool)
        if fn is None:
            raise BuildError(f"运行时未注册的 action 工具: {tool}")
        args = dict(spec.get("args") or {})
        on_reset = registry.action_resets.get(tool)
        return Action(name or tool, lambda ctx, fn=fn, args=args: fn(ctx, args), on_reset=on_reset)

    if node_type in ("noul", "choice", "score"):
        tool = spec.get("tool")
        provider = registry.decision_provider
        if not isinstance(tool, str) or not provider.supports(node_type, tool):
            raise BuildError(f"运行时 DecisionProvider 不支持 {node_type} 工具: {tool}")
        args = spec.get("args")
        if node_type == "noul":
            return Noul(
                name or tool,
                tool,
                provider,
                args=args,
                store_as=spec.get("store_as"),
            )
        store_as = spec.get("store_as")
        if not isinstance(store_as, str) or not store_as:
            raise BuildError(f"{node_type} 缺少 store_as")
        options = list(spec.get("options") or [])
        if node_type == "choice":
            return Choice(name or tool, tool, provider, options=options, args=args, store_as=store_as)
        return Score(
            name or tool,
            tool,
            provider,
            options=options,
            args=args,
            store_as=store_as,
            threshold=float(spec.get("threshold", 0.0)),
        )

    raise BuildError(f"未知节点类型: {node_type!r}")


def build_tree(
    spec: Dict[str, Any],
    registry: Optional[ToolRegistry] = None,
    max_depth: int = MAX_DEPTH_DEFAULT,
    max_nodes: int = MAX_NODES_DEFAULT,
) -> Node:
    """把单个节点 JSON 递归构建为 Node 对象（含深度/节点数/工具与 provider 预检）。"""
    return _build_node(
        spec,
        registry or ToolRegistry(),
        depth=1,
        counter=[0],
        max_depth=max_depth,
        max_nodes=max_nodes,
    )


def _coerce_catalog(catalog: Any) -> vb.Catalog:
    if isinstance(catalog, vb.Catalog):
        return catalog
    if isinstance(catalog, dict):
        return vb.Catalog(catalog)
    if catalog is not None:
        return vb.load_catalog(catalog)
    return vb.load_catalog(DEFAULT_CATALOG)


class BehaviorTreeRuntime:
    """带校验、黑板、轨迹日志、热插拔与自动回退的行为树运行时。"""

    def __init__(
        self,
        tree_doc: Dict[str, Any],
        registry: Optional[ToolRegistry] = None,
        initial_state: Optional[Dict[str, Any]] = None,
        catalog: Any = None,
        max_nodes: int = MAX_NODES_DEFAULT,
        max_depth: int = MAX_DEPTH_DEFAULT,
        max_history: int = MAX_HISTORY_DEFAULT,
    ) -> None:
        if not isinstance(tree_doc, dict) or not isinstance(tree_doc.get("root"), dict):
            raise BuildError("行为树文档必须包含 root 节点对象")
        self.catalog = _coerce_catalog(catalog)
        self.max_nodes = max_nodes
        self.max_depth = max_depth
        report = vb.validate_tree(
            tree_doc, self.catalog, max_nodes=max_nodes, max_depth=max_depth
        )
        if not report.ok:
            raise BuildError("行为树校验失败: " + "; ".join(report.errors[:6]))
        state = dict(tree_doc.get("initial_state") or {})
        if initial_state is not None:
            if not isinstance(initial_state, dict):
                raise BuildError("initial_state 覆盖必须是 JSON 对象")
            state.update(initial_state)
        state_errors = vb.validate_initial_state(state)
        if state_errors:
            raise BuildError("initial_state 校验失败: " + "; ".join(state_errors[:6]))
        if not isinstance(max_history, int) or isinstance(max_history, bool) or max_history < 1:
            raise BuildError("max_history 必须是正整数")
        self.max_history = max_history
        self.tree_doc = copy.deepcopy(tree_doc)
        self.last_known_good = copy.deepcopy(tree_doc)
        self.blackboard = Blackboard(state)
        self.registry = registry or ToolRegistry()
        self.root = build_tree(
            self.tree_doc["root"],
            self.registry,
            max_depth=max_depth,
            max_nodes=max_nodes,
        )
        self.tick_count = 0
        self.failures = 0
        self.history: List[List[TraceEntry]] = []
        self.events: List[Dict[str, Any]] = []

    def _restore(self, doc: Dict[str, Any]) -> None:
        new_root = build_tree(
            doc["root"],
            self.registry,
            max_depth=self.max_depth,
            max_nodes=self.max_nodes,
        )
        self.root = new_root
        self.tree_doc = copy.deepcopy(doc)

    def _record_history(self, trace: List[TraceEntry]) -> None:
        self.history.append(trace)
        overflow = len(self.history) - self.max_history
        if overflow > 0:
            del self.history[:overflow]

    def tick(self) -> Status:
        """一次 tick 脉冲；节点抛异常时记录事件、恢复 last_known_good 与 tick 前黑板快照并返回 Failure。"""
        self.tick_count += 1
        backup_state = self.blackboard.export_state()
        ctx = TickContext(tick=self.tick_count, blackboard=self.blackboard)
        try:
            status = self.root.tick(ctx)
        except Exception as exc:  # noqa: BLE001 - 运行时必须兜住任意节点异常
            self._record_history(ctx.trace)
            self.failures += 1
            event: Dict[str, Any] = {
                "tick": self.tick_count,
                "event": "tick_exception",
                "error": f"{type(exc).__name__}: {exc}",
                "rolled_back": False,
                "blackboard_restored": False,
            }
            if self.last_known_good is not None:
                try:
                    self._restore(self.last_known_good)
                    self.blackboard.restore_state(backup_state)
                    event["rolled_back"] = True
                    event["blackboard_restored"] = True
                    event["restored_tree_id"] = self.tree_doc.get("id", "")
                except Exception as rollback_exc:  # noqa: BLE001
                    event["rollback_error"] = f"{type(rollback_exc).__name__}: {rollback_exc}"
            self.events.append(event)
            return Status.FAILURE
        self._record_history(ctx.trace)
        return status

    def run(self, ticks: int) -> List[Status]:
        return [self.tick() for _ in range(ticks)]

    def hot_swap(
        self,
        new_root_spec: Dict[str, Any],
        catalog: Any = None,
        max_nodes: Optional[int] = None,
        max_depth: Optional[int] = None,
    ) -> None:
        """校验候选根节点并构建全部节点成功后才原子替换 root。

        失败抛 BuildError，旧 root、旧 tree_doc 与 last_known_good 均保持不变。
        成功后：上一棵树保存为 last_known_good，并清理全部下划线前缀瞬态黑板键。
        """
        if not isinstance(new_root_spec, dict):
            raise BuildError("候选根节点必须是 JSON 对象")
        use_catalog = self.catalog if catalog is None else _coerce_catalog(catalog)
        limits_nodes = self.max_nodes if max_nodes is None else max_nodes
        limits_depth = self.max_depth if max_depth is None else max_depth
        wrapper = {
            "schemaVersion": "1.0",
            "id": self.tree_doc.get("id", "hot_swap_tree"),
            "root": new_root_spec,
        }
        report = vb.validate_tree(
            wrapper, use_catalog, max_nodes=limits_nodes, max_depth=limits_depth
        )
        if not report.ok:
            raise BuildError("候选树校验失败: " + "; ".join(report.errors[:6]))
        new_root = build_tree(
            new_root_spec, self.registry, max_depth=limits_depth, max_nodes=limits_nodes
        )
        previous_doc = copy.deepcopy(self.tree_doc)
        self.last_known_good = previous_doc
        removed = self.blackboard.clear_transient()
        self.root = new_root
        self.tree_doc = {**self.tree_doc, "root": copy.deepcopy(new_root_spec)}
        self.events.append(
            {
                "tick": self.tick_count,
                "event": "hot_swap",
                "removed_transient_keys": removed,
            }
        )

    def rollback(self) -> None:
        """无参回退：恢复 last_known_good 快照并清理瞬态键。"""
        if self.last_known_good is None:
            raise BuildError("没有可回退的 last_known_good 快照")
        self._restore(self.last_known_good)
        removed = self.blackboard.clear_transient()
        self.events.append(
            {
                "tick": self.tick_count,
                "event": "rollback",
                "tree_id": self.tree_doc.get("id", ""),
                "removed_transient_keys": removed,
            }
        )

    def rollback_to(self, tree_doc: Dict[str, Any]) -> None:
        """校验并构建指定文档成功后才恢复执行层；失败抛 BuildError 且当前状态不变。"""
        if not isinstance(tree_doc, dict) or not isinstance(tree_doc.get("root"), dict):
            raise BuildError("回退文档必须包含 root 节点对象")
        report = vb.validate_tree(
            tree_doc, self.catalog, max_nodes=self.max_nodes, max_depth=self.max_depth
        )
        if not report.ok:
            raise BuildError("回退文档校验失败: " + "; ".join(report.errors[:6]))
        new_root = build_tree(
            tree_doc["root"], self.registry, max_depth=self.max_depth, max_nodes=self.max_nodes
        )
        self.root = new_root
        self.tree_doc = copy.deepcopy(tree_doc)
        self.blackboard.clear_transient()
        self.events.append(
            {"tick": self.tick_count, "event": "rollback_to", "tree_id": tree_doc.get("id", "")}
        )

    def format_trace(self, tick_index: int) -> str:
        entries = self.history[tick_index]
        lines = []
        for entry in entries:
            indent = "  " * max(0, entry.depth - 1)
            lines.append(f"{indent}- {entry.node} [{entry.node_type}] -> {entry.status}")
        return "\n".join(lines)


def _load_doc(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "root" not in data:
        raise BuildError(f"{path} 不是合法的行为树文档")
    return data


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="行为树运行时：校验后按 tick 脉冲驱动 JSON 行为树")
    parser.add_argument("--tree", default=str(DEFAULT_TREE), help="行为树 JSON 路径")
    parser.add_argument("--ticks", type=int, default=8, help="运行 tick 数量")
    parser.add_argument("--catalog", default=None, help="工具目录 JSON 路径（默认 templates/tool_catalog.json）")
    args = parser.parse_args(argv)

    try:
        tree_doc = _load_doc(Path(args.tree))
        catalog = vb.load_catalog(args.catalog) if args.catalog else None
        runtime = BehaviorTreeRuntime(tree_doc, catalog=catalog)
    except (OSError, json.JSONDecodeError, ValueError, BuildError) as exc:
        print(f"FAIL: {exc}")
        return 1

    print(f"tree={tree_doc.get('id', '(no id)')} ticks={args.ticks}")
    for _ in range(args.ticks):
        status = runtime.tick()
        snapshot = runtime.blackboard.snapshot()
        brief = " ".join(
            f"{k}={snapshot[k]}"
            for k in ("hp", "target", "target_hp", "attack_plan", "retreating", "last_hit")
            if k in snapshot
        )
        print(f"[tick {runtime.tick_count}] root={status.value} {brief}")
        print(runtime.format_trace(runtime.tick_count - 1))
    print(
        "final blackboard:",
        json.dumps(runtime.blackboard.snapshot(), ensure_ascii=False, sort_keys=True),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
