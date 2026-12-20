# NOTICE — 来源、改写与许可

本 skill 是原创的“设计合同 + 静态审计”工具，**不是** UI UX Pro Max 官方 skill 的副本。它包含一份从上游 MIT 数据归一化得到的快照，以及独立的 Python 脚本、测试和文档。

## 上游数据

- 仓库：`https://github.com/nextlevelbuilder/ui-ux-pro-max-skill`
- 提交：`4c3e245ba35b05be63768977a7e185acb95d77d4`（2026-12-16）
- 上游 skill 路径：`.claude/skills/ui-ux-pro-max`；版本取自仓库根目录 `skill.json`（2.15.0）
- 许可：MIT（Copyright NextLevelBuilder）；全文见 `LICENSE-UPSTREAM`

### 归一化范围

- 取自 `data/` 下 10 个 CSV：`styles, products, colors, typography, charts, motion, ux-guidelines, app-interface, landing, ui-reasoning`，以及 `data/stacks/` 下 23 个 CSV。
- 合并为 `data/catalog.json`：字段名改为 `snake_case`，保留行号 `no` 作为引用（如 `styles.csv#2`），只保留本工具用到的列；未修改任何值语义，除去除多余空白外不做内容编辑。
- 上游的 `google-fonts.csv`、`google-font-licenses.json`、`icons.csv`、`phosphor-icons-upstream.json`、`react-performance.csv`、上游 Python 脚本、测试、preview 模板和参考文档，以及同仓库的 `ui-styling`、`design`、`design-system`、`brand`、`slides`、`banner-design` 技能，**不随 skill 包分发**；首次使用时 `scripts/fetch_upstream.py` 可按固定提交把完整上游仓库下载到本机缓存供查阅（不写入技能包）。
- `data/manifest.json` 记录归一化结果的 sha256、各集合计数，以及 36 个上游 CSV（含未采用文件）在快照时的 LF 归一化 sha256（CRLF→LF，`upstream_hash_mode: lf-normalized`），与 GitHub 原始 blob 一致，便于跨平台复核。

## 许可

- 本 skill 原创脚本、测试、参考文档与示例：MIT（见 `LICENSE`）。
- 上游数据快照：沿用上游 MIT 许可（见 `LICENSE-UPSTREAM`）；再分发时请同时保留 `NOTICE.md` 与 `LICENSE-UPSTREAM`。
- `scripts/fetch_upstream.py` 下载到本机缓存的上游完整仓库仍归上游 MIT 许可；不重新分发其中的大表或脚本到本 skill 包。
- 本项目与 NextLevelBuilder 无隶属或背书关系。

