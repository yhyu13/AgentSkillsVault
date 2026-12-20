# 实验主张账本

| claim_id | 可证伪主张 | 失败条件 | 需要实验 | 主指标 | 成本指标 | 目标域信息 | 状态 |
|---|---|---|---|---|---|---|---|
| C1 |  |  |  |  |  | none | PLANNED |

# 实验矩阵

| experiment_id | claim | type | baseline | change | frozen_factors | train_data | test_data | metric | seeds | budget | decision_rule | source_protocol | comparability | cost_metric | ablation_direction | target_data_usage | transfer_mode | result | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | C1 | 基础实验 | external_baseline | none | data,preprocessing,budget | train | test | macro_f1 | 11,22,33,44,55,66,77,88,99 | same | paired_permutation_holm | reproduced | same_protocol | latency_ms |  |  | NOT_RUN | PLANNED |

条件字段：多因素联合变化填 `joint_change=true`；EXCLUDED 填 `exclusion_reason`；COMPLETED/EXCLUDED 填 `evidence_ref`。

# 运行记录

| experiment_id | 配置哈希 | 数据版本 | 种子 | 结果 | 日志位置 | 排除原因 |
|---|---|---|---|---|---|---|

结果未运行写 NOT_RUN。不得把目标值、公开值或估计值填入实测结果。JSON 计划与账本使用同一 claim 文本。
