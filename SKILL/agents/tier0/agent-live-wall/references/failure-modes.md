# Failure Modes and Recovery

| 症状 | 可能原因 | 处理 |
|---|---|---|
| 卡片显示 `stale`，顶部 stale 计数增加 | helper 超过 `--stale-after` 秒未发布心跳 | helper 侧按阶段调用 `wall_publish.py`；或按任务节奏调大 `--stale-after` |
| 页面一直 `connecting…` 或显示 `offline` | 服务未启动、端口被占用、浏览器无法访问回环地址 | 检查终端是否打印 `Agent Live Wall: http://127.0.0.1:8777/`；换端口 `--port 8778` |
| 启动报 `refusing non-loopback host` | 传了 `0.0.0.0` 或局域网 IP | 默认改用 `127.0.0.1`；确实需要时才加 `--allow-non-loopback` 并确认网络可信 |
| 启动报 `cannot bind` | 端口已被其他进程占用 | 换端口，或用 `--port 0` 让系统分配空闲端口 |
| 启动报 --port must be between 0 and 65535 | 端口超出 0–65535 | 改用 0–65535 范围内的端口 |
| 顶部出现 `error <file>: ...` | 某个 `agents/*.json` 损坏、超 64 KB、文件名非法或 `id` 与文件名不一致 | 按错误条提示修复或删除该文件；其余卡片不受影响 |
| 卡片出现但图片裂开 | `image` 指向的文件不在 `media/`，或发布时未复制成功 | 重新用 `wall_publish.py --image <path>` 发布；确认 `media/` 下存在同名文件 |
| 发布退出 2 | agent id 非法、状态拼错、计数为负、文本超长、图片扩展名/魔数不符 | 看 stderr 的具体错误；id 只能是小写字母数字下划线连字符；图片只支持 png/jpg/jpeg/webp/gif |
| 活动文本里的 token 变成 `[REDACTED…]` | 命中了脱敏规则 | 这是预期行为；不要把密钥写进活动文本或截图 |
| 私钥块被整段替换 | 未闭合或结束标记不匹配的私钥块无法按标准块匹配 | 发布端直接拒绝超长文本；读取端先脱敏再截断，未闭合或结束标记不匹配的私钥块替换为 `[REDACTED_PRIVATE_KEY]` |
| 带 BOM 的 JSON 读取正常 | 读取端用 `utf-8-sig` | 无需处理；发布端也会保留 BOM 记录里的未指定字段 |
| `--stale-after NaN` 或 `Infinity` 被拒绝 | 只接受有限正数 | 用默认 120 或显式正整数/正小数；NaN 不能用来关闭 stale 检查 |
| Windows 上中文输出乱码 | 终端代码页不是 UTF-8 | 在 PowerShell 先执行 `chcp 65001` 并设置 `[Console]::OutputEncoding=[System.Text.Encoding]::UTF8`；或用 `--json` 写入文件后读取 |
| 编辑/覆盖记录后计数归零 | 手工改写 JSON 时删掉了 `jobs_started`/`jobs_finished`，或旧文件损坏被重建 | 用 `wall_publish.py --started/--finished` 或 `--add-*` 维护计数；不要手写坏 JSON |
| `wall_digest.py --fail-on stale` 退出 2 | 至少一张活动卡片过期 | 这是编排闸门在起作用；先确认 helper 是否卡住，再决定重试或恢复心跳 |
| 写入中途断电/异常后旧记录还在 | 原子写失败会清理临时文件并保留旧目标 | 检查磁盘空间与权限后重试；不要直接删除目标文件 |
| 旧截图被清理 | 发布新图片后，超过 60 秒且无任何卡片引用的旧图片会被自动删除 | 预期行为；需要保留的历史图请在发布前另存 |
| 发布报 could not acquire lock | 同一 agent 的另一发布进程持锁超过 10 秒 | 确认是否有卡死的发布进程；避免对同一 agent id 长时间持锁 |
| 局域网用 mDNS 主机名访问返回 403 | 绑定到具体 LAN IP 时 Host 必须等于该 IP | 用 IP 访问，或显式绑定 0.0.0.0 + --allow-non-loopback 并确认网络可信 |

## 发布前检查清单

- `python scripts/selfcheck.py` 退出 0。
- `python examples/run_demo.py --no-serve` 输出三张卡片、`Working now: 1 / 3 agents`、`Jobs finished: 4 of 6 started`。
- 浏览器打开 `http://127.0.0.1:8777/` 能看到卡片与顶部计数，且 2 秒左右自动刷新。
- `curl http://127.0.0.1:8777/api/health` 返回 `{"ok": true, ...}`。
