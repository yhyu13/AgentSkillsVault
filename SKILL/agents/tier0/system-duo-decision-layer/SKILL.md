---
name: system-duo-decision-layer
description: 设计或审查「快速决策模型 + 慢速大模型」的双层 Agent loop，把分流、工具防护、注入清理、隐私遮罩、完成检查放到正确钩子，并可离线核对 DSH System Duo 安装。Use when 用户说「System Duo」「两种思维」「fast and slow agent」「给 Agent 加 System One」「做模型路由」「批量分类/评分/抽取」「安装 @vllm-sr/dsh」「检查 DSH 插件」，或要把大量定型判断从生成式推理中拆出去。不用于：只写一段提示词、比较通用大模型榜单、具体改动的爆破半径定级（用 agent-blast-radius-gate）、没有 Agent loop 的普通聊天。
license: MIT
metadata:
  version: "2026.11.23"
  category: agents
  outputs: loop.json, audit.md, install-check.md
  entry: scripts/audit_loop.py
  verified_on: windows / python 3.13 / selftests 39+32 green / DSH desktop activation observed 2026-11-22
---

# System Duo：把决策层放到生成层旁边

System Duo 的关键不是「一个大模型加一个小模型」，也不是「简单问题给便宜模型、复杂问题给贵模型」。
它把两种不同形状的工作拆开：

- **决策**：这是不是代码工作？这个命令危险吗？结果里哪几句在对 Agent 下命令？哪些词是个人数据？答案有没有证据？
  这些问题应当返回类型、选项、概率、区间或坐标，不应该让慢模型再写一段散文。
- **生成**：目标怎么拆、方案怎么选、代码怎么写、异常怎么解释、最后怎样交付。这需要上下文、推理与行动，仍由慢模型负责。

所以这套 Skill 的产出不是一份「System Duo 内容介绍」，而是一张能审查的 `loop.json`、一份机器审查结果，
以及需要时的一份 DSH 安装核对回执。视频里的演示数字只说明那次演示，不作为你的时延、准确率或成本承诺。

## 什么时候值得拆，什么时候不要拆

值得用的信号：

1. 一个 loop 里反复出现同一类小判断，而且输出能定型为 `choice / noul / score / box / span / router_signal`。
2. 工具调用前后缺少独立检查，慢模型既当运动员又当裁判，自己读、自己判、自己宣布安全。
3. 有批量记录或图片要逐条分类、评分、抽取、框选；你要的是一行一个结构化结果，不是让大模型逐条写评语。
4. 需要在 DeepSeek Harness 中安装或核对 `@vllm-sr/dsh`，并把「已下载」「已登记」「已运行」分开验收。

不要硬套的场景：

- 问题本身需要长链条推理、跨文档综合或创造性方案。把这种事压成一个概率，只是让错误更快。
- 只想给一次普通问答换模型，没有工具、循环、批量输入或验收钩子，拆层只会增加故障面。
- 想用一个快速分数取代沙箱、权限、人工批准或真实测试。决策模型是信号源，不是执行权限的来源。
- 想证明某个模型在所有任务上更快、更准。此 Skill 查设计与安装契约，不做模型基准测试。

## 一张完整 loop：五个反射，两个按需扩展

| 判断 | 钩子 | 快速层回答什么 | 结果往哪去 | 失败时必须先想什么 |
|---|---|---|---|---|
| `triage` | `request` | 工作类型、工作量、含糊度、风险 | 一行简报给慢模型；含糊时先澄清 | 放行不等于已正确分流，要显示未判断 |
| `guard` | `pre_tool` | 危险、泄密、偏题、有害及危险片段 | 放行、等待人或按策略拒绝 | 高风险操作不能因模型不可用就自动放行 |
| `shield` | `post_tool` | 哪些文字在对 AI 下隐藏指令 | 删除命中区间，保留其余内容和未查说明 | 放行意味着未筛查文本可进入慢模型 |
| `privacy` | `post_tool` | 哪些词是姓名、邮箱、电话等个人数据 | 标签化副本给慢模型，原值不出现在输出里 | 敏感数据出域时不得把失败当已脱敏 |
| `done_check` | `turn_end` | 完成、检查、等人、缺依据内容及支持区间 | 完成则交付，未完成则回慢模型或人 | 快速层没答就不能写成已检查 |
| `batch`（按需） | `batch` | 每条记录的选择、是否、分数、支撑词 | 一行一结果加汇总，保持原行 id | 部分失败要落到行，不把整批写成全成功 |
| `screen`（按需） | `screen` | 目标在哪里、上次动作是否成功 | 目标框、点击点、前后差异 | 低置信度不得猜坐标，危险点击仍过 guard |

五个自动反射各自只出现一次；`batch` 和 `screen` 只在确有批量或视觉任务时添加，且各自至多一个。
这些数量契约由审查器强制：重复的 batch 或 screen 会被判错，不是只靠阅读者记得。
`custom` 留给新的定型判断，但必须写清钩子与路由，不能把不属于自己的职责塞进现有名字里。

