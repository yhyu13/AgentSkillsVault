---
name: one-page-gdd
description: |
  Turn a game concept, system, level, or progression into a single-page visual Game Design
  Document (One-Page GDD) following Stone Librande's One-Page Designs method: pick one of
  seven page patterns, write a checked JSON spec, validate it, render print-ready SVG/HTML,
  and audit it for text budget and completeness. Use when the user asks for a one-page GDD,
  one-page design document, 一页纸设计文档, 一页纸游戏设计, "把设计压缩成一页", or wants to
  create a one-page visual companion that distills a text design bible or wiki. Do not use for multi-page text
  GDDs, technical design docs, postmortems, or live wikis.
version: 2026.12.18
license: MIT
metadata:
  category: game-dev
  source: Stone Librande, "One-Page Designs", GDC 2010 (video BV1kpW368Ejj)
  outputs: json, svg, html, pdf_via_browser_print
  entry: scripts/validate_page.py
  verified_on: windows / python 3.13
---

# One-Page GDD

把游戏设计压缩成**一页纸**：一份可校验的 JSON 规格，经硬闸门检查后渲染成可打印、可批注的矢量 SVG/HTML。
方法来自 Stone Librande（EA/Maxis 创意总监）的 GDC 2010 演讲 *One-Page Designs*：
设计圣经没人读、Wiki 藏关系、屏幕视口限制表达，而一页纸把设计本身画出来，让团队一眼看懂并直接批注。
完整方法见 [references/method.md](references/method.md)，版式与字段见 [references/patterns.md](references/patterns.md)。

## 什么时候用

- 用户要「一页纸 GDD / One-Page GDD / 一页纸设计文档 / 一页纸游戏设计」。
- 用户想把流程、区域地图、系统循环、原型取舍、职业矩阵、故事板或时间×空间画成一页。
- 用户有一堆文字 GDD/Wiki，想提炼成一张团队能直接看的图。

不用于：多页文字 GDD、技术设计文档（TDD）、复盘、数值平衡表、需要持续协作编辑的 Wiki。

## 工作流

1. **定一个问题**：这页给谁看？看完能做什么决定？只覆盖一个系统、一条循环或一张地图。
2. **选版式**：从七种 `pattern` 中选一个（不要混用两个主版式）：
   `flow-map`、`zone-map`、`system-diagram`、`relationship-triangle`、`matrix`、`storyboard`、`time-space-map`。
3. **写规格**：从 [templates/one-page-gdd.template.json](templates/one-page-gdd.template.json) 复制，
   或参考 [examples/demo.json](examples/demo.json) 与其余六个 pattern 示例。
4. **过校验闸门**：运行 `validate_page.py`，修到退出码 0。
5. **渲染**：输出 SVG 与 HTML；PDF 由浏览器打印 HTML 得到（本技能不直接生成 PDF 文件），也可直接看 HTML。
6. **审计与迭代**：运行 `audit_page.py` 检查文本预算、图例与版本日期；打印出来请团队批注，更新 `meta.version` 与 `meta.date`。

## 快速开始

```bash
# 1) 校验：退出码 0 合法 / 1 契约错误 / 2 文件或 JSON 读不了
python scripts/validate_page.py examples/demo.json

# 2) 渲染 SVG 与可打印 HTML
python scripts/render_page.py examples/demo.json --svg out/demo.svg --html out/demo.html

# 3) 沟通卫生审计（文本预算、图例、版本日期）
python scripts/audit_page.py examples/demo.json

# 4) 运行全部单元测试与示例冒烟
python scripts/selfcheck.py
```

Python 3.9+，只用标准库，不需要网络或第三方包。Windows 控制台如出现中文乱码，先设置
`PYTHONUTF8=1` 与 `PYTHONIOENCODING=utf-8`。

## page.json 最小结构

```json
{
  "schema_version": 1,
  "meta": {"title": "游戏名 · 页面主题", "version": "1.0", "date": "2026-12-18"},
  "canvas": {"width": 1600, "height": 900, "margin": 44},
  "palette": {
    "ink": "#1B1F24", "muted": "#5B6470", "accent": "#B23A26", "line": "#3C4652",
    "background": "#FFFFFF", "fills": ["#EAF2F7", "#F7EBDD", "#E7F1E4"]
  },
  "title": "一页纸标题：这页回答什么问题",
  "subtitle": "一句话说明读者是谁、看完能决定什么",
  "sidebar": {"heading": "设计支柱", "bullets": ["要点一", "要点二"]},
  "description": "用两到三句话说明主线与不覆盖范围。",
  "notes": ["版本说明或待确认假设"],
  "legend": [{"label": "流程节点", "shape": "square"}],
  "pattern": "flow-map",
  "pattern_data": {
    "stages": [{"id": "s1", "label": "开始"}, {"id": "s2", "label": "结束"}],
    "nodes": [{"id": "n1", "stage": "s1", "label": "接单"}, {"id": "n2", "stage": "s2", "label": "送达"}],
    "edges": [{"from": "n1", "to": "n2"}],
    "start": "n1",
    "goal": "n2"
  }
}
```

