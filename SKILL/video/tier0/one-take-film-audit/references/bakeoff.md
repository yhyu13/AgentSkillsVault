# 产品片同题实测

## 复盘现有实测

先固定样本和时间窗。记录目标、可见成品、作者耗时和自行观察。用「这次同题演示里，A 与 B 约等时，C 在反复重渲条件下更久」表达单次样本。平台压缩文件的规格与作者的原始导出分开取证。

## 自行复跑

- `brief` 是同一份需求和验收，`assets` 是同一版本的素材或截图。素材差异本来就是评测对象时，记 `mixed` 并解释。
- `runtime` 覆盖模型版本、硬件和重要并发参数。产品绑定不同模型时如实记录差异，结果代表端到端方案。
- `output` 锁定目标时长、宽高、帧率和音频规格。另留实际文件的探测结果。
- `clock` 约定起点和终点。需要比较创作效率时，用提交同一需求到第一次得到符合验收的 MP4，并把失败重跑计入。只测渲染时间时单列。
- `retry_budget` 约定最大时长或修订次数。重复多轮时，保留原始记录与轮次，报告次数和中位数或范围。未完成的运行仍能记录时间下界或失败原因。

每项填 `same`、`mixed` 或 `unknown`。用日志、素材版本和输出探测支持 `same`，将依据写到 `control_evidence`。给各工具抽相同的交界或产品步骤，双盲审看时只用中立的片号。

## 记录字段

- `source` 是共用输入或合集的证据地址。`source_duration_s` 是共用时间轴的上限。每个输出有独立时间轴时写 `reel` 和 `duration_s`。同一工具有多次运行时，每条填唯一的 `run_id`。
- `elapsed` 留秒数、定位、`basis`（`author` 或 `measured`）、`qualifier`（`exact`、`approx`、`lower_bound`）及 `phase`。阶段可为 `end_to_end`、`first_draft`、`first_acceptable`、`render_only` 或 `unspecified`。未知耗时留 JSON `null`。
- `attempts` 按顺序写每次的 `kind`（`first` 或 `rebuild`）、`seconds`（未记录的耗时填 `null`）、`outcome`（`failed`、`rejected`、`accepted`、`timeout`）和 `locator`。已填写试跑日志时，精确的首个合格用时须有至少一次 `accepted`。
- `tool_metric` 记录 `metric`、`value`、`locator`。只出具总检查通过数时另写 `verifier_result`，含 `passed`、`total`、`scope` 和 `locator`，范围不清楚就注明未披露。
- `handoffs` 保存三帧的实际位置和边界时间。检查原帧文件确实生成，描述可辨认的对象和前后动作。一次交界只算一次。没看交界留空数组。

`controlled_trials` 要求不同工具、相同条件和计时阶段，以及每条有实测精确耗时和成片定位。机器判定的是记录形状，控制证据和画面仍要回看。不同计时阶段、作者估计、失败下界都可作为 `observations_only` 留档。
