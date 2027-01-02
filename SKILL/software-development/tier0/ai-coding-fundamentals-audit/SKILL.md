---
name: ai-coding-fundamentals-audit
description: 用五个软件基本功给「AI 辅助编码工作流」做一次可打分的体检：共享设计概念、通用语言、反馈循环与 TDD、深模块、设计接口委托实现。输入一份自报 JSON brief（20 项能力开关 + 9 个计数指标 + 1 个布尔），输出 0–100 分、阶段就绪（baseline 40 / structured 65 / adaptive 85）、独立阻断项与下一步动作。Use when 用户说「审一下我们的 AI 编码流程」「vibe coding 之后项目越来越难改」「spec-to-code 对不对」「Grill Me / 通用语言 / TDD / 深模块这套怎么落地并量化」「给 AI 编码规范做验收」；不用于：审计代码本身（脚本不读仓库）、评测模型强弱、替代代码评审。
version: "2027.01.02"
license: MIT
metadata:
  category: software-development
  outputs: audit report (text or JSON)
---

# AI 编码基本功审计

Matt Pocock 在 AI Engineer Europe 的结论只有一句：*代码不便宜，坏代码比以往任何时候都贵*。AI 在好代码库里表现得非常好，
在难改的代码库里把赏金全堵死。所以软件基础不是怀旧，是让 AI 产出能被接住的前提。这个 skill 把他给的五条技巧
做成一份可打分的体检表：**它审的是工作流设计有没有装进这五条，不审代码质量，也不读你的仓库。**

## 五个维度、二十项能力

每项能力只有「启用 / 未启用」两种状态，启用记 5 分，满分 100。启用必须附一条证据定位（`kind:id`，语法见「输入契约」）。

| 维度 | 能力 | 一句话定义 | 对应原片 |
| --- | --- | --- | --- |
| shared_design_concept 共享设计概念 | interrogation_before_plan | 出计划前，AI 先被明确要求反复盘问需求 | Tip 1（Brooks 的「设计概念」；Grill Me） |
| | design_tree_walk | 盘问沿设计树逐枝进行，逐个解决决策间依赖 | 同上 |
| | concept_handoff_artifact | 盘问记录会转成 PRD 或 issue 交给执行方 | 同上 |
| | no_eager_plan_mode | 规则禁止在共识达成前产出计划资产 | 讲者个人偏好：先盘问出共识，而不是用他所用工具的默认 plan mode（针对 Claude Code 的个人观点） |
| ubiquitous_language 通用语言 | glossary_generated_from_code | 术语表由脚本从代码库扫出，不是手写 | Tip 2（DDD 通用语言） |
| | glossary_in_context | 盘问与规划时术语表一直在上下文里 | 同上 |
| | term_discipline | 代码、文档、与 AI 的对话使用同一套术语 | 同上 |
| | glossary_maintenance | 术语变动时术语表有更新机制 | 同上 |
| feedback_loops_and_tdd 反馈循环与 TDD | static_types | 反馈循环里有静态类型检查 | Tip 3（「反馈的速率就是速度上限」） |
| | runtime_access | 前端或应用类工作给 AI 可观察的运行环境 | 同上 |
| | automated_tests | 有自动测试在循环里 | 同上 |
| | small_steps_tdd | 规则要求先写测试、让它过、再重构的小步节奏 | 同上 |
| deep_modules 深模块 | module_map_known | 模块地图有文档且被人掌握 | Tip 4（Ousterhout 深模块） |
| | few_deep_modules | 模块少而深、接口简单，而不是多而浅 | 同上 |
| | interface_tests | 测试打在模块接口边界上 | 同上 |
| | architecture_refactor_routine | 有一套可重复的「把相关代码包成深模块」步骤 | 同上 |
| interface_first_delegation 设计接口、委托实现 | interface_designed_by_human | 接口由人设计并评审 | Tip 5（灰盒；Kent Beck「每天投资设计」） |
| | implementation_delegated_with_boundary | 非关键模块的实现委托给 AI，边界有测试 | 同上 |
| | prd_specifies_module_changes | PRD / 计划写明改哪些模块与接口 | 同上 |
| | daily_design_investment | 每次改动都投入设计，不从设计里撤资 | 同上 |

## 三档与关键能力

| 阶段 | 分数线 | 必须启用的关键能力（不能靠别的分数抵消） |
| --- | --- | --- |
| baseline | 40 | interrogation_before_plan、automated_tests、static_types、module_map_known |
| structured | 65 | 以上 + glossary_in_context、small_steps_tdd、few_deep_modules、interface_tests |
| adaptive | 85 | 以上 + concept_handoff_artifact、term_discipline、architecture_refactor_routine、interface_designed_by_human |

