# dsh-delegate 命令全表与核实记录

本文件是 `dsh-delegate` 技能的证据附件：命令范式、2026-12-16 本机只读核实结果、与源技能旧稿的差异。`SKILL.md` 是日常执行入口，本文件只在需要对证、排错或核对本机环境时阅读。

## 核实环境（2026-12-16，本机，全部只读）

| 项 | 核实值 | 证据命令 |
|---|---|---|
| binary | `C:\Users\User\AppData\Local\npm-global\dsh.cmd`（同目录另有 `dsh` 与 `dsh.ps1` shim） | `Get-Command dsh -All`、`where.exe dsh` |
| 版本 | `0.2.2-rc.5` | `dsh.cmd --version`（退出码 0） |
| PowerShell shim | `dsh.ps1` 被执行策略拦截（UnauthorizedAccess），PowerShell 下须用 `dsh.cmd` | 直接运行 `dsh --version` 复现 |
| `DSH_HOME` | `C:\Users\User\.dsh` | 环境变量；`%APPDATA%\dsh`、`%LOCALAPPDATA%\dsh`、`~/.config/dsh` 均不存在 |
| profiles | acp、cli-worker、desktop、headless、web（`cli-worker` 存在，含 `cordis.patch.yml`、`cordis.yml`、`package.json`） | 目录清单（仅文件名） |
| 默认模型 | provider `xd`，model `meta/muse-ember-1.1` | `dsh.cmd --profile cli-worker --dump-config` 退出码 0，合成配置中 `agent-default-model` 条目 |
| provider `xd` 登记模型 | `meta/muse-ember-1.1`（contextWindow 256000）、`deepseek/deepseek-v4.1-flash`（1000000）、`google/gemini-3.8-flash`（1048576） | cli-worker profile patch 中 `llm-pi-ai` 的 providers.xd.models（仅过滤敏感行后读取） |
| 结果修剪 | `tool-result-pruner`（`@deepseek-ai/dsh-compaction-tool-result-pruner`）：thresholdChars 4000，headChars 1000，tailChars 1000 | 同上 |
| 权限预设 | cli-worker 默认 `danger-full-access` 且 approval `never` | 同上 |
| 插件规模 | 合成配置中唯一 `@deepseek-ai/*` 包名共 102 个，含 `dsh-headless`、`dsh-plugin-manager`、`dsh-ptc-runtime-node`、`dsh-tool-executor-ptc`、`dsh-pwsh-sandbox`、`dsh-bash-sandbox`、`dsh-subagent` 等 | `--dump-config` 全量提取 `name:` 行去重计数 |

核实过程中未读取 `.env`、`.credentials.yaml` 等凭据文件，未回显任何密钥；`--dump-config` 输出在展示前已过滤含 key/token/secret/password/credential 的行。

## 与源技能旧稿的差异（以本机实测为准）

1. **默认模型不同**：旧稿注释写「默认使用 xd provider 的 deepseek/deepseek-v4.1-flash」。本机 `--dump-config` 合成结果是 `meta/muse-ember-1.1`。该值随时可能被 profile 修改，引用前重新核实，不要写死在任务书里当常量。
2. **Gemini 切换命令不可用**：旧稿的内联 JSON `--patch '{...}'` 已复现失败——该版本的 `--patch` 把参数当文件路径，报 ENOENT、退出码 1。正确写法见下「切换模型」。
3. **调用方称谓**：旧稿多处写死特定宿主名；本技能统一称「主会话」，与具体宿主无关。

## 命令范式

### 基础调用（源技能范式，未以真实模型任务复验）

```bash
dsh --profile cli-worker "<task>"
dsh --profile cli-worker --json "<task>"
```

说明：`dsh --help` 表明 `--profile <name>` 选 profile、位置参数与 `--json` 等参数透传给该 profile 的应用（cli-worker 合成配置包含 `dsh-headless` 包）。本次审计只验证到 profile 可合成（`--dump-config` 退出码 0），没有实际发起带模型调用的一次性任务，故一次性执行语义与 `--json` 输出格式标为「未复验」；首次在新环境使用时先以小任务试跑。Windows PowerShell 下用 `dsh.cmd` 替代 `dsh`。

