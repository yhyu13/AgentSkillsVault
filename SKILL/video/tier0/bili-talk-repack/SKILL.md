---
name: bili-talk-repack
description: 把一支 B 站讲解视频做成中文课件、可播放口播网页和 MP4。用户给 b23.tv、bilibili.com 或 BV 链接，并要求下载、总结、做 PPT、做口播或导出视频时使用。原片可以是英文。不用于：只要视频文件；只要逐字稿；YouTube、抖音或其他站点；已经有成片只做剪辑。
version: "2026.11.14"
license: MIT
metadata:
  category: video
  outputs: pptx, html, mp4, transcript
---

# B 站讲解重制

一支讲解视频变成三件东西：16 页以内的中文课件、可拖动播放的口播网页、1920×1080 的 MP4。

事实只来自原片逐字稿。口播是压缩重讲，不是逐句翻译，也不是另写一篇。讲者的估计、自述和转述，交付里要标明口径。

## 先报三件事

| 项 | 怎么定 |
|---|---|
| 原片 | BV 号、标题、时长、语言 |
| 口播 | 中文字数 ÷ 5.0 字/秒。edge-tts 云扬实测 5.04 字/秒 |
| 成片 | 口播 + 1.4 秒开场 + 每段间 0.55 秒 + 2.6 秒收尾 |

时长和预估差过 20%，先改稿，不加速语音。字段和分区见 `references/timing.md`、`references/layout.md`。

## 取源与转写

1. 用 `scripts/fetch_bili.py`，参数是 URL 和 `-o source/`。它走公开接口，不需要登录。返回没有 DASH 流，就是登录墙，停下来说明。
2. 音频切成不超过 115 秒的 mp3。
3. 英文原片用 faster-whisper，不要用中文 Paraformer。中文模型会把英文听成拼音，看起来像有稿，其实不能用。
4. 本机 `av` 与 faster-whisper 版本可能不兼容，`decode_audio` 会因 `metadata_errors` 崩溃。用 ffmpeg 解成 16 kHz float32 数组再送识别。脚本是 `scripts/transcribe_chunks.py`。
5. large-v3 在这台机器上并行会把进程直接杀掉且无报错。默认 small.en，一次一段。large-v3 只在内存足够时逐段用。
6. 每段时间戳加上 `段号 × 115`，拼成 `transcript_clean.txt`。专名对照上下文校正，并在口径表里记下 ASR 原写法。
7. 英文识别结果先看语言概率。低于 0.8，或连续句子不像英文，就停止使用该稿。中文口播只能改写一份可读的英文逐字稿。
8. 长视频按段写独立文本。已存在且超过 20 字节的段可以跳过，这样中断后不用重跑模型。最终按文件名排序拼接，不靠内存里的列表恢复。
9. 人名、产品名和播放量保留首次可信写法。后面的同名异写回改成这个写法，并在口径表标注 ASR 原词。
10. 每 115 秒一段只服务内存和恢复，不代表内容章节。口播章节按论点切：起点、第一杠杆、证据、方法、第二杠杆、行动。一段口播可以覆盖多段转写，但不能跨过没有依据的推论。
11. 转写文本先去掉明显重复，再数汉字。口播不是逐句翻译，所以英文词数不能换算成中文时长。只有合成后的音频时长能进入时间轴。
12. 遇到产品推销时保留它在论证中的位置，但不把功能介绍扩写成广告。讲者自己说“销售pitch”时，口播就标明这是原片中的产品介绍。
13. 原片超过 20 分钟时，口播仍控制在 3 到 5 分钟。目标是让观众记住两个动作：重做已验证题目，手动把作品送到已有受众面前。其余细节留在课件备注和逐字稿，不塞进每一句旁白。

## 口播

10 到 14 段，每段 70 到 120 个汉字。写入口播稿文档，附章节、分镜和事实口径。

语音用 `scripts/tts_edge.py`，参数是项目目录，默认 `zh-CN-YunyangNeural`。MiniMax 接口不在当前工具里时不要空等。合成后用真实时长排时间轴。

先用 `scripts/check_timeline.py` 校验 `assets/sample-timeline.json`。`scripts/build_audio.py` 读取 `seconds` 字段，铺一条 numpy 和弦，人声在场时把铺底压到 0.55。节奏固定：开场 1.4 秒，间隔 0.55 秒，收尾 2.6 秒。

## 画面

`index.html`、`motion.js`、`timeline.js` 放在 `reel/`。

