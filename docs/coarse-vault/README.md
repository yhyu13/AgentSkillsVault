# 粗 Vault（AgentSkillsCoarseVault）与细 Vault 的接入说明

## 目录位置

- 粗 vault（sibling repo，尚未 git init / push）：与当前仓库同级的 `AgentSkillsCoarseVault/`
- 细 vault：当前仓库（`AgentSkillsVault`）
- 粗 vault 的入口文档：`AgentSkillsCoarseVault/README.md`
- 细 vault 的编译脚本：`scripts/compile-from-coarse.py`
- 细 vault 的输出：`docs/coarse-vault/staging/`、`docs/coarse-vault/compile-plan.json`

## 已搭好的闭环

    discover.py -> ingest.py -> evaluate.py -> export_for_fine.py
        -> export-*.json + exports/staged/<skill>
        -> (fine) compile-from-coarse.py --export ... --apply
        -> docs/coarse-vault/staging/<skill> + compile-plan.json
        -> 人工/Agent 审批后，才进入 SKILL/<category>/tierN/<skill>

## 快速验证（离线，不联网）

在粗 vault 目录：

```powershell
python scripts/cycle.py --offline
python -m unittest tests.test_coarse_pipeline -v
```

在细 vault 目录：

```powershell
$env:COARSE_VAULT_ROOT = "..\AgentSkillsCoarseVault"
python scripts/compile-from-coarse.py --export "$env:COARSE_VAULT_ROOT\exports\export-offline.json" --apply
python -m unittest tests.test_coarse_import -v
```

当前离线样例：3 个候选 → 2 个 recommend（code-to-video、phaser-game）、1 个 quarantine（含 curl|sh 的高风险 fixture）；细 vault staging 收到 2 个候选；离线样例未修改 SKILL/ 或 manifest；真实 promotion 见下文。

## 下一步（Task 分解）

见 `docs/coarse-vault/TASKS.md`。C7/C8(static)/F4/F5(1 sample) 已完成；下一步是 C8 runtime sandbox、C9 去重聚类、C10 定时调度、F6 receipt 强制、F7 遥测。

- 在线小样本（2026-12-18）：video-code 域搜索到 3 个 repo，ingest 其中 1 个 repo 得 9 个 skill -> 0 recommend / 7 review / 2 quarantine；见粗 vault 的 reports/live-test.md。

## 真实 sample promotion（2026-12-18）

- 候选：GetStream/agent-skills 的 stream-moderation（commit ff82d2eb541d1bf0d439260fde5e0acc0cc3d567，Apache-2.0）
- C8 receipt：粗 vault receipts/GetStream__agent-skills__skills__stream-moderation.json；静态检查 ok=true，runtime_verified=false（需要 GetStream CLI/凭证）
- F4 推荐：hub-software-core（score 0.312，低置信度；人工确认后写入 hub-software-core 路由）
- 审批式 promotion：SKILL/software-development/tier2/stream-moderation；promotion record 在 docs/coarse-vault/promotions/stream-moderation.json；INSTRUCTION.md 已追加 provenance
- 状态：tier2 holdback，不进入 120 条 manifest/常驻安装；细 vault 叶子 319 -> 320；hub 路由仍 22 个
