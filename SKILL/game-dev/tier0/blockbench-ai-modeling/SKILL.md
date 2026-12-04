---
name: blockbench-ai-modeling
description: 用任意 AI Agent 经 Blockbench MCP 做 Minecraft 风格模型的可执行流程：连接取证、项目规范、方块灰模、贴图、骨骼、动画、自评与打包验收。Use when 用户要「用 AI 在 Blockbench 里做 MC 风格模型」「把参考图或一句话做成 .bbmodel」「接 Blockbench MCP / bb-mcp」「做 Bedrock geo 低模或 Java block 方块模型」，或要给 AI 建模定规范、评分与技能库。不用于：Blender 写实资产、高模雕刻、纯贴图绘制、只安装 Blockbench、没有 Agent 的手工建模。
version: "2026.11.21"
license: MIT
metadata:
  category: 3d
  outputs: bbmodel, geo.json, java block model, png, scorecard
  verified_on: windows / python 3.13 / fixture selftests (desktop-plugin path not exercised here)
---

# Blockbench AI 建模

三句话记住这套流程：

1. **AI 不会自动记住你的标准。** 不写规范，它每一轮都从零猜。
2. **连上不等于能建。** 工具列表有名字、端口有响应，都不算；方块出现在视口里才算。
3. **灰模先过识别关，再谈贴图和动画。** 只看模型就能猜出是什么，才允许往下走。

原片 201 秒讲的是同一件事：把「AI 建模」从一次性提示词，变成一套能反复用的工作方法。
本技能把其中能机械化的部分做成脚本，剩下必须用眼睛判断的部分单独标出来，不假装验过。

## 先报三个数，再动手

| 项 | 含义 | 本技能默认 |
|---|---|---|
| 方块预算 | `elements` 数量上限 | 200（Bedrock 低模） |
| 贴图上限 | 单边像素 | 512，像素画建议 16/32/64 |
| 识别阈值 | 缩略图下能否认出 | 3 秒内说对，且不是靠颜色 |

三个数先写进 `spec.json`，再用 `scripts/check_spec.py` 验。数字没写，后面所有评分都没有基准。

## 五个证据

缺任何一个，都不算交付完成。

| # | 证据 | 怎么拿 | 谁验 |
|---|---|---|---|
| 1 | 连接成功 | 工具列表有 `place_cube`，且视口里真的多了一个方块 | 人眼 / 截图 |
| 2 | 规范可执行 | `check_spec.py spec.json` 退出码 0 | 脚本 |
| 3 | 灰模认得出 | 缩略图给没看过的人，3 秒说对 | 人，记录在 scorecard |
| 4 | 模型体检 | `inspect_bbmodel.py` + `score_model.py`，且交付总分过线 | 脚本 |
| 5 | 交付完整 | `verify_package.py` 退出码 0 | 脚本 |

## 一、连接：三级验证，逐级过

Blockbench 桌面版 → `File > Plugins > Load Plugin from URL` → 粘贴
`https://jasonjgardner.github.io/blockbench-mcp-plugin/mcp.js`。

插件面板启动本地服务，默认 `http://127.0.0.1:3000/bb-mcp`（原片作者用的是 3002；端口与路径在插件设置里可改，
以面板显示的为准，不要照抄）。把这一个地址填进 Agent 的 MCP 配置。

三级验证，前一级不过不做下一级：

1. `tools/list` 里出现 `place_cube` / `list_outline` / `create_project`；
2. 浏览器或 `curl` 打这个地址有响应（401/406 也算通，说明服务在）；
3. 说「在当前项目中心放一个 16×16×16 的方块」，截图确认它真的出现。

失败时的排查顺序写在 `references/connection.md`：端口 → 项目格式 → 项目是否打开 → 权限。
**不要**在连接没过时开始建模，否则你会在「模型没出来」和「连接断了」之间反复猜。

## 二、先写规范，再让 AI 动手

`spec.json` 七项：名称、格式、预算、贴图上限、网格、配色、动画计划。模板在 `assets/spec.template.json`。

```json
{
  "name": "iron_lantern",
  "format": "bedrock_entity",
  "cube_budget": 40,
  "texture_max": 64,
  "grid": 16,
  "palette": ["#26221f", "#8a8f98", "#ffd166"],
  "animation": { "clips": ["idle"], "loop": true, "length_sec": 2 }
}
```

规范里最容易漏的两项：**网格**（方块坐标必须是 1/grid 的整数倍，默认 grid=16；否则导出后接缝对不齐）
和**配色数量**（超过 6 色，低模会糊成一片）。`check_spec.py` 会拦这两项。

项目格式一开始就定死：`bedrock_entity` 做角色与生物，`java_block` 做方块与装饰，
`free` 只在草图阶段用。中途换格式等于重做 UV。

