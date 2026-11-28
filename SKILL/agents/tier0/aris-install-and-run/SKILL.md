---
name: aris-install-and-run
version: "2026.11.28"
license: MIT
description: "在 Windows + Git Bash 上把 ARIS（Auto-claude-code-research-in-sleep）更到最新、装成可执行命令，并在 Claude Code / DeepSeek / Kilo Code 三个宿主里跑通「执行 + 独立模型审查」闭环。用户说「ARIS 怎么下载怎么装」「把 ARIS 更新到最新」「让 DeepSeek / Claude / Kilo 都用起来 ARIS」「跨模型评审跑不起来」「ARIS 安装报符号链接错误」时使用。适用场景是首装、更新、换宿主与排障；不用于设计科研选题、跑完整 research-pipeline，也不替用户给模型账号充值。macOS 与 Linux 的命令路径不同，不要直接套用本技能里的反斜杠路径。"
---

# ARIS 安装与三宿主接入

ARIS 的形态是「一堆 Markdown 技能 + 一个可选的独立 CLI」，它本身不绑定模型。真正要装的是三样东西：技能文件、执行方凭据、一个跟执行方不同家族的审查方。装完能验收的最小闭环是：取一条真实数据 → 用另一个模型审一份草稿 → 落一份带模型名的审查记录。

这条链路在 2026-11-28 的真实交付里跑通过，下面每条命令都带当时的实际输出特征；没跑过的命令不写进来。

## 什么时候用

| 手上的情况 | 用这个 Skill |
|---|---|
| 想在本机 clone / 更新 / 首装 ARIS | 是 |
| 要让某个宿主（Claude Code、Kilo、DeepSeek CLI）能调用 ARIS 技能 | 是 |
| 装完要证明能用，而不是「文件放好了」 | 是 |
| 设计科研选题、写论文、跑论文实验 | 否，直接在该项目里用 ARIS 的技能 |
| 给模型账号充值、买 token | 否，这是账号问题，不是安装问题 |

判断标准只有一条：*你缺的是文件、凭据还是审查方*。三者缺一，技能加载出来也不会真的跑起来。

## 三步总览

| 步 | 做什么 | 完成标志 |
|---|---|---|
| 1 | 仓库更到上游最新 | 本地提交直接叠在上游 main 之上（只有一个本地提交时，它的父提交就是上游 tip） |
| 2 | 装执行方与审查方 | `aris doctor` 显示 executor 与 reviewer 各一行；加 `--probe` 跑一次真实请求才算凭据可用 |
| 3 | 接宿主并跑一条最小闭环 | 宿主读到技能文件，产出一份带模型名的审查记录 |

第 1 步与第 2 步可以并行；第 3 步必须在前两步都通过之后再做，否则会把「模型没通」误判成「技能没加载」。

## 步骤 1：把仓库更到最新

ARIS 的技能就是文件，更新仓库等于更新技能。用户自己 fork 的副本往往落后很多个月，先量距离再动手：

```bash
cd <你的 ARIS 仓库>
git remote add upstream https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep.git 2>/dev/null
git fetch upstream main
git rev-list --count HEAD..upstream/main     # 落后多少提交
git rev-list --count upstream/main..HEAD     # 本地多出什么
git merge-base --is-ancestor HEAD upstream/main && echo FF || echo NOT-FF
```

只要「落后 N 且本地多 M」，就不是快进，必须 rebase 或 merge。动之前先留一条本地分支指向当前 HEAD，这样任何一步出错都能整条退回。

本地的自有内容通常集中在 `my-papers/` 这类目录，上游很少动它们，rebase 一般无冲突。真的冲突时不要硬解：`git rebase --abort`，把自有目录移到仓库外，`git reset --hard upstream/main`，再放回来。

验收：`git log --oneline -2` 最上面一段是本地提交，紧接其后是上游 main 的最新提交；本地提交多于一个时，以上游提交为分界继续往下看。`ls skills | wc -l` 与上游一致（2026-11-27 的上游是 91 个目录，其中 87 个含 `SKILL.md`，后者才是可调用技能数）。

## 步骤 2：装执行方与审查方

### 2.1 ARIS-Code（DeepSeek 做执行方）

从 release 下 Windows 包，校验哈希再解压，放进已经在 PATH 上的个人 bin 目录：

```bash
gh release download v0.4.28 --repo wanshuiyin/Auto-claude-code-research-in-sleep \
  --pattern "aris-code-windows-x64.zip*"
sha256sum aris-code-windows-x64.zip   # 与同目录 .sha256 比对
unzip aris-code-windows-x64.zip -d /tmp/aris-extract
cp /tmp/aris-extract/aris.exe ~/bin/
~/bin/aris.exe --version              # 期望 Version 0.4.28（部分构建还会打印 Build date）
```

配置写在 `~/.config/aris/config.json`，键是平铺的，嵌套对象会被忽略。DeepSeek 走 OpenAI 兼容通道即可，模型名用 `deepseek-chat`：

