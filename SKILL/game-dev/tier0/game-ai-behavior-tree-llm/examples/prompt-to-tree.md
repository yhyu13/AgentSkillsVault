# 从自然语言到行为树 JSON：示例、校验输出与自动修复

> 来源说明：本文全部为**延伸设计**（原片 BV18BFKzDETh 只讲最小内核，不含 LLM 编译）。
> 下面三份 JSON 已用本技能自带的 `scripts/validate_bt.py` 实际运行校验，
> 校验输出为最新实现原样捕获的 stdout（工具目录固定为 `templates/tool_catalog.json`）。

编译器流程：自然语言指令 + 工具目录 → LLM 或离线规则编译器（`scripts/compile_tree.py`）→ JSON 树 → 去掉 Markdown 围栏 → `validate_bt.py` 校验 → 通过则热插拔；失败则自动修复 1 次（删非法字段、夹紧参数范围、补默认、清理 initial_state）→ 再校验；仍失败则使用安全回退树并审计。

---

## 示例 1：野怪巡逻（只用 Sequence / Selector / Condition / Action）

**输入指令**

> 野怪巡逻：血量低于 30 先治疗；发现目标就攻击；两个分支都不成立时待机。

**生成的树 JSON**

```json
{
  "schemaVersion": "1.0",
  "id": "wild_patrol_basic",
  "name": "WildPatrol",
  "description": "血量低于 30 先治疗；有目标就攻击；两个分支都不成立时待机（RepeatForever 仍返回 Running）。",
  "created_by": "llm",
  "initial_state": {
    "hp": 80,
    "max_hp": 100,
    "target": "wild_zubat",
    "target_hp": 40
  },
  "root": {
    "type": "repeat_forever",
    "name": "PatrolLoop",
    "child": {
      "type": "selector",
      "name": "PatrolPriorities",
      "children": [
        {
          "type": "sequence",
          "name": "EmergencyHeal",
          "children": [
            {"type": "condition", "name": "LowHealth", "tool": "is_low_health", "args": {"threshold": 30}},
            {"type": "action", "name": "Heal", "tool": "heal_self", "args": {"amount": 30}}
          ]
        },
        {
          "type": "sequence",
          "name": "Engage",
          "children": [
            {"type": "condition", "name": "HasTarget", "tool": "find_player"},
            {"type": "action", "name": "Strike", "tool": "attack_player", "args": {"damage": 10, "windup_ticks": 0}}
          ]
        }
      ]
    }
  }
}
```

**校验输出**（`python scripts/validate_bt.py tree_a.json`，退出码 0）

```text
PASS wild_patrol_basic
  节点数: 8/64  最大深度: 4/8
  节点类型: action=2, condition=2, repeat_forever=1, selector=1, sequence=2
  使用工具: attack_player, find_player, heal_self, is_low_health
```

要点：Selector 的两个分支都 Failure 时，RepeatForever 仍返回 Running，相当于原地待机。find_player 只检查当前目标是否存在，target 为空时不会攻击。

---

## 示例 2：道馆馆主（低血撤退/治疗 + Noul / Score / Choice + 目标切换）

**输入指令**

> 道馆馆主对战：血量低于 25 时，能撤就撤，否则治疗（撤退后下一 tick 治疗，不能一直撤退）；有目标时用 Score 挑威胁最高的目标并同步目标血量，再用 Choice 按属性克制选招，最后攻击。

**生成的树 JSON**

