---
name: blockbench-mcp-modeling
description: 用 Blockbench MCP 让 Agent 真的在 Blockbench 里建出 Minecraft 模型。覆盖桌面插件装载与权限、按格式门控的工具面、灰模到像素上色的闭环、截图迭代、组件预算与导出校验。Use when 用户要做 Blockbench 建模、Minecraft 物品/方块/实体模型、复刻参考图、给模型加动效，或 MCP 连不上 Blockbench、要把这套桥装到本机。不用于 Blender 资产、纯贴图绘制、开服插件开发。
version: "2026.11.21"
license: MIT
metadata:
  category: game-dev
  outputs: bbmodel, json, png, zip
  entry: scripts/bb_client.py
  verified_on: windows 11 / Blockbench 5.2.2 / blockbench-mcp 1.10.1 / python 3.12
---

# Blockbench MCP 建模

目标不是"让模型看起来像"，而是**在 Blockbench 里真的存在一个可编辑、可导出、能进游戏的模型**，并且每一轮修改都能用截图和项目计数证明。本机实测基线：Blockbench 5.2.2 + MCP 插件 1.10.1，桌面插件走 `http://localhost:3000/bb-mcp`，`create_project` → `place_cube` → `create_texture` → `capture_screenshot` 全链路跑通（证据见 [实测记录](references/verified.md)）。

## 先选连接方式

| 场景 | 走法 | 代价 |
|---|---|---|
| 用户开着 Blockbench，想边看边改 | 桌面插件 HTTP `:3000/bb-mcp` | 需要 GUI 在跑，插件权限要点两次"始终允许" |
| 批量/无人值守、并行多个模型 | headless stdio `npx -y github:jasonjgardner/blockbench-mcp-plugin --root <models>` | **本机未验证**；不需要 GUI，但这条路径没跑过，先用桌面 HTTP |
| 只想读/改 `.bbmodel` 文件 | headless 的 validate/convert/render 工具 | 不是"操作编辑器中"的语义，别混用 |

本技能默认桌面 HTTP。判断标准很简单：`python scripts/bb_client.py doctor` 能返回 serverInfo，就是活的桥；连不上先按 [安装与排障](references/install.md) 走，不要把网络问题当成模型不会建模。

## 环境自检（每次开工四步）

1. `python scripts/check_env.py`：查 Blockbench 安装路径、插件文件、3000 端口、serverInfo 版本。
2. `get_capabilities`：确认 `blockbench.version`、`plugin.version`、`environment` 是 desktop。
3. `list_modes` + `list_export_formats`：确认当前格式支持哪些模式与导出 codec。
4. `save_checkpoint` 或先记下 `get_project_info`：动手前的现场要能退回去。

没有项目时工具只有 17 个；建了 java_block 项目后变 60 个（带贴图时 68 个）——**工具变少不代表插件坏了**，是按格式与项目内容门控。这个差别是本技能最容易踩的坑。工具名以 `python scripts/bb_client.py tools` 的实时输出为准；在没把 MCP 注册进客户端之前，一律通过这个脚本调用。

## 五分钟跑通一次

new-project.json：

```json
{"name": "smoke", "format": "java_block"}
```

```bash
python scripts/check_env.py                 # 桥在不在、版本对不对
python scripts/bb_client.py call create_project --json-file new-project.json
python scripts/bb_build.py examples/spec-dagger.json --into smoke --shot out/smoke.png
python scripts/bb_client.py call get_project_info
```


这四步能跑完，说明：进程在、插件装了、权限给了、工具按格式暴露了、截图能出。跑不完就停在失败的那一步排障，不要往下写模型——桥坏了的时候，模型改十轮也不会有一轮是真的。

## 建模循环

