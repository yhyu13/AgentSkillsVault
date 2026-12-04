# 实测记录

环境：Windows 11，桌面进程 `Blockbench.exe` 5.2.2（x64 便携版），插件 `blockbench-mcp` 1.10.1，Python 3.12。日期 2026-11-21。

## 安装

| 步骤 | 结果 |
|---|---|
| `winget install JannisX11.Blockbench` | 命令无输出、`winget list` 查不到，判定失败；改用官方 zip |
| 解压 `Blockbench_x64_5.2.2.zip` 到 `%LOCALAPPDATA%\Programs\Blockbench` | 成功，`Blockbench.exe` 启动正常 |
| 只把 `mcp.js` 放进 `%APPDATA%\Blockbench\plugins\` 后重启 | **端口不监听**，说明文件在位不等于已安装 |
| 通过 Plugin 加载器加载同一文件 | 弹出两个权限框，都点 "Always allow for this plugin" 后 `http://localhost:3000/bb-mcp` 开始响应 |
| 注册 `[mcp_servers.blockbench]` 到 Cindy codex-home 与 `~/.codex/config.toml` | 写入成功 |

## 连接

| 调用 | 结果 |
|---|---|
| `initialize` | 200，`serverInfo = {name: Blockbench MCP, version: 1.10.1}` |
| `get_capabilities` | `blockbench 5.2.2`、`environment desktop`、`win32`；`project` 字段在打开项目后返回 {name, uuid, save_path}（bb_build 的 --into/--force 依赖它，缺该字段时回落到 get_project_info） |
| `tools/list`（无项目） | 17 个 |
| `tools/list`（java_block + 贴图的项目） | 68 个 |
| `tools/list`（java_block、无贴图的项目） | 60 个 |

## 建模

| 调用 | 结果 |
|---|---|
| `create_project {name:"mcp-dagger-demo", format:"java_block"}` | 返回 UUID 与资源链接 |
| `place_cube`（4 个体块） | 4 个 cube 全部返回 ID |
| `create_texture {16×16}` | 建图成功 |
| `get_project_info` | counts：cubes 4 / textures 1 / outliner 4；格式 Java Block/Item |
| `list_export_formats` | 16 个 codec，当前格式 codec = `java_block` |
| `list_modes` | `edit/paint/display` 可用，`animate` 不可用 |

## 截图

| 调用 | 尺寸 | 观察 |
|---|---|---|
| `capture_screenshot {max_size:1400}` | 1400×670 | 窗口被其他应用遮挡时返回黑帧（93 万/93.8 万像素为纯黑），重复调用结果一致 |
| `capture_app_screenshot` | 3440×1403 | 正常返回完整窗口画面 |

结论：遮挡状态下抓视口不可靠，排障时先用 app 截图确认"是不是画面问题"。

## 未验证

- `export_model` 实际写盘与游戏内加载（本机未装 Minecraft 客户端）。
- Bedrock 实体的动画/骨骼链路。
- headless stdio 服务器（`npx -y github:jasonjgardner/blockbench-mcp-plugin`）。
- 视频里 5000→600 组件的结果（属于作者案例，未复现）。

