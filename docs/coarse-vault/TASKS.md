# Task Breakdown — 粗 Vault + 精华 Vault

## 粗 vault（AgentSkillsCoarseVault）

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| C1 | 兴趣域配置（video/game/agents/design/content/software/devops） | done | config/interests.json |
| C2 | Discover：GitHub 搜索 + 离线样例 | done | 3 条 offline sample；支持 GITHUB_TOKEN |
| C3 | Ingest：commit tarball 快照、无 git、防路径穿越 | done | offline 3 条 catalog，snapshot_dir 相对路径 |
| C4 | Evaluate：风险/结构/匹配/新鲜度/本地可验证 | done | risky fixture 被 quarantine；2 条 recommend |
| C5 | Export：只导 recommend + staged 目录 | done | exports/export-offline.json |
| C6 | Cycle 编排 + unittest | done | 3/3 测试通过 |
| C7 | 在线首次 sweep（小样本） | done | 3 repo discovered，1 repo ingested -> 9 skill: 0 recommend / 7 review / 2 quarantine |
| C8 | 本地验证执行器（静态 receipt） | done | verify_candidate.py 产出 receipts/*.json；高风险/引用缺失失败；runtime sandbox 仍待做 |
| C9 | 语义去重/合并候选聚类 | pending | 同名/近似的聚类报告 + 人工确认队列 |
| C10 | 定时调度（Cindy scheduler / cron） | pending | 每日一轮，失败告警，限额 |
| C11 | 粗 vault 作为独立 Git repo 初始化/远端 | pending | 用户手动 git init/add remote/push（AGENTS 不允许我代跑 git） |

## 细 vault（AgentSkillsVault）

| ID | 任务 | 状态 | 验收 |
|---|---|---|---|
| F1 | 粗细契约 + 文档 | done | docs/coarse-vault/README.md、CRITIQUE.md |
| F2 | compile-from-coarse staging 编译器 | done | 离线 2 个候选 staged，不碰 SKILL/ |
| F3 | 编译计划 + duplicate/invalid 检测 | done | compile-plan.json；同名 skip |
| F4 | 归类到 22 hub 的候选建议 | done | recommend-hub-for-import.py；fixtures 命中 hub-video-code / hub-game-h5；stream-moderation 低置信度推荐 hub-software-core |
| F5 | 审批式 promotion（升级到 SKILL/ + INSTRUCTION + manifest） | done（1 个真实样本） | stream-moderation -> SKILL/software-development/tier2；写 INSTRUCTION + promotion record；tier2 holdback 不进入 manifest |
| F6 | 本地验收 receipt 强制接入 | pending | promotion 已要求 receipt；细 vault 入口还需强制校验 runtime receipt |
| F7 | 细 vault 侧使用遥测反馈 | pending | 记录 hub/leaf 选择，回写粗 vault 评分 |
| F8 | 首批精华化（从粗 vault 选 3–5 个真实候选） | pending | 人工评审 + 本地验证 + 可能合并重复 |

## 建议的 session 顺序

- S0：C7 在线首次 sweep（只读，先看数据）
- S1：C8 + F2/F3 接入真实验证 receipt 与 staging
- S2：F4 + F5 审批式 promotion 跑通 1 个真实 skill
- S3：C10 调度 + F7 遥测闭环
- 不做：未经审批的全自动写入 SKILL/ 或全自动 git push。
