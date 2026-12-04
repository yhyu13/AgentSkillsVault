#!/usr/bin/env python3
"""Mechanical gate for a captain-led expert team spec.

    python -X utf8 -I scripts/check_team.py <team_dir> [--json out.json]
    python -X utf8 -I scripts/check_team.py --selftest

Exit 0 = every rule passed. Exit 1 = at least one rule failed (each failure is
printed with the rule id). Exit 2 = usage error. The checker reads files only;
it never calls a model, so a pass means "the spec is structurally sound", not
"the team will produce good work".

Layout it expects:

    <team_dir>/team.json
    <team_dir>/agents/<member_id>.md
"""
import json
import os
import re
import shutil
import sys
import tempfile

SECTIONS = ("核心能力", "工作流程", "输出规范", "注意事项")
PHASE_MODES = ("parallel", "serial", "single")
# WorkBuddy's documentation reports 3-5x credits; one public measurement of
# 13.44 vs 1-2 credits is 7-10x. Past 7 members the idle-member problem shows up
# in public tests, so 7 is where the spec must say it knows the cost.
COST_MEMBER_WARN = 7
FORBIDDEN_FRONTMATTER = ("tools", "tool", "mcp", "permissions")


def parse_frontmatter(text):
    """Return (frontmatter dict, body). Flat `key: value` lines only; no PyYAML."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    head = text[3:end].strip("\n")
    body = text[end + 4:].lstrip("\n")
    fm = {}
    for line in head.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            fm.setdefault("_malformed", []).append(line.strip())
            continue
        k, v = line.split(":", 1)
        fm[k.strip().lower()] = v.strip().strip('"').strip("'")
    return fm, body


def load(team_dir):
    with open(os.path.join(team_dir, "team.json"), encoding="utf-8") as f:
        spec = json.load(f)
    agents = {}
    adir = os.path.join(team_dir, "agents")
    if os.path.isdir(adir):
        for name in sorted(os.listdir(adir)):
            if not name.endswith(".md"):
                continue
            mid = name[:-3]
            with open(os.path.join(adir, name), encoding="utf-8") as f:
                fm, body = parse_frontmatter(f.read())
            agents[mid] = {"front": fm, "body": body}
    return spec, agents


def _phase_id(p, i):
    if isinstance(p, dict) and isinstance(p.get("id"), str) and p["id"]:
        return p["id"]
    return "phase%d" % (i + 1)


def check(team_dir):
    """Return a list of (rule_id, message). Empty list means pass."""
    bad = []
    try:
        spec, agents = load(team_dir)
    except FileNotFoundError as e:
        return [("F0", "缺少文件：%s" % e.filename)]
    except json.JSONDecodeError as e:
        return [("F0", "team.json 不是合法 JSON：%s" % e)]

    if not isinstance(spec, dict):
        return [("F0", "team.json 顶层必须是对象，当前是 %s" % type(spec).__name__)]

    name = spec.get("name")
    mode = spec.get("mode")
    captain = spec.get("captain")
    # normalize before any set()/join(): a non-string entry must become a rule,
    # not a TypeError, so the tool keeps its "exit code is the verdict" promise.
    raw_members = spec.get("members") if isinstance(spec.get("members"), list) else []
    if [m for m in raw_members if not isinstance(m, str)]:
        bad.append(("M5", "members 里的条目必须是字符串：%s" % ", ".join(repr(m) for m in raw_members if not isinstance(m, str))))
    members = [m for m in raw_members if isinstance(m, str)]
    for m in sorted({m for m in members if members.count(m) > 1}):
        bad.append(("M4", "成员 %r 在 members 里重复登记" % m))
    phases = spec.get("phases") if isinstance(spec.get("phases"), list) else []
    policy = spec.get("policy") if isinstance(spec.get("policy"), dict) else {}
    routes = spec.get("routes") if isinstance(spec.get("routes"), list) else []

    if not (isinstance(name, str) and name.strip()):
        bad.append(("T1", "team.json 的 name 缺失或全是空白"))
    if mode not in ("agent", "team"):
        bad.append(("T2", "mode 必须是 agent 或 team，当前 %r" % mode))
    if mode == "agent" and phases:
        bad.append(("T2", "mode=agent 不应该写 phases；单个专家没有阶段"))

    # captain
    if not captain:
        bad.append(("C1", "缺 captain"))
    elif captain not in agents:
        bad.append(("C1", "captain %r 在 agents/ 下没有对应 .md" % captain))
    if captain and captain in members:
        bad.append(("C2", "captain 不能同时出现在 members 里"))
    if captain in agents:
        fm = agents[captain]["front"]
        if str(fm.get("max_members", "")).strip() not in ("", "0"):
            bad.append(("C3", "captain 不该限制 max_members（团长是 1 个身份，不是人数池）"))

    # members exist and are used
    for m in members:
        if m not in agents:
            bad.append(("M1", "成员 %r 在 agents/ 下没有对应 .md" % m))
    used = []
    for p in phases:
        if isinstance(p, dict):
            used.extend(p.get("members") if isinstance(p.get("members"), list) else [])
    for m in used:
        if not isinstance(m, str):
            continue  # covered by P11; one root cause, one rule id
        if m not in members and m != captain:
            bad.append(("M2", "阶段里用了未登记的成员 %r" % m))
    for m in members:
        if m not in used:
            bad.append(("M3", "成员 %r 从未出现在任何阶段（会闲置，实测里 7 个成员只上场 3 个）" % m))

    # phases
    if mode == "team" and not phases:
        bad.append(("P1", "mode=team 至少要有一个阶段"))
    seen_ids = set()
    order = {}
    for i, p in enumerate(phases):
        if not isinstance(p, dict):
            bad.append(("P3", "第 %d 个阶段不是对象" % (i + 1)))
            continue
        pid = _phase_id(p, i)
        order[pid] = i
        if pid in seen_ids:
            bad.append(("P2", "阶段 id 重复：%r" % pid))
        seen_ids.add(pid)
        pm = p.get("mode")
        if pm not in PHASE_MODES:
            bad.append(("P3", "%s 的 mode 必须是 parallel/serial/single，当前 %r" % (pid, pm)))
        raw_pmembers = p.get("members") if isinstance(p.get("members"), list) else []
        if [m for m in raw_pmembers if not isinstance(m, str)]:
            bad.append(("P11", "%s 的成员条目必须是字符串：%s" % (pid, ", ".join(repr(m) for m in raw_pmembers if not isinstance(m, str)))))
        pmembers = [m for m in raw_pmembers if isinstance(m, str)]
        if not pmembers:
            bad.append(("P4", "%s 没有成员" % pid))
        if len(set(pmembers)) != len(pmembers):
            bad.append(("P10", "%s 里同一个成员写了多次：%s" % (pid, "、".join(pmembers))))
        # distinct members, not list length: ["a","a"] is one worker, not two.
        if pm == "parallel" and len(set(pmembers)) < 2:
            bad.append(("P5", "%s 标了 parallel 却只有 %d 个不同成员；并行至少要 2 个" % (pid, len(set(pmembers)))))
        if pm == "single" and len(set(pmembers)) != 1:
            bad.append(("P6", "%s 标了 single 却有 %d 个不同成员" % (pid, len(set(pmembers)))))
        gate = p.get("gate")
        if not isinstance(gate, str) or not gate.strip():
            bad.append(("P7", "%s 没有可判定的 gate：阶段之间没有验收，团长会直接往下走" % pid))
        # parallel_with says "this phase runs alongside another"; depends_on says
        # "it must follow one". Both at once is a contradiction, not a choice.
        if p.get("parallel_with") and p.get("depends_on"):
            bad.append(("P8", "%s 同时声明 parallel_with 与 depends_on，语义冲突（并行与依赖只能二选一）" % pid))

    # dependencies must point at earlier phases
    for i, p in enumerate(phases):
        if not isinstance(p, dict):
            continue
        raw_deps = p.get("depends_on", [])
        if not isinstance(raw_deps, list) or [d for d in raw_deps if not isinstance(d, str)]:
            # a string here used to be dropped silently, which removed the very
            # ordering constraint P9 exists to protect
            bad.append(("P12", "%s 的 depends_on 必须是字符串数组，当前 %r" % (_phase_id(p, i), raw_deps)))
        deps = [d for d in raw_deps if isinstance(d, str)] if isinstance(raw_deps, list) else []
        for dep in deps:
            if dep not in order:
                bad.append(("P9", "阶段 %s 依赖不存在的阶段 %r" % (_phase_id(p, i), dep)))
            elif order[dep] >= i:
                bad.append(("P9", "阶段 %s 依赖了不在它之前的阶段 %r（会死锁）" % (_phase_id(p, i), dep)))

    # policy: the three rules the source team actually relies on
    if policy.get("member_to_member") is not False:
        bad.append(("S1", "policy.member_to_member 必须是 false：成员之间直连会让过程不可追溯"))
    if policy.get("captain_writes_member_output") is not False:
        bad.append(("S2", "policy.captain_writes_member_output 必须是 false：团长代写会让多角色退化成一个人在演"))
    if policy.get("captain_creates_team") is not True:
        bad.append(("S3", "policy.captain_creates_team 必须是 true：团队要由团长亲自创建"))
    if policy.get("context_handoff") not in ("conclusion_only", "full_transcript"):
        bad.append(("S4", "policy.context_handoff 要写 conclusion_only 或 full_transcript，当前 %r" % policy.get("context_handoff")))
    elif policy.get("context_handoff") == "full_transcript":
        bad.append(("S5", "context_handoff=full_transcript：会把上一阶段的闲聊一起塞给成员，独立上下文就白做了"))

    # routing table: a route must land on a declared member (or the captain)
    if mode == "team" and not routes:
        bad.append(("R1", "没有 routes：单一问题没有直接入口，用户只能召唤整团"))
    for r in routes:
        if not isinstance(r, dict):
            bad.append(("R2", "路由条目不是对象：%r" % (r,)))
            continue
        tgt = r.get("to")
        if tgt not in members and tgt != captain:
            bad.append(("R2", "路由 %r 指向未登记的成员 %r" % (r.get("when"), tgt)))
        if not isinstance(r.get("when"), str) or not r["when"].strip():
            bad.append(("R3", "路由缺 when：没有触发条件的路由是死条目"))
    whens = [r.get("when") for r in routes if isinstance(r, dict) and isinstance(r.get("when"), str) and r["when"].strip()]
    for w in sorted({w for w in whens if whens.count(w) > 1}):
        bad.append(("R4", "路由条件重复：%r（两条同样的触发条件，后一条永远走不到）" % w))

    # per-agent prompt shape
    for mid, a in agents.items():
        fm = a["front"]
        if not fm:
            bad.append(("A1", "%s 没有 YAML frontmatter" % mid))
        for k in FORBIDDEN_FRONTMATTER:
            if k in fm:
                bad.append(("A2", "%s 的 frontmatter 写了 %s：工具权限由系统分配，提示词里写 Tools 会让权限不可控" % (mid, k)))
        if fm.get("_malformed"):
            bad.append(("A3", "%s 的 frontmatter 有无法解析的行：%s" % (mid, "; ".join(fm["_malformed"]))))
        if mid != captain:
            for k in ("name", "domain", "description"):
                if not str(fm.get(k, "")).strip():
                    bad.append(("A4", "%s 缺 %s" % (mid, k)))
        # headings, not substrings: prose that merely mentions a section name is not that section
        missing = [s for s in SECTIONS if not re.search(r"(?m)^#{1,3}\s*" + s, a["body"])]
        if missing:
            bad.append(("A5", "%s 正文缺小节标题：%s" % (mid, "、".join(missing))))

    # duplicate domains: two members doing the same job is the most common silent waste
    domains = {}
    for mid, a in agents.items():
        d = str(a["front"].get("domain", "")).strip()
        if d:
            domains.setdefault(d, []).append(mid)
    for d, ids in domains.items():
        if len(ids) > 1:
            bad.append(("A6", "领域 %r 被多个成员重复认领：%s" % (d, "、".join(ids))))

    # cost advisory: only a real boolean counts as acknowledgement
    budget = spec.get("budget") if isinstance(spec.get("budget"), dict) else {}
    if len(members) > COST_MEMBER_WARN and budget.get("acknowledged") is not True:
        bad.append(("B1", "%d 个成员超过 %d：公开实测里 7 个成员只上场 3 个，积分是单专家的 3 到 5 倍。"
                          "确认接受就在 team.json 写 budget.acknowledged=true" % (len(members), COST_MEMBER_WARN)))

    return bad


def selftest():
    """One passing spec plus one mutation per user-visible failure; exact sets.

    Coverage is deliberately partial: A3, C1-C3, P1-P4, P6, P8, R3, S4 and T2 have
    no case yet (A1/A2/A4 are covered by the truncated-body case). The table in
    references/verified.md lists the same set and must be updated with the code.
    Adding a rule means adding its case here and its row in that table.

    Expectations are exact sets: an unrelated rule firing too is a failure of the
    test, not a bonus, because then the test no longer proves what it claims.
    """
    base = {
        "name": "demo-team",
        "mode": "team",
        "captain": "captain",
        "members": ["analyst", "writer"],
        "phases": [
            {"id": "p1", "mode": "parallel", "members": ["analyst", "writer"], "gate": "两份产出都到位"},
            {"id": "p2", "mode": "single", "members": ["captain"], "depends_on": ["p1"], "gate": "汇编完成"},
        ],
        "policy": {
            "member_to_member": False,
            "captain_writes_member_output": False,
            "captain_creates_team": True,
            "context_handoff": "conclusion_only",
        },
        "routes": [{"when": "只需审一份合同", "to": "analyst"}],
    }
    agent_md = """---
