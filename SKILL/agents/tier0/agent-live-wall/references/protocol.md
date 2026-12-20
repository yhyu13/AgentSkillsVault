# Agent Live Wall Protocol

本文件是 `agent-live-wall` 的状态、HTTP、CLI 与安全契约。所有脚本只依赖 Python 标准库（设计目标 3.9+）。

## 1. 目录布局

```
<state-dir>/
├─ agents/
│  ├─ <agent-id>.json    每个 agent 一条记录；文件名主干必须等于 id
│  └─ ...
├─ media/
│  └─ <name>-<hash16>.<ext>   看板可读取的图片文件
└─ .locks/
   └─ <agent-id>.agent.lock  同一 agent 发布的跨进程文件锁
```

- `agents/` 下只处理 `*.json`，忽略以 `.` 开头的隐藏文件和其他扩展名。
- 单个 agent JSON 上限 64 KB；超过的文件进入 `errors` 并跳过。
- `media/` 仅提供扩展名白名单内的图片，单文件上限 5 MB；发布后清理超过 60 秒且未被任何有效 agent 记录引用的旧图片（`prune_media`）。不符合命名规则的未知文件不会被自动删除（保守跳过）。
- `.locks/` 存放两类文件锁：`<agent-id>.agent.lock` 串行化同一 agent 的读改写，`media.lock` 串行化图片发布、记录提交、失败回滚与旧图清理，避免并发增量丢失或误删已引用图片。
- `agents/`、`media/`、`.locks/` 解析后都必须位于状态目录内；指向外部的 junction/符号链接会被拒绝（读取端记入 errors，发布端退出 2）。锁文件本身为符号链接时同样拒绝（发布端退出 2）。
- 状态目录与媒体文件按本机可信用户写入处理；如果目录可被其他本地用户并发替换，文件大小检查与读取之间存在理论 TOCTOU 窗口，需用文件系统权限隔离。

## 2. Agent 记录

```json
{
  "id": "astra-ui",
  "name": "Astra UI",
  "status": "working",
  "activity": "Building the live wall page: tile grid, newest screenshot, auto-refresh every 2s.",
  "model": "gpt-6.3-astra",
  "role": "UI helper",
  "job": "live-wall-page",
  "jobs_started": 2,
  "jobs_finished": 1,
  "image": "demo-thumb.png",
  "updated_at": "2026-12-17T03:40:00Z"
}
```

| 字段 | 必填 | 约束 |
|---|---|---|
| `id` | 是 | 正则 `^[a-z0-9][a-z0-9_-]{0,47}$`；与文件名主干一致 |
| `name` | 否 | 字符串，最长 80；缺省为 `id` |
| `status` | 否 | `working` / `blocked` / `queued` / `done`，大小写不敏感；缺省 `queued` |
| `activity` | 否 | 字符串，最长 600；保留换行，去除其他控制字符 |
| `model` | 否 | 字符串，最长 120 |
| `role` | 否 | 字符串，最长 120 |
| `job` | 否 | 字符串，最长 160 |
| `jobs_started` | 否 | 整数 0..1,000,000；拒绝 bool、负数、字符串 |
| `jobs_finished` | 否 | 同上 |
| `image` | 否 | `null` 或 `media/` 下的单段文件名；扩展名限 `.png/.jpg/.jpeg/.webp/.gif` |
| `updated_at` | 是 | ISO-8601；支持 `Z`、时区偏移或无时区（按 UTC 解释） |

发布端（`wall_publish.py`）严格校验，非法输入退出 2 且不写状态记录或媒体数据（可能创建空锁文件）。读取端（`load_state`）非严格：非法状态回退为 `queued`，非法图片名忽略并记录 warning，超长文本在脱敏后截断为 599 字符加省略号，非法 `updated_at` 记为 `null` 并按 stale 处理。读取 JSON 使用 `utf-8-sig`，兼容 UTF-8 BOM；Windows 保留设备名（con/nul/aux/com1..9/lpt1..9）作为 id 或 media 名会被拒绝。

