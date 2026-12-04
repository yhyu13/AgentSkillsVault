---
name: mg-code-to-video
description: 把一句话或一个主题做成由代码绘制、逐帧渲染的运动图形短片。先锁定 15 种 MG 风格之一的签名特征，再按四段式提示词写分镜与技法，生成可任意时刻重绘的网页，用无头 Chrome 逐帧截图、ffmpeg 合成，最后让独立评审按七个维度打分再改一轮。Use when 用户要做 code-to-video、代码生成的 MG 片头 / 科普动画 / 动态海报 / 信息型产品演示，想复用 mg-styles-15 的风格与提示词，或要求「文字和数字不能出错、成片可以精确重渲」。信息型、文字与数字必须逐字正确、需要 15 种命名风格与四段式提示词时用本技能；情绪型或作品集式动效、需要长片旁白或 TTS 的片子用 motion-showreel；扩散视频模型的提示词用 h3-seedance-prompt-library；不用于实拍剪辑与写实人物生成。
version: "2026.12.3"
license: MIT
metadata:
  category: video
  outputs: mp4, html, wav, prompt
  entry: scripts/new_film.py
  verified_on: windows / node 22 / playwright / ffmpeg 8.1 / python 3.13
---

# MG Code-to-Video

一句话进来，一支由代码画出来的运动图形短片出去。画面不是扩散模型采样出来的，是 `renderAt(t)` 算出来的；所以同一份源码在同一渲染环境下可以逐帧重渲，文字、数字、品牌名不会糊，也不会每次换一张脸。跨 Chrome、字体、GPU 或编码器时只保证视觉一致，用 PSNR 容差验收。

这套方法来自开源项目 `mg-styles-15`（MIT）：15 种 MG 风格，每种一支 10 秒片，全部由编码 agent 写代码完成，并经过两轮独立评审。本技能把它压成一条可执行的链路，并补上本机的闸门与失败处理。

## 什么时候用，什么时候不用

| 你想要 | 用本技能 | 说明 |
|---|---|---|
| 片头、产品功能片、科普动画、动态海报、数据可视化短片 | 是 | 代码负责精确排版与数字 |
| 同一支片子要改文案、换语言、换品牌色后重出 | 是 | 源码在，改完重渲即可，不用重新抽卡 |
| 画面里有大量准确中文、价格、日期、版本号 | 是 | 文本由浏览器排版，不经过图像模型 |
| 写实人物、实拍质感、真实物理布料毛发 | 否 | 用实拍或视频模型 |
| 只要一段视频模型提示词 | 否 | 用 `h3-seedance-prompt-library` |
| 已有素材要拆成课件与口播片 | 否 | 用 `video-to-deck-reel` |
| 纯动效创意片、没有信息型内容 | 看情况 | 用 `motion-showreel`；本技能偏风格化的信息片 |
| 已有素材的剪辑、转码、加字幕 | 否 | 用剪辑工具或 `ffmpeg` 技能 |

先把三种“生成视频”分开，避免选错工具：

| 路线 | 画面怎么来 | 强项 | 代价 |
|---|---|---|---|
| 扩散视频模型 | 模型采样 | 写实质感、真实人物 | 文字易错、不可精确重渲、每次结果不同 |
| 代码生成（本技能） | 浏览器 / WebGL / Blender 计算 | 文字数字准确、可精确重渲、风格可复用 | 做不了写实人物与真实物理 |
| 实拍剪辑 | 已有素材 | 真实 | 依赖拍摄 |

Code-to-video 的真正价值不是“替代视频模型”，而是把**信息型画面**变成可版本管理的源码：改一个数字，重渲一次，其他帧在相同渲染环境下保持逐帧一致；换机器、字体、GPU 或编码器时用 PSNR 容差验收，不承诺跨环境逐位相同。

## 四条硬约束