name: {n}
domain: {d}
description: {desc}
---

# {n}

## 核心能力
{desc}

## 工作流程
1. 接团长任务
2. 产出结论

## 输出规范
结论 + 证据 + 未完成项

## 注意事项
只跟团长通信
"""
    agents = {
        "captain": agent_md.format(n="团长", d="编排", desc="拆解任务并汇编"),
        "analyst": agent_md.format(n="分析师", d="分析", desc="做单点分析"),
        "writer": agent_md.format(n="写作", d="写作", desc="把结论写成稿"),
    }
    made = []

    def build(mutate_spec=None, mutate_agents=None, raw_spec=None):
        d = tempfile.mkdtemp(prefix="teamcheck-")
        made.append(d)
        spec = json.loads(json.dumps(base))
        if mutate_spec:
            mutate_spec(spec)
        os.makedirs(os.path.join(d, "agents"))
        with open(os.path.join(d, "team.json"), "w", encoding="utf-8") as f:
            if raw_spec is not None:
                f.write(raw_spec)
            else:
                json.dump(spec, f, ensure_ascii=False)
        ag = dict(agents)
        if mutate_agents:
            ag = mutate_agents(ag)
        for mid, text in ag.items():
            with open(os.path.join(d, "agents", mid + ".md"), "w", encoding="utf-8") as f:
                f.write(text)
        return d

    cases = [("正例：完整 team", build(), set())]
    cases.append(("成员直连", build(lambda s: s["policy"].__setitem__("member_to_member", True)), {"S1"}))
    cases.append(("团长代写", build(lambda s: s["policy"].__setitem__("captain_writes_member_output", True)), {"S2"}))
    cases.append(("团长不建团", build(lambda s: s["policy"].__setitem__("captain_creates_team", False)), {"S3"}))
    cases.append(("传整段聊天记录", build(lambda s: s["policy"].__setitem__("context_handoff", "full_transcript")), {"S5"}))
    cases.append(("并行只有 1 人", build(lambda s: s["phases"][0].__setitem__("members", ["analyst"])),
                  {"M3", "P5"}))
    cases.append(("并行重复同一人", build(lambda s: s["phases"][0].__setitem__("members", ["analyst", "analyst"])),
                  {"M3", "P10", "P5"}))
    cases.append(("阶段无闸门", build(lambda s: s["phases"][0].__setitem__("gate", "  ")), {"P7"}))
    cases.append(("闸门不是字符串", build(lambda s: s["phases"][0].__setitem__("gate", 123)), {"P7"}))
    cases.append(("依赖写反", build(lambda s: s["phases"][0].__setitem__("depends_on", ["p2"])), {"P9"}))
    cases.append(("成员闲置", build(lambda s: s["members"].append("editor"),
                                    lambda a: {**a, "editor": agent_md.format(n="编辑", d="编辑", desc="校对")}), {"M3"}))
    cases.append(("路由指向空", build(lambda s: s["routes"][0].__setitem__("to", "nobody")), {"R2"}))
    cases.append(("路由指向未登记成员", build(lambda s: s["routes"][0].__setitem__("to", "writer")
                                        or s["members"].remove("writer")), {"M2", "R2"}))
    cases.append(("缺四段正文", build(mutate_agents=lambda a: {**a, "writer": agent_md.format(n="写作", d="写作", desc="写稿")[:40]}),
                  {"A4", "A5", "A1"}))
    cases.append(("只在正文提段落名", build(mutate_agents=lambda a: {
        **a, "writer": "---\nname: 写作\ndomain: 写作\ndescription: 写稿\n---\n\n核心能力、工作流程、输出规范都在下面。\n"}), {"A5"}))
    cases.append(("提示词写 Tools", build(mutate_agents=lambda a: {
        **a, "analyst": a["analyst"].replace("domain:", "tools: bash\n  domain:")}), {"A2"}))
    cases.append(("领域重复", build(mutate_agents=lambda a: {
        **a, "writer": a["writer"].replace("domain: 写作", "domain: 分析")}), {"A6"}))
    cases.append(("team.json 非对象", build(raw_spec="[]"), {"F0"}))
    cases.append(("阶段成员非字符串", build(lambda s: s["phases"][0]["members"].append(1)), {"P11"}))
    cases.append(("members 重复登记", build(lambda s: s["members"].append("analyst")), {"M4"}))
    cases.append(("路由条件重复", build(lambda s: s["routes"].append({"when": "只需审一份合同", "to": "writer"})), {"R4"}))
    cases.append(("name 全是空白", build(lambda s: s.__setitem__("name", "   ")), {"T1"}))
    cases.append(("依赖写成字符串", build(lambda s: s["phases"][1].__setitem__("depends_on", "p1")), {"P12"}))
    cases.append(("依赖数组里有非字符串", build(lambda s: s["phases"][1].__setitem__("depends_on", ["p1", 2])), {"P12"}))
    cases.append(("members 条目非字符串", build(lambda s: s["members"].__setitem__(1, 5)), {"M2", "M5"}))
    cases.append(("没有路由表", build(lambda s: s.__setitem__("routes", [])), {"R1"}))

    def big(s):
        s["members"] = ["analyst", "writer", "m1", "m2", "m3", "m4", "m5", "m6"]
        s["phases"][0]["members"] = s["members"]
    cases.append(("超 7 人不认成本", build(big), {"M1", "B1"}))
    cases.append(("成本用字符串假认", build(lambda s: (big(s), s.__setitem__("budget", {"acknowledged": "false"}))), {"M1", "B1"}))

    failed = 0
    try:
        for label, d, expect in cases:
            got = {r for r, _ in check(d)}
            ok = got == expect
            print("%-16s %s  %s" % ("PASS" if ok else "FAIL", label, ",".join(sorted(got)) or "clean"))
            if not ok:
                failed += 1
                print("    expected %s" % (",".join(sorted(expect)) or "clean"))
    finally:
        for d in made:
            shutil.rmtree(d, ignore_errors=True)
    print("SELFTEST %s  %d/%d" % ("PASS" if failed == 0 else "FAIL", len(cases) - failed, len(cases)))
    return 0 if failed == 0 else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    as_json = None
    positional = []
    skip = False
    for i, a in enumerate(argv[1:], start=1):
        if skip:
            skip = False
            continue
        if a == "--json":
            as_json = argv[i + 1] if i + 1 < len(argv) else None
            skip = True
            continue
        if a.startswith("-"):
            continue
        positional.append(a)
    if not positional:
        print(__doc__)
        return 2
    team_dir = positional[0]
    bad = check(team_dir)
    if as_json:
        with open(as_json, "w", encoding="utf-8") as f:
            json.dump([{"rule": r, "message": m} for r, m in bad], f, ensure_ascii=False, indent=2)
    if not bad:
        print("OK  %s  team spec passed" % team_dir)
        return 0
    for r, m in bad:
        print("%-4s %s" % (r, m))
    print("FAIL  %d problem(s)" % len(bad))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
