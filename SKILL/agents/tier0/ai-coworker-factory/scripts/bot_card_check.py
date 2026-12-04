#!/usr/bin/env python3
"""Check an AI-coworker job card for the fields that make a bot operable.

The card format is the one in ../templates/bot-card.md: a title, a bullet list of
`- 字段: 值`, and four rings written as `- 触发/执行/观察/停止: …` bullets.

`templates/bot-card.md` is a blank form: it will NOT pass until you replace the
`<填写：…>` placeholders. A filled card you can compare against lives in
`examples/`.

Strict mode is the default: the four rings are checked with the same rules as
loop_audit.py. `--no-strict` only checks that fields exist and are filled.

Usage:
  python bot_card_check.py my-cards/bot-card.md --owner @ops-lead
  python bot_card_check.py my-cards/*.md
  python bot_card_check.py my-cards/draft.md --no-strict
  python bot_card_check.py --self-test

Exit codes: 0 all cards pass, 1 at least one card fails, 2 usage error,
4 a file could not be read.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so the import works from any cwd
from loop_audit import BULLET, closed as ring_closed

REQUIRED = ["岗位", "所有者", "输入", "交付物", "工具与权限", "权限上限", "不做", "复核"]
NL = chr(10)  # used by the self-test fixtures
MIN_LEN = {"岗位": 6, "输入": 6, "交付物": 6, "工具与权限": 4, "不做": 2, "权限上限": 2}
VAGUE = ["适当", "尽量", "视情况", "看情况", "等等", "若干", "灵活处理", "视需求", "由我判断"]
PLACEHOLDER = re.compile(r"<[^>]*>|待填写|填写[:：]|待定|xxx|\.\.\.")
CAP_BOUND = re.compile(r"只读|禁止|不能|最多|仅|不超过|上限为\s*\d|\d+\s*(条|次|元|个|封|张|%|token)")


def parse(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in text.splitlines():
        m = BULLET.match(line)
        if m:
            fields.setdefault(m.group(2).strip(), m.group(3).strip())
    return fields


DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# a claim of "it ran on its own" must point at something: a file, or a run-log id
EVIDENCE = re.compile(r"^(run-log:\d{4}-\d{2}-\d{2}#\d+|\S+\.(md|log|txt|json|png|jpg))$", re.I)


def check_card(path: Path, owner: str | None, strict: bool = True) -> list[str]:
    problems: list[str] = []
    if not path.is_file():
        return [f"找不到文件：{path}"]
    text = path.read_text(encoding="utf-8", errors="replace")
    fields = parse(text)

    if not fields:
        return ["没有解析到任何 `- 字段: 值` 行：这既不是岗位卡也不是权限表，检查跳过不算通过"]

    if "岗位" not in fields:
        # never a silent pass: a card missing its 岗位 line, and a file that is not a
        # card at all, both stop here with a message
        why = ("这张表面上是岗位卡，但没有「- 岗位:」一行" if any(k in fields for k in REQUIRED)
               else "没有 `- 岗位:` 一行，看起来不是岗位卡")
        return [f"不是岗位卡：{why}（权限表/汇总表不要放进 cards/ 目录）"]

    for key in REQUIRED:
        value = fields.get(key, "")
        if not value:
            problems.append(f"缺字段：{key}（必备 8 项：{'、'.join(REQUIRED)}）")
            continue
        if PLACEHOLDER.search(value):
            problems.append(f"还是空位：{key} = 「{value}」，要换成你自己的事")
            continue
        if not strict:
            continue
        if len(value) < MIN_LEN.get(key, 4):
            problems.append(f"字段太短：{key} = 「{value}」，至少写清做什么和不做什么")
            continue
        for word in VAGUE:
            if word in value:
                problems.append(f"含糊措辞：{key} 里的「{word}」要换成可判定的条件")

    if not strict:
        return problems

    owner_value = fields.get("所有者", "")
    if owner_value and not PLACEHOLDER.search(owner_value):
        if not re.fullmatch(r"@[A-Za-z0-9_.\-]+", owner_value.strip()):
            problems.append("所有者要写成 @handle（一个具体的人），不要写团队名或一句话")
        elif owner and owner.lstrip("@").lower() != owner_value.lstrip("@").lower():
            problems.append(f"所有者不一致：参数 {owner}，卡里 {owner_value}")

    review = fields.get("复核") or fields.get("复核日期") or ""
    if review and not PLACEHOLDER.search(review) and not DATE.fullmatch(review.strip()):
        problems.append(f"复核日期要写成 YYYY-MM-DD，「{review}」不是日期")

    cap = fields.get("权限上限", "")
    if cap and not PLACEHOLDER.search(cap) and not CAP_BOUND.search(cap):
        problems.append("权限上限要给具体边界：只读 / 禁止项 / 不能做什么 / 不超过多少")

    ev = fields.get("自持证据", "")
    if not ev:
        problems.append("严格模式要求 `- 自持证据: <运行记录路径或 run-log:日期#序号>`：没有它就只能相信你的说法")
    elif PLACEHOLDER.search(ev):
        problems.append("自持证据还是空位")
    elif not EVIDENCE.fullmatch(ev.strip()):
        problems.append(f"自持证据要写成文件路径或 run-log:YYYY-MM-DD#N，「{ev}」都不像")
    elif not ev.strip().lower().startswith("run-log:"):
        target = (path.parent / ev.strip()).resolve()
        if not target.exists():
            problems.append(f"自持证据指向的 {ev} 不存在：按岗位卡所在目录解析为 {target}，先真的跑一遍再存记录")

    for ring in ["触发", "执行", "观察", "停止"]:
        value = fields.get(ring, "")
        if not value:
            problems.append(f"缺循环环节：{ring}")
            continue
        if PLACEHOLDER.search(value):
            problems.append(f"循环 {ring} 还是空位")
            continue
        ok, why = ring_closed(ring, value)
        if not ok:
            problems.append(f"{ring}环 {why}")

    return problems


GOOD = """# 岗位卡：样例
- 岗位: 每天把三个数据源整理成一页日报
- 所有者: @ops-lead
- 输入: 报表 API 只读、工单系统只读
- 交付物: 一页日报加异常项清单
- 工具与权限: 自己的工作机、只读凭据、频道发帖
- 权限上限: 只读 + 发帖，不能改口径
- 不做: 不做归因结论，不发对外内容
- 复核: 2026-12-15
- 自持证据: run-log:2026-11-20#3

