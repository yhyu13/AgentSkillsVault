# YSM 格式事实（2026-11-21 抓取）

本文件只写能用起来的东西。每条都标了证据级别：

- **A**：官方 wiki 明确写死，违反就缺件。
- **B**：默认模型 / 默认动画的约定，官方没声明强制；偏离会掉默认动画，但模型仍能加载。
- **未验证**：只在一处看到，没做源码核对；不要写进合同当 error。

主要来源：

| 来源 | 用途 |
|---|---|
| YSM 官方 wiki：https://yesstevemodel.github.io/en/wiki/type/ | 模型格式、加载目录、三种打包形式 |
| 官方中文 wiki：https://ysm.cfpa.team/wiki/tph2yetr/ | 模型制作、硬编码组名表 |
| yan-mc/blockbench-ysm-agent 的 research/ysm-format.md | YSM-Utils-Plugins v2.6.0 源码逐行核对、默认包实测 |
| 旧版完整指南：https://www.mcmod.cn/post/2955.html | 命名规范、arm.json 做法（部分过时） |

## 1. 包结构

一个包 = 包根的 ysm.json + 任意子目录。

| 路径 | 作用 | 证据 |
|---|---|---|
| ysm.json | 唯一固定名、固定位置；spec 必须为 2 | A |
| models/main.json | 玩家主模型，files.player.model.main 必填 | A |
| models/arm.json | 第一人称手臂，可选 | A |
| animations/、controller/ | 动画与控制器，路径由 ysm.json 索引 | A |
| textures/default.png | 主贴图，默认 128×128 | A |
| lang/、avatar/、sounds/、functions/ | 语言、头像、音效、函数 | B |

最小 ysm.json：

~~~json
{
  "spec": 2,
  "metadata": { "name": "My Model", "license": { "type": "CC0" } },
  "properties": { "height_scale": 0.7, "width_scale": 0.7 },
  "files": {
    "player": {
      "model": { "main": "models/main.json", "arm": "models/arm.json" },
      "texture": ["textures/default.png"]
    }
  }
}
~~~

files.player.texture 的元素可以是字符串，也可以是 {uv, normal, specular}；normal/specular 是 PBR 贴图，本技能不校验。

## 2. 模型格式

- Bedrock geometry **1.12.0+**，minecraft:geometry 数组；YSM 用 geckolib 渲染。
- 1 单位 = 1/16 格，Y 向上；原点在脚底中心。
- 默认主模型 64 根骨骼 / 172 cubes；几何高 43.3 单位，乘 height_scale 0.7 后约 30.3 单位（≈1.89 格）。
- 贴图默认 128×128；per-face UV 是默认包的唯一用法。up/down 面在 JSON 里存的是翻转后的值，交给 Blockbench 处理，不要手写。

## 3. A 级硬编码骨骼（官方明确）

| 组名 | 作用 | 缺失后果 |
|---|---|---|
| Head | 头部；游戏自动加视角摆动 | 没有跟随视角的头部动作 |
| AllHead | 更真实的第一人称 / Better Combat | 第一人称不隐藏头部 |
| ViewLocator | 视角高度由它的 pivot Y 决定 | 第一人称视点错位 |
| LeftHandLocator | 主手物品定位，必须在 LeftHand 里 | 主手物品不渲染 |
| RightHandLocator | 副手物品定位，必须在 RightHand 里 | 副手物品不渲染 |
| ElytraLocator | 鞘翅 | 鞘翅不渲染 |
| Left/RightShoulderLocator | 肩上鹦鹉 | 鹦鹉不显示 |
| Left/RightWaistLocator | 腰间拔刀剑 | 腰间刀不显示 |
| BladeLocator / SheathLocator | 主手拔刀剑刀身 / 刀鞘 | 对应部件不显示 |
| PistolLocator / RifleLocator | TACZ 手枪 / 步枪背挂 | 枪不显示 |
| BackpackLocator | 背包（女仆 / mod） | 背包不显示 |
| ysmGlow* | 该组发光 | 光影下不发光 |
| Background | 第一人称手臂背景 | 背景不显示 |

LeftHandLocator 的父级必须是 LeftHand，RightHandLocator 必须在 RightHand 里；这条有官方原文，校验器按 error 处理。 表中其余挂点的父级来自默认模型（B 级），校验器只给 warning；偏离会掉默认位置或动画，但不会阻止加载。

## 4. B 级默认层级（偏离只掉动画）

~~~text
Root
└ MAllBody
  └ AllBody
    ├ UpBody → UpperBody → AllHead → MHead → Head
    │            ├ Arm → LeftArm → LeftForeArm → LeftHand → LeftHandLocator
    │            └ Arm → RightArm → RightForeArm → RightHand → RightHandLocator
    └ DownBody → Leg → LeftLeg / RightLeg
~~~

默认动画文件里出现的骨骼名都属于事实兼容集。改名不阻止加载，但对应动画失效。
所以校验器把这一层写成 warning，不写成 error，避免误杀原创骨骼包。

## 5. 缩放、原点与尺寸

- height_scale / width_scale 默认 0.7；插件 UI 允许 0.05–2。
- 原点在脚底中心。最低 cube 的 Y 不是 0，模型就会悬空或陷地。
- 校验器的身高是「包围盒高 × height_scale ÷ 16」，不是写死 32 单位。

## 6. 第一人称手臂

- arm.json 只有两个根：LeftArm、RightArm；旋转归零，垂直向下。
- 可加 Background 组做背景。
- 旧版指南要求删掉 Root；官方默认包本身就没有 Root。

## 7. 打包与安装

- 支持三种形式：文件夹、zip、加密 .ysm。
- 自定义模型放在游戏目录 config/yes_steve_model/custom/<包名>/。
- 文件夹形式便于改一处、重载看一次；分享时再压 zip。

## 8. 明确未验证

以下内容不要写成规范：

- Root → MAllBody → AllBody → UpBody 的层级是否被 YSM Java 侧硬编码（官方未列）。
- 名为 molang 的空骨骼是否必须存在（默认包有，可能只是约定）。
- visible_bounds 是否参与运行时剔除（大概率是）。
- .ysm 加密格式的具体算法（本技能不生成 .ysm）。
