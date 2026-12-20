# 行为树核心语义与边界（references/bt-core.md）

> 来源标注：
> - 【原片】BV18BFKzDETh [00:00-01:25] 定义 BTStatus、BTNode、Sequence、Selector、Condition、Action、BTDecorator（RepeatForever、Inverter）；[01:25-02:09] CombatAI 与 setInterval 脉冲。
> - 【延伸设计】带索引续跑的 Running 实现、响应式 Selector 抢占、黑板与保留键、与 FSM/GOAP 的对比、工程坑清单。

## 1. BTStatus：三种返回值的含义

| 状态 | 语义 | 组合节点如何响应 |
|---|---|---|
| Success | 本节点目标已达成 | Sequence 前进到下一个子节点；Selector 立即成功返回 |
| Failure | 本节点无法达成 | Sequence 立即失败返回；Selector 尝试下一个子节点 |
| Running | 进行中，需要后续 tick 继续 | 父节点保持当前子节点索引并向上返回 Running |

Running 是异步动作的关键【原片 00:07-00:21】：动作不需要在一个 tick 内完成，也不阻塞整棵树。

## 2. 节点类型与语义

| 类型 | 角色 | 语义 | Running 行为 |
|---|---|---|---|
| BTNode | 抽象基类 | 只暴露 `tick(): BTStatus`【原片 00:21-00:33】 | 由子类决定 |
| Sequence | 组合（逻辑与） | 子节点依次执行；Failure 立即中断；全部 Success 才 Success【原片 00:33-00:49】 | 记住当前子节点索引，下个 tick 从该子节点继续 |
| Selector | 组合（逻辑或 / 优先级，**响应式**） | 依次尝试；遇 Success 即成功返回；全 Failure 才 Failure【原片 00:49-00:59】 | 记住当前索引；下个 tick 先重评它左侧所有更高优先级子节点，若有 Success/Running 立即抢占并重置被抢占的低优先级子树 |
| Condition | 叶子 | 布尔谓词映射为 Success / Failure【原片 00:59-01:11】 | 不返回 Running |
| Action | 叶子 | 执行行为，可返回 Running 表示跨 tick 进行【原片 00:59-01:11】 | 下次 tick 再次调用同一 Action |
| Inverter | 装饰器 | Success ↔ Failure 互换【原片 01:11-01:25】 | Running 原样透传 |
| RepeatForever | 装饰器 | 每 tick 都驱动子节点，始终返回 Running【原片 01:11-01:25】 | 始终 Running |

关键实现（带索引续跑，延伸设计的工程补全）：

```python
def sequence_tick(children, state, ctx, status_enum):
    while state["current"] < len(children):
        status = children[state["current"]].tick(ctx)
        if status is status_enum.RUNNING:
            return status_enum.RUNNING     # 保留 current，下个 tick 从同一子节点继续
        if status is status_enum.FAILURE:
            state["current"] = 0           # 失败即整体回卷
            return status_enum.FAILURE
        state["current"] += 1
    state["current"] = 0
    return status_enum.SUCCESS
```

### 响应式 Selector（抢占）

```python
if self._current > 0:                       # 上个 tick 停在某个 Running 子节点上
    for index in range(self._current):      # 先重评左侧更高优先级分支
        status = self.children[index].tick(ctx)
        if status is RUNNING:
            self._reset_from(index + 1, ctx)
            self._current = index
            return RUNNING
        if status is SUCCESS:
            self._reset_from(index + 1, ctx)
            self._current = 0
            return SUCCESS
# 左侧都失败后，才继续驱动当前索引及其右侧
```

- 只有左侧 Success/Running 才抢占；左侧 Failure 不会打断当前 Running 子节点。
- 抢占时对低优先级子树调用 `reset(ctx)`，Action 的 reset 钩子会清理该动作的瞬态键（例如 attack_player 清理 `_attack_pending`），保证不会带着半截前摇进入新分支。
- 实测场景见 `scripts/selftest.py`：攻击 Running 中 hp 降到 1，下一 tick 轨迹直接出现 CheckLowHealth Success + Retreat Success，且 AttackPlayer 不再被调用。

## 3. Tick 脉冲、异步 Running 与瞬态

- 原片 [01:52-02:09] 用 `setInterval` 每秒调用一次 `tick()` 作为心跳；现实游戏里通常是固定频率的 AI tick（例如 10–20Hz）或与逻辑帧同步，这是工程惯例，不是原片给出的数字。
- tick 只做"决定 + 推进状态机"，不要在 tick 内 `await` 网络请求或长任务；需要等待外部完成时，Action 返回 Running，由外部事件把黑板标志置位，下一次 tick 再检查。
- 运行时入口（构造与 hot_swap）先跑校验：节点类型白名单、节点数 ≤ 64、深度 ≤ 8、工具与 provider 预检全部通过才会构建。
- 热插拔成功后清理所有下划线前缀瞬态键（`_attack_pending`、`_target_hp_memory` 等）；构造器合并 initial_state 覆盖与 rollback_to(doc) 都先走 validate_tree + 全节点/Provider 预检；tick 抛异常时记录事件（tick_exception）、恢复 last_known_good 并恢复 tick 开始前的黑板深拷贝快照（rolled_back=true 时树与黑板一致），返回 Failure。
- 轨迹历史上限 max_history 默认 500（可配置正整数），超出裁剪最旧记录。

