# 每份目标 Skill 的交付契约

在一个可独立复制的目录里交付。主文保留适用范围、停止条件和最短流程，并按需链接下列材料。历史脚本、测试与领域手册按原路径保留。

| 文件 | 最低可复核内容 |
|---|---|
| SKILL.md | 何时用、何时转交、授权边界、取证与交付 |
| references/glossary.md | 术语、现场含义、取证位置和人的复核动作 |
| references/mental-models.md | 目标与约束，为什么某个条件能降低复杂度，原文依据和推断 |
| references/decision-rules.md | 选择、拒绝、停止、改判各一条以上 |
| references/problem-solving.md | 变量、依赖、对照及最可能的竞争解释 |
| references/communication.md | 给读者的展示顺序和删段损失。新文章附逐段索引，长表可另放并链接 |
| references/failure-cases.md | 会使推荐失效的输入、错解、替代路线 |
| references/agent-use.md | 最小输入、示例调用与可审计答复 |
| references/human-review.md | 原句、证据定位、待补与退回标准、空白裁决 |
| evals/transfer-tests.md | 不抄原文的新题及交付要求。公开后只做回归 |
| evals/counterexamples.md | 一次改变一个前提，写明什么应变、什么不应变 |
| evals/error-ledger.md | 实际错误与预防样例分列，复测有依据 |

## 逐段记录示范（合成）

| 段号 | 原文所见 | 读者原先的问题 | 该段改变的判断 | 若删掉 | 下一问 |
|---|---|---|---|---|---|
| P1 | 本轮用时减半 | 是否值得换方案 | 值得追问计时范围 | 缺少考察动机 | 两轮输入一致吗 |
| P2 | 候选只处理高档资源 | 是否同工作量 | 只能确认缩小范围后的耗时 | 误判无损提速 | 谁仍可使用 |
| P3 | 低档验收仍走原路径 | 能否给全体使用 | 限定在允许裁剪的试验 | 可能误用于验收 | 何时恢复配置 |

推断的求解顺序为先确定目标和代表性，再核对两轮输入，最后解释耗时。可迁移到测试分片问题。若仅运行一半用例，报告覆盖差异，不能只报告总时长下降。

从仓库根运行 `python -B expert-thinking-distiller/scripts/check.py 目标目录`，可传多个目录。退出 0 只代表结构检查通过。逐段解释是否忠实、指标能否推导结论必须由人复核。


## 仓库内复测

从仓库根用 Python 3 运行。下面的检查不访问业务系统。

```sh
python -B expert-thinking-distiller/scripts/check.py colleague-ue-app-specialist colleague-ue-engine-architect colleague-ue-prod-team-lead colleague-ue-tech-planner drem-ue-packaging-knowhow jenkins-build-package torch-hotupdate torchlight-cook-accel torchlight-drem-local-engine-pack torchlight-submitter
python -B expert-thinking-distiller/scripts/test_distiller.py
```

结构检查按本仓库约定的中文栏目和 Markdown 词表定位，检查入口与本地链接。其他风格的合格文档也可能不匹配。测试用临时副本清空词表和人工评审，确保两者缺失都会报错。盲评测试使用构造答案，校验乱序、漏答、重复、篡改和严重错误。

已知边界为既有技能的资料来自仓内版本。此批改造定位到主文的主题段落，未获得全部上游原稿，不能声称已经对原始专家文档完成逐段复原。
