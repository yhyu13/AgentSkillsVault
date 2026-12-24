---
name: game-ai-behavior-tree-llm
version: 1.0.0
license: MIT
description: "游戏 AI 行为树（Behavior Tree）最小内核与 LLM / Jev 式决策模型结合的工程技能：覆盖 BTStatus、Sequence、响应式 Selector 抢占、Decorator、Running 与 Tick 脉冲，工具目录驱动的 LLM 树编译器与离线规则编译器、行为树 JSON Schema 校验器（白名单/参数范围/保留黑板键/initial_state 类型）、Choice/Noul/Score 快决策节点，以及动态重规划、热插拔校验、last_known_good 自动回滚与审计。Use when 用户要编写或评审游戏 NPC 行为树、把自然语言指令编译成可校验的行为树 JSON、或在 AI 小镇 / 宝可梦道馆馆主类 demo 中组合规则快路径与 LLM 慢规划。"
---

# 游戏 AI 行为树 × LLM / Jev 决策模型

一句话分工：**行为树负责每 tick 确定、可检查、可抢占、可打断的执行闭环；LLM 或离线规则编译器负责低频的树生成与重规划；Jev 式 Choice / Noul / Score 负责热路径上的结构化快判断。** 三层通过共享黑板（Blackboard）和一份可校验的 JSON DSL 解耦，并由校验器、编译器审计与运行时回滚兜底。

## 来源与标注规则

- **【原片】** Bilibili BV18BFKzDETh《游戏AI行为树（Behavior Tree）：代码实战》（UP 主：索拉斯的熔炉，156.5 秒；逐字稿由 faster-whisper small 转写）：
  - [00:00-00:33] BTStatus（Success / Failure / Running）与抽象基类 BTNode（tick 是唯一动力源）；
  - [00:33-00:59] Sequence 顺序器（逻辑与）与 Selector 选择器（逻辑或 / 优先级）；
  - [00:59-01:11] Condition 与 Action 叶子节点；
  - [01:11-01:25] 装饰器 RepeatForever（始终 Running）与 Inverter（交换 Success / Failure）；
  - [01:25-01:52] CombatAI 实战树 RepeatForever(Sequence(Selector(Inverter(IsLowHealth), FindPlayer), AttackPlayer))；
  - [01:52-02:09] setInterval 每秒触发一次 Tick 脉冲；
  - [02:09-02:36] 收束观点：引擎可视化编辑器好用，但理解 Tick 与脉冲本质仍然重要。
- **【延伸设计】** 本项目扩展：JSON 树 DSL、工具目录与 LLM 树编译器、离线规则编译器（compile_tree.py）、校验器与自动修复、Jev 式 noul / choice / score 节点、黑板与保留键、响应式 Selector 抢占、逐 tick 轨迹日志、热插拔校验与 last_known_good 自动回滚、tick 异常自动回滚、AI 小镇与道馆馆主映射。**原片不包含任何 LLM / Jev 内容。**
- **【外部报道】** Jev 单次决策约 275–310ms、Spring AI 示例单次约 $0.000043 等数字来自公开媒体与博客转述（详见 references/decision-model.md），不是本技能实测数据。本技能的运行结论仅以下列命令的实际输出为准。

## 什么时候用

**触发信号（Use when）**

- 为游戏 NPC 编写清晰、可复用、支持异步 Running 与运行中抢占的行为逻辑。
- 把自然语言指令或策划描述编译成可校验的行为树 JSON，并允许运行中热替换与失败回退。
- 在同一 NPC 内组合确定性规则、LLM 慢规划、记忆系统与快决策模型（AI 小镇、宝可梦道馆馆主 demo 等）。
- 审查已有行为树或 LLM 生成的树：Running 是否跨 tick 续跑、参数是否越界、是否覆盖核心黑板键、是否越权调用未声明工具、深度与节点数是否失控。

**不适合**

- 只有两三个状态的机关或小怪：直接写 FSM 或 if-else 更省事。
- 连续空间寻路、物理避障、数值最优化：交给专用求解器，行为树只消费结果。
- 团队已使用成熟引擎可视化行为树（如 Unreal Behavior Tree）：把本技能当作语义与 LLM 集成参考，而非替换引擎。