1. **每帧是时间 t 的纯函数。** 页面暴露 `window.renderAt(t)`；随机数必须带种子，物理量闭式求解或预计算；禁止 `Date.now()`、实时 `requestAnimationFrame` 状态和会累积的 CSS transition。同一环境内逐帧一致；跨环境用 PSNR 容差。
2. **先定签名特征，再写故事。** 风格不是滤镜，是一组可检验的技法。写“overshoot 用 cubic-bezier(0.34,1.56,0.64,1)，错峰 2–4 帧”，不写“要有弹性”。
3. **画面与声音读同一张 cue sheet。** 每个视觉落点有秒数，音效按同一秒数对齐；先有节奏表，再分别做画面和声音。
4. **机器闸门管能不能看，独立评审管好不好看。** 两道都要过；前者退出码为 0 才算过，后者要给出分数和可执行的修改项。

## 15 种风格怎么选

完整签名特征、适用题材与常见翻车点见 `references/style-bank.md`。先按内容选，不按好看选：

| 风格 | 一句话签名 | 最适合 | 别用来做 |
|---|---|---|---|
| flat-vector | 纯色几何、弹性入场、色块转场 | SaaS 解释、企业年报 | 需要高级冷感的奢侈品 |
| line-art | 等宽细线一笔画、线转面 | 金融、建筑、logo 演绎 | 信息密度极高的科普 |
| isometric | 30° 等轴、微缩城市生长、平行滑轨 | 科技架构、App 功能 | 情绪化叙事 |
| 3d-render | PBR 材质、浅景深、克隆阵列 | 产品 hero、品牌 ident | 10 秒内讲多个信息点 |
| cel-boil | 线条逐帧微抖、一拍二、smear | 手作感、独立动画 | 要求绝对精致的 corporate 片 |
| collage | 照片剪影白描边、半调网点、定格 | 音乐、潮流、亚文化 | 严肃财报 |
| liquid | 波浪遮罩、metaball、拉丝回弹 | 转场包装、食品饮料 | 需要硬朗几何的品牌 |
| morph | 轮廓连续变形、中介形桥接 | 图形叙事、发布会 | 多主体同时运动 |
| bauhaus | 三原色、严格网格、节拍驱动 | 动态海报、音乐节 | 需要温度与手作感 |
| synthwave | 霓虹网格、日落、VHS 色偏 | 复古科技、音乐 | B2B 严肃产品 |
| aurora-glass | 大色斑模糊、磨砂玻璃、慢呼吸 | AI 产品、iOS 风发布 | 快节奏卡点 |
| hanazi | 多层描边花字、弹性 pop | 综艺、vlog、二创 | 正式企业片 |
| paperclip | 照片贴纸、大画布运镜、精确图表 | 硬核科普、财经 | 情绪化品牌故事 |
| pixel | 有限色板、最近邻、阶梯时序 | 游戏、8-bit 怀旧 | 高清产品细节 |
| hud | 青橙线框、锁定框、雷达扫描 | 科幻、军事、AI 演示 | 温和的生活方式内容 |

两种风格可以混，但要一主一辅，并写清哪一段切换；不要每 2 秒换一种。

## 四段式提示词契约

提示词不是一句描述，是一份可验收的制作说明。四段缺一不可：

```text
# Style
<中文名 English name>

# Output (fixed)
- <宽>×<高>, <fps> fps, exactly <N> s, H.264 MP4, stereo AAC 48 kHz,
  -14 LUFS integrated, true peak ≤ -1 dBTP.

# Suggested technical route
<Canvas / SVG / WebGL / Three.js / Blender；以及关键实现手段>

# Creative seed
<一句片名 + 0–N 秒的钩子、升级、高潮、结尾画面 + 3–6 个色值 + 字体气质 + 声音>

# Signature features and key techniques (the result is judged against these)
视觉特征 <逗号分隔>
关键技法 <每条一行，带数字：曲线、帧数、像素、图层顺序>
```

三段最容易被写坏：

