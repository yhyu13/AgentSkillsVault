---
name: neural-manifold-geometry
description: 用群体几何分析神经记录或模型表征：把响应拆成平均发放轴与正交子空间，计算距离、角度、扩散与分离度，运行确定性置换检验，并把脑神经流形与 Transformer 多头注意力做有边界的几何对照。Use when the user has population activity (neurons × conditions), asks about neural manifolds, 祖母神经元, 正交子空间, 视觉搜索动态重塑, 工作记忆快慢双机制, 多头子空间, or wants to audit a claim that a representation changed; 适用于神经流形分析、表征几何审计与脑–Transformer 类比核查。Not for single-neuron tuning curves only, clinical diagnosis, or claiming the brain equals a Transformer.
license: MIT
metadata:
  version: "1.0.0"
  category: math
  license: MIT
  python: ">=3.10"
  entry: scripts/manifold.py
---

# 神经流形几何：从「哪个神经元亮了」到「群体几何怎么变」

**核心判断**：大脑（以及 Transformer）的表征信息不只藏在单个单元的激活高低里，而藏在群体状态空间的**几何**里——哪些状态更近、哪些更远、夹角多大、效应落在平均发放轴还是正交子空间。原片《大脑如何折叠神经流形？》（BV1RSC1zmE13，24 分 44 秒，流形研所）用四篇论文串起这条线索：人脑颅内单神经元记录（789 颗，四区合计）、视觉搜索中的流形动态重塑、工作记忆的「快捕获 + 慢漂移」、以及 Transformer 多头子空间与多频位置编码。

本技能把原片的讲解变成一套**可执行、可审计、带阴性对照**的分析流程：先写清主张边界与预期方向，再按会话拆轴，算几何量，跑标签置换检验，最后把每条结论钉到一个对照 id 上。它同时给出**反例红线**：不要把动画示意当实测，不要把「8 个头」当「8 个脑区」，不要把显著相关写成因果。

原片里的示意动画（如超市冰柜、彩色轨迹动画）用于建立直觉，不是测量数据；技能中的示例数据是 `examples/make_synthetic.py` 生成的合成数据，不是人类记录。

## 什么时候用，什么时候不用

| 场景 | 选择 | 理由 |
|---|---|---|
| 你有一张 `session × condition × neuron` 的群体响应表，想判断某条件是否改变了表征几何 | 用本技能 | 拆轴、距离/角度、置换检验、对照一次跑完 |
| 想质疑/复核一个「某脑区编码了 X」的群体结论 | 用本技能 | 先看它是否控制了平均发放轴与阴性对照 |
| 想比较 Transformer 多头注意力与神经流形的结构 | 用本技能 + `references/transformer-analogy.md` | 给出可计算的头部子空间几何与类比边界 |
| 只有单神经元调谐曲线、没有同时记录的群体向量 | 先别用 | 群体几何需要同一会话内多个神经元/维度的响应向量 |
| 要下临床诊断、预测个体行为或声称因果 | 不用 | 本技能只处理观测性几何证据，不做因果识别 |
| 要宣称「大脑就是一个 Transformer」 | 不用 | 类比不是等同，见 `references/transformer-analogy.md` |

## 原片五幕与四条证据链