## 交付物地图

| 文件 | 作用 | 来源 |
|---|---|---|
| SKILL.md | 主流程、最小内核代码、规则速查、验收清单 | 原片 + 延伸 |
| references/bt-core.md | 节点语义、响应式 Selector 抢占、Running 续跑、保留键、常见坑、与 FSM / GOAP / Utility 的边界 | 原片 + 延伸 |
| references/llm-tree-compiler.md | 工具目录、JSON DSL、校验规则 R1..R13、提示词模板、自动修复与安全边界 | 延伸设计 |
| references/decision-model.md | Jev Choice / Noul / Score、快慢路径分层、运行时护栏、延迟与成本边界 | 延伸设计 |
| references/ai-town-integration.md | AI 小镇 memory / planning 与道馆馆主 NPC、demo 流程对照 | 延伸设计 |
| scripts/bt_runtime.py | 运行时：入口与构造器 initial_state 校验、响应式 Selector、黑板、快决策、热插拔/rollback_to 校验、last_known_good、tick 异常恢复树+黑板快照、max_history 轨迹上限 | 延伸实现 |
| scripts/validate_bt.py | 校验器 CLI：白名单、节点数/深度上限、工具存在性、参数类型与 min/max、保留键、initial_state 类型、目录自检 | 延伸实现 |
| scripts/compile_tree.py | 离线规则/模板编译器：意图 → 候选树 → validate → 自动修复 1 次 → 再 validate → tree + audit | 延伸实现 |
| scripts/selftest.py | 自测：155 项断言覆盖核心语义、运行时前置校验/抢占/黑板快照回滚/热插拔/历史上限、校验正负例、目录自检、编译器与 CLI | 延伸实现 |
| templates/bt_schema.json | 行为树 JSON Schema（draft 2020-12，与校验器对齐） | 延伸设计 |
| templates/example_tree.json | CombatAI 扩展示例树（15 节点，含低血撤退/治疗循环、目标血量记忆、Noul / Choice / Score） | 延伸设计 |
| templates/tool_catalog.json | 工具目录白名单（含 description、required、default、min/max） | 延伸设计 |
| examples/combat-ai.ts | 原片风格 TypeScript 实现（含 setInterval 脉冲） | 原片 + 工程补全 |
| examples/prompt-to-tree.md | 自然语言到 JSON 树的两个示例、坏输出拦截、真实校验与修复输出 | 延伸设计 |

## 核心流程

### 1. 搭最小 BT 内核：BTStatus 与抽象节点【原片 00:00-00:33】

- 定义只含三个值的状态枚举：Success、Failure 是逻辑终点，Running 是异步动作跨多个 tick 的关键【原片 00:07-00:21】。
- 所有节点继承抽象基类 BTNode，只暴露一个抽象方法 tick()，它是驱动整棵树的唯一动力源【原片 00:21-00:33】。
- 叶子节点不直接互相调用，只读写黑板（Blackboard）共享状态。

```ts
export enum BTStatus { Success = "Success", Failure = "Failure", Running = "Running" }

export abstract class BTNode {
  abstract tick(): BTStatus;
}
```

### 2. Sequence / Selector 与装饰器语义【原片 00:33-01:25】

| 节点 | 语义 | 遇 Running | 遇 Success | 遇 Failure |
|---|---|---|---|---|
| Sequence | 逻辑与，依次执行 | 保留当前子节点索引并返回 Running | 前进到下一个子节点；全部完成则成功并归零 | 立即失败并归零 |
| Selector（响应式） | 逻辑或 / 优先级，从左到右 | 保留当前索引；下个 tick 先重评左侧高优先级分支，有 Success/Running 即抢占并重置低优先级子树 | 立即成功并归零 | 尝试下一个；全部失败则失败并归零 |
| Inverter | 交换 Success / Failure | 原样透传 Running | 返回 Failure | 返回 Success |
| RepeatForever | 持续驱动子节点 | 继续驱动 | 子节点结果被忽略，自身返回 Running | 子节点结果被忽略，自身返回 Running |
| Condition | 布尔谓词映射为 Success / Failure | 不返回 Running | 谓词为真 | 谓词为假 |
| Action | 执行行为，可返回 Running；支持 reset 钩子清理瞬态 | 跨 tick 续跑 | 动作完成 | 动作失败或被阻断 |

