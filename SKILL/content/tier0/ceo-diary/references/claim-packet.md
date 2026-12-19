# 主张表

用 UTF-8 JSON 记录 episode、sources 和 claims。完整单集通常保留用户版本、节目原版，以及支持关键信息的原始研究。每个版本使用独立的来源 ID。只获得章节或用户贴来的文字时也可以留下可追溯的记录。

| 字段 | 填法 |
| --- | --- |
| `episode` | `show`、`title`、`identity`。确认原集时写 `verified`，附 `host`、`guest`、`publication_date`（YYYY-MM-DD）。无法确认时写 `unconfirmed`，给材料起一个描述性标题，省略未知字段。 |
| `sources` | 以来源 ID 为键。节目或本地音视频填 `episode`，仅有章节列表填 `chapters`，有全文或用户贴稿填 `transcript`。三类均需 `version`，可用 URL 或能认出原稿的版本说明。能核实长度时填 `duration_seconds`。研究、指南和核查分别填 `study`、`commission`、`fact_check`，需 URL。 |
| `claims` | 每条独立 `id`，写 `kind`、`text`、`limitation` 和至少一个 `anchors`。在 PPT 备注和口播分镜沿用 ID。 |
| `anchors` | 每项填 `source`、`kind`、`locator`。逐句音视频用 `timestamp`，必须填 `time_seconds`。章节入口用 `chapter`，有已知时间时可填 `time_seconds`。无时间逐字稿用 `text`，定位到行号、段落起句或章节加句段。外部文献用 `publication`，写页码、图号或小节。 |

`reported` 记录嘉宾观点，需要节目里的具体时间或逐字稿段落。`chapter_heading` 用于仅凭章节标题记录话题。`observational` 与 `experimental` 可指向同行评议研究或有出处的事实核查，措辞随设计而变。`consensus` 指向指南或委员会。`editorial` 记录本次整理提出的应用方式，给能说明建议缘由的来源。

校验器能发现缺字段、重复 ID、未知来源、锚点错用和已知时长之外的秒数。时间在范围内也有可能指到不同内容。发布前抽查标题主张、数字、可行动建议和至少一处有差异的版本锚点。