## 3. 有效状态与汇总

对每张卡片：

- `age_seconds`：当前时间减去 `updated_at`，最小 0，保留 1 位小数；时间戳无效时为 `null`。未来时间戳按 age 0 处理，不会因时钟超前而 stale；心跳可信度以本机时钟为准。
- 活动状态为 `working`、`blocked`、`queued`。
- `stale = 活动状态 且 (age_seconds 为 null 或 age_seconds > stale_after)`。
- `effective_status = "stale" if stale else status`；`done` 永不变 stale。

汇总字段：

| 字段 | 定义 |
|---|---|
| `agents_total` | 成功读取的卡片数 |
| `working_now` | `effective_status == working` 的卡片数（即 working 且非 stale） |
| `blocked` / `queued` | `effective_status` 为 blocked / queued 的卡片数（stale 的 blocked/queued 归入 stale 列） |
| `done` | `status == done` 的卡片数（done 永不变 stale） |
| `stale` | 处于 stale 的卡片数 |
| `jobs_started` / `jobs_finished` | 全部卡片对应计数之和 |
| `errors` | 被跳过的坏状态文件数 |

## 4. HTTP 接口

默认监听 `127.0.0.1:8777`，`ThreadingHTTPServer`。所有响应带 `X-Content-Type-Options: nosniff`；请求必须带 `Host` 头且为回环主机或服务绑定地址，否则返回 403（降低 DNS rebinding 风险）；使用 `--allow-non-loopback --host 0.0.0.0` 时放行任意 Host 并打印暴露警告；若绑定到某个具体局域网 IP，则 Host 必须等于该 IP（mDNS/主机名会被 403，需要主机名访问时绑定通配地址并自行承担暴露风险）。

| 方法 | 路径 | 返回 |
|---|---|---|
| GET/HEAD | `/`、`/index.html` | 自刷新 HTML；`Cache-Control: no-store`；带 CSP、`Referrer-Policy: no-referrer` |
| GET/HEAD | `/api/state` | JSON 状态快照；`Cache-Control: no-store` |
| GET/HEAD | `/api/digest` | `text/markdown; charset=utf-8` 摘要 |
| GET/HEAD | `/api/health` | `{"ok": true, "degraded": false, "agents": N, "errors": M}` |
| GET/HEAD | `/media/<name>` | 白名单图片；`Cache-Control: no-cache` |
| 其他 | * | 404 纯文本 |

HTML 每 2 秒 `fetch('/api/state', {cache:'no-store'})`。断网或请求失败时保留上一次画面并显示 offline；恢复后自动继续。页面无外部资源，CSP 为：

```
default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline';
script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'
```

`/media/<name>` 只接受单段文件名；包含 `/`、反斜杠、等于 `.`/`..`、或解码后含 NUL 的请求返回 400/404（文件名内部允许 `foo..bar.png` 这类普通点号）；解析后的真实路径必须位于 `state/media/` 内，且 `media/` 本身不能是指向状态目录外的 junction/符号链接。非白名单扩展名（例如 `.json`）即使位于 `media/` 也不会被提供。

## 5. 脱敏规则

发布与读取都会按顺序应用下列模式，命中替换为 `[REDACTED…]`：

1. `-----BEGIN ... PRIVATE KEY----- ... -----END ... PRIVATE KEY-----` 整块
2. `sk-…`、`sk-ant-…`、`sk-proj-…`（至少 16 位后续字符）
3. `ghp_/gho_/ghu_/ghs_/ghr_…` 与 `github_pat_…`
4. AWS `AKIA…`（16 位大写字母数字）
5. Slack `xoxb-/xoxp-/xoxa-/xoxr-/xoxs-…`
6. `Bearer <token>`（任意非空白 token，整段替换）
7. `api_key` / `access_token` / `secret` / `password` / `passwd` / `authorization` 后跟 `:` 或 `=` 与至少 6 位值（已被前一条替换成 `[REDACTED…]` 的值不重复计数）