**必须做对的两点（延伸补全）**：组合节点要保存 `current` 子节点索引，否则 Running 子节点下个 tick 会从头重跑；Selector 要在续跑前重评左侧更高优先级分支，否则低血抢占失效（实测：攻击 Running 中 hp 降到 1，下一 tick 直接进入低血分支）。

```ts
export class Sequence extends BTNode {
  private current = 0;
  private readonly children: BTNode[];
  constructor(children: BTNode[]) { super(); this.children = children; }
  tick(): BTStatus {
    while (this.current < this.children.length) {
      const status = this.children[this.current].tick();
      if (status === BTStatus.Running) return BTStatus.Running;
      if (status === BTStatus.Failure) { this.current = 0; return BTStatus.Failure; }
      this.current += 1;
    }
    this.current = 0;
    return BTStatus.Success;
  }
}
```

Selector 与它对偶，并增加"current > 0 时先扫描 [0, current) 左侧分支，Success/Running 就 reset 被抢占子树并切换"的逻辑。完整原片风格 TypeScript 实现在 examples/combat-ai.ts。

### 3. async Running 与 Tick 脉冲【原片 00:07-00:21、01:52-02:09】

- tick 内不做 await、不阻塞：需要等待外部完成时，Action 返回 Running；完成条件写进黑板，下个 tick 再检查并返回 Success / Failure。
- 原片用 `setInterval` 每秒调用一次 tick 作为心跳；生产环境通常改为固定频率 AI tick（例如 10–20Hz，属工程惯例）并与渲染插值分离。
- 逐 tick 轨迹（节点名、类型、状态、深度）、异常事件（events）与黑板快照是调试与验收的主要证据。
- 运行时构造与 hot_swap 都会先跑校验；非法树（超深、未知工具、参数越界、保留键 store_as）在入口即被拒绝，CLI 退出码 1。

```text
python scripts/bt_runtime.py --ticks 8
[tick 1] root=Running hp=80 target=rival_trainer target_hp=60.0 attack_plan=type_advantage_attack
[tick 2] root=Running hp=80 target=rival_trainer target_hp=42.0 ... last_hit={'damage': 18.0, 'plan': 'type_advantage_attack'}
[tick 4] root=Running ... target_hp=24.0
[tick 6] root=Running ... target_hp=6.0
[tick 8] root=Running ... target=None target_hp=0.0   # 目标被击倒
```

示例树行为（scripts/selftest.py 逐项断言）：tick 1 用 Score 选目标并用 select_target 切换（旧目标血量存入 _target_hp_memory），Choice 选招 type_advantage_attack，AttackPlayer 前摇返回 Running；tick 2 按 12 × 1.5 = 18 结算伤害；hp=15 时 tick 1 撤退、tick 2 治疗（should_flee 因 retreating 状态变假，不死循环）、tick 3 无目标不攻击。

### 4. 工具目录 + LLM 树编译器 + 校验器 + 自动修复审计【延伸设计】

链路：**工具目录（唯一白名单，含参数 min/max）+ 自然语言指令 → LLM 或离线规则编译器 scripts/compile_tree.py → 候选 JSON 树 → 去围栏解析 → 校验器 → 失败自动修复 1 次再校验 → 热插拔（保存 last_known_good）/ 安全回退树 → 审计 JSON。**

1. 工具目录：templates/tool_catalog.json 为每个 condition / action / noul / choice / score 工具声明 name、kind、description、args（type / required / default / min / max）。加载即自检：缺 description、required 非布尔、default 类型或范围不符、min > max 都会报错。
2. 输出 DSL：节点类型白名单为 sequence、selector、inverter、repeat_forever、condition、action、noul、choice、score；完整 Schema 在 templates/bt_schema.json，完整示例树在 templates/example_tree.json，自然语言示例在 examples/prompt-to-tree.md。
3. 离线编译器命令：

```text
python scripts/compile_tree.py --intent "血量低于30先治疗，遇到目标优先克制招式攻击"
python scripts/compile_tree.py --candidate raw_tree.json --tree-out fixed.json --audit-out audit.json
```