## 4. 常见坑

1. **每 tick 从头遍历子节点**：Running 的子节点被丢弃后重新从第一个子节点开始，导致动作反复重启、副作用重复触发。组合节点必须保存当前子节点索引。
2. **失败/成功后不重置索引**：Selector 成功后索引停在中间，下个 tick 直接返回成功而跳过更高优先级分支。完整结束或失败都要归零。
3. **Selector 遇 Running 不重评高优先级（非响应式）**：低血抢占无法生效——攻击 Running 中 hp 掉到 1 仍继续攻击。必须实现本技能的响应式 Selector。
4. **RepeatForever 返回 Success**：会让外层 Sequence 误以为这一阶段完成并继续推进；RepeatForever 永远只返回 Running。
5. **Inverter 吞掉 Running**：Inverter 只交换 Success/Failure，Running 必须原样透传。
6. **Action 非幂等 / 前摇瞬态残留**：Running 期间每 tick 都会被再次调用；目标消失、Failure、retreat、抢占、热插拔都要清理 `_attack_pending`，否则下次攻击会跳过前摇。
7. **Condition 做昂贵操作**：路径查询、磁盘读取、网络调用不应放在每 tick 的 Condition 里。
8. **恒定真分支造成死循环**：should_flee 若只看 "hp ≤ 阈值"，撤退后 next tick 仍为真会永远撤退。本技能的 should_flee 结合 retreating 状态：retreat 置真、heal_self 清零，因此 hp=15 时 tick1 撤退、tick2 治疗、tick3 因无目标停止攻击。
9. **FindPlayer 被恒真条件挡住**：旧版 LocateOrEngage 先放 Inverter(IsLowHealth) 导致 hp>30 时恒真、FindPlayer 永不执行；正确做法是先确认 target 非空（find_player），target=null 时整条战斗序列失败，不攻击。
10. **没有命名与日志**：每个节点带稳定 name，运行时逐 tick 记录轨迹与异常事件。
11. **决策结果覆盖核心状态**：store_as 禁止写入保留键 hp / max_hp / target / target_hp / target_hp_default / has_type_advantage / retreating / last_hit；Score 结果应写 target_priority 这类非保留键，再由 select_target 动作切换目标。
12. **initial_state 塞错类型或瞬态键**：键必须匹配 `[A-Za-z][A-Za-z0-9_]*`（禁止下划线开头）；hp/max_hp/target_hp/target_hp_default 为有限非负数（max_hp > 0），target 为字符串或 null，布尔键必须为 bool，其余未知键仅允许有限标量。

## 5. 黑板（Blackboard）

- 节点之间只通过黑板共享数据：血量、目标、选择结果、前摇计数等。Condition 只读，Action 读写，决策节点把结果写入 `store_as` 指定的键。
- 核心保留键：`hp`、`max_hp`、`target`、`target_hp`、`target_hp_default`、`has_type_advantage`、`retreating`、`last_hit`。决策节点的 store_as 不得使用这些名字。
- 瞬态键：下划线开头的键（如 `_attack_pending`、`_target_hp_memory`）只存在于本次运行期间；快照与对外的 blackboard.snapshot() 会过滤它们；hot_swap / rollback 会清空它们。
- 按目标记忆血量：select_target 切换目标时把旧目标剩余血量写入 `_target_hp_memory`，新目标恢复自己保存的血量（第一次出现则用 target_hp_default）。这样换目标后伤害落在新目标自己的血量上。
- attack_plan 倍率：attack_player 按黑板 attack_plan 计算伤害——normal_attack 1.0、quick_attack 0.75、type_advantage_attack 1.5；plan 缺省按 normal_attack。

## 6. 与状态机、GOAP、Utility AI、LLM Planner 的边界

| 方案 | 适合什么 | 局限 | 与本技能的关系 |
|---|---|---|---|
| FSM 状态机 | 少量状态、切换明确的小 NPC | 状态一多转移爆炸，难以复用 | 两三个状态时不用上行为树 |
| 行为树 BT | 模块化、可复用、每 tick 可重评估且可抢占的实时执行 | 只回答"当前 tick 做什么" | 本技能的确定性执行层 |
| Utility AI | 连续权重打分、优先级随局势平滑漂移 | 权重需人工调，行为选择难追踪原因 | 可用 Jev Score 节点做简化版 |
| GOAP / HTN | 多步目标拆解与符号规划 | 规划开销与领域建模成本高 | 规划层可产出目标/子树，再交给 BT 执行 |
| LLM Planner | 自然语言指令、离线生成树、失败后重规划、记忆反思 | 延迟与成本高、输出不稳定 | 慢路径，输出必须经校验与修复后热插拔 |

一句话：**BT 管每 tick 的确定执行，LLM 管低频的结构生成，Jev 式快决策管热路径上的结构化判断。**

## 7. 调试清单

- 每个节点都有稳定 name 与 type；每 tick 输出 节点名 + 状态 + 深度；异常写入 runtime.events。
- 观察对象：root 状态、当前 Running 节点、黑板快照变化、抢占是否发生、`_attack_pending` 是否残留。
- 复现性：记录树 JSON、初始黑板、tick 序号与外部事件时间戳；本地示例默认确定性。
