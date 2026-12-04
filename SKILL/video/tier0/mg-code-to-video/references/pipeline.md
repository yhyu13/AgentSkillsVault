# 渲染流水线：从网页到 MP4

核心只有一句：**页面能在任意时刻画出那一帧，渲染器只负责按时间取样、截图、编码。**

## 页面契约

`templates/film/index.html` 已经满足下面四条；自己重写页面时也要满足。

```js
// 1) 声明规格，渲染器先读它
window.DEMO = { width: 1920, height: 1080, fps: 30, duration: 10 };

// 2) 只画 t 这一帧；没有内部计时器，没有累积状态
window.renderAt = async (t) => {
  const f = Math.round(t * window.DEMO.fps);
  draw(f);
};

// 3) 字体与图片都就绪后再放行
await document.fonts.ready;
window.__ready = true;
```

禁止项：

- `requestAnimationFrame` 驱动的动画状态。渲染器会按帧调用，rAF 的时间与取样时间不一致。
- `Date.now()`、`performance.now()` 参与画面。
- 未播种的 `Math.random()`。需要随机时用固定种子，或预生成数组。
- 依赖上一次调用的变量。每次 `renderAt(t)` 都要能从零算出同一帧。

## 渲染器

`templates/film/render.mjs` 是一个最小实现：

1. 起一个本地静态服务器，根目录是项目目录。
2. 用 Playwright 打开 `index.html`，等 `window.__ready === true`。
3. 按 `fps` 逐帧调用 `renderAt(f / fps)`，截图到 `.frames/`。
4. 有音频就一起交给 ffmpeg，输出 H.264 + AAC。

```bash
# 静帧：先看构图
node render.mjs . --stills 0.5,2,4.5,7,9

# 全片
node render.mjs . --audio out/audio.wav

# 快速低分辨率预览（布局不变，只降采样）
node render.mjs . --scale 0.5 --noaudio

# 指定 Chrome 与输出
MG_CHROME="C:/Program Files/Google/Chrome/Application/chrome.exe" \
  node render.mjs . --out out/video.mp4
```

Playwright 是全局安装时，先让 node 找得到它：

```bash
export NODE_PATH="$(npm root -g)"
node render.mjs .
```

## 音频

`templates/film/audio.py` 用 numpy 合成一条可替换的底轨：一个和弦铺底、一个节拍脉冲、按 `cues.json` 放的 click。它不追求好听，只保证三件事：

- 采样率 48 kHz、双声道、时长与画面严格一致；
- 每个音效的**同步点**落在视觉落点上；
- 输出峰值留 1 dB 余量，方便后期统一响度。

替换成真实音乐时，仍然按 cue sheet 对齐：

```json
{
  "duration": 10,
  "cues": [
    { "t": 0.0,  "kind": "hit",   "note": "标题入画" },
    { "t": 2.0,  "kind": "click", "note": "第一块地面落位" },
    { "t": 5.0,  "kind": "whoosh","note": "镜头开始拉远" },
    { "t": 8.0,  "kind": "hit",   "note": "落版" }
  ]
}
```

“同步点”不是“开始播放的时间”。whoosh 的同步点是掠过峰值，riser 的同步点是结束的那一下，impact 的同步点是瞬态。把视觉落点直接传给音效，不要自己减偏移。

## 性能预算

| 画面 | 每帧成本（本机，1080p） | 300 帧大约 |
|---|---|---|
| 纯 Canvas 2D 矢量 | 0.03–0.08 秒 | 10–25 秒 |
| Canvas + 大面积模糊/阴影 | 0.08–0.15 秒 | 25–45 秒 |
| Three.js 简单场景 | 0.05–0.12 秒 | 15–36 秒 |
| Three.js + 后处理 | 0.12–0.25 秒 | 36–75 秒 |
| Blender Cycles | 每帧数秒到数分钟 | 按采样数另算 |

这些数字来自单次实测，换机器、换场景都要重测。先用 `--scale 0.5` 跑通全片，再全分辨率出片。Canvas 2D 已在本机验证；Three.js 依赖真实 GPU，`render.mjs` 在 Windows 默认带 `--use-angle=d3d11`，可用 `MG_GPU_ARGS` 覆盖。先渲一张静帧确认没有回退到软件渲染，再排全片预算。

## 确定性检查

同一份源码渲染两次，抽 5 帧做像素比较：

```bash
node render.mjs . --out out/a.mp4
node render.mjs . --out out/b.mp4
ffmpeg -hide_banner -i out/a.mp4 -i out/b.mp4 -filter_complex \
  "[0:v][1:v]psnr" -f null - 2>&1 | grep PSNR
```

PSNR 是 `inf` 才算完全确定。出现 40–50 dB 通常是无头 GPU 的浮点差异；低于 35 dB 说明有未播种的随机或实时状态。此时不要发片，先修页面。`-v error` 会把 PSNR 一并压掉，别加。

## Windows 注意事项

- 控制台 GBK：跑 Python 前设 `PYTHONIOENCODING=utf-8`、`PYTHONUTF8=1`；读写文件一律显式 `encoding="utf-8"`。
- Chrome 默认路径可能是 `%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe`，不一定在 `Program Files`。找不到时设 `MG_CHROME`。
- 路径有中文时，Playwright 的 `file://` 容易出问题；渲染器走本地 HTTP 服务器，不走 `file://`。
- 长路径：项目放在浅目录，避免 260 字符限制。

## 输出规格

| 项 | 值 |
|---|---|
| 容器 / 编码 | MP4 / H.264 High |
| 像素格式 | yuv420p，BT.709 |
| 帧率 | 与 `window.DEMO.fps` 一致 |
| 音频 | AAC 48 kHz，双声道 |
| 响度 | -14 LUFS integrated（±1） |
| 真峰值 | ≤ -1 dBTP |
| 文件 | `out/video.mp4` |

`scripts/check_film.py` 会把这些逐项验一遍，并输出 JSON，方便贴进交付报告。
