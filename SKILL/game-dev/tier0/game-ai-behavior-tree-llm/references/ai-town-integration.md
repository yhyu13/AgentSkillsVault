# AI 小镇 × 宝可梦道馆馆主：memory / planning 与行为树的结合（references/ai-town-integration.md）

> 来源与证据边界：
> - Generative Agents（arXiv:2304.03442，项目 joonspk-research/generative_agents）提出 memory stream → retrieval → reflection → planning 的智能体架构；AI Town（a16z-infra/ai-town）是其开源重实现，角色在小镇中活动、对话与形成关系。
> - 上述信息经项目研究文档整理（2026-12-17 检索），本文的宝可梦道馆馆主映射、交互流程与 demo 设计全部为**延伸设计**，未在原片中提及。
> - 项目内调研 demo 的离线编译器是**规则编译器**（`scripts/compile_tree.py`：关键词 + 工具目录 + 模板 + 校验 + 一次修复），不是论文算法复现；可切换真实 LLM 端点，但本技能不对真实 LLM 的生成质量或延迟给出未经测量的承诺。

## 1. AI 小镇架构速览

```text
世界事件 / 对话 / 感知
        │ 追加
        ▼
Memory Stream（带时间、重要性、最近访问时间的记忆条目）
        │ retrieval = recency + importance + relevance
        ▼
Reflection（定期把近期记忆总结成更高层判断）
        │
        ▼
Planning（长期目标 → 日程/阶段计划 → 当前行动）
        │
        ▼
执行层：移动、对话、使用物件、发起交互
```

对游戏 NPC 的启示：memory 与 reflection 属于**慢路径**，适合决定"目标、关系、偏好与约束"；每帧/每 tick 的动作闭环仍应交给确定性执行层（行为树 / 状态机），否则记忆检索和生成延迟会直接拖垮交互手感。

## 2. 映射表：AI 小镇概念 ↔ 本技能组件

| AI 小镇 / Generative Agents 概念 | 本技能里的对应物 | 落点 |
|---|---|---|
| Memory Stream | 馆主的记忆摘要（近 N 条互动 + 好感度等标量） | 写入黑板摘要 + 编译器提示词 |
| Retrieval | 选最近/最重要/最相关的若干条记忆 | 热规划前组装 prompt 的检索步骤 |
| Reflection | 定期把互动总结为性格/策略约束（如"玩家连续用火系，调整优先招"） | 产出新的工具参数或重规划触发 |
| Planning | LLM 或离线规则编译器把长期目标与当前情境编译成行为树 JSON | `scripts/compile_tree.py` 或真实 LLM |
| 校验与修复 | validate → 自动修复 1 次 → 再 validate → 安全回退树 | `scripts/validate_bt.py` + `scripts/compile_tree.py` |
| 执行层动作 | 行为树 Tick：响应式 Selector / Sequence / Running / 黑板读写 | `scripts/bt_runtime.py` |
| 角色属性与关系 | 黑板核心键：hp、max_hp、target、target_hp、target_hp_default、has_type_advantage、retreating | initial_state 与工具实现 |
| 工具白名单 | 目录声明的 condition/action/noul/choice/score 工具与参数 min/max | `templates/tool_catalog.json` |
| 日志与可复现性 | 编译审计 audit、逐 tick 轨迹 history、异常与热插拔事件 events | 三层共同记录 |

## 3. 道馆馆主 NPC 结构（关都风味 8 馆主）

项目研究设定的 8 位馆主（小刚、小霞、马志士、莉佳、阿桔、娜姿、夏伯、坂木）各带性格、馆系与目标；每位馆主对应一个独立的 NPC 实例：

```text
GymLeader NPC
├─ Profile        名字、馆系、性格描述、口头禅（进入编译器 prompt，不进 tick）
├─ MemorySummary  最近互动、玩家徽章数、好感度、训练风格（标量/短文本）
├─ Blackboard     核心键 hp / max_hp / target / target_hp / target_hp_default ...
│                 决策键 attack_plan / flee_decision / target_priority ...
├─ DecisionProvider  快路径：规则或 Jev 式 Noul/Choice/Score（supports() 声明能力）
├─ BehaviorTreeRuntime
│   ├─ 当前树 JSON（校验通过，经 hot_swap 原子替换）
│   ├─ last_known_good（上一棵已验证树，rollback() 无参回退）
│   └─ events / history（异常自动回滚记录、逐 tick 轨迹）
└─ AuditLog       编译记录（指令、候选、校验报告、修复明细、采纳/回退）
```

