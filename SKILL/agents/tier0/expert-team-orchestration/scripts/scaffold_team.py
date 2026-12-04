#!/usr/bin/env python3
"""Create a team spec skeleton that passes check_team.py on the first run.

    python scripts/scaffold_team.py out/my-team \
        --name "合同审阅团" \
        --members analyst:条款分析,writer:成稿 \
        --captain-domain 编排

The output is a *starting point*, not a finished team: every agent body is a
stub with the four required sections. Replace the stubs with the real method
before you hand the team to anyone. The scaffolder only guarantees structure.
"""
import json
import os
import sys

AGENT_MD = """---
name: {name}
domain: {domain}
description: {desc}
---

# {name}

## 核心能力
（写这一个领域的判定标准与知识边界。不要写工具权限，工具由系统分配。）

## 工作流程
1. 接团长下发的一项任务
2. 产出结论与证据
3. 用回传格式交给团长

## 输出规范
- 结论：一句话
- 证据：可核对的文件、行号或数据
- 未完成项：写清缺什么，不猜

## 注意事项
- 只与团长通信，不直接联络其他成员
- 结论以本成员输出为准，团长不代写
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("+ %s" % path)


def main(argv):
    if len(argv) < 2 or "--name" not in argv:
        print(__doc__)
        return 2
    out = argv[1]
    name = argv[argv.index("--name") + 1]
    members_arg = argv[argv.index("--members") + 1] if "--members" in argv else "analyst:分析"
    pairs = []
    for part in members_arg.split(","):
        mid, _, dom = part.partition(":")
        pairs.append((mid.strip(), (dom or mid).strip()))

    spec = {
        "name": name,
        "mode": "team",
        "captain": "captain",
        "members": [p[0] for p in pairs],
        "phases": [
            {
                "id": "p1",
                "mode": "parallel" if len(pairs) > 1 else "single",
                "members": [p[0] for p in pairs],
                "depends_on": [],
                "gate": "每个成员都回传了结论与证据；缺一项就退回，不进入下一阶段",
            },
            {
                "id": "p2",
                "mode": "single",
                "members": ["captain"],
                "depends_on": ["p1"],
                "gate": "汇编里逐条标明来自哪位成员；未参与的成员如实写明",
            },
        ],
        "policy": {
            "member_to_member": False,
            "captain_writes_member_output": False,
            "captain_creates_team": True,
            "context_handoff": "conclusion_only",
        },
        "routes": [{"when": "只涉及%s的单点问题" % pairs[0][1], "to": pairs[0][0]}],
    }
    if len(pairs) > 7:
        spec["budget"] = {"acknowledged": True, "note": "成员数超过 7，接受积分与闲置风险"}

    write(os.path.join(out, "team.json"), json.dumps(spec, ensure_ascii=False, indent=2) + "\n")
    write(os.path.join(out, "agents", "captain.md"), AGENT_MD.format(
        name="团长", domain="编排",
        desc="拆解任务、按阶段派活、验收闸门、汇编交付"))
    for mid, dom in pairs:
        write(os.path.join(out, "agents", mid + ".md"), AGENT_MD.format(
            name=mid, domain=dom, desc="（一句话说清这个成员负责什么）"))

    print("\n下一步：填 agents/*.md 的四段正文，然后")
    print("  python scripts/check_team.py %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