1. **第 1 幕（约 00:00–05:00）超市冰柜与祖母神经元幻觉**：几百瓶饮料中扫两眼抓出草莓酸奶，问题不是「哪个酸奶神经元亮了」，而是群体怎么表示。祖母神经元是思想实验式的卡通假设，不是四篇论文的结论。
2. **第 2 幕（约 05:00–09:26）789 颗活体神经元与正交子空间**：主任务 13 次会话、10 位难治性癫痫患者；四区计数：杏仁核 266、海马 130、dACC 211、pre-SMA 182，合计 789（MTL 396 + MFC 393）。789 不是单次会话同时记录数；PCA 与轴分解按会话分别做。快搜索时 MFC 目标间距离在正交子空间更大（t(9)=3.08，P=0.013，d=0.97），平行轴（t(9)=0.44，P=0.67）与平均发放率（t(348)=1.56，P=0.12）不显著；MTL 未见该效应。
3. **第 3 幕（约 09:26–14:30）动态重塑、360° 色环与 4.00°**：再注视目标时目标表征压缩（MFC 距离 t(9)=2.77，P=0.022；夹角 t(9)=3.89，P=0.0037），首次注视目标后干扰项扩张（MFC 距离 t(7)=3.56，P=0.009；MTL 夹角 t(10)=3.24，P=0.009）；这些变化发生时平均发放率没有显著变化。eLife 2026 的工作记忆实验用 360° 色环与鼠标轨迹分解出「快捕获」（早期偏离，AUC 24.1 vs 9.6 px；终点误差 2.32° vs 1.88°，P=0.229）与「慢漂移」（群体对比 Δμ=+4.00°，95% HDI +3.37°～+4.59°）。
4. **第 4 幕（约 14:30–19:30）Transformer 多头矩阵**：`Attention(Q,K,V)=softmax(QK^T/√d_k)V`；基础模型 `h=8` 个头、`d_k=d_v=64`、`d_model=512`。位置编码用不同波长的正余弦函数（`10000^(2i/d_model)`），论文报告学习式位置嵌入结果几乎一样，正弦式更可能外推。
5. **第 5 幕（约 19:30–24:44）黎曼统一视角与科学边界**：1854 年黎曼就职演讲到 2026 年约 172 年（原片称约 170 年）；距离、角度、子空间是统一词汇，但 PCA 空间中的欧氏距离不等于完整黎曼曲率分析。样本来自难治性癫痫患者，结论是观察性相关而非因果。

数字、统计量与出处逐条记在 `references/sources.md`；原片逐字稿校订与时间码见 `references/transcript-reviewed.md`；概念展开见 `references/concepts.md`。

## 五条硬闸门

1. **G1 会话内分解**：平均发放轴 `u = r_pop / ||r_pop||` 与正交子空间 `Q = Null(u^T)` 必须在每个 `session` 内用同时记录的神经元分别计算；不同会话的电极集合不同，禁止把不同会话的神经元拼成一个 N 维向量再算轴。脚本按 `session` 自动分组，若某会话均值向量为零则记为退化会话（全部退化时退出码 3）。
2. **G2 先写边界与方向**：运行前用 `templates/analysis-spec.json` 写 spec，声明每条对照的 `expected`（`lt` / `gt` / `ne`）、`claims`（每条含 `claim_type`、`strength` 与一个或多个对照 id）和 `boundary`。`claim_type` 为 `geometry_change` 的 claim 必须引用覆盖 `full`、`orth`、`parallel` 三种空间、且 type/filter/split_field/a/b/metric 相同的同一效应对照组；`single_contrast` 至少引用一条。`scripts/check_spec.py` 把以下都列为错误：置换次数 < 99、缺少 `expected: "ne"` 阴性对照、悬空引用、重复 id、claim 文本中的任何因果词（含否定句；请改写为「仅相关、不推断机制」等不含因果词的措辞，非因果声明写进 boundary）。
3. **G3 正交子空间优先**：对任何「表征变了」的主张，必须同时报告 `full`、`orth`、`parallel` 三种空间（至少报告 `orth` 与 `parallel` 的对照）。`parallel` 是 1D 标量投影，用来暴露全局增益；`orth` 去掉沿本会话平均发放轴的分量，保留不沿共同模式变化的神经协调结构；注意 orth 不对整体增益缩放不变（把全部神经元放大的纯增益也会放大 orth 距离，比较时需报告范数/角度指标或说明增益影响）。若效应只在 `parallel` 出现，应改写为「整体发放水平变化」，不要称「流形几何改变」。
4. **G4 阴性对照 + 置换检验**：至少写一条 `expected: "ne"` 的对照（例如平行轴对照或 MTL 阴性对照），否则 `check_spec.py` 报错。标签在每个会话内置换并保留组大小，跨会话取均值；比较带 1e-6 的并列容差以吸收 CSV 舍入。B 次置换下，单尾 p 下限为 1/(B+1)（B=400 约 0.0025），双侧 `ne` 的 p 下限为 2/(B+1)（约 0.0050）；不要声称更小的 p。`expected: "ne"` 时 `direction_match` 为 null，另设 `null_consistent`（p >= 0.05 时为 true，仅表示没有反对零假设的证据，不等价于证明等同）。
5. **G5 事实、类比、示意三分离**：论文统计、Transformer 架构参数、几何示意必须用不同措辞标注；禁止「8 个头 = 8 个脑区」「注意力权重解释了大脑」「大脑在跑 softmax」「789 颗同时记录」。报告里保留 spec 的 `boundary` 原文。

