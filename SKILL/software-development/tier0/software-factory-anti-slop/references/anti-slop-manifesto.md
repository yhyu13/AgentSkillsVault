# 反 Slop 宣言（Anti-Slop Manifesto）

- **宣言官方链接**：[slopmanifesto.com](https://slopmanifesto.com)
- **发起背景**：由 Dex Horthy（HumanLayer）、Gabe Orlanski（Univ of Wisconsin）及来自 OpenAI、xAI、Factory 的工程实践者于 2026 年底联合发布。

## 核心定义与信条

### 1. 什么是 Slop（劣质充填物）？
> **"Slop is when we put less effort into producing something than we ask the consumer on the other end to spend understanding it."**
> （Slop 是指生产方投入的心力，甚至小于它要求接收方去理解它所耗费的心力。）

在软件工程中，AI 生成 1000 行 PR 或 10 页设计文档的边际成本趋近于零，但由团队成员去逐行排查、审阅与维护的成本依然极其高昂。这种**非对称成本**使得劣质产物在代码库中迅速积聚。

### 2. 使用 AI 不是原罪，推卸责任才是
宣言明确指出：使用 AI 工具本身不会自动让代码变成 Slop。Slop 发生的根本原因在于：**开发者把 AI 的产出直接交付出去，却不为产物的最终质量与维护体验负责。**

### 3. 人类判断（Judgment）的不可替代性
- **Alpha 永远存在于审阅与判断之中**：即使模型能力持续提升，人类可以逐步减少对常规样板代码的逐行阅读，但对系统契约、核心假设、失败边界与整体架构的拍板权决不能放弃。
- **判断力放大器**：软件工厂是一个放大器。你注入了深入的思考与严谨的测试，它放大的是高质量交付；你放弃了思考与验证，它放大出来的便只有海量 Slop。

## 四项落地纪律
1. **交付归我（I Own What I Ship）**：无论使用了何种 Agent，最终代码库出现 Bug 或架构腐化，责任全在提交者。
2. **拒绝盲信绿灯（No Fake Green）**：不能用宽松的单测退出码掩盖坏抽象；测试必须覆盖真实失败边界。
3. **保持系统理解（Maintain Mental Model）**：不提交自己无法在 3 分钟内给队友讲清楚业务意图的代码。
4. **优先做减法（Bias Towards Subtraction）**：优秀的软件工厂应倾向于删代码、收拢抽象，而非无休止地堆叠胶水层。
