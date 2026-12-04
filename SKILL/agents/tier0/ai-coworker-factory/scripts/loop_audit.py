#!/usr/bin/env python3
"""Audit the four rings of an AI-coworker loop and name the first broken one.

A loop exists only when the agent can be triggered by something other than a
human poke, run its own work, read evidence back and compare it with a baseline,
then stop on a numeric condition and hand off.

The checks read what you wrote, not what you meant. They are keyword rules with
three guards that matter:

* a clause that *cancels* a human step ("不需要人工介入") is removed before the
  human words are tested, so correct sentences are not punished;
* a ring is judged broken by ring-specific cancellation phrases ("不设上限",
  "无日志"), never by a global list of negative words;
* "触发", "阈值", "上限" on their own never satisfy a ring - an event needs a time
  or an event name, a bound needs a number.

Usage:
  python loop_audit.py templates/bot-card.md
  python loop_audit.py my-cards/loop-table.md --bot 日报机器人
  python loop_audit.py --self-test

Exit codes: 0 every audited loop is closed, 1 at least one ring is broken,
2 usage error, 4 a file could not be read.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

RINGS = ["触发", "执行", "观察", "停止"]
BULLET = re.compile(r"^\s*[-*]\s*(\*{0,2})([^:：*]{1,20})\*{0,2}[:：]\s*(.+?)\s*$")

# a clause that cancels a human step is not a human step
CANCEL_HUMAN = re.compile(
    r"(不需要|无需|不需|不用|不必|别)(要)?[^，。；,;]{0,8}"
    r"(人工|手动|介入|操作|参与|有人|由人|同事|人)[^，。；,;]{0,6}")

TRIGGER_HUMAN = re.compile(
    r"手动|由人|人工|按需|随时|等我|被人|要我|我点|想起来|有空|随手|顺便|觉得|"
    r"有人(来|帮|叫|提醒)|让人")
# an event needs an object: "失败" alone is not a trigger, "构建失败" is
TRIGGER_EVENT = re.compile(
    r"定时|每天|每周|每月|每小时|每隔|每\s*\d+|\d+\s*(点|分|时)|告警|工单|日程|webhook|\bci\b|"
    r"阈值\s*(低于|高于|超过|[<>=≤≥]\s*\d)|"
    r"新(建|增|来)\S{0,8}(工单|pr|消息|任务|请求)|"
    r"(提交|推送|收到|进入)\S{0,8}(pr|代码|变更|消息|工单|请求|频道|仓库)|"
    r"(构建|测试|任务|接口|服务|管道)\S{0,8}(失败|报警|变红)", re.IGNORECASE)

EXEC_HUMAN = re.compile(
    r"人工|手动|请开发|请人|让同事|同学|协助|配合|找人|我去|我自己|我打开|我运行|我手动|"
    r"我(把|将)|照着[^，。；,;]{0,6}(点|做|操作)|手点")
EXEC_VERB = re.compile(r"调用|跑|执行|生成|拉取|构建|部署|启动|打开|读取|写入|提交|计算|复现|扫描|抓取")
EXEC_OBJECT = re.compile(
    r"接口|API|命令|脚本|仓库|机器|应用|测试|文件|报表|图表|数据|PR|日志|页面|浏览器|数据库|"
    r"服务|知识库|工单|文档|表格|邮件|频道|消息|记录|素材|订单")

OBSERVE_HUMAN = re.compile(
    r"人工检查|人工确认|人工审|人工看|人工核对|肉眼|人看|自己确认|别人确认|看着|让人|请人|我看|我自己|我亲自|由人")
OBSERVE_EVIDENCE = re.compile(
    r"日志|指标|截图|测试|trace|运行记录|回读|读回|stdout|面板|覆盖率|录屏|"
    r"diff|快照|对比图|渲染结果|CI|报告|波形|视频|堆栈|报错", re.IGNORECASE)
# no bare conjunctions here: "日志和指标" is not a baseline
OBSERVE_BASE = re.compile(
    r"比对|对照|差异|阈值|预期|逐列|逐条|重算|抽查|复现|一致|偏差|超过|基线|基准|与\s*\S{1,12}\s*(比对|对照|一致)")
OBSERVE_CANCEL = re.compile(
    r"没有(日志|指标|截图|测试|数据|基线|基准)|无(日志|指标|数据)|无法比对|不比对|不看|不(和|与|跟)")

STOP_VERB = re.compile(r"停止|停下|停|中止|退出|回滚|熔断|挂起|报警")
STOP_BOUND = re.compile(
    r"超时\s*\d|\d+\s*(分钟|秒|小时|次|轮|%|个)|失败\s*\d|"
    r"阈值\s*[<>=≤≥]?\s*\d|(低于|高于|达到|超过)\s*\d|\d+\s*次", re.IGNORECASE)
STOP_HANDOFF = re.compile(r"交给|上交|上报|escalat|通知|@\w|报警")
STOP_ENDLESS = re.compile(
    r"不设上限|无上限|不限制|无限制|不封顶|永不|无限|一直跑|不停(地|止)?(跑|重试)")


def sanitize(value: str) -> str:
    return CANCEL_HUMAN.sub("", value or "")


def closed(kind: str, value: str) -> tuple[bool, str]:
    """Return (ok, one-line reason). Pure function so both checkers agree."""
    raw = (value or "").strip()
    if not raw:
        return False, "缺"
    v = sanitize(raw)
    if kind == "触发":
        if TRIGGER_HUMAN.search(v):
            return False, "断：由人触发，等于等你戳它"
        if not TRIGGER_EVENT.search(v):
            return False, "弱：没写事件名、时间点或阈值条件"
        return True, "通"
    if kind == "执行":
        if EXEC_HUMAN.search(v):
            return False, "断：执行里出现了人"
        if not EXEC_VERB.search(v):
            return False, "弱：没写它跑什么动作"
        if not EXEC_OBJECT.search(v):
            return False, "弱：没写动作落在什么对象上"
        return True, "通"
    if kind == "观察":
        if OBSERVE_CANCEL.search(v):
            return False, "断：把观察对象取消了（无日志 / 无法比对）"
        if OBSERVE_HUMAN.search(v):
            return False, "断：观察靠人，循环没闭上"
        if not OBSERVE_EVIDENCE.search(v):
            return False, "弱：没有可读回的证据类型"
        if not OBSERVE_BASE.search(v):
            return False, "弱：写了看什么，没写和什么比"
        return True, "通"
    if kind == "停止":
        if STOP_ENDLESS.search(v):
            return False, "断：写了永不停止或无上限"
        if not STOP_VERB.search(v):
            return False, "断：没写它会停下来"
        if not STOP_BOUND.search(v):
            return False, "弱：停止条件没有数字"
        if not STOP_HANDOFF.search(v):
            return False, "弱：停止后没人接手"
        return True, "通"
    return False, f"未知环节 {kind}"


def parse_rings(text: str) -> dict[str, str]:
    rings: dict[str, str] = {}
    for line in text.splitlines():
        m = BULLET.match(line)
        if m and m.group(2).strip() in RINGS:
            rings[m.group(2).strip()] = m.group(3).strip()
    return rings


def sections(text: str) -> dict[str, str]:
    """Split into blocks by `## name`; keep text before the first header too."""
    blocks: dict[str, list[str]] = {"": []}
    name = ""
    for line in text.splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
            blocks.setdefault(name, [])
        else:
            blocks[name].append(line)
    return {k: "\n".join(v) for k, v in blocks.items()}


def audit(path: Path, bot: str | None = None) -> dict:
    if not path.is_file():
        return {"card": str(path), "closed": False, "rings": {},
                "first_break": "找不到文件", "notes": []}
    text = path.read_text(encoding="utf-8", errors="replace")
    all_groups = sections(text)
    groups = {k: v for k, v in all_groups.items() if parse_rings(v)}
    skipped = [k for k, v in all_groups.items() if k and not parse_rings(v) and v.strip()]
    if not groups:
        return {"card": str(path), "closed": False, "rings": {},
                "first_break": "没有解析到四环",
                "notes": ["四环要写成 `- 触发: …` 这样的 bullet，键名与 ring_audit 的四个一致"]}
    if bot:
        if bot not in groups:
            hint = ("这个小节存在但没有四环 bullet" if f"## {bot}" in text
                    else f"没有名为 {bot} 的小节")
            return {"card": str(path), "closed": False, "rings": {},
                    "first_break": hint, "notes": []}
        groups = {bot: groups[bot]}

    results = []
    for name, body in groups.items():
        rings = parse_rings(body)
        status: dict[str, str] = {}
        first_break = None
        for ring in RINGS:
            ok, why = closed(ring, rings.get(ring, ""))
            status[ring] = why
            if not ok and first_break is None:
                first_break = ring
        results.append({"bot": name, "rings": status, "first_break": first_break})

    closed_all = all(r["first_break"] is None for r in results)
    first = next((r for r in results if r["first_break"]), None)
    notes = []
    if first:
        notes.append(f"先补{first['first_break']}：循环在这里断掉，其余环节做得再好也不会自己转起来")
    if skipped:
        notes.append(f"以下小节没有四环、没有被审计：{'、'.join(skipped)}")
    return {"card": str(path), "closed": closed_all, "loops": results, "skipped": skipped,
            "first_break": first["first_break"] if first else None, "notes": notes}


GOOD = """- 触发: 每天 09:10 定时，另加工单系统 P0 工单
- 执行: 调用两个只读接口拉数据，跑同环比计算，生成日报
- 观察: 读回生成的数字与源接口逐列比对，差异超过 0.5% 重算
- 停止: 3 次比对失败或超时 8 分钟就停止，并交给 @ops-lead
"""

GOOD_HUMAN_NEGATED = """- 触发: 每天 09:10 定时
- 执行: 不需要人工介入，直接调用接口生成报表
- 观察: 读回生成的数字与源接口逐列比对
- 停止: 连续 3 次测试没有通过就停，并交给 @ops-lead
"""

BAD = [
    ("- 触发: 手动触发\n- 执行: 调用接口生成报表\n- 观察: 日志与上期比对\n- 停止: 超时 5 分钟停并交给 @a\n", "触发"),
    ("- 触发: 阈值还要再定\n- 执行: 调用接口生成报表\n- 观察: 日志与上期比对\n- 停止: 超时 5 分钟停并交给 @a\n", "触发"),
    ("- 触发: 每天 9 点\n- 执行: 请开发同学跑一下\n- 观察: 日志与上期比对\n- 停止: 超时 5 分钟停并交给 @a\n", "执行"),
    ("- 触发: 每天 9 点\n- 执行: 找人调用接口生成报表\n- 观察: 日志与上期比对\n- 停止: 超时 5 分钟停并交给 @a\n", "执行"),
    ("- 触发: 每天 9 点\n- 执行: 调用接口生成报表\n- 观察: 我看日志跟自己预期的数字比对\n- 停止: 超时 5 分钟停并交给 @a\n", "观察"),
    ("- 触发: 每天 9 点\n- 执行: 调用接口生成报表\n- 观察: 检查日志\n- 停止: 超时 5 分钟停并交给 @a\n", "观察"),
    ("- 触发: 每天 9 点\n- 执行: 调用接口生成报表\n- 观察: 无日志，无法比对\n- 停止: 超时 5 分钟停并交给 @a\n", "观察"),
    ("- 触发: 每天 9 点\n- 执行: 调用接口生成报表\n- 观察: 日志与上期比对\n- 停止: 无上限重试，交给 @a\n", "停止"),
    ("- 触发: 每天 9 点\n- 执行: 调用接口生成报表\n- 观察: 日志与上期比对\n- 停止: 超过 5 分钟就继续跑，出错时通知 @a\n", "停止"),
    ("- 触发: 每天 9 点\n- 执行: 调用接口生成报表\n- 观察: 日志与上期比对\n- 停止: 上限由我判断\n", "停止"),
]


def self_test() -> int:
    import tempfile

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        good = Path(tmp) / "good.md"
        good.write_text(GOOD, encoding="utf-8")
        if audit(good)["closed"]:
            print("self-test ok: 合格循环判为闭环")
        else:
            print("self-test FAIL: 合格循环被判断开 ——", audit(good)["loops"][0]["rings"])
            failures += 1

        neg = Path(tmp) / "neg.md"
        neg.write_text(GOOD_HUMAN_NEGATED, encoding="utf-8")
        if audit(neg)["closed"]:
            print("self-test ok: 取消了人工步骤的句子不被误杀")
        else:
            print("self-test FAIL: 正确句子被误杀 ——", audit(neg)["loops"][0]["rings"])
            failures += 1

        for i, (body, want) in enumerate(BAD, 1):
            f = Path(tmp) / f"bad{i}.md"
            f.write_text(body, encoding="utf-8")
            got = audit(f)
            if not got["closed"] and got["first_break"] == want:
                print(f"self-test ok: 反例 {i} 从{want}环断开")
            else:
                print(f"self-test FAIL: 反例 {i} 期望在{want}断开，实得 {got['first_break']}")
                failures += 1
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="检查 AI 同事循环四环是否闭环")
    ap.add_argument("cards", nargs="*")
    ap.add_argument("--bot", help="汇总表里只检查这个名字的小节")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if not args.cards:
        ap.print_usage()
        return 2

    paths: list[Path] = []
    for pattern in args.cards:
        matched = [Path(p) for p in glob.glob(pattern)]
        paths.extend(matched or [Path(pattern)])

    missing = [p for p in paths if not p.is_file()]
    if missing:
        for p in missing:
            print(f"找不到文件：{p}")
        return 4

    results = [audit(p, args.bot) for p in paths]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print(f"{r['card']}: {'闭环' if r['closed'] else '断开'}")
            for loop in r.get("loops", []):
                head = f"[{loop['bot']}] " if loop["bot"] else ""
                state = "闭环" if loop["first_break"] is None else "断开于 " + loop["first_break"]
                print(f"  {head}{state}")
                for ring, why in loop["rings"].items():
                    print(f"    {ring}: {why}")
            for note in r["notes"]:
                print(f"  ! {note}")
    return 0 if all(r["closed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
