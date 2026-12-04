# 连接：从装插件到看见方块

> 本文件是插件作者文档与原片的整理。本机没有跑通桌面插件链路，
> 命令与字段可照抄，但本机已验证的只有脚本层，不包含桌面连接。

## 1. 装插件

Blockbench 桌面版（不是网页版），`File > Plugins` → `Load Plugin from URL`：

```text
https://jasonjgardner.github.io/blockbench-mcp-plugin/mcp.js
```

装好后面板里会出现 MCP 区域，能启动本地服务。服务默认监听 `127.0.0.1:3000`，路径 `/bb-mcp`；原片作者用的是 3002。
端口和路径都可以改，**以面板显示的地址为准**。本机若开了代理或安全软件，`localhost` 可能被劫持，
优先用 `127.0.0.1`。

## 2. 配到 Agent

HTTP 方式（需要 Blockbench 一直开着）：

| 客户端 | 配置 |
|---|---|
| Claude Code | `claude mcp add blockbench --transport http http://127.0.0.1:3000/bb-mcp` |
| Codex | `codex mcp add blockbench --url http://127.0.0.1:3000/bb-mcp` |
| VS Code | `.vscode/mcp.json` 里写 `{"servers":{"blockbench":{"type":"http","url":"..."}}}` |
| 通用 | `npx mcp-add --type http --url "http://127.0.0.1:3000/bb-mcp" --scope project` |

没有 Blockbench 在跑时，可以改用 headless stdio 服务器直接读写 `.bbmodel`：

```bash
npx -y github:jasonjgardner/blockbench-mcp-plugin --root ./models
```

它不需要 GUI，适合批量校验；但它看不到视口，不能替代「方块真的出现」这条证据。

## 3. 三级验证

**L1 工具列表。** 让 Agent 列工具，必须看到 `place_cube`、`list_outline`、`create_project`。
只看到一两个说明插件版本旧，先更新。

**L2 端口。** `curl -i http://127.0.0.1:3000/bb-mcp` 有任意 HTTP 响应（200/401/406）即服务在。
连接被拒 = 服务没起；超时 = 端口不对或被拦截。

**L3 真方块。** 让 Agent 执行 `place_cube`，参数 `from [-8,0,-8]`、`to [8,16,8]`。
视口里出现一个方块，才算接上。截图存进交付目录，这是唯一能反驳「我以为连上了」的证据。

## 4. 排查顺序（不要跳步）

1. Blockbench 是不是桌面版、插件是不是启用状态；
2. 项目有没有打开、格式是不是 `free` / `bedrock_entity` / `java_block` 之一；
3. 地址里的端口和路径，是否和面板完全一致（包括结尾的 `/bb-mcp`）；
4. Agent 的 MCP 配置保存后有没有重启会话；
5. 本机防火墙 / 代理是否拦了回环地址。

## 5. 常见坑

- **工具列表是空的**：多数客户端只在会话启动时拉一次 `tools/list`，装完插件要重开会话。
- **调用报「no project」**：先 `create_project`，再放方块。
- **方块出现但不可见**：坐标在视口外或尺寸为 0；`list_outline` 看坐标，不要瞎调相机。
- **两个 Blockbench 同时开**：后启动的会占用端口，前一个的 Agent 配置就指向了另一个实例。
