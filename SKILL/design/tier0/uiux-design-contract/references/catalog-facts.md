# Catalog facts（核实记录，2026-12-16）

## 1. 快照计数

| 集合 | 数量 | 备注 |
|---|---:|---|
| styles | 89 | active 51 / supplemental 29 / deprecated 9；前两类合计 80 条可搜索风格（status 字段可复算） |
| products | 194 | 每个产品有唯一 product_type |
| palettes | 194 | 与 products 按 product_type 严格 1:1 |
| ui-reasoning | 194 | 与 products 1:1；含 Anti_Patterns / Reasoning / Decision_Rules |
| typography | 74 | 每组含 heading/body/CSS import/Tailwind config |
| charts | 25 | 按 Data Type 组织 |
| motion | 20 | Subtle / Standard / Complex 三档 |
| ux-guidelines | 141 | 含 Do / Don't / Code Example / Severity |
| app-interface | 32 | 移动端界面规则 |
| landing | 34 | 落地页/流程模式，含 Section Order 与 CTA |
| stacks | 23 | 每栈 49–83 条指南，总计 1346 条 |

## 2. 完整性事实

- `data/catalog.json`：1,390,820 bytes，sha256 `73067d76e546278b8ba794232f06552140d03d622bdb4fcc7664caf99103f73b`。
- 上游引用：`nextlevelbuilder/ui-ux-pro-max-skill@4c3e245ba35b05be63768977a7e185acb95d77d4`，`skill.json` 2.15.0，`catalog-summary.json` 的 verifiedAt 为 2026-11-26。
- 数据无重复：styles.id / styles.name / products.product_type / palettes.product_type / typography.name / reasoning.category 全部唯一；products 与 palettes、products 与 reasoning 均一一对应。
- 每个产品的 primary_style 链都能解析到 styles 记录（0 缺失）；每个产品都有 palette 与 reasoning。
- 全部 194 个配色的 7 组前景/背景（primary、secondary、accent、background、card、muted、destructive）共 1358 对对比度：最低 **4.60:1**、最高 **20.17:1**、均值 **8.97:1**，全部 ≥ 4.5:1。
- 配色表 16 个 token 字段合并去重后是 279 个不同的 `#RRGGBB` 值，另加 1 个 `rgba(255,255,255,0.08)` 值（出现在 19 个配色的 border 字段）。
- GitHub API 在 2026-12-16 返回 stars **164,400**；视频标题的 154.4k 是更早时点值，不应写成当前固定事实。

## 3. 视频与仓库差异

- 视频口播：`UI UX Pro Max 是给 AI 编码助手用的设计技能；能按需求生成完整设计系统（布局/配色/字体/动效）；内置行业规则与风格库；按技术栈给指导；192 条行业推理规则覆盖九大类；让界面不再一眼假 AI 风格。`
- 对应到快照：产品 profile/palette/reasoning 是 **194** 条，不是 192；风格记录 89 条（80 可搜索）；技术栈 23 个；数据里没有“九大类”字段，本 skill 不编造分类归属。
- 视频展示了一个“Design System Generator”网页与一键设计系统界面；上游仓库提供的是 CLI（`scripts/search.py --design-system` 等）与数据文件，网页/演示 UI 不在本次快照中。
- 上游仓库当前为 7 个技能、794 个文件（`banner-design, brand, design, design-system, slides, ui-styling, ui-ux-pro-max`）；本快照只收 `ui-ux-pro-max` 数据子集。

## 4. 上游文件哈希

`data/manifest.json` 的 `upstream_csv_sha256` 记录 36 个 CSV（10 个采用的顶层表 + 23 个 stacks 表 + google-fonts.csv、icons.csv、react-performance.csv 三个未采用表）的 sha256。合计 36 个。哈希按 LF 归一化计算（CRLF→LF），与 GitHub 原始 blob 字节一致；`upstream_hash_mode` 字段记录该约定。

## 4.1 上游完整仓库自动下载

`scripts/fetch_upstream.py` 从 `https://codeload.github.com/nextlevelbuilder/ui-ux-pro-max-skill/tar.gz/4c3e245ba35b05be63768977a7e185acb95d77d4` 下载固定提交 tarball（2026-12-17 实测 8,699,963 bytes，sha256 `95c5148a6ed59a0fe4dd690d61c9c0231cd1cb576a129fe02bdc3de8deedd091`；codeload 重新压缩时哈希可能变化，代码以内容校验为准），安全解包到 `~/.cache/uiux-design-contract/ui-ux-pro-max-skill-4c3e245ba35b`（`--dest` / `UIUX_UPSTREAM_CACHE` 可覆盖）。校验 `skill.json` 版本 2.15.0、`.claude/skills/ui-ux-pro-max/SKILL.md` 存在与 `data` CSV ≥ 33；`--offline` 无有效缓存退出 2，失败不破坏旧缓存。

## 5. 刷新步骤（上游更新时）

1. 可用 `python scripts/fetch_upstream.py --json` 把当前固定提交的完整仓库拉到本机缓存打开 `repo_dir` 核对；升级上游时更新脚本的 `REPO / COMMIT / VERSION` 常量并重新下载，记录新 commit 与 `skill.json` 版本。
2. 用同样的字段映射重建 `data/catalog.json` 与 `data/manifest.json`，更新 `source.commit / snapshot_date`。
3. 运行 `python scripts/catalog.py verify` 与 `python scripts/selfcheck.py`；若计数变化，同步更新 SKILL.md 与 references 中的数字与测试最低门槛。
4. 用 `git diff --stat` 复核快照体积；不要把 google-fonts/icons 大表无意带进来。
5. 更新 `NOTICE.md` 的提交号与归一化范围。

