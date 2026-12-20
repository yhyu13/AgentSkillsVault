#!/usr/bin/env python3
"""校验 LLM 或规则编译器生成的行为树 JSON（skill: game-ai-behavior-tree-llm）。

校验规则：
  R1  顶层字段白名单与必填字段（schemaVersion=1.0, id, root）；文本字段长度限制
  R2  节点类型白名单（sequence/selector/inverter/repeat_forever/condition/action/noul/choice/score）
  R3  节点数上限（默认 64）与深度上限（默认 8）
  R4  Sequence/Selector 子节点数 1..16；装饰器恰好 1 个 child
  R5  叶子工具必须在工具目录白名单内且 kind 匹配
  R6  args 必须是对象，键必须在工具声明内，必填参数必须出现，类型匹配且为有限数
  R7  参数范围：目录声明的 min/max 强制检查；拒绝 NaN/Infinity/超大整数溢出
  R8  未知字段直接拒绝，避免 LLM 夹带解释性字段破坏运行时
  R9  choice/score 必须有 2..12 个互异非空 options 与合法 store_as；store_as 禁止保留核心键
  R10 score.threshold 必须是 0..1 有限数
  R11 initial_state 键匹配 [A-Za-z][A-Za-z0-9_]*（禁止下划线开头），核心键做语义类型检查
  R12 正则一律 fullmatch，防止末尾换行绕过
  R13 工具目录自检：description 必填、required 必须为布尔、default 类型与范围须匹配

用法：
  python scripts/validate_bt.py templates/example_tree.json
  python scripts/validate_bt.py my_tree.json --catalog templates/tool_catalog.json --json
退出码：0 通过，1 校验失败或输入错误。
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

HERE = Path(__file__).resolve().parent
DEFAULT_CATALOG = HERE.parent / "templates" / "tool_catalog.json"

ALLOWED_NODE_TYPES = (
    "sequence",
    "selector",
    "inverter",
    "repeat_forever",
    "condition",
    "action",
    "noul",
    "choice",
    "score",
)
TOOL_KIND_FOR_NODE = {
    "condition": "condition",
    "action": "action",
    "noul": "noul",
    "choice": "choice",
    "score": "score",
}
TOOL_KINDS = ("condition", "action", "noul", "choice", "score")
COMPOSITE_FIELDS = {"type", "name", "children", "comment"}
DECORATOR_FIELDS = {"type", "name", "child", "comment"}
LEAF_BASE_FIELDS = {"type", "name", "tool", "args", "comment"}
NODE_ALLOWED_FIELDS = {
    "sequence": COMPOSITE_FIELDS,
    "selector": COMPOSITE_FIELDS,
    "inverter": DECORATOR_FIELDS,
    "repeat_forever": DECORATOR_FIELDS,
    "condition": LEAF_BASE_FIELDS,
    "action": LEAF_BASE_FIELDS,
    "noul": LEAF_BASE_FIELDS | {"store_as"},
    "choice": LEAF_BASE_FIELDS | {"options", "store_as"},
    "score": LEAF_BASE_FIELDS | {"options", "store_as", "threshold"},
}
ALL_NODE_FIELDS = set().union(*NODE_ALLOWED_FIELDS.values())
TOP_FIELDS = {
    "schemaVersion",
    "id",
    "name",
    "description",
    "created_by",
    "comment",
    "initial_state",
    "root",
}
TOOL_FIELDS = {"name", "kind", "description", "args", "returns"}
ARG_SPEC_FIELDS = {"type", "required", "default", "min", "max"}

ID_RE = re.compile(r"[a-z][a-z0-9_\-]{2,47}")
STORE_AS_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")
TOOL_NAME_RE = re.compile(r"[a-z][a-z0-9_]{0,47}")
ARG_NAME_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")
STATE_KEY_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")

TOP_NAME_MAX = 80
TOP_DESC_MAX = 500
TOP_COMMENT_MAX = 500
NODE_NAME_MAX = 64
NODE_COMMENT_MAX = 300
STATE_STRING_MAX = 200

CORE_STATE_RULES = {
    "hp": "nonneg_number",
    "max_hp": "positive_number",
    "target_hp": "nonneg_number",
    "target_hp_default": "nonneg_number",
    "target": "string_or_null",
    "has_type_advantage": "boolean",
    "retreating": "boolean",
}
RESERVED_STORE_KEYS = frozenset(CORE_STATE_RULES) | {"last_hit"}
CORE_STATE_DEFAULTS = {
    "hp": 100,
    "max_hp": 100,
    "target_hp": 60,
    "target_hp_default": 60,
    "target": None,
    "has_type_advantage": False,
    "retreating": False,
}

TYPE_CHECKS = {
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
}


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def finite_number(value: Any):
    """返回 (ok, float_value, reason)。拒绝 bool、NaN、Infinity 与溢出整数。"""
    if not is_number(value):
        return False, None, "不是数值"
    if isinstance(value, int):
        try:
            as_float = float(value)
        except OverflowError:
            return False, None, "整数过大导致溢出"
        if not math.isfinite(as_float):
            return False, None, "不是有限数"
        return True, as_float, ""
    if not math.isfinite(value):
        return False, None, "不是有限数（拒绝 NaN/Infinity）"
    return True, float(value), ""


def matches_type(value: Any, type_name: str) -> bool:
    if type_name == "number":
        ok, _, _ = finite_number(value)
        return ok
    if type_name == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        ok, _, _ = finite_number(value)
        return ok
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "boolean":
        return isinstance(value, bool)
    return False


def is_valid_state_key(key: Any) -> bool:
    return isinstance(key, str) and bool(STATE_KEY_RE.fullmatch(key))


def core_state_ok(key: str, value: Any) -> bool:
    rule = CORE_STATE_RULES[key]
    if rule == "nonneg_number":
        ok, num, _ = finite_number(value)
        return ok and num >= 0
    if rule == "positive_number":
        ok, num, _ = finite_number(value)
        return ok and num > 0
    if rule == "string_or_null":
        return value is None or (isinstance(value, str) and 1 <= len(value) <= NODE_NAME_MAX)
    if rule == "boolean":
        return isinstance(value, bool)
    return False


@dataclass
class ValidationReport:
    tree_id: str = ""
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    node_count: int = 0
    depth_reached: int = 0
    max_depth: int = 8
    max_nodes: int = 64
    node_types: Dict[str, int] = field(default_factory=dict)
    tools_used: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "tree_id": self.tree_id,
            "errors": self.errors,
            "warnings": self.warnings,
            "stats": {
                "node_count": self.node_count,
                "max_nodes": self.max_nodes,
                "depth_reached": self.depth_reached,
                "max_depth": self.max_depth,
                "node_types": self.node_types,
                "tools_used": self.tools_used,
            },
        }


class Catalog:
    """工具目录白名单 + 自检。"""

    def __init__(self, data: Dict[str, Any]) -> None:
        if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
            raise ValueError("工具目录必须是包含 tools 数组的 JSON 对象")
        self.tools: Dict[str, Dict[str, Any]] = {}
        for index, tool in enumerate(data["tools"]):
            if not isinstance(tool, dict):
                raise ValueError(f"tools[{index}] 必须是对象")
            unknown = set(tool) - TOOL_FIELDS
            if unknown:
                raise ValueError(f"tools[{index}] 含未知字段: {sorted(unknown)}")
            name = tool.get("name")
            kind = tool.get("kind")
            description = tool.get("description")
            if not isinstance(name, str) or not TOOL_NAME_RE.fullmatch(name):
                raise ValueError(f"tools[{index}] name 非法: {name!r}")
            if kind not in TOOL_KINDS:
                raise ValueError(f"tools[{index}] kind 非法: {kind!r}")
            if not isinstance(description, str) or not description.strip():
                raise ValueError(f"工具 {name} 缺少非空 description")
            if name in self.tools:
                raise ValueError(f"工具重名: {name}")
            args = tool.get("args", {})
            if not isinstance(args, dict):
                raise ValueError(f"工具 {name} 的 args 必须是对象")
            for arg_name, spec in args.items():
                if not isinstance(arg_name, str) or not ARG_NAME_RE.fullmatch(arg_name):
                    raise ValueError(f"工具 {name} 的参数名非法: {arg_name!r}")
                if not isinstance(spec, dict):
                    raise ValueError(f"工具 {name} 参数 {arg_name} 声明必须是对象")
                unknown_spec = set(spec) - ARG_SPEC_FIELDS
                if unknown_spec:
                    raise ValueError(f"工具 {name} 参数 {arg_name} 含未知字段: {sorted(unknown_spec)}")
                arg_type = spec.get("type")
                if arg_type not in TYPE_CHECKS:
                    raise ValueError(f"工具 {name} 参数 {arg_name} 类型声明非法: {arg_type!r}")
                if "required" in spec and not isinstance(spec["required"], bool):
                    raise ValueError(f"工具 {name} 参数 {arg_name} 的 required 必须是布尔值")
                lo_f = hi_f = None
                if "min" in spec or "max" in spec:
                    if arg_type not in ("number", "integer"):
                        raise ValueError(f"工具 {name} 参数 {arg_name} 只有数值类型可以声明 min/max")
                if "min" in spec:
                    ok, lo_f, reason = finite_number(spec["min"])
                    if not ok:
                        raise ValueError(f"工具 {name} 参数 {arg_name} 的 min 非法: {reason}")
                if "max" in spec:
                    ok, hi_f, reason = finite_number(spec["max"])
                    if not ok:
                        raise ValueError(f"工具 {name} 参数 {arg_name} 的 max 非法: {reason}")
                if lo_f is not None and hi_f is not None and lo_f > hi_f:
                    raise ValueError(f"工具 {name} 参数 {arg_name} 的 min 大于 max")
                if "default" in spec:
                    default = spec["default"]
                    if not matches_type(default, arg_type):
                        raise ValueError(f"工具 {name} 参数 {arg_name} 的 default 不符合类型 {arg_type}")
                    ok, val, _ = finite_number(default)
                    if ok:
                        if lo_f is not None and val < lo_f:
                            raise ValueError(f"工具 {name} 参数 {arg_name} 的 default 小于 min")
                        if hi_f is not None and val > hi_f:
                            raise ValueError(f"工具 {name} 参数 {arg_name} 的 default 大于 max")
            normalized_args = {}
            for arg_name, spec in args.items():
                normalized_args[arg_name] = dict(spec)
            self.tools[name] = {
                "name": name,
                "kind": kind,
                "description": description,
                "args": normalized_args,
            }


def load_catalog(path: Any) -> Catalog:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Catalog(data)


def _check_store_as(report: ValidationReport, path: str, node_type: str, node: Dict[str, Any], required: bool) -> None:
    store_as = node.get("store_as")
    if store_as is None:
        if required:
            report.errors.append(f"{path}: {node_type} 缺少必填字段 'store_as'（小写蛇形，写入黑板）")
        return
    if not isinstance(store_as, str) or not STORE_AS_RE.fullmatch(store_as):
        report.errors.append(f"{path}: store_as 必须匹配 ^[a-z][a-z0-9_]{{0,31}}$（fullmatch，禁止下划线开头）")
        return
    if store_as in RESERVED_STORE_KEYS:
        report.errors.append(f"{path}: store_as {store_as!r} 是保留的核心黑板键，禁止决策节点覆盖")


def _check_arg_value(report: ValidationReport, path: str, arg_key: str, value: Any, spec: Dict[str, Any]) -> None:
    arg_type = spec["type"]
    if arg_type in ("number", "integer"):
        if not is_number(value):
            report.errors.append(f"{path}: 参数 {arg_key!r} 类型应为 {arg_type}")
            return
        if arg_type == "integer" and not isinstance(value, int):
            report.errors.append(f"{path}: 参数 {arg_key!r} 类型应为 integer")
            return
        ok, num, reason = finite_number(value)
        if not ok:
            report.errors.append(f"{path}: 参数 {arg_key!r} 数值非法（{reason}）")
            return
        if "min" in spec:
            _, lo, _ = finite_number(spec["min"])
            if num < lo:
                report.errors.append(f"{path}: 参数 {arg_key!r} = {value} 小于下限 {spec['min']}")
        if "max" in spec:
            _, hi, _ = finite_number(spec["max"])
            if num > hi:
                report.errors.append(f"{path}: 参数 {arg_key!r} = {value} 大于上限 {spec['max']}")
        return
    if not matches_type(value, arg_type):
        report.errors.append(f"{path}: 参数 {arg_key!r} 类型应为 {arg_type}")


def _walk(
    node: Any,
    path: str,
    depth: int,
    report: ValidationReport,
    catalog: Catalog,
    max_nodes: int,
    max_depth: int,
    max_children: int,
    max_options: int,
    tools_used: Set[str],
) -> None:
    report.node_count += 1
    if report.node_count > max_nodes:
        report.errors.append(f"{path}: 节点数超过上限 {max_nodes}")
        return
    if depth > max_depth:
        report.errors.append(f"{path}: 深度 {depth} 超过上限 {max_depth}")
        return
    report.depth_reached = max(report.depth_reached, depth)
    if not isinstance(node, dict):
        report.errors.append(f"{path}: 节点必须是 JSON 对象")
        return

    node_type = node.get("type")
    if not isinstance(node_type, str) or node_type not in ALLOWED_NODE_TYPES:
        report.errors.append(
            f"{path}: 节点类型 {node_type!r} 不在白名单内（允许: {', '.join(ALLOWED_NODE_TYPES)}）"
        )
        return
    report.node_types[node_type] = report.node_types.get(node_type, 0) + 1
    allowed = NODE_ALLOWED_FIELDS[node_type]

    for key in sorted(set(node) - ALL_NODE_FIELDS):
        report.errors.append(f"{path}: 未知节点字段 {key!r}")
    for key in sorted((set(node) & ALL_NODE_FIELDS) - allowed):
        report.errors.append(f"{path}: 节点类型 {node_type} 不允许字段 {key!r}")

    if "name" in node:
        name = node["name"]
        if not isinstance(name, str) or not (1 <= len(name) <= NODE_NAME_MAX) or not name.strip():
            report.errors.append(f"{path}: name 必须是 1..{NODE_NAME_MAX} 字符的非空字符串")
    if "comment" in node:
        comment = node["comment"]
        if not isinstance(comment, str) or len(comment) > NODE_COMMENT_MAX:
            report.errors.append(f"{path}: comment 必须是不超过 {NODE_COMMENT_MAX} 字符的字符串")

    if node_type in ("sequence", "selector"):
        children = node.get("children")
        if not isinstance(children, list) or len(children) == 0:
            report.errors.append(f"{path}: {node_type} 需要非空 children 数组")
            return
        if len(children) > max_children:
            report.errors.append(f"{path}: {node_type} 子节点数 {len(children)} 超过上限 {max_children}")
        for index, child in enumerate(children):
            _walk(
                child,
                f"{path}.children[{index}]",
                depth + 1,
                report,
                catalog,
                max_nodes,
                max_depth,
                max_children,
                max_options,
                tools_used,
            )
        return

    if node_type in ("inverter", "repeat_forever"):
        child = node.get("child")
        if not isinstance(child, dict):
            report.errors.append(f"{path}: {node_type} 需要单个 child 节点对象")
            return
        _walk(
            child,
            f"{path}.child",
            depth + 1,
            report,
            catalog,
            max_nodes,
            max_depth,
            max_children,
            max_options,
            tools_used,
        )
        return

    tool = node.get("tool")
    tool_spec: Optional[Dict[str, Any]] = None
    if not isinstance(tool, str) or not tool:
        report.errors.append(f"{path}: {node_type} 缺少必填字段 'tool'")
    else:
        tool_spec = catalog.tools.get(tool)
        if tool_spec is None:
            report.errors.append(f"{path}: 工具 {tool!r} 不在工具目录白名单内")
        else:
            tools_used.add(tool)
            expected = TOOL_KIND_FOR_NODE[node_type]
            if tool_spec["kind"] != expected:
                report.errors.append(
                    f"{path}: 工具 {tool!r} 的 kind 是 {tool_spec['kind']!r}，{node_type} 节点需要 {expected!r}"
                )

    args = node.get("args", {})
    if not isinstance(args, dict):
        report.errors.append(f"{path}: args 必须是 JSON 对象")
        args = {}
    if tool_spec is not None:
        declared = tool_spec["args"]
        for arg_key in sorted(set(args) - set(declared)):
            report.errors.append(f"{path}: 工具 {tool!r} 未声明参数 {arg_key!r}")
        for arg_key, arg_spec in declared.items():
            if arg_key not in args:
                if arg_spec.get("required"):
                    report.errors.append(f"{path}: 工具 {tool!r} 缺少必填参数 {arg_key!r}")
                continue
            _check_arg_value(report, path, arg_key, args[arg_key], arg_spec)

    if node_type == "noul":
        _check_store_as(report, path, node_type, node, required=False)

    if node_type in ("choice", "score"):
        _check_store_as(report, path, node_type, node, required=True)
        options = node.get("options")
        if not isinstance(options, list):
            report.errors.append(f"{path}: {node_type} 缺少必填字段 'options' 数组")
        else:
            if not (2 <= len(options) <= max_options):
                report.errors.append(
                    f"{path}: options 数量须在 2..{max_options} 之间，当前 {len(options)}"
                )
            seen: Set[str] = set()
            for index, option in enumerate(options):
                if not isinstance(option, str) or not (1 <= len(option) <= 48) or not option.strip():
                    report.errors.append(f"{path}: options[{index}] 必须是 1..48 字符的非空字符串")
                elif option in seen:
                    report.errors.append(f"{path}: options 存在重复项 {option!r}")
                else:
                    seen.add(option)

    if node_type == "score" and "threshold" in node:
        threshold = node["threshold"]
        if not is_number(threshold):
            report.errors.append(f"{path}: threshold 必须是 0..1 之间的有限数值")
        else:
            ok, num, reason = finite_number(threshold)
            if not ok:
                report.errors.append(f"{path}: threshold 非法（{reason}）")
            elif not (0.0 <= num <= 1.0):
                report.errors.append(f"{path}: threshold 必须在 0..1 之间，当前 {threshold}")


def _validate_initial_state(tree: Dict[str, Any], report: ValidationReport) -> None:
    if "initial_state" not in tree:
        return
    state = tree["initial_state"]
    if not isinstance(state, dict):
        report.errors.append("$: initial_state 必须是 JSON 对象")
        return
    for key, value in state.items():
        if not is_valid_state_key(key):
            report.errors.append(
                f"$: initial_state 的键 {key!r} 非法（禁止下划线开头，须匹配 ^[A-Za-z][A-Za-z0-9_]*$）"
            )
            continue
        if key in CORE_STATE_RULES:
            if not core_state_ok(key, value):
                rule = CORE_STATE_RULES[key]
                report.errors.append(
                    f"$: initial_state.{key} 值 {value!r} 不符合核心键语义类型（{rule}）"
                )
            continue
        if value is None or isinstance(value, bool):
            continue
        if isinstance(value, str):
            if len(value) > STATE_STRING_MAX:
                report.errors.append(f"$: initial_state.{key} 字符串长度超过 {STATE_STRING_MAX}")
            continue
        if is_number(value):
            ok, _, reason = finite_number(value)
            if not ok:
                report.errors.append(f"$: initial_state.{key} 数值非法（{reason}）")
            continue
        report.errors.append(f"$: initial_state.{key} 只允许有限标量值（number/string/boolean/null）")


def validate_initial_state(state: Any) -> List[str]:
    """对 initial_state（含构造器合并后的覆盖）做与 validate_tree 相同的校验，返回错误列表。"""
    report = ValidationReport()
    _validate_initial_state({"initial_state": state}, report)
    return report.errors


def validate_tree(
    tree: Any,
    catalog: Catalog,
    max_nodes: int = 64,
    max_depth: int = 8,
    max_children: int = 16,
    max_options: int = 12,
) -> ValidationReport:
    if not isinstance(catalog, Catalog):
        raise TypeError("catalog 必须是 validate_bt.Catalog 实例")
    report = ValidationReport(max_nodes=max_nodes, max_depth=max_depth)
    if not isinstance(tree, dict):
        report.errors.append("$: 行为树顶层必须是 JSON 对象")
        return report

    raw_id = tree.get("id")
    report.tree_id = raw_id if isinstance(raw_id, str) else ""

    for key in sorted(set(tree) - TOP_FIELDS):
        report.errors.append(f"$: 未知顶层字段 {key!r}")
    for key in ("schemaVersion", "id", "root"):
        if key not in tree:
            report.errors.append(f"$: 缺少必填字段 {key!r}")
    if "schemaVersion" in tree and tree.get("schemaVersion") != "1.0":
        report.errors.append("$: schemaVersion 必须为 \"1.0\"")
    if "id" in tree:
        if not isinstance(tree["id"], str) or not ID_RE.fullmatch(tree["id"]):
            report.errors.append("$: id 必须匹配 ^[a-z][a-z0-9_-]{2,47}$（fullmatch）")
    if "name" in tree:
        name = tree["name"]
        if not isinstance(name, str) or not (1 <= len(name) <= TOP_NAME_MAX) or not name.strip():
            report.errors.append(f"$: name 必须是 1..{TOP_NAME_MAX} 字符的非空字符串")
    if "description" in tree:
        desc = tree["description"]
        if not isinstance(desc, str) or len(desc) > TOP_DESC_MAX:
            report.errors.append(f"$: description 必须是不超过 {TOP_DESC_MAX} 字符的字符串")
    if "comment" in tree:
        comment = tree["comment"]
        if not isinstance(comment, str) or len(comment) > TOP_COMMENT_MAX:
            report.errors.append(f"$: comment 必须是不超过 {TOP_COMMENT_MAX} 字符的字符串")
    if "created_by" in tree:
        created_by = tree["created_by"]
        if not isinstance(created_by, str) or created_by not in ("human", "llm", "rule_compiler", "demo"):
            report.errors.append("$: created_by 只允许 human / llm / rule_compiler / demo")

    _validate_initial_state(tree, report)

    tools_used: Set[str] = set()
    if "root" in tree:
        _walk(
            tree["root"],
            "$.root",
            1,
            report,
            catalog,
            max_nodes,
            max_depth,
            max_children,
            max_options,
            tools_used,
        )
    report.tools_used = sorted(tools_used)
    return report


def format_report(report: ValidationReport) -> str:
    word = "PASS" if report.ok else "FAIL"
    lines = [
        f"{word} {report.tree_id or '(no id)'}",
        f"  节点数: {report.node_count}/{report.max_nodes}  最大深度: {report.depth_reached}/{report.max_depth}",
        "  节点类型: " + ", ".join(f"{k}={v}" for k, v in sorted(report.node_types.items())),
        "  使用工具: " + (", ".join(report.tools_used) if report.tools_used else "(无)"),
    ]
    if report.warnings:
        lines.append(f"  警告 ({len(report.warnings)}):")
        lines.extend(f"    - {item}" for item in report.warnings)
    if report.errors:
        lines.append(f"  错误 ({len(report.errors)}):")
        lines.extend(f"    - {item}" for item in report.errors)
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="校验行为树 JSON：白名单、上限、工具存在性、参数范围、必填字段")
    parser.add_argument("tree", help="行为树 JSON 路径")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="工具目录 JSON 路径")
    parser.add_argument("--max-nodes", type=int, default=64)
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--json", action="store_true", dest="as_json", help="输出 JSON 报告")
    args = parser.parse_args(argv)

    try:
        tree = json.loads(Path(args.tree).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"FAIL 无法读取行为树 JSON: {exc}")
        return 1
    try:
        catalog = load_catalog(args.catalog)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL 无法读取工具目录: {exc}")
        return 1

    report = validate_tree(tree, catalog, max_nodes=args.max_nodes, max_depth=args.max_depth)
    if args.as_json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_report(report))
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