就绪（READY）= 分数达线 **且** 该档关键能力全部启用 **且** 没有阻断项。警告只提醒，不改就绪状态。

## 六个独立阻断项（任一命中即 NOT_READY）

| 键 | 条件 | 它在说哪句原话 |
| --- | --- | --- |
| plan_without_interview | plans_without_interview > 0 | 没被盘问就出计划，等于没有共享设计概念 |
| glossary_unused | 有术语表但术语出现在代码里的比例 < 0.5 | 术语表成了文档，不是语言 |
| outrunning_headlights | lines_per_feedback_event ≥ 300 | 车灯照不到那么远：一次写太多再验证 |
| shallow_spaghetti | 浅模块占比 ≥ 0.6 且没有重构例程 | AI 走不通自己造的地图 |
| critical_delegated_unreviewed | 关键模块被当灰盒委托且无人审 > 0 | 财务这类模块不能只看接口 |
| spec_to_code_blind | 不看代码只改 spec 重生成，且没有自动测试 | 这就是换了名字的 vibe coding |

十条警告：启用盘问但问题数少于 10 个（讲者自述为 40 到 100 个）；有运行环境访问却不限步长；在接口测试却没深模块；生成术语表却不维护；
人设计接口但 PRD 不写模块变更；知道模块地图却不用统一术语；module_total 为 0 使深模块检查空转；glossary_terms 为 0 却启用了术语表能力，使覆盖阻断空转；
启用 few_deep_modules 却浅模块占比 ≥ 0.6；启用 small_steps_tdd 却每次反馈前改动 ≥ 300 行（最后两条是「声明与计数矛盾」）。

## 输入契约

brief 是一个 JSON 对象，顶层只允许五个键：`name`（原始长度 1–80 字符，首尾不得有空白）、`stage_claim`（`baseline` / `structured` / `adaptive`）、`dimensions`、`metrics`、`notes`（≤ 4000 字符，可省略）。
`name` 不得含任何控制字符（含换行、制表）、格式控制符（Unicode Cf）、行/段分隔符（Zl/Zp）、孤立代理项或非字符码位；`notes` 仅额外允许换行与制表，其余限制相同。

- `dimensions` 必须恰好包含五个维度键；每个维度必须同时含 `capabilities` 与 `evidence` 两个对象（无启用能力时 `evidence` 为 `{}`）；`capabilities` 恰好包含该维度四项能力、值为布尔；每项启用能力在 `evidence` 里要有定位，未启用能力也可带定位。
- 证据定位 `kind:id`：`kind` 2–32 个字符，取自字母、数字、`+` `.` `-`；`id` 1–200 个可打印 ASCII、不含空格、以 ASCII 字母或数字开头（例如 `doc:glossary.md`、`ci:unit-tests`、`doc:a/b/c.ts#L10-L20`）。
- `metrics` 必须恰好包含十个键：`questions_before_plan`、`glossary_terms`、`glossary_terms_in_code`、`lines_per_feedback_event`、`module_total`、`shallow_modules`、`critical_modules_total`、`critical_modules_delegated_unreviewed`、`plans_without_interview` 为 0–1,000,000 的整数；`regenerates_without_reading` 为布尔。
- 交叉规则：`glossary_terms_in_code ≤ glossary_terms`、`shallow_modules ≤ module_total`、`critical_modules_delegated_unreviewed ≤ critical_modules_total`。
- 文件 ≤ 2 MB、UTF-8（可带 BOM）；重复键、未知键、类型不符、畸形 JSON（含超大整数与超深嵌套）一律 `error:` 退出 2。

怎么判定一项能力「启用」：只有当仓库、配置或流程里存在可指认的产物或规则（例如 `.claude/skills/grill-me`、`tsconfig.json` 的 strict、CI 里的测试作业、术语表文件）并且能写出它的 `kind:id` 时才填 true；拿不准填 false。拿不准指标就填 0 并在 `notes` 写明「未测」，对应的空转警告会提醒你。

`--json` 形状：`brief` 是输入原样；`normalized` 是拍平视图（`capabilities` / `evidence` / `metrics`；`evidence` 只收录启用能力的定位，`name` 与输入逐字相同）；`result` 里 `blockers` 是 `[key, message]` 二元数组，`warnings` / `reasons` / `next_actions` / `missing_critical` 是字符串数组。脚本只用 Python 标准库，Python 3.8+ 即可（本包在 3.13 上验证）。

