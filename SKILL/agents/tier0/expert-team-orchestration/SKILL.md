---
name: expert-team-orchestration
description: 把一件跨领域、要整合交付的活，设计成"团长 + 独立上下文成员 + 阶段闸门"的专家团，并用机检规则验收规格。Use when 用户要搭专家团 / 多智能体团队 / AI 专家团、要复刻某个产品的"召唤专家"机制、要把一个多角色 prompt 改成真正分工、或问"专家团和自己写多角色提示词差在哪"；也用于 design or review a captain-led multi-agent team spec (captain, members, phases, gates, routing)。不用于单个提示词优化；不用于只需一次问答的小事；不负责"现在就派子代理跑起来"（本技能只产出并验收规格）；不用于具体产品的安装、账号或积分结算。
version: "2026.11.29"
license: MIT
metadata:
  category: agents
  outputs: team.json, agents/*.md, audit report
  entry: scripts/check_team.py
  verified_on: windows / python 3.13 / selftest 28/28
---

# Expert Team Orchestration

一件跨领域、最后要一份整合交付的活，交给"一个更强的大脑"通常不如交给"一队各自有
独立上下文的人 + 一个只负责派活和验收的团长"。本技能把这件事做成可检查的规格：
一份 `team.json`、每个成员一份 Markdown 提示词，外加一道机械闸门。

核心判断先给：*专家团不是更聪明的模型，而是一套把项目经验写进提示词的工程方法*。
它换来三样东西——上下文隔离、真并行、阶段闸门；代价是积分与不一定上场的成员。
所以第一件事不是拆角色，是判断这件事该不该开团。

## 三道门：先决定要不要开团

| 门 | 判据 | 交付形态 |
|---|---|---|
| 普通对话 | 一句话能说清，输出一屏内 | 直接答 |
| 单个专家 | 一个领域、一个交付物，不需要别人配合 | 一份成员提示词 |
| 专家团 | 跨领域，且第二个领域的活必须与第一个的结论对齐 | team.json + 多份成员提示词 |

硬判据只有一条：*把 A 的结论删掉，B 还能不能开工*。能，就不该放同一个团；
两个互不依赖的单点任务，分开跑更便宜，失败也能各自重试。

## 一条命令验规格

```bash
python -X utf8 -I scripts/check_team.py <team_dir>        # 退出码 0 = 通过
python -X utf8 -I scripts/check_team.py --selftest        # 期望 SELFTEST PASS 28/28
python -X utf8 -I scripts/check_team.py <team_dir> --json report.json
```

`-I` 是隔离模式：不把脚本目录与用户 site-packages 放进 `sys.path`，避免在工作目录或脚本旁边放一个同名 `json.py` 就劫持导入。
`-X utf8` 是因为 Windows 控制台默认 GBK，中文报错会打成乱码。

先自检，再验规格。自检不过说明检查器本身坏了，此时任何"通过"都不能信。

## 从零搭一个团

```bash
python -X utf8 -I scripts/scaffold_team.py out/my-team \
    --name "合同审阅团" --members "legal:条款风险,finance:付款条件"
python -X utf8 -I scripts/check_team.py out/my-team
```

骨架只保证结构成立，四段正文只是模板句。把模板句换成真方法之前，不要交给别人用。

## 规格长什么样

```text
<team_dir>/
  team.json                 # 团长、成员、阶段、策略、路由、预算
  agents/                   # 团长与成员各一份 Markdown
      captain.md            # 只派活、验闸门、汇编
      <member>.md           # 只认领一个领域，只跟团长通信
```

```json
{
  "name": "Trading Agent 交易分析团",
  "mode": "team",
  "captain": "captain",
  "members": ["tech_analyst", "fundamental_analyst", "..."],
  "phases": [
    {"id": "p1", "mode": "parallel",
     "members": ["tech_analyst", "fundamental_analyst", "news_analyst", "sentiment_analyst"],
     "gate": "四份分析都带证据与失效条件，缺一退回"},
    {"id": "p2", "mode": "serial", "members": ["bull_researcher", "bear_researcher", "research_lead"],
     "depends_on": ["p1"], "gate": "多空各一轮后，研究主管给出裁决与置信度"}
  ],
  "policy": {
    "member_to_member": false,
    "captain_writes_member_output": false,
    "captain_creates_team": true,
    "context_handoff": "conclusion_only"
  },
  "routes": [{"when": "只看技术面形态", "to": "tech_analyst"}]
}
```

成员提示词固定四段：核心能力、工作流程、输出规范、注意事项。frontmatter 只放
`name` / `domain` / `description`（+ 可选的 `max_members`）。**不写工具字段**：
工具权限由系统分配，写进提示词会让"我调用了搜索"变成一段无法核对的叙述。

完整可跑的例子在 `examples/trading-team/`（13 个角色、6 个阶段，已通过机检）。

## 闸门查什么

| 规则 | 拦的问题 |
|---|---|
| C1–C3 | 团长缺失、团长混进成员、团长限制人数 |
| M1–M5 | 成员没有提示词、用了未登记成员、登记了却从不上场、members 重复登记或非字符串 |
| P1–P12 | 阶段空、并行只有一个成员、缺闸门、依赖指反或指空、同一阶段重复列同一成员、成员条目非字符串、depends_on 写成字符串 |
| S1–S5 | 成员直连、团长代写、团长不建团、交接整段聊天记录 |
| R1–R4 | 没有路由、路由指向空或未登记成员、路由缺触发条件、两条路由条件重复 |
| A1–A6 | 缺 frontmatter、写了工具字段、缺四段、领域重复 |
| B1 | 超过 7 个成员却没有承认成本 |

这些规则不是风格偏好，每一条都对应一个真实会发生的浪费：成员直连让过程不可追溯，
团长代写让"多角色"退化成一个人在演，缺闸门让阶段顺序失效，领域重复让两份产出互相覆盖。
它证明"规格结构成立"，不证明"团队能产出好结论"——后者只能读交付物：中间文件里有没有每个成员
的独立产出、团长有没有在阶段没满时就往下走，这些机检看不到，只能人读。

## 设计上的四个判断

1. **阶段按交付物切，不按角色切。** 每个阶段结束时必须有一份下一位能直接读的成品。
   阶段数超过五个，先怀疑拆过头：每多一个阶段就多一次汇总与一次转交，两次都会丢信息。
2. **并行缩短等待，不缩短工作量。** 三个成员各写三百字，总 token 是单人的三倍。
   只在"等待确实是瓶颈"时才并行。
3. **上下文默认只传结论。** 整段聊天记录会把被否决的方案与被撤回的中间态重新塞给下一位，
   独立上下文就白做了。只有"复核推理过程"这一步才需要原文。
4. **团长只写四类东西**：成员清单、阶段表（谁、并行还是串行、闸门语）、路由表、禁令。
   不写成员的专业结论，不写工具权限，不写语气词。团长的上下文越干净，它越可能真的去派活，
   而不是替所有人把答案先写一遍。

细节见 `references/design.md`；代价与失败模式见 `references/failure-modes.md`；
每条结论的原片出处与本仓库实测见 `references/verified.md`。

## 交付时自查

- 每个阶段闸门是一句可判定的验收语，不是"质量要好"。
- 每个成员只认领一个领域，且在任何阶段里至少出场一次。
- 路由表覆盖最常见的单点问题，让"要不要开团"变成文本匹配而不是模型判断。
- 超过 7 个成员时，在 `budget.acknowledged` 写明接受闲置与积分。
- 交付报告里如实写：哪些成员没参与、哪些数字是估算、哪些结论是推测。
- 同一份 team.json 换个模型也能跑：规格描述的是分工与闸门，不绑定某个模型的能力上限。

## 边界

- 不评估模型的强弱，只编排角色与信息流；换更强的模型不会让一个坏阶段表变好。
- 不替用户决定积分预算；超过 7 人的成本只提示，不代付。
- 只产出规格，不负责执行：把它接到某个宿主（子代理工具、团队编排器）是下一步，本技能不代替那一步。
- `mode: agent` 表示只有一个专家、没有阶段；这时只校验单份提示词，不校验 phases/routes。
- 不绑定具体产品。WorkBuddy 的 `expert_type` / `teaminfo` 是某版本的拆包结论，
  版本升级可能变；本技能固化的是可迁移的 captain / members / phases / policy。
- 不适合"一个提示词就够"的场景：开团会让一句话的问题变成一份账单。