- `renderAt(t)` 幂等。不用 `Math.random`、`Date.now`、requestAnimationFrame 或 CSS 动画决定画面。
- 舞台 1920×1080，绝对定位。外层只做整体缩放，用绝对定位加 `translate(-50%,-50%)`。
- 字体只用微软雅黑、宋体、Georgia。
- 第一段从 0 秒开始，最后一段延伸到全片结束。段与段交接不要留空帧。
- 隐藏元素上不能调用 `getTotalLength()`。需要路径长度时，改用宽度、位移这些不依赖测量的写法。
- 文字用 `white-space: pre-wrap`。删除线放在字的下方，不能穿过字形。
- 每一段要有一个看得见的变化：数字增长、路径收束、卡片拆开、标题改写。不要一句配一张静止标题。

播放条只在预览时出现。截图前给 body 加 `capture`，把它隐藏。

## 截图与出片

本机 Python 版 Playwright 的驱动可能是空的。先设 `NODE_PATH` 为 `npm root -g`，脚本再从已安装的 `ms-playwright\chromium-*` 选择浏览器。`scripts/shot.mjs` 和 `scripts/render_video.mjs` 走全局 Playwright，浏览器用 `%LOCALAPPDATA%\ms-playwright` 里已安装的 Chromium。import 用 `createRequire`，Windows 不接受 ESM 直接加载盘符路径。

先抽每段中间一帧看字有没有溢出、线有没有切字、对比够不够。再跑整片。7728 帧量级中途可能无报错停止。恢复步骤见 `references/render-recovery.md`。

合成：

```powershell
ffmpeg -y -framerate 30 -i reel/frames/f_%05d.png -i reel/audio/final.wav -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest reel/out/final.mp4
```

成片核对时长、分辨率、帧率、音轨，以及开场、中段、结尾三个画面。确认后删除 `reel/frames`，单帧 PNG 约 7 GB。

## 课件

PptxGenJS，16 页以内，和成片同一套纸色、墨色、朱红。`pptx.layout` 用自定义 13.333×7.5。颜色不带 `#`。文本需要对齐时 `margin: 0`。每页备注写原片时间和口径。

混音和页数规则见 `references/audio-deck.md`。生成后用 `scripts/render_pptx.py` 把每页画成 PNG。重点看卡片里的字是否换行溢出、大数字是否压到正文。

`$env:NODE_PATH = (npm root -g)` 后再 `require('pptxgenjs')`。

## 交付

```text
<slug>/
  source/source.mp4  source.m4a  source.meta.json
  source/transcript/transcript_clean.txt
  reel/index.html  motion.js  timeline.js
  reel/audio/final.wav  reel/out/final.mp4
  ppt/<name>.pptx  ppt/qa/slide-*.png
  01-口播稿与分镜.md
```

告诉用户三个路径、成片时长和分辨率、口播实测字速，以及口径表里哪些数字是讲者自述。网页双击可播，但依赖旁边的 `timeline.js` 和音频，不是单文件。

## 交付前检查

按这个顺序停下来，不要跳到下一个产物：

1. `source.meta.json` 有 BV、时长和字节数；音视频都能被 ffmpeg 读到。
2. `transcript_clean.txt` 的时间戳跨过全部音频，专名经过人工校正。
3. 口播字速在 4.7 到 6.0 字/秒。超过上限的句子改短后重合成。
4. `scripts/check_timeline.py` 对成片 `timeline.json` 返回 0。
5. 每段中间静帧没有文字溢出、压线或单位混用。
6. MP4 为 1920×1080、30 fps，时长与时间轴差不超过一帧，音轨存在。
7. PPT 页数不超过 16，备注标明讲者自述。播放量、收入和关注数都不写成独立统计。

公开接口没有目标清晰度时，交付里写明实际清晰度，不反复请求同一接口。

## 这次验证过的失败

| 现象 | 原因 | 处理 |
|---|---|---|
| 转写像拼音 | 中文 Paraformer 听英文 | 换 faster-whisper |
| 进程退出码 -1，无 traceback | large-v3 并行内存不足 | small.en，一次一段 |
| `metadata_errors` TypeError | av 与 faster-whisper 版本不匹配 | ffmpeg 解数组 |
| Playwright 找不到 cli.js | Python 包的 driver 是空的 | 全局 npm Playwright |
| 截图永远等不到 `__ready` | 隐藏 SVG 上取路径长度抛错 | 不依赖测量 |
| 删除线穿过文字 | 线的 y 落在字号中间 | 移到字框下沿 |
