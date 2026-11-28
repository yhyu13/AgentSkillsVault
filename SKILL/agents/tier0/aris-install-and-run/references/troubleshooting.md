# 排坑：症状、原因、可复制命令

每条都来自 2026-11-28 的真实首装，命令是当时实际跑过的那一条。

## 安装器整次回滚

症状：`install_aris.ps1` 输出 `failed to create ...\.claude\agents\aris-fanout-leaf.md as a symbolic link; enable Windows Developer Mode or grant symbolic-link privilege`，随后退出，`.claude/skills` 下 0 个条目。

原因：把 agent 文件链接进项目需要创建**文件**符号链接，Windows 默认只给目录 junction 的权限。整次安装是事务性的，所以前面的技能也被回滚。

处理：跳过三个 fan-out 技能重跑，再手工补。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<仓库>\tools\install_aris.ps1" `
  "<项目>" -Platform claude -All -Quiet -Exclude "idea-creator,research-lit,proof-checker"
```

值必须带引号。不加引号时 PowerShell 先把 `a,b,c` 拆成数组、再按空格拼成 `a b c` 塞进 `[string]` 参数，安装器按逗号切分得到一项匹配不到任何技能 —— 于是排除集为空、仍然尝试建 leaf 符号链接、仍然回滚，看起来像「修复无效」。在 PowerShell 里跑下面两行即可坐实：

```powershell
function f { param([string]$E) ; $E }
f -E a,b,c        # 输出：a b c
f -E "a,b,c"      # 输出：a,b,c
```

判定方法只有一条：前者输出空格分隔，说明排除集会被切成一项；后者输出逗号分隔，才是安装器期望的形状。

根治方式只有开开发者模式或以管理员运行；证书与策略环境里通常不开，所以按上面的路径走。

## Kilo 看不到技能

症状：目录里明明有 `<项目>/.kilo/skills/arxiv/SKILL.md`，`kilo run` 仍说 skill not found，或模型回答「技能未加载」。

原因：Kilo 的扫描器不跟随目录 junction。用 `New-Item -ItemType Junction` 建出来的技能对它不可见。

处理：改成实体复制。探针实验用三个同名不同路径的标记技能验证了这一点：只有实体目录那种被列出。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<技能>\scripts\sync_aris_skills_to_kilo.ps1" `
  -ArisRepo "C:\path\to\Auto-claude-code-research-in-sleep-main" -Project "C:\path\to\workspace"
```

代价是更新仓库后要重跑一次；用脚本同步，不要手工复制。核对两棵树是否逐字节一致（脚本的收养判据也是这个）：

```bash
diff -rq "<项目>/.kilo/skills/arxiv" "<ARIS仓库>/skills/arxiv"   # 无输出即一致
```

## `aris` 把斜杠开头的提示词当子命令

症状：`error: unknown subcommand: /auto-review-loop-llm "draft.md"`。

原因：第一个位置参数以 `/` 开头时被 CLI 当成子命令解析。

处理：走 `prompt` 子命令，或在提示词前加空格。`aris prompt "/auto-review-loop-llm \"draft.md — MAX_ROUNDS: 1\""`。

## Git Bash 改写参数里的路径

症状：模型一本正经地说 `C:/Program Files/Git/arxiv` 不存在。

原因：MSYS 把以 `/` 开头的参数当路径改写。`aris` 与 `kilo` 都可能收到被改写后的字符串。

处理：命令前加 `MSYS_NO_PATHCONV=1`。这条对 `kilo run` 同样适用。

## Kilo 中途自动拒绝权限

症状：任务跑了一半，末行 `run ended with an auto-rejected permission; pass --auto for autonomous use`。

原因：模型尝试访问项目外路径（junction 目标就在项目外），权限表里没有对应放行。

处理：在项目 `kilo.json` 里把 `read`、`skill`、`webfetch`、`bash` 设为 allow；仍然被拒时检查它想读的路径是否真的在项目内。

## MCP 服务起不来，宿主只说未连接

症状：`aris doctor` 里 llm-chat 显示 failed 或 spawn 后立刻退出；Claude / Kilo 的列表里看不到它，但配置路径没错。

原因：`mcp-servers/llm-chat/server.py` 顶部 `import httpx`，干净环境没有这个包，进程在 initialize 阶段直接退出；宿主只上报「未连接」，不带上游堆栈。

处理：先手动跑一次服务，看真实报错，再补依赖。

```bash
python -m pip install httpx
python "<仓库>/mcp-servers/llm-chat/server.py"   # 直接运行应停在等 stdin，不报 ImportError
```

直接运行时若立刻打印 ImportError，就是依赖问题；若一直无输出地等待，说明服务本身正常，问题在宿主的配置或审批。

## 审查方显示 NOT FOUND

症状：`aris doctor` 的 `Reviewer API: NOT FOUND`，但环境变量里明明有 key。

原因：ARIS-Code 读的是 `~/.config/aris/config.json` 的平铺键，不是任意环境变量名。

处理：按 `templates/aris-config.example.json` 写全 `reviewer_provider` / `reviewer_base_url` / `reviewer_model` / `reviewer_api_key`，再跑 `aris doctor`。四个键缺一个都会落到默认值。

## 真正的 Claude 模型连不上

症状：中转站返回 `403 insufficient balance`，或网关返回 `INVALID_TOKEN`；`claude -p` 直接 `Not logged in`。

原因：账号余额或令牌失效，与 ARIS 无关。

处理：先单独验 `claude -p "Reply with exactly: OK"`。这条不通就没有任何宿主层配置能救。可以临时把 Claude Code 指向别家的 Anthropic 兼容端点做宿主验证，但报告里要写成「宿主可用、模型不是 Claude」，不要混为一谈。

```bash
claude --settings <自定义 settings.json> -p "Reply with exactly: OK" --output-format text
```

## 渲染出来的 HTML 离线打不开

症状：页面结构在，公式与代码高亮缺失。

原因：部分模板把数学库和高亮库挂在 CDN 上。

处理：交付给别人看的页面改成零外链单文件（样式内联），或明确标注需要联网。这是模板选择问题，不是渲染失败。

## 密钥进了配置文件

症状：`.mcp.json`、`settings.json` 或项目 `kilo.json` 的 `mcp.*.environment` 里出现明文 key。

原因：MCP 服务的环境变量直接写在启动配置里。

处理：改成在宿主环境变量里注入，配置里只留变量名；已经提交过的 key 视为泄漏，轮换一次。不要让工作目录进版本库时把这类文件一起带进去 —— 三个宿主的落点不同，检查要一个一个过：Claude Code 看项目根 `.mcp.json`，ARIS 看 `$CLAUDE_CONFIG_HOME/settings.json`，Kilo 看项目 `kilo.json`。
