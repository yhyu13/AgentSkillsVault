#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线核对 DSH System Duo 安装，不读 .env、凭据库或会话内容。

用法：
  python scripts/check_install.py "$HOME/.dsh/profiles/web" \
      --node-version 24.22.3 --dsh-version 0.2.2-rc.5
  python scripts/check_install.py --selftest

PASS 只证明依赖、bundle、包内补丁和版本契约一致；不证明插件已启动、
免费 key 已获取、模型可访问或任何请求已经成功。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

PLUGIN = "@vllm-sr/dsh"
VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?$")


def version(value: str) -> tuple[int, int, int, int, str]:
    # P2-9：JSON 里 version 可能是数字或对象；先验类型，转成明确错误而不是 AttributeError。
    if not isinstance(value, str):
        raise ValueError(f"版本号必须是字符串：{value!r}")
    match = VERSION_RE.match(value.strip().lstrip("v"))
    if not match:
        raise ValueError(f"无法解析版本：{value!r}")
    major, minor, patch, pre = match.groups()
    # 没有预发布后缀的稳定版排在同号预发布版之后；24.9 按 24.9.0 处理。
    return int(major), int(minor), int(patch or 0), 1 if pre is None else 0, pre or ""


def check_pre(left: str, right: str) -> bool:
    """只在 left 的预发布顺序早于 right 时返回真（semver 第 11 条的逐段比较）。

    P2-6：不再对非 rc.N 预发布退化为整串字符串比较；
    点分段逐段比，数字段按数值、字母数字段按字典序，数字段低于字母数字段，
    前缀相同时段数少的更早。beta.10 因此正确地晚于 beta.2。
    """
    if left == right:
        return False
    if not left:
        return False
    if not right:
        return True
    left_ids, right_ids = left.split("."), right.split(".")
    for a, b in zip(left_ids, right_ids):
        if a == b:
            continue
        a_num, b_num = a.isdigit(), b.isdigit()
        if a_num and b_num:
            return int(a) < int(b)
        if a_num != b_num:
            return a_num
        return a < b
    return len(left_ids) < len(right_ids)


def at_least(actual: str, minimum: str) -> bool:
    a = version(actual)
    b = version(minimum)
    if a[:4] != b[:4]:
        return a[:4] > b[:4]
    return not check_pre(a[4], b[4])


def below(actual: str, maximum: str) -> bool:
    return not at_least(actual, maximum)


def caret_satisfies(actual: str, requirement: str) -> bool:
    base = requirement.strip().lstrip("^")
    if not at_least(actual, base):
        return False
    major, minor, _, _, _ = version(base)
    if major > 0:
        return version(actual)[0] == major
    if minor > 0:
        return version(actual)[:2] == (major, minor)
    # semver 规范：^0.0.z := >=0.0.z <0.0.(z+1)，只允许该 patch 本身。
    # r1 评审 P2-7 认为应允许 patch 升级；经 node-semver 实测 satisfies('0.0.5','^0.0.3')=false，
    # 原行为正确，保留并补自测断言（见 references/verified.md 的复核记录）。
    return version(actual)[:3] == version(base)[:3]


