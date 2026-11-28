# 三个宿主的落点与配置

三个宿主读技能的路径不同，写错位置的表现都是「skill not found」，但原因完全不一样。先对表，再排查。

## 总表

| 宿主 | 技能落点 | 是否跟随 junction | 评审 MCP 配置 | 核对命令 |
|---|---|---|---|---|
| Claude Code | `<项目>/.claude/skills/<name>/SKILL.md` | 跟随 | `<项目>/.mcp.json` | `claude mcp list` |
| Kilo Code（CLI） | `<项目>/.kilo/skills/<name>/SKILL.md` 或 `~/.config/kilo/skills/` | 不跟随 | 项目 `kilo.json` 的 `mcp` 段 | `kilo mcp list` |
| ARIS-Code | 二进制内置 + `~/.config/aris/skills/` | 不涉及 | `$CLAUDE_CONFIG_HOME/settings.json` 的 `mcpServers` | `aris doctor` |

已被实测排除的路径：`~/.config/opencode/skills` 不被 Kilo 扫描，`<项目>/.claude/skills` 也不被 Kilo 扫描。这两处放了技能却没有效果，不是权限问题。

## Claude Code

用仓库自带安装器，它建的是逐个技能的 junction，不动用户已有文件：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File "<ARIS仓库>\tools\install_aris.ps1" "<项目>" `
  -Platform claude -All -Quiet -Exclude "idea-creator,research-lit,proof-checker"
```

`-Exclude` 的值必须带引号，写成单个字符串。不加引号时 PowerShell 会把 `a,b,c` 先拆成数组、再按空格拼成 `a b c` 绑定给你的 `[string]` 参数，安装器按逗号切分后得到一项匹配不到任何技能，排除集为空 —— 表现为「加了 -Exclude 还是报符号链接错误」。本机实测：`function f { param([string]$E) ; $E }; f -E a,b,c` 返回 `a b c`。

`-All -Quiet` 会装上游全部技能；`-Exclude` 的三个是 fan-out 技能，它们要求一个符号链接的 leaf agent，在未开开发者模式的 Windows 上会让整次安装回滚。补法：

```powershell
# 逐个补 junction（不需要管理员）
New-Item -ItemType Junction -Path "<项目>\.claude\skills\research-lit" `
  -Target "<ARIS仓库>\skills\research-lit"
# leaf agent 用复制代替符号链接
Copy-Item "<ARIS仓库>\agents\aris-fanout-leaf.md" "<项目>\.claude\agents\"
```

装完以安装器打印的 `Managed entries: N` 为准，不要用公式反推：上游 `skills/` 下含 `SKILL.md` 的目录是 87 个（2026-11-27），安装器还会算上 `shared-references` 这类不带头文件的条目，再减掉被排除的技能。本机排除 3 个后的实测值是 85。

MCP 写在项目根 `.mcp.json`，格式见 `templates/mcp-reviewer.example.json`。`llm-chat` 依赖 Python 的 `httpx`，干净机器先 `python -m pip install httpx`，否则服务在 initialize 阶段就退出，而宿主的提示只会是「MCP 未连接」。模板把 key 直接写在 `env` 里，便于单机起步；这个文件一旦要进版本库，就把值换成宿主的变量名，并轮换已经写过的 key。首次 headless 调用时项目级 MCP 处于「待批准」状态，用 `--dangerously-skip-permissions` 或在交互会话里批准一次。

## Kilo Code

Kilo 的发现路径是 `.kilo/skills`（项目）与 `~/.config/kilo/skills`（全局），**只认实体目录**。所以不能用 junction，也不该手工复制到全局：用项目内复制，随项目走。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File "<技能目录>\scripts\sync_aris_skills_to_kilo.ps1" `
  -ArisRepo "C:\path\to\Auto-claude-code-research-in-sleep-main" -Project "C:\path\to\workspace"
```

这是 PowerShell 代码块，续行符是反引号；粘到 bash 里要改成单行，不要把反引号一起带过去。

脚本只同步带 `SKILL.md` 的目录，并把上次同步清单写进 `.kilo/.aris-synced.txt`，重跑时先删自己上次放的文件，不会碰用户手写的技能。

MCP 写在项目 `kilo.json` 的 `mcp` 段；权限不够时模型会自己触发一次 auto-reject，表现为「任务没跑完」。把 `read`、`skill`、`webfetch`、`bash` 放开即可。

## ARIS-Code

技能已嵌在二进制里，`/skills list` 查看。自带评审走 `~/.config/aris/config.json` 的 `reviewer_*` 键；如果要额外的 MCP 评审服务，写进 `$CLAUDE_CONFIG_HOME/settings.json`，并用独立的 config home，避免把服务塞进用户日常的 `~/.claude`：

```bash
CLAUDE_CONFIG_HOME="<项目>/.aris-home" ~/bin/aris.exe doctor
```

`aris doctor` 的 MCP 段会打印每个 server 的 spawn / initialize / 工具数，失败原因也在这里。

## 三个宿主共用的那条闭环

同一份草稿、同一个审查模型、同一条判据，只在宿主之间换执行方。这样得到的差异来自宿主，而不是任务难度。提示词在 `examples/host-test-prompts.md`。
