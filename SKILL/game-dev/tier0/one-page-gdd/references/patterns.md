# 七种一页纸版式

每份 `page.json` 的 `pattern` 只能选下面一种。七种版式都来自演讲里展示过的真实页面类型；
字段名与校验规则以本技能的 `scripts/onepage.py` 为准。

| pattern | 回答什么问题 | 演讲里的例子 | 必填字段 |
|---|---|---|---|
| `flow-map` | 玩家/系统按什么顺序推进？在哪里分支或循环？ | Diablo III 普通难度任务流；WoW 任务链；Spore 的 Flow Charts（玩家选择 → 响应） | stages, nodes, edges |
| `zone-map` | 世界里有哪些区域、怎么连、哪里有什么？ | WoW 区域任务地图；辛普森一家春田镇总图；Spore 的 Time + Space 地图部分 | zones |
| `system-diagram` | 系统/模块之间资源与因果怎么流动？ | SimCity / Spore 的城市与模块关系图（Power Plant、Downtown、Industrial、Commercial、Suburbs） | modules, flows |
| `relationship-triangle` | 多个对象/原型在三项取舍上怎么分布？ | Spore 的 Creature Traits 三角；Relationships Between Units 三角 | axes（恰好 3 条）, items |
| `matrix` | 两个维度的组合空间里，每一格是什么？ | Spore 的 Character Class × Faction 表 | rows, cols |
| `storyboard` | 玩家在一段时间里依次经历什么？ | Spore 的 Story Boards（六格游戏循环） | panels |
| `time-space-map` | 什么时间玩家会在什么空间？路线何时打开？ | Spore 的 Time + Space 地图 | phases, zones |

## 选择顺序

1. 如果这一页的主问题是**顺序/推进** → `flow-map`。
2. 如果是**空间/区域/路线** → `zone-map`。
3. 如果是**资源循环/因果网络** → `system-diagram`。
4. 如果是**取舍/原型定位** → `relationship-triangle`。
5. 如果是**两轴组合覆盖** → `matrix`。
6. 如果是**体验随时间变化** → `storyboard`。
7. 如果同时需要**时间轴与地图对齐** → `time-space-map`。

拿不准时先画草图：哪一种版式能用最少的字让读者一眼看懂，就选哪一种。

## 1. flow-map（流程地图）

```json
{
  "pattern": "flow-map",
  "pattern_data": {
    "stages": [{"id": "s1", "label": "接单"}, {"id": "s2", "label": "送达"}],
    "nodes": [
      {"id": "n1", "stage": "s1", "label": "选择委托", "note": "报酬与风险"},
      {"id": "n2", "stage": "s2", "label": "交付信件"}
    ],
    "edges": [{"from": "n1", "to": "n2", "label": "出发"}],
    "start": "n1",
    "goal": "n2",
    "allow_cycles": false
  }
}
```

- 1–6 个 stage（列），2–24 个 node，1–40 条 edge。
- 同一列内节点按数组顺序自上而下排布；列从左到右。
- 不给 `start` 时不做可达性检查；给了 `start`，所有节点必须从起点可达。
- 默认禁止环；确实要表达循环时显式写 `"allow_cycles": true`。
- 每条 edge 不允许自环、不允许重复同一对 from→to。

## 2. zone-map（区域地图）

```json
{
  "pattern": "zone-map",
  "pattern_data": {
    "zones": [
      {"id": "z1", "label": "营地", "x": 0.05, "y": 0.1, "w": 0.35, "h": 0.4},
      {"id": "z2", "label": "港口", "x": 0.5, "y": 0.1, "w": 0.35, "h": 0.4}
    ],
    "routes": [{"from": "z1", "to": "z2", "label": "补给"}],
    "pois": [{"zone": "z1", "label": "存档点"}]
  }
}
```

- `x, y, w, h` 是主图区域内的 0–1 归一化坐标；zone 必须在 [0,1] 内且互不重叠。
- 至少 1 个 zone、最多 12 个；单个 zone 最小 `w >= 0.08, h >= 0.06`。
- `routes` 画成区域中心之间的箭头；`pois` 画在所属 zone 内，不能溢出。
- 区域名最多 18 字；区域太窄会直接报错而不是缩小字号。

