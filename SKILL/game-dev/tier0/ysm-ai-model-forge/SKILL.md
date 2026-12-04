---
name: ysm-ai-model-forge
description: 用参考图一轮生成可用的 Yes Steve Model（YSM / 是史蒂夫模型）Minecraft 玩家模型：先锁 YSM 运行时契约，再编译一次性生成 brief，最后用脚本校验 ysm.json、骨骼与定位组、贴图、UV、缩放和第一人称手臂，并修掉「进游戏不显示手持物/鞘翅/背包」这类无声失败。Use when 用户拿一张角色图或三视图要出 YSM / 是史蒂夫模型 / Blockbench 模型，要求「AI 一轮直出」，要检查或修复一个 ysm.json 模型包，或问为什么模型进游戏后手持物、鞘翅、背包、拔刀剑不显示。不用于非 Minecraft 角色绑定、通用 3D 动画、纯美术原画，也不是视频转课件工具。
version: "2026.11.21"
license: MIT
metadata:
  category: game-dev
  outputs: ysm-pack, generation-brief, validation-report
  entry: scripts/check_ysm_pack.py
  verified_on: windows / python 3.13
---

# YSM AI Model Forge

把「参考图 → AI 一轮出模型」拆成一份能验收的合同。
生成器只负责形状、体块、配色和贴图排布；坐标系、骨骼名、定位组和打包由你负责。
这四件事生成器不会替你记住，而它们决定模型进游戏后是完整的，还是少了半身装备。

## 先判断是不是这条路

| 用户要的 | 用这个技能？ |
|---|---|
| 一张角色参考图 → YSM / 是史蒂夫模型 / Blockbench 玩家模型 | 是 |
| 检查、修复已有 `ysm.json` 包，或解释「为什么不显示」 | 是 |
| 给模型补手持物、鞘翅、背包、拔刀剑的定位组 | 是 |
| 非 Minecraft 角色的骨骼绑定、通用 3D 动画、写实渲染 | 否 |
| 只要一张角色原画或贴图，不要可加载模型 | 否 |
| 把讲解视频做成课件 / 口播片 | 否，用视频重讲类技能 |

## 30 秒版

1. 写 `character.json`：名字、轮廓、配色、比例、要挂的装备。
2. ```python scripts/brief.py character.json --out briefs/``` 生成一份带骨骼清单和验收条款的 brief。
3. 把 brief 和参考图一起交给生成器；按「轮廓 → 脸与发 → 装备」三遍收敛，不换参考图。
4. ```python scripts/check_ysm_pack.py <包目录或 zip>```，先把 error 清零，再看 warning。
5. 进游戏三测：空手站/走、双手各持一件、鞘翅与背包各穿一次。

## 原片展示了什么，没有展示什么

原片 92 秒，只说了三句：这是群友给的参考图；这是 GPT-6.2 制作的 Blockbench 模型；这是游戏内 YSM 模型展示。
它没有给提示词，也没有讲骨骼命名和打包。

所以本技能不编造「原片里的提示词」。它补的是原片跳过的部分：生成器能画出形状，但不懂 YSM 的运行时契约。
这份契约来自 YSM 官方 wiki 与 YSM-Utils-Plugins v2.6.0 源码，证据分级写在 `references/ysm-format.md`。
凡是没核到的，标 **【未验证】**，不写成规范。

## 硬合同（生成前先锁死）

| 项 | 值 | 不遵守会怎样 |
|---|---|---|
| 几何格式 | Bedrock geometry **1.12.0+**，`minecraft:geometry` 数组 | 加载失败或整包不识别 |
| 贴图 | 默认 **128×128**；像素图不要开平滑 | 贴图错位、糊边 |
| 单位 | 1 单位 = 1/16 格；原点在**脚底中心** | 模型悬空或陷地 |
| 身高 | 默认模型几何高 43.3 单位 × `height_scale` 0.7 ≈ 30.3 单位（≈1.89 格） | 比玩家高一头或矮半截 |
| 根骨骼 | `Root` → `MAllBody` → `AllBody` → `UpBody`/`DownBody`（默认规范，B 级） | 默认动画错位，模型仍能加载 |
| 定位组 | `Head`、`Left/RightHandLocator` 等 A 级名，一个字都不能改 | 手持物、鞘翅、背包直接不渲染 |
| 配置 | 包根 `ysm.json`，`spec: 2`，`files.player.model.main` 必填 | 游戏列表里看不到模型 |

完整的 A 级 / B 级骨骼表见 `references/ysm-format.md` 第 2 节。

## 四步流程

### 第一步：编译 brief

`scripts/brief.py` 把一张角色卡变成生成器能执行的合同，而不是一句「帮我做个角色」。
它输出三份东西：中文提示词、英文提示词、验收清单。合同里固定写进：

- 输出契约：Bedrock geometry、128 贴图、唯一 `Root`、脚底原点。
- 骨骼清单：A 级定位组逐个列出，并写明父级。
- 贴图预算：128×128 里每个部件能分到多少像素，避免脸只有 6 像素。
- 禁止项：不要新增会抢动画的骨骼，不要删空定位组，不要把多张贴图塞进一个 geometry。

### 第二步：三遍收敛