- **Creative seed 没有节拍。** 只写“科技感城市”，模型会做成平铺直叙的素材拼贴。写到秒：0–2 秒地面铺开，2–5 秒楼体生长，5–8 秒车流，8–10 秒拉远落版。
- **Signature features 不可检验。** “高级感”“有呼吸”无法验收。换成“白描边 8–12 px”“顶面延迟 2–3 帧盖上”“线宽恒定 2–4 px”。
- **Output 留了活口。** 时长、帧率、响度必须写死；否则最后对不上轴，返工的是整条链路。

完整骨架、两份可直接改的示例（等轴城市、贴纸科普）与改写规则见 `references/prompt-contract.md`。

## 七步流水线

```bash
# 0. 环境：node 18+、Chrome、ffmpeg/ffprobe、python 3.11+
node -v && ffmpeg -version | head -1 && python -V
export NODE_PATH="$(npm root -g)"   # 全局 playwright 需要这一行

# 1. 生成项目骨架（先骨架，再改文案）
python scripts/new_film.py ./my-film --style isometric --title "SMART CITY OS"
cd my-film

# 2. 改 prompt.md 与 brief.md（骨架已经写好四段，替换成你的故事）

# 3. 先看静帧，再谈运动（10 秒片用 0.5,2,4.5,7,9；其他时长按比例取 5 个点）
node render.mjs . --stills 0.5,2

# 4. 做运动与声音；audio.py 给出可替换的底轨
python audio.py

# 5. 全片渲染
node render.mjs . --audio out/audio.wav

# 6. 机器闸门（check_film.py 已随骨架复制进项目）
python check_film.py out/video.mp4 --expect-duration 10

# 7. 独立评审 → 按意见改 → 重渲 → 再评
```

第 3 步不能跳。静帧里字挤了、色脏了、主体偏了，到运动阶段只会更难改。每一张静帧都应当能单独当海报看。

本机实测：默认 10 秒链路 300 帧，`-14.3 LUFS / -1.1 dBFS / 10.000 s`，闸门 PASS。2 秒短片的底轨会因真峰值上限达不到 -14 LUFS；`audio.py` 会打印实测值与 WARN，闸门如实失败，不会假成功。

渲染器与音频模板都在 `templates/film/`，`new_film.py` 会把它们复制进项目。技术细节、Windows 路径、音频同步与并行渲染见 `references/pipeline.md`。

## 验收闸门

`scripts/check_film.py` 检查的是机器能判定的部分：

| 项 | 通过标准 | 检查方式 |
|---|---|---|
| 时长 | 与目标差不超过 1 帧 | ffprobe |
| 分辨率 / 帧率 | 与 Output 一致 | ffprobe |
| 音频 | 存在、48 kHz、双声道 | ffprobe |
| 响度 | -14 LUFS ±1 | ffmpeg ebur128 |
| 真峰值 | ≤ -1 dBTP（允许 0.1 容差） | ebur128 peak |
| 黑帧 | 默认任何黑场均失败；首尾留黑用 `--allow-black-head/--allow-black-tail` | blackdetect |
| 静止 | 结尾定格之前无 ≥1 秒逐帧重复 | framemd5 连续同哈希 |
| 文案正确性 / 字体回退 | 不检查 | 必须逐张看静帧，并回读最长的标题与数字 |

`check_film.py` 不判断文案对错、字体是否回退、素材是否可商用；这三项只能人工看。逐帧重复闸门只认字节完全相同的帧；叠了噪点的静止画面会绕过它，静止与否仍要自己看帧。

画面“好不好”不归它管。独立评审用 `references/review-rubric.md` 里的评审词，按七个维度各打 1–10 分：风格保真、概念记忆点、运动质感、设计与排版、质感与完成度、声音与同步、技术合规。两轮之后平均分 ≥8.0 且没有单项 <7 才算过；9 分是获奖短片线。两轮后仍 <8.0：交付并标注未达标，或改方案，不开启第三轮。

评审必须换一个会话或另一个模型，不能由制作者自评。把评审意见贴回制作会话时，要求逐条说明“改了/没改/为什么”。

