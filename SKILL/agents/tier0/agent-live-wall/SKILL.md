---
name: agent-live-wall
description: Build and run a local, read-only live wall (kanban-style tile dashboard) that supervises parallel coding agents in real time. Use when the user wants to watch multiple helpers or subagents work, see each agent's latest published image and current activity on one self-refreshing page, detect stale or blocked agents, or turn agent status files into a localhost supervision dashboard. Not a control plane, not remote multi-tenant monitoring, and not a replacement for logs or tests.
license: MIT
metadata:
  version: "2026.12.17"
  category: agents
  entry: scripts/wall_server.py
  origin: "BV1jcCXzvEaC (xQc live wall clip, 2026-12-14)"
---

# Agent Live Wall

把“黑盒跑多个 agent”变成一面本地、只读、自动刷新的实时看板：每个并行工作的 helper 占一张卡片，显示身份、状态、当前活动、由调用方发布的最新图片（截图或产物缩略图）和心跳年龄；编排者一眼看出谁在跑、谁卡住、谁失联。这个模式来自 2026-12-14 的 xQc 片段：编排 Agent 看到画面里的提问“能不能实时看到 Astra 在做什么”，当场搭出 `localhost:8777` 的 Live wall，每张卡片带最新图片和当前动作，xQc 的反应是“这就是未来”。本技能把该模式固化为可执行的本地看板、发布 CLI、摘要闸门和测试。

## 什么时候用

- 同时跑多个编码或建模 helper，需要一个总览面看它们此刻在做什么。
- 想让每个 helper 的最新截图或产物缩略图出现在同一页，并且页面自己刷新。
- 需要判断某个 agent 是还在工作、被阻塞，还是心跳已经过期。
- 想把 agent 状态文件变成编排者可直接读的 Markdown 或 JSON 摘要。

不要用它做远程控制台、多租户 SaaS、实时视频监控或权限系统。它不向 agent 下发命令，不替代日志、测试和人工验收；它只读本地状态文件并展示。

## 核心模型

数据流只有一条：**helper 发布状态 → 本地状态目录 → 只读看板轮询展示**。

```
helper / orchestrator
  └─ python scripts/wall_publish.py --state-dir wall-state ...
        ├─ wall-state/agents/<agent-id>.json   (原子写，字段校验 + 脱敏)
        └─ wall-state/media/<name>-<hash>.png  (图片校验 + 内容寻址命名)
                 │
                 ▼
  python scripts/wall_server.py --state-dir wall-state --port 8777
        ├─ GET /                自刷新 HTML（每 2 秒拉一次 /api/state）
        ├─ GET /api/state       JSON 快照（计数、卡片、错误）
        ├─ GET /api/digest      Markdown 摘要
        ├─ GET /api/health      健康检查
        └─ GET /media/<name>    只读图片（扩展名、魔数、路径约束）
```

看板按有效状态分列：Working、Blocked、Queued、Done、Stale。顶部汇总与视频里的看板一致：**working right now**、**jobs finished**、**jobs started in all**，另加 blocked 与 stale。

### 卡片契约

每张卡片对应 `wall-state/agents/<agent-id>.json` 一条记录：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 小写字母、数字、`_`、`-`，最长 48；必须与文件名一致，且不能是 Windows 保留设备名（con/nul/com1 等） |
| `name` | string | 展示名，最长 80 |
| `status` | enum | `working`、`blocked`、`queued`、`done` |
| `activity` | string | 当前动作，单行或多行，最长 600 |
| `model` / `role` | string | 可选，模型与分工标签，最长 120 |
| `job` | string | 可选，当前任务名，最长 160 |
| `jobs_started` / `jobs_finished` | int | 累计计数，0 到 1,000,000；看板对全部卡片求和 |
| `image` | string or null | `media/` 下的安全文件名，仅 png/jpg/jpeg/webp/gif |
| `updated_at` | string | ISO-8601 时间戳；超过 TTL 的活动状态卡片标为 stale |

## 快速开始

以下命令从本技能目录运行；在其他目录运行时，把 `scripts/` 换成技能的真实脚本路径。

```powershell
# 1. 启动本地看板（默认只绑定 127.0.0.1:8777）
python scripts/wall_server.py --state-dir wall-state --port 8777

# 2. 另一个终端：发布或更新一个 helper 的卡片
python scripts/wall_publish.py --state-dir wall-state --agent-id astra-ui --name "Astra UI" --status working --activity "Building the live wall page" --model gpt-6.3-astra --role "UI helper" --job live-wall --started 2 --finished 1

# 3. 附带最新截图（会自动复制到 state/media/ 并校验图片魔数）
python scripts/wall_publish.py --state-dir wall-state --agent-id astra-ui --image .\shot.png --activity "Live wall first render ready"

# 4. 给编排者看的文本摘要；stale/blocked/errors 可作为闸门
python scripts/wall_digest.py --state-dir wall-state --fail-on stale
```

演示状态与自动刷新时间戳：

```powershell
python examples/run_demo.py --port 8777
# 只看摘要不启动服务：
python examples/run_demo.py --no-serve
```

