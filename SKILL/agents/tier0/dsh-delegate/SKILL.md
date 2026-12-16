---
name: dsh-delegate
description: "Use when delegating multi-step coding, testing, search, or refactoring work to a local DeepSeek Harness (dsh) CLI subagent through the cli-worker profile, so long tool loops and bulky logs stay inside the worker instead of the main session. 适用于跨文件排查、批量代码检索、单测/构建循环排错、多文件重构等需要多轮工具调用的任务。不用于单个小问题、用户明确禁止使用子代理、或需要主会话交互式 UI 操作的任务——那些情况直接在主会话处理并向用户说明。"
version: 1.0.0
metadata:
  category: agents
  created_by: agent
---

# dsh-delegate：把多步任务委派给本地 dsh 子代理

一句话：主会话（main session）负责决策、授权与验收；`dsh` 的 `cli-worker` profile 负责在独立进程里跑多步工具循环（读文件、grep、跑测试、改代码），只把最终结论和改动文件清单带回主会话。目的是减少主会话的往返轮次和日志噪音，不是把判断权交出去。

## 何时用（触发场景）

同时满足「步骤多、输出可验证、prompt 能写自包含」时优先委派：

1. **多文件探索与检索**：跨 2 个以上文件查逻辑、grep 大范围代码库、定位定义与依赖关系。
2. **测试/构建循环**：跑单测或构建（如 `npm test`、`pytest`、`cargo test`），按多行报错定位并修复，预期多轮迭代。
3. **批量修改/重构**：多处重命名、类型修补、格式化、机械性替换，验收标准明确（如测试仍全绿）。
4. **日志/数据批处理（PTC 模式）**：用脚本提取和分析大量本地日志或中间数据，只需要结论，不需要原文进主会话。

## 何时不用（边界与交接）

- **单个小问题**：一句话能答、一次工具调用能解决的，直接在主会话做，委派的进程开销不划算。
- **用户禁止子代理**：用户明确说不用子代理或不要委派时服从用户，在主会话完成，不要绕过。
- **交互式 UI 工作**：需要主会话边看界面边操作、或中途等用户确认方向的任务，worker 是一次性 headless 执行，无法来回交互——在主会话做，或先把可离线完成的部分委派、交互部分留给主会话。
- **prompt 写不自包含**：必须倾倒整段聊天历史才能交代的任务，先在主会话整理成自包含任务书；整理不出来就不要委派。
- **涉密上下文**：不要把 token、密钥、账号凭据写进委派 prompt（见「授权边界」）；任务离不开这类上下文时，在主会话处理或先征得用户同意。

不用委派时，在回复里用一句话交接：说明直接在主会话处理的原因即可，不要为凑流程硬委派。

## 前置条件（本机已核实环境）

以下事实于 2026-12-16 在本机只读核实（`dsh --help`、`--version`、profile 目录清单、`--dump-config` 合成结果；未实际发起模型任务）：

- **binary**：`dsh` 版本 0.2.2-rc.5，Windows 入口为 `%LOCALAPPDATA%\npm-global\dsh.cmd`。PowerShell 下 `dsh.ps1` shim 可能被执行策略拦截（UnauthorizedAccess），此时改用 `dsh.cmd`。
- **profile**：`DSH_HOME` 环境变量指向本机 dsh 配置目录，`cli-worker` profile 存在（同目录还有 acp、desktop、headless、web）。
- **默认模型**：`cli-worker` 的 `agent-default-model` 当前是 provider `xd`、model `meta/muse-ember-1.1`。源技能旧稿所述 deepseek-v4.1-flash 默认值已不准确，一律以 `--dump-config` 的合成结果为准。同一 provider 还登记了 `deepseek/deepseek-v4.1-flash` 与 `google/gemini-3.8-flash`，可切换（见「执行范式」）。
- **插件**：cli-worker 合成配置共 102 个 `@deepseek-ai/*` 包，含结果修剪（tool-result-pruner：阈值 4000 字符，保留头尾各 1000 字符）、PTC 运行时、headless 与 plugin-manager。插件管理命令形式为 `dsh plugin --profile cli-worker <pnpm-args>`，会修改本机配置，属变更动作：事先取得用户同意，本技能的检查脚本不会执行任何增删。
- **权限预设**：cli-worker 的 permission 默认预设是 danger-full-access 且 approval 为 never——worker 写文件不会先来问，对任务范围的约束必须靠 prompt 与返回后验证（见「授权边界」）。

先跑随附只读检查脚本确认环境（只打印 binary 路径、版本、profile 清单与默认模型，不启动模型任务、不改配置）：Windows 用 `scripts/check-dsh-env.ps1`，bash 环境用 `scripts/check-dsh-env.sh`。

**回退**：若 dsh 不在 PATH、`cli-worker` 不存在或检查脚本报错，不要自己新建 profile、不要安装任何东西；直接在主会话完成任务，并告诉用户未委派的原因（缺什么、检查输出的关键行）。

## 授权边界（委派 ≠ 写权限批准）

- 委派只是执行路由：把活交给 worker **不等于**用户批准了写入、发布、推送、合并或任何对外动作。原任务的授权范围就是上限，worker 不得越界，主会话不得借委派扩大范围。
- cli-worker 默认 danger-full-access、approval never（上节已核实），意味着 worker 可能未经确认直接写文件。因此委派 prompt 必须写明：允许改哪些路径或文件、明确禁改什么、禁止执行哪些命令（删除文件、推送、改本机配置等）。
- 不要把密钥、token、cookie 或 API Key 写进委派 prompt，也不要让 worker 读取凭据文件后回传内容；worker 的回报同样按敏感信息对待，带回主会话前检查一遍。
- worker 声称「完成」或「测试通过」不是验收结果。主会话必须按「返回后验证清单」亲自验证后，才能向用户报告成功；验证不过就如实报告失败项，并在主会话修复或带错误证据重新委派。