## 平台适配

依赖不多，但缺一个就会停在半路：

| 依赖 | 用途 | 缺失时 |
|---|---|---|
| Node 18+ | 渲染器与模板 | 报错并退出 |
| Playwright | 驱动无头浏览器 | `npm i -g playwright`，再设 `NODE_PATH` |
| Chrome | 实际绘帧 | 设 `MG_CHROME` 指向可执行文件 |
| ffmpeg / ffprobe | 合成与验收 | `check_film.py` 直接判失败 |
| Python 3.11+ | 脚手架、检查器、音频 | 只影响脚本阶段 |
| numpy | `audio.py` 合成底轨 | 可换成自带音乐，跳过该脚本 |

- **任何能写代码并执行命令的 agent 都能跑。** 关键不是模型名字，而是它能否读文件、跑 node/python/ffmpeg、看静帧。
- **MiniMax M4 的 code-to-video 目前是内测爆料，未官方发布。** 社区报告说它能在一次会话里写代码、渲染并配乐；这些数字与结论未经官方确认，按“未核实”处理。给它本技能的 prompt 与 `templates/film/` 即可，不要依赖它独有的接口。
- **Claude Code / Codex / Cindy** 走同一条链路：先 prompt，再源码，再渲染，再评审。
- **本机已验证**：node 22、playwright（全局）、Chrome、ffmpeg 8.1、ffprobe、python 3.13。Chrome 不在默认路径时设 `MG_CHROME`；全局 playwright 用 `NODE_PATH` 指向 `npm root -g`。
- **Windows**：所有脚本以 UTF-8 写文件；控制台是 GBK 时设 `PYTHONIOENCODING=utf-8` 与 `PYTHONUTF8=1`。bash 用 `export NODE_PATH="$(npm root -g)"`，PowerShell 用 `$env:NODE_PATH = (npm root -g)`。

## 常见翻车与处理

| 现象 | 根因 | 处理 |
|---|---|---|
| 成片每次不一样 | 用了实时时钟或未播种随机 | 所有随机走种子；物理闭式或预计算 |
| 中文字变成方框 | 字体未加载或字体文件缺失 | 等 `document.fonts.ready`；只用系统已有字体或自带字体 |
| 数字和口播对不上 | 画面文案手写、没有单一数据源 | 数字放一个 JSON，画面与配音都读它 |
| 音效总是差半拍 | 用“开始时间”而不是“命中时间”对齐 | 以视觉落点为锚，音效的同步点对准落点 |

色带、细线闪烁、内存与并发、素材合规等完整诊断见 `references/troubleshooting.md`。

## 交付

- `out/video.mp4`：成片。
- `index.html` + `render.mjs` + `audio.py`：可重建的源码。
- `prompt.md`：这一版用的提示词，四段齐全。
- `CREDITS.md`：每个外部素材逐条记录许可证名称、版本、来源链接、作者与署名要求；代码许可与素材许可分列，不把“可商用免费”当成许可证名。
- `report.md`：概念两句话、带时间码的节拍表、每条签名特征如何实现、技术路线、检查数字、三个自认的弱点。
- `check_film.json`：机器闸门的原始结果。

打包或交付前删掉字节码，验证时用 `python -B`，否则 `.pyc` 会被带进包：

```bash
find . -name "__pycache__" -type d -exec rm -rf {} +
```

## 来源与边界

- 方法与 15 种风格的签名技法整理自 `Vincentwei1021/mg-styles-15`（MIT）。方法层独立工程化；评审词改编自上游 `rubric.md`（MIT）并做了通用化，不复制源码。
- 示例视频 `BV1qhkkzgEzR` 展示的两支片，分别对应 `19-paperclip` 与 `03-isometric` 两种风格；原片无旁白，信息来自画面与仓库原文。
- 不保证任何视频模型的能力或额度；不把内测爆料写成已发布事实。
- 不做实拍、不做写实人物、不做整门课程；单支 5–60 秒为主，最长按渲染预算决定。