```json
{
  "schemaVersion": "1.0",
  "id": "gym_leader_type_advantage",
  "name": "GymLeaderBattle",
  "description": "低血时用 Noul 判断撤退（撤退后状态切换为治疗，避免死循环）；有目标时才用 Score 挑威胁最高的目标、select_target 切换并同步各自血量、Choice 按克制选招、AttackPlayer 按 attack_plan 造成差异伤害。",
  "created_by": "llm",
  "initial_state": {
    "hp": 90,
    "max_hp": 120,
    "target": "wild_zubat",
    "target_hp": 70,
    "target_hp_default": 65,
    "has_type_advantage": true
  },
  "root": {
    "type": "repeat_forever",
    "name": "GymLoop",
    "child": {
      "type": "selector",
      "name": "GymPriorities",
      "children": [
        {
          "type": "sequence",
          "name": "LowHealthPlan",
          "children": [
            {"type": "condition", "name": "CheckLowHealth", "tool": "is_low_health", "args": {"threshold": 25}},
            {
              "type": "selector",
              "name": "FleeOrHeal",
              "children": [
                {
                  "type": "sequence",
                  "name": "FleeBranch",
                  "children": [
                    {
                      "type": "noul",
                      "name": "ShouldFlee",
                      "tool": "should_flee",
                      "args": {"flee_threshold": 25},
                      "store_as": "flee_decision"
                    },
                    {"type": "action", "name": "Retreat", "tool": "retreat"}
                  ]
                },
                {"type": "action", "name": "HealSelf", "tool": "heal_self", "args": {"amount": 35}}
              ]
            }
          ]
        },
        {
          "type": "sequence",
          "name": "BattlePlan",
          "children": [
            {"type": "condition", "name": "FindPlayer", "tool": "find_player"},
            {
              "type": "score",
              "name": "ChooseTarget",
              "tool": "score_target",
              "options": ["wild_zubat", "rival_trainer"],
              "store_as": "target_priority",
              "threshold": 0.5
            },
            {
              "type": "action",
              "name": "SelectTarget",
              "tool": "select_target",
              "args": {"source_key": "target_priority"}
            },
            {
              "type": "choice",
              "name": "PickAttackPlan",
              "tool": "pick_attack_plan",
              "options": ["normal_attack", "quick_attack", "type_advantage_attack"],
              "store_as": "attack_plan"
            },
            {
              "type": "action",
              "name": "AttackPlayer",
              "tool": "attack_player",
              "args": {"damage": 15, "windup_ticks": 1}
            }
          ]
        }
      ]
    }
  }
}
```

**校验输出**（退出码 0）

```text
PASS gym_leader_type_advantage
  节点数: 15/64  最大深度: 6/8
  节点类型: action=4, choice=1, condition=2, noul=1, repeat_forever=1, score=1, selector=2, sequence=3
  使用工具: attack_player, find_player, heal_self, is_low_health, pick_attack_plan, retreat, score_target, select_target, should_flee
```

**运行输出摘要**（`python scripts/bt_runtime.py --tree tree_b.json --ticks 4`）

```text
[tick 1] root=Running hp=90 target=rival_trainer target_hp=65.0 attack_plan=type_advantage_attack
[tick 2] root=Running hp=90 target=rival_trainer target_hp=42.5 attack_plan=type_advantage_attack last_hit={'tick': 2, 'target': 'rival_trainer', 'damage': 22.5, 'plan': 'type_advantage_attack'}
[tick 3] root=Running hp=90 target=rival_trainer target_hp=42.5 attack_plan=type_advantage_attack last_hit={'tick': 2, ...}
[tick 4] root=Running hp=90 target=rival_trainer target_hp=20.0 attack_plan=type_advantage_attack last_hit={'tick': 4, 'target': 'rival_trainer', 'damage': 22.5, ...}
```

逻辑要点：

- **低血不锁死**：should_flee 只在"未处于撤退状态且 hp <= flee_threshold"时为真；retreat 会把 retreating 置真并清空目标，下一 tick should_flee 变假，自然落入 HealSelf（治疗顺带清除 retreating）。hp=15 时一手撤退、二手治疗，不会 4 tick 死循环。
- **FindPlayer 门禁**：组合包里先去掉了恒真的 Inverter(IsLowHealth)；target=null 时 find_player 失败，整条战斗序列中断，不会攻击也不锁目标。
- **目标血量独立**：score 结果写入非保留键 target_priority，select_target 切换时把旧目标血量存进瞬态表 _target_hp_memory，新目标按各自血量恢复（首次使用 target_hp_default）。所以这里从 wild_zubat(70) 切到 rival_trainer 后是 65，而不是继承 70。
- **attack_plan 生效**：攻击伤害 = damage × 倍率（normal_attack 1.0、quick_attack 0.75、type_advantage_attack 1.5），15 × 1.5 = 22.5。
- **响应式抢占**：战斗中途 hp 暴跌到 25 以下（与例 2 的 is_low_health 阈值 25 一致）时，Selector 在下一 tick 会先重评左侧低血分支并抢占正在 Running 的攻击。