最小合法树示例（可直接通过 templates/tool_catalog.json 校验）：

```json
{
  "schemaVersion": "1.0",
  "id": "guard_patrol_min",
  "created_by": "llm",
  "initial_state": {"hp": 80, "max_hp": 100, "target": "wild_zubat", "target_hp": 40},
  "root": {
    "type": "repeat_forever",
    "child": {
      "type": "selector",
      "children": [
        {
          "type": "sequence",
          "children": [
            {"type": "condition", "tool": "is_low_health", "args": {"threshold": 30}},
            {"type": "action", "tool": "heal_self", "args": {"amount": 30}}
          ]
        },
        {
          "type": "sequence",
          "children": [
            {"type": "condition", "tool": "find_player"},
            {"type": "score", "tool": "score_target", "options": ["wild_zubat", "rival_trainer"], "store_as": "target_priority", "threshold": 0.5},
            {"type": "action", "tool": "select_target", "args": {"source_key": "target_priority"}},
            {"type": "choice", "tool": "pick_attack_plan", "options": ["normal_attack", "quick_attack", "type_advantage_attack"], "store_as": "attack_plan"},
            {"type": "action", "tool": "attack_player", "args": {"damage": 12, "windup_ticks": 1}}
          ]
        }
      ]
    }
  }
}
```

校验器强制规则（与 scripts/validate_bt.py 一一对应，详见 references/llm-tree-compiler.md）：

| 规则 | 内容 |
|---|---|
| 白名单与上限 | 节点类型/字段白名单；工具在目录内且 kind 匹配；节点数 ≤ 64、深度 ≤ 8、子节点 1..16、options 2..12 |
| 参数范围与非有限数 | 参数键必须在声明内、必填参数必须出现、类型正确；按目录 min/max 强制检查（如 windup_ticks 0..10、damage 1..999、amount 1..999、threshold 0..100）；拒绝 NaN / Infinity，超大整数溢出转为校验错误 |
| 文本与必填 | schemaVersion == "1.0"、id 正则、root、tool；name 非空（1..64 节点 / 1..80 顶层）、comment ≤300、description ≤500 |
| 黑板保护 | store_as 与 initial_state 均禁止下划线前缀；store_as 禁止保留核心键 hp / max_hp / target / target_hp / target_hp_default / has_type_advantage / retreating / last_hit |
| initial_state 类型 | 核心键语义类型检查（hp/max_hp/target_hp/target_hp_default 有限非负且 max_hp > 0；target 为 1..64 字符串或 null；布尔键为 bool）；未知键仅允许有限标量 |
| 正则与阈值 | id / store_as / 工具名 / 参数名 / 键名一律 fullmatch，防末尾换行绕过；score.threshold 0..1 有限数 |

```text
python scripts/validate_bt.py templates/example_tree.json
PASS combat_ai_default
  节点数: 15/64  最大深度: 6/8
  节点类型: action=4, choice=1, condition=2, noul=1, repeat_forever=1, score=1, selector=2, sequence=3
  使用工具: attack_player, find_player, heal_self, is_low_health, pick_attack_plan, retreat, score_target, select_target, should_flee
```

自动修复器（compile_tree.py 的 repair_tree）确定性动作：删未知字段/不允许字段/未声明参数；修正 schemaVersion、id、created_by、超长文本；重置非法 initial_state 键（布尔字符串显式解析："true"/"1"→True、"false"/"0"→False、其他非法值回默认值，不用 bool("false") 误转）；把越界数值夹紧到 min/max（如 damage 1000000→999、windup_ticks 1000000→10）；score.threshold 数值字符串转 float 并夹紧 0..1（非数值重置 0.0）；补齐必填参数与 store_as/options；删除保留/非法 store_as；裁剪过深或超量节点；根节点不可修复时替换为安全回退树。意图含"不要攻击/别攻击/禁止攻击/不攻击/避免攻击/no attack"等否定词时，模板编译器避开 attack_player 分支（只生成治疗/撤退等安全树）。审计 audit 记录 first_pass_valid、attempts、repairs、final_valid、fallback_used。提示词模板与安全边界见 references/llm-tree-compiler.md。

