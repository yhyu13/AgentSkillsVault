---
name: dsh-delegate
description: "Use when a task passes the quantified fit gate for delegating to the local DeepSeek Harness cli-worker subagent (dsh --profile cli-worker): bulky intermediate output (test/build logs, repo-wide grep, bulk mechanical edits across many files) with a self-contained spec, a machine-checkable exit command, and a result compressible to a short structured report. 适用于通过 fit gate 的高中间量任务。不用于小修、单文件阅读、需要对话上下文、架构或品味判断、交互或视觉工作——默认不委派，在主会话直接做。"
version: 1.1.0
metadata:
  category: agents
  created_by: agent
---

# dsh-delegate：只把「高中间量、低结果量」的活委派给 dsh cli-worker

本技能的默认答案是**不委派**。只有任务同时通过下文 fit gate 的全部条件，委派才是净收益；任何一条答不上来，就在主会话直接做，并用一句话向用户说明未委派的原因。不要因为任务「步骤多」「跨文件」就委派——多步不等于高中间量。

成本模型（粗算即可，目的是挡住小活）：

```
净收益 ≈ 避免的中间 token × (1 + 历史租金) − (prompt 输出 token + 结果输入 token + 验证输入 token + worker 固定开销折算)
```

- 中间 token 进了主会话不会只花一次：它留在对话历史里，后续每一轮都要重新占用上下文（历史租金）。中间量越大、会话越长，这项越贵，这是委派真正省钱的地方。
- worker 不是免费进程：冷启动、profile 合成（cli-worker 共 102 个 `@deepseek-ai/*` 插件）、系统提示与工具定义都是实打实的输入开销，worker 侧的中间输出同样计费。委派通常不减少**总量** token，它减少的是**主会话上下文**里的 token。所以总量账必须算：小活必然亏。
- 粗判线：**估算中间量不到约 8000 token（约 32000 字符输出）时，一律不委派。** 这条线以下，prompt 写作 + 结果回读 + 主会话复验的开销几乎必然超过省下的量。

## 1. Fit gate（委派前 30 秒自检，全部通过才委派）

对每个条件给出数字或具体命令；写不出数字即视为不通过。

- **G1 中间量达标（满足任一）**：预计工具调用 ≥ 10 次；或预计读取/触及文件 ≥ 15 个；或单次日志输出 ≥ 20000 字符且预期 ≥ 3 轮测试/构建迭代；或粗估中间输出 ≥ 8000 token。
- **G2 结果可压缩**：回报能限定为结构化短报告，预计 ≤ 2000 token，且 ≤ 中间量的 1/5（比值最好 ≥ 10:1）。典型形态：通过/失败计数、首个错误摘录、改动文件清单、grep 计数。
- **G3 任务书自包含**：不看聊天记录也能写完，篇幅 ≤ 30 行（约 ≤ 1200 token），包含目标、工作目录、相关路径、允许改动、禁区、已知证据（摘录 ≤ 30 行）、验收命令。需要倾倒对话历史或 > 2000 token 背景才能交代 = 不通过。
- **G4 机器验收存在**：现在就能写出 1–2 条验收命令及期望结果（exit code 0、某个旧符号 grep 计数 = 0、测试全绿尾行）。主会话能独立复现，不依赖 worker 自述。
- **G5 机械可执行、无中途判断**：分支是预定义的「若现象 X 则处理 Y」；需要 worker 中途定方向、做架构/品味/取舍判断的决策点为 0（已由主会话定好并写进任务书的除外）。
- **G6 无交互**：全程不需要用户确认、看界面、登录、等待任何外部输入。worker 是一次性 headless 执行，无法来回交互。
- **G7 验证便宜**：主会话验证预计 ≤ 中间量的 1/3 且 ≤ 约 2000 token——`git diff --stat` + 一条验收命令的尾部输出 + 抽查 ≤ 3 处关键 diff 即可。若验证必须重读全部文件或重做一遍工作 = 不通过（这类任务的信号本来就该留在主会话）。
- **G8 范围可围栏、无秘密**：允许改动的路径可枚举、禁区可写明；任务不需要密钥、token、凭据或登录态才能完成。

全过 → 按第 3 节协议委派。任一不过或任一**不确定** → 默认不委派。不要先委派再补条件。

## 2. Anti-fit（NEVER 清单，命中任一就不要委派）

