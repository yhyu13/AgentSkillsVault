# Examples

## 1. 运行随包演示

```powershell
# 刷新时间戳并启动看板（默认 127.0.0.1:8777）
python examples/run_demo.py --port 8777

# 只看摘要，不启动服务
python examples/run_demo.py --no-serve
```

演示状态在 `examples/demo_state/`：

| 文件 | 状态 | 说明 |
|---|---|---|
| `agents/astra-ui.json` | working | UI helper，带最新缩略图 `media/demo-thumb.png` |
| `agents/astra-blender.json` | blocked | 等待 Blender 渲染槽位 |
| `agents/astra-qa.json` | done | 完成 12 个 FBX 导出检查 |

`run_demo.py` 会把演示状态复制到临时目录并把 `updated_at` 刷新为当前时间，所以卡片不会立刻变 stale；关闭后临时目录自动清理。

## 2. 用 CLI 从头走一遍

```powershell
$state = Join-Path $env:TEMP "live-wall-demo"
python scripts/wall_publish.py --state-dir $state --agent-id helper-a --name "Helper A" --status working --activity "Reading the spec" --model gpt-6.3-astra --role "Planner" --job "spec-review" --started 1 --finished 0
python scripts/wall_publish.py --state-dir $state --agent-id helper-b --name "Helper B" --status blocked --activity "Waiting for a free render slot" --model gpt-6.2-sol --role "Renderer" --job "render-guards" --started 1 --finished 0
python scripts/wall_publish.py --state-dir $state --agent-id helper-a --activity "Finished spec review" --status done --add-finished 1
python scripts/wall_digest.py --state-dir $state --fail-on blocked
# 退出码 2（因为 helper-b 仍 blocked）；去掉 --fail-on blocked 可正常查看摘要
python scripts/wall_digest.py --state-dir $state
```

## 3. 发布最新截图

```powershell
python scripts/wall_publish.py --state-dir $state --agent-id helper-a --image .\latest.png --activity "Live wall first render ready"
```

图片会被校验（png/jpg/jpeg/webp/gif、魔数匹配、≤5 MB），复制到 `<state>/media/<stem>-<hash16>.<ext>`，卡片自动显示缩略图。截图本身由调用方生成（浏览器自动化、系统截屏或渲染产物），本技能不内置截屏器。

## 4. 演示状态直接生成摘要

```powershell
python scripts/wall_digest.py --state-dir examples/demo_state --stale-after 600 --now 2026-12-17T03:41:00Z
```

演示文件里的固定心跳是 03:35–03:40Z；用 03:41Z 作为 now、600 秒 TTL 时三张卡片保持 working / blocked / done，与演示预期一致。真实使用请保留默认 120 秒或按任务节奏设置。