## 执行范式

```bash
# 一次性任务：prompt 必须自包含（模板见 examples/delegation-prompt-template.md）
dsh --profile cli-worker "<task>"

# 结构化事件流输出：便于主会话只取最终结论，不把过程日志拉回上下文
dsh --profile cli-worker --json "<task>"
```

Windows PowerShell 下把 `dsh` 换成 `dsh.cmd`（原因见前置条件）。

**切换模型（文件 patch，已验证）**：当前版本 dsh 0.2.2-rc.5 的 `--patch` 接收**文件路径**（`dsh --help` 原文："extra patch-list overlay applied after the profile layer"）。源技能旧稿的内联 JSON 字符串写法会失败：它被当作文件路径打开并报 ENOENT，退出码 1（2026-12-16 已复现），不要再用。正确做法是写一个 overlay 文件——YAML 条目列表，按 `id` 合并进 profile 层之后：

```yaml
- id: agent-default-model
  config:
    provider: xd
    model: google/gemini-3.8-flash
```

```bash
dsh --profile cli-worker --patch ./gemini.patch.yml "<task>"
```

该写法已用 `--dump-config` 验证：带 `--patch` 时合成配置中 `agent-default-model` 的 model 变为 `google/gemini-3.8-flash` 且退出码为 0（验证过程未发起真实模型调用）。切回默认模型的方法：去掉 `--patch`，或把 overlay 里的 model 改回 `meta/muse-ember-1.1`。完整命令表、排错与逐项核实记录见 `references/command-paradigms.md`。

**证据等级提醒**：基础调用与 `--json` 范式沿用源技能；本次审计实际验证的是 profile 能通过 `--dump-config` 合成、默认模型取值、以及文件 patch 切换生效。一次性执行与 `--json` 的运行时行为未以真实模型任务复验（会真实调用模型并产生费用）。在新环境首次委派时，先用一个小而可验证的任务试跑，确认回报格式符合预期再放量。

## 委派原则（prompt 写法）

1. **自包含**：写清目标、工作目录、相关相对路径、约束、验收命令与期望的回报格式。worker 没有主会话的上下文，缺的信息要写进任务书，不要指望它猜；但也不要把无关聊天历史整段灌进去。任务书模板见 `examples/delegation-prompt-template.md`。
2. **范围最小且明确**：一个委派只做一件事（一个 bug 的修复循环、一个目录的检索、一组测试的排错），并写明禁区。
   - 反例：「全面检查这个项目并优化一下。」——无范围、无验收标准，必然越界或空转。
   - 正例：「在现有仓库中修复 `src/auth` 下 login 相关测试的失败用例，只允许修改 `src/auth` 内文件；运行验收命令并回报改动文件清单与退出码。」
3. **日志留在 worker 内**：cli-worker 内的 tool-result-pruner 与 PTC 模式会在 worker 进程里修剪中间日志；主会话只读取最终答案与改动文件清单，不要要求 worker 回传整段编译或测试日志。
4. **要求结构化回报**：在 prompt 中明确要求返回四项——改动文件列表、执行的测试命令与 exit code、关键结论、未做或存疑的事项。缺这四项的回报视为未完成，退回补齐或自行验证。
5. **探索与修改分开**：先让 worker 只做检索定位并回报证据，主会话确认方向后再委派修改；把「查清并顺便改掉」打包进一次委派，容易失控且难以验收。

## 拆分粒度参考

- 理想规模：任务书能写在一屏内，验收命令可一条命令复现，预期改动集中在少数文件内。超过这个规模先拆分再委派。
- 多个互相独立的检索任务可以分派给多个 worker，但并行写同一工作区前先确认改动文件互不重叠；有先后依赖的步骤串行委派，前一步的回报作为后一步任务书的输入证据。
- 测试循环类委派若不在任务书中给出失败现象原文或复现命令，worker 会先花一轮自行复现，这是正常开销，但要在预期内，不要因此把总结性日志全量贴进 prompt——摘录关键报错行即可。

## 返回后验证清单（主会话必须执行）

- [ ] 阅读 worker 最终回复，列出它声称的改动文件与测试结论。
- [ ] 用 `git status` 与 `git diff --stat` 对照实际改动：有无范围外文件、有无误改、有无调试残留或临时文件。
- [ ] 亲自运行任务书指定的测试或构建命令，确认 exit code 为 0；worker 自述「通过」不算证据。
- [ ] 抽查关键 diff：逻辑正确、没有顺手重构范围外代码、没有把密钥或凭据写进仓库。
- [ ] 核对回报完整性：改动文件清单、测试命令与退出码、关键结论、未验证事项四项齐全；缺项时明确标注为未验证。
- [ ] 全部通过后向用户交付精炼总结：改了哪些文件、测试命令与结果、关键结论、仍未验证的事项。有失败或未验证项时如实说明写清哪一项，不笼统报「已完成」。

## 故障与回退

- `dsh` 找不到，或 PowerShell 报 UnauthorizedAccess：改用 `dsh.cmd`；仍不可用就按「前置条件」回退到主会话处理，并告诉用户原因。
- `--patch` 报 ENOENT：多半是把内联 JSON 当参数传了；改用文件 overlay。细节见 `references/command-paradigms.md` 的排错表。
- worker 无输出或超时挂起：不要原样盲目重发。缩小任务范围，或把关键错误摘录带进新任务书再委派一次；第二次仍失败就在主会话处理，并向用户说明。
- 任务需要改 profile 或安装插件：那是对本机 dsh 配置的变更，先征得用户同意再动；本技能与随附脚本全程只读，不自动修改 `DSH_HOME` 下的任何文件。
