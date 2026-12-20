---
name: software-factory-anti-slop
description: 构建与治理无 Slop 软件工厂（Software Factory）的核心方法论与工程护栏：用反向压力（Linter/测试/评审门控）、预期痛苦度公式（Expected Pain = P(Change) × Cost(Change)）、视觉化对齐（Show Me）以及领域不可委派验证，阻断 AI 劣化代码库并守住交付底线。Use when 团队面临 AI 生成代码质量劣化、过度写规格与盲目 Prompt 的权衡、建立软件工厂流水线或为 Agent 配置反向质量护栏。
version: 1.1.0
license: MIT
metadata:
  category: software-development
  tier: "tier0"
  rating: "HIGH"
  entry: scripts/check_slop_pressure.py
---

# 无 Slop 软件工厂（Software Factory Anti-Slop）治理规程

本规程提炼自 HumanLayer 联合创始人兼 CEO Dex Horthy 在 AI Engineer Code Summit 2026 上的里程碑演讲《12-Factor Factories & The War on Slop》及 SlopCodeBench 评测结论。核心目的在于打破「以为模型变强代码库就会自动变好」的技术迷思，为大规模引入编码智能体的工程团队建立**正向驱动与反向制约完全对称的工业级软件生产线**。

---

## 1. 软件工厂的本质与核心矛盾

### 1.1 什么是真正的软件工厂？
软件工厂的概念最早诞生于 1968 年北约工程会议（NATO Software Engineering Conference），它是一套历经半个多世纪工程检验的、将人类意图转化为可靠生产级代码的严密流水线：
```text
需求输入 (Issue Tracker: Linear/Jira) 
   → 编写代码实现 (Engineer / Coding Agent) 
   → 自动化单元测试 & 集成测试 (Automated Test Suite) 
   → Pull Request 提交与代码评审 (Code Review) 
   → CI/CD 静态检查、构建与安全扫描 (Continuous Integration) 
   → 灰度发布与生产运行 (Canary / Production Deployment) 
   → 监控报警、日志审计与故障复盘 (Observability & Pager)
```
当在软件工程中引入 Coding Agent 时，流水线本身的拓扑结构并没有发生根本改变，改变的只是中间「由谁来编写代码」这一独立执行节点（"All you need to do to make this agentic is replace 'someone builds the thing' with 'an agent builds the thing'"）。

### 1.2 正向压力过载与反向压力缺失的结构性危机
- **正向压力（Forward Pressure）**：推动开发任务迅速启动的力量。在 Agent 介入后，正向压力被指数级放大：从需求拆解、报警触发到生成 PR 仅需数分钟。深夜线上报警触发后，工程师在枕边就能看到 Agent 提交的修复 PR。
- **反向压力（Reverse Pressure）**：拦截劣质产物、剔除坏抽象、维护架构健康的约束系统（包含 Linter、强类型约束、集成测试断言、形式化验证与人工架构审查）。
- **破窗危机与 Slop 放大效应**：
  根据 SlopCodeBench 基准评测（详见 [SlopCodeBench 深度分析报告](references/slopcodebench-findings.md)），在多检查点连续演化任务中，当前顶级前沿模型严格通过率仅约 16%（Astra 得分 16.3%，GPT-5.5 得分 15.0%）。
  由于 Agent 具备深度模仿当前代码库风格的内在倾向，一旦代码库中存留了一处坏抽象或局部 Workaround，后续接入的 Agent 会自动将其视为合法既定模式，并以成倍规模进行扩散与仿造，最终导致代码库迅速退化为「不可维护的放射性意面」。

---

## 2. 规划与 Prompt 的权衡：预期痛苦度量化模型

在日常研发中，团队极易在两个极端之间摇摆：
1. **过度规划陷阱**：花 6 个小时编写极其冗长繁琐的详细规格说明（Spec），事后复盘却发现让 Agent 依据两句 Prompt 直接尝试也能达成目标。
2. **过度盲目冲刺**：凭感觉仅下发两句 Prompt 盲目生成，几周后导致系统产生极其复杂的耦合与死锁，被迫耗费数月重构。

### 2.1 预期痛苦度公式（Expected Pain Formulation）
在决定投入多少精力编写前置规划前，必须依据以下公式对任务进行量化评估：

$$\text{Expected Pain} = P(\text{Change}) \times \text{Cost}(\text{Change})$$

- **$P(\text{Change}) \in [0.0, 1.0]$**：该模块或业务逻辑在未来 3-6 个月内被迫修改、扩展或重构的概率。
- **$Cost(\text{Change}) \in [1.0, 10.0]$**：一旦发生变更，该修改波及系统其他模块的耦合程度、迁移代价与重构难度（爆破半径）。