1. **读参考，定版本**。先问清 Java 物品、Bedrock 实体还是方块；看参考图的前/侧/斜三个方向的轮廓、厚度和负空间，而不是先想配色。
2. **估预算**。按主体、装饰、描边、动效分别估组件与面数，写成一句话再动手。超预算先改表示方式，不要先堆再优化。
3. **灰模**。`create_project` + `place_cube`，不加贴图，只验证轮廓、厚度、比例。用 `capture_screenshot` 看一眼，再决定下一批体块。
4. **上色与 UV**。`create_texture` 建 16 或 32 像素贴图，`apply_texture` 绑定，再用 `get_cube_uv`/`set_cube_uv` 收敛 UV。像素语言统一：硬边、少量中间色/亮色/暗色。
5. **动效按格式选路**。先 `list_modes`：Java 物品没有 Animate 模式，所谓"齿在转"要靠动画贴图、分帧几何或客户端扩展，不能假装是原生物品动画。
6. **Display 检查**。`enter_display_mode` / `set_display_transform` 看第一/第三人称手里的样子，位置尺寸当场调。
7. **导出与自检**。`list_export_formats` 选 codec → `export_model` → 重新读导出的 json 核对组件数、UV、材质。编辑器里好看只是第一关。

细节参数（坐标范围、box UV、贴图像素密度、display 槽位）见 [建模流程](references/workflow.md)。

## 提意见要让模型改得准

- 说清"哪里不对 + 想要什么"，一句一个点："链齿转向反了，逆时针；齿距再密一倍"。
- 能截图就截图，圈出区域再说话。截图比形容词准。
- 一次只改一类问题；形状、颜色、动效混在一轮里，改坏了分不清是谁的锅。
- "优化一下"必须带约束："外观不变、把组件从 5000 压到 700 以内"，否则模型会拿降质换数字。

## 组件预算

视频里的电锯刀一度堆到 5000 多组件，按规则删不可见面、合并重复件后压到 600 多，外观不变。可复用的判定和测量方式见 [组件预算](references/performance.md)：先算再堆、按结构建模、动画存运动不存副本、清理要有证明、优化不得偷换外观。

## 常见坑

- **截图全黑**：窗口被遮挡时 Chromium 会拿不到合成帧。换 `capture_app_screenshot`，或让窗口可见后再抓。
- **权限弹窗卡死**：插件首次加载会弹两次 Windows 权限框（进程访问、网络访问），不点"始终允许"安装就永远停在半路。
- **`risky_eval` 当万能钥匙**：它改的东西不自动进 Undo，能不用就不用；必须用时先记作用范围。
- **磁盘与屏幕不同步**：未保存的工程只在内存里。改大结构前先 `save_checkpoint`。
- **把编辑器指标当游戏性能**：组件数、编辑器 FPS 都不能单独证明游戏帧率，报告里分开写。

## 交付清单

模型本体（`.bbmodel` 或导出 json）、引用的贴图、目标资源包结构、`get_project_info` 的组件统计、至少三视角截图、以及"哪些验过、哪些没验"的一句话。缺哪项就写缺哪项，不要用"已完成"盖过去。

## 判断"这一轮做完了"的四个数字

改完一版，立刻取四个数，和上一版对比，别靠感觉：

| 数字 | 怎么取 | 看什么 |
|---|---|---|
| 组件数 | `get_project_info` 的 counts.cubes + meshes | 是否按预算增长，有没有批量复制失控 |
| 贴图 | counts.textures 与 `list_textures` 的尺寸 | 是否为了局部细节开了大图 |
| 模式 | `list_modes` | 当前格式到底支持哪些编辑/动画能力 |
| 画面 | 三视角截图 | 轮廓、厚度、配色是否真的变了 |

四个数都对上，这一轮才算完。只改了一个数字（比如组件压下来了）而画面退化了，那是换了一个模型，不是优化。

## 边界

不接的活：Blender/UE 的模型资产、纯贴图绘制、Minecraft 服务端插件开发、把 `.bbmodel` 当成通用 3D 交换格式去做渲染管线。遇到这类需求直接说明，不要用 Blockbench 硬套——格式、坐标系和导出语义都不一样，套出来的东西既不能进游戏也不能进引擎。

## 参考文件

| 文件 | 用来做什么 |
|---|---|
| [references/install.md](references/install.md) | 装 Blockbench、装插件、注册 MCP、排障 |
| [references/tools.md](references/tools.md) | 按类别查工具名、真实参数（`apply_texture{id,texture}`、`export_model{codec_id}`）与 experimental 边界 |
| [references/workflow.md](references/workflow.md) | 灰模、UV、贴图、Display、导出的具体参数 |
| [references/performance.md](references/performance.md) | 组件预算与保真优化规则 |
| [references/verified.md](references/verified.md) | 本机实测数字与未验证项 |

