# 快照事实与数据口径

> 快照固定于 2026-12-16，上游提交 `04977e15f3dfd6ee4b74c887dac3eb52665d6c92`。所有计数均可由 `data/manifest.json` 与 `scripts/catalog.py verify` 复核。

## 1. 来源与许可

| 项 | 核实值 |
|---|---|
| 上游仓库 | `https://github.com/Nutlope/hallmark`，默认分支 `main`，MIT |
| 上游提交 | `04977e15f3dfd6ee4b74c887dac3eb52665d6c92`（2026-11-11T11:56:04Z，`ci: run every test file in one step`） |
| 上游版本 | `skills/hallmark/SKILL.md` frontmatter `version: 2.0.0`；仓库根目录没有 `skill.json` |
| 星标（时点） | GitHub API 2026-12-16：**70,752** stars / 4,035 forks；视频口播 60K 是更早时点，不写成永久事实 |
| 上游 skill 规模 | `skills/hallmark/` 共 **187 文件 / 7,079,805 bytes**（`SKILL.md` 18,239 bytes；`references/` 151 文件 5,987,378 bytes；`scripts/` 33 文件 1,072,724 bytes） |
| 本包快照 | `data/catalog.json` **269,571 bytes**，sha256 `dc5771549102c68053d9bceb1a643400a82ae9549eb4d2d6eb653a93aa3312b2` |
| 上游文件校验 | `data/manifest.json` 记录 7 个上游文件的 LF 归一化 sha256（`SKILL.md`、`gates.md`、`anatomy.md`、`themes/index.json`、`photos.json`、`sloplint.mjs`、`theme.mjs`） |
| 许可 | 上游 MIT（Copyright (c) 2026 Hallmark contributors），全文见 `LICENSE-UPSTREAM`；本 skill 原创部分 MIT，见 `LICENSE` 与 `NOTICE.md`；照片为 Wikimedia Commons 各自 CC 许可，须逐张署名 |
| 按需下载 | `scripts/fetch_assets.py` 按同一固定提交下载 50 张主题参考图与 `photos.json`（755 条元数据）到 `~/.cache/anti-slop-design-gates/hallmark-04977e15f3df`；`--photo` 按需下载单张照片并输出 author / license / page |

## 2. 规模计数（与 manifest 一致）

| 集合 | 数量 | 细分 |
|---|---|---|
| gates | **90** | Floor **39** · Reflex **50** · Ledger **1**（gate 32） |
| gate 分区 | 6 | Structure and layout 29 · Motion and interaction 16 · Chrome and copy 14 · Type 11 · Assets and access 11 · Colour and surface 9 |
| gate class | 6 | M 45 · M/R 14 · M/J 7 · R 11 · J 9 · R/J 4 |
| Finish checks | **26** | F1–F26，报告并回答，永不阻塞 |
| 预发射自评轴 | **6** | P Philosophy · H Hierarchy · E Execution · S Specificity · R Restraint · V Variety（1–5 分，<3 先修改） |
| themes | **50** | editorial 20 · modern-minimal 12 · atmospheric 9 · playful 9；posture：committed 21 · restrained 18 · full-palette 8 · drenched 3 |
| page jobs | **10** | subscribe · book · visit · attend · buy · try · sign-up · hire · join · listen |
| genres | **4** | atmospheric · editorial · modern-minimal · playful |
| macrostructures | **21** | 01 Bento Grid … 21 Component Playground（全文入快照） |
| photos | **755** | 仅许可统计：CC BY-SA 4.0 405 · CC BY-SA 3.0 106 · CC0 73 · CC BY 2.0 52 · CC BY 4.0 49 · CC BY-SA 2.0 33 · Public domain 23 · 其余 4 项 14 张 |
| 静态审计规则 | **37** | 26 条 error（Floor，其中 1 条 opt-in stamp）+ 11 条 warn（Reflex / 人工核验提示） |

## 3. 与视频口播的差异（写清口径）

