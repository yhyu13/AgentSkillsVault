#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务替代性审计：把 taskmap.json 算成一张判定表。

判断的是**任务**，不是职业。规则来自 Brynjolfsson 访谈里两个分开的机制：

  automation    = 这个任务能不能被机器接手（可复制性）
  demand        = 这个任务所在的需求，在成本打下来以后会不会变大
  verdict       = automation × demand 六格（四格 + 栅栏带 + 缩水护城河）

把两个机制合成一个"风险分"是这套方法最贵的错法。原片里的例子：有人在 2017 年就说
深度学习读片已超过人类（讲者转述，不是已核实现状），而到 2026 年这个岗位的薪酬仍然可以
——因为需求稳定、任务有二十六项。分不开就只会得出"越容易被替代越完蛋"这种口号。

用法
  python audit_tasks.py taskmap.json                 # 打表
  python audit_tasks.py taskmap.json --json          # 机器可读
  python audit_tasks.py --selftest                   # 自检，退出码 0 才算可用
"""

import argparse
import json
import re
import sys
from pathlib import Path

LEVEL = {"high": 1.0, "medium": 0.5, "low": 0.0}
LEVELS = tuple(LEVEL)
DEMANDS = ("expands", "stable", "dilutes", "unknown")

# 权重固定写死：改权重就改变结论，必须改版本号并在 references/method.md 记账。
W = {"digit": 0.40, "reuse": 0.30, "onsite": 0.15, "liability": 0.15}

ABS_WORDS = ("一定", "必然", "根本不可能", "绝不会", "保证", "唯一", "永远")
SCOPE_WORDS = ("讲者", "自述", "案例", "估计", "未验证", "样本", "推断")


def score_task(t):
    """返回 (automation 0..1, 明细 dict)。缺字段直接抛，不默认填充。"""
    digit = LEVEL[t["digitizable"]]
    reuse = LEVEL[t["reuse"]]
    # 现场性反向：必须到场的任务，机器越难接
    onsite = 0.0 if t["onsite"] else 1.0
    # 责任反向：出错要人签字背锅的任务，机器越难整块接走
    liability = {"high": 0.2, "medium": 0.6, "low": 1.0}[t["liability"]]
    auto = (W["digit"] * digit + W["reuse"] * reuse
            + W["onsite"] * onsite + W["liability"] * liability)
    return auto, {"digit": digit, "reuse": reuse,
                  "onsite": onsite, "liability": liability}


def verdict(auto, demand):
    """六种判定。两个机制分开，fence 带在 0.50–0.60 之间。

    单条硬条件不够：权重 0.40/0.30 全给 high 时，仅 onsite=true 得 0.85、
    仅 liability=high 得 0.88，两条都在 0.60 以上。护城河几乎总是需要「输入不可
    数字化」或「输出不可复用」之一成立，再叠加现场或签字。
    这是公式的算术结果，所以写进代码，不靠人记。
    """
    if 0.50 <= auto < 0.60:
        return "undecided"           # fence band：只能写待定
    if auto >= 0.60:                 # 栅栏带已排除，到这里就是 ≥0.60
        return {"expands": "amplified",
                "stable": "compressed",
                "dilutes": "taken",
                "unknown": "undecided"}[demand]
    # auto < 0.50：接不走的一侧，能不能叫护城河还看需求的方向
    return {"expands": "moat",
            "stable": "moat",
            "dilutes": "eroding",     # 守得住，但脚下的地在缩
            "unknown": "undecided"}[demand]


VERDICT_ZH = {
    "taken": "整块拿走",
    "compressed": "被压缩",
    "amplified": "被放大",
    "moat": "护城河",
    "eroding": "缩水护城河",
    "undecided": "待定",
}


def audit(doc):
    errors, warns = [], []
    tasks = doc.get("tasks") or []
    subject = doc.get("subject") or {}

    if not subject.get("occupation") and not subject.get("business"):
        errors.append("subject 缺 occupation 或 business：没有审计对象，表格没有主语")

    if len(tasks) < 8:
        errors.append(f"只有 {len(tasks)} 条任务：少于 8 条基本是把职业当成了单位，"
                      "切到任务层再算")
    if len(tasks) > 40:
        warns.append(f"{len(tasks)} 条任务：超过 40 条通常切太碎，把下一步动作也当成了任务")

    seen = set()
    rows = []
    for i, t in enumerate(tasks, 1):
        # 每行的错误先攒在本地 te 里，循环末尾再并入 errors。
        # 以前判断「本行有没有错」靠 startswith(tid + ":") 去扫全局 errors：
        # ① 第一条错之后所有后续任务都不进判定表 ② id 里含冒号或前缀相同时会误伤。
        te = []
        tid = (t.get("id") or f"t{i:02d}").strip()
        if not tid:
            tid = f"t{i:02d}"
        if tid in seen:
            te.append(f"{tid}: id 重复")
        if not re.fullmatch(r"t\d{2}", tid):
            warns.append(f"{tid}: id 不是 t01 这种 t+两位数字的格式。"
                         "check_taskmap.py 只认这个格式，plan 里写别的 id 会被判「回指不到任务」")
        seen.add(tid)
        for k in ("name", "artifact", "accepts"):
            if not (t.get(k) or "").strip():
                te.append(f"{tid}: 缺 {k}"
                          + ("（写不出验收人说明这是角色，不是任务）"
                             if k == "accepts" else ""))
        for k, ok in (("digitizable", LEVELS), ("reuse", LEVELS)):
            if t.get(k) not in ok:
                te.append(f"{tid}: {k}={t.get(k)!r} 不在 {ok}")
        if not isinstance(t.get("onsite"), bool):
            te.append(f"{tid}: onsite 必须是 true/false")
        if t.get("liability") not in ("high", "medium", "low"):
            te.append(f"{tid}: liability 必须是 high/medium/low")
        if t.get("demand") not in DEMANDS:
            te.append(f"{tid}: demand={t.get('demand')!r} 不在 {DEMANDS}")
        ev = (t.get("evidence") or "").strip()
        if not ev:
            te.append(f"{tid}: 缺 evidence：没有出处的判定就是意见")
        elif any(w in ev for w in ABS_WORDS) and not any(s in ev for s in SCOPE_WORDS):
            warns.append(f"{tid}: evidence 里有绝对化判断却没写口径（讲者/自述/估计）")

        if te:
            errors.extend(te)
            continue
        auto, parts = score_task(t)
        auto_verdict = verdict(auto, t["demand"])
        # override 是个显式自救口：公式算不出但人看出该行是护城河时用。
        # 它不会隐藏原分：audit.md 同时打原始分、原始判定与 override 值。
        # 理由不是可选的：没有 override_reason 的 override 不成立。
        raw_ov = t.get("override")
        raw_reason = t.get("override_reason")
        # 给 true / 123 这类非字符串时，直接 .strip() 会抛 AttributeError，
        # 用户看到的是一屏 traceback 而不是「这里写错了」。先判类型。
        bad_type = [k for k, v in (("override", raw_ov), ("override_reason", raw_reason))
                    if v is not None and not isinstance(v, str)]
        if bad_type:
            errors.append(f"{tid}: {'、'.join(bad_type)} 必须是字符串——"
                          "给 true/123 这类值不会当成合法理由")
            continue
        ov = (raw_ov or "").strip()
        reason = (raw_reason or "").strip()
        if ov:
            if ov not in VERDICT_ZH:
                te.append(f"{tid}: override={ov!r} 不在 {tuple(VERDICT_ZH)}")
            if len(reason) < 8:
                te.append(f"{tid}: 用了 override 却没写 override_reason"
                          "（至少 8 字）：手改必须留理由，否则原分就白算了")
            if ov == auto_verdict:
                te.append(f"{tid}: override={ov} 与算出来的判定相同，这条 override 是多余的")
            # override 的合法范围只有一处：算出来是 compressed / amplified 的行，
            # 因为「客户就是要人来做」这类制度原因改判 moat。
            # 栅栏带（0.50–0.60）按定义只能待定；需求收缩或判不出来时，
            # 结论的方向由 demand 决定，不是由人的意愿决定。这两处都不许 override。
            if 0.50 <= auto < 0.60:
                te.append(f"{tid}: 可接手度 {auto:.2f} 落在栅栏带（0.50–0.60），"
                          "按定义只能写待定，不能用 override 改成别的判定")
            if t["demand"] in ("dilutes", "unknown"):
                te.append(f"{tid}: demand={t['demand']}，判定方向由需求决定，"
                          "不能用 override 改成 moat（要改就改 demand 并附证据）")
            # override 只有一个方向：把一行改成「更保守」的 moat。
            # 允许它写 taken/amplified 等于让人手写结论，那不是 override，是改答案。
            if ov != "moat":
                te.append(f"{tid}: override 只能写 \"moat\"（把一行改成更保守的判定）。"
                          f"写 {ov!r} 等于手写结论——那要改的是 demand 并附证据")
            v = ov if ov in VERDICT_ZH else auto_verdict
        elif reason:
            te.append(f"{tid}: 写了 override_reason 却没写 override")
            v = auto_verdict
        else:
            v = auto_verdict
        if te:
            errors.extend(te)
            continue
        rows.append({
            "id": tid, "name": t["name"], "artifact": t["artifact"],
            "accepts": t["accepts"],
            "automation": round(auto, 3), "demand": t["demand"],
            "verdict": v, "verdict_zh": VERDICT_ZH[v], "parts": parts,
            "auto_verdict": auto_verdict, "override": ov, "reason": reason,
            "evidence": ev,
        })

    if rows:
        high = [r for r in rows if r["automation"] >= 0.9]
        if len(high) == len(rows):
            errors.append("每条任务的 automation 都 ≥0.9：要么切片失败，要么在自我安慰。"
                          "真实岗位总有协调、签字、关系、临场判断的活")
        low = [r for r in rows if r["automation"] < 0.1]
        if len(low) == len(rows):
            warns.append("每条任务的 automation 都 <0.1：多半没有诚实评估，"
                         "或者把'我做的事'和'我做的事里不可替代的部分'搞混了")
        demand_set = {r["demand"] for r in rows}
        if "unknown" in demand_set:
            warns.append("有任务标了 demand=unknown：这些行只能写成待定，"
                         "不要把待定包装成结论")
        dil = [r for r in rows if r["demand"] == "dilutes"]
        # 收缩任务的判定只可能是 taken / eroding / undecided 三种（dilutes 永远算不出 moat，
        # override 又被逐行拒）。所以这里真正要抓的是「不肯承认这块被拿走」——
        # 把收缩任务写成待定。按过半而不是按全部判，是因为按全部只要留一条就能静音。
        guarded = [r for r in dil if r["verdict"] in ("moat", "undecided")]
        if len(dil) >= 2 and len(guarded) * 2 > len(dil):
            warns.append(f"{len(dil)} 条需求收缩的任务里有 {len(guarded)} 条被判成"
                         "护城河或待定：这是最常见的自我安慰。"
                         "接不走不等于有价值——守得住一块正在缩小的地，也是在失去")
        if len(dil) == len(rows) and all(r["verdict"] == "taken" for r in rows):
            warns.append("需求全线收缩且任务全线被接手：这个岗位/生意在模型里不成立。"
                         "照实写，不要为了给出路硬造 moat")
        ovr = [r for r in rows if r["override"]]
        if ovr:
            warns.append("有 %d 行用了 override（%s）：这些行的判定不是算出来的。"
                         "交付时必须同时给出原始分、原判与 override_reason"
                         % (len(ovr), "、".join(r["id"] for r in ovr)))
        if len(ovr) > 2:
            warns.append(f"override 用了 {len(ovr)} 行（超过 2 行）：这张表的可信度要打问号。"
                         "如果一半的行都要手改，该回去重判 digitizable 与 reuse，而不是继续手改")

    order = {"taken": 0, "eroding": 1, "compressed": 2, "undecided": 3,
             "amplified": 4, "moat": 5}
    rows.sort(key=lambda r: (order[r["verdict"]], -r["automation"]))
    counts = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    total = len(rows) or 1
    moat_share = round(sum(1 for r in rows if r["verdict"] in ("moat", "amplified")) / total, 3)
    return {"rows": rows, "errors": errors, "warns": warns,
            "counts": counts, "moat_share": moat_share,
            "mean_automation": round(sum(r["automation"] for r in rows) / total, 3) if rows else 0.0}


def render(res, doc):
    subj = doc.get("subject") or {}
    who = subj.get("who") or "未署名"
    occ = subj.get("occupation") or subj.get("business") or "未填写"
    out = [f"# 任务替代性审计 · {occ}", "",
           f"对象：{who}　日期：{subj.get('as_of') or '未填写'}",
           f"任务数：{len(res['rows'])}　平均可接手度：{res['mean_automation']}　"
           f"护城河+放大占比：{res['moat_share']}", ""]
    out.append("| 任务 | 产出物 | 验收人 | 可接手 | 需求 | 判定 |")
    out.append("|---|---|---|---|---|---|")
    for r in res["rows"]:
        mark = ""
        if r.get("override"):
            mark = f"（手改：原判 {VERDICT_ZH[r['auto_verdict']]}、原分 {r['automation']:.2f}）"
        out.append(f"| {r['name']} | {r['artifact']} | {r['accepts']} | "
                   f"{r['automation']:.2f} | {r['demand']} | {r['verdict_zh']}{mark} |")
    out.append("")
    out.append("计数：" + "，".join(f"{VERDICT_ZH[k]} {v}" for k, v in
                                  sorted(res["counts"].items(), key=lambda kv: kv[0])))
    if res["errors"]:
        out.append("")
        out.append("## 错误（必须修）")
        out += [f"- {e}" for e in res["errors"]]
    if res["warns"]:
        out.append("")
        out.append("## 警告（写进交付的'仍未验证'）")
        out += [f"- {w}" for w in res["warns"]]
    return "\n".join(out)


# ---------------------------------------------------------------- selftest

def selftest():
    """一正多负。负例全部来自真实误判或评审当场抓到的绕过，不是凑数的字符串。

    条数以最后一行为准：改动判定逻辑时同步改这里，否则自检比代码落后，
    这正是第 4 轮评审抓到的「verified.md 条数滞后」的同一种病。
    """
    ok = 0
    fail = []

    def base(**kw):
        t = {"id": "t01", "name": "读片", "artifact": "影像报告", "accepts": "主治医师",
             "digitizable": "high", "reuse": "high", "onsite": False,
             "liability": "high", "demand": "stable", "evidence": "[02:16] 原片 自述"}
        t.update(kw)
        return t

    def doc(tasks, **subj):
        s = {"who": "测试", "occupation": "测试岗", "as_of": "2026-11-21"}
        s.update(subj)
        return {"subject": s, "tasks": tasks}

    def expect(name, cond):
        nonlocal ok
        if cond:
            ok += 1
        else:
            fail.append(name)

    eight = [base(id=f"t{i:02d}") for i in range(1, 9)]

    r = audit(doc(eight))
    expect("正例：八条任务无错", not r["errors"])
    # 读片 0.88 落在 0.50–0.60 之外，需求稳定 → 被压缩。原片正是这个结论：
    # 读片被接手，岗位靠其余任务活着。写成 moat 就复现了最常见的误判。
    expect("正例：读片可接手+需求稳定 → 被压缩",
           r["rows"][0]["verdict"] == "compressed")
    r = audit(doc(eight[:7] + [base(id="t08", name="与病人谈坏消息",
                                    digitizable="low", reuse="low",
                                    onsite=True, liability="high")]))
    expect("正例：现场+责任任务 → 护城河",
           any(x["verdict"] == "moat" for x in r["rows"]))
    # 单条硬条件不够：只 onsite 硬、其余全 high → 0.85，仍会被接手
    r = audit(doc(eight[:7] + [base(id="t08", name="仅需到现场",
                                    digitizable="high", reuse="high",
                                    onsite=True, liability="medium")]))
    expect("正例：单条现场硬条件算不出护城河",
           not any(x["verdict"] == "moat" for x in r["rows"]))

    r = audit(doc(eight[:7]))
    expect("负例：少于八条报错", any("少于 8 条" in e for e in r["errors"]))

    t = base(); t["accepts"] = ""
    r = audit(doc(eight[:7] + [t]))
    expect("负例：缺验收人报错", any("缺 accepts" in e for e in r["errors"]))

    t = base(demand="grows")
    r = audit(doc(eight[:7] + [t]))
    expect("负例：非法 demand 报错", any("不在 ('expands'" in e for e in r["errors"]))

    t = base(evidence="")
    r = audit(doc(eight[:7] + [t]))
    expect("负例：缺 evidence 报错", any("缺 evidence" in e for e in r["errors"]))

    t = base(evidence="这个东西一定没人能替代")
    r = audit(doc(eight[:7] + [t]))
    expect("负例：绝对化无口径报警告",
           any("绝对化" in w for w in r["warns"]))
    t = base(evidence="讲者自述：这套流程一定没人能替代")
    r = audit(doc(eight[:7] + [t]))
    expect("正例：绝对化带口径放行",
           not any("绝对化" in w for w in r["warns"]))

    allhigh = [base(id=f"t{i:02d}", digitizable="high", reuse="high",
                    onsite=False, liability="low") for i in range(1, 9)]
    r = audit(doc(allhigh))
    expect("负例：全线可接手 = 切片失败",
           any("切片失败" in e for e in r["errors"]))

    r = audit(doc([base(id=f"t{i:02d}", digitizable="low", reuse="low",
                        onsite=True, liability="high") for i in range(1, 9)]))
    expect("负例：全线不可接手报警告",
           any("<0.1" in w for w in r["warns"]))

    dil = [base(id=f"t{i:02d}", liability="low", demand="dilutes") for i in range(1, 9)]
    r = audit(doc(dil))
    expect("警告：全线收缩不硬造护城河",
           any("模型里不成立" in w for w in r["warns"]))
    expect("判定：需求收缩 → 整块拿走",
           all(x["verdict"] == "taken" for x in r["rows"]))

    # fence band 0.50–0.60 只能写待定，不看需求方向
    fence = [base(id=f"t{i:02d}", digitizable="medium", reuse="medium",
                  onsite=False, liability="medium") for i in range(1, 9)]
    r = audit(doc(fence))
    expect("正例：0.59 落在 fence 带 → 待定",
           all(x["verdict"] == "undecided" for x in r["rows"]))

    # 接不走 + 需求收缩 = 缩水护城河，不能写成护城河
    ero = [base(id=f"t{i:02d}", digitizable="low", reuse="low", onsite=True,
                liability="high", demand="dilutes") for i in range(1, 9)]
    r = audit(doc(ero))
    expect("正例：接不走但需求在缩 → 缩水护城河",
           all(x["verdict"] == "eroding" for x in r["rows"]))

    # 硬造护城河（不靠 override）：全部 dilutes、接不走 → eroding，仍算「守护缩小的地」
    fake = [{"id": f"t{i:02d}", "name": "x", "artifact": "y", "accepts": "z",
             "digitizable": "low", "reuse": "low", "onsite": True,
             "liability": "high", "demand": "dilutes", "evidence": "自述"}
            for i in range(1, 9)]
    r = audit(doc(fake))
    # 公式修好之后，「接不走 + 需求收缩」自动落到 eroding，算不出 moat。
    # 所以「硬造护城河」唯一的入口是 override —— 那条路下面单独测。
    expect("正例：接不走+收缩 → 缩水护城河而不是护城河",
           all(x["verdict"] == "eroding" for x in r["rows"]))

    # 逐行规则先一步拦住 dilutes 行上的 override，聚合层的警告因此不是第一道防线
    mixed = [dict(t, override="moat", override_reason="客户就是要人来做这一项")
             if i > 1 else t for i, t in enumerate(fake, 1)]
    r = audit(doc(mixed))
    expect("错误：用 override 盖住需求收缩被逐行拦住",
           any("demand=dilutes" in e for e in r["errors"]))

    # 栅栏带上的行本来只能待定，override 也不能改它
    fence_ov = [base(id=f"t{i:02d}", digitizable="medium", reuse="medium",
                     onsite=False, liability="medium", demand="expands")
                for i in range(1, 9)]
    fence_ov[0] = dict(fence_ov[0], override="moat",
                       override_reason="客户就是要人来做，我判断这条守得住")
    r = audit(doc(fence_ov))
    expect("错误：栅栏带行不能用 override 改判",
           any("栅栏带" in e and "override" in e for e in r["errors"]))

    # demand=unknown 也不能用 override 定方向
    unk_ov = [base(id=f"t{i:02d}") for i in range(1, 9)]
    unk_ov[0] = dict(unk_ov[0], demand="unknown", override="moat",
                     override_reason="客户就是要人来做，我判断这条守得住")
    r = audit(doc(unk_ov))
    expect("错误：unknown 需求不能用 override 定方向",
           any("demand=unknown" in e for e in r["errors"]))

    # 合法的 override：算出来是 compressed 的行改成 moat
    legal = [base(id=f"t{i:02d}") for i in range(1, 9)]
    legal[0] = dict(legal[0], demand="stable", override="moat",
                    override_reason="客户明确要求这项必须由人签字完成")
    r = audit(doc(legal))
    expect("正例：compressed 行用 override 改 moat 允许",
           not r["errors"] and r["rows"] and r["rows"][-1]["override"] == "moat")

    # 栅栏带上的 dilutes 行 + override moat：两条规则同时命中，必须都报
    fence_dil = [base(id=f"t{i:02d}", digitizable="medium", reuse="medium",
                      onsite=False, liability="medium", demand="dilutes")
                 for i in range(1, 9)]
    fence_dil[0] = dict(fence_dil[0], override="moat",
                        override_reason="客户就是要人来做，我判断这条守得住")
    r = audit(doc(fence_dil))
    expect("错误：栅栏带 dilutes 行不能用 override 变 moat（两条规则都报）",
           any("栅栏带" in e for e in r["errors"])
           and any("demand=dilutes" in e for e in r["errors"]))

    # id 含冒号时不能被逐行隔离误伤
    r = audit(doc(eight[:7] + [base(id="t08:a", artifact="")]))
    expect("正例：含冒号的 id 只报它自己的错，不挤掉其余 7 行",
           any("t08:a: 缺 artifact" in e for e in r["errors"])
           and len(r["rows"]) == 7
           and all(x["id"] != "t08:a" for x in r["rows"]))

    # override 只能写 moat，不能手写结论
    r = audit(doc(eight[:7] + [base(id="t08", override="taken",
                                    override_reason="我觉得这块应该整块拿走算了")]))
    expect("错误：override 写 taken 被拒",
           any("override 只能写" in e for e in r["errors"]))

    # override 不允许没有理由
    r = audit(doc(eight[:7] + [base(id="t08", override="moat")]))
    expect("错误：override 缺 override_reason",
           any("override_reason" in e for e in r["errors"]))
    r = audit(doc(eight[:7] + [base(id="t08", override="moat",
                                    override_reason="客户明确要求由人签字确认")]))
    expect("正例：有理由的 override 通过",
           not r["errors"])

    # 逐行错误隔离：坏行不能把后面的好行整批挤出判定表
    broken = [base(id="t01", artifact="")] + [base(id=f"t{i:02d}") for i in range(2, 9)]
    r = audit(doc(broken))
    expect("正例：一行坏不影响其余行进入判定表", len(r["rows"]) == 7)

    dup = eight[:7] + [base(id="t01")]
    r = audit(doc(dup))
    expect("负例：id 重复报错", any("id 重复" in e for e in r["errors"]))

    r = audit(doc(eight[:7] + [base(id="t08", override="bogus")]))
    expect("负例：非法的 override 报错",
           any("override='bogus'" in e for e in r["errors"]))

    r = audit({"subject": {"who": "x"}, "tasks": eight})
    expect("负例：缺审计对象报错", any("没有审计对象" in e for e in r["errors"]))

    print(f"SELFTEST {'PASS' if not fail else 'FAIL'}  {ok}/{ok + len(fail)}")
    for f in fail:
        print("  FAIL:", f)
    return 0 if not fail else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("taskmap", nargs="?", help="taskmap.json")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.taskmap:
        ap.error("需要 taskmap.json，或用 --selftest")
    doc = json.loads(Path(a.taskmap).read_text(encoding="utf-8"))
    res = audit(doc)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(render(res, doc))
    return 1 if res["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