道馆馆主示例树见 `templates/example_tree.json`（CombatAI 扩展版）与 `examples/prompt-to-tree.md` 的示例 2：

- 低血分支：is_low_health → should_flee（未撤退且 hp ≤ 阈值）→ retreat；撤退后 retreating 置真、target 清空、前摇瞬态清理；下一 tick should_flee 为假，落入 heal_self 治疗并清除撤退状态，避免撤退死循环。
- 战斗分支：find_player 门禁（target=null 不攻击）→ score_target（威胁评分写入 target_priority）→ select_target（按各自血量切换目标）→ pick_attack_plan（按属性克制选招）→ attack_player（按 attack_plan 倍率造成差异伤害，带 1 tick 前摇演示 Running）。
- 响应式 Selector：攻击 Running 途中若 hp 暴跌，下 tick 会先重评低血分支并抢占。

## 4. 单页 demo 的交互流程（对照项目 RESEARCH.md 第 4 节）

1. 选择馆主：加载 Profile、MemorySummary、初始黑板与默认树。
2. 输入自然语言指令：例如"有人挑战道馆，优先用相克招式，血量低时换人"。
3. 点击生成行为树：离线规则编译器（`scripts/compile_tree.py --intent "..."`）解析关键词与工具目录生成候选 JSON 并自动校验/修复；或切换到真实 LLM 端点。
4. 展示校验与审计：PASS/FAIL、节点数/深度、工具列表、repairs 明细；失败时保留旧树。
5. 热挂载：校验与 provider 预检通过才替换当前树，保存旧树为 last_known_good，并清空瞬态黑板键。
6. Tick / 自动运行：按固定脉冲驱动，画布高亮当前活动路径与 Running 节点，侧栏显示黑板快照与轨迹日志。
7. 触发变化：血量变化、目标切换、玩家新指令 → 触发重规划或抢占；新树异常时自动回滚旧树并记录事件。

## 5. 记忆如何影响树生成（而不污染 tick）

- 不要把原始记忆流塞进每个 tick：tick 只读黑板标量，且 initial_state 键受限、禁止下划线瞬态键。
- 记忆只进入编译器上下文：检索后的记忆摘要影响 LLM 选哪些工具、阈值取多少、优先级如何排；离线编译器也能按指令关键词调整阈值、伤害与是否撤退。
- 反思（Reflection）可以产出显式的策略更新，例如"玩家队伍克制火系 → 优先选择 quick_attack 或换人策略"，随后生成的新树用 Choice 的 options 顺序或 Score 权重表达。
- 好感度、徽章数等跨会话状态保存在 Blackboard / 存档；决策结果用非保留 store_as（如 target_priority）表达，不直接覆盖 hp/target 等核心键。

## 6. 与 AI Town 重实现的差异与诚实说明

| 方面 | AI Town / Generative Agents | 本项目 demo（延伸设计） |
|---|---|---|
| 范围 | 多角色小镇社会模拟 | 单页教学 demo：8 位馆主 + 行为树可视化 |
| 规划器 | LLM 生成日程与对话 | 离线规则编译器为主，可切真实 LLM |
| 记忆 | memory stream + 检索 + 反思 | 摘要字段与最多若干条近期互动 |
| 实时执行 | 寻路 + 对话循环 | 行为树 tick 脉冲 + 黑板 + 决策节点 + 抢占 |
| 验证 | 学术评估 | 155 项自测断言（含正/负校验、抢占、黑板快照回滚、构造器/rollback_to 校验、历史上限、编译修复） |

如果要进一步贴近 AI Town：把 memory stream 检索与 reflection 作为独立服务放在慢路径，固定输出"策略约束对象"交给编译器；执行层保持不变，这样记忆系统升级不会影响 tick 的确定性。
