# Architecture and Evidence

## 1. 视频里的原始模式

来源视频 `BV1jcCXzvEaC`（UP 主 TimeTraveler_0，2026-12-14，97.8 秒，852×480，无官方字幕；faster-whisper large-v3 转写 + 画面 OCR 核对）。描述栏指向原推：`https://x.com/alexmichael/status/2131611703510978611/video/1`。

关键时间线（来自转写与画面 OCR）：

| 时间 | 发生的事 |
|---|---|
| 00:00–00:07 | 画面左侧提问/聊天文本（OCR）：“Is it even possible to have a live visualization of what Astra is doing? Can I see them draw?”；口播从 “Oh, no, what is this?” 开始，随后 Agent 回答正在搭一个 live wall page，每个 Astra helper 一张卡片，带最新图片和当前动作，自己刷新。 |
| 00:11–00:15 | xQc 第一反应：“Is this gonna leak something?”——对本地页面的隐私担忧。 |
| 00:29–00:42 | xQc 惊讶：“What the f— wait, he came up with this on the fly? Wait, how?” |
| 00:42–00:55 | “this is literally the future”“a hundred years into the future”。 |
| 00:55–01:10 | “he made a functional view of what Astra, a completely different model is working on… live updated it.” |
| 01:10–01:25 | “it's like I have a corporate warehouse, I have cubicles, and it's giving me a live view of my employees top down on what they're doing.” |
| 01:26–01:37 | “Dude, that's so many models.” |

画面证据（`localhost:8777` 的 Live wall 页面）：

- 顶部标题 `Live wall`，右侧时钟从 `23:42:37` 推进到 `23:43:59`。
- 顶部计数：`44 working right now`、`172 jobs finished`、`214 jobs started in all`（数秒内随状态变化）。
- 主体是多张卡片：每张卡片有 helper 名（如 `wild 04 savanna`、`centipedes/scripts`、`hauders/blossom`、`guards4/trains`）、一段当前活动文本（如 “The final pass adds a windscreen to the base truck…”、“The shared machine hasn't had a long enough gap to start my Blender run yet…”）、部分卡片带最新图片文件名（如 `...ine_check.png`）、以及 `0s` / `1m ago` 这样的心跳年龄。
- 页面通过 `localhost:8777` 打开，说明它是通过本机回环地址访问的（画面本身不能证明服务绑定地址）。

## 2. 从视频抽象出的最小架构

```
┌─────────────────────────────────────────────────────────────┐
│ Orchestrator (plans, dispatches, summarizes)                │
│   └─ periodically publishes digest / sees stale or blocked  │
└───────────────┬─────────────────────────────────────────────┘
                │ reads /api/state or wall_digest.py
                ▼
┌─────────────────────────────────────────────────────────────┐
│ Read-only Live Wall (localhost, self-refreshing HTML)       │
│   header counts · status lanes · tiles · errors bar         │
└───────────────▲─────────────────────────────────────────────┘
                │ polls state files every 2s
┌───────────────┴─────────────────────────────────────────────┐
│ State directory: agents/*.json + media/*                    │
│   atomic writes · schema validation · redaction · TTL       │
└───────────────▲─────────────────────────────────────────────┘
                │ wall_publish.py (heartbeat + screenshot)
   ┌────────────┴────────────┬─────────────────┐
   │ Helper A (UI)            │ Helper B (3D)   │ Helper C (QA)
   └──────────────────────────┴─────────────────┘
```

设计取舍：

1. **文件作为总线**：每个 helper 只写自己的 JSON 文件；同一 agent 的读改写用 per-agent 文件锁，图片发布/提交/清理用共享的 media.lock；看板只读扫描目录，坏文件不会拖垮整个服务。相比中心数据库或队列，部署成本为零，也符合视频里“编排 Agent 当场搭一个页面”的轻量感。
2. **只读监督面**：看板不提供任何写接口。视频里 xQc 只是“看”，并没有从页面控制 agent；把监督与控制分离，能避免一个 UI bug 直接破坏正在跑的任务。
3. **卡片契约大于像素复刻**：视频的价值不在某个具体 CSS，而在信息单元——谁、在干什么、最新画面、多久没更新、总共跑了多少任务。本技能把这几项固化成 JSON schema 与汇总计数。
4. **默认回环 + 脱敏**：对应视频里“会不会泄露”的第一反应。默认 `127.0.0.1`，所有文本发布与读取双重脱敏，图片路径与类型受限。
5. **心跳过期而非“永远 working”**：长时间没更新的 `working` 卡片会进入 Stale 列，防止编排者把失联 helper 当成仍在推进。

## 3. 与编排循环的集成

推荐的 helper 侧循环：

```powershell
# 任务开始
python scripts/wall_publish.py --state-dir wall-state --agent-id helper-a --name "Helper A" --status working --activity "Reading the spec" --add-started 1
# 每个阶段更新活动（同时刷新 updated_at）
python scripts/wall_publish.py --state-dir wall-state --agent-id helper-a --activity "Running tests" --image .\latest.png
# 阻塞时
python scripts/wall_publish.py --state-dir wall-state --agent-id helper-a --status blocked --activity "Waiting for a free GPU slot"
# 完成时
python scripts/wall_publish.py --state-dir wall-state --agent-id helper-a --status done --activity "Finished and verified" --add-finished 1
```

编排者侧：

```powershell
# 生成摘要并在出现 stale 时自动退出 2，交给上层决定重试或介入
python scripts/wall_digest.py --state-dir wall-state --stale-after 120 --fail-on stale
```

截图来源由调用方决定（浏览器自动化、系统截屏或产物渲染图均可），本技能只负责校验、去重和只读展示，不内置截屏器，也不声称能跨平台自动抓屏。

## 4. 安全模型

| 风险 | 处理 |
|---|---|
| 页面被局域网访问 | 默认只绑定回环地址；非回环需显式 `--allow-non-loopback` 并打印警告 |
| 活动文本携带密钥 | 发布与读取两次模式脱敏；记录 `redactions` 次数 |
| XSS | 所有 agent 数据通过 `textContent` 写入 DOM；页面不内嵌状态；CSP 为 `default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'`（单文件页面需要内联脚本/样式，无外部源） |
| 路径穿越读取任意文件 | `/media/<name>` 只接受单段文件名 + 白名单扩展名；解析后必须仍在 `media/` 内 |
| 伪造图片类型 | 检查扩展名、文件头魔数和大小上限 |
| 并发写导致半截 JSON | 临时文件 + `fsync` + `os.replace`；读取端跳过坏文件并展示错误条 |
| 一个坏文件拖垮看板 | `load_state` 逐文件捕获异常，坏文件进入 `errors`，其余照常渲染 |

## 5. 边界与未验证项

- 本技能是在 Windows + Python 3.13 上实测的；macOS/Linux 与 Python 3.9 未实跑（按 3.9 兼容 API 编写，例如不使用 `Path.write_text(newline=...)`）。
- 没有在真实的多机/多用户环境验证；设计上只面向单机单人。
- 没有内置浏览器截图能力，也没有测试真实浏览器里的视觉像素；测试覆盖 HTTP 路由、安全头、HTML 结构与 API 数据。
- 脱敏是正则启发式，不替代密钥管理或 DLP。
- 视频中的具体实现代码、模型名称、helper 数量与页面源码不可得；本技能只复现其展示出的监督模式，不声称是原实现的复刻。