## 循环
- 触发: 每天 09:10 定时，另加 P0 工单
- 执行: 调用两个只读接口拉数据并生成日报
- 观察: 读回数字与源接口逐列比对
- 停止: 超时 8 分钟或 3 次失败就停，并交给 @ops-lead
"""

BAD = """# 岗位卡：样例
- 岗位: 帮忙处理一下各种事情
- 所有者: 我们团队
- 输入: 适当的信息
- 交付物: 报告
- 工具与权限: 尽量用
- 权限上限: 视情况
- 不做: 等等
- 复核: 下个月
- 自持证据: 跑过了

## 循环
- 触发: 手动触发
- 执行: 请开发同学跑一下
- 观察: 人工检查
- 停止: 不设上限
"""

MUST_FLAG = ["字段太短：输入", "所有者要写成 @handle", "权限上限要给具体边界",
             "触发环 断", "执行环 断", "观察环 断", "停止环 断"]


def self_test() -> int:
    import tempfile

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        good = Path(tmp) / "good.md"
        good.write_text(GOOD, encoding="utf-8")
        ok = check_card(good, "@ops-lead")
        if ok:
            print("self-test FAIL: 合格样例被判不合格")
            for p in ok:
                print("  -", p)
            failures += 1
        else:
            print("self-test ok: 合格样例通过（严格模式）")

        bad = Path(tmp) / "bad.md"
        bad.write_text(BAD, encoding="utf-8")
        found = check_card(bad, None)
        joined = "\n".join(found)
        missing = [m for m in MUST_FLAG if m not in joined]
        if missing:
            print(f"self-test FAIL: 坏样例没有报出 {missing}")
            failures += 1
        else:
            print(f"self-test ok: 坏样例报出 {len(found)} 条问题，覆盖 {len(MUST_FLAG)} 条关键规则")

        form = Path(tmp) / "form.md"
        form.write_text(GOOD.replace("@ops-lead", "<填写：@你的 handle>"), encoding="utf-8")
        if any("空位" in p for p in check_card(form, None)):
            print("self-test ok: 没填完的模板被判不合格")
        else:
            print("self-test FAIL: 占位符能通过")
            failures += 1

        # step 2 end-to-end: 8 fields, rings not written yet -> --no-strict passes
        early = Path(tmp) / "early.md"
        early.write_text(NL.join(GOOD.split(NL)[:11]), encoding="utf-8")
        strict_problems = check_card(early, None, strict=True)
        loose_problems = check_card(early, None, strict=False)
        if loose_problems:
            print(f"self-test FAIL: --no-strict 仍然拦了步骤 2 的卡：{loose_problems}")
            failures += 1
        elif not any("缺循环环节" in p for p in strict_problems):
            print("self-test FAIL: 严格模式没有拦没写四环的卡")
            failures += 1
        else:
            print("self-test ok: 8 字段齐、四环未写 -> no-strict 通过、严格模式拦下")

        lazy = Path(tmp) / "lazy.md"
        lazy.write_text(GOOD.replace("触发: 每天 09:10 定时，另加 P0 工单", "触发: 触发")
                        .replace("观察: 读回数字与源接口逐列比对", "观察: 看日志"), encoding="utf-8")
        if check_card(lazy, None):
            print("self-test ok: 照抄环标签的卡被判不合格")
        else:
            print("self-test FAIL: 照抄环标签也能通过")
            failures += 1
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="检查 AI 同事岗位卡")
    ap.add_argument("cards", nargs="*", help="岗位卡 markdown 文件，可用通配符")
    ap.add_argument("--owner", help="要求所有者等于这个 @handle")
    ap.add_argument("--no-strict", action="store_true", help="只检查字段齐不齐，不检查四环质量")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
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
        if args.json:
            print(json.dumps([{"card": str(p), "pass": False, "problems": ["找不到文件"]}
                              for p in missing], ensure_ascii=False, indent=1))
        else:
            for p in missing:
                print(f"找不到文件：{p}")
        return 4

    results = []
    failed = 0
    for path in paths:
        problems = check_card(path, args.owner, strict=not args.no_strict)
        results.append({"card": str(path), "pass": not problems, "problems": problems})
        if problems:
            failed += 1
            if not args.json:
                print(f"FAIL {path}")
                for p in problems:
                    print(f"  - {p}")
        elif not args.json:
            print(f"PASS {path}")

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