脱敏先于截断执行；未闭合的 `-----BEGIN ... PRIVATE KEY-----` 整段替换为 `[REDACTED_PRIVATE_KEY]`。`redactions` 为累计计数：读取时保留已保存计数并加上本次新命中数。脱敏是启发式匹配，不保证覆盖所有敏感形态；不要依赖它处理密钥，发布前就不要把密钥放进活动文本或截图。

## 6. 原子写入与图片发布

- JSON 与图片均先写入同目录临时文件（`.<name>.*.tmp`），`flush` + `fsync` 后 `os.replace` 到目标；任何异常都会清理临时文件并保留旧文件。
- `wall_publish.py --image <path>` 会检查：文件存在、扩展名白名单、字节数 ≤ 5 MB、文件头魔数匹配扩展名；通过后复制到 `media/`，文件名为 `<sanitized-stem>-<sha256前16位><ext>`，同内容自动去重。
- 魔数：PNG `89 50 4E 47 0D 0A 1A 0A`；JPEG `FF D8 FF`；GIF `GIF87a`/`GIF89a`；WebP `RIFF....WEBP`。

## 7. CLI 参考

### `scripts/wall_publish.py`

| 参数 | 说明 |
|---|---|
| `--state-dir DIR` | 默认 `wall-state` |
| `--agent-id ID` | 必填，满足 id 正则 |
| `--name` / `--status` / `--activity` / `--model` / `--role` / `--job` | 未提供时保留已有记录的值；新记录默认 `name=id`、`status=working` |
| `--image PATH` | 发布图片并设置 `image` |
| `--clear-image` | 清空 `image` |
| `--started N` / `--finished N` | 设置绝对计数 |
| `--add-started N` / `--add-finished N` | 在已有计数上累加 |
| `--now ISO` | 覆盖 `updated_at`（测试用；`now` 表示当前时间） |

退出码：0 成功（stdout 输出 JSON 回执）；2 校验或参数错误；1 写盘错误。已有记录损坏时会在 stderr 警告并覆盖为新记录。

### `scripts/wall_digest.py`

| 参数 | 说明 |
|---|---|
| `--state-dir DIR` | 默认 `wall-state` |
| `--stale-after SEC` | 默认 120，必须为有限正数（NaN/Infinity 拒绝） |
| `--json` | 输出 JSON 而非 Markdown |
| `--out FILE` | 同时原子写入文件（临时文件 + os.replace） |
| `--fail-on none|any|stale|blocked|errors` | 可逗号组合（如 `stale,errors`）；`any` = stale/blocked/errors 任一；命中时退出 2 |
| `--now ISO` | 覆盖当前时间（测试用） |

### `scripts/wall_server.py`

| 参数 | 说明 |
|---|---|
| `--state-dir DIR` | 默认 `wall-state` |
| `--host HOST` | 默认 `127.0.0.1`；非回环需要 `--allow-non-loopback` |
| `--port PORT` | 默认 8777；0 表示自动选空闲端口；必须在 0–65535，否则退出 2 |
| `--stale-after SEC` | 默认 120，必须为有限正数（NaN/Infinity 拒绝） |
| `--quiet` | 关闭逐请求日志 |

退出码：0 正常结束；2 参数非法、拒绝非回环绑定或端口无法绑定。

## 8. Markdown 摘要格式

```
# Agent Live Wall Digest

- Generated: 2026-12-17T03:40:00Z
- Working now: 1 / 3 agents
- Jobs finished: 4 of 6 started
- Blocked: 1 · Queued: 0 · Done: 1 · Stale: 0 · Errors: 0

| Agent | Effective status | Model | Activity | Image | Age | Started | Finished |
|---|---|---|---|---|---|---|---|
| astra-ui | working | gpt-6.3-astra | Building the live wall page | demo-thumb.png | 5s | 2 | 1 |
```

表格单元里的竖线转义为反斜杠加竖线，换行替换为空格。
