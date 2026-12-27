# 一次真实交付的实测记录

这一页是证据，不是教程。数字来自 2026-11-17 的一条真实交付，换片子要重测。

## 源

| 项 | 值 |
|---|---|
| 视频 | `BV1VNes61EvX`《AI复杂运镜怎么做？Codex × Blender，从白模预演到生成的实战拆解》 |
| UP 主 | T7丨第七变量 |
| 时长 | 522 秒（8:42） |
| 公开接口给的流 | video id 32 / audio 30280，852×480，22.0 MB mp4 |
| 简介里的自述限制 | 换弹与门内开火未实现；4K 是增强与后期，不是原生生成 |

## 转写

| 项 | 值 |
|---|---|
| 模型 | faster-whisper `large-v3`，int8，CPU，一次一段 |
| 分段 | 115 秒 × 5，最后一段 62 秒 |
| 语言门 | 不指定语言，由模型判定；结果 zh，`p=1.000`（概率只在运行日志里，`chunk_NN.txt` 不落盘，属一次性观测） |
| 产出 | 206 行；2566 个汉字，去空白共 2887 字符（早先记的 2897 没有说明口径，按汉字口径更正） |
| 耗时 | 单段约 2–3 分钟（32 核机器，单进程） |

`small` 试跑过一次：把 Seedance 听成 Cdance、GPT-6 Astra 听成 GBT6 extra，混进繁体字。
所以默认 `large-v3`，`small` 只能用来判断“这段有没有人声”。

### FunASR 备选路径（2026-11-17 实测）

同一支片子用 `--engine funasr`（paraformer-zh + fsmn-vad + ct-punc，CPU）重跑：

| 项 | large-v3 | funasr |
|---|---|---|
| 耗时 | 约 25 分钟 | 3 分 18 秒（RTF 0.056） |
| 行数 / 汉字 | 206 / 2566 | 232 / 3135 字符（带标点） |
| 首句 | `这段一镜到底的视频是使用 Seedance 2.5 720p 一次性生成的` | `这段移镜到底的视频是使用 c dance 二点五七二零 p 一次性生成的` |

funasr 快 7 倍、自带标点，但专名和数字会塌（`白魔`、`移镜`、`c dance`）。
结论写进 SKILL.md：funasr 出草稿，large-v3 出交付。英文音频会被 funasr 写成中文，
脚本按 CJK 占比 < 50% 拒绝，已用一段英文 TTS 验证（exit 1）。

## 口播与成片

| 项 | 值 |
|---|---|
| 稿 | 12 段，929 个汉字 |
| 语音 | `zh-CN-YunyangNeural`，rate `+0%` |
| 实测 | 213.01 秒，4.36 字/秒 |
| 估算 | 929 ÷ 5.0 = 186 秒，偏差 +15%（在 20% 阈值内） |
| 时间轴 | 1.4 + 213.01 + 0.55×11 + 2.6 = 223.06 秒 |
| 成片 | 1920×1080 / 30 fps / 6692 帧 / 19.7 MB / h264 crf 18 + aac 192k |

渲染速度：6692 帧约 6 分钟，单帧约 0.05 秒（这张画布只有矢量图形，没有全屏位图）。
带全屏纹理层的页面会慢一个数量级，估算成本时按 0.14 秒/帧留余量。

## 闸门的实际输出

```text
$ python scripts/check_narration.py --selftest
good      -> PASS
bad num   -> ['s01 数字 99 不在逐字稿：…']
bad absol -> ['s01 绝对化判断没有口径：…']
bad dec   -> ['s01 数字 21000 不在逐字稿：…']
bad time  -> ['时间轴与稿不一致：s01 vs s01']
parse     -> PASS
bad trans -> ['逐字稿只有 0 行带时间码（至少 3 行）：…']
SELFTEST PASS

$ python scripts/check_frames.py reel/frames --expected 6692 --width 1920 --height 1080
frames=6692 sampled=[0, 1115, 2230, 3346, 4461, 5576, 6691]
stddev=[12.9, 20.01, 20.21, 25.8, 24.99, 14.76, 23.44]
consecutive diff=[4.91, 3.51, 6.81, 6.49, 7.18, 6.61]
changed% (stride=60 frames) median=1.653 min=0.012 max=11.472 still=1/25
PASS

$ python scripts/check_deck.py ppt/deck.pptx
PASS slides=14 size=13.33x7.50 in

$ python scripts/pipeline.py . --stage video
video OK 223.06s 1920x1080 30/1 19.7 MB

$ python scripts/pipeline.py . --stage verify
source  BV1VNes61EvX  AI复杂运镜怎么做？…  522s  852x480
reel    223.06s  12 段  30 fps  6692 帧
narration 929 字  4.36 字/秒
verify PASS
```

这条片子的**成片与时间轴**是今天仍然可复算的证据；它的**课件**是在 2026.11.17 的口径下通过的。
2026.11.18 收紧数字闸门（组合形状/表格/备注/母版/图片 alt、cite 自证、万/千/亿折算）之后，
那份 pptx 里有几页会被判“数字无出处”（`2 项`、`2 处`、`1 步`、`4K`）。本页不声称它今天还能过闸门，
只把成片、帧数与时间轴当作实测记录；能过今天全部闸门的样例是下面的 57 秒案例与 `examples/demo`。

`still=1/25` 的那一对落在参考图卡片已经全部出现、平面图被压暗到 0.16 的段落里：
两秒内只有扫描线经过。它低于 0.02% 的“静止”线，但只占 1/25，在允许范围内。

## 这次踩到的坑

1. 同一条转写命令被启动了两次（后台写法重复），两个进程同时写 `chunk_02.txt`，
   内存翻倍、日志混在一起。`transcribe_all.py` 用 `.tmp` + 原子替换保证文件不半写，
   但“先查进程”仍要人做。