## 三、建模循环：灰模 → 贴图 → 骨骼 → 动画

每一步都有「不许进入下一步」的条件。这不是洁癖，是因为后面的每一步都会放大前一步的错误。

**1. 灰模。** 只用 `place_cube` / `add_group` / `modify_cube`，不上贴图。
先定三视图比例，再堆细节。判据：缩略图 96 px 下能认出是什么。认不出就改轮廓，
**不要靠加细节救**——细节只会让模糊的轮廓更模糊。

**2. 贴图。** 先铺大色块，再补明暗，最后点高光。一次只改一个面，改完立刻看接缝。
贴图尺寸先小后大：16×16 能过，再考虑 32×32。直接上 512 的低模，九成是糊的。

**3. 骨骼。** 每根骨对应一个真实可动部位（头、上身、左上臂、左小腿……），pivot 放在关节处。
没有骨骼的模型只能看不能动；骨骼乱七八糟的模型一动就散。

**4. 动画。** 先做 idle，再做动作。idle 只动 2–3 根骨、幅度 2–4 度，循环首尾必须同帧。
`inspect_bbmodel.py` 会检查首尾关键帧是否一致。

**5. 微调。** 改一处、看一次、对就记进技能库。AI 做到 95% 就停手，剩下 5% 交给人在
Blockbench 里拖。继续让 AI 改，通常是用十轮换来 −2% 的收益。

## 四、评分：能算的算，不能算的别装

`scripts/score_model.py` 算三个维度（每维内部再拆子项），每维 0–10：

| 维度 | 子项 |
|---|---|
| model | 预算（方块数 / 上限）、结构（父组覆盖、组数、pivot、层级）、对称（左右镜像误差） |
| texture | 分辨率（相对上限）、覆盖（有 UV 的面 / 总面）、完整（越界与缺失纹理扣分） |
| animation | 骨骼覆盖、循环闭合（首尾关键帧一致）、片段数 |

原片自己的比例是**模型三成、纹理三成、动画两成**，剩下两成没说。脚本默认按 30:30:20
归一化，也可以用 `--weights` 显式改，例如 `--weights model=0.4,texture=0.4,animation=0.2`。

**识别度不在脚本里。** 它必须由人或视觉模型看缩略图给出，用 `--identify N` 传入；
不给就标成 `unverified`，不会替你填 10 分。给了以后，总分 = 三维加权值 × 0.8 + 识别度 × 0.2
（`--identify-weight` 可改，并写进 scorecard）；verify_package.py 会重算总分，拒绝没有识别度、或总分低于 --min（默认 6.0）的 scorecard。

权重是你的：想做可爱风格，就把「又壮又凶」打成低分，并且把这条判断写进技能库；
下次模型才知道「小巧灵活」才是高分。

## 五、技能库：每次交付长一页

AI 不会自己积累。每交付一个模型，追加一条到 `references/library/<family>.md`：

- **范围**：这类模型适用什么格式、预算、视角；
- **判断**：这次哪三个决定是对的、哪一个是错的；
- **猜错**：AI 在没有提示时默认做错了什么（比例、配色、骨骼命名……）。

只用 `scripts/library_add.py` 写，字段缺一个就拒绝。库的价值在「猜错」那一栏——
下次同类任务先读它，比读十篇教程有用。

## 六、命令

```bash
# 规范
python scripts/check_spec.py spec.json

# 体检 + 评分（.bbmodel 或导出的 geo.json）
python scripts/inspect_bbmodel.py model.bbmodel --json
python scripts/score_model.py model.bbmodel --spec spec.json --identify 8 --write scorecard.md

# 交付打包
python scripts/verify_package.py out/ --spec out/spec.json

# 技能库
python scripts/library_add.py references/library/props.md \
  --family prop --scope "..." --judgement "..." --guessed "..."

# 全部自测
python scripts/run_all.py
```

Windows 控制台先设 `PYTHONUTF8=1`，否则中文路径和输出会乱码。

## 七、边界

- `risky_eval` 能在 Blockbench 进程里执行任意 JS。只用它读 API、批量改模型；
  不碰文件系统、不装依赖、不发网络请求。
- Blockbench 官方插件市场不接受带 AI 功能的插件，MCP 插件要从 URL 或自己的仓库装。
- 贴图与模型的版权归你或素材来源；商用前确认参考图授权。
- 本技能只保证「结构与交付可验」，不保证「好看」。好看由识别度那 20% 和人眼决定。
- 本机没有跑通 Blockbench 桌面插件链路时，脚本只能验文件，验不了「方块真的出现」。
  这条证据必须由人补，不要在报告里把它写成已验。

失败对照表见 `references/failures.md`，连接细节见 `references/connection.md`，
评分口径与反例见 `references/rubric.md`，每条「原片说」的时间码见 `references/source-map.md`。