指标口径：`questions_before_plan` 最近一次计划前的盘问数；`glossary_terms` / `glossary_terms_in_code` 术语表条数与其中能在代码里搜到的条数；
`lines_per_feedback_event` 两次验证事件之间的中位改动行数；`module_total` / `shallow_modules` 模块总数与接口复杂、功能少的浅模块数；
`critical_modules_total` / `critical_modules_delegated_unreviewed` 关键模块数与其中当灰盒委托、无人审实现的数；`plans_without_interview` 没盘问就产出的计划数；
`regenerates_without_reading` 是否存在不看代码只改 spec 重生的做法。

## 用法

1. 复制 `templates/fundamentals-brief.json`（所有指标为 0、能力全关，必须逐项填写），填 true/false、证据定位和指标。指标是你自己数的，来源写进 `notes`。`examples/` 下有三份可直接运行并达标的参考填法：`baseline-ready.json`（40 分）、`structured-ready.json`（80 分）、`adaptive-ready.json`（100 分），它们的指标是虚构的示例值。
2. 运行 `python scripts/fundamentals_audit.py <brief.json>`；加 `--json` 给机器（`brief` 是输入原样、可回灌；`normalized` 是拍平视图；`result` 是结论），加 `--strict` 让 NOT_READY 返回 1。
3. 先修输出里的 `fix blocker`，再补 `critical missing`，最后按 `enable N more` 补分。退出码：0 正常（含 NOT_READY），1 仅 `--strict` 下 NOT_READY，2 输入非法。

```bash
python scripts/fundamentals_audit.py templates/fundamentals-brief.json
# ai-coding-fundamentals-audit 2027.01.02
# brief: service-name  stage: baseline (floor 40)
# score: 0/100
# dimensions:
#   shared_design_concept        ----    0  共享设计概念：先被追问到共识，再允许出计划
#   ubiquitous_language          ----    0  通用语言：人与 AI 用同一份术语表说话
#   feedback_loops_and_tdd       ----    0  反馈循环与 TDD：类型、运行环境、测试、小步走
#   deep_modules                 ----    0  深模块：少而深的模块，接口简单，边界可测
#   interface_first_delegation   ----    0  设计接口、委托实现：人管边界与接口，AI 管实现
# blockers: none
# warnings:
#   - module_total is 0; shallow-share and deep-module checks are vacuous for this brief.
# critical missing: interrogation_before_plan, automated_tests, static_types, module_map_known
# readiness: NOT_READY  (score 0 below baseline floor 40; critical capabilities not enabled: interrogation_before_plan, automated_tests, static_types, module_map_known)
# next actions:
#   - enable interrogation_before_plan and cite evidence
#   - enable automated_tests and cite evidence
#   - enable static_types and cite evidence
#   - enable module_map_known and cite evidence
#   - enabling the 4 missing critical capabilities adds 20 points; enable 4 more non-critical capabilities to reach the floor
```

## 证据分层

| 层 | 含义 | 允许用途 |
| --- | --- | --- |
| 实测 | 本仓库跑过的退出码、计数 | 可直接作为结论证据 |
| 转写 | 英文 ASR 逐字稿（全文 references/transcript-full.txt；按时间窗机械摘录的 references/transcript-excerpts.md；画面双语字幕 OCR 摘录 references/frame-ocr-excerpts.md） | 可引用，专名需按 references/source-evidence.md 校正 |
| 自述 | 讲者自己的说法（仓库约 1.3 万 star、问题数 40 到 100、比 plan mode 更好） | 只能写成「讲者称」 |
| 推断 | 本 skill 的操作化 | 必须标注为推断，并给证伪条件 |

## 边界与诚实声明

- 二十项能力、三档门槛、六个阻断阈值与十条警告全部是本 skill 的操作化，**不是讲者给的数字**；讲者只给了五条原则与若干经验值。
- 脚本只校验 brief 的形状与算术，不读取仓库、日志或 Agent 会话，不验证证据指向的文件是否存在，也不衡量代码质量。
- 原片是英文演讲的机器转写加画面双语字幕的 OCR，专名有 ASR 错拼；引用时按 `references/source-evidence.md` 校正。
- 讲者引用的书与说法（A Philosophy of Software Design、The Pragmatic Programmer、The Design of Design 三本书，DDD 通用语言概念，以及 Kent Beck 的一句格言，详见 references/source-evidence.md）均经由讲者转述，本 skill 未独立核对原文。

## 自测

`python scripts/selftest.py` → 全部 PASS 才算包完整；它覆盖评分、三档、关键能力、六个阻断的边界、十条警告、数十种非法输入（含畸形 JSON）、退出码与 JSON 形状，并验证自测框架本身会报失败。
