---
name: ink-studio-pixel-3d
description: 用 Ink Studio 把像素画做成可旋转的三维高斯点场景：先雕 SDF 实体，再 bake 成 splat，最后用 CPU 渲染 PNG 或多角度转台。Use when 用户要安装或试用 ink-studio / Ink Studio、做像素风 3D 场景或角色、把 2D 像素画变成可转的三维资产、排查 Ink Studio 渲染全黑 / Ink Studio 挖洞挖穿 / Ink Studio 圆环只剩一条边 / Ink Studio 输出尺寸不对，或问它到底是 Skill、MCP 还是 CLI。不用于照片级写实、训练式 3DGS、Blender 级角色绑定，或只要一张 2D 像素画的任务。
version: "1.0.0"
license: MIT
metadata:
  category: game-dev
  outputs: png-render, turntable-sheet, scene-js, qa-report
  entry: scripts/ink.sh
  verified_on: windows 10 / node 22.16 / no discrete gpu
  source: https://github.com/siliconjungle/shapeshift-labs-ink-studio
---

# Ink Studio 像素 3D

Ink Studio 不是滤镜，也不是训练式 3DGS。它先用 SDF 图元雕出实体，再把表面采样成一颗颗带颜色的高斯点，最后由 CPU 软渲染成像素画。场景是一份 JS 文件，产物是一张 PNG；这条「写文件 → 跑命令 → 看图」的链路，就是它最适合 Agent 的地方。

## 先判断是不是这条路

| 用户要的 | 用这个技能？ |
|---|---|
| 安装、试跑 ink-studio / Ink Studio | 是 |
| 像素风 3D 场景、道具、角色，能转着看 | 是 |
| 把一张 2D 像素画做成可旋转的三维资产 | 是 |
| 排查 Ink Studio 的全黑、挖穿、圆环只剩一条边、尺寸不对 | 是 |
| 照片级写实、真实照片训练 3DGS | 否 |
| Blender 级绑定、动画、精细角色生产 | 否 |
| 只要一张 2D 像素画或普通插画 | 否 |

## 30 秒版

```sh
# 1) 选安装空间，见下一节。最快是直接用 checkout：
git clone https://github.com/siliconjungle/shapeshift-labs-ink-studio
cd shapeshift-labs-ink-studio
git checkout 8e4b878   # 本技能的数字都基于这个快照
node cli/ink-studio.js render watcher --t 2.6 --colored --out out/watcher.png

# 2) 看图。确认不是全黑，再写自己的场景。
# 3) 写 scene.js，低分辨率渲染一版：900×620 足够判断剪影。
# 4) 改一版看一版；形状对了再加 detail。
# 5) 出转台：node cli/ink-studio.js turn scene.js --n 8 --t 2.6 --colored
```

## 三种安装空间，别装错

| 空间 | 什么时候用 | 命令 | 代价与边界 |
|---|---|---|---|
| checkout | 本机已有仓库；要读源码、改示例 | `node cli/ink-studio.js ...` | 最快；零安装；仓库必须在原位；首次运行会生成 `dist/standalone.js`（约 15 MB，已 gitignore） |
| 本地 npm | 另一个项目要 `npx ink-studio` | `npm install C:/path/to/ink-studio` | 约 2.5 秒；装的是软链接，仓库移动即失效 |
| GitHub npm | 目标机器没有 checkout，要自包含 | `npm install github:siliconjungle/shapeshift-labs-ink-studio#8e4b878` | 约 2 分钟；会拉整仓并跑构建。不写 `#8e4b878` 会拉 HEAD，本技能的数字就不再适用 |

registry 直装不存在：`package.json` 写着 `private: true`，`npm view @shapeshift-labs/ink-studio` 返回 404。看到「一条 npm 命令」的说法，先用 `npm view` 探一下，再决定走哪条路。

## 十条命令，先记四条

