# 提示词契约：四段式写法

一份可执行的 code-to-video 提示词由四段组成。前三段决定“做成什么”，第四段决定“像不像这个风格”。任何一段缺数字，最后都会变成“再改改”。

## 骨架

```text
You are the director, motion designer, engineer and sound designer of ONE <N>-second
motion-design film. The goal is the canonical, instantly-recognisable form of this style,
at award-shortlist quality. A clean, template-looking result is a fail.

# Style
<中文风格名> <English style name>

# Output (fixed)
- <W>×<H>, <fps> fps, exactly <N> s (<frames> frames), H.264 MP4,
  stereo AAC 48 kHz, -14 LUFS integrated, true peak ≤ -1 dBTP.
  Final file: video.mp4.

# Suggested technical route
<Canvas 2D / SVG / WebGL / Three.js / Blender；关键实现手段>
(You may choose a better route if it clearly raises quality; say why.)

# Creative seed
「<一句片名>」<一句话世界观>
- 0–<a> s：<钩子，第一个画面>
- <a>–<b> s：<升级，主体开始变化>
- <b>–<c> s：<高潮，唯一记忆点>
- <c>–<N> s：<落版，结尾画面>
- 配色：<3–6 个具体色值>
- 字体：<气质 + 字重 + 中英处理>
- 声音：<音乐风格 + 3–5 个关键音效>

You are the director: you may change the concept, copy, story beats and brand names
if you find a stronger idea, but the result must remain the canonical form of this style
and must hit every signature feature below.

# Signature features and key techniques (the result is judged against these)
视觉特征 <逗号分隔，5–7 条>
关键技法 <每条一行，带数字：曲线、帧数、像素、图层顺序、颜色值>

# How to work
1. Treatment：写清钩子（前 0.5 秒）、升级、60%–75% 处的记忆点、结尾定格 0.8–1.2 秒。
2. Key frames：先出 6–10 张静帧并真的看；每张都要能当海报。
3. Motion：低分辨率预览，逐帧看最快的那几下；检查间距、缓动、弧线、跟随。
4. Sound：按同一张 cue sheet 做音乐与音效，视觉落点对齐音频起点。
5. Final：全分辨率渲染，检查时长、分辨率、帧率、响度、黑帧、字体、边缘裁切。

# Rules
- Deterministic: every frame is a pure function of t. Seeded randomness only.
  No real-time clocks. No state-triggered CSS transitions.
- Assets: CC0 / public domain / OFL / Apache / free-for-commercial-use only.
  Record every source and licence in CREDITS.md. Invent brand names.
- On-screen text must be correct and natural; proper CJK punctuation; no typos.
```

## 两份可直接改的示例

### 示例 A：等轴城市（isometric）

```text
# Style
等轴 2.5D Isometric

# Output (fixed)
- 1920×1080, 30 fps, exactly 10.000 s (300 frames), H.264 MP4,
  stereo AAC 48 kHz, -14 LUFS, true peak ≤ -1 dBTP.

# Suggested technical route
HTML + Three.js OrthographicCamera at true isometric angle (35.264° elevation,
45° azimuth), soft shadows + AO; or SVG with SSR matrix faces.

# Creative seed
「微缩智慧城」一座自己长出来的等轴小城。
- 0–2 s：地面方块从中心成波浪翻入，每块带极小回弹；
- 2–5 s：楼体生长，底面落位，立面 scaleY 从 0 拉起，顶面延迟 2–3 帧盖上；
- 5–8 s：车流循环、小火车、无人机送包裹、数据流光脉冲；
- 8–10 s：镜头拉远，整座岛浮在柔和虚空里，标题压在等轴平面上。
- 配色：薰衣草底 #C9B8F0、薄荷 #9FE3CF、蜜桃 #FFB59E、天蓝 #A8D8FF、白 #FFFFFF。
- 字体：几何无衬线，字重 600，中英混排。
- 声音：明亮的 FM pluck 旋律，每个落位一个 click，拉远时 airy whoosh。

# Signature features and key techniques
视觉特征 30° 等角投影, 无透视灭点, 微缩场景, 楼体生长, 平行滑轨运镜
关键技法 SSR：纵向缩放 86.6% → skew ±30° → rotate ∓30°，三面分别拼合
假 3D 的 Z 序等于画面 y 坐标；沿网格移动保持 2:1 像素斜率
楼体：底面先落位，立面 scaleY 0→1 带 overshoot，顶面延迟 2–3 帧
运镜只平移不旋转，前中后景视差 1:0.8:0.6
```

### 示例 B：贴纸科普（paperclip）

```text
# Style
粗描边贴纸人科普 MG（回形针风格）

# Output (fixed)
- 1920×1080, 30 fps, exactly 10.000 s (300 frames), H.264 MP4,
  stereo AAC 48 kHz, -14 LUFS, true peak ≤ -1 dBTP.

# Suggested technical route
HTML: one 6000×3000 canvas with a camera transform; SVG charts;
photo stickers with 10 px white outline.

# Creative seed
「一部手机里，藏着多少种元素？」
- 0–2 s：贴纸手机照片入画，白描边 + 软阴影；
- 2–5 s：拆机零件贴纸依次排开，引线标签逐条画出；
- 5–8 s：元素周期表网格点亮，柱状图生长，数字滚到 70+；
- 8–10 s：拉远到粗体标题卡，大数字 + 小注释。
- 配色：蓝灰底 #E9EEF2、石板 #3B4754、强调橙 #FF5A36。
- 字体：等线无衬线，字重统一，严格对齐。
- 声音：干净的 tech explainer 底，UI click，数字滚动 tick，运镜 whoosh。

# Signature features and key techniques
视觉特征 照片贴纸化（粗白描边）, 蓝灰/米白底, 扁平图标+精确图表,
         大画布运镜, 高信息密度节拍
关键技法 照片抠图 + 8–12 px 白描边统一质感
超宽画布 + 摄像机层长缓动平移/缩放，一镜串多个信息点
柱状图生长、数字滚动、路径描边生长
每句解说对应一个新视觉元素，禁止连续两秒无新信息
配色 2–3 色 + 等线字体，保持严肃感
```

## 改写规则

| 要改 | 怎么改 | 不能动 |
|---|---|---|
| 故事、品牌名、文案 | 直接换，保持节拍结构 | Signature features |
| 画幅 | 改 Output 的宽高；竖屏 1080×1920 要重排安全边距 | 帧率与时长口径 |
| 时长 | 改 Output 与 Creative seed 的秒数；节拍按比例伸缩 | 钩子 0.5 秒、结尾定格 0.8–1.2 秒 |
| 配色 | 换 3–6 个色值，保持明度层级 | 风格的色彩数量与对比关系 |
| 技术路线 | 可以换，但要在回复里说明为什么更好 | 确定性渲染 |

## 发出前自检

1. Output 里的数字是否都能被 ffprobe 验证？
2. Creative seed 是否每一段都有秒数，且有一个明确的记忆点？
3. Signature features 是否每条都能用眼睛或代码判定？
4. 是否写明了“允许改故事、不许丢签名特征”？
5. 是否把外部素材许可写进了 Rules？
6. 中文文案是否有人读过一遍，标点和专名是否正确？

六条里有一条答不上来，先改提示词，不要开始渲染。