- **小修与单文件活**：一次工具调用能解决、一句话能答、单个小问题、改一两个文件、修一个错别字或一行逻辑。旧口径「跨 2 个文件」远在门槛之下，照旧直做。
- **探索即目的的阅读**：单文件或少数文件阅读、代码讲解、需要主会话亲自理解代码才能继续推理的场景。委派回来的摘要会丢行号与细节，主会话最后还是要重读，白付一遍中间量。
- **未知根因的排错**：根因未明、需要形成和排除假设时，判断留主会话。可以先在主会话看错误摘录定性，再把定性后的机械修复循环（ if-then 已知）送过门。
- **需要对话上下文的任务**：依赖本轮会话的决策、已否决方案、命名约定、用户口头偏好。worker 看不到这些，猜错的代价是整轮返工。
- **强判断任务**：架构设计、方案取舍、品味与视觉方向、逐行代码评审。结果不可压缩成计数/清单，G2/G5 必然不过。
- **交互与视觉工作**：看界面边操作、看效果边调、等用户确认方向。headless worker 做不到，主会话做或拆开只委派离线部分。
- **需要秘密或登录态**：任务离不开凭据文件、token、cookie、账号会话。不要把秘密写进 prompt，也不要让 worker 回传凭据内容。
- **用户明确禁止子代理**：服从用户，直接在主会话完成，不绕行。
- **无机器验收或验证昂贵**：「优化一下」「全面检查」式无范围无验收的任务；以及为了确认 worker 没做错必须重做全部工作的任务。

## 3. 委派协议

### 前置条件（本机已核实环境，2026-12-16 只读核实）

- **binary**：`dsh` 0.2.2-rc.5，Windows 入口 `%LOCALAPPDATA%\npm-global\dsh.cmd`；PowerShell 下 `dsh.ps1` shim 可能被执行策略拦截（UnauthorizedAccess），改用 `dsh.cmd`。
- **profile**：`DSH_HOME` 指向本机 dsh 配置目录（本机为 `C:/Users/User/.dsh`），`cli-worker` 存在（同目录还有 acp、desktop、headless、web）。
- **默认模型**：cli-worker 的 `agent-default-model` 当前为 provider `xd`、model `meta/muse-ember-1.1`（旧稿的 deepseek-v4.1-flash 默认值已不准确，以 `--dump-config` 合成结果为准）。同 provider 登记 `deepseek/deepseek-v4.1-flash`、`google/gemini-3.8-flash`，可切换（见下）。
- **关键插件**：合成配置共 102 个 `@deepseek-ai/*` 包，含 tool-result-pruner（阈值 4000 字符，保留头尾各 1000 字符）、PTC 运行时、headless、plugin-manager。修剪在 worker 进程内发生：单条工具结果超阈值只保留头尾，所以主会话更不能要求回传整段日志。
- **权限预设**：cli-worker 默认 danger-full-access 且 approval never——worker 写文件不会先问，范围只能靠任务书的允许/禁区围栏与返回后验证（见第 4 节）。插件增删（`dsh plugin --profile cli-worker <pnpm-args>`）会改本机配置，属变更动作，事先取得用户同意；本技能检查脚本只读、不增删。

先跑随附只读检查脚本确认环境（只打印 binary 路径、版本、profile 清单与默认模型，不启动模型任务、不改配置）：Windows 用 `scripts/check-dsh-env.ps1`，bash 用 `scripts/check-dsh-env.sh`。检查不过直接回退主会话（第 5 节），不要新建 profile、不要安装任何东西。

### 执行命令

```bash
# 一次性任务：任务书必须自包含（模板见 examples/delegation-prompt-template.md，含 fit-gate 自检区）
dsh --profile cli-worker "<task>"

# 结构化事件流：主会话只取最终结论，不拉过程日志回上下文
dsh --profile cli-worker --json "<task>"
```

Windows PowerShell 下把 `dsh` 换成 `dsh.cmd`。

**切换模型（文件 patch，已验证；内联 JSON 已实测失败，不要再用）**：当前版本 `--patch` 接收**文件路径**（`dsh --help` 原文："extra patch-list overlay applied after the profile layer"）。内联 JSON 字符串会被当作文件名打开并报 ENOENT、退出码 1（2026-12-16 已复现）。正确做法是 YAML overlay 文件，按 `id` 合并进 profile 层之后：

