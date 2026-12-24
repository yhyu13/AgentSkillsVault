# 来源与证据

## 视频

| 项 | 值 |
|---|---|
| B 站视频 | https://www.bilibili.com/video/BV1kpW368Ejj （短链 https://b23.tv/fONYv4l） |
| 标题 | 【游戏开发 \| 技术杂谈】如何用一页纸搞定游戏设计文档？ |
| UP 主 | YTBeer |
| 时长 / 分辨率 | 3119 秒（51:59）/ 852×480（B 站公开接口） |
| 原演讲 | Stone Librande（Creative Director, EA/Maxis），*One-Page Designs*，GDC 2010 |
| 相关后续 | 同一讲者的 GDC 2013 演讲 *One-Page Designs 2*（外部检索确认存在，不是本视频内容） |

视频为英文原声 + 压制中文字幕；B 站公开字幕接口返回空数组，因此逐字稿由 FunASR
`paraformer-zh` 自动转写（`source/transcript/chunk_*.txt`，28 段）。FunASR 对专名不可靠：
例如讲者名被转写为「思通点成拉布兰迪」，正确为 Stone Librande；「EA max」为 EA/Maxis。
引用时以画面幻灯片与外部核对为准，逐字稿时间码为近似值。逐字稿与视频不随技能包分发，复核时请回到原视频与交付项目。

## 时间码索引（基于逐字稿与抽帧）

| 时间 | 内容 |
|---|---|
| 00:05–01:35 | 讲者介绍：EA/Maxis 创意总监，十余年写了几百份设计文档；提出一页纸设计 |
| 01:37–07:05 | 设计圣经：优缺点；1997 年 Creature Ball 文档例；写文档就是设计 |
| 07:10–10:25 | 设计 Wiki：优缺点；Heroes 项目与辛普森项目的 Wiki 管理；分辨率与视口限制 |
| 10:30–11:15 | 观察：大多数人不会读过第一页/第一屏 |
| 11:20–13:45 | 灵感：建筑图纸、乐高说明书、儿童餐垫、米纳德拿破仑东征图 |
| 14:00–17:45 | 案例：Diablo III 任务流程图；WoW 区域任务地图 |
| 18:00–20:30 | 案例：Spore 原型图、桌面游戏式地图、SimCity/辛普森春田镇 |
| 21:00–23:15 | 辛普森春田镇总图：矢量放大、约 25 个室内场景各配一页纸文档 |
| 23:20–24:55 | 起始模板：Title / Date / 留白 / 主图 / 细节图 / 标注 / 侧栏 / 说明 / 备注；Adobe Illustrator |
| 25:30–27:15 | Spore Creature Traits 三角、Flow Charts、一张过度复杂图的反例 |
| 27:30–29:45 | Spore Story Boards 六格；Time + Space 时间×空间地图 |
| 30:00–33:45 | Relationships Between Modules（三圆交叠）；Relationships Between Units（三角） |
| 33:45–35:30 | Matrix / Character Class × Faction 表 |
| 35:00–43:15 | Spore 256 种组合收敛到 36 种结果：网格、圆环、半圆到 36 个结果的迭代 |
| 43:30–49:00 | Benefits：对团队与设计师；「设计的目标是高效沟通想法」 |
| 49:00–52:00 | 致谢与 Q&A |

## 哪些来自演讲，哪些是本技能新增

**来自演讲**：设计圣经/Wiki 的优缺点；一页纸设计哲学；灵感来源；上述案例与模板区域；
打印批注、更新日期的习惯；Benefits 清单；「设计的目标是高效沟通想法」。

**本技能新增的工程化部分**（不是讲者原话）：`page.json` schema、七种版式的字段契约、
`validate_page.py` 的几何/关系/对比度闸门、`render_page.py` 的 SVG/HTML 渲染、
`audit_page.py` 的文本预算启发式检查、单元测试与示例。这些是为了让代理可重复执行而加的，
不代表讲者使用过这些工具或规则。

## 外部检索

2026-12-18 通过 web search 核对：Stone Librande 的 *One-Page Designs* 为 GDC 2010 演讲，
GDC 2013 有 *One-Page Designs 2*；EA/Maxis 为其当时职务。检索摘要记录在
`AI-Scrape-Research/github-research/2026-12-18-one-page-designs.md`（本机 vault）。