## 3. system-diagram（系统关系图）

```json
{
  "pattern": "system-diagram",
  "pattern_data": {
    "modules": [
      {"id": "m1", "label": "顾客", "note": "客流"},
      {"id": "m2", "label": "收入", "note": "现金流"}
    ],
    "flows": [{"from": "m1", "to": "m2", "label": "付费"}],
    "hub": "m2"
  }
}
```

- 2–12 个 module，1–30 条 flow；可指定 `hub` 放中心，其余模块环绕。
- 模块框重叠、溢出画布会报错；模块太多时减少数量或换更大的画布。
- 允许环（经济循环就是环）。

## 4. relationship-triangle（关系三角）

```json
{
  "pattern": "relationship-triangle",
  "pattern_data": {
    "axes": [
      {"label": "攻击", "low": "低威胁", "high": "高爆发"},
      {"label": "防御", "low": "脆皮", "high": "重甲"},
      {"label": "速度", "low": "迟缓", "high": "迅捷"}
    ],
    "items": [
      {"id": "e1", "label": "重甲兵", "scores": [5, 9, 2]},
      {"id": "e2", "label": "游击手", "scores": [6, 3, 9]}
    ]
  }
}
```

- 必须恰好 3 条轴，每条有 label / low / high。
- 每个 item 的 `scores` 是 3 个 0–10 的有限数，且总和 > 0。
- 点的位置 = 三项分数归一化后的重心；两个 item 落点距离 < 16 px 会报错，逼你拉开设计差异。

## 5. matrix（矩阵）

```json
{
  "pattern": "matrix",
  "pattern_data": {
    "rows": ["阵营甲", "阵营乙"],
    "cols": ["战士", "法师"],
    "row_axis": "阵营",
    "col_axis": "职业",
    "cells": [{"row": 0, "col": 0, "text": "正面推进"}]
  }
}
```

- 2–8 行、2–8 列，标签不能重复；cell 的 row/col 是 0 起始整数。
- 同一格只能出现一次；格子文字最多 24 字且必须放得下（超出会报错）。
- 空格是合法的：它表示「这个问题还没回答」。

## 6. storyboard（故事板）

```json
{
  "pattern": "storyboard",
  "pattern_data": {
    "panels": [
      {"title": "醒来", "caption": "玩家在营地醒来，看到远处灯塔的光。", "sketch": "spark"},
      {"title": "接单", "caption": "从两块委托板里选一份，奖励与风险一眼可见。", "sketch": "branch"},
      {"title": "出发", "caption": "在地图上画路线：安全路更慢，捷径更危险。", "sketch": "wave"},
      {"title": "回流", "caption": "带着报酬回营地，升级车辆并解锁新区域。", "sketch": "loop"}
    ]
  }
}
```

- 4–8 格；`sketch` 可选值：`wave`, `loop`, `rise`, `branch`, `spark`, `grid`, `clock`, `box`, `arrow`。
- 4 格用 2×2，5 格及以上用 3 列；caption 最多两行，放不下会报错。

## 7. time-space-map（时间 × 空间）

```json
{
  "pattern": "time-space-map",
  "pattern_data": {
    "phases": [
      {"id": "p1", "label": "启航", "start": 0, "end": 3},
      {"id": "p2", "label": "探索", "start": 3, "end": 8}
    ],
    "events": [{"at": 1, "label": "获得船", "phase": "p1"}],
    "zones": [
      {"id": "z1", "label": "母港", "x": 0.05, "y": 0.1, "w": 0.35, "h": 0.4},
      {"id": "z2", "label": "灯塔", "x": 0.5, "y": 0.1, "w": 0.35, "h": 0.4}
    ],
    "links": [{"from": "z1", "to": "z2", "label": "航线"}]
  }
}
```

- 2–8 个 phase，时间范围 0–999；phase 按 start 排序后不能重叠（可首尾相接）。
- 1–8 个 zone，规则同 zone-map；`links` 画区域间箭头。
- event 的 `at` 必须落在所有 phase 的最小 start 到最大 end 之间；若 event 指定了 `phase`，`at` 还必须落在该 phase 的 `[start, end]` 内。
- 上半部分画时间轴，下半部分画空间地图；同一页对齐「何时」与「何地」。