```bash
# 使用随附的预期痛苦度计算器快速核算规划预算
python scripts/expected_pain_calc.py --prob 0.85 --cost 7.5
```

详细的打分标准与分级策略请参考 [预期痛苦度校准指南](references/expected-pain-calibration.md) 及 [规格投入产出比核算单](templates/spec-roi-worksheet.md)。

---

## 3. 四大核心防御规程

### 规程 1：用确定性规则与 Linter 筑牢反向拦截网
- **规则沉淀原则**：将 Agent 反复出现的错误（例如：在 Python 3 中退化使用 Python 2 风格的旧式 `%s` 格式化、滥用异常替代结构化返回、私自引入非必要第三方库）固化为确定性的 Linter 规则和静态分析检查，绝不依赖在 Prompt 窗口中一遍遍手写提示。
- **拒绝形式主义绿灯（No Fake Green）**：单元测试必须具备真实的失败边界和反向断言，严禁自写自测、自欺欺人的平庸绿灯。
- **反向压力自动化检测**：
```bash
# 评估当前代码库的反向质量压力指数
python scripts/check_slop_pressure.py --root .
```

### 规程 2：视觉化对齐（Show Me 原则）
- 拒绝在需求对接阶段向 Agent 或人类评审倾倒动辄几十页的纯文本 Markdown 规格。
- 优先提供**高信息密度的直观视觉产物**：可交互的 HTML 原型、简洁清晰的状态迁移表格、系统数据流向图。
- 实践效果对比与耗时账单详见 [棕地代码重构实战案例](examples/brownfield-refactor-case.json)。

### 规程 3：验证不可委派（Arm the Agent with Testing Sensors）
- **领域不变量的不可外包性**："Nobody can sell you how to test your code"——没有任何通用的外部 SaaS 工具能够替代你对自身业务核心约束与失败边界的深刻理解。
- **为 Agent 配齐自测传感器**：
  1. 提供跨分辨率 Headless 浏览器与截图比对脚本，使 Agent 能直观检视 UI 渲染结果；
  2. 提供针对核心业务 API 的标准 `curl` 探针与端到端集成测试脚本；
  3. 配置轻量级 Feature Flag 灰度实验开关，使 Agent 能在沙箱隔离环境中自主验证新特性的实际表现。

### 规程 4：恪守反 Slop 宣言，守住终极交付责任
- **深刻认知 Slop 的非对称成本结构**：
  根据 [反 Slop 宣言](references/anti-slop-manifesto.md) 的核心信条：
  $$\text{Cost}(\text{Generation}) \to 0, \quad \text{Cost}(\text{Review}) \approx \text{Constant}$$
  Slop 的本质是生产方投入的心力，小于它要求消费方去理解所耗费的心力。
- **人类工程师是最终责任主体**：无论 AI 承担了 10% 还是 90% 的编码工作，交付产物的可维护性、稳定性与业务价值始终由提交者负全责。
- **Alpha 永远存在于人类判断（Judgment）之中**：随着基础模型编写常规代码能力的提升，人类工程师的真正价值在于对架构分层、系统边界、非功能性需求与业务成败的深度判断与审阅把关。

---

## 4. 实施工作流与日常操作清单

工程团队在接手新需求或将改动合并至主分支前，应严格遵循 [反向质量压力配置检查清单](templates/reverse-pressure-checklist.md) 执行以下操作：

```bash
# 第一步：核算当前需求的预期痛苦度，决定规格深度
python scripts/expected_pain_calc.py --prob 0.75 --cost 8.0

# 第二步：对项目仓库运行反向质量压力扫描
python scripts/check_slop_pressure.py --root . --json

# 第三步：使用视觉化对齐模板固化数据流契约
# 查看 templates/spec-roi-worksheet.md 完成前置评估
```

---

## 5. 治理指标与复盘机制

为了持续监控软件工厂的运行健康度，团队应按双周周期追踪以下三项关键指标：
1. **坏模式复发率（Slop Recurrence Rate）**：同一类被 Linter 或测试拦截的不良代码模式在各 Agent 提交中的复发频次。
2. **规划收益比（Spec ROI Ratio）**：高预期痛苦度任务中，前置规划投入时间与后续调试返工节省时间的比值（理想比值 $\ge 1:4$）。
3. **反向压力覆盖率（Reverse Pressure Ratio）**：核心模块中具备确定性 Linter 门控、自测探针与端到端自动化断言的代码占比（目标 $\ge 85\%$）。