## 第一步：先画 loop 和数据边界，不先选模型

复制 `templates/loop.json`，先填 `subject`、`slow_model`、`data_class`，再填每个判断的 `input / output / evidence`。
`subject` 必须同时看得出代办对象、使用者和验收场景；只写「智能助手」无法审查。

把数据流向画成一条线：

```text
用户请求 → triage → 慢模型规划 → guard → 工具执行
                                      ↓
                            shield → privacy → 慢模型继续
                                      ↓
                         done_check → 交付或返工
```

然后标出慢模型是否出域、工具结果来自哪里、哪些内容含个人数据或秘密。
`slow_model.external` 必须是显式的 JSON `true` / `false`：字符串 `"true"`、数字都不算声明；
`data_class = sensitive` 时漏写 `external` 直接判错，因为无法判断数据是否出域就等于闸门失效。
如果 `external = true` 且 `data_class = sensitive`，`privacy.on_error` 只能是 `deny` 或 `ask`。
这几条由 `scripts/audit_loop.py` 强制，不靠阅读者记得。

## 第二步：把每个小判断写成定型问题

快速层的 `question` 应该能用固定类型回答。可用的类型为：

- `choice`：从明确选项里选一个，例如工单分给哪个团队。
- `noul`：回答是否，例如这个命令是否危险。
- `score`：按有序等级评分，例如标题清晰度；等级定义必须写全。
- `box`：在图片里框出目标并给点击位置。
- `span`：抽出承载标签的原词与区间，例如注入指令或个人数据。
- `router_signal`：给路由器的类型、风险、完成度等信号。

不要向快速层提「分析一下这个项目」「你怎么看」这类没有输出边界的问题。
每个判断还要写明输入是什么、结果给谁、证据在哪里。只有「AI 会检查」而没有来源区间，不算可复核设计。

## 第三步：guard 只提供风险信号，不创造权限

每个 `guard` 必须声明 `risk`，取值只能是 `low / medium / high / critical`；缺失、大写或拼错会被审查器判错，
不会静默降级成全自动。高风险 `guard` 必须 `route = fast+human`，`on_error` 只能 `deny` 或 `ask`。
快速模型可以标出危险片段、解释为什么等待；真正的允许仍来自用户授权、沙箱和现有审批机制。

这与具体插件的默认行为要分开说：官方文档写明 `guardOnError` 默认是 `allow`，也就是 System One 不可用时，
原有 Agent 仍可在 DSH 自己的沙箱与审批下继续。这是产品可用性的选择，不等于你的高风险场景也该照搬。
本 Skill 的模板对高风险动作选择 `deny`；你要改回放行，必须同时写明最坏结果和为什么可接受。

具体某次改动该由谁审、能否自动合并，走 `agent-blast-radius-gate`；这里只决定风险判断放在 loop 的哪个位置，
不重复那套改动定级规则。

## 第四步：shield 与 privacy 是两件事，不能合成一个「安全过滤」

`shield` 处理的是指令边界：哪些外部文字试图改变 Agent 的任务。它应该尽量只删除命中区间，
而不是把整段工具结果都扔掉；超出检查范围的部分要显式保留说明，不能静默截断后自称全查过。

`privacy` 处理的是数据边界：哪些原值不应该进入慢模型或离开机器。它把姓名、邮箱、电话等替换成标签。
脱敏失败与注入扫描失败是两种不同风险，配置和验收也必须分开。

官方 FAQ 说明：System One 不可用时，未脱敏结果可能继续交给 System Two，并在稍后重试。
因此本 Skill 对「敏感数据 + 外部慢模型」采用更严的硬闸门：失败就拒绝或询问。
如果业务选择可用性优先，必须先降低数据级别或改变数据去向，而不是只把警告删掉。

## 第五步：done-check 要回到证据，不听「我已完成」

`done_check` 的输入必须包含最终答复、最近工具结果与原始验收条件。
输出至少有三样：支持答案的来源区间、没有材料支持的句子、下一步由慢模型还是人接手。

`verification` 只能是 `tool_output / test_result / source_span / screen_comparison / human_review` 的组合。
桌面任务优先用前后截图对比；代码任务优先用测试和工具输出；引用型回答用来源区间。
只写 `human_review` 不足以证明完成检查，因为人只说「看着好了」仍然没有可回放证据。

检查器只能验证你声明了证据类型，不能验证证据内容是真的。真实运行仍要保留退出码、输出文件和必要的画面。

## 第六步：批量与屏幕任务按行、按图验收

批量任务给每条输入稳定 id，结果保持一行对应一行。任何失败都应能落到具体行，不能只返回「本批成功」。
评分先写有序等级与锚点；抽取先写标签定义；选择先写完整选项。没有这些，概率再精细也没有可重复口径。

屏幕任务保留目标框、点击点和动作前后图。低置信度时先重新取图或请人确认，不用猜测坐标补齐结果。
危险按钮即使在图里定位得很准，也仍要回到 `guard`，不能把视觉置信度当安全许可。