页面骨架固定为：页眉（标题/副标题/版本日期/来源）、左侧栏（支柱 + 图例）、主图（所选版式）、
页脚（说明 + 备注）。版式规则与七种 `pattern_data` 的完整字段见 [references/patterns.md](references/patterns.md)，
排版细节见 [references/layout-craft.md](references/layout-craft.md)。

## 七种版式速查

| pattern | 用在哪 | 演讲案例 |
|---|---|---|
| `flow-map` | 流程、任务链、阶段推进、分支与循环 | Diablo III 任务流程图；WoW 任务链；Spore Flow Charts |
| `zone-map` | 世界/关卡区域、路线、兴趣点 | WoW 区域地图；辛普森春田镇总图 |
| `system-diagram` | 资源循环、模块因果网络 | SimCity / Spore 城市系统关系图 |
| `relationship-triangle` | 三轴取舍、敌人/单位原型定位 | Spore Creature Traits；Relationships Between Units |
| `matrix` | 两维组合空间（职业×阵营等） | Spore Character Class × Faction 表 |
| `storyboard` | 玩家一段时间内的体验顺序 | Spore Story Boards 六格 |
| `time-space-map` | 时间轴与空间地图对齐 | Spore Time + Space |

示例规格：[examples/demo.json](examples/demo.json)、
[examples/pattern-zone-map.json](examples/pattern-zone-map.json)、
[examples/pattern-system-diagram.json](examples/pattern-system-diagram.json)、
[examples/pattern-relationship-triangle.json](examples/pattern-relationship-triangle.json)、
[examples/pattern-matrix.json](examples/pattern-matrix.json)、
[examples/pattern-storyboard.json](examples/pattern-storyboard.json)、
[examples/pattern-time-space-map.json](examples/pattern-time-space-map.json)。

## 硬闸门检查什么

`validate_page.py` 与 `onepage.py` 在渲染前检查：

- 元数据：`schema_version`、真实日期、版本、必填/未知字段、控制字符。
- 画布与配色：横向画布、边距、`#RRGGBB`、正文对比度 ≥ 4.5:1、次要/强调色 ≥ 3:1。
- 几何：文字放不进框、元素溢出主图区、zone 重叠或越界、模块框重叠、三角落点过近。
- 关系：未知端点、自环、重复边、不可达节点、未声明环、phase 时间重叠、event 越界。
- 输出：`render_page.py` 先校验再原子写入；非法规格不会留下半成品文件。

`audit_page.py` 额外做启发式沟通检查：副标题是否非空（只检查存在，不判断是否真的「一页一问」）、可见文本是否 ≤ 900 字
（>1400 字判 FAIL，回到「设计圣经」）、符号版式是否有图例、版本与日期是否齐全。
它只检查页面卫生，不判断设计好坏。

## 常见失败与修正

- **放不下**：不要缩小字号；把细节移到 `sidebar` / `notes`，或拆成两页。
- **节点太多 / 模块重叠**：减少实体或换更大的画布（如 1920×1080），不要靠压字硬塞。
- **flow-map 报环**：确认是否真的循环；是则显式写 `"allow_cycles": true`，否则删掉回边。
- **flow-map 报不可达**：从 `start` 出发有孤岛节点；补边或删掉不参与主问题的节点。
- **对比度不足**：换更深的 `ink` 或更浅的 `background`，校验器按 WCAG 公式计算。
- **日期不真实**：`meta.date` 必须是 `YYYY-MM-DD` 且真实存在；打印前更新。

更多失败模式与检查边界见 [references/failure-modes.md](references/failure-modes.md)。
来源、时间码与「演讲原话 vs 本技能新增」的区分见 [references/evidence.md](references/evidence.md)。

## 自测与验收

```bash
python scripts/selfcheck.py
```

`selfcheck.py` 运行 [tests/test_onepage.py](tests/test_onepage.py) 的全部单元测试（契约、七种版式、
负例、渲染与 CLI 退出码），并校验、渲染全部示例。交付前至少确认：`selfcheck.py` 退出码 0；
目标 `page.json` 过 `validate_page.py`；渲染出的 SVG 能被 XML 解析；打印预览没有肉眼可见的遮挡。

## 边界

- 本技能不判断设计是否好玩、取舍是否正确；它只保证页面结构自洽、关系显式、放得下、可打印。
- 演讲中的案例属于讲者所在项目；示例中的游戏设定均为原创示意，不代表原项目数据。
- 讲者的「人们不读长文」是演讲中的观察，不是普适定律；需要完整规范时仍应写多页文档，再用一页纸做入口。
- 字体使用系统中文字体回退（Microsoft YaHei / PingFang SC / Noto Sans CJK SC），不同系统字形宽度略有差异；
  校验器的宽度是估算值，最终以实际渲染/打印预览为准。