2. `transcribe_all.py` 一开始用 `ffmpeg -f null -` 的输出解析时长，这个输出在某些构建里
   是 `time=N/A`，直接崩。改成读容器头的 `Duration:`。
3. 课件预览一开始是第二套 HTML 版式，第一次跑就整页全黑（颜色常量没有 `#`），
   修好之后又与 pptx 版式不一致。最后改成从 pptx 真实几何生成，两个问题一起消失。
4. `ffprobe -show_entries format=duration,size` 在部分构建里不返回 `size`，
   成片大小改用 `os.path.getsize`。
5. 第一版成片几乎不动：两秒内只有 0.44% 的像素在变，肉眼像配了音的信息图。
   检查器先报 FROZEN（当时用的是 0.5 秒间隔的均值差，方向对、指标错）。补了三层运动
   ——±1.8% 的极慢推镜、视锥 ±10° 漂移、7 秒一次的扫描线——到 1.65%。
   同时把指标从“均值差”换成“变化像素占比”，因为平面图上一个小点移动，均值只有 0.03，
   占比却有 2%。

## 第二个案例：57 秒推介片（2026-11-18）

同一套脚本，换一种源：一分钟的产品推介片，逐字稿只有 370 个汉字，没有任何数字。

| 项 | 值 |
|---|---|
| 视频 | `BV1hCs66aEnQ`《…LearnHarness，一个装在电脑上的 AI 私教》 |
| 时长 / 分辨率 | 57 秒 / 1920×1080（公开接口给 852×480 的流） |
| 转写 | 47 行 / 370 汉字 / zh `p=0.995` / 一段，约 40 秒 |
| 口播 | 12 段 / 866 汉字 / 实测 198.57 秒（4.36 字/秒） |
| 成片 | 6259 帧 / 208.62 秒 / 27.1 MB / 1920×1080 / 30 fps |
| 课件 | 12 页，其中 5 页出处是仓库行号而不是原片时间 |
| 取证 | 13 条 facts：1 条 json、10 条 lines、2 条 video |

这条片子暴露的问题不是转写或渲染，而是**原片说不出数字**：标题里的“9.8k stars”不在逐字稿里，
装法、协议、平台也都不在。没有 `evidence` 阶段时，能写的只有三句感想；有了取证层，
口播与课件里出现的阿拉伯数字每一个都能点回一行原文：口播里是 9982 与 AGPL-3.0 的 3.0，
课件正文里是 AGPL-3.0 的 3.0；3 与 4 只以中文数词出现在页面上，由数字白名单管的是口播与备注里的写法。

闸门的实际输出：

```text
$ python scripts/check_evidence.py evidence/facts.json source/source.meta.json       source/transcript/transcript_clean.txt
PASS facts=13 numbers=[3, 4, 9982]

$ python scripts/check_evidence.py --selftest
good            -> PASS
bad line        -> ["ok-lines 锚点里没有 'AGPL-3.0'：引用对不上", …]
bad count       -> ['ok-count 的 count_of 里 Linux 没出现在锚点，数不出 3']
bad video time  -> ['ok-video 的 00:20-00:24 附近没有 摸清：时间码指错了地方']
empty facts     -> ['facts 为空：没有证据就不该有外部数字']
SELFTEST PASS

$ python scripts/check_narration.py reel/narration.json       source/transcript/transcript_clean.txt --evidence evidence/facts.json
OK segments=12 chars=866 预计 173s（5.0 字/秒）

$ python scripts/check_deck.py ppt/deck.pptx --transcript … --duration 57       --evidence evidence/facts.json
PASS slides=12 size=13.33x7.50 in
```

踩到的坑：

1. 口播稿里的“第二步”“两处说法”被数字闸门拦下：`二` 归一成 2，而 2 不在逐字稿也不在证据里。
   这不是误报——章节序号也是会被观众看到的数字。改掉措辞，不是关掉闸门。
2. 课件 `steps` 版式的编号 `01`–`04` 同样是数字，被拦了。改成中文标签（摸底 / 排路线 / 逐步讲 / 练习），
   保留装饰性的 `01` 就得像 `build_deck.js` 那样把它标成 `item-index`。
3. 第一版字幕会有一行只剩“。”。字号自适应（38→28 px）并且在最后一行少于 4 字时降一档，
   比允许第 4 行稳定。
4. 带 `cite` 的页脚比 `source` 长，页脚宽度从 4.6 in 增到 7.4 in，右侧 caveat 相应缩窄，
   否则 `check_deck.py` 会报 fill=1.26 的溢出。
5. `check_deck.py` 的仓库出处检查一开始按「备注里有没有『仓库』」判断，结果五页讲原片、
   只在口径里提到“仓库文档”的页全被判成出处不完整。改成按备注的 `｜` 切段、只有以「仓库」
   开头的段才算引用。

## 未验证

- 英文原片的转写路径（本技能只带中文脚本）。
- 没用 PowerPoint 打开过 `deck.pptx`：这台机器上没有 PowerPoint / LibreOffice，
  预览是对真实几何的近似，字体替换与断行未验证。
- 没有把成片放给第三方看片；画面判断来自逐帧抽检。

## 覆盖到哪一步

- 完整走完 pipeline 的只有两条：522 秒的技术拆解与 57 秒的推介片。两条都是中文、都有清晰人声。
- 57 秒那条证明的是「短源 + 外部证据」这条路，没有证明「任何题材都能一次跑通」。
- `--engine funasr` 只在 Windows / CPU / torch 2.13 上跑过；GPU 与 macOS 未试。
- 课件只经 `deck_preview.py` 近似渲染核对，仍未用 PowerPoint 打开过。
