# Jev 式 DecisionModel 快决策与快慢分层（references/decision-model.md）

> 来源与证据边界（延伸设计，原片不含此内容）：
> - NVIDIA Jev 术语页（https://www.nvidia.com/en-us/glossary/jev/）与 aisprint 指南（https://aisprint.com/blog/jev-guide）：Jev 面向"决策而非自由文本"，提供三种类型化原语 Choice / Noul / Score。
> - 媒体报道 Spring AI 2.1 将 Jev 暴露为 DecisionModel，并给出 14 问筛选只挑 3 家候选的示例（https://www.turingcomplete.co.kr/news/articleView.html?idxno=19105）。
> - "单次约 275–310ms"、"单次成本约 $0.000043" 来自上述媒体与博客转述（经项目研究文档整理，2026-12-17 检索），**不是本技能实测数据**，落地前必须以自己的端点压测为准。

## 1. 三种原语

| 原语 | 回答什么 | 输出形态 | 在行为树里的对应节点 | 典型用途 |
|---|---|---|---|---|
| Noul | 是 / 否 | 布尔 | `noul`：yes→Success，no→Failure，可写入 store_as | 是否逃跑、是否接受挑战、是否打断当前动作 |
| Choice | 从给定选项里选一个 | 枚举选项之一 | `choice`：选中项写入黑板 store_as | 选招式、选对话分支、选优先级最高的目标类型 |
| Score | 给候选打分并排序 | 选项→分数映射 | `score`：取最高分，低于 threshold 则 Failure | 威胁度、好感度、候选目标排序、权重化优先级 |

相比"让模型输出一段自由文本再正则解析"，类型化枚举把输出空间限制在白名单内：不会出现解析失败，也不会选中不存在的技能名（选项在生成阶段就写死在节点里，运行时还会检查 picked ∈ options）。

## 2. 为什么不是"把判断都交给大模型"

- **延迟**：转述的 275–310ms 仍然远超一个 tick（10–20Hz 的 AI tick 只有 50–100ms，渲染帧更短）。决策模型不能替代每帧/每 tick 的 Tick 脉冲，只能作为低频评估节点或异步回调。
- **成本**：一次决策看似便宜，但若每个 NPC、每个 tick、每个条件都调用，总量会爆炸。必须按事件与缓存来控制调用次数。
- **确定性**：游戏需要可复现、可调试的行为。纯模型输出会漂移；行为树的结构约束 + 规则回退让系统可控。

## 3. 快路径与慢路径的分工

| 维度 | 快路径：规则 / 缓存 / Jev 式 DecisionModel | 慢路径：LLM Planner / 树编译器 |
|---|---|---|
| 调用时机 | 每逢 tick 评估的条件、Selector 优先级、Utility 打分 | 目标变化、玩家下达新指令、连续失败、记忆反思产出新约束 |
| 频率 | 高（可每 tick 或每 N tick，带缓存） | 低（数十秒到数分钟一次，或纯事件触发） |
| 输出 | 布尔 / 枚举 / 分数 | 整棵或子树 JSON 行为树 |
| 延迟预算 | 同步规则 < 1ms；模型调用必须异步 + 超时 + 回退 | 秒级可接受，但不可阻塞 tick |
| 失败后果 | 直接用确定性规则兜底 | 保留旧树继续跑，记录编译失败 |
| 典型节点 | condition、noul、choice、score | 热插拔的新 root / 新子树 |

热路径优先级：**确定性规则 > 缓存决策 > 异步决策模型（带超时）> 同步等待模型（禁止）**。

## 4. 在行为树里接入 DecisionModel 的模式

```ts
export interface DecisionContext {
  blackboard: Record<string, unknown>;
  tick: number;
}

export interface DecisionProvider {
  // Noul：二选一判断
  noul(question: string, ctx: DecisionContext): Promise<boolean>;
  // Choice：在 options 中选一个
  choice<T extends string>(question: string, options: readonly T[], ctx: DecisionContext): Promise<T>;
  // Score：为每个选项打分
  score<T extends string>(question: string, options: readonly T[], ctx: DecisionContext): Promise<Record<T, number>>;
}
```