### 5. Jev 式 DecisionModel 快决策节点：Choice / Noul / Score【延伸设计】

Jev 面向"决策而非自由文本"，用三种类型化原语替代开放生成（背景与证据边界见 references/decision-model.md）。本技能把它们做成可直接挂在行为树里的叶子节点：

| 节点 | 原语 | 输出与黑板 | 树内语义 |
|---|---|---|---|
| noul | 是 / 否 | 布尔写入 store_as（可选） | 是→Success，否→Failure；should_flee 结合 retreating 状态避免撤退死循环 |
| choice | 多选一 | 选中项写入 store_as | 选中项 ∈ options 才 Success，否则 Failure；pick_attack_plan 选出的 attack_plan 直接决定伤害倍率 |
| score | 评分 | 最高分项与分数表写入 store_as、store_as_scores | 最高分 ≥ threshold 才 Success；运行时校验分数覆盖全部 options 且为 0..1 有限数，违规抛 DecisionError 由 tick 回滚，threshold 夹紧 [0,1] |

快慢分层原则：

- **快路径**（规则 / 缓存 / Jev 式决策）：每 tick 的条件、Selector 优先级、威胁评分；同步规则零延迟，模型调用必须异步、带超时与确定性回退。DecisionProvider 通过 supports(kind, tool) 声明支持的快决策工具，hot_swap 会预检。
- **慢路径**（LLM Planner / 树编译器 / 记忆反思）：只在目标变化、玩家新指令、连续失败、记忆产出新约束时调用，输出结构经校验/修复后热插拔。
- 按公开报道，一次 Jev 式决策约 275–310ms，仍是异步预算，绝不能替代每 tick 的 Tick 脉冲；该数字不是本技能实测值。

### 6. 动态重规划、热插拔与回退【延伸设计】

触发重规划的事件：玩家自然语言新指令、目标变化、连续 N 个 tick 关键分支失败、环境/队伍变化、记忆反思产出新策略约束。

```text
1. 保存旧树快照（tree_doc）
2. 调用编译器生成候选 JSON（compile_tree.py 或 LLM）
3. parse + validate_bt（任何错误 → 自动修复 1 次 → 再校验 → 仍失败则安全回退/保留旧树）
4. hot_swap：先 validate 候选根（同 limits），再构建全部节点（工具与 DecisionProvider 预检）
   —— 任何一步失败抛 BuildError，旧 root / 旧 tree_doc / last_known_good 均不变
5. 成功：上一棵树存入 last_known_good → 清理所有 "_" 前缀瞬态键 → 原子替换 root（保留黑板）
6. tick 捕获异常（含 DecisionError 等）：记录 events → 恢复 last_known_good → 恢复 tick 开始前的黑板深拷贝快照（rolled_back=true 时树与状态一致）→ 返回 Failure
7. 正常 tick 记录轨迹（max_history 默认 500，超出裁剪最旧记录）；需要手工回退时调用 runtime.rollback()（无参）或 rollback_to(doc)（同样先校验 + 全节点预检）
```

```python
runtime = BehaviorTreeRuntime(tree_doc)        # 入口先 validate + provider 预检
runtime.hot_swap(new_root_spec)                # 校验 + 构建候选全节点成功后才替换；失败旧树不变
runtime.rollback()                             # 无参恢复 last_known_good 并清理瞬态键
runtime.rollback_to(previous_doc)              # 先 validate + 构建预检；失败抛 BuildError 且当前状态不变
status = runtime.tick()                        # 异常时回滚树并恢复 tick 前黑板快照，返回 Failure
```

瞬态键约束：`_attack_pending`（攻击前摇）、`_target_hp_memory`（按目标记忆血量）等仅存在于运行期；hot_swap / rollback 统一清理；retreat 与 attack_player 的 Failure / 目标消失路径也会清理 `_attack_pending`。

入口与回退的额外护栏：

