# 安装、注册与排障

全部命令在本机 Windows 11 实测（2026-11-21）。路径里的用户名按实际改。

## 1. 装 Blockbench 桌面版

视频强调必须桌面版：网页版连不到本机的 Blockbench 进程。

- 官网下载：https://www.blockbench.net/downloads
- 便携版（本机采用，免安装、路径可控）：
  ```
  https://github.com/JannisX11/blockbench/releases/download/v5.2.2/Blockbench_x64_5.2.2.zip
  ```
  解压到 `%LOCALAPPDATA%\Programs\Blockbench`，可执行文件是 `Blockbench.exe`。
- winget 也有 `JannisX11.Blockbench`，但本机 exec 环境下安装静默失败（命令无输出、`winget list` 仍查不到）。装不上就直接用上面的 zip，不要在同一台机器上反复重试。

装完先启动一次，让 `%APPDATA%\Blockbench` 生成出来，再关掉做下一步。

## 2. 装 MCP 插件

官方路径（视频同款）：

1. 打开 Blockbench → File → Plugins → Load Plugin from URL。
2. 粘贴 `https://jasonjgardner.github.io/blockbench-mcp-plugin/mcp.js`，确定。
3. **两个 Windows 权限框都要点 "Always allow for this plugin"**：
   - `Permission to access to the process running Blockbench requested`
   - `Permission to full network access requested`
   只点 Allow once，下次启动还会再拦；点 Deny / 关窗口，插件就是半死状态。
4. 右下角状态栏出现 `MCP Server` 与 `3000` `bb-mcp` 才算成功。

插件文件落在 `%APPDATA%\Blockbench\plugins\mcp.js`。**只把 mcp.js 拷进这个目录不会自动装载**——它不在已安装列表里，需要在 Plugins 窗口里真正加载一次（本机验证过：文件在位但端口不监听）。

端口与路径在 Settings → General → MCP Server Port / MCP Server Endpoint / MCP Server Host。默认 `3000` / `bb-mcp` / 仅回环。改了端口，客户端地址要同步改。

## 3. 注册到客户端

Codex / Cindy 的 Codex 运行时读的是自己的 `config.toml`：

```toml
[mcp_servers.blockbench]
url = "http://localhost:3000/bb-mcp"
```

- Cindy 的 Codex home 是 `C:\Users\<user>\AppData\Roaming\Cindy\codex-home\config.toml`
- 原版 Codex 是 `C:\Users\<user>\.codex\config.toml`

其他客户端（官方 README 摘录，按自己用的填）：

| 客户端 | 配置 |
|---|---|
| VS Code | `.vscode/mcp.json`：`{"servers":{"blockbench":{"url":"http://localhost:3000/bb-mcp","type":"http"}}}` |
| Claude Desktop (Win) | command `cmd`, args `["/c","npx","-y","mcp-remote","http://localhost:3000/bb-mcp"]` |
| Claude Code | `claude mcp add blockbench --transport http http://localhost:3000/bb-mcp` |

改完重启客户端，再在新会话里看 MCP 列表。

脚本依赖：只需要 Python 标准库就能跑 `bb_client.py` / `bb_build.py` / `check_env.py`；Pillow 可选，装上之后截图会做空白帧检测（没装会打印提示并跳过）。

## 4. 验证

```bash
python scripts/check_env.py
python scripts/bb_client.py doctor
```

期望输出：`serverInfo.name = Blockbench MCP`、版本与插件一致；`get_capabilities` 里 `environment=desktop`；无项目时 `tools/list` 返回 17 个工具。

Windows PowerShell 注意：命令行里的 JSON 会丢掉内层双引号，`call place_cube '{"a":1}'` 会被 Python 当成非法 JSON。用 `--json-file payload.json`，或 `Get-Content payload.json -Raw | python ... call <tool> --stdin`（PowerShell 5.1 不支持 `<` 重定向）。两种写法都已实测。

手动探一下端口（不依赖本仓库脚本）：

```bash
curl.exe -s -X POST http://localhost:3000/bb-mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"probe","version":"1"}}}'
```

## 5. 排障表

| 症状 | 原因 | 处理 |
|---|---|---|
| `Connection refused` | 插件没加载 / Blockbench 没开 / 权限框还挂着 | 看状态栏有没有 MCP Server；看有没有残留的 "Plugin Permission" 窗口；重开 Blockbench |
| 端口能连，但工具只有 17 个 | 没有打开项目，工具按格式门控 | 先 `create_project` 或开一个已有 `.bbmodel` |
| 工具里没有 animate / 动画相关 | 当前格式不支持，例如 Java 物品只有 edit/paint/display | 换 Bedrock 实体格式，或改用贴图/分帧，不要假装能导出 |
| `capture_screenshot` 全黑 | 窗口被其他窗口遮住，拿不到合成帧 | 用 `capture_app_screenshot`，或把 Blockbench 切到前台再抓 |
| 浏览器或网页能访问 3000 | 插件校验 Host/Origin，非回环会被 403 | 正常行为；如需跨机访问改 MCP Server Host 并收紧防火墙 |
| 升级后连不上 | 插件版本与 Blockbench 不匹配 | 重新 Load Plugin from URL 覆盖，再点权限 |

## 6. 卸载与回退

Plugins 窗口里 uninstall 插件，或删掉 `%APPDATA%\Blockbench\plugins\mcp.js` 并重启。客户端侧删掉对应 `[mcp_servers.blockbench]` 段。