| 命令 | 作用 | 本机验收 |
|---|---|---|
| `scenes` | 列出 7 个内置场景 | 通过 |
| `render <id\|file> --t 2.6 --colored --out x.png` | CPU 渲一帧 | 通过 |
| `turn <id\|file> --n 8 --t 2.6 --colored` | 八角度转台图（`turn` 也默认 t=0） | 通过 |
| `stats <id\|file>` | splat 数、颜色占比、构建耗时 | 通过 |
| `validate` | 场景与外观文件校验 | 入口存在，未逐一验收 |
| `clip` | 序列帧输出 | 入口存在，未逐一验收 |
| `sheet` | 同一视角的多个时刻 | 入口存在，未逐一验收 |
| `ghost` | 前后时刻残影叠图 | 入口存在，未逐一验收 |
| `mesh` | 导入 OBJ / glTF / GLB | 入口存在，未逐一验收 |
| `help` | 命令总表（很长） | 通过，但别整页读 |

动画场景必须给 `--t`。t=0 时可能只有地面点阵，看起来像「渲染坏了」，其实只是前摇；静态场景可以用 t=0。

## 场景最小骨架

```js
module.exports = ({ makeBuilder, makeSculpt, KIT: K }) => ({
  id: 'my-scene',
  name: 'My Scene',
  seed: 7,
  build(seed) {
    const palette = [0x05090f, 0x0d2230, 0x1b3b4a, 0x2f6470, 0x63a89f,
                     0xe7ecd9, 0xffd97a, 0xf59b4a, 0xd9652f, 0xfff3d6];
    const B = makeBuilder(seed, palette);
    const S = K.sculpt(makeSculpt(B));

    S.ground({ r: [1, 2, 3] }, { rad: 6, res: 0.2 });
    S.ball([0, 2.0, 0], [1.9, 1.3, 1.15], { r: [8, 7, 9] }, { res: 0.09 });
    S.bake();

    return B.finish({
      cam: { target: [0, 2.0, 0], dist: 9.5, pitch: 0.12, yaw: 0.55 },
      detail: 15, dither: 0.22, radius: 6
    });
  }
});
```

`S.ball(center, radius, material, options)` 的 radius 可以是数字，也可以是 `[rx, ry, rz]` 三元组；后者就是椭球，做胖鱼、圆头角色都靠它。材质用调色板下标：`{ r: [8, 7, 9] }` 表示从暗到亮的色阶。

## 几何与材质速查

完整写法（球 / 盒 / 管 / 车削 / 圆环、椭球、布尔、`torus` 的 `ax`、相机字段）见 `references/geometry-materials.md`。三条必须记住：

- 椭球：`S.ball([0,2,0], [1.9,1.3,1.15], { r: [8,7,9] }, { res: 0.09 })`。
- 精确挖洞：两边 `hold: true`，再 `S.join('cut', a, b, { res: 0.12 })`。`cut` 永远是锐切，`r` 不改变刃口、只影响采样范围；要圆角槽用 `join('cutRound', a, b, { r: 0.12 })`，要斜角用 `cutChamfer`。
- `torus` 默认躺在 XZ 平面；要面向相机，用 `ax: [[1,0,0],[0,0,1],[0,-1,0]]`。

## 黄金循环：五步，快到可以每步都看图

1. 先跑内置场景，把环境和输出路径验证掉。
2. 写场景，首版用 900×620、`res` 0.09–0.12；简单场景 0.3–0.5 秒，内置复杂场景 2–3.5 秒。
3. 立刻读图，只回答一个问题：剪影像不像。
4. 像了再调材质、光照、`detail`；不像就改几何，不要先加细节。
5. 出 `turn --n 8 --t 2.6`，检查背面有没有空洞、悬空、穿模。动画场景漏掉 `--t` 会得到 t=0 的空镜。

## 三个最常踩的坑

完整排查见 `references/troubleshooting.md`（共 10 条症状）。先记这三条：动画场景 t=0 是空镜，必须给 `--t`；裸 `neg` 会切整个累积场，挖洞用 `hold + join('cut')`；`torus` 不转 `ax` 就只剩一条边。

## 验收 rubric（可断言）

- PNG 存在，且 ≥ 5,000 字节；宽高都 ≥ 600。
- 非背景像素占比 3%–60%。纯色或近乎全黑直接判失败。地面占满画面时会超过 60%，这是构图问题：裁掉地面、拉远相机，或用 `--max-fg 0.8` 放宽机器闸并在报告里写明。不要把好图判死。
- 转台整张图用默认阈值可能因为格子多而失真；按单格肉眼验收，或对每格跑一次脚本。
- 在 900 像素宽的图上，剪影能被一眼认出是目标物。
- 八角度转台里没有明显空洞、悬空或穿模。
- 调色板设计目标 ≤ 12 色；自动检查只拦主色 > 32（见 `references/qa-rubric.md`）。
- `stats` 的 splat 数与耗时对照 `references/cli-cookbook.md` 的同规模场景；高一个量级通常说明 `res` 太小。
- 报告里给出完整命令、输出绝对路径、迭代次数、未解瑕疵。

