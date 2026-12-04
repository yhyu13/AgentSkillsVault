#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""动作表闸门：检查 plan-12m.md 是不是一张能验收的表，而不是一张愿望清单。

拦九项：六个 ★ 报错（退出码 1），三个 ☆ 只警告：
  ★ 1. 季度不全（必须四段，每段至少一条动作）
  ★ 2. 动作没有验收标准（"提升能力""多学习"这种无法判定做没做）
  ★ 3. 动作是纯愿望句（命中愿望词表就报错，不看有没有数字）
  ★ 4. 动作没有回指 taskmap 的任务 id（复盘类动作全表最多豁免一条）
  ★ 5. 引用了 taskmap 里不存在的任务 id
  ★ 6. 出现 taskmap 里没有的数字（编造比例、编造年限；百分比不吃期限白名单）
  ☆ 7. 全部动作都投在需求收缩（demand=dilutes）的任务上——只防守不进攻
  ☆ 8. 全表没有一条投进攻（demand 为 expands 或 stable）
  ☆ 9. 绝对化判断没有口径词

用法
  python check_taskmap.py plan-12m.md taskmap.json
  python check_taskmap.py --selftest
"""

import argparse
import json
import re
import sys
from pathlib import Path

QUARTER_RE = re.compile(r"^#{2,4}\s*(Q[1-4]|[一二三四]季度)", re.M)
ACTION_RE = re.compile(r"^\s*[-*]\s+(.+)$", re.M)
ID_RE = re.compile(r"\bt\d{2}\b")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")
# 可判定的动作：有产物、有日期、有频次、有可数指标
# 可判定的动作 = 有数量 + 有动词。两个条件都要。
# 单字（个/条/次/周/月）只是「有数量」的下限，真正的拦截靠 VERIFIABLE_VERB；
# 想靠「多关注行业」这类纯愿望句过闸，两关都过不了。
VERIFIABLE_NUM = re.compile(r"\d|百分之|周|月|季度|次|份|个|条|页|篇|人份|笔")
VERIFIABLE_VERB = re.compile(
    r"交付|产出|上线|发出|发布|完成|拿到|跑通|签下|复盘|提交|新建|测试|改写|"
    r"录|写出|拆解|定稿|回收|定盘|落地|交出|覆盖|列出|采用")
VAGUE = ("提升能力", "多学习", "努力学习", "持续关注", "加强", "深耕",
         "打造个人品牌", "拥抱变化", "保持敏感", "拓展视野")
ABS_WORDS = ("一定", "必然", "绝不会", "根本不可能", "保证", "唯一")
SCOPE_WORDS = ("讲者", "自述", "案例", "估计", "样本", "推断", "未验证")
# 收尾复盘类动作针对全表，不必回指单个任务。全表最多允许一条，且必须自己带可数指标。
REVIEW_RE = re.compile(r"复盘|总结|回看|定盘|决策|收官")
MAX_REVIEW_ACTIONS = 1


def load_ids(taskmap_path):
    doc = json.loads(Path(taskmap_path).read_text(encoding="utf-8"))
    out = {}
    for i, t in enumerate(doc.get("tasks") or [], 1):
        tid = t.get("id") or f"t{i:02d}"
        out[tid] = {"demand": t.get("demand"), "name": t.get("name") or ""}
    return doc, out


def allowed_numbers(doc):
    """taskmap 里出现过的数字，加上动作表里合法的期限数字（1/3/4/6/12/24/36/52 等）。"""
    blob = json.dumps(doc, ensure_ascii=False)
    nums = set(NUM_RE.findall(blob))
    nums |= {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10",
             "11", "12", "13", "15", "16", "18", "20", "24", "26", "30",
             "36", "40", "48", "52", "90"}
    return nums


def check(plan_text, doc, ids):
    errors, warns = [], []
    blocks = re.split(r"(?=^#{2,4}\s*(?:Q[1-4]|[一二三四]季度))", plan_text, flags=re.M)
    quarters = [b for b in blocks if QUARTER_RE.match(b)]
    if len(quarters) < 4:
        errors.append(f"只找到 {len(quarters)} 个季度段，动作表必须四段齐全")

    actions = []
    for q in quarters:
        head = q.splitlines()[0].strip()
        acts = [m.group(1).strip() for m in ACTION_RE.finditer(q)]
        acts = [a for a in acts if a]
        if not acts:
            errors.append(f"{head}: 没有动作")
        for a in acts:
            actions.append({"quarter": head, "text": a})

    if not actions:
        errors.append("整张表没有任何动作行")

    review_like = [a for a in actions
                   if not ID_RE.findall(a["text"]) and REVIEW_RE.search(a["text"])]
    stray = [a for a in actions
             if not ID_RE.findall(a["text"]) and a not in review_like]
    if len(review_like) > MAX_REVIEW_ACTIONS:
        errors.append(f"有 {len(review_like)} 条不回指任务的复盘类动作：最多一条，"
                      "否则整张表都可以写成'复盘'逃过检查")

    for a in actions:
        refs = ID_RE.findall(a["text"])
        if not refs and a in stray:
            errors.append(f"{a['quarter']}: 动作没有回指任务 id（t01 这种）：{a['text'][:40]}")
        for r in refs:
            if r not in ids:
                errors.append(f"{a['quarter']}: 引用了不存在的任务 {r}")
        if not (VERIFIABLE_NUM.search(a["text"]) and VERIFIABLE_VERB.search(a["text"])):
            errors.append(f"{a['quarter']}: 动作无法验收（要同时有数量和动词）：{a['text'][:40]}")
        if any(v in a["text"] for v in VAGUE):
            errors.append(f"{a['quarter']}: 动作是愿望不是动作：{a['text'][:40]}")

    refd = {r for a in actions for r in ID_RE.findall(a["text"])}
    if refd and ids:
        shrinking = [r for r in refd if ids.get(r, {}).get("demand") == "dilutes"]
        if len(shrinking) == len(refd):
            warns.append("所有动作都投在需求收缩的任务上：这是在给下沉的船补洞，"
                         "至少留一条动作投到护城河或被放大的那一端")
        if not any(ids.get(r, {}).get("demand") in ("expands", "stable") for r in refd):
            warns.append("没有一条动作投向需求扩张或稳定的任务：只防守不进攻")

    allow = allowed_numbers(doc)
    # 期限类数字（1..52、90）是一张固定白名单，但没有单位约束，所以「9%」会
    # 因为 9 在白名单里而免检通过。百分比必须比到 taskmap，不能吃白名单。
    doc_nums = set(NUM_RE.findall(json.dumps(doc, ensure_ascii=False)))
    for a in actions:
        for n in NUM_RE.findall(a["text"]):
            if n not in allow:
                errors.append(f"{a['quarter']}: 数字 {n} 在 taskmap 里找不到出处：{a['text'][:40]}")
        for pct in re.findall(r"(\d+(?:\.\d+)?)\s*[%％]", a["text"]):
            if pct not in doc_nums:
                errors.append(f"{a['quarter']}: 百分比 {pct}% 在 taskmap 里找不到出处"
                              "（百分比不吃期限数字白名单）：" + a["text"][:40])

    for w in ABS_WORDS:
        for m in re.finditer(w, plan_text):
            line = plan_text[max(0, m.start() - 40): m.start() + 40]
            if not any(s in line for s in SCOPE_WORDS):
                warns.append(f"绝对化判断没有口径：…{line.strip()[:50]}…")
                break

    return {"errors": errors, "warns": warns, "actions": len(actions),
            "quarters": len(quarters)}


def selftest():
    ok, fail = 0, []

    def expect(name, cond):
        nonlocal ok
        if cond:
            ok += 1
        else:
            fail.append(name)

    doc = {"tasks": [
        {"id": "t01", "name": "读片", "demand": "stable"},
        {"id": "t02", "name": "标准化答疑", "demand": "dilutes"},
        {"id": "t03", "name": "与家属沟通", "demand": "expands"},
    ] * 3}
    ids = {t["id"]: {"demand": t["demand"], "name": t["name"]} for t in doc["tasks"]}
    good = """## Q1 收口