- **构造器 initial_state 覆盖**：`BehaviorTreeRuntime(tree_doc, initial_state=override)` 先合并默认 initial_state，再调用与 validate_tree 相同的 `validate_initial_state`（禁止下划线开头键、核心键语义类型、未知键仅有限标量）；非法覆盖（如 hp="oops"、NaN/Infinity、_attack_pending）直接抛 BuildError，不进入黑板。
- **rollback_to(doc)**：先 `validate_tree(doc, catalog)` 再构建全部节点（含工具与 DecisionProvider 预检），全部通过才替换 root；失败抛 BuildError，当前 root / tree_doc / 黑板保持不变。
- **tick 异常快照**：tick 开始前深拷贝黑板；捕获异常时同时恢复 last_known_good 与黑板快照，事件记录 `rolled_back=true` 与 `blackboard_restored=true`，避免动作写脏 hp 后虽回滚树却残留脏状态。
- **轨迹历史上限**：`max_history` 默认 500（必须为正整数），超出后裁剪最旧记录；1000 tick 后 history 只保留最近 500 条。

### 7. 测试与验收清单

必跑命令（在技能目录内执行）：

```text
python scripts/selftest.py
python scripts/validate_bt.py templates/example_tree.json
python scripts/compile_tree.py --intent "血量低于30先治疗，遇到目标优先克制招式攻击"
python scripts/compile_tree.py --help
node --experimental-transform-types examples/combat-ai.ts
```

预期关键输出（本实现实测）：selftest 退出码 0 → `SELFTEST PASS: 155/155 checks passed`；validate 示例树退出码 0 → `PASS combat_ai_default`（15/64、深度 6/8）；compile_tree 输出含 `"final_valid": true` 的 tree+audit JSON。

验收清单：

- [ ] BTStatus 只有 Success / Failure / Running 三态；BTNode 只暴露 tick 入口。
- [ ] Sequence 遇 Failure 立即中断；Selector 遇 Success 或 Running 停止遍历并保存/归零 current；响应式 Selector 在高优先级分支 Success/Running 时抢占并重置低优先级子树。
- [ ] RepeatForever 始终返回 Running；Inverter 只交换 Success 与 Failure，Running 透传。
- [ ] Action 可返回 Running，跨 tick 续跑不重复触发同一副作用；retreat / 攻击失败 / 抢占 / 热插拔 / 回滚都清理 `_attack_pending`。
- [ ] 工具目录声明完整并自检（description/required/default/min/max）；校验器拒绝未知节点类型、未知工具、kind 不匹配、参数越界、NaN/Infinity/溢出、缺必填字段、超节点数/深度、保留 store_as、非法 initial_state、换行绕过。
- [ ] 快决策节点写入非保留键；Score 运行时分数为 0..1 有限数且覆盖全部 options，threshold 夹紧 [0,1]。
- [ ] 构造器 initial_state 覆盖与 rollback_to(doc) 都走完整校验与节点/Provider 预检，非法输入抛 BuildError 且不污染当前状态。
- [ ] hot_swap 校验 + 构建失败时旧树与 last_known_good 不变；成功时保存旧树为 last_known_good 并清理瞬态键；rollback() 无参恢复；tick 异常同时恢复树与 tick 前黑板快照并返回 Failure。
- [ ] max_history 默认 500 并裁剪最旧记录；compile_tree 对布尔字符串、threshold 字符串和"不要攻击"类否定意图处理正确。
- [ ] 示例树：hp=15 时撤退→治疗不循环；target=null 不攻击；攻击 Running 中 hp 降到 1 下一 tick 抢占；attack_plan 造成差异伤害（normal 1.0 / quick 0.75 / type_advantage 1.5）；换目标各自血量互不污染。
- [ ] compile_tree 失败自动修复 1 次并再校验，输出 tree + audit JSON；结构不可修复时给出安全回退树；最小目录也能降级生成合法树。

## 规则速查表（validator 拒绝示例）

