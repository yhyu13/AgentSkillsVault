#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""纠错账本：同一个纠正出现第二次，就必须从人审上移到约束。

    python correction_ladder.py corrections.jsonl
    python correction_ladder.py corrections.jsonl --json
    python correction_ladder.py corrections.jsonl --bump c07     # 又犯了一次，记账
    python correction_ladder.py --self-test

每行一条纠正记录（JSONL，一行一件事）：

    {"id": "c01", "date": "2026-11-18", "rule": "不要用 any 逃类型",
     "layer": "human", "evidence": "", "seen": 3}

`layer` 只能是四层之一，含义是「这条纠正现在靠什么兜住」：

    code    写进了类型 / 结构 / 接口，编译器就挡住
    static  lint 规则、测试、CI 检查
    prose   AGENTS.md / CLAUDE.md / 技能 / 规则文件
    human   每次靠人看一眼（默认状态，也是要摆脱的状态）

判定（跨行比对，不只比单行）：

* **同一句 `rule`**（去空白与标点后比较）出现多行时，取其中**最高的那一层**为准，
  其余行标成 `superseded`——上移之后旧记录不再算「还靠人」。
* 同一句 `rule` 出现过（`seen` 最大 ≥ 2）且最高层仍是 `human` → **FAIL C_NOT_PROMOTED**。
  要么上移，要么在 `why_not` + `recheck_by` 里写清为什么不能、什么时候复查。
* `layer != human` 时 `evidence` 必须是一个可定位的东西：
  `文件:行号`、`AGENTS.md#L18-L21`、或规则 id（`no-console`、`no-explicit-any`）。
  光有长度的字符串不算——「aaaaaaaa」不是证据。
* `why_not` 出现拖延词（以后 / 暂时 / 先 / 回头 / 下次 / 再说）→ FAIL C_STALLED；
  缺 `recheck_by` 或已过期 → FAIL C_RECHECK_DUE。
* 人审占比 > 50% → **WARN C_HUMAN_HEAVY**（早期就是这样，不判失败）。

