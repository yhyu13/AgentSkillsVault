---
name: deep-learning-experiment-design
description: 设计或审查深度学习论文的基础、改进、消融、对比与泛化实验，含预训练污染、生成式解码方差和跨主干迁移。Use when 用户给出方法、baseline、实验表或 reviewer 意见，需要判断证据是否支持主张、控制变量、公平比较、分析随机波动、排查数据污染与泄漏，或生成可执行实验矩阵。不适用于只做推理部署、因果推断或人体研究，也不替用户编造结果。
version: 1.5.1
---

# 深度学习实验设计

先把论文主张改写成可证伪问题，再选择实验类型。五类实验回答不同问题，不能相互替代。没有真实运行结果时，只交付计划、空结果表和判读规则，绝不生成虚构指标。

## 快速分流

| 要回答的问题 | 实验 | 最小对照 |
|---|---|---|
| 基准是否可靠复现？ | 基础实验 | 固定划分、预算和指标的 baseline |
| 完整方法是否有净收益？ | 改进实验 | 同一测试集上的 baseline 与完整模型 |
| 每个因素是否贡献？ | 消融实验 | 同一消融方向下移除或加入目标因素 |
| 相对已有方法处于什么位置？ | 对比实验 | 同协议复现的强基线与相近方法 |
| 换数据、域或模型后是否仍有效？ | 泛化实验 | baseline 与完整模型在同一目标环境比较 |

“跨数据集、跨域、跨噪声、跨时间、跨类别”属于分布变化；“迁移到不同主干或模型规模”属于适用性迁移。二者都在泛化实验下，但必须用不同 transfer_mode 记录。

## 工作流

### 1. 建主张账本

逐条写下主张 ID、可证伪文本、作用对象、预期方向、主指标、成本指标、适用边界和失败条件。把“效果更好”改成“在同一测试集和预算下，主指标提高且成本不越过约束”。

使用 [templates/claim-ledger.md](templates/claim-ledger.md) 维护 claim、实验行、运行记录和排除原因。JSON 中的 `protocol.claims` 保存同一批 claim 文本；效率主张还要列入 `protocol.efficiency_claims`，不能只写裸编号。

### 2. 冻结评估协议

先固定再训练：

- 训练、验证、测试样本及去重规则；按患者、场景、时间、来源或近重复簇分组时禁止跨组泄漏。
- 主指标、辅助指标、阈值、平均方式、置信区间和检验方法。
- 预处理、增强、输入尺寸、预训练权重、训练轮数或计算预算。
- 调参搜索空间与次数；baseline 和新方法获得相当调参机会。
- 随机种子、硬件、软件版本、精度模式和推理测量方式。
- 解码温度、提示模板、pass@k 或集成方式的评测期方差控制。
- 预训练语料、外部数据和伪标签是否可能包含评测样本。

测试集只用于最终评估。模型选择、早停、阈值调节、预处理拟合和特征选择都走训练集或验证集。

### 3. 搭最小证据链

1. 基础实验：复现 baseline，记录来源、版本、公开值、复现值、差距和可能原因。
2. 改进实验：baseline → full，先证明整体净收益，再拆质量与成本。
3. 消融实验：写清累积加法或留一法方向；每个因素至少保留直接移除或加入证据。
4. 对比实验：优先同协议复现；官方结果和异协议引用分层展示。
5. 泛化实验：在同一目标环境比较 baseline 与完整模型。纯泛化不得使用目标域标签、验证或早停信息；使用这些信息时标为域适应。
6. 跨主干或跨规模实验：说明变化的是容量、归纳偏置还是训练配方，并给出两端模型结果。

### 4. 控制变量与交互

单因素消融适合独立模块。两个模块可能只有同时出现才有效，此时补 `无A无B / 有A无B / 无A有B / 有A有B` 组合设计；需要检查三方交互时再补缺格，而不是只报一个“协同作用”。

一次改变多个因素时，必须是明确标注的联合模块或组合假设。把 backbone、输入尺寸和模块一起换掉，再归因给单个模块，证据不成立。

所有变体共享可共享条件。模块改变收敛速度时，同时报告固定轮数和固定计算预算，避免把训练更久误认为结构更好。