def inspect(profile: Path, node_version: str | None, dsh_version: str | None) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    manifest_path = profile / "package.json"
    plugin_path = profile / "node_modules" / "@vllm-sr" / "dsh" / "package.json"
    patch_path = profile / "node_modules" / "@vllm-sr" / "dsh" / "cordis.patch.yml"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"读不到 profile package.json：{exc}"], warnings, {}
    try:
        plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"读不到已安装插件 package.json：{exc}"], warnings, {}
    dependencies = manifest.get("dependencies", {})
    if not isinstance(dependencies, dict):
        errors.append("profile dependencies 必须是对象")
        dependencies = {}
    requirement = dependencies.get(PLUGIN)
    # P2-9：依赖值必须是字符串范围；数字等类型转为明确错误，不再触发 startswith 崩溃。
    if requirement is not None and not isinstance(requirement, str):
        errors.append(f"dependencies[{PLUGIN}] 必须是字符串范围，当前是 {type(requirement).__name__}")
        requirement = None
    if not requirement:
        errors.append(f"dependencies 未登记 {PLUGIN}")
    dsh_block = manifest.get("dsh", {})
    profile_block = dsh_block.get("profile", {}) if isinstance(dsh_block, dict) else {}
    bundles = profile_block.get("bundles", []) if isinstance(profile_block, dict) else []
    if not isinstance(bundles, list):
        errors.append("dsh.profile.bundles 必须是数组；字符串包含插件名不算登记")
        bundles = []
    if PLUGIN not in bundles:
        errors.append(f"dsh.profile.bundles 未登记 {PLUGIN}，仅下载包不等于装入 profile")
    actual = plugin.get("version", "")
    try:
        version(actual)
    except ValueError as exc:
        errors.append(str(exc))
    if requirement and actual:
        if not requirement.startswith("^"):
            warnings.append(f"依赖范围 {requirement} 不是 caret；本检查器只严格计算 caret，需人工核对")
        else:
            try:
                if not caret_satisfies(actual, requirement):
                    errors.append(f"已安装 {actual} 不满足 dependencies 的 {requirement}")
            except ValueError as exc:
                errors.append(str(exc))
    engines = plugin.get("engines", {})
    if not isinstance(engines, dict):
        errors.append("插件 engines 必须是对象")
        engines = {}
    node_req = str(engines.get("node", ""))
    node_match = re.search(r">=\s*(\d+\.\d+(?:\.\d+)?)", node_req)
    if not node_match:
        errors.append(f"插件缺合法的 Node 下限：{node_req!r}")
    elif node_version:
        if not at_least(node_version, node_match.group(1)):
            errors.append(f"Node {node_version} 低于插件要求的 {node_match.group(1)}")
    else:
        warnings.append("未提供 --node-version，Node 兼容性未验证")
    dsh_req = str(engines.get("dsh", ""))
    # P2-8：预发布后缀可选，稳定下限（>=0.3.0）也能解析，不再误报缺范围。
    low = re.search(r">=\s*(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)", dsh_req)
    high = re.search(r"<\s*(\d+\.\d+\.\d+)", dsh_req)
    if not low or not high:
        errors.append(f"插件缺可解析的 DSH 范围：{dsh_req!r}")
    elif dsh_version:
        if not at_least(dsh_version, low.group(1)) or not below(dsh_version, high.group(1)):
            errors.append(f"DSH {dsh_version} 不在 {dsh_req} 内")
    else:
        warnings.append("未提供 --dsh-version，DSH 兼容性未验证")
    try:
        patch = patch_path.read_text(encoding="utf-8")
        if "id: system-one" not in patch:
            errors.append("包内 cordis.patch.yml 缺 system-one 注册")
        if "vllm-sr/auto" not in patch:
            errors.append("包内 cordis.patch.yml 缺 vllm-sr/auto 默认路由")
    except OSError as exc:
        errors.append(f"读不到包内 cordis.patch.yml：{exc}")
    info = {
        "profile": str(profile),
        "plugin": PLUGIN,
        "installed_version": actual,
        "dependency_range": requirement,
        "node_version": node_version,
        "dsh_version": dsh_version,
        "runtime_activated": False,
    }
    return errors, warnings, info


def render(errors: list[str], warnings: list[str], info: dict) -> str:
    lines = []
    if info:
        lines.extend([
            f"profile：{info['profile']}",
            f"插件：{info['plugin']} {info['installed_version']}（依赖 {info['dependency_range']}）",
            f"Node：{info['node_version'] or '未验证'} / DSH：{info['dsh_version'] or '未验证'}",
            "运行激活：未由此检查器验证（没有启动插件或发送请求）",
        ])
    lines.extend(f"ERROR {msg}" for msg in errors)
    lines.extend(f"WARN  {msg}" for msg in warnings)
    lines.append(f"错误 {len(errors)} / 警告 {len(warnings)}")
    lines.append("PASS" if not errors else "FAIL")
    return "\n".join(lines)