退出码：0 = 没有 FAIL；1 = 有 FAIL；2 = 输入不可用（文件不存在、JSON 坏、字段非法、--bump 找不到 id）。
"""
import argparse
import datetime
import json
import re
import sys

LAYERS = ("code", "static", "prose", "human")
STALL_WORDS = ("以后", "暂时", "先这样", "回头", "下次", "再说", "later", "for now")
# 证据必须是可定位的：文件:行号 / #Lx-Ly / 像规则 id 的东西
EVIDENCE_RE = re.compile(r"(\S+:\d+)|(#L\d+)|([a-z][a-z0-9]*(?:[-/][a-z0-9]+)+)|([A-Z]\d{3})")
RULE_ID_PREFIX = ("no-", "use-", "prefer-", "react-", "import-", "jsx-", "@", "vue-")
TOOL_HINTS = ("eslint", "pylint", "ruff", "flake8", "golangci", "clippy",
              "rubocop", "stylelint", "tsc", "biome", "prettier")
MIN_RULE_ID = 6
MIN_WHY_NOT = 24
RECHECK_MAX_DAYS = 180
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _valid_date(text):
    if not DATE_RE.match(text or ""):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _too_far(recheck, today):
    try:
        d = datetime.date.fromisoformat(recheck)
        t = datetime.date.fromisoformat(today)
    except ValueError:
        raise ValueError("recheck_by 不是合法日期：%r" % recheck)
    return (d - t).days > RECHECK_MAX_DAYS


def rule_key(text):
    """同一句话的归一化 key：去掉空白、标点、大小写差异。"""
    return re.sub(r"[\s，。,.、；;：:!！?？\"'“”‘’()（）\[\]【】-]+", "", str(text or "").lower())


def norm_rule(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def check(rows, today=None):
    """Pure function: list of dicts -> (fails, warns, stats, notes)."""
    today = today or datetime.date.today().isoformat()
    fails, warns, notes = [], [], []
    counts = {k: 0 for k in LAYERS}
    if not isinstance(rows, list):
        raise ValueError("账本必须是记录数组")
    if not rows:
        return [], [("-", "C_EMPTY", "还没有任何纠正记录：这不算通过，也不算失败")],                {"rows": 0, "rules": 0, "by_layer": {k: 0 for k in LAYERS},
                "human_share": 0.0, "accepted": 0, "superseded": 0}, []

    seen_ids, groups = set(), {}
    for i, row in enumerate(rows, 1):
        where = "第 %d 条" % i
        if not isinstance(row, dict):
            raise ValueError("%s 不是对象：账本每行必须是 JSON 对象" % where)
        cid = str(row.get("id") or "").strip()
        if not cid:
            fails.append((where, "C_NO_ID", "缺 id，无法引用"))
            continue
        if cid in seen_ids:
            fails.append((cid, "C_DUP_ID", "id %s 重复：同一个 id 只该有一行" % cid))
        seen_ids.add(cid)

        rule = norm_rule(row.get("rule"))
        if len(rule_key(rule)) < 4:
            fails.append((cid, "C_NO_RULE", "rule 太短，写清「不要做什么」"))
            continue

        layer = str(row.get("layer") or "").strip().lower()
        if layer not in LAYERS:
            fails.append((cid, "C_BAD_LAYER",
                          "layer=%r 不在 %s 里" % (layer, "/".join(LAYERS))))
            continue

        try:
            seen = int(row.get("seen", 1))
        except (TypeError, ValueError):
            fails.append((cid, "C_BAD_SEEN", "seen 必须是整数"))
            continue
        if seen < 1:
            fails.append((cid, "C_BAD_SEEN", "seen 至少是 1"))
            continue

        if layer != "human":
            ev = str(row.get("evidence") or "").strip()
            m = EVIDENCE_RE.search(ev)
            rid = (m.group(3) or "") if m else ""
            flake = (m.group(4) or "") if m else ""
            low_ev = ev.lower()
            tool = any(t in low_ev for t in TOOL_HINTS)
            prefixed = (rid.startswith(RULE_ID_PREFIX) or "/" in rid
                        or bool(flake) or tool)
            ok = bool(m and (m.group(1) or m.group(2) or prefixed)) or (
                tool and len(ev) >= MIN_RULE_ID)
            if not ok:
                fails.append((cid, "C_NO_EVIDENCE",
                              "layer=%s 但 evidence=%r 不是可定位的东西："
                              "写 文件:行号、AGENTS.md#Lx-Ly、或带工具名的规则 id"
                              "（eslint max-len / no-console / E501）" % (layer, ev)))

        groups.setdefault(rule_key(rule), []).append(
            {"id": cid, "rule": rule, "layer": layer, "seen": seen,
             "why_not": str(row.get("why_not") or "").strip(),
             "recheck_by": str(row.get("recheck_by") or "").strip(),
             "date": str(row.get("date") or "").strip()})

    for key, items in groups.items():
        items.sort(key=lambda x: LAYERS.index(x["layer"]))
        best = items[0]
        seen_max = max(i["seen"] for i in items)
        by_layer = {}
        for it in items:
            by_layer.setdefault(it["layer"], []).append(it)
        for lay, group in by_layer.items():
            for extra in group[1:]:
                fails.append((extra["id"], "C_DUP_RULE",
                              "「%s」在 %s 层有两行（%s 与 %s）：同一条纠正只留一行，"
                              "又犯一次请用 --bump"
                              % (best["rule"], lay, group[0]["id"], extra["id"])))
        for extra in items[1:]:
            if extra["layer"] == best["layer"]:
                continue
            notes.append((extra["id"], "superseded",
                          "「%s」已由 %s 上移到 %s" % (extra["rule"], best["id"], best["layer"])))
        if best["layer"] == "human" and seen_max >= 2:
            why, recheck = best["why_not"], best["recheck_by"]
            if not why:
                fails.append((best["id"], "C_NOT_PROMOTED",
                              "「%s」已出现 %d 次，还靠人审。上移到 code/static/prose，"
                              "或写 why_not + recheck_by" % (best["rule"], seen_max)))
            else:
                lowered = why.lower()
                if any(w in lowered for w in STALL_WORDS):
                    fails.append((best["id"], "C_STALLED",
                                  "why_not=%r 里有拖延词：写清为什么编不成约束" % why))
                elif len(why) < MIN_WHY_NOT:
                    fails.append((best["id"], "C_THIN_WHY",
                                  "why_not 只有 %d 字（要 ≥%d）：一个词不是理由"
                                  % (len(why), MIN_WHY_NOT)))
                elif not _valid_date(recheck):
                    fails.append((best["id"], "C_RECHECK_DUE",
                                  "recheck_by=%r 不是合法日期（YYYY-MM-DD）" % recheck))
                elif recheck <= today:
                    fails.append((best["id"], "C_RECHECK_DUE",
                                  "recheck_by=%s 已到期：复查，要么上移要么重新说明"
                                  % recheck))
                elif _too_far(recheck, today):
                    fails.append((best["id"], "C_RECHECK_TOO_FAR",
                                  "recheck_by=%s 超过 %d 天：复查日期不能当永久豁免"
                                  % (recheck, RECHECK_MAX_DAYS)))
                else:
                    notes.append((best["id"], "accepted",
                                  "「%s」不上移：%s（%s 复查）" % (best["rule"], why, recheck)))

    for items in groups.values():
        counts[items[0]["layer"]] += 1
    accepted_count = sum(1 for n in notes if n[1] == "accepted")
    if accepted_count:
        warns.append(("-", "C_ACCEPTED_EXCEPTIONS",
                      "%d 条纠正挂着例外：读一遍它们的复查日期" % accepted_count))
    total = sum(counts.values())
    human_share = counts["human"] / total if total else 1.0
    if human_share > 0.5 and total >= 5:
        warns.append(("-", "C_HUMAN_HEAVY",
                      "人审兜了 %.0f%% 的纠正（%d/%d）：先把出现过的挑出来上移"
                      % (human_share * 100, counts["human"], total)))

    stats = {"rows": len(rows), "rules": total, "by_layer": counts,
             "human_share": round(human_share, 3),
             "accepted": sum(1 for n in notes if n[1] == "accepted"),
             "superseded": sum(1 for n in notes if n[1] == "superseded")}
    return fails, warns, stats, notes


LONG_WHY = "客户侧节奏由客户定，写不成代码约束；每次发布前由客户经理在群里确认窗口，我负责记录结果。"

SELF_CASES = [
    ("工具名加短规则", [
        {"id": "c9", "rule": "行宽限制", "layer": "static", "evidence": "eslint eqeqeq", "seen": 3},
    ], "PASS"),
    ("全部合规", [
        {"id": "c1", "rule": "不要用 any 逃类型", "layer": "code", "evidence": "src/types.ts:1", "seen": 5},
        {"id": "c2", "rule": "不要提交调试日志", "layer": "static", "evidence": "eslint no-console", "seen": 3},
    ], "PASS"),
    ("重复纠正仍靠人审", [
        {"id": "c1", "rule": "不要用 any 逃类型", "layer": "human", "seen": 3},
    ], "FAIL"),
    ("一次性人审", [
        {"id": "c1", "rule": "这个改动先别发", "layer": "human", "seen": 1},
    ], "PASS"),
    ("上移但没有证据", [
        {"id": "c1", "rule": "不要用 any 逃类型", "layer": "static", "evidence": "aaaaaaaa", "seen": 2},
    ], "FAIL"),
    ("非法层次", [
        {"id": "c1", "rule": "不要用 any 逃类型", "layer": "review", "evidence": "a.ts:1", "seen": 2},
    ], "FAIL"),
    ("写了不能上移的理由", [
        {"id": "c1", "rule": "发布前先跟客户确认", "layer": "human", "seen": 4,
         "why_not": "客户侧节奏由客户定，写不成代码约束；每次发布前由客户经理在群里确认窗口，我负责记录结果。", "recheck_by": "2027-01-01"},
    ], "PASS_WARN"),
    ("seen 最大值才算数", [
        {"id": "c1", "rule": "不要用 any 逃类型", "layer": "human", "seen": 1},
        {"id": "c2", "rule": "不要用任何 any 逃类型", "layer": "human", "seen": 5},
    ], "FAIL"),
    ("同一层写了两行", [
        {"id": "c1", "rule": "不要用 any 逃类型", "layer": "human", "seen": 1},
        {"id": "c2", "rule": "不要用 any 逃类型", "layer": "human", "seen": 2},
    ], "FAIL"),
    ("理由只有两个字", [
        {"id": "c1", "rule": "发布前先跟客户确认", "layer": "human", "seen": 4,
         "why_not": "懒", "recheck_by": "2099-01-01"},
    ], "FAIL"),
    ("复查日期太远", [
        {"id": "c1", "rule": "发布前先跟客户确认", "layer": "human", "seen": 4,
         "why_not": LONG_WHY, "recheck_by": "2099-01-01"},
    ], "FAIL"),
    ("理由带拖延词", [
        {"id": "c1", "rule": "发布前先跟客户确认", "layer": "human", "seen": 4,
         "why_not": "以后再上移好了，客户那边先这样，反正也就一年几次", "recheck_by": "2027-01-01"},
    ], "FAIL"),
    ("复查日期已过", [
        {"id": "c1", "rule": "发布前先跟客户确认", "layer": "human", "seen": 4,
         "why_not": LONG_WHY, "recheck_by": "2020-01-01"},
    ], "FAIL"),
    ("复查日期写错", [
        {"id": "c1", "rule": "发布前先跟客户确认", "layer": "human", "seen": 4,
         "why_not": LONG_WHY, "recheck_by": "2026-13-45"},
    ], "FAIL"),
    ("缺 id", [
        {"rule": "不要用 any 逃类型", "layer": "code", "evidence": "a.ts:9", "seen": 2},
    ], "FAIL"),
    ("空账本", [], "PASS_WARN"),
    ("行不是对象", [["c1"]], "ERROR"),
]

GOOD_ROWS = [
    {"id": "c01", "rule": "不要用 any 逃类型", "layer": "human", "seen": 1},
    {"id": "c02", "rule": "不要用 any 逃类型", "layer": "code",
     "evidence": "src/types/index.ts:42", "seen": 4},
    {"id": "c03", "rule": "提交前清掉 console.log", "layer": "static",
     "evidence": "eslint no-console", "seen": 3},
]


def self_test():
    bad = 0
    for name, rows, expect in SELF_CASES:
        try:
            fails, warns, stats, notes = check(rows, today="2026-11-21")
            got = "FAIL" if fails else ("PASS_WARN" if warns else "PASS")
        except ValueError:
            got = "ERROR"
        ok = got == expect
        bad += 0 if ok else 1
        print("%s %-20s expect=%-5s got=%s" % ("ok  " if ok else "FAIL", name, expect, got))
    # 同一句 rule 出现两次、其中一次已上移：不能 FAIL，要标 superseded
    fails, warns, stats, notes = check(GOOD_ROWS, today="2026-11-21")
    ok = not fails and stats["superseded"] == 1 and stats["by_layer"]["human"] == 0
    bad += 0 if ok else 1
    print("%s %-20s expect=superseded got=%s" %
          ("ok  " if ok else "FAIL", "上移后旧记录", "superseded" if ok else "not"))
    # 重复 id
    fails, *_ = check([
        {"id": "d", "rule": "不要用 any 逃类型", "layer": "code", "evidence": "a.ts:1"},
        {"id": "d", "rule": "不要提交调试日志", "layer": "code", "evidence": "b.ts:2"},
    ], today="2026-11-21")
    ok = any(code == "C_DUP_ID" for _, code, _ in fails)
    bad += 0 if ok else 1
    print("%s %-20s expect=DUP_ID" % ("ok  " if ok else "FAIL", "重复 id"))
    # 失败码必须对得上：日期用例要真的走到 C_RECHECK_*
    for rid, code in (("c1", "C_RECHECK_TOO_FAR"), ("c2", "C_RECHECK_DUE")):
        rows = [{"id": "c1", "rule": "发布前先跟客户确认", "layer": "human", "seen": 4,
                 "why_not": "客户侧节奏由客户定，写不成代码约束；每次发布前由客户经理确认，我记录。",
                 "recheck_by": "2099-01-01"}]
        if code == "C_RECHECK_DUE":
            rows = [{"id": "c2", "rule": "发布前先跟财务确认窗口", "layer": "human", "seen": 4,
                     "why_not": "客户侧节奏由客户定，写不成代码约束；每次发布前由客户经理确认，我记录。",
                     "recheck_by": "2020-01-01"}]
        f, _, _, _ = check(rows, today="2026-11-21")
        ok = any(c == code for _, c, _ in f)
        bad += 0 if ok else 1
        print("%s %-20s expect=%s" % ("ok  " if ok else "FAIL", "失败码：" + code, code))
    print("SELFTEST %s cases=%d" % ("PASS" if not bad else "FAIL", len(SELF_CASES) + 3))
    return 0 if not bad else 1


def read_rows(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError("第 %d 行不是 JSON：%s" % (n, exc))
    return rows


def bump(path, cid):
    with open(path, encoding="utf-8-sig") as fh:
        raw_lines = fh.read().splitlines()
    rows = []
    for line in raw_lines:
        s2 = line.strip()
        if not s2 or s2.startswith("#"):
            continue
        rows.append(json.loads(s2))
    hit, seen = 0, 0
    for row in rows:
        if isinstance(row, dict) and str(row.get("id")) == cid:
            row["seen"] = int(row.get("seen", 1)) + 1
            seen = row["seen"]
            hit += 1
    if not hit:
        print("ERROR 账本里没有 id=%s" % cid)
        return 2
    kept = [ln for ln in raw_lines
            if not ln.strip() or ln.strip().startswith("#")]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for ln in kept:
            fh.write(ln + "\n")
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("OK %s seen=%d（记了一次，跑一次检查看要不要上移）" % (cid, seen))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ledger", nargs="?")
    ap.add_argument("--bump", default="", help="把某个 id 的 seen 加一并写回")
    ap.add_argument("--today", default="", help="用于判复查日期（默认今天）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="有 FAIL 也返回 0")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if not args.ledger:
        ap.error("需要账本路径")

    try:
        if args.bump:
            return bump(args.ledger, args.bump)
        rows = read_rows(args.ledger)
    except OSError as exc:
        print("ERROR 读不到 %s：%s" % (args.ledger, exc))
        return 2
    except ValueError as exc:
        print("ERROR %s" % exc)
        return 2

    try:
        fails, warns, stats, notes = check(rows, args.today or None)
    except ValueError as exc:
        print("ERROR %s" % exc)
        return 2

    if args.json:
        print(json.dumps({
            "fails": [{"id": i, "code": c, "msg": m} for i, c, m in fails],
            "warns": [{"id": i, "code": c, "msg": m} for i, c, m in warns],
            "notes": [{"id": i, "kind": k, "msg": m} for i, k, m in notes],
            "stats": stats}, ensure_ascii=False, indent=2))
    else:
        print("纠正 %d 行 / %d 条规则  人审占比 %.0f%%  上移后作废 %d  例外 %d"
              % (stats["rows"], stats["rules"], stats["human_share"] * 100,
                 stats["superseded"], stats["accepted"]))
        for layer in LAYERS:
            print("  %-6s %d" % (layer, stats["by_layer"][layer]))
        for i, c, m in fails:
            print("FAIL %-8s %s" % (i, m))
        for i, c, m in warns:
            print("WARN %-8s %s" % (i, m))
        for i, k, m in notes:
            print("%-4s %-8s %s" % ("OK" if k == "accepted" else "--", i, m))
        if not fails and stats["rules"] == 0:
            print("EMPTY 账本里还没有任何纠正：这不算通过，也不算失败")
        elif not fails:
            print("PASS 没有该上移却没上移的纠正")
    if fails and not args.strict:
        return 1
    if stats["rules"] == 0:
        return 3                      # 没东西可核，不等于通过
    return 0


if __name__ == "__main__":
    sys.exit(main())