| 输入 | 校验结果 |
|---|---|
| 深度 9 的树 / 节点数超过 64 | 校验失败；bt_runtime CLI 与 BehaviorTreeRuntime 入口同样拒绝（退出码 1 / BuildError） |
| windup_ticks = 1000000 | 参数大于上限 10 被拒绝；修复器夹紧为 10 |
| damage = NaN / Infinity / 10 的 400 次方 | 数值非法（非有限数 / 整数溢出）被拒绝 |
| initial_state: {"hp": "oops"} 或 {"_attack_pending": 1} | 核心键语义类型错误 / 键以下划线开头被拒绝 |
| score store_as = "hp" / "target" | 保留的核心黑板键，禁止决策节点覆盖 |
| store_as / id 末尾带换行 | fullmatch 失败被拒绝 |
| 目录中 ghost_noul 通过 validator 但 provider 不支持 | validator 通过；hot_swap 预检 BuildError，旧树不变 |
| score provider 返回 inf / 1.5 / 缺选项 | tick 内 DecisionError → 恢复 last_known_good 与 tick 前黑板快照，返回 Failure |
| BehaviorTreeRuntime(..., initial_state={"hp": "oops"} / NaN / {"_attack_pending": 1}) | 构造器合并后校验抛 BuildError；合法覆盖（如 hp=15）正常生效 |
| rollback_to(含 store_as="hp" 或 provider 不支持工具) | 先校验 + 构建预检，抛 BuildError，当前 root / 黑板不变 |
| 动作写 hp=7 后抛异常 | 自动回滚 last_known_good 且黑板恢复为 tick 前快照，事件 blackboard_restored=true |
| 1000 tick 轨迹 | history 上限 max_history=500，只保留最近 500 条 |

## 常见坑速查

- **Running 后不保留子节点索引**：动作每个 tick 重启。组合节点必须持有 current。
- **Selector 不重评高优先级**：非响应式选择器会让低血抢占失效；必须实现响应式抢占并在抢占时 reset 低优先级子树。
- **完成后不归零索引**：Selector 停在中间会吃掉高优先级分支。
- **RepeatForever 返回 Success**：父 Sequence 会误以为阶段完成并继续推进。
- **Inverter 把 Running 当 Failure**：异步动作被错误取消。
- **Action 副作用重入与瞬态残留**：Running 期间每 tick 都被调用；扣血、发消息只应在完成步骤执行一次；目标消失、Failure、retreat、抢占、热插拔、回滚都要清理 `_attack_pending`。
- **恒定真分支死循环**：should_flee 结合 retreating 状态；撤退后下一 tick 转治疗。
- **Inverter(IsLowHealth) 挡住 FindPlayer**：战斗序列先放 find_player 门禁；target=null 不进入评分/攻击。
- **store_as 覆盖核心键**：决策结果用 target_priority / attack_plan 等非保留键，再由动作消费（如 select_target）。
- **initial_state 塞错类型或瞬态键**：只允许字母开头键与有限标量，核心键类型严格；hot_swap 自动清理瞬态键。
- **每 tick 调用 LLM**：成本与延迟双爆；LLM 只在事件触发时编译树。
- **参数无上限**：windup_ticks=1000000 会长期 Running；工具目录必须声明 min/max，校验器强制检查。

更完整的语义、工程坑与 FSM / GOAP / Utility 边界见 references/bt-core.md。

## 不推荐的做法

- 让 LLM 直接输出可执行脚本替代 JSON 树：无法白名单化、无法回放、风险不可控。
- 在 tick 内同步等待决策模型返回：直接违反每 tick 预算；必须异步返回 Running + 超时回退。
- 在运行时入口与 hot_swap 跳过校验直接替换节点：必须 validate + 全节点构建预检通过后才原子替换，失败保留旧树与 last_known_good。
- 用超大深度的手写树解决长程规划：交给分层（内存/反思 → LLM/离线编译 → BT 执行）。

## 参考与示例

- 节点语义与边界：references/bt-core.md
- 编译器、Schema、校验与安全：references/llm-tree-compiler.md
- Jev 快决策与快慢分层：references/decision-model.md
- AI 小镇与道馆馆主对接：references/ai-town-integration.md
- 自然语言到树的真实示例：examples/prompt-to-tree.md
- 原片风格 TypeScript：examples/combat-ai.ts
- 可运行运行时、校验器、编译器与自测：scripts/bt_runtime.py、scripts/validate_bt.py、scripts/compile_tree.py、scripts/selftest.py
- 模板与 Schema：templates/example_tree.json、templates/tool_catalog.json、templates/bt_schema.json
