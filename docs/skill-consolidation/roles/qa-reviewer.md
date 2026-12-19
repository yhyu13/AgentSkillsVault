# Role: QA Reviewer

## Inputs
- scripts/audit-skill-context.py
- scripts/build-skill-hubs.py
- scripts/eval-hub-routing.py
- scripts/verify-skill-hubs.py
- tests/test_skill_consolidation.py
- workbench.html

## Execution items
1. 运行 unittest、audit、routing eval、verify preview，保存退出码和输出。
2. 用 Playwright/Edge 打开 workbench.html，检查 390px 和桌面宽度，保存截图。
3. 抽检 10 个 hub 路由：从真实任务句出发，确认描述与 Not-for 可区分。
4. 检查 council 评审意见是否逐条闭环。

## Done criteria
- 13/13 unittest 通过；audit 输出 320 leaves / 22 hubs / listing ≤7,200 chars。
- lexical routing ≥0.85（当前 94.6%）。
- workbench 截图存在且无控制台错误。
- 未闭合意见列在 HANDOFF.md，不假装已解决。

## Output
- 验收记录 + 截图 + 未闭合事项。