异步接入的三条规则：

1. **非阻塞**：节点发起请求后立刻返回 Running，并把 Promise 挂在节点或黑板上；请求完成时写回结果与完成标记，下一次 tick 读取并返回 Success/Failure。
2. **超时预算**：按游戏节奏设预算（例如 120–200ms，需按实测调整）；超时即使用本地规则回退（例如血量阈值直判），并记录超时计数。
3. **缓存与合并**：同一问题在 N 个 tick 内复用结果；候选集合未变化时不重复调用；同一 NPC 的并发决策去重。

```text
tick T   节点发起请求 → 返回 Running（不阻塞其他分支/其他 NPC）
tick T+1 若结果已到 → 写黑板，返回 Success/Failure
         若超时        → 执行确定性回退规则，返回 Success/Failure，记录审计
```

## 5. 运行时护栏（本技能实现）

- **provider 能力声明**：DecisionProvider 通过 supports(kind, tool) 声明支持的 noul/choice/score 工具；hot_swap 构建候选树时逐节点预检，目录里有但 provider 不支持的工具直接 BuildError，旧树保持不变。
- **Score 结果校验**：provider 返回的必须是 dict，覆盖全部 options，每个分数都是 0..1 之间的有限数（拒绝 NaN/Infinity/负数/大于 1/缺失选项/非数值）。违规抛 DecisionError，由 BehaviorTreeRuntime.tick 捕获、记录事件，恢复 last_known_good 与 tick 前黑板快照后返回 Failure。
- **threshold 夹紧**：score 节点的 threshold 运行时被夹紧到 [0, 1]；离线编译器的修复器还会把越界 threshold 改写为合法值。
- **store_as 保护**：结果写入的键禁止使用保留核心黑板键（hp/max_hp/target/target_hp/target_hp_default/has_type_advantage/retreating/last_hit），也不能以下划线开头；score 结果写入如 target_priority，再由 select_target 动作消费切换目标。
- **本地参考实现**：`scripts/bt_runtime.py` 中的 `DecisionProvider` 是同步确定性实现（should_flee / pick_attack_plan / score_target），用于离线 demo 与自测；`scripts/compile_tree.py` 同样完全离线。上线换远端模型时保持同样的接口语义即可。

## 6. 什么时候不该用快决策模型

- 简单阈值比较（hp < 30、距离 < 5m）：直接写 Condition，零延迟零成本。
- 每帧物理与动画状态：绝不放模型。
- 选项固定且权重可由策划手调的 Utility：纯规则更可控，也方便调参。
- 无网络/离线演示环境：使用本技能自带的确定性 DecisionProvider 或规则编译器，保证可复现。

## 7. 失败模式与护栏

| 失败模式 | 护栏 |
|---|---|
| 模型超时 | 节点挂起状态 + 超时定时器，到点切确定性回退 |
| 输出不在选项里 | 节点检查 picked ∈ options，不合法直接 Failure |
| 分数非法/缺失/越界 | Score 运行时校验并抛 DecisionError，tick 捕获后自动回滚旧树 |
| 同一决策反复抖动 | 增加滞回阈值（例如 hp 20 以下撤退、40 以上才取消撤退；本技能示例用 retreating 状态让撤退后转治疗）或缓存 TTL |
| 成本失控 | 记录每次调用次数/时延/回退次数；设置单 NPC 每分钟调用上限 |

## 8. 与 LLM 慢规划的衔接

- 慢规划决定"目标与树结构"，快决策决定"本 tick 在既有结构里怎么选"。
- 慢规划失败或超时时，快决策 + 旧树仍能维持基本行为；这正是分层解耦的价值。
- LLM 编译出的树里可以显式放置 noul / choice / score 节点，让慢规划为快决策圈定选项范围与阈值；离线示例见 `scripts/compile_tree.py`。
