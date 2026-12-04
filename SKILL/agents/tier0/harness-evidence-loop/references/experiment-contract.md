# 单插件配对实验：数据契约 v1

Python 3.9+，只用标准库。三个文件都是 UTF-8 JSON 对象：不允许未知字段、重复键或非标准数字；每个输入上限 2 MB。脚本不联网，不读取证据路径，也不安装或启停任何插件。

工作例子：在 Skill 根目录运行 `python -B examples/demo.py --out demo-run`，会新建 `demo-run` 并写好三个示例文件；目录已存在则拒绝写入。再执行：

```text
python -B scripts/compare.py fingerprint demo-run/plan.json
python -B scripts/compare.py compare demo-run/plan.json demo-run/baseline.json demo-run/candidate.json --expect-plan RECORDED_SHA256
```

## 计划（先于试验）

| 字段 | 约束 |
|---|---|
| `version` | 严格整数 `1`。 |
| `conditions_sha256` | 共同条件清单原文件的 SHA-256，小写 64 位。条件清单记录模型、推理档、预算、测试及计量/评分协议；**不纳入**主动变动的单个插件。 |
| `baseline_plugins`、`candidate_plugins` | 插件 ID → 实际不可混淆的版本或制品摘要；只允许一个条目不同（增加/移除/换版本）。空对象可表示没有插件。共同插件含必要依赖。 |
| `trials` | 1 至 500 条 `{id, task, input_sha256}`。`id` 唯一。任务重复数必须平衡；同一个输入摘要不能划入不同任务。任务 ID、试验 ID、插件 ID：小写字母、数字和连字符，首字为小写字母或数字，最长 64。 |
| `limits` | 对象，正好含以下八个严格整数。 |

| `limits` 键 | 范围与解释 |
|---|---|
| `min_tasks` | 3–500 个不同任务；3 是冒烟下限，不代表样本足以推广。 |
| `min_token_saving_bp` | 1–9999 个基点，100 bp = 1 个百分点；总体按两组 token 总和比较。 |
| `max_trial_token_increase_bp` | 0–10000 bp；任何一个配对不得超出。 |
| `max_task_token_increase_bp` | 0 到单条 token 增幅上限；同一 `task` 的重复试验合计不得超出。 |
| `min_quality` | 1–100 分；A/B 的每个有效成品都要达到这个绝对下限。 |
| `max_mean_quality_drop` | 0–100 质量分；对各配对质量差取均值。 |
| `max_task_mean_quality_drop` | 0 到单条质量下降上限；每个 `task` 单独取平均差。 |
| `max_trial_quality_drop` | 0–100 质量分；单条不得超出，且不小于平均下降容限。 |

在条件清单与实际运行之间记录运行回执，保证随机种子/顺序策略、素材内容、任务提示、工具环境和盲评可回读。`input_sha256` 对每条试验引用的序列化输入清单计算；把文件内容摘要、请求和可固定的种子记录在清单内，不能只 hash 文件名。对执行引擎无法固定的部分说明限制。冻结时把 `fingerprint` 结果与时间保存到独立记录；比较时将 `RECORDED_SHA256` 换成该记录的原值。只有演示数据可以直接采用打印出来的值；真实对照不能从事后生成或更改的计划回填。指纹是 `json.dumps` 排键、紧凑分隔、ASCII 转义后的字节 SHA-256，数组顺序保留。它是完整性标识，不是可信签名或时间戳。

## 结果（每边一份）

- 顶层正好为 `plan_sha256`、`conditions_sha256`、`plugins`、`trials`。摘要与对应插件清单必须匹配计划。
- 每条正好为 `id`、`input_sha256`、`status`、`tokens`、`quality`、`critical_pass`、`evidence`。每个计划试验两边恰一条，列表顺序可不同；缺样本不是“零”。证据为短的单行可回读记录引用（最多 512 字符，不带凭据）。
- `status` 是 `ok`、`failed` 或 `timeout`；`tokens` 是同口径累计整数（`ok` 时从 1 到 10¹²，否则允许 0），`quality` 是 0–100 整数，`critical_pass` 是 JSON 布尔。失败/超时用 `quality=0, critical_pass=false` 并保留部分计量与证据。正常完成但未过必需验收时 `status=ok, critical_pass=false`。
- 只有每条成功且过关键验收和质量下限，才计算总体与 `task_summaries` 聚合。`quality_delta` 表示候选减基线；`token_saving_bp` 正值为节省。比较用精确整数不等式，报告数字才四舍五入，刚好等于阈值可通过。

## 退出状态与保证边界

| 返回码 | 含义 | 下一步 |
|---|---|---|
| 0 | `fingerprint` 生成摘要，或 `compare` 为 `PASS` | 独立回读证据；再在留出集复测。 |
| 1 | `compare` 为 `HOLD`，业务闸门未通过 | 看 `blockers` 或 `reasons`/`pairs`，保持基线。 |
| 2 | `INVALID`，结构或完整性失败；参数用错时是 CLI 用法错误 | 修复采集或另开有新指纹的新实验；不要隐去旧结果。 |

Python 适配器直接导入 `compare()` 时，正常业务结果返回 `PASS` / `HOLD` 字典；无效的计划或配对抛 `ValueError`，不像 CLI 返回码。对于已经解析的 JSON，调用方可这样建自己的 `INVALID` 日志：

```python
try:
    verdict = compare(plan, baseline, candidate, recorded_sha256)
except ValueError as problem:
    verdict = {'verdict': 'INVALID', 'error': str(problem)}
```

不能验证真实模型设置、评审者的独立性、摘要和路径关联、统计置信或部署状态。原始观测和盲评不可取时，留在设计稿；不要把通过合成数据当实际性能。