| 口播说法 | 快照核实 |
|---|---|
| 「60K 星」 | 2026-12-16 GitHub API 为 70,752 stars；60K 是视频制作时的时点 |
| 「50 种主题素材」 | 50 个 **theme / material**：每个含 paper、type、colour、surfaces、components、texture 的 tokens 与 do-nots、build hint，不是 50 套页面模板；上游另有每主题一张成品图，包内不内置，由 `scripts/fetch_assets.py` 自动下载到本机缓存 |
| 「Finch 层」 | 听写误识；上游三层质量门是 **Floor / Reflex / Finish**，另有 **Ledger**（重复记账 NOTE，gate 32） |
| 「指措检查」 | 对应上游 `/hallmark audit <path>`（只报告）与 `/hallmark redesign <path>`（保留内容与接线重建），不是“指措” |
| 「755 张开放授权照片」 | 上游 `scripts/photos.json` 共 755 条；包内只保存许可分布统计（405/106/73 等）；`scripts/fetch_assets.py` 下载 `photos.json` 逐张元数据（755 条），`--photo` 可按需下载单张 Wikimedia 照片并输出 author、licence、page 链接，使用时必须署名 |
| 「围绕核心任务构建页面」 | `anatomy.md` 10 个 page job，每个规定 Action（动作位置）、Sections、Ends（页面如何收尾） |
| 「真实浏览器检查机器味套路」 | 上游 `sloplint.mjs --render --stage hero` 等 Node 工具链未入本包；本包只实现离线静态子集，渲染项（对比度、折行、首屏、字数预算等）留给人或上游工具 |

## 4. 快照构建与刷新

`scripts/build_catalog.py` 从上游 checkout 重建快照（`scripts/fetch_assets.py` 只下载主题参考图与 `photos.json`，不重建 `data/` 快照；更新固定提交时需同时更新 manifest 与它）：

```bash
python scripts/build_catalog.py --repo <path-to-Nutlope-hallmark-checkout>
```

- 2026-12-16 在提交 `04977e…` 的 clean checkout 上验证：重建出的 `catalog.json` 与 `manifest.json` 与随包文件**逐字节一致**；错误 commit、脏 checkout 与写入失败均由 `tests/test_catalog.py` 单测覆盖（2026-12-17 加固）。
- 解析规则：`gates.md` 表格行 → 90 gates；`Finish (F-checks, never block)` 段 → F1–F26；`Pre-emit critique` 表 → 6 axes（保留 `**P**hilosophy` 的首字母；早期草稿曾误剥首字母，已在 2026-12-16 修复）；`anatomy.md` 二级标题 → 10 jobs；`themes/index.json` + 50 个主题 md → tokens/do-nots/build hint；`genres/` 与 `macrostructures/` 全文；`photos.json` → 许可分布。
- 刷新步骤：确认上游提交 → `git clone`（或 `git fetch`）到目标提交并保持 clean → 运行 `build_catalog.py` 覆盖 `data/` → 运行 `python scripts/catalog.py verify` 与 `python scripts/selfcheck.py`（132 项测试）。若上游计数变化，需同步更新 `scripts/catalog.py` 的硬校验与测试。`build_catalog.py` 会校验 `.git` 的 HEAD 等于固定提交（支持 worktree `commondir`）、在 git 可用时要求 tracked changes 为空并核对 `git ls-files` 的 187 文件 / 7,079,805 bytes、始终核对 7 个 pinned 上游文件的 LF sha256；任一不满足退出 2 且不写文件；输出先写临时文件、备份、原子替换，回滚失败会在错误中列出需人工恢复的路径。没有 git 时，tracked-files 校验退化为只核对 7 个 pinned 文件（主题 md 等派生输入不在其中），非 git checkout 重建请自行确认上游目录完整。

## 5. 未随包内容

- 上游 Node 脚本（`sloplint*.mjs`、`theme.mjs`、`capture.mjs`、`imagegen.mjs`、`install*.mjs`、`refcheck.mjs`）、hooks、`eval/`、`site/`。
- 50 张主题参考图与 755 条照片元数据不随包分发，由 `scripts/fetch_assets.py` 按固定提交自动下载到本机缓存；755 张照片二进制仅在 `--photo` 时按需下载单张；上游其余参考文档未打包。
- 上游读取 `.hallmark/log.json` 的重复记录机制；本包用 `--seed`、`--exclude`、`--genre` 控制主题重复，不读取或写入用户目录的隐藏日志。
- `scripts/build_catalog.py` 采用上游 `gates.md` 原表格的 `tell` / `fix` 文本；本包不修改这些文本的语义（只去掉 `**` 强调标记），以便按 gate 编号追溯。