### 切换模型：文件 patch（已验证合成生效）

`--patch` 是可重复的路径参数（`dsh --help`："extra patch-list overlay applied after the profile layer (repeatable)"）。overlay 文件是 YAML 条目列表，条目按 `id` 与 profile 层中的同 id 条目合并（沿用 profile patch 文件的条目形状，只写要改的字段）：

```yaml
# gemini.patch.yml
- id: agent-default-model
  config:
    provider: xd
    model: google/gemini-3.8-flash
```

```bash
dsh --profile cli-worker --patch ./gemini.patch.yml "<task>"
```

验证记录（2026-12-16）：以该文件运行 `dsh.cmd --profile cli-worker --patch <文件> --dump-config`，退出码 0，合成配置中 `agent-default-model` 的 model 为 `google/gemini-3.8-flash`。全过程只合成配置、不发起模型调用。临时验证文件在验证后已移除。

切回默认：去掉 `--patch` 参数，或在 overlay 中把 model 改回 `meta/muse-ember-1.1`。切换其他登记模型时同理改 model 值（可选登记值见上表）。

### 只读检查命令（不启动模型任务）

```powershell
# 随附脚本（在技能目录下执行）：binary / 版本 / profile / 默认模型一览
powershell -File scripts/check-dsh-env.ps1
```

```bash
bash scripts/check-dsh-env.sh
```

```powershell
# 等价的原始命令：看 cli-worker 的 agent-default-model 合成结果
dsh.cmd --profile cli-worker --dump-config | Select-String -Pattern 'agent-default-model|provider:|model:'
```

`dsh --help` 中另外两个只读开关：`--dump-config` 打印合成后的 profile 树并退出；`--dump-default-config` 打印去掉用户层与 `--patch` overlay 的默认树。`--dump-config-schema` 在本次尝试中退出码 1 无输出，未能用它核对 schema；patch 条目形状以 profile 自带 patch 文件与上面的实测合成结果为准。

### 插件管理（变更动作，本次未执行）

顶层帮助给出形式 `dsh plugin --profile <name> <pnpm-args...>`（例：`dsh plugin --profile tui add <package>`，把插件装进指定 profile）。增删插件会修改本机 profile 配置，属于变更：先取得用户同意，再由主会话执行；本技能与检查脚本不自动执行。

## 排错表

| 现象 | 原因 | 处理 |
|---|---|---|
| PowerShell 报 `UnauthorizedAccess` 无法加载 `dsh.ps1` | 执行策略拦截 ps1 shim | 改用 `dsh.cmd`（AGENTS.md 亦提醒 npm 类命令在 Windows 优先用 `.cmd`） |
| `--patch` 报 ENOENT、`open '<...json...>'` 找不到文件 | 把内联 JSON 字符串传给了接收文件路径的 `--patch` | 写 YAML overlay 文件，传文件路径（见上） |
| profile 相关报错或 `--dump-config` 非 0 退出 | `DSH_HOME` 指向不对，或 profile 不存在 | 先跑检查脚本看 profiles 清单；确认缺失就回退主会话并告知用户，不要自行新建 profile |
| worker 无输出、超时 | 任务过大或不可自包含 | 缩小任务书后重派一次；仍失败则主会话处理 |
| worker 回报缺少改动清单或测试退出码 | prompt 未要求结构化回报，或 worker 未完成 | 退回补齐；主会话亲自按验证清单复测，不采信自述 |

## 证据等级

- **已验证**（本机只读实测）：binary 与版本、PowerShell shim 拦截、`DSH_HOME` 与 profile 清单、默认模型取值、provider 登记模型、修剪阈值、权限预设、102 个插件包名、内联 JSON patch 失败、文件 patch 合成生效。
- **未验证**：一次性调用的运行时行为、`--json` 的输出结构、以及「节省多少 token」的量化幅度（后者无本机测量，本技能不作承诺）。需要这些结论时，以真实小任务试跑的产物为准。