一遍出完整模型通常只能得到「轮廓对、细节糊」。把生成拆成三遍，每遍只改一类问题：

| 遍 | 只解决 | 不改 |
|---|---|---|
| 1 | 轮廓、体块比例、朝向 | 脸、发丝、装备 |
| 2 | 脸、眼睛、发型分区、主色块 | 骨骼、贴图尺寸 |
| 3 | 手持物、鞘翅、背包等挂点与配件 | 轮廓与配色 |

每遍结束都跑一次校验器。**不要把三遍合成一次长对话**：上下文越长，模型越容易改掉上一轮已经对的骨骼名。

### 第三步：校验

```bash
python scripts/check_ysm_pack.py path/to/pack
python scripts/check_ysm_pack.py path/to/pack --json report.json
python scripts/check_ysm_pack.py path/to/pack --fix -o path/to/pack.fixed
python scripts/check_ysm_pack.py --selftest
```

校验器只做机械判断，不做审美判断：

- `ysm.json` 在包根、`spec` 为 2、`metadata.name` 存在（`license` 缺失只给 warning）。
- `files.player.model.main` 指向的文件存在且能解析。
- 几何 `format_version` ≥ 1.12.0，贴图尺寸与声明一致。
- 必需定位组存在（Head、LeftHandLocator、RightHandLocator）；其余挂点缺失给 warning。
- 任何父级指向不存在的骨骼都算 error；手部定位组挂错父级也算 error。
- geometry 至少有一个 cube；全是空骨骼的包直接 error。
- 骨骼不重名；空定位组没有被导出设置剪掉。
- 每个面的 UV 落在贴图范围内；手臂模型的根是 `LeftArm` / `RightArm`。
- 估算身高（包围盒 × `height_scale`）落在 1.4–2.3 格。

每个错误码的含义与常见原因见 `references/codes.md`。

`--fix` 只修机械项：补 `spec`、补 `metadata` 默认值、补缺失的两只手部定位组（pivot 继承父骨骼）。
加 `--add-optional` 才会补其余挂点（鞘翅、背包、拔刀剑等）。
它不动几何、不动贴图、不动动画；修完仍要重新跑一遍校验。

### 第四步：进游戏三测

包放进 `config/yes_steve_model/custom/<你的包名>/`，重载或重启后：

1. 空手站立与行走：看头身比、脚是否贴地、默认动画有没有错位。
2. 主手、副手各拿一件：看 `LeftHandLocator` / `RightHandLocator` 的位置与朝向。
3. 穿鞘翅、背背包、切第一人称：看 `ElytraLocator`、`BackpackLocator` 和 `arm.json`。

少一项就不算交付。模型能加载，不等于模型能用。

## 最常见的无声失败

| 现象 | 原因 | 处理 |
|---|---|---|
| 手持物、鞘翅、背包全不显示 | 导出时关了 `export_empty_groups`，30 根空定位骨骼被剪掉 | 打开该选项重新导出；或用 `--fix` 补回定位组 |
| 只有一只手不显示物品 | 定位组父级挂错，或名字被改成 `LeftHand_Locator` | 名字与父级按 A 级表恢复 |
| 模型悬空 / 陷进地面 | 原点不在脚底，或 `height_scale` 被改 | 原点归零到脚底，缩放回 0.7 |
| 贴图错位、上下颠倒 | 用了 box UV，或 up/down 面没有按 Bedrock 约定翻转 | 统一 per-face UV，让 Blockbench 导出 |
| 第一人称手臂不见了 | `arm.json` 根不是 `LeftArm`/`RightArm`，或带着 `Root` | 只保留两条手臂根，旋转归零、垂直向下 |
| 模型列表里没有这个包 | `ysm.json` 不在包根，或 `spec` 不是 2 | 用校验器先过一遍 |

更多条目与复现方式见 `references/failure-modes.md`。

## 交付前

```bash
python scripts/brief.py examples/character.example.json --out briefs/
python scripts/check_ysm_pack.py examples/good-pack
python scripts/check_ysm_pack.py --selftest
```

三条都通过，才算「模型可交付」。成品的观感仍要自己进游戏看一遍：
脚本只能证明它符合契约，不能证明它好看。

## 边界

- 本技能产出**文件夹包与 zip**。`.ysm` 加密包由 YSM 生态工具生成，不在本技能范围内。
- 不保证生成器的美术质量；它保证的是「生成出来的东西能被 YSM 正确加载」。
- 只覆盖玩家主模型与第一人称手臂。投掷物、载具、方块替换不在默认路径里。
- YSM 版本差异会改变个别字段行为；升级模组后重跑校验器，不要沿用旧结论。

## 证据等级

| 级别 | 含义 | 例子 |
|---|---|---|
| A | 官方 wiki 明确写死 | `Head`、`LeftHandLocator`、`spec: 2` |
| B | 默认模型/动画约定，官方未声明强制 | `Root→MAllBody→AllBody` 层级、`molang` 骨骼 |
| 未验证 | 只在一处看到，未做源码核对 | 运行时是否硬编码 `Root` 层级 |

写进合同前先看级别。B 级写成 warning，不写成 error，否则会误杀合法的原创骨骼包。
