#!/usr/bin/env python3
"""离线行为树编译器（skill: game-ai-behavior-tree-llm，延伸设计）。

流程：
  catalog + 自然语言意图 -> 离线规则/模板生成候选树 JSON
  -> validate_bt 校验
  -> 失败则自动修复 1 次（删非法字段/夹紧范围/补默认/清理 initial_state）
  -> 再 validate_bt
  -> 输出 tree + audit JSON

也可以对已有候选 JSON（如 LLM 原始输出）做同样的一次修复 + 再校验。

用法：
  python scripts/compile_tree.py --intent "血量低于30先治疗，遇到目标优先克制招式攻击"
  python scripts/compile_tree.py --candidate raw_tree.json --tree-out fixed.json --audit-out audit.json
  python scripts/compile_tree.py --help
退出码：最终树通过校验为 0，否则为 1。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import validate_bt as vb  # noqa: E402

DEFAULT_CATALOG = HERE.parent / "templates" / "tool_catalog.json"


def _to_finite(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except (ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            return None
        return number if math.isfinite(number) else None
    return None


def _parse_bool(value: Any) -> Optional[bool]:
    """显式解析布尔修正值：bool 原样；字符串只接受 true/false/1/0；数值 1/0。"""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "1"):
            return True
        if text in ("false", "0"):
            return False
        return None
    if isinstance(value, (int, float)):
        if value == 1:
            return True
        if value == 0:
            return False
    return None


def _synthesize_arg(spec: Dict[str, Any]) -> Any:
    if "default" in spec:
        return spec["default"]
    arg_type = spec["type"]
    if arg_type in ("number", "integer"):
        if "min" in spec:
            raw = spec["min"]
        elif "max" in spec:
            raw = spec["max"]
        else:
            raw = 0
        if arg_type == "integer":
            return int(math.ceil(float(raw)))
        return float(raw)
    if arg_type == "string":
        return ""
    if arg_type == "boolean":
        return False
    return None


def _normalize_arg(value: Any, spec: Dict[str, Any]) -> Tuple[Any, bool]:
    """把单个参数值修正为符合目录声明的合法值；返回 (新值, 是否发生修改)。"""
    arg_type = spec["type"]
    fallback = _synthesize_arg(spec)
    if arg_type in ("number", "integer"):
        number = _to_finite(value)
        if number is None:
            return fallback, True
        lo_f = _to_finite(spec.get("min")) if "min" in spec else None
        hi_f = _to_finite(spec.get("max")) if "max" in spec else None
        changed = False
        if lo_f is not None and number < lo_f:
            number = lo_f
            changed = True
        if hi_f is not None and number > hi_f:
            number = hi_f
            changed = True
        if arg_type == "integer":
            if isinstance(value, int) and not isinstance(value, bool) and not changed:
                return value, False
            iv = int(round(number))
            if lo_f is not None and iv < lo_f:
                iv = int(math.ceil(lo_f))
            if hi_f is not None and iv > hi_f:
                iv = int(math.floor(hi_f))
            return iv, changed or iv != value
        return float(number), changed or isinstance(value, str)
    if arg_type == "string":
        if isinstance(value, str):
            return value, False
        return (fallback if isinstance(fallback, str) else ""), True
    if arg_type == "boolean":
        if isinstance(value, bool):
            return value, False
        parsed = _parse_bool(value)
        if parsed is not None:
            return parsed, True
        return bool(fallback), True
    return fallback, True


def _has(catalog: vb.Catalog, name: str, kind: str) -> bool:
    spec = catalog.tools.get(name)
    return spec is not None and spec["kind"] == kind


def _make_leaf(
    catalog: vb.Catalog,
    node_type: str,
    tool: str,
    name: str,
    args: Optional[Dict[str, Any]] = None,
    options: Optional[List[str]] = None,
    store_as: Optional[str] = None,
    threshold: Optional[float] = None,
) -> Dict[str, Any]:
    node: Dict[str, Any] = {"type": node_type, "name": name, "tool": tool}
    declared = catalog.tools[tool]["args"]
    final_args: Dict[str, Any] = {}
    for key, value in (args or {}).items():
        if key in declared:
            final_args[key], _ = _normalize_arg(value, declared[key])
    for key, spec in declared.items():
        if spec.get("required") and key not in final_args:
            final_args[key] = _synthesize_arg(spec)
    if final_args:
        node["args"] = final_args
    if options is not None:
        node["options"] = options
    if store_as is not None:
        node["store_as"] = store_as
    if threshold is not None:
        node["threshold"] = threshold
    return node


def _fallback_root(catalog: vb.Catalog) -> Dict[str, Any]:
    actions = sorted(name for name, spec in catalog.tools.items() if spec["kind"] == "action")
    for name in actions:
        spec = catalog.tools[name]
        if not any(arg.get("required") for arg in spec["args"].values()):
            leaf = _make_leaf(catalog, "action", name, "FallbackAction")
            return {"type": "repeat_forever", "name": "FallbackLoop", "child": leaf}
    if actions:
        leaf = _make_leaf(catalog, "action", actions[0], "FallbackAction")
        return {"type": "repeat_forever", "name": "FallbackLoop", "child": leaf}
    for kind in ("noul", "choice", "score", "condition"):
        names = sorted(name for name, spec in catalog.tools.items() if spec["kind"] == kind)
        if names:
            name = names[0]
            extra: Dict[str, Any] = {}
            if kind in ("choice", "score"):
                extra = {"options": ["option_a", "option_b"], "store_as": "decision_result"}
            leaf = _make_leaf(catalog, kind, name, "FallbackLeaf", **extra)
            return {"type": "repeat_forever", "name": "FallbackLoop", "child": leaf}
    raise ValueError("工具目录为空，无法生成安全回退树")


def make_fallback_doc(catalog: vb.Catalog, seed: str = "fallback") -> Dict[str, Any]:
    suffix = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:6]
    return {
        "schemaVersion": "1.0",
        "id": f"fallback_{suffix}",
        "name": "FallbackTree",
        "description": "安全回退树：当候选无法修复时使用的保守循环。",
        "created_by": "rule_compiler",
        "root": _fallback_root(catalog),
    }


def build_template(intent: str, catalog: vb.Catalog) -> Dict[str, Any]:
    """离线规则/模板编译器：自然语言关键词 + 工具目录 -> 候选行为树文档。"""
    text = intent.lower()

    def number_after(patterns: List[str], default: int, lo: int, hi: int) -> int:
        for pattern in patterns:
            match = re.search(pattern + r"\s*(\d+)", intent, re.I)
            if match:
                try:
                    return max(lo, min(hi, int(match.group(1))))
                except ValueError:
                    continue
        return default

    low_threshold = number_after([r"血量低于", r"血量小于", r"hp\s*<", r"hp\s*低于", r"hp\s*小于"], 30, 0, 100)
    damage = number_after([r"伤害", r"damage"], 12, 1, 999)
    heal_amount = number_after([r"治疗量", r"回复", r"heal"], 40, 1, 999)
    want_flee = not any(key in text for key in ("不撤退", "不要撤退", "不逃", "never flee", "no flee"))
    no_attack = any(
        key in text
        for key in (
            "不要攻击",
            "别攻击",
            "禁止攻击",
            "不攻击",
            "避免攻击",
            "不要主动攻击",
            "do not attack",
            "don't attack",
            "no attack",
        )
    )
    patrol_only = ("巡逻" in intent or "patrol" in text) and (
        no_attack
        or not any(key in text for key in ("攻击", "战斗", "挑战", "克制", "对战", "attack", "fight"))
    )

    branches: List[Dict[str, Any]] = []

    if (
        not patrol_only
        and _has(catalog, "is_low_health", "condition")
        and _has(catalog, "heal_self", "action")
    ):
        heal = _make_leaf(catalog, "action", "heal_self", "HealSelf", {"amount": heal_amount})
        flee_ok = (
            want_flee
            and _has(catalog, "should_flee", "noul")
            and _has(catalog, "retreat", "action")
        )
        if flee_ok:
            flee_branch = {
                "type": "sequence",
                "name": "FleeBranch",
                "children": [
                    _make_leaf(
                        catalog,
                        "noul",
                        "should_flee",
                        "ShouldFlee",
                        {"flee_threshold": low_threshold},
                        store_as="flee_decision",
                    ),
                    _make_leaf(catalog, "action", "retreat", "Retreat"),
                ],
            }
            flee_or_heal: Dict[str, Any] = {
                "type": "selector",
                "name": "FleeOrHeal",
                "children": [flee_branch, heal],
            }
        else:
            flee_or_heal = heal
        branches.append(
            {
                "type": "sequence",
                "name": "SurvivalPlan",
                "children": [
                    _make_leaf(
                        catalog,
                        "condition",
                        "is_low_health",
                        "CheckLowHealth",
                        {"threshold": low_threshold},
                    ),
                    flee_or_heal,
                ],
            }
        )

    combat_tools = [
        ("find_player", "condition"),
        ("score_target", "score"),
        ("select_target", "action"),
        ("pick_attack_plan", "choice"),
        ("attack_player", "action"),
    ]
    if not patrol_only and not no_attack and all(_has(catalog, name, kind) for name, kind in combat_tools):
        branches.append(
            {
                "type": "sequence",
                "name": "CombatPlan",
                "children": [
                    _make_leaf(catalog, "condition", "find_player", "FindPlayer"),
                    _make_leaf(
                        catalog,
                        "score",
                        "score_target",
                        "ChooseTarget",
                        options=["wild_zubat", "rival_trainer"],
                        store_as="target_priority",
                        threshold=0.5,
                    ),
                    _make_leaf(
                        catalog,
                        "action",
                        "select_target",
                        "SelectTarget",
                        {"source_key": "target_priority"},
                    ),
                    _make_leaf(
                        catalog,
                        "choice",
                        "pick_attack_plan",
                        "PickAttackPlan",
                        options=["normal_attack", "quick_attack", "type_advantage_attack"],
                        store_as="attack_plan",
                    ),
                    _make_leaf(
                        catalog,
                        "action",
                        "attack_player",
                        "AttackPlayer",
                        {"damage": damage, "windup_ticks": 1},
                    ),
                ],
            }
        )
    elif (
        patrol_only
        and not no_attack
        and _has(catalog, "find_player", "condition")
        and _has(catalog, "attack_player", "action")
    ):
        branches.append(
            {
                "type": "sequence",
                "name": "Engage",
                "children": [
                    _make_leaf(catalog, "condition", "find_player", "HasTarget"),
                    _make_leaf(
                        catalog,
                        "action",
                        "attack_player",
                        "Strike",
                        {"damage": damage, "windup_ticks": 0},
                    ),
                ],
            }
        )

    if not branches:
        root = _fallback_root(catalog)
    elif len(branches) == 1:
        root = {"type": "repeat_forever", "name": "RootLoop", "child": branches[0]}
    else:
        root = {
            "type": "repeat_forever",
            "name": "RootLoop",
            "child": {"type": "selector", "name": "Priorities", "children": branches},
        }

    suffix = hashlib.sha1(intent.encode("utf-8")).hexdigest()[:8]
    return {
        "schemaVersion": "1.0",
        "id": f"compiled_{suffix}",
        "name": "CompiledTree",
        "description": ("由离线规则编译器根据意图生成：" + intent)[: vb.TOP_DESC_MAX],
        "created_by": "rule_compiler",
        "initial_state": {
            "hp": 80,
            "max_hp": 100,
            "target": "wild_zubat",
            "target_hp": 50,
            "target_hp_default": 60,
            "has_type_advantage": True,
        },
        "root": root,
    }


def _fix_initial_state(state: Any, repairs: List[str]) -> Optional[Dict[str, Any]]:
    if not isinstance(state, dict):
        repairs.append("initial_state 不是对象，已移除")
        return None
    fixed: Dict[str, Any] = {}
    for key, value in state.items():
        if not vb.is_valid_state_key(key):
            repairs.append(f"删除非法 initial_state 键: {key!r}")
            continue
        if key in vb.CORE_STATE_RULES:
            if vb.core_state_ok(key, value):
                fixed[key] = value
                continue
            rule = vb.CORE_STATE_RULES[key]
            number = _to_finite(value)
            if (
                rule in ("nonneg_number", "positive_number")
                and number is not None
                and number >= 0
                and (rule != "positive_number" or number > 0)
            ):
                fixed[key] = number
                repairs.append(f"initial_state.{key} 由 {value!r} 规范为数值 {number}")
            elif rule == "string_or_null" and isinstance(value, str) and value.strip():
                fixed[key] = value[: vb.NODE_NAME_MAX]
                repairs.append(f"initial_state.{key} 已截断为合法目标名")
            elif rule == "boolean":
                parsed = _parse_bool(value)
                if parsed is not None:
                    fixed[key] = parsed
                    repairs.append(f"initial_state.{key} 由 {value!r} 规范为布尔 {parsed}")
                else:
                    default = vb.CORE_STATE_DEFAULTS[key]
                    fixed[key] = default
                    repairs.append(f"initial_state.{key} 非法({value!r})，重置为默认值 {default!r}")
            else:
                default = vb.CORE_STATE_DEFAULTS[key]
                fixed[key] = default
                repairs.append(f"initial_state.{key} 非法({value!r})，重置为默认值 {default!r}")
            continue
        if value is None or isinstance(value, bool):
            fixed[key] = value
        elif isinstance(value, str):
            if len(value) > vb.STATE_STRING_MAX:
                fixed[key] = value[: vb.STATE_STRING_MAX]
                repairs.append(f"initial_state.{key} 字符串超长已截断")
            else:
                fixed[key] = value
        elif vb.is_number(value):
            ok, number, _ = vb.finite_number(value)
            if ok:
                fixed[key] = number
            else:
                repairs.append(f"删除非法 initial_state 键: {key!r}（{value!r}）")
        else:
            repairs.append(f"删除非标量 initial_state 键: {key!r}")
    return fixed


def _fix_node(
    node: Any,
    depth: int,
    catalog: vb.Catalog,
    counter: List[int],
    repairs: List[str],
    max_nodes: int,
    max_depth: int,
) -> Optional[Dict[str, Any]]:
    if not isinstance(node, dict):
        repairs.append(f"深度 {depth}: 删除非对象节点")
        return None
    counter[0] += 1
    if depth > max_depth:
        repairs.append(f"深度 {depth} 超过上限 {max_depth}，删除过深节点")
        return None
    if counter[0] > max_nodes:
        repairs.append(f"节点数超过上限 {max_nodes}，删除多余节点")
        return None
    node_type = node.get("type")
    if not isinstance(node_type, str) or node_type not in vb.ALLOWED_NODE_TYPES:
        repairs.append(f"删除未知节点类型节点: {node_type!r}")
        return None
    fixed = copy.deepcopy(node)
    allowed = vb.NODE_ALLOWED_FIELDS[node_type]
    for key in sorted(set(fixed) - vb.ALL_NODE_FIELDS):
        del fixed[key]
        repairs.append(f"删除未知节点字段 {key!r}")
    for key in sorted((set(fixed) & vb.ALL_NODE_FIELDS) - allowed):
        del fixed[key]
        repairs.append(f"节点 {node_type} 删除不允许字段 {key!r}")

    if "name" in fixed:
        name = fixed["name"] if isinstance(fixed["name"], str) else str(fixed["name"])
        name = name.strip()[: vb.NODE_NAME_MAX]
        if not name:
            del fixed["name"]
            repairs.append("删除空白 name")
        elif name != fixed["name"]:
            fixed["name"] = name
            repairs.append("节点 name 已规范化")
    if "comment" in fixed:
        comment = fixed["comment"] if isinstance(fixed["comment"], str) else str(fixed["comment"])
        if len(comment) > vb.NODE_COMMENT_MAX:
            comment = comment[: vb.NODE_COMMENT_MAX]
            repairs.append("节点 comment 已截断")
        fixed["comment"] = comment

    if node_type in ("sequence", "selector"):
        children = fixed.get("children")
        if not isinstance(children, list):
            repairs.append(f"{node_type} children 非数组，已按空处理")
            children = []
        fixed_children: List[Dict[str, Any]] = []
        for child in children:
            fixed_child = _fix_node(child, depth + 1, catalog, counter, repairs, max_nodes, max_depth)
            if fixed_child is not None:
                fixed_children.append(fixed_child)
        if len(fixed_children) > 16:
            fixed_children = fixed_children[:16]
            repairs.append(f"{node_type} 子节点超过 16，已截断")
        if not fixed_children:
            repairs.append(f"{node_type} 子节点为空，删除该节点")
            return None
        fixed["children"] = fixed_children
        return fixed

    if node_type in ("inverter", "repeat_forever"):
        child = fixed.get("child")
        fixed_child = _fix_node(child, depth + 1, catalog, counter, repairs, max_nodes, max_depth)
        if fixed_child is None:
            repairs.append(f"{node_type} 缺少可修复的 child，删除该节点")
            return None
        fixed["child"] = fixed_child
        return fixed

    tool = fixed.get("tool")
    spec = catalog.tools.get(tool) if isinstance(tool, str) else None
    if spec is None or spec["kind"] != vb.TOOL_KIND_FOR_NODE[node_type]:
        repairs.append(f"删除非法工具节点: {node_type}/{tool!r}")
        return None
    args = fixed.get("args", {})
    if not isinstance(args, dict):
        args = {}
        repairs.append(f"工具 {tool} 的 args 非对象，已重置")
    declared = spec["args"]
    new_args: Dict[str, Any] = {}
    for key in sorted(set(args) - set(declared)):
        repairs.append(f"工具 {tool} 删除未声明参数 {key!r}")
    for arg_key, arg_spec in declared.items():
        if arg_key in args:
            fixed_value, changed = _normalize_arg(args[arg_key], arg_spec)
            if changed:
                repairs.append(
                    f"工具 {tool} 参数 {arg_key} 由 {args[arg_key]!r} 修正为 {fixed_value!r}"
                )
            new_args[arg_key] = fixed_value
        elif arg_spec.get("required"):
            value = _synthesize_arg(arg_spec)
            repairs.append(f"工具 {tool} 补齐必填参数 {arg_key} = {value!r}")
            new_args[arg_key] = value
    if new_args:
        fixed["args"] = new_args
    else:
        fixed.pop("args", None)

    if node_type == "noul" and "store_as" in fixed:
        store_as = fixed["store_as"]
        if (
            not isinstance(store_as, str)
            or not vb.STORE_AS_RE.fullmatch(store_as)
            or store_as in vb.RESERVED_STORE_KEYS
        ):
            del fixed["store_as"]
            repairs.append(f"noul 删除非法或保留的 store_as {store_as!r}")

    if node_type in ("choice", "score"):
        store_as = fixed.get("store_as")
        if (
            not isinstance(store_as, str)
            or not vb.STORE_AS_RE.fullmatch(store_as)
            or store_as in vb.RESERVED_STORE_KEYS
        ):
            candidate = "decision_result"
            while candidate in vb.RESERVED_STORE_KEYS:
                candidate = "best_" + candidate
            fixed["store_as"] = candidate
            repairs.append(
                f"{node_type} store_as {store_as!r} 非法或为保留键，改为 {candidate!r}"
            )
        options = fixed.get("options")
        if not isinstance(options, list):
            options = []
            repairs.append(f"{node_type} options 非数组，已重建")
        cleaned: List[str] = []
        for option in options:
            if isinstance(option, str):
                text = option.strip()[:48]
                if text and text not in cleaned:
                    cleaned.append(text)
        if len(cleaned) > 12:
            cleaned = cleaned[:12]
            repairs.append(f"{node_type} options 超过 12 个，已截断")
        filler_index = 1
        while len(cleaned) < 2:
            filler = f"option_{filler_index}"
            filler_index += 1
            if filler not in cleaned:
                cleaned.append(filler)
                repairs.append(f"{node_type} 补齐默认选项 {filler}")
        if cleaned != options:
            fixed["options"] = cleaned

    if node_type == "score" and "threshold" in fixed:
        threshold = fixed["threshold"]
        number = _to_finite(threshold)
        if number is None:
            fixed["threshold"] = 0.0
            repairs.append("score threshold 非有限数，重置为 0.0")
        else:
            clamped = min(1.0, max(0.0, number))
            if clamped != number:
                fixed["threshold"] = clamped
                repairs.append(f"score threshold {threshold!r} 夹紧为 {clamped}")
            elif isinstance(threshold, str) or not isinstance(threshold, float):
                fixed["threshold"] = float(number)
                repairs.append(f"score threshold {threshold!r} 规范为数值 {float(number)}")
    return fixed


def repair_tree(
    doc: Any,
    catalog: vb.Catalog,
    max_nodes: int = 64,
    max_depth: int = 8,
) -> Tuple[Dict[str, Any], List[str]]:
    """对候选行为树做一次确定性修复，返回 (修复后的文档, 修复说明列表)。"""
    repairs: List[str] = []
    if not isinstance(doc, dict):
        doc = {}
        repairs.append("顶层不是对象，重建为安全文档")
    doc = copy.deepcopy(doc)
    for key in sorted(set(doc) - vb.TOP_FIELDS):
        del doc[key]
        repairs.append(f"删除未知顶层字段 {key!r}")
    if doc.get("schemaVersion") != "1.0":
        doc["schemaVersion"] = "1.0"
        repairs.append("schemaVersion 修正为 1.0")
    tree_id = doc.get("id")
    if not isinstance(tree_id, str) or not vb.ID_RE.fullmatch(tree_id):
        digest = hashlib.sha1(
            json.dumps(doc.get("root"), sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()[:8]
        new_id = f"repaired_{digest}"
        doc["id"] = new_id
        repairs.append(f"id 非法或缺失({tree_id!r})，重新生成 {new_id}")
    if "name" in doc:
        name = doc["name"] if isinstance(doc["name"], str) else str(doc["name"])
        name = name.strip()[: vb.TOP_NAME_MAX] or "RepairedTree"
        if name != doc["name"]:
            doc["name"] = name
            repairs.append("顶层 name 已规范化")
    if "description" in doc:
        desc = doc["description"] if isinstance(doc["description"], str) else str(doc["description"])
        if len(desc) > vb.TOP_DESC_MAX:
            desc = desc[: vb.TOP_DESC_MAX]
            repairs.append("顶层 description 已截断")
        doc["description"] = desc
    if "comment" in doc:
        comment = doc["comment"] if isinstance(doc["comment"], str) else str(doc["comment"])
        if len(comment) > vb.TOP_COMMENT_MAX:
            comment = comment[: vb.TOP_COMMENT_MAX]
            repairs.append("顶层 comment 已截断")
        doc["comment"] = comment
    if "created_by" in doc and doc["created_by"] not in ("human", "llm", "rule_compiler", "demo"):
        doc["created_by"] = "llm"
        repairs.append("created_by 非法，修正为 llm")
    if "initial_state" in doc:
        fixed_state = _fix_initial_state(doc["initial_state"], repairs)
        if fixed_state is None:
            del doc["initial_state"]
        else:
            doc["initial_state"] = fixed_state

    counter = [0]
    fixed_root = _fix_node(
        doc.get("root"), 1, catalog, counter, repairs, max_nodes, max_depth
    )
    if fixed_root is None:
        fixed_root = _fallback_root(catalog)
        repairs.append("根节点缺失或不可修复，替换为安全回退树")
    doc["root"] = fixed_root
    return doc, repairs


def run_pipeline(
    candidate: Any,
    catalog: vb.Catalog,
    max_nodes: int = 64,
    max_depth: int = 8,
    source: str = "candidate",
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """validate -> 失败修复 1 次 -> 再 validate -> 仍失败则安全回退。"""
    audit: Dict[str, Any] = {
        "source": source,
        "first_pass_valid": False,
        "fallback_used": False,
        "final_valid": False,
        "attempts": [],
        "repairs": [],
    }
    report = vb.validate_tree(candidate, catalog, max_nodes=max_nodes, max_depth=max_depth)
    audit["attempts"].append({"stage": "initial_validate", "ok": report.ok, "errors": list(report.errors)})
    if report.ok:
        audit["first_pass_valid"] = True
        audit["final_valid"] = True
        return copy.deepcopy(candidate), audit

    repaired, repairs = repair_tree(candidate, catalog, max_nodes=max_nodes, max_depth=max_depth)
    audit["repairs"] = repairs
    report2 = vb.validate_tree(repaired, catalog, max_nodes=max_nodes, max_depth=max_depth)
    audit["attempts"].append({"stage": "repair_validate", "ok": report2.ok, "errors": list(report2.errors)})
    if report2.ok:
        audit["final_valid"] = True
        return repaired, audit

    fallback_doc = make_fallback_doc(catalog, seed=json.dumps(candidate, ensure_ascii=False, default=str))
    audit["fallback_used"] = True
    report3 = vb.validate_tree(fallback_doc, catalog, max_nodes=max_nodes, max_depth=max_depth)
    audit["attempts"].append({"stage": "fallback_validate", "ok": report3.ok, "errors": list(report3.errors)})
    audit["final_valid"] = report3.ok
    return fallback_doc, audit


def compile_intent(
    intent: str,
    catalog: vb.Catalog,
    max_nodes: int = 64,
    max_depth: int = 8,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    candidate = build_template(intent, catalog)
    doc, audit = run_pipeline(candidate, catalog, max_nodes=max_nodes, max_depth=max_depth, source="intent")
    audit["intent"] = intent
    audit["generator"] = "offline_rule_template"
    return doc, audit


def compile_candidate(
    candidate: Any,
    catalog: vb.Catalog,
    max_nodes: int = 64,
    max_depth: int = 8,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    return run_pipeline(candidate, catalog, max_nodes=max_nodes, max_depth=max_depth, source="candidate")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="离线行为树编译器：自然语言/候选 JSON -> validate -> 修复 1 次 -> validate -> tree + audit"
    )
    parser.add_argument("--intent", help="自然语言意图（与 --candidate 二选一）")
    parser.add_argument("--candidate", help="已有候选行为树 JSON 路径（与 --intent 二选一）")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="工具目录 JSON 路径")
    parser.add_argument("--tree-out", default="", help="把最终树写入该路径")
    parser.add_argument("--audit-out", default="", help="把审计 JSON 写入该路径")
    parser.add_argument("--max-nodes", type=int, default=64)
    parser.add_argument("--max-depth", type=int, default=8)
    args = parser.parse_args(argv)

    if bool(args.intent) == bool(args.candidate):
        parser.error("必须且只能提供 --intent 或 --candidate 之一")

    try:
        catalog = vb.load_catalog(args.catalog)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL 无法读取工具目录: {exc}", file=sys.stderr)
        return 1

    try:
        if args.intent:
            doc, audit = compile_intent(
                args.intent, catalog, max_nodes=args.max_nodes, max_depth=args.max_depth
            )
        else:
            candidate = json.loads(Path(args.candidate).read_text(encoding="utf-8"))
            doc, audit = compile_candidate(
                candidate, catalog, max_nodes=args.max_nodes, max_depth=args.max_depth
            )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"FAIL 无法编译候选: {exc}", file=sys.stderr)
        return 1

    if args.tree_out:
        Path(args.tree_out).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.audit_out:
        Path(args.audit_out).write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"tree": doc, "audit": audit}, ensure_ascii=False, indent=2))
    return 0 if audit["final_valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