### 5. 运行并保留不确定度

- 关键配对比较默认使用九个种子；少于九个只作探索性判断，少于两个直接视为设计错误。
- 报告每次运行、均值、离散程度、效应大小和预先定义的判据。
- 不挑最佳 seed，不用波动范围反向选择有利结果。
- 参数量、FLOPs、显存、吞吐和时延分别测量；FLOPs 不能替代真实时延。
- 失败或反常运行也保留日志，并预先写排除规则。

推断单位、最小运行次数、置换检验功效、多重比较与评测期方差见 [references/statistics.md](references/statistics.md)。

### 6. 按证据强度写结论

- 结果支持：明确数据、协议、效应大小和适用范围。
- 结果不确定：区间跨零或与噪声同量级，补运行或降低主张。
- 结果反驳：承认该设置下无效，分析边界，不隐藏负结果。
- 单次运行：写“初步观察”，不写“稳定提升”。
- 异协议数字：写“参考对比”，不写“公平 SOTA”。
- 跨域失败：限定为源域收益，不把迁移失败包装成泛化成功。

## 常见反例

- baseline 与完整模型使用不同测试集、指标、种子或预算，却直接比较。
- 把验证集当测试集，或在测试集选 checkpoint。
- 在全量数据上拟合缩放、归一化、特征选择或阈值。
- 只换随机种子测同一测试集，称其为域泛化。
- 泛化行只放完整模型，没有同目标环境的 baseline。
- 使用目标域无标签数据适应后，仍称纯域泛化。
- 把不同主干上的提升直接归因给模块，而不比较两端模型。
- 同时换多个因素，却按单模块消融解释。
- 自己方法反复调参，baseline 只用默认配置。
- 只报精度或最高 seed，不报成本、波动和负结果。
- 预训练语料可能含测试样本，却不做污染检查。

## 输出矩阵

每行至少包含：

`experiment_id | claim | type | baseline | change | frozen_factors | train_data | test_data | metric | seeds | budget | decision_rule | source_protocol | comparability | cost_metric | ablation_direction | target_data_usage | transfer_mode | result | status`

- `claim` 必须在 `protocol.claims` 中有可证伪文本。
- `change` 是非空字符串列表；多因素变化必须对应联合假设，或显式设 `joint_change=true`。
- 消融行填 `ablation_direction=cumulative|leave_one_out`。
- 泛化行可写 `type=泛化实验` 或 `域适应实验`，并填 `target_data_usage=none|unlabeled|labels|validation|early_stop` 与 `transfer_mode=frozen_evaluation|target_adaptation|retrained_target|cross_backbone`。
- `source_protocol=reproduced|official|external`，并填写 `comparability`。
- `status=PLANNED|RUNNING|COMPLETED|EXCLUDED`；未运行写 `result=NOT_RUN`。
- `external_baseline` 是外部起点哨兵；其余 baseline 必须是同计划 experiment_id。
- `comparability=same_protocol|different_protocol|unknown|not_applicable`。
- `COMPLETED` 或 `EXCLUDED` 必须填 `evidence_ref`；`EXCLUDED` 还必须有 `exclusion_reason`。
- 官方或外部结果可填 `seeds=not_reported`，不得编造种子；本地复现仍必须使用整数种子列表。

完整字段与可复制示例见 [assets/experiment-plan.example.json](assets/experiment-plan.example.json)。设计细节见 [references/patterns.md](references/patterns.md)，人工审查清单见 [references/review-checklist.md](references/review-checklist.md)。

## JSON 协议块

`protocol` 必须包含：

| 字段 | 取值或作用 |
|---|---|
| `scope` | `full_paper` 或 `single_claim`；前者缺类型只警告，不强迫装饰性实验 |
| `train_split` / `validation_split` / `test_split` | 指向 `split_registry` 中的逻辑划分 |
| `primary_metric` | 主指标名称 |
| `seeds` | 默认九个整数种子 |
| `group_key` | 分组去重键；没有用 `none` |
| `search_budget` | 调参搜索次数或预算口径 |
| `decision_rule` | 预先声明的统计判据，如 `paired_permutation_holm`；randomization/sign_flip 视为置换别名 |
| `alpha` | 可选，默认 0.05；用于最小 p 与 Holm 阈值 |
| `contamination_check` | `checked` 或 `not_applicable` |
| `evaluation_variance_control` | `fixed_decoding`、`seed_averaged`、`not_applicable` |
| `split_registry` | 划分名 → `{role: train/validation/test/unlabeled/external, domain: source/target/secondary_backbone/external/mixed}`；两项都必填 |