## 主流程：五步落地

以下命令在技能根目录运行，Windows PowerShell、cmd 与 Bash 可直接执行；只需要 Python 3.10+ 标准库（本机在 Python 3.13 实测）。

### 第 1 步：写 spec 并做设计闸门

复制 `templates/analysis-spec.json` 改成本地文件（spec 里的 `data` 只作声明记录，实际读取以 CLI 的 `--data` 为准），至少包含 `name`、`data`、`permutations`（>= 99）、`seed`、`contrasts`（至少一条 `expected: "ne"`）、`claims`、`boundary`。正例与反例见 `examples/spec_good.json` 与 `examples/spec_bad_claim.json`。

```bash
python scripts/check_spec.py examples/spec_good.json
python scripts/check_spec.py examples/spec_bad_claim.json
```

正例返回 0（0 errors / 0 warnings）；反例返回 1 并列出 12 条错误（meta_columns 缺失；boundary 缺失与类型校验 2 条；置换次数过低；a/b 相同；非法 expected；重复 id；未知 type；缺少 ne 阴性对照；claim 引用不存在的对照；缺少 claim_type；因果措辞）。

### 第 2 步：准备 CSV

一行 = 一个会话里的一个条件；元数据列写在 spec 的 `meta_columns`，必须包含 `session` 与 `condition`；其余列全部是神经元数值（有限浮点数，不能有 NaN / Inf / 空值）。示例表头：

```text
session,condition,region,stage,role,fixation,rt_group,category,stimulus,n1,...,n12
```

不要把它变成「神经元」列：反应时、准确率、条件均值等条件级变量都应放在元数据或 spec 中，否则会混入平均发放轴与距离计算。加载器会拒绝重复的 `session/condition`、重复列名、非数值、空值和缺失 `session` 列（退出码 2）。

### 第 3 步：运行几何分析

```bash
python scripts/manifold.py analyze --data examples/synthetic_population.csv --spec examples/spec_good.json --out examples/report_good.json --md examples/report_good.md
```

输出 JSON 字段：`contrasts[]`（`status`、`space`、`observed_mean`、`mean_ratio`、`permutation_p`、`direction_match`、`null_consistent`、`n_sessions`、`sessions_used`、`sessions_skipped`、`per_session`）、`boundary` 与 `claims` 原文、`embeddings`（默认 `embedding.scope` 为 session：每个会话一组 PCA 解释方差与坐标；scope 为 pooled 时输出带描述性警告的 `pooled_embedding`）、`degenerate_sessions` 与 `warnings`。退出码：0 至少一条对照可评估；2 输入或 spec 错误；3 数据退化或没有任何对照可评估。

### 第 4 步：Transformer 多头子空间核对

```bash
python scripts/attention_manifold.py analyze --input examples/transformer_demo.json --out examples/transformer_demo_report.json
```

每个头输出注意力矩阵、行和（应为 1）、平均熵、归一化熵、Q/K 有效秩；头与头之间输出 Q 列空间的主角（principal angles，个数为 min(rankA, rankB)：只有两子空间秩相同且所有主角为 0° 才是重合；有一个 0° 只表示共享至少一维；全部为 90° 才是正交。同时输出 q_rank / same_rank）。提供 `positions` 时还输出正弦位置编码的波长阶梯与全部相邻位置余弦相似度（不截断）。用它把「多头子空间」从口号变成可计算的量。

### 第 5 步：按证据写报告

用 `templates/report.md` 的结构：数据与边界 → 轴分解 → 对照结果表 → 逐条 claims → 未验证项。每条结论必须写清对照 id、方向、p_holm（Holm 校正，确证性判据）与原始 p、会话数、阴性对照是否通过；不要写「证明」「导致」。

## 命令、退出码与输出速查