判定分两道闸，不再写「三条都必须过」：机器闸是 `check_render.py` 退出 0，或用 `--min-fg` / `--max-fg` 显式放宽并把理由写进报告；人闸是剪影与转台逐格看。两道都过才算过。

`scripts/check_render.py` 会把前几条自动跑掉（需要 Pillow ≥ 9.1）。脚本路径都相对于本技能目录，不是仓库路径：

```sh
python scripts/check_render.py out/fish.png --min-bytes 5000 --min-side 600
```

`--out` 直接覆盖同名文件，不询问；覆盖前先确认那不是唯一一份成图。

## 两个可复现样例

- `examples/fat-fish.js`：15 个实体（1 地面 + 12 个可见 + 2 个负实体）。
- `examples/cindy.js`：17 个实体，圆头、面罩、天线、胸口 C 字。

```sh
node cli/ink-studio.js render path/to/fat-fish.js --colored --out fish.png
node cli/ink-studio.js turn   path/to/fat-fish.js --n 8 --t 2.6 --colored --out fish-turn.png
node cli/ink-studio.js stats  path/to/fat-fish.js
```

## 宿主与集成

Ink Studio 只要求 Node 18+ 和一个可执行 shell，不要求 MCP。它不挑宿主，挑的是「有没有 shell」和「能不能看见输出」；本次只在 Cindy 上做了完整验证。

- Cindy（Windows 10 / Node 22.16）：已验证，完整跑通安装、写场景、渲染、看图、转台。其他具备 shell 与读图能力的 coding agent 理论上同样可用，但本次没有逐一验证。
- DeepSeek Harness（未验证）：桌面 GUI，无 CLI；结构上具备 Full access 与终端，但本次桌面锁屏，注入未成功。
- Kilo CLI：`kilo run --auto` 有无头入口，但需要有效 provider；本次本机所有 provider 都没产出回复，未验证到 shell。

## 脚本与参考文件

```sh
# 包装脚本：在 checkout 里或设置 INK_STUDIO_HOME 后使用
INK_STUDIO_HOME=path/to/ink-studio bash scripts/ink.sh render watcher --t 2.6 --colored
```

- 安装空间：`references/install-spaces.md`
- 命令与参数：`references/cli-cookbook.md`
- 几何与材质：`references/geometry-materials.md`
- 故障速查：`references/troubleshooting.md`
- 验收与 A/B：`references/qa-rubric.md`
- 来源与证据：`references/source-notes.md`
- 评测记录：`references/eval-log.md`

本文件保留判断阈值和少量数量级，目的是不用翻页就能做决定；精确的耗时、尺寸、splat 数、评测分只在 `references/cli-cookbook.md` 与 `references/source-notes.md` 维护。改数字时先改那两处，再回填本文件里重复出现的同一个数——这里的重复是快捷方式，不是第二个来源。

## 边界

- 没有打包的 GUI 应用；仓库 docs 下另有一份 headless 场景编辑器文档（scene-editor.md）与 `K.authoring.sceneEditor`，本次未验收。要 viewport 或 UI 得自己写。WebGL 实时预览本次也未验收。
- 它是雕塑与程序化场景工具，不是 Blender 替代品；精细绑定、动画、正式生产不在范围内。
- 文档面很大：README、docs 与 help 都不是用来通读的。按任务取三节：First sculpted scene、Geometry and materials、Rendering and command reference（规模见 `references/source-notes.md`）。
- 本次验收只覆盖 Windows 10 + Node 22.16 + 无独显；其他系统与 GPU 未测。

## 证据与来源

仓库 `siliconjungle/shapeshift-labs-ink-studio`（MIT，v0.1.0），2026-11-16 建仓。视频 BV1pk1EzxEYS 说「一条安装命令装上」，但 npm registry 没有这个包，必须 clone 或本地 / GitHub 安装。详细测量、宿主测试与未验证清单见 `references/source-notes.md`（快照 commit `8e4b878`）。