```json
{
  "executor_provider": "openai",
  "executor_base_url": "https://api.deepseek.com",
  "executor_model": "deepseek-chat",
  "executor_api_key": "<DEEPSEEK_API_KEY>",
  "reviewer_provider": "minimax",
  "reviewer_base_url": "https://api.minimaxi.com/v1",
  "reviewer_model": "MiniMax-M3",
  "reviewer_api_key": "<MINIMAX_API_KEY>",
  "language": "cn"
}
```

`templates/aris-config.example.json` 是同一份配置的模板，复制后替换凭据即可。

先不写配置也能验通道：`EXECUTOR_PROVIDER=openai EXECUTOR_BASE_URL=https://api.deepseek.com EXECUTOR_API_KEY=$DEEPSEEK_API_KEY ~/bin/aris.exe --model deepseek-chat "Reply with exactly: ARIS_OK"`。看到 `ARIS_OK` 才说明凭据、网络、模型名三件事同时成立。

### 2.2 审查方

审查方必须是**另一个家族**的模型，否则「执行方自己审自己」没有意义。两条常见路线：

- HTTP 审查：`llm-chat` MCP 服务，任何 OpenAI 兼容接口都能接，配置模板见 `templates/mcp-reviewer.example.json`。它依赖 Python 与 `httpx`，先 `python -m pip install httpx`；缺依赖时服务在 initialize 阶段退出，宿主只会显示「未连接」。
- CLI 审查：`claude-review` MCP 服务，内部调用本机 `claude`，不额外买 key，但要求 `claude` 已经登录。

`aris doctor` 里 `Reviewer API` 一行是 OK 才算装上。若显示 NOT FOUND，先跑一次 `aris setup`，再回到配置文件核对 provider 名。

## 步骤 3：接宿主

三个宿主的落点各不相同，细节在 `references/three-hosts.md`，这里只给入口。

- Claude Code：`tools/install_aris.ps1 <项目> -Platform claude -All -Quiet`，它建的是逐个技能的 junction；需要跳过 fan-out 技能时加 `-Exclude`。
- Kilo Code：技能必须在 `<项目>/.kilo/skills/<name>/SKILL.md`，且必须是实体目录，junction 不生效，用 `scripts/sync_aris_skills_to_kilo.ps1` 同步。
- ARIS-Code：技能内置在二进制里，`/skills list` 能看到；自定义技能放 `~/.config/aris/skills/`。

MCP 评审服务在三个宿主里都要各注册一次，注册完用各自的列表命令核对：`claude mcp list`、`kilo mcp list`、`aris doctor` 的 MCP 段。

## 排坑

完整症状表在 `references/troubleshooting.md`，四条最高频的：

| 症状 | 真正原因 | 处理 |
|---|---|---|
| 安装脚本报 symbolic link 失败并整体回滚 | Windows 未开开发者模式，建不了文件符号链接 | 排除 `idea-creator`、`research-lit`、`proof-checker` 三个 fan-out 技能（`-Exclude` 的值要加引号，否则排除集为空），装完手工补 junction |
| Kilo 说技能未加载，但目录明明在 | Kilo 不跟随目录 junction | 改成实体复制，见同步脚本 |
| `aris "/auto-review-loop-llm ..."` 报 unknown subcommand | 第一个位置参数以斜杠开头被当成子命令 | 用 `aris prompt "/auto-review-loop-llm ..."` |
| Git Bash 把 `/arxiv` 改写成 `C:/Program Files/Git/arxiv` | MSYS 路径转换 | 命令前加 `MSYS_NO_PATHCONV=1` |

## 验收闸

装完不要用「文件存在」交差，按顺序跑 `scripts/verify_aris_env.sh`，它先 fetch 上游并算出落后多少提交（fetch 失败会明确标注「未核实」，不假装是最新），再查技能计数、`aris --version`、`aris doctor` 的 executor/reviewer，以及每个宿主的 MCP 列表。它只验证接线，不验证凭据：要证明执行方真的能出字，加 `--probe` 发一次极小请求（花不到一分钱）。任一项失败会打印 FAIL 与修复提示。

最小闭环另外单独验：取一条真实论文元数据、对一份故意有漏洞的短草稿做一轮审查、把审查渲染成单文件 HTML。三段提示词在 `examples/host-test-prompts.md`，判据是审查记录里必须出现审查模型名与一个分数或结论词。

## 成本纪律

- 先定上限再跑：单次 `effort: lite`、审查轮流数 `MAX_ROUNDS: 1`、文献只取一条。日常验证「能不能用」不需要 `max` 或 `beast`。
- 审查方走便宜模型，执行方才需要能力。反过来的组合既贵又测不出问题。
- 一次验证的总量控制在几万 token 量级；超过就说明某个环节在自我循环，停下来看日志。

## 边界

- 只覆盖本机 Windows + Git Bash 的路径与命令；macOS / Linux 的安装器参数不同，不要把这里的反斜杠路径直接抄过去。
- 版本敏感：ARIS 的安装器与技能发现路径在快速变化，命令失败时先看 `aris --version` 与 `install_aris.ps1` 的参数列表，再怀疑本文。
- 不判断研究选题好坏，也不替代上游 `AGENT_GUIDE.md`；本文只解决「装上、接通、验通」。