def make_profile(root: Path) -> Path:
    profile = root / "web"
    package_dir = profile / "node_modules" / "@vllm-sr" / "dsh"
    package_dir.mkdir(parents=True)
    manifest = {
        "dependencies": {PLUGIN: "^0.9.1"},
        "dsh": {"profile": {"bundles": ["@deepseek-ai/dsh-base", PLUGIN]}},
    }
    plugin = {
        "version": "0.9.1",
        "engines": {"node": ">=24.9", "dsh": ">=0.2.1-rc.5 <0.3.0"},
    }
    (profile / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    (package_dir / "package.json").write_text(json.dumps(plugin), encoding="utf-8")
    (package_dir / "cordis.patch.yml").write_text("- id: system-one\n- id: agent-default-model\n  config:\n    model: vllm-sr/auto\n", encoding="utf-8")
    return profile


def _selftest() -> int:
    assertions = []

    def expect(name: str, condition: bool):
        assertions.append((name, bool(condition)))

    expect("稳定版高于预发布", at_least("0.2.2", "0.2.2-rc.5"))
    expect("rc 数字按数值比较", at_least("0.2.1-rc.10", "0.2.1-rc.5"))
    expect("旧 rc 不满足", not at_least("0.2.1-rc.4", "0.2.1-rc.5"))
    expect("低于上限", below("0.2.2-rc.5", "0.3.0"))
    expect("caret 零小版本不跨 minor", not caret_satisfies("0.10.0", "^0.9.1"))
    expect("caret 允许补丁升级", caret_satisfies("0.9.2", "^0.9.1"))
    expect("caret 不允许降级", not caret_satisfies("0.9.0", "^0.9.1"))

    # r2 负例：预发布逐段排序、caret 0.0.z 边界与类型错误。
    expect("beta 数字段按数值比较", at_least("1.0.0-beta.10", "1.0.0-beta.2"))
    expect("beta.2 不满足 beta.10 下限", not at_least("1.0.0-beta.2", "1.0.0-beta.10"))
    expect("预发布字母段按字典序", not at_least("1.0.0-alpha.9", "1.0.0-beta.1") and at_least("1.0.0-beta.1", "1.0.0-alpha.9"))
    expect("数字段低于字母数字段", not at_least("1.0.0-1", "1.0.0-alpha") and at_least("1.0.0-alpha", "1.0.0-1"))
    expect("前缀相同段数多的更晚", at_least("1.0.0-rc.1.1", "1.0.0-rc.1"))
    expect("caret 0.0.z 只允许该 patch", caret_satisfies("0.0.3", "^0.0.3"))
    expect("caret 0.0.z 不允许下一 patch", not caret_satisfies("0.0.4", "^0.0.3"))
    expect("caret 0.0.z 不允许 0.0.5（semver 复核）", not caret_satisfies("0.0.5", "^0.0.3"))
    try:
        version(0.9)
        version_non_str = False
    except ValueError:
        version_non_str = True
    expect("非字符串版本是明确错误", version_non_str)

    with tempfile.TemporaryDirectory() as tmp:
        good = make_profile(Path(tmp))
        errors, warnings, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("基准安装通过", not errors)
        expect("基准安装无警告", not warnings)

        errors, _, _ = inspect(good, "22.16.0", "0.2.2-rc.5")
        expect("旧 Node 被拦", any("低于插件要求" in x for x in errors))
        errors, _, _ = inspect(good, "24.22.3", "0.2.1-rc.4")
        expect("旧 DSH 被拦", any("不在" in x for x in errors))
        errors, _, _ = inspect(good, "24.22.3", "0.3.0")
        expect("越界 DSH 被拦", any("不在" in x for x in errors))

        manifest_path = good / "package.json"
        original = manifest_path.read_text(encoding="utf-8")
        broken = json.loads(original)
        broken["dsh"]["profile"]["bundles"].remove(PLUGIN)
        manifest_path.write_text(json.dumps(broken), encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("只下载未登记 bundle 被拦", any("仅下载包不等于" in x for x in errors))
        manifest_path.write_text(original, encoding="utf-8")

        plugin_path = good / "node_modules" / "@vllm-sr" / "dsh" / "package.json"
        plugin_original = plugin_path.read_text(encoding="utf-8")
        plugin_path.write_text(plugin_original.replace("0.9.1", "0.9.0"), encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("依赖降级被拦", any("不满足 dependencies" in x for x in errors))
        plugin_path.write_text(plugin_original, encoding="utf-8")

        patch_path = good / "node_modules" / "@vllm-sr" / "dsh" / "cordis.patch.yml"
        patch_original = patch_path.read_text(encoding="utf-8")
        patch_path.write_text("[]", encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("补丁缺注册被拦", any("system-one" in x for x in errors))
        expect("补丁缺默认路由被拦", any("vllm-sr/auto" in x for x in errors))
        patch_path.write_text(patch_original, encoding="utf-8")

        # P2-8：稳定 DSH 下限（无预发布后缀）也要可解析。
        stable = json.loads(plugin_original)
        stable["engines"]["dsh"] = ">=0.3.0 <0.4.0"
        plugin_path.write_text(json.dumps(stable), encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.3.5")
        expect("稳定 DSH 下限可解析", not errors)
        errors, _, _ = inspect(good, "24.22.3", "0.2.9")
        expect("低于稳定下限仍被拦", any("不在" in x for x in errors))
        plugin_path.write_text(plugin_original, encoding="utf-8")

        # P2-9：数字 version、非对象 engines、数字依赖、字符串 bundles 都是明确错误而非 traceback。
        broken_plugin = json.loads(plugin_original)
        broken_plugin["version"] = 0.9
        plugin_path.write_text(json.dumps(broken_plugin), encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("数字 version 是明确错误", any("版本号必须是字符串" in x for x in errors))
        broken_plugin = json.loads(plugin_original)
        broken_plugin["engines"] = []
        plugin_path.write_text(json.dumps(broken_plugin), encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("非对象 engines 是明确错误", any("engines 必须是对象" in x for x in errors))
        plugin_path.write_text(plugin_original, encoding="utf-8")

        broken_manifest = json.loads(original)
        broken_manifest["dependencies"][PLUGIN] = 0.9
        manifest_path.write_text(json.dumps(broken_manifest), encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("数字依赖是明确错误", any("必须是字符串范围" in x for x in errors))
        broken_manifest = json.loads(original)
        broken_manifest["dsh"]["profile"]["bundles"] = "@vllm-sr/dsh-extra"
        manifest_path.write_text(json.dumps(broken_manifest), encoding="utf-8")
        errors, _, _ = inspect(good, "24.22.3", "0.2.2-rc.5")
        expect("字符串 bundles 不算登记", any("必须是数组" in x for x in errors) and any("仅下载包不等于" in x for x in errors))
        manifest_path.write_text(original, encoding="utf-8")

        _, warnings, _ = inspect(good, None, None)
        expect("版本缺省明确未验证", len(warnings) == 2)

    failures = [name for name, ok in assertions if not ok]
    for name, ok in assertions:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    print(f"SELFTEST {'PASS' if not failures else 'FAIL'} {len(assertions) - len(failures)}/{len(assertions)}")
    return 1 if failures else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", nargs="?", help="例如 ~/.dsh/profiles/web")
    parser.add_argument("--node-version", help="实际用来运行 DSH 的 Node，不读取系统信息代替")
    parser.add_argument("--dsh-version", help="实际 DSH CLI 的版本")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not args.profile:
        parser.error("缺少 profile 目录；或用 --selftest")
    errors, warnings, info = inspect(Path(args.profile).expanduser(), args.node_version, args.dsh_version)
    print(render(errors, warnings, info))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