注意：`initial_state` 只允许 `[A-Za-z][A-Za-z0-9_]*` 键与有限标量，核心键（hp / max_hp / target / target_hp / target_hp_default / has_type_advantage / retreating）有严格类型；下划线开头的瞬态键禁止写入 initial_state，也不允许作为 store_as。

---

## 示例 3：不合格的 LLM 输出与校验器拦截

```json
{
  "schemaVersion": "1.0",
  "id": "bad_llm_output",
  "created_by": "llm",
  "initial_state": {"hp": "oops", "_attack_pending": 1},
  "root": {
    "type": "selector",
    "children": [
      {"type": "action", "name": "UnknownMove", "tool": "use_earthquake"},
      {"type": "choice", "name": "UnsafeChoice", "tool": "pick_attack_plan", "options": ["thunderbolt"]},
      {"type": "action", "name": "BadAttack", "tool": "attack_player", "args": {"damage": "heavy", "power": 9}},
      {"type": "action", "name": "TooLongWindup", "tool": "attack_player", "args": {"damage": 12, "windup_ticks": 1000000}},
      {"type": "inverter", "name": "NoChild"},
      {"type": "parallel", "name": "UnsupportedComposite"},
      {"type": "noul", "name": "WrongKind", "tool": "pick_attack_plan", "store_as": "x"},
      {"type": "score", "name": "ReservedKey", "tool": "score_target", "options": ["wild_zubat", "rival_trainer"], "store_as": "hp", "threshold": 2}
    ]
  }
}
```

**校验输出**（退出码 1）

```text
FAIL bad_llm_output
  节点数: 9/64  最大深度: 2/8
  节点类型: action=3, choice=1, inverter=1, noul=1, score=1, selector=1
  使用工具: attack_player, pick_attack_plan, score_target
  错误 (13):
    - $: initial_state.hp 值 'oops' 不符合核心键语义类型（nonneg_number）
    - $: initial_state 的键 '_attack_pending' 非法（禁止下划线开头，须匹配 ^[A-Za-z][A-Za-z0-9_]*$）
    - $.root.children[0]: 工具 'use_earthquake' 不在工具目录白名单内
    - $.root.children[1]: choice 缺少必填字段 'store_as'（小写蛇形，写入黑板）
    - $.root.children[1]: options 数量须在 2..12 之间，当前 1
    - $.root.children[2]: 工具 'attack_player' 未声明参数 'power'
    - $.root.children[2]: 参数 'damage' 类型应为 number
    - $.root.children[3]: 参数 'windup_ticks' = 1000000 大于上限 10
    - $.root.children[4]: inverter 需要单个 child 节点对象
    - $.root.children[5]: 节点类型 'parallel' 不在白名单内（允许: sequence, selector, inverter, repeat_forever, condition, action, noul, choice, score）
    - $.root.children[6]: 工具 'pick_attack_plan' 的 kind 是 'choice'，noul 节点需要 'noul'
    - $.root.children[7]: store_as 'hp' 是保留的核心黑板键，禁止决策节点覆盖
    - $.root.children[7]: threshold 必须在 0..1 之间，当前 2
```

## 自动修复示例（compile_tree.py）

把带缺陷的候选交给离线编译器（`python scripts/compile_tree.py --candidate tree_faulty.json --tree-out fixed.json --audit-out audit.json`），它会删非法字段、夹紧参数范围、修正保留键与 initial_state、补默认选项，然后再校验一次。真实审计节选：

```json
{
  "source": "candidate",
  "first_pass_valid": false,
  "final_valid": true,
  "attempts": [
    {"stage": "initial_validate", "ok": false},
    {"stage": "repair_validate", "ok": true, "errors": []}
  ],
  "repairs": [
    "删除未知顶层字段 'notes'",
    "id 非法或缺失，重新生成 repaired_7de33543",
    "initial_state.hp 非法('oops')，重置为默认值 100",
    "删除非法 initial_state 键: '_attack_pending'",
    "score store_as 'hp' 非法或为保留键，改为 'decision_result'",
    "score threshold 9 夹紧为 1.0",
    "choice 补齐默认选项 option_1",
    "删除未知节点字段 'priority'",
    "工具 attack_player 删除未声明参数 'power'",
    "工具 attack_player 参数 damage 由 1000000 修正为 999.0",
    "工具 attack_player 参数 windup_ticks 由 1000000 修正为 10"
  ]
}
```