完整的协议、字段上限、脱敏规则和退出码见 [references/protocol.md](references/protocol.md)；设计取舍与视频对应关系见 [references/architecture.md](references/architecture.md)；排错见 [references/failure-modes.md](references/failure-modes.md)；示例见 [examples/README.md](examples/README.md)。

## 状态协议与退出码

- 状态目录有两个数据子目录 `agents/` 与 `media/`（另有运行期 `.locks/` 锁目录）；每个 agent 一个 JSON，写入采用同目录临时文件 + `fsync` + `os.replace`，读者不会看到半截 JSON；读取用 `utf-8-sig` 兼容 BOM。
- 读取端容忍坏文件：JSON 损坏、字段非法、文件名非法或超过 64 KB 的文件会被跳过并出现在 `errors` 列表里，其余卡片照常显示，服务不会崩溃。
- 发布端失败关闭：非法 agent id、未知状态、负计数、超长文本、非法图片名、错误图片魔数都返回退出码 2，不写状态记录或媒体数据（可能创建空锁文件）。
- 心跳过期：`working`、`blocked`、`queued` 超过 `--stale-after` 秒未更新（默认 120 秒）即标为 stale；`done` 不因时间久远变 stale。没有有效时间戳的活动卡片按 stale 处理。
- `wall_digest.py --fail-on stale|blocked|errors|any`（可逗号组合，如 `stale,errors`）在命中时退出 2，可用于编排循环的自动停下；`--json` 输出机器可读快照，`--out` 原子落盘。
- 服务端拒绝非回环绑定，除非显式加 `--allow-non-loopback` 并自行承担暴露风险；绑定通配地址 `0.0.0.0` 时放行任意 Host 并打印暴露警告；端口被占用或参数非法（含 NaN/Infinity TTL）时退出 2。

## 安全与隐私闸门

视频里 xQc 的第一反应是“这会不会泄露什么”，所以看板默认按敏感信息处理：

- **仅本地回环**：默认 `127.0.0.1`，拒绝 `0.0.0.0`、局域网 IP 和公网地址；请求必须带 Host 头且为回环主机（或绑定地址），否则 403；不提供鉴权，因此不应暴露到不可信网络。
- **双重脱敏**：发布时和读取时都会把 `sk-…`、`sk-ant-…`、GitHub token、AWS `AKIA…`、Slack token、`Bearer …`、`api_key=`/`password:` 赋值以及私钥块替换为 `[REDACTED…]`；先对完整文本脱敏再截断，未闭合或结束标记不匹配的私钥块整段替换为 `[REDACTED_PRIVATE_KEY]`；卡片累计记录脱敏次数。
- **只读展示**：看板没有写接口，不能给 agent 发指令、改状态或删文件。
- **无外部资源**：页面不加载 CDN、字体或第三方脚本；CSP 为 `default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'`（单文件页面需要内联脚本与样式），所有 agent 文本通过 `textContent` 写入 DOM，不使用 `innerHTML`。
- **路径约束**：`/media/<name>` 只接受单段文件名与白名单扩展名，解析后必须仍在 `state/media/` 内；`media/` 与 `agents/` 都不能是指向状态目录外的 junction/符号链接（读取与发布两侧都校验）；`..`、编码穿越、子目录和符号链接逃逸均返回 404/错误。
- **图片校验**：扩展名白名单 + 文件头魔数 + 5 MB 上限；内容按 SHA-256 前 16 位命名并去重；发布后清理超过 60 秒且无任何有效卡片引用的旧图片，避免媒体目录无界增长。
- **并发发布**：同一 agent id 的读改写用 `state/.locks/<agent-id>.agent.lock` 跨进程文件锁串行化，计数增量不丢失；锁文件若为符号链接会被拒绝（发布端退出 2）。

## 自测与验收

```powershell
python scripts/selfcheck.py
```

自测包含 93 项测试：状态校验、脱敏、时间解析、原子写与失败回滚、坏文件容错、计数与 stale 规则、图片发布与去重、路径穿越、HTTP 路由与安全头、CLI 退出码和回环地址限制，并校验随包的三卡片演示状态。自测通过只证明本地实现满足这些契约，不证明任何真实项目的 agent 工作质量。

## 边界与不要过度承诺

- 这是**本地快照看板**，不是实时视频流；图片是 helper 主动发布的最新截图或产物缩略图，页面每 2 秒拉取一次状态。
- 这是**只读监督面**，不是控制面；任务派发、取消、重试仍由编排者或原 agent 框架负责。
- 没有登录、权限、审计、多租户或 TLS；默认只适合单人本机使用。
- 脱敏是模式匹配，不是数据防泄漏系统；不要把密钥写进 activity 或截图里，截图前先检查画面。
- 它不是 Cline Kanban 等产品的复刻，也不声称与视频中的私有实现代码相同；它把视频展示的“每 helper 一张卡 + 最新图片 + 当前动作 + 自动刷新 + 本地端口”模式做成可验证的最小实现。
- 跨平台以 Windows + Python 3.13 实测为准；脚本只用标准库，设计目标兼容 Python 3.9+ 与 macOS/Linux，但未在那些平台实跑。