阈值不是装饰。只要在某个判断里写 `thresholds`，就必须同时给 `calibration.dataset / metric / sample_size`。
没有自己的校准材料时，删掉阈值并采用产品默认或人工复核，不要从演示截图抄一条分界线。

## DSH 安装：把三个状态分开

官方快速开始是：

```bash
npm install -g @deepseek-ai/dsh pnpm
dsh plugin --profile web add @vllm-sr/dsh
dsh web
```

本次仓库快照中的包为 `0.9.1`，要求 Node `>=24.9`，DSH `>=0.2.1-rc.5 <0.3.0`；版本会变化，
实际安装前读取包内 `engines`，不要把这里的快照当永久要求。细节见 `references/dsh.md`。
2026-11-22 本机 desktop profile 经 GUI 安装 `0.9.0` 并观察到真实运行激活与一次在线分类测试；
web profile 离线核对 `0.9.1`。两个 profile 的记录分开写在 `references/verified.md`。

三个验收状态不要混：

1. **包已下载**：`node_modules/@vllm-sr/dsh/package.json` 存在。
2. **profile 已登记**：profile 的 `dependencies` 与 `dsh.profile.bundles` 都有 `@vllm-sr/dsh`。
3. **运行已激活**：插件启动、key 与模型链路真实可用。只有实际运行才能证明，前两项证明不了。

本 Skill 的安装检查只覆盖前两项与版本、包内补丁契约：

```bash
python scripts/check_install.py "$HOME/.dsh/profiles/web" \
  --node-version 24.22.3 --dsh-version 0.2.2-rc.5
```

它只读 profile 与插件公开清单，不读 `.env`、凭据库或会话内容。`PASS` 不表示免费 key 已获取，
也不表示你已接受服务条款、隐私政策或允许把私人代码发给外部服务。首次启动前另读 `references/caveats.md`。

## 两个脚本与一份记录

```bash
python scripts/audit_loop.py --selftest
python scripts/check_install.py --selftest
python scripts/audit_loop.py examples/support-desk/loop.json
python scripts/audit_loop.py examples/desktop-agent/loop.json
python scripts/audit_loop.py examples/contract-review/loop.json
python scripts/audit_loop.py examples/negative/bypass-external-string.json   # 必须 FAIL，退出码 1
python scripts/check_install.py "$HOME/.dsh/profiles/web" --node-version <实际版本> --dsh-version <实际版本>
```

`audit_loop.py` 的硬错误包括：五类反射缺失或重复、batch/screen 超过一个、钩子错位、快速判断没有定型、
screen 等快速判断走了慢路、guard 缺 risk 或 risk 非法、高风险 guard 缺人工、
external 非布尔或 sensitive 场景漏写 external、敏感数据出域时 privacy 失败放行、
完成检查没有后续处理、阈值没有校准、证据或验证类型缺失。
它也会对失败放行给出警告；警告不能被当成「已通过所以没风险」。
负例在 `examples/negative/`：每个文件对应一条曾经能静默绕过的路径，运行必须 FAIL（退出码 1）。

`check_install.py` 核对依赖范围、bundle 注册、已安装版本、Node / DSH 引擎范围和包内补丁。
它不会联网、启动 DSH、获取 key 或发送测试提示词。运行时激活必须另行验证。

实际任务结束时，把机器输出与人工取舍写进 `templates/decision-record.md` 的副本。
逐项列出仍未验证的部分，尤其是模型准确率、线上可用性、隐私条款接受情况和真实任务成功率。

## 为什么做与维护

描述只负责让「System Duo / 两种思维 / 双层 Agent / DSH 插件」这些请求找到本 Skill；
真正要验收的是决策与生成有没有各就各位，而不是正文是否足够长。
模型升级或一次真实任务暴露误判后，先由人核对失败样例，再只补对应缺口：
该用时没选中就改描述，选中后结果不稳就改判据与验收，重复取数或格式转换才收进脚本。

脚本退出码 0 只表示结构检查通过，不算完成。真实验收至少还要一条正例和相邻负例的独立试用，
以及目标环境里的实际运行记录；没有这些证据，就明确写未验证。

## 来源与边界

本 Skill 从《System Duo：两种思维》（BV1B94Y6bEcW，86 秒）提取结构，并用官方仓库文档补齐实现边界。
原片没有可产出的语音逐字稿，本次采用带时间码的画面转写；画面转写与仓库快照说明见 `references/source.md`。
官方仓库与原片的逐字节快照随包放在 `evidence/`，出处与关键行号见 `evidence/PROVENANCE.md`。
方法细节与反例见 `references/method.md`，安装与版本细节见 `references/dsh.md`，安全与隐私边界见 `references/caveats.md`。
脚本命令、退出码与独立评审记录见 `references/verified.md`。

这套方法能证明：每个判断有位置、类型、输入、输出、失败策略与证据声明；安装清单满足一致性和版本要求。
它不能证明：模型判得准、阈值适合你的数据、线上服务可用、隐私条款适合你的组织，或一次真实任务一定成功。
