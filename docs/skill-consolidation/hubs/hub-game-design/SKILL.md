---
name: hub-game-design
description: Game GDD, one-page GDD, game plan, production plan, design strategy, live ops, QA, release, studio leadership, technical design docs, AI behavior trees. Use for game planning. Not for UE (hub-game-ue), H5 code (hub-game-h5), or CG assets (hub-game-cg).
version: 1.0.0
---

# Game design, production, QA, and live ops

## Use when
The user needs game design, production planning, QA, release, or live-ops work.

## Do not use for
Hands-on UE/H5 implementation or 3D asset creation.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 21

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>blockbench-ai-modeling</code> | <code>SKILL/game-dev/tier0/blockbench-ai-modeling/SKILL.md</code> | 用任意 AI Agent 经 Blockbench MCP 做 Minecraft 风格模型的可执行流程：连接取证、项目规范、方块灰模、贴图、骨骼、动画、自评与打包验收。Use when 用户要「用 |
| <code>blockbench-mcp-modeling</code> | <code>SKILL/game-dev/tier0/blockbench-mcp-modeling/SKILL.md</code> | 用 Blockbench MCP 让 Agent 真的在 Blockbench 里建出 Minecraft 模型。覆盖桌面插件装载与权限、按格式门控的工具面、灰模到像素上色的闭环、截图迭代、组件预算与 |
| <code>fable52-reproduction</code> | <code>SKILL/game-dev/tier0/fable52-reproduction/SKILL.md</code> | Reverse-engineer and reproduce a public or authorized single-page web game demo with traceable evide |
| <code>game-ai-behavior-tree-llm</code> | <code>SKILL/game-dev/tier0/game-ai-behavior-tree-llm/SKILL.md</code> | 游戏 AI 行为树（Behavior Tree）最小内核与 LLM / Jev 式决策模型结合的工程技能：覆盖 BTStatus、Sequence、响应式 Selector 抢占、Decorator、 |
| <code>game-design-strategist</code> | <code>SKILL/game-dev/tier3/game-design-strategist/SKILL.md</code> | 用于游戏概念孵化、设计支柱与 MDA 分析、系统拆解和 GDD 编写评审、关卡与经济平衡设计，以及故事弧、世界观、对话、文案、用户流程和 UX 规格；当用户要求把游戏点子变成可评审设计、排查跨 GDD |
| <code>game-dev-loop</code> | <code>SKILL/game-dev/tier2/game-dev-loop/SKILL.md</code> | Game development only (game design, engine, playtest). |
| <code>game-engineering-lead</code> | <code>SKILL/game-dev/tier3/game-engineering-lead/SKILL.md</code> | 面向游戏技术架构、ADR、GDD 需求追溯与 Epic/Story 实现规划，按项目选用 Godot 4、Unity 或 Unreal 5，处理性能预算、安全、CI/CD 与遥测；在需要技术评审、可测 |
| <code>game-gdd-writing</code> | <code>SKILL/game-dev/tier3/game-gdd-writing/SKILL.md</code> | Write an executable game design document where every section is a contract for a downstream build st |
| <code>game-liveops-assist-v2</code> | <code>SKILL/game-dev/tier2/game-liveops-assist-v2/SKILL.md</code> | 游戏发行与长线运营的 AI 辅助任务：玩家反馈/工单分类聚簇、内容本地化（术语表翻译与回译抽检）、UGC 审核初筛、买量素材批量制作与版本数据对比、游戏内助手（推荐/NPC 问答/阵容建议/战报）。触 |
| <code>game-production-agent-workflows</code> | <code>SKILL/game-dev/tier0/game-production-agent-workflows/SKILL.md</code> | 设计、实现或审查面向游戏研发效能的工具 Agent 编排。适用于团队规范问答、素材批量预检、构建与发版分诊等需要可引用证据、受控工具和可复跑效能对照的请求。 |
| <code>game-quality-lead</code> | <code>SKILL/game-dev/tier3/game-quality-lead/SKILL.md</code> | 为游戏建立需求与 Story 追溯、自动/手动/烟雾/Playtest 四层 QA 计划，编写复现用例，分级 Bug，维护回归与 flaky 隔离，评审测试证据并给出建议性质量门。用于 QA 策略、测 |
| <code>game-release-ops-lead</code> | <code>SKILL/game-dev/tier3/game-release-ops-lead/SKILL.md</code> | 用于游戏首发、版本更新、字符串冻结、赛季活动与通行证筹备、玩家公告、社区危机及热修回滚：整理跨部门发布清单，核对构建与版本证据，产出内部变更日志和玩家补丁说明，评估本地化覆盖率、Live Ops 日历 |
| <code>game-studio-lead</code> | <code>SKILL/game-dev/tier3/game-studio-lead/SKILL.md</code> | 为多职能、多阶段游戏项目提供统筹方法：诊断现有开发阶段，确认引擎、平台与评审强度，按专业职责分派任务，管理质量门并汇编交付。适用于启动协调、跨专业交接、冲刺推进、发布准备和交付核对；孤立专业问题按能力 |
| <code>gdd-markdown-template</code> | <code>SKILL/game-dev/tier2/gdd-markdown-template/SKILL.md</code> | Create or scaffold a Game Design Document (GDD) in Markdown using a structured 13-section template ( |
| <code>ink-studio-pixel-3d</code> | <code>SKILL/game-dev/tier0/ink-studio-pixel-3d/SKILL.md</code> | 用 Ink Studio 把像素画做成可旋转的三维高斯点场景：先雕 SDF 实体，再 bake 成 splat，最后用 CPU 渲染 PNG 或多角度转台。Use when 用户要安装或试用 ink- |
| <code>one-page-gdd</code> | <code>SKILL/game-dev/tier0/one-page-gdd/SKILL.md</code> | Turn a game concept, system, level, or progression into a single-page visual Game Design Document (O |
| <code>papercraft-diorama-pipeline</code> | <code>SKILL/game-dev/tier0/papercraft-diorama-pipeline/SKILL.md</code> | Turns one sentence into a checkable pop-up papercraft diorama and an MP4 film, using the open-source |
| <code>qa-review</code> | <code>SKILL/game-dev/tier2/qa-review/SKILL.md</code> | Production QA gate for Blender assets using viewport screenshots, validation checklists, naming audi |
| <code>reference-to-3d-scene</code> | <code>SKILL/game-dev/tier0/reference-to-3d-scene/SKILL.md</code> | 从没有源码的公开视频、BV/页面截图，反推一个 3D 网页场景的美术与技术规格，再生成并机器验收一个可运行的单文件场景。Use when 用户贴来 b23.tv / bilibili BV 链接或参考 |
| <code>technical-design-document</code> | <code>SKILL/game-dev/tier1/technical-design-document/SKILL.md</code> | Create a Technical Design Document (TDD) for game development projects. |
| <code>ysm-ai-model-forge</code> | <code>SKILL/game-dev/tier0/ysm-ai-model-forge/SKILL.md</code> | 用参考图一轮生成可用的 Yes Steve Model（YSM / 是史蒂夫模型）Minecraft 玩家模型：先锁 YSM 运行时契约，再编译一次性生成 brief，最后用脚本校验 ysm.json |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- Go game-server coverage is not in the vault yet; route backend/server architecture to <code>hub-software-core</code> until a reviewed <code>game-server-go</code> leaf exists.