- 交付 3 份 t02 任务的判断标准清单，4 月前发出
## Q2 试水
- 完成 2 次 t03 沟通复盘，每次留录音与分析
## Q3 换边
- 上线 1 个 t01 辅助工具，拿到 5 份使用回执
## Q4 定盘
- 出 1 份 12 个月结果复盘，含 4 个季度的对比
"""
    r = check(good, doc, ids)
    expect("正例：完整动作表零错误", not r["errors"])

    r = check("## Q1\n- 想办法提升能力\n", doc, ids)
    expect("负例：缺季度报错", any("四段齐全" in e for e in r["errors"]))
    expect("负例：愿望式动作报错", any("无法验收" in e for e in r["errors"]))

    r = check(good.replace("t02 任务的判断标准清单", "判断标准清单"), doc, ids)
    expect("负例：动作缺任务 id 报错",
           any("没有回指任务 id" in e for e in r["errors"]))

    r = check(good.replace("t02 任务", "t99 任务"), doc, ids)
    expect("负例：引用不存在的任务",
           any("不存在的任务 t99" in e for e in r["errors"]))

    r = check(good.replace("4 月前发出", "4 月前发出，覆盖 73% 场景"), doc, ids)
    expect("负例：编造的数字被拦",
           any("73" in e and "找不到出处" in e for e in r["errors"]))

    # 个位数百分比不能靠期限白名单免检
    r = check(good.replace("4 月前发出", "4 月前发出，提升 9% 转化"), doc, ids)
    expect("负例：个位数百分比也要出处",
           any("百分比 9%" in e for e in r["errors"]))
    expect("正例：taskmap 里有的百分比放行",
           not any("百分比" in e for e in check(
               good.replace("4 月前发出", "4 月前发出，覆盖 73% 场景"),
               {**doc, "tasks": doc["tasks"] + [{"id": "t04", "name": "73%", "demand": "stable"}]},
               ids)["errors"]))

    only_shrink = good.replace("t03 沟通复盘", "t02 沟通复盘").replace(
        "t01 辅助工具", "t02 辅助工具").replace("t02 任务的判断标准清单", "t02 判断标准清单")
    r = check(only_shrink, doc, ids)
    expect("警告：全投在收缩任务上",
           any("下沉的船" in w for w in r["warns"]))

    r = check(good + "\n这条一定有效。\n", doc, ids)
    expect("警告：绝对化无口径",
           any("口径" in w for w in r["warns"]))

    # 「全表都写成复盘」是本闸门的卖点之一，必须有负例证明它真的拦得住
    spam = """## Q1 收口
- 复盘第一季度
## Q2 试水
- 复盘第二季度
## Q3 换边
- 复盘第三季度
## Q4 定盘
- 复盘第四季度
"""
    r = check(spam, doc, ids)
    expect("负例：全表都写复盘逃检查",
           any("逃过检查" in e for e in r["errors"]))

    print(f"SELFTEST {'PASS' if not fail else 'FAIL'}  {ok}/{ok + len(fail)}")
    for f in fail:
        print("  FAIL:", f)
    return 0 if not fail else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan", nargs="?")
    ap.add_argument("taskmap", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.plan and a.taskmap):
        ap.error("需要 plan-12m.md 与 taskmap.json，或用 --selftest")
    doc, ids = load_ids(a.taskmap)
    text = Path(a.plan).read_text(encoding="utf-8")
    res = check(text, doc, ids)
    for e in res["errors"]:
        print("ERROR:", e)
    for w in res["warns"]:
        print("WARN :", w)
    print(f"动作 {res['actions']} 条 / 季度 {res['quarters']} 个 / "
          f"错误 {len(res['errors'])} / 警告 {len(res['warns'])}")
    print("PASS" if not res["errors"] else "FAIL")
    return 1 if res["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