`mixed` 表示包含目标域数据的混合划分；纯泛化与 frozen_evaluation 不得用 target 或 mixed 划分训练。
| `claims` | claim ID → 可证伪文本 |
| `efficiency_claims` | 含轻量、实时、成本主张的 claim ID 列表 |

`split_registry` 是显式角色表，不靠 `imagenet_train` / `imagenet_test` 这种名字猜泄漏。相同逻辑数据被不同实验一行当训练、一行当测试，会被拦下。

## 计划审查

在 skill 目录运行：

```bash
cd <skill-dir>
python -B scripts/audit_plan.py <plan.json>
python -B scripts/test_audit_plan.py
```

要求 Python 3.9+。退出码：0 表示结构检查无错误，1 表示计划错误，2 表示输入或运行错误。脚本能查字段缺失、显式泄漏、配对字段不一致、效率主张无成本、消融方向混用、泛化无配对、置换检验功效不足等问题；不能证明标签真实、两个配置真的只差一个因素、效应显著或实验实际运行。脚本通过不等于论文公平性通过。

## 累积加法与留一法不要混读

`baseline → +A → +A+B → +A+B+C` 是累积加法；`full → full−C` 是留一消融。前者依赖加入顺序，后者依赖完整模型中的其他模块。表格必须写方向，不能把相邻行差值都解释成模块的普遍独立效果。

出现 `A+B` 不如 `A`，但 `A+B+C` 又更好时，不应直接判失败，也不能只用“协同作用”带过。先复核随机波动和训练协议，再补 `B+C`、单独 B、单独 C 等组合判断交互。把耦合模块合并报告时保留拆解结果。

## 实验丰富度不等于证据质量

模块内消融、模块间组合、不同尺寸和替换经典组件都能增加覆盖，但必须服务主张。实验更多不自动证明创新度更高；每行都要有问题、冻结因素和判读规则。期刊惯例用于判断覆盖范围，不替代公平性与统计有效性。

不同模型尺寸可能需要不同学习率或训练轮数。关键是同一消融族内受控，并透明报告跨尺寸配置差异；不能把每个尺寸的最优调参差异直接解释成结构规律。

## 示例判读

假设论文提出注意力模块甲与损失乙，主张“保持轻量并提升跨场景分割”。至少安排：同协议 base→full、仅甲、仅乙、甲乙组合、代表性强基线比较、目标域 base 与 full 的冻结评估。若使用目标域无标签图像适应，则标为域适应；若只把模块迁到另一主干，则标为跨主干迁移。

如果甲只在源域有效，结论限定为源域改进；如果乙只在与甲共存时有效，报告交互；如果成本增加但精度提升，结论是“以额外开销换取性能”，不是“全面优于”。

## 交付前自检

- 每个主张都有直接实验、冻结条件和失败条件。
- 每个创新点都有直接消融，方向没有混用。
- 每个外部数字都有来源、协议、可比性和 evidence_ref。
- 每个泛化 claim 都有同目标环境的 base/full 配对，并记录目标域信息使用。
- 每个统计结论都能回到原始运行，不只依赖汇总均值。
- 每个效率主张都有与精度同量级的成本测量。
- 负结果、排除原因和证据指针都保留。
- 自动审查通过后仍人工核对语义与配置真实性。

## 何时不要用这套流程

仅做名词解释时可用快速分流表；只有推理部署、没有训练实验时改用性能与回归测试；因果推断、在线强化学习和人体研究还有各自的实验设计与伦理要求。小样本探索可先跑单次发现明显错误，但对外结论必须标初步性质。资源不足时，优先保留最直接的主张对照和测试集完整性，删装饰性组合，不牺牲数据边界换取表格数量。

若团队已有领域专用评审规范，以其数据与伦理要求为准，本流程只补充主张、对照和证据边界。
