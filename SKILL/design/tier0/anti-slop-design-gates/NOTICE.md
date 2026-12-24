# NOTICE — 来源、改写与许可

本 skill 是原创的“反 AI 味设计合同 + 静态审计”工具，**不是** Nutlope/hallmark 官方 skill 的副本。它包含一份从上游 MIT 仓库归一化得到的可校验快照，以及独立的 Python 脚本、37 条静态规则、测试、示例与文档。

## 上游来源

- 仓库：`https://github.com/Nutlope/hallmark`
- 提交：`04977e15f3dfd6ee4b74c887dac3eb52665d6c92`（2026-11-11T11:56:04Z，`ci: run every test file in one step`）
- 上游 skill 路径：`skills/hallmark`；`SKILL.md` frontmatter 版本 2.0.0
- 许可：MIT（Copyright (c) 2026 Hallmark contributors），全文见 `LICENSE-UPSTREAM`
- 原视频：`BV1iw1gzDEyW`（UP 主「宝藏青临」，45 秒，852×480）；快照日 2026-12-16；当日 GitHub API 70,752 stars / 4,035 forks（视频口播 60K 为较早时点）

### 采用范围

- `references/gates.md`：90 条 gate 的编号、分区、层级、class、描述与修复；26 条 Finish 检查；6 条预发射自评轴。结构化为 `data/catalog.json` 的 `gates` / `finish_checks` / `critique_axes`。
- `references/anatomy.md`：10 个 page job 的标题、Action / Sections / Ends 与正文（`jobs` / `anatomy_overview`）。
- `references/themes/index.json` 与 50 个主题 md：索引字段（name / slug / genre / posture / paper / display / accent / keywords / material / photo / pictured）以及每个主题的 Tokens CSS 代码块、Do-nots、Build hint 小节（`themes`）。50 张主题成品图 JPG 不随包分发，可由 `scripts/fetch_assets.py` 按固定提交下载到本机缓存（`~/.cache/anti-slop-design-gates/hallmark-04977e15f3df`）。
- `references/genres/*.md` 与 `references/macrostructures/*.md`：4 个 genre 与 21 个 macrostructure 全文。
- `scripts/photos.json`：只取 755 张 Wikimedia Commons 照片的许可分布统计与来源说明；逐张元数据与 50 张主题参考图不随包分发，由 `scripts/fetch_assets.py` 按固定提交下载到本机缓存；`--photo` 按需下载单张照片并输出 author / license / page，照片保留各自 CC 许可、使用须署名。
- `data/manifest.json` 记录 7 个上游文件的 LF 归一化 sha256（CRLF→LF）与快照计数，便于跨平台复核。

### 未包含

- 上游 Node 工具链（`sloplint.mjs`、`sloplint-render.mjs`、`theme.mjs`、`capture.mjs`、`imagegen.mjs`、`install.mjs`、hooks、`refcheck.mjs` 等）、`eval/`、`site/` 与其余上游文档。
- 50 张主题参考图与 755 条照片元数据不随包分发，由 `scripts/fetch_assets.py` 下载到本机缓存；755 张照片二进制仅在 `--photo` 时按需下载单张。
- 本 skill 的 `scripts/plan.py`、`scripts/audit.py`、`scripts/catalog.py`、`scripts/selfcheck.py`、`tests/`、37 条静态规则、双语 brief 推理、确定性发牌平局规则、原子写入与全部文档均为原创；`scripts/build_catalog.py` 只用于从上游 checkout 复现 `data/` 快照。

## 许可

- 本 skill 原创代码、测试、文档与示例：MIT（见 `LICENSE`）。
- 上游派生数据：沿用上游 MIT（见 `LICENSE-UPSTREAM`）；再分发时请同时保留 `NOTICE.md` 与 `LICENSE-UPSTREAM`。
- 由 `scripts/fetch_assets.py` 下载的主题参考图来自上游 MIT 仓库；下载的 Wikimedia Commons 照片保留各自 CC 许可，使用时必须按元数据署名 author / license / page。
- 本项目与 Together AI / Nutlope 无隶属或背书关系；“Hallmark”仅作事实指称；CSS stamp 模板沿用上游约定，以便与 gate 20 对齐。