| 命令 | 作用 | 关键退出码 |
|---|---|---|
| `python scripts/check_spec.py <spec>` | 设计闸门：schema、方向、claim 引用、因果措辞 | 0 通过；1 设计违规；2 读不了 JSON |
| `python scripts/manifold.py analyze --data <csv> --spec <json> --out <json> [--md <md>]` | 拆轴 + 几何量 + 置换检验 + PCA | 0 成功；2 输入/spec 错误；3 退化或无对照可评估 |
| `python scripts/attention_manifold.py analyze --input <json> --out <json>` | 多头注意力矩阵、熵、有效秩、主角、位置编码 | 0 成功；2 输入错误；3 退化矩阵（全零列空间） |
| `python scripts/selftest.py` | 294 项单元 + 集成 + CLI 自测 | 0 全过 |
| `python examples/walkthrough.py` | 端到端合成数据演练 | 0 输出 WALKTHROUGH OK |

`manifold.py` 的 CLI 参数：`--data` 数据 CSV；`--spec` spec JSON；`--out` 报告 JSON；`--md` 可选 Markdown 摘要；`--no-embed` 跳过 PCA 嵌入。`--version` 打印版本。

## 反对照与常见误读

- **「平均发放率变了，所以流形变了」**：错。平均发放率对应 `parallel` 轴；必须看 `orth` 是否仍有效应。
- **「单神经元选择性高，所以它是流形的主轴」**：错。原论文报告单神经元选择性与 PCA 前三个主成分贡献没有显著相关；单细胞偏好不等于群体结构。
- **「PCA 图上两团分开了就是证据」**：不够。需要距离/角度统计量、按会话统计和置换检验，还要阴性对照。
- **「789 颗同时记录」**：错。789 是主任务四个脑区、跨 13 次会话的总计数。
- **「4.00° 是阈值 / 360° 是脑内的环」**：错。4.00° 是层级贝叶斯模型中 CCW−CW 的群体对比；360° 是色轮反应量尺。
- **「8 个头就是 8 个脑区」**：错。`h=8` 是 2017 年基础模型的设计选择；注意力权重不是因果解释。
- **「动画里演示了，所以是实测」**：错。原片与课件中的动画/散点/热力图是示意。
- **「在多个会话上做一个全局 PCA 就行」**：不同会话电极集合不同。脚本默认 embedding.scope 为 session，按会话分别做 PCA；pooled 只输出带警告的描述性可视化，不能冒充论文口径。

## 验证与边界

已完成：`python scripts/selftest.py` → `ALL PASS 294/294`（exit 0），覆盖轴分解恒等式、旋转等变、退化数据、坏 CSV、spec 规则（含 claim_type 与因果词绕过）、置换确定性、阴性对照、按会话 PCA 与 pooled 警告、PCA 退化、注意力软最大化、主角（全环境维、不同秩）、小尺度有效秩、位置编码与 CLI 退出码；`python examples/walkthrough.py` → `WALKTHROUGH OK`（exit 0）。

未覆盖：本技能没有在真实人类颅内记录数据上重跑论文分析（数据不可得），所有端到端数值来自合成数据；CSV 要求所有会话共享同一组神经元列，若不同会话的电极集合不同，需先自行对齐到并集或子集（当前加载器不接受空神经元值）；未做 macOS / Linux 实跑，但仅依赖标准库与 UTF-8 文件；置换检验不是因果识别；不同预处理（z-score、试次筛选、时间窗）会改变几何量，必须在报告里写明。

## 文件地图

- `references/concepts.md`：五幕概念与统计量详解（祖母神经元、双轴分解、动态重塑、快慢双机制、多头子空间、黎曼视角）。
- `references/protocol.md`：七步分析规程、指标定义、标准对照表、红旗清单。
- `references/transformer-analogy.md`：脑–Transformer 类比中哪些成立、哪些必须拒绝。
- `references/sources.md`：四篇论文的精确引用、关键统计量与数字台账（2026-12-16 核查）。
- `references/transcript-reviewed.md`：原片逐字稿校订、时间码索引与机器转写错误记录。
- `scripts/manifold.py`：拆轴、几何量、置换检验、PCA 的纯标准库实现。
- `scripts/attention_manifold.py`：多头注意力与位置编码的几何量化。
- `scripts/check_spec.py`：分析设计闸门。
- `scripts/selftest.py`：294 项自测。
- `templates/analysis-spec.json` 与 `templates/report.md`：spec 与报告模板。
- `LICENSE`：MIT 许可。
- `examples/synthetic_population.csv`、`examples/spec_good.json`、`examples/spec_bad_claim.json`、`examples/transformer_demo.json`、`examples/walkthrough.py`、`examples/README.md`：可复现的合成数据、正反例与端到端演练。
