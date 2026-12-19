# 神经流形几何分析报告（模板）

## 1. 数据与边界

- 来源数据集：
- 会话 / 被试 / 记录区域 / 同时记录神经元数：
- 预处理（z-score、trial 筛选、时间窗）：
- 已知局限（样本量、电极来源、任务差异）：

## 2. 轴分解

- 平均发放轴 `u`：本会话全部条件的神经元平均反应向量归一化。
- 平行投影：`p = r · u`；正交投影：`r_perp = r − p u`。
- 检查：`p² + ||r_perp||² = ||r||²`；正交子空间维度 = N − 1；每个会话独立计算。

## 3. 对照结果表

| id | label | space | expected | observed | mean ratio | p | p_holm | direction_match | null_consistent | n_sessions | status |
|---|---|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |  |  |

## 4. 结论（逐条对应 claims）

- 每条结论必须引用一个或多个对照 id（geometry_change 须覆盖 full/orth/parallel，single_contrast 至少一条），并标注 descriptive / associative / exploratory。
- expected 为 ne 的对照：direction_match 为 null，只看 null_consistent（p >= 0.05），不把它写成证明了等同。
- 确证性主张看 p_holm（Holm 校正，significant_holm_0_05）；原始 permutation_p 仅作描述性报告。
- 不允许把置换显著写成因果，也不允许把动画示意写成实测。

## 5. 未验证与下一步

- 未做负对照的维度：
- 未做跨会话复现的维度：
- 需要新增的数据或控制条件：