```yaml
- id: agent-default-model
  config:
    provider: xd
    model: google/gemini-3.8-flash
```

```bash
dsh --profile cli-worker --patch ./gemini.patch.yml "<task>"
```

该写法已用 `--dump-config` 验证：带 `--patch` 时合成配置中该 model 变为 `google/gemini-3.8-flash` 且退出码为 0（未发起真实模型调用）。切回默认：去掉 `--patch`，或把 model 改回 `meta/muse-ember-1.1`。完整命令表与排错见 `references/command-paradigms.md`。

**证据等级**：已验证的是 profile 合成、默认模型取值、文件 patch 生效；一次性执行与 `--json` 的运行时行为未用真实模型任务复验（会真实调用并收费）。新环境首次委派先用一个过门的小任务试跑回报格式——这是环境冒烟例外，不代表小活平时可委派。

### 任务书与回报格式

1. **先填自检区，再写任务书**：用 `examples/delegation-prompt-template.md`，顶部 fit-gate 自检区（主会话填、发送前核对，不必发给 worker）逐项写数字；任一不过就在主会话做，不要把自检区当流程凑数。
2. **范围最小且明确**：一个委派只做一件事，写明允许路径与禁区。反例：「全面检查并优化一下」——无范围、无验收，必然越界或空转。正例：「在现有仓库修复 `src/auth` 下 login 相关测试失败，只允许修改 `src/auth` 内文件；运行验收命令并回报改动清单与退出码」。
3. **日志留 worker 内**：只摘关键报错行（≤ 30 行）进任务书；要求 worker 只回最终结论与尾部汇总，不要整段编译/测试日志。
4. **结构化回报四项，缺一视为未完成**：改动文件列表；实际运行的测试/构建命令与 exit code；关键结论；未做事项与存疑点。
5. **探索与修改分开**：需要先定位再改的任务，先让主会话（或只读委派，但必须过门）完成定位并确认方向，再委派有界修改。把「查清并顺便改掉」打包容易失控且无法按 G4 验收。

## 4. 返回后验证（主会话必须执行，预算按 G7）

- [ ] 列出 worker 声称的改动文件与测试结论，四项回报齐全；缺项标注为未验证。
- [ ] `git status` 与 `git diff --stat` 对照实际改动：有无范围外文件、误改、调试残留或临时文件（这是最便宜的第一道筛）。
- [ ] 亲自运行任务书指定的验收命令，只看尾部输出与 exit code，确认 0；worker 自述「通过」不算证据。
- [ ] 抽查 ≤ 3 处关键 diff：逻辑正确、没有顺手重构范围外代码、没有把密钥写进仓库。
- [ ] 按原授权范围核对：委派不等于批准写入/发布/推送/合并；worker 只应改动任务书允许的路径。越界即回滚该部分并如实报告，不借委派扩大范围。
- [ ] 向用户交付精炼总结：改了哪些文件、验收命令与结果、关键结论、仍未验证的事项。有失败或未验证项时逐项写清，不笼统报「已完成」。
- [ ] 若验证中发现必须重做工作才能确认，记为门控误判信号：后续同类任务收紧 G7 判断，不要重复付这笔学费。

## 5. 回退与故障处理

- **门控不过或环境不过**：直接在主会话完成。`dsh` 不在 PATH、`cli-worker` 不存在或检查脚本报错时，不要新建 profile、不要安装；向用户说明未委派的原因（缺什么、检查输出关键行）。
- **PowerShell 报 UnauthorizedAccess**：改用 `dsh.cmd`；仍不可用就回退主会话并说明。
- **`--patch` 报 ENOENT**：多半是把内联 JSON 当参数传了；改用文件 YAML overlay（第 3 节）。细节见 `references/command-paradigms.md` 的排错表。
- **worker 无输出、超时或回报缺项**：不要原样盲目重发。缩小任务书（或拆成两个更小的过门任务）、把关键错误摘录带进新任务书再委派一次；第二次仍失败就在主会话处理，并向用户说明失败点。
- **需要改 profile 或装插件**：属本机配置变更，先征得用户同意；本技能与检查脚本全程只读，不自动修改 `DSH_HOME` 下任何文件。
- **用户中途改口禁用子代理**：立即停委派，回主会话接手未完成部分，并说明切换点。
