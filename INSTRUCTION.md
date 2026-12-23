# INSTRUCTION — Skill Provenance & Update Workflow



> **Retired skills (2026-10-25).** 67 skills were removed from the vault and from

> every harness store after the defect audit flagged them as *never usable*,

> carrying *error references*, *low quality*, or *not standalone*. The origin rows

> below are kept for provenance and are tagged `(retired)`, but those skills are no

> longer installed. See `REMOVED-SKILLS.md` for the reason per skill and the

> upstream `vendor/` copy kept for re-adding; `.kilo/removed-skills.txt` stops the

> sync script from reinstalling them.



> **Retired skills (2026-10-26).** 49 more skills were retired after two independent

> audits on this machine agreed they were unusable here or redundant, plus the

> PlanetScale, Dynatrace and Grafana Cloud-only families (need accounts this machine

> does not have). Their rows below are tagged `(retired)`; reasons and upstream copies

> are in the second section of `REMOVED-SKILLS.md`.



> **Rule:** every skill in this vault is a **copy of** (or a **distillation from**) a source.

> Record that source so a skill can be re-synced when upstream changes. **Never add a

> skill without recording its origin here.** This file is the authoritative origin record;

> it lives alongside the copied skills so the "where did this come from / how do I update it"

> question is always answerable.



## Origin types



| type | meaning | update method |

|------|---------|---------------|

| `repo` | external git repo (GitHub) | re-clone or `npx skills add <org>/<repo> --skill <name>`, then re-copy the whole skill dir (SKILL.md + references/scripts/templates/assets) |

| `sibling` | a repo under `D:\GitRepo-AI\` (parent-path subfolder) | `Copy-Item -Recurse -Force` from the sibling into the vault |

| `local` | locally invented / distilled (no upstream repo) | edit in place; no sync — bump `version:` when materially changed |



## 模板仓（GitHub template，可直接 Use this template）



| 模板 | 用途 | 备注 |

|---|---|---|

| `yhyu13/Agent_Template_Repo_Setup1` | 基础 agent 工作流模板：issue → 分支 → worktree → 独立 review → 证据合并 | 以 submodule `TEMPLATE/Agent_Template_Repo_Setup1/` 接入 |

| `yhyu13/Agent_Template_Repo_Governance` | 上者 + 多 agent 并行治理：R1~R5 五条硬规则、5 道机器闸门（含文档引用可达性 refs-check）、绿黄红分级授权、`.agent-gate.conf` 配置化治理面 | 以 submodule `TEMPLATE/Agent_Template_Repo_Governance/` 接入；内容与本 skill 的 `templates/` 同源 |



> 模板仓里的 `.claude/skills/` 是随模板分发的副本，**不是** vault 的 curated 技能；

> `scripts/build-manifest.ps1` 跳过 `TEMPLATE*` 目录，避免同名技能被扫成重复副本。



## Provenance table



### agents/

| skill | origin | source |

|-------|--------|--------|

| goal-persistence | sibling (distilled) | `D:\GitRepo-AI\codex` — goal feature (`codex-rs/ext/goal/`)；2026-12-19 修 frontmatter description 冒号未括起 |

| search-fallback | local (adopted 2026-11-01, reworked 2026-11-14) | adopted from `~/.agents/skills/search-fallback` (previously installed only in the `.agents` store, never vault-tracked); scripts reviewed inline (search ladder: DDG Lite → Baidu via browser → Bing RSS; no exfiltration/injection). 2026-11-14: added the host-plugin provider-switch step (`cindy-web-search` kv semantics), fixed `search.py` (identity ternary, protocol-relative DDG hrefs), aligned the Baidu `word=`/selector payload, moved `agents/tier2` → `agents/tier0` after re-scoring 9.25 |

| colleague-yuhang | local (distilled 2026-11-02) | 俞航本人的行为 skill：从其 788 条会话原话（Cindy `messages` 表 733 条 + pi sessions 142 条去重后 55 条）+ 3 项当面确认蒸馏出工作能力与人格两层。生成器 = distilly（`tools/skill_writer.py`，character=colleague）；生成中间件在 `~/.distilly/skills/colleague/yuhang/`（含 work.md / persona.md / meta.json / versions），vault 只保留自包含的 `SKILL.md`（中间件含私人语料，不入库）。蒸馏方法与证据见 `docs/yuhang-distillation-2026-11-02.md` |

| colleague-ue-app-specialist / -engine-architect / -prod-team-lead / -tech-planner (4) | local (imported 2026-11-08) | 源：`E:\XD\P4V\tl_yuhang_preUGS\frontend\trunk\我的SKILL\UE专家团\<name>\`（每目录 SKILL.md + persona/work/meta，`versions/v1..v4` 未入库，只取顶层版本）。原蒸馏自 WorkBuddy experts 插件 `ue-prod-team`：`C:/Users/XINDONG/.workbuddy/plugins/marketplaces/experts/plugins/ue-prod-team/agents/ue-*.md`（该路径不在包内，SKILL.md 正文引用它 → 链接分被扣，见评分表 D 列）；目录名按 frontmatter `name:` 统一为 `colleague-ue-*` |

| aris-install-and-run | local (distilled 2026-11-28) | 从 `C:/Git-repo-my/个人成长/aris-eval-2026-11-28` 的一次真实交付蒸馏：ARIS 更新到上游 `0a6382c`（<u>513 个提交</u>，技能 81→91），装进 Claude Code / ARIS-Code（DeepSeek）/ Kilo 三宿主并跑通「执行 + 跨模型评审 + 渲染」九份产物。沉淀的是可复用部分：rebase 更新流程、`-Exclude` 的 PowerShell 字符串绑定陷阱、Kilo 只认实体目录、`aris` 子命令与 MSYS 路径改写、`--probe` 真调用验收。两个脚本实跑：`verify_aris_env.sh` 真机 12 项 PASS（probe 返回 ARIS_PROBE_OK），`sync_aris_skills_to_kilo.ps1` 在 junction / 同名 / 手改三种情形下都不破坏用户内容。容量分 10.0；六轮独立只读评审 6.85 → 8.35 → 7.75 → 8.25 → 8.35 → 8.45，终轮 HIGH，P0 由 1 修到 0；评审记录在 `C:/Git-repo-my/个人成长/agent-skill-vote/2026-11-28-aris-install-and-run.md` |

| dsh-delegate | local (imported 2026-12-16) | 源：`C:/Users/User/.workbuddy/skills/dsh-delegate/SKILL.md`（单文件 52 行，本机既有副本）；本版重写为宿主中立表述（调用方统称主会话），补齐触发与不适用边界、授权边界（委派不等于写入批准）与返回后验证清单；前置条件按 2026-12-16 本机只读核实重写（dsh 0.2.2-rc.5、cli-worker 默认模型 provider xd / meta/muse-ember-1.1、合成配置含 102 个插件包、模型切换须用文件 patch —— 源稿内联 JSON 的 --patch 写法已实测报 ENOENT）；随包 `references/command-paradigms.md`（命令全表与核实记录）、PowerShell 与 bash 两个只读检查脚本、任务书模板。容量分 9.75（A3.0 B2.0 C1.75 D2.0 E1.0），断链 0，v1.0.0 |



### content/

| skill | origin | source |

|-------|--------|--------|

| docx | repo (submodule) + local fork | `github.com/anthropics/skills` 的 `skills/docx`（2026-10-25 由 `vendor/` 提升为 curated 副本——vendored 文件不手改）；description 首行判别化（Word 文档，不含 PDF），v1.0.0 |

| pdf | repo (submodule) + local fork | `github.com/anthropics/skills` 的 `skills/pdf`（2026-10-25 由 `vendor/` 提升为 curated 副本）；description 首行判别化（PDF 文件，不含 Word），v1.0.0 |

| blog-to-twitter-post | sibling | `D:\GitRepo-AI\content-repurposing-skills\blog-to-twitter-post` ；2026-10-25 本地 fork：description 首行判别化（消除 shadowing），v1.0.0 |

| blog-to-linkedin-post | sibling | `D:\GitRepo-AI\content-repurposing-skills\blog-to-linkedin-post` ；2026-10-25 本地 fork：description 首行判别化（消除 shadowing），v1.0.0 |

| long-blog-to-viral-social-posts | sibling | `D:\GitRepo-AI\content-repurposing-skills\long-blog-to-viral-social-posts` |

| tech-design-to-zhihu | local | written by agent (`metadata.created_by: agent`) |

| gracker-writing | sibling | `D:\GitRepo-AI\gracker-writing` (GitHub: Gracker/gracker-writing) |

| social-push | sibling | `D:\GitRepo-AI\social-push\skills\social-push` (GitHub: jihe520/social-push) |

| agent-browser | repo (vendored) | `github.com/vercel-labs/agent-browser`, vendored in `D:\GitRepo-AI\social-push\skills\agent-browser` |

| shuorenhua | sibling (partial — skill runtime only) | `D:\GitRepo-AI\shuorenhua` (GitHub: MrGeDiao/shuorenhua) — copy SKILL.md + references/ + evals/real-samples.md |

| notes-on-writing | sibling (wrapped) | `D:\GitRepo-AI\notes-on-writing` — Michael Nielsen's "Notes on Writing Well"; SKILL.md = YAML frontmatter + pointer to `references/notes_on_writing.md` (full essay relocated there); no LICENSE in source |

| aigc-image-control | repo (distilled from 2 upstreams + PDF) | `github.com/jiemianduan/poster-style-transfer` v0.1.0 (MIT) + `github.com/jiemianduan/image-to-prompt` v0.1.0 (MIT) + 用户提供《AI 生图可控工作流 · 观众配套说明 v1.0》(段截面, 2026-08-12, 5 页 PDF)。方法：定·拆·探·锁·收；四种玩法（参考海报→同系列新海报 / 参考图→可复用提示词 / 角色与 IP 资产一致性 / 二维→可探索 3D）合并为**一个** skill（共用纪律只写一次），并就地修正上游 8 处缺陷（精确版式改留白+矢量叠字、多角度设定表改单角度、长 prompt 分阶段、补复现归档、无视觉通道 fail closed、打勾式验收、三条合规红线）。保留/丢弃逐条证据见 `SKILL/content/tier1/aigc-image-control/references/source-notes.md`，模板见同目录 `references/prompt-templates.md`；v1.0.0 |

| content-craft | local (distilled) | 提炼自本目录 6 个内容 skill 的共同方法（gracker-writing / shuorenhua / blog-to-* / long-blog / tech-design-to-zhihu + social-push 发布红线） |

| hackathon-pitch-pipeline | local (distilled 2026-11-08) | 从 Aholo 黑客松仓 `yhyu13/Hackthon_Aholo_20261107`（2026-11）实战过程蒸馏：idea → 三栏收敛 → 选题大纲 → 正文 → 独立评审回路 → PRD → 交付排期。八个手法每条都带记录位置（`docs/pitch/decisions.md` 决策正本、`docs/review-gate/README.md` 48h Go/No-Go 闸门、`specs/005-hackathon-prd/validate_prd.py` 的反例断言、两轮独立评审的 issue 评论链接）。手法 ↔ 证据逐条映射见 `SKILL/content/tier2/hackathon-pitch-pipeline/references/evidence-map.md`；版本沿革：v1.0.0 初版 6 手法 → v1.1.0 合并并行的第 8 手法版本（手法 7/8 + 单文件交付一节）并修 6 处引用不准 → v1.2.0 样例表补已合入 main 的三个产物 → v1.2.1 修第二轮评审 4 major + 4 minor → v1.2.2 修第三轮评审 3 处引用不准（均为三轮 fresh-context 独立评审所提） |

| style-cn-tech-deep-dive | local (distilled) | iTech @ cnblogs.com/p/23085057 — ZCode 争议 + 开源复盘长文；提炼 10 个指纹（戏剧钩子 / 第 N 层 / 平心而论反转 / 逆向数字 / N 条死线 / 冒号双行标题 / 立场标 / 收尾三段 / 圈层黑话 / 信息差诚实声明）+ 6 节级结构模板 + 句式库。原文全文存 `content/style-cn-tech-deep-dive/references/source-zcode-article.md`（95 行）作为风格 ground truth；2026-12-19 修 frontmatter description 冒号未括起 |

| lieflat-charts (retired) | repo (vendored) | `github.com/larashero3-dotcom/lieflat-charts` — cloned into `content/lieflat-charts`; vendored payload = SKILL.md + catalog.md + report-catalog.md + mono-tokens.js + color-presets.js + templates/ + scripts/ + examples/ + LICENSE. **跳过 `docs/assets/`**（38M README 预览图，可从源码仓库恢复）；PolyForm Noncommercial License. Skill 为「图表品味法典」：数据契约先行选图 + 一张图一个结论 + Lupi/Glance 双阅读速度 + Mono 视觉语法 + 彩色系统 + 12 套中英报告模板 |

| yu-hang-writing-style | local | 俞航本人工程笔记文风（技术规划 / 排查笔记 / 进展周报 / 使用手册 / 测试说明；去 AI 味 + AI 爱用词替换表）。原始副本维护在 `~/.claude/skills/yu-hang-writing-style`（canonical），`~/.agents/skills/yu-hang-writing-style` 为 junction view；vault 为 git 追踪副本。2026-11-02 v1.1.0：从 788 条会话原话新增规则 14（即时沟通更短）、规则 15（数据类内容最低要求）与两个禁止项；方法见 `docs/yuhang-distillation-2026-11-02.md` |

| hyperframes | sibling (+ upstream assets) | `D:\GitRepo-AI\FDE20261023\.kilo\skills\hyperframes` — HTML 渲染成视频（渲染契约 / 工作流）。vault 副本 = FDE 版本 ∪ 用户级已装的 `assets/frame-presets/*`（48 文件），故为超集，不会被 `/MIR` 删掉 |

| hyperframes-cli (retired) | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\hyperframes-cli` — `npx hyperframes` 命令行（check / init / capture / usage） |

| hyperframes-registry (retired) | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\hyperframes-registry` — 450+ 现成 block / component 目录（examples/ references/） |

| hyperframes-video | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\hyperframes-video` — 视频交付路径；`/media-use`、`/figma` 两个 skill 未安装，原因与替代见本 skill 内文 |

| booth-kiosk-deck | sibling (+ reference impl) | `D:\GitRepo-AI\FDE20261023\.kilo\skills\booth-kiosk-deck` — 展位/评审全自动循环口播演示（HTML kiosk deck + HyperFrames MP4，15 分钟流水线）。源 skill 原缺参考实现，已按 SKILL.md 内引用路径把 `assets/day1025/booth/booth_1/`（build.py 单源 + tts/ + video/ + renders/ 样片 mp4，35 文件 10.75 MB）一并并入 skill 目录 |

| remotion-to-hyperframes (retired) | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\remotion-to-hyperframes` — Remotion 项目迁移到 HyperFrames（assets/ references/ scripts/） |

| progress-doc-style | local (imported) | 用户提供：`C:\Users\1\Downloads\progress-doc-style`（源自《性能跟踪分析平台进度》，纯写作风格与结构范式，不绑定具体项目）。进度/OKR 跟踪文档：OKR 简述表 + 分目标章节 + 行动项七列表 + 状态三符号 + 备注一句话 + 附背景。分发：vault → `~/.claude/skills`（实体）→ `~/.codex/skills`、`~/.kilo/skills`、`~/.agents/skills`（junction 视图） |

| genoffice (retired) | repo (submodule) | `github.com/genspark-ai/genoffice` @ `28cee5c` (Apache-2.0) — 上游 `skills/genoffice`：本地创建/转换/读写 Office 文档（docx/xlsx/pptx/pdf）。vendor 仓 71 MB，只装 skill 目录 |

| okr-planner | repo (submodule) | `github.com/genspark-ai/genoffice` @ `28cee5c` — 上游 `skills/recommended/okr-planner`；**注意**：与 vault 自有 `software-development/perf-tracking-platform` + `content/progress-doc-style` 同属 OKR 一片地，后续应合并，避免三份并存 |

| legalrabbit-docx | repo (submodule) | `github.com/LegalRabbit-AI/legalrabbit-docx-mcp` @ `a1c9be8` (MIT) — 上游 `plugins/docx/skills/legalrabbit-docx`。雷达结论要求「先做 token 基准再采纳」，本批**只装未测** |

| excel-hygiene | repo (submodule) | `github.com/BayramAnnakov/excel-hygiene` @ `bca5a74` (Apache-2.0) — `.xlsx` 确定性体检（仓库根即 skill） |

| market-intel (retired) | repo (submodule) | `github.com/DaizeDong/market-intel` @ `1046cd8` (MIT) — 上游 `skills/market-intel`：商用数据（X/Twitter/电商/金融/SEO）取数与研判 |

| pptx | repo (submodule) + local fork | `github.com/anthropics/skills` 的 `skills/pptx`（2026-10-25 由 `vendor/` 提升为 curated 副本——vendored 文件不手改）；description 首行判别化（新建 pptx，不含改已有 deck），v1.0.0 |



### design/

| skill | origin | source |

|-------|--------|--------|

| stageshow | repo | `github.com/benjitaylor/skills` @ `299140f`（MIT，stageshow v1.1.1）；已复制 `stageshow/` 整个 skill 目录进 `design/stageshow`（**跳过 `node_modules/` 115 MB**，用 `npm install` 重建，其余 6.4 MB 全保留含 `shots/` 教学截图）。做「假产品 UI」：浏览器/应用窗口、仪表盘、手机、通知、终端、bento 格、光标走查，可出静帧或带动效演示；配 `kit/` 组件、`examples/` 黄金示例、15 份 `references/`、12 个 `scripts/`（含成片自查） |

| taste-frontend (retired) | sibling (repo, renamed) | `D:\GitRepo-AI\taste-skill\skills\taste-skill` (GitHub: Leonxlnx/taste-skill) — v2 default; original install name `design-taste-frontend` |

| taste-redesign | sibling (repo, renamed) | `D:\GitRepo-AI\taste-skill\skills\redesign-skill` (GitHub: Leonxlnx/taste-skill) — original install name `redesign-existing-projects` |

| taste-output (retired) | sibling (repo, renamed) | `D:\GitRepo-AI\taste-skill\skills\output-skill` (GitHub: Leonxlnx/taste-skill) — original install name `full-output-enforcement` |

| taste-imagegen-web | sibling (repo, renamed) | `D:\GitRepo-AI\taste-skill\skills\imagegen-frontend-web` (GitHub: Leonxlnx/taste-skill) |

| taste-imagegen-mobile | sibling (repo, renamed) | `D:\GitRepo-AI\taste-skill\skills\imagegen-frontend-mobile` (GitHub: Leonxlnx/taste-skill) |

| taste-brandkit | sibling (repo, renamed) | `D:\GitRepo-AI\taste-skill\skills\brandkit` (GitHub: Leonxlnx/taste-skill) |

| taste-stitch | sibling (repo, renamed) | `D:\GitRepo-AI\taste-skill\skills\stitch-skill` (GitHub: Leonxlnx/taste-skill) — original install name `stitch-design-taste` |

| taste-director | local (distilled) | written — router/composer over the 7 taste-* skills (dispatch by intent + shared taste contract) |

| frontend-slides (retired) | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\frontend-slides` — slide-deck HTML（bold-template-pack / STYLE_PRESETS / viewport-base.css） |

| html-artifacts | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\html-artifacts` — 自包含 HTML artifact（reference/ + scripts/，Apache-2.0） |

| html-slides (retired) | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\html-slides` |

| slideshow | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\slideshow` |

| ui-mockups | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\ui-mockups` — 产品 UI 截图级 mockup（浏览器窗口 chrome / 真实品牌图标） |

| visual-explainer | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\visual-explainer` — 可视化解释产物（commands/ kit/ mcp/ plan/ pptx/ video/ templates/ + extension.ts） |

| web-prototype | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\web-prototype` — 网页原型（assets/ references/ example.html） |

| html-ppt | repo (submodule) | `github.com/lewislulu/html-ppt-skill` @ `fd16290` — HTML PPT Studio：一个 theme 文件 = 一套外观、一个 layout 文件 = 一种页面、一个 animation class = 一种入场；token 化设计系统（`assets/base.css`），纯静态、可离线，MIT；已复制进 `SKILL/design/tier0/html-ppt`（2026-10-25 从 `vendor/html-ppt-skill` 重新复制：目录重构时该副本被删除，用户机器上只剩一个 1 文件的残桩和一份缺 13 个文件的旧拷贝） |。**2026-11-18 并入 `opendeck`**：题目相同的两个 skill 合成一个，讲解型 deck（逐步展开 / 浏览器内配音 / 离线单文件）走 `references/narrated-deck.md` 与 `assets/narrated/`；描述已覆盖该触发面。见 `REMOVED-SKILLS.md` 的 Merged 一节

| hands-on-deck | repo (submodule) | `github.com/EveryInc/hands-on-deck` @ `a24b996` (MIT) — 上游 `skills/hands-on-deck`：任何 `.pptx` 相关的活（改现有 deck 而非新生成） ；2026-10-25 本地 fork：description 首行判别化（消除 shadowing），v1.0.0 |

| presentation-skill | repo (submodule) | `github.com/siril9/presentation-skill` @ `efd899c` (MIT) — 上游根即 skill（另带 `plugins/` 内同一 skill 的第二份拷贝，vault 副本已删除该重复目录）；裁剪掉 `decks/ examples/ tests/` 等演示物料 |

| html-to-pptx (retired) | repo (submodule) | `github.com/Hasasasa/html-to-editable-pptx` @ `17c1dbb` (MIT) — 上游根即 skill，`name: html-to-pptx`，目录按 frontmatter 改名 |

| brand-docx / brand-pptx / brand-xlsx | repo (submodule) | `github.com/ferdinandobons/brand-docs` @ `97a6e38` (MIT) — 上游 `skills/brand-*`：Word/PPT/Excel 的「参考模板 + 样式继承」机制 |

| huashu-design | repo (submodule) | `github.com/alchaincyf/huashu-design` @ `4fc7bfd` (MIT) — HTML 高保真原型/幻灯片/动画 + 专家评审；裁剪掉 `demos/`（保留 `assets/ scripts/ references/`） |

| xiaoma-studio | repo (submodule) | `github.com/crawfordxx/xiaoma-studio` @ `2907bd6` (MIT) — 代码做动效视频 / HTML 幻灯片；裁剪掉 `examples/`（31 MB） |

| visual-learner | repo (submodule) | `github.com/huseyingayiran/visual-learner` @ `e3c6497` (MIT) — 上游 `skills/visual-learner`：把主题/文档/会议纪要变成讲解产物，含 TTS 四档降级链 |

| opendeck | repo (submodule) | `github.com/open-deck-org/opendeck` @ `d0dbe02` (MIT) — 上游 `skills/opendeck`：动画 + 朗读的 HTML 演示 deck，音频只烘进 HTML（离线单文件）。**2026-11-18 并入 `html-ppt`（SKILL_CANDIDATES.md #80）**：两者抢同一条请求，行为测试两轮都选 `html-ppt`，两次改 `opendeck` 的 description 也没有改变结论，于是把内容搬过去、目录撤掉——正文进 `html-ppt/references/narrated-deck.md`（逐字保留，只改 `assets/…` → `assets/narrated/…`），10 个 assets 进 `html-ppt/assets/narrated/`，触发面写进 html-ppt 的 description 与正文一节。上游保留在 `vendor/opendeck`；记录见 `REMOVED-SKILLS.md` |

| storyboard (retired) | repo (submodule) | `github.com/gRAYESS123/storyboard-claude` @ `e6b1597` (MIT) — 上游 `skill/`，`name: storyboard`，目录按 frontmatter 改名；网页/文档 → 分镜 → 视频；裁剪掉 `examples/ media/ downloads/` |

| video-production | repo (submodule) | `github.com/speechlab0210/video-production-skill` @ `8c46c40` (MIT) — 上游根即 skill，`name: video-production`；含 **ASR 回译校验（TTS 合成后 Whisper 反识别，相似度 ≥0.85 才放行）** |

| doubaofeishu_ui-design-system | local (distilled 2026-11-10) | 上游为单篇规范稿、**没有 SKILL.md**：`F:\XD\DistillSkills\飞书豆包distill\UI 设计系统与组件规范（UI Design System）.md`（12.9 KB，v1.0.0，逐字收录在 `references/ui-design-system-source.md`），本 vault 补写指针层 SKILL.md。内容 = 四条原则（组件库先于页面/无障碍/像素级/开发者友好）+ 三级 Design Token（基础色→语义色→组件色，含字号/间距/圆角/阴影全表）+ 组件三层与状态矩阵 + 六步设计流程 + 响应式断点栅格 + 暗色模式映射 + 常见坑 + 自检清单 |

| cook | local (distilled 2026-11-14) | `C:/Git-repo-my/个人成长/cook-loop-skill/audit/cook`；上游方法 `github.com/Leonxlnx/cook` @ `b23cac6fd9`（MIT），2026-11-14 取回后本地改了 version、description 的「不是 Cook run」边界，以及「自评的一轮不能算达标」一条。Cook Loop：一次 intake 之后循环 build → stills → 零上下文评审 → 修，对着数值门槛迭代，成片先扣住等用户确认。容量分 9.70（A3.0 B1.7 C2.0 D2.0 E1.0），`check_selfcontained.py` 17 refs 全通过。**导入的是 store 里 19:55 的当前版**（含 `PROVENANCE.md` 与节奏那条修订），不是 个人成长 19:28 的快照 |

| trimsheet-disguise | local (authored in the user store, imported 2026-11-18) | 只在 `C:/Users/yuhang/.agents/skills/trimsheet-disguise` 存在，vault 与 manifest 都没有——已装、被独立评审记 8.4 HIGH，但不在版本控制里。内容：一套共享 trim sheet 做硬表面复用（UV 整数格选颜色、三层脏迹、加权法线），并把原片数字与演示假设分开记账。容量分 9.05（A3.0 B1.3 C1.75 D2.0 E1.0），3 refs 自包含；导入时未改内容 |

| humanize-ppt-team-lead | local (distilled 2026-11-12, 入库 2026-11-20) | WorkBuddy 专家团插件 `humanize-ppt-team` v1（`~/.workbuddy/plugins/marketplaces/experts/plugins/humanize-ppt-team`）整团蒸馏成一个自包含 skill：父级 orchestrator 新写，5 个子 skill（humanize-ppt / guizang-ppt-skill / frontend-slides / html-ppt / remotion-video-toolkit）作为 payload 收在 `skills/` 下，**不单独进安装清单**（`build-manifest.ps1` 按 `tier<N>/<leaf>/skills/` 跳过）。出处与逐 skill 改动见包内 `references/provenance.md`（不再依赖包外文件）。入库时修的：`../PROVENANCE.md` 断链、`frontend-slides` 里一行绝对路径示例、`validate_pack.py` 的假阳性门（原只查 TODO，空骨架能过）、`validate_pack.py` 把 `{"slots": []}` 判成空文件、`check_deck.py` 把模板里的说明注释数成第 4 页。子 `html-ppt` 已与仓内 `design/tier0/html-ppt` 逐文件对齐。容量分 10.0，`check_selfcontained.py` 34 refs 全通过；真机跑过一次 3 页 deck 全链路（contracts→render→delivery 三门 + check_deck），空骨架会红、填好会绿 |



> Skipped 6 of the repo's 13 skills as redundant/niche: `taste-skill-v1` (superseded by v2), `gpt-tasteskill` (stricter GPT/Codex variant, subsumed by v2), `soft-skill` / `minimalist-skill` / `brutalist-skill` (fixed style presets — v2 infers the design language from the brief), `image-to-code-skill` (pipeline = imagegen-web + taste-frontend). All recoverable from the sibling clone.



### devops/

| skill | origin | source |

|-------|--------|--------|

| kanban-orchestrator | local (mirrored) | Hermes agent — `~/AppData/Local/hermes/skills/devops/` |

| kanban-cron-overseer | local (mirrored) | Hermes agent — `~/AppData/Local/hermes/skills/devops/` |

| cron-pipeline-state-machine | local | reference pattern doc (no upstream) |

| mock-devops-platform | sibling | `D:\GitRepo-AI\FDE20261023\.kilo\skills\mock-devops-platform` — 模拟 DevOps 平台（部署/流水线/告警）场景数据 |

| grafana/* (36) | repo (submodule) | `github.com/grafana/skills` @ `3b653d9` (Apache-2.0) — 上游 `skills/grafana-core` `grafana-lgtm` `grafana-cloud` `grafana-datasources`；**目录与 frontmatter `name:` 统一加 `grafana-` 前缀**（上游名如 `admin` `testing` `infrastructure` 会污染平铺的用户级命名空间）；2026-10-26 退役 15 个 Grafana Cloud-only skill（见 `REMOVED-SKILLS.md`），装 16 个 |

| monte-carlo/* (9) (retired 2026-10-26) | repo (submodule) | `github.com/monte-carlo-data/mc-agent-toolkit` @ `d3915f3` (Apache-2.0) — 监控即代码（根因分析/事故响应/成本/主动监控）；只装 9 个，generic 名的 12 个（`prevent` `onboarding` `manage-mac` 等）留 vendor |

| planetscale/* (15) (retired 2026-10-26) | repo (submodule) | `github.com/planetscale/skills` @ `999045c` (MIT) — 变更门禁 / 只读盘点 / Vitess 安全评审 / schema 建议循环 |

| dynatrace/* (11) (retired 2026-10-26) | repo (submodule) | `github.com/Dynatrace/dynatrace-for-ai` @ `4f9aa71` (Apache-2.0) — DQL / 日志 / 链路 / 服务 / 成本 / 安全洞察；只装 11 个，平台专属的（aws/azure/gcp/mobile…）留 vendor |

| feishu-kdocs-cli | local（本仓实测沉淀） | 2026-11-14 在 Windows + Cindy 上实测：飞书 `@larksuite/cli` 1.0.100（含 24 个官方 Skill）+ 金山官方 Skill v2.9.6 / `kdocs-cli` 2.9.6 + 三个办公 MCP 端点（飞书 / WPS SkillHub / 腾讯文档）。capability score 9.5 → `SKILL/devops/tier0/` |



### FDE/ — 个人学习库（learning-vault 流程）+ FDE 领域语料

| skill | origin | source |

|-------|--------|--------|

| book-chapter-to-vault | local | distilled from an FDE book (ch2–4)；模板本身 domain-agnostic，FDE 只是 worked example；2026-12-19 修 frontmatter description 冒号未括起 |

| analysis-to-vault | local | distilled from a deep-analysis FDE article；同上，FDE 语料在 `examples/`；2026-12-19 修 frontmatter description 冒号未括起 |



> 本目录不再放 `investment-masters`：它与 FDE 无关（AlphaGBM 投研大师包），已移出，源在 `vendor/investment-masters`（submodule @ `b1a304f`）。



### knowledge-vault/

| skill | origin | source |

|-------|--------|--------|

| family-edu-gamified-skills | sibling (imported 2026-11-08) | `D:\GitRepo-AI\AIGameMaker\family-edu-gamified-skills`（整目录复制：SKILL.md + references/ + assets/，20 个文件）；小学 1–6 年级预习/复习/作业/拓展/兴趣/习惯/家长激励的闯关流程，七角色技能说明 + 协作接口 + 输出模板 |

| deliberate-practice | local (distilled from a lecture) | `C:/Git-repo-my/个人成长/deadlock-improvement-bili/skill/deliberate-practice`（MIT，v2026.11.15.1，`metadata.category: learning`）。把 Akraken 在 Deadlock 讲座里的刻意练习方法收成可执行计划：`references/method.md` 方法论 + `templates/session-card.md` 训练卡 + `examples/` 一份坏卡一份完整卡，随包 `check_plan.py`（在 skill 的 scripts/ 下）做机器校验。容量分 9.30（A3.0 B1.3 C2.0 D2.0 E1.0），5 refs 自包含 |



### game-dev/

| skill | origin | source |

|-------|--------|--------|

| blender-director + 22（blender-modeler / hard-surface / rendering / uv-workflow / environment-artist / horror-style / prop-artist / animation / collision-proxy / compositing / geometry-nodes / hair-groom / lighting / lod-pipeline / physics-sim / qa-review / retopology / rigging / scene-assembly / texture-workflow / vfx-fx / sculpting） | repo (submodule, 评分筛选) | `github.com/arjun988/blender-skills` @ `904f095`（MIT，2.6k star）— `vendor/blender-skills`；上游 94 个 skill 在 `.claude/skills/`（`.cursor/skills/` 是同一批的镜像）。按 `score_skills.py` 评分取 **>=7.0** 的 23 个（blender-director 8.00 最高，全库无 tier0；未装的 71 个分数 5.5–6.99）。**装库时修了引用**：上游把 9 份共享参考放在 `.claude/skills/references/`，每个 skill 用 `../references/x.md` 指过去——单独安装即断。已把用到的 23 份共享文件复制进各自 `references/` 并改写 33 处路径，另修 1 处跨 skill 引用；`check_selfcontained.py` 23/23 OK。安装前静态审查：无危险命令 / 无凭据 / 无外传（仅文档里的环境变量名）；2026-12-19 修 blender-director frontmatter 重复 role 键（保留 orchestrator） |

| cat-game-architecture | local | distilled from GDC 2026 talk (Hao Yang, Tencent Photon) |

| gdd-markdown-template | repo | `github.com/TheLazyHatGuy/GDDMarkdownTemplate`；2026-12-19 修 frontmatter license 冒号未括起 |

| guide-from-probes (retired) | local | from a VibeGames project `.claude/skills/` |

| intro-scene-until-perfect (retired) | local | from `VibeGames/7_hotlineShanghai/.claude/skills/` (see `metadata.sources`) |

| kimi3-game-gen (retired) | local | distilled from KIMI3 research + a VibeGames case |

| phaser-gamedev | local | written (Phaser 3 best practice) |

| playwright-testing (retired) | local | written (Playwright / Vitest / Jest) |

| render-quality-loop (retired) | local | from a VibeGames project `.claude/skills/` |

| single-file-html-game | local | written — `mini-browser-games` convention + tier audit |

| technical-design-document | repo | `github.com/Siitoo/Technical-Design-Document` |

| three-pbr-workflow (retired) | repo | `github.com/vibe-stack/ggez` |

| procedural-3d-scenes | repo (submodule) | `github.com/yhyu13/opus55-3d-games` @ `05966a9` — 上游 `.claude/skills/procedural-3d-scenes`（v1.0.1）：编排「白膜 → 全程序化」两条交付路径，必选其一，Clay 优先；已复制进 `game-dev/procedural-3d-scenes` |

| three-clay-scenes | repo (submodule) | `github.com/yhyu13/opus55-3d-games` @ `05966a9` — 上游 `.claude/skills/three-clay-scenes`（v1.0.1）：白膜/单色/无贴图的第一版交付；已复制进 `game-dev/three-clay-scenes` |

| three-procedural-scenes | repo (submodule) | `github.com/yhyu13/opus55-3d-games` @ `05966a9` — 上游 `.claude/skills/three-procedural-scenes`（v1.0.1）：代码生成几何/材质/贴图/环境的完整版本；已复制进 `game-dev/three-procedural-scenes` |

| ue4-shader-debug | local | written (UE4 shader compile debugging) |

| ue-renderdoc-auto-capture | local | from `~/.kilo/skills` (Kilo Code agent output; RenderDoc/rdc-cli) |

| webapp-testing | repo | `github.com/ComposioHQ/awesome-claude-skills` |

| game-dev-loop | local | written — orchestrator over the 14 game-dev skills (classify → GDD/TDD → scaffold → implement → test/debug → quality → guide → memory) ；2026-10-25 本地 fork：description 首行判别化（消除 shadowing），v1.1.1 |

| ai-3d-toolchain (retired) | local (distilled) | 提炼自 `ooo.run/post/how-to-use-ai-build-3d-games.html`（作者 @Saccc_c）+ 本机 Blender 5.2.2 / blender_mcp 实测：Tripo + Blender CLI/MCP + Unity CLI/MCP + Auto-Rig Pro 组件清单与验收门槛；**Windows 三道墙**（`curl \| sh` 只支持 macOS/Linux、GBK 崩在 emoji 且副作用已发生、Blender 5.x legacy 插件注册姿势） |

| ai-3d-scene-pipeline | local (distilled) | 同上文章的场景段：概念多视角参考图 → 资产分流（Tripo 生成 vs Blender 代码搭建，判据"能否参数化"）→ Tripo 高精度道具 → Blender/Unity 组装 → **独立审查 Agent 多机位盲审**迭代。原文提示词存 `references/prompts.md`，机位表与差异清单格式存 `references/review-loop.md` |

| ai-3d-character-pipeline | local (distilled) | 同上文章的角色段：T-pose 四视图 → Tripo Smart Mesh P2.0（四边面 + 最高精度）→ 白模检查（Texture / Edit Mesh 分支）→ Auto-Rig Pro 绑骨蒙皮 + 三项动作测试 → Mixamo 动作获取与重定向 → IK 手部/道具接触精调。原文提示词存 `references/prompts.md` |

| game-proto-validation-v2 | local (distilled 2026-11-03) | 提炼自 Kimi「游戏开发与创意工作解决方案」（`mp.weixin.qq.com/s/qSwHJXAuAyrjeYXGC3XnFA`，2026-11-02）原型验证段 + 对初版（仅存于 `~/.agents/skills/game-proto-validation`，未入 vault）的自评改进：可判问题模板、砍单顺序、三遍自检协议、固定交付结构、失败出口 。⚠ **v1 已于 2026-11-08 退休**：真身在 2026-11-05 被旧 sync 脚本删除，盘上已无内容；本条只描述 v2 的来源 |

| blender-game-assets-v2 | local (distilled 2026-11-03) | 同上文章美术段 + 初版自评改进：五视图/EEVEE 定死、引擎侧坑（Apply Scale、quad-vs-tri、命名前缀）、超预算四步决策、附带 `scripts/bpy_checks.py` 规格快检脚本 。⚠ **v1 已于 2026-11-08 退休**：真身在 2026-11-05 被旧 sync 脚本删除，盘上已无内容；本条只描述 v2 的来源 |

| engine-project-agent-v2 | local (distilled 2026-11-03) | 同上文章工程段 + 初版自评改进：复现优先与复现失败路径、Unity/UE 30 分钟读图路线、VCS 纪律（生成目录黑名单）、四级验证阶梯、固定格式改动日志 。⚠ **v1 已于 2026-11-08 退休**：真身在 2026-11-05 被旧 sync 脚本删除，盘上已无内容；本条只描述 v2 的来源 |

| game-liveops-assist-v2 | local (distilled 2026-11-03) | 同上文章发行运营段 + 初版自评改进：五类任务拆成 `references/` 按需加载（feedback-triage / localization / moderation / ua-creative / in-game-assistant），各类带固定输出格式与高危上抛规则 。⚠ **v1 已于 2026-11-08 退休**：真身在 2026-11-05 被旧 sync 脚本删除，盘上已无内容；本条只描述 v2 的来源 |

| game-archetype-classifier | local (distilled) | OpenGame TS monorepo — 物理态优先的 2D 原型分类（不按题材名分类） |

| game-asset-art-direction | local (distilled) | OpenGame TS monorepo — 2D 资产/动画/音频提示词与跨文件 key 一致性 |

| game-build-verification | local (distilled) | OpenGame TS monorepo — 发版前静态检查 + build→test→visual 顺序 + 禁止操作表 |

| game-debug | local (distilled) | OpenGame TS monorepo `agent-test/debug-skill` — 常驻 debug protocol（签名/成因/已验证修复） |

| game-dev-agent-workflow | local (distilled) | OpenGame TS monorepo — 2D 模板项目的 7 阶段自主开发流程（`game-dev-loop` 的 2D 具体化） |

| game-gdd-writing | local (distilled) | OpenGame TS monorepo — 每节都是下游构建契约的 GDD 写法（与 `gdd-markdown-template` 互补） |

| game-grid-logic | local (distilled) | OpenGame TS monorepo — 离散网格游戏子类型判别与关卡/难度设计 |

| game-platformer | local (distilled) | OpenGame TS monorepo — 横版重力游戏的移动/战斗/终极技能/敌人 AI |

| game-template | local (distilled) | OpenGame TS monorepo `agent-test/template-skill` — meta-template 与物理态家族演化、稳定性指标 |

| game-template-engineering | local (distilled) | OpenGame TS monorepo — KEEP/COPY/REFERENCE/UPDATE 四种操作纪律与 hook 模式 |

| game-top-down-action | local (distilled) | OpenGame TS monorepo — 俯视动作游戏的 tilemap/arena 子模式与 8 向移动 |

| game-tower-defense | local (distilled) | OpenGame TS monorepo — 塔防核心循环、路径/波次/经济设计 |

| game-ui-heavy-narrative | local (distilled) | OpenGame TS monorepo — UI 驱动型游戏（视觉小说/卡牌/问答）的场景流模式 |

| game-studio-lead / game-design-strategist / game-engineering-lead / game-art-director / game-audio-director / game-quality-lead / game-release-ops-lead (7) | sibling (imported 2026-11-08) | 打包源 `D:\GitRepo-AI\AIGameMaker\documents\skills\dist\<name>.zip`（每个 = SKILL.md + references/{workflow,deliverables,source-map}.md；`game-studio-lead` 另有 handoff-template / role-boundaries）。作者源 = `D:\GitRepo-AI\AIGameMaker\docs\game-dev-studio-skills\roles\0*.md`（角色能力文档，本身无 SKILL.md，不单独安装；`game-development-studio-skills.zip` 是含 `_authoring/` 的聚合包，内容与 7 个单包重复，未整包入库）。SKILL.md 里引用的 `docs/architecture/*.md` 指项目侧文档，不在包内 → 评分 D 列有扣分 |

| fable52-reproduction | local (distilled) | `C:/Git-repo-my/个人成长/fable5.2-repro/packages/fable52-reproduction`（`metadata.provenance: local`，v1.1.0）。把「按网页 Demo 的源码或运行证据复现玩法与画面」收成取证链：source intake、demo forensics、PCG / 材质 / Shader / 世界结构转储、最小可跑切片、小模型任务卡；随包 `assets/schemas/v2/` 七份 JSON Schema 与 forensics / intake / materials / pcg / world 任务模板。容量分 10.0（A3.0 B2.0 C2.0 D2.0 E1.0），41 refs 自包含。同目录另有 `skills/00-orchestrator … 08-validation` 九个阶段子 skill，**本次只纳管主包**，子包仍在 个人成长 |



> **合并记录（2026-10-24）：** 原 `opengame-harness/` 分类（14 个 skill）已并入 `game-dev/`。

> 该分类本身不是 skill、也不构成任何运行时依赖——13 个 skill 均为自包含方法论文档，可单独安装使用。

> 第 14 个 `game-skill` 是唯一绑定 OpenGame 仓库路径（`agent-test/template-skill`、`agent-test/debug-skill`）的，

> 而该仓库不在 `D:\GitRepo-AI` 下，其 `cd agent-test/...` 命令永远无法执行，且内容已被

> `game-template` + `game-debug` + `game-build-verification` 覆盖 → 已归档至 `archived/game-skill/` 并从各 harness 安装目录卸载。



### archived/

| skill | origin | source |

|-------|--------|--------|

| game-skill | local (distilled) | OpenGame TS monorepo `agent-test/template-skill` + `agent-test/debug-skill` 的说明书。**已退役**：仓库不在本机、命令路径失效、方法论已被 `game-template` / `game-debug` / `game-build-verification` 覆盖。仅作出处存档，不再安装 |



### management/

| skill | origin | source |

|-------|--------|--------|

| manage-up-core + 9 (weekly-report, project-update, performance-review, proposal, meeting-summary, quarterly-review, upward-email, one-on-one-prep, style-report) | sibling | `D:\GitRepo-AI\manage-up\skills\<name>` — style-report 合并自 style-alibaba/amazon/bytedance/google/microsoft/tencent 6 个，各自内容在 `style-report/references/` |

| mgmt-discipline | sibling | `D:\GitRepo-AI\mgmt-skill\mgmt-skills\discipline` (+ router SKILL.md) |

| mgmt-individual | sibling | `D:\GitRepo-AI\mgmt-skill\mgmt-skills\individual` (+ router SKILL.md) |

| mgmt-org | sibling | `D:\GitRepo-AI\mgmt-skill\mgmt-skills\org` (+ router SKILL.md) |

| bezos-advisor / god-leader-advisor (retired) / renzhengfei-advisor / zhangyiming-advisor | sibling | `D:\GitRepo-AI\mgmt-skill\advisor-skills\<name>.md` |

| qiushi-methodology (11: 矛盾分析/实践论/群众路线/集中力量/调查研究/批评自我批评/统筹兼顾/持久战/星星之火/武装思想/workflows) | local | distilled from Mao 求是 methodology (原著依据 in `original-texts.md`) |

| opc-orchestrator | local (distilled 2026-11-12, 入库 2026-11-20) | WorkBuddy 插件市场 `experts/plugins/opc-team/skills`（方法论出处 `https://ft07.com`《一人企业方法论》第二版）整团蒸馏成一个自包含 skill：父级 orchestrator 新写，8 个阶段 skill（opc-resource-audit / -niche-positioning / -value-proposition / -business-model-design / -mvp-designer / -conversion-loop / -asset-ops / -dashboard-review）作为 payload 收在 `skills/` 下，**不单独进安装清单**。入库时修的：`SKILL.md` 声明必读必写的 `state/assumptions.json` 原先既不进模板也不进 `init_opc_doc.py`（首跑必读一个不存在的文件），已补 `templates/state-assumptions.json` + 脚本条目。容量分 10.0，`check_selfcontained.py` 19 refs 全通过，`init_opc_doc.py` 实跑幂等 |

| torchcookpackopt-weekly-report | local | written for the torchcookpackopt project — moved to `archived/` (project-specific, not active) |

| management-loop | local | written — router/orchestrator over the management skills (report / advice / knowledge / methodology clusters) |

| style-alibaba | local (from user's own store) | `~/.claude/skills/style-alibaba` (2026-10-25 提升进 vault)；与 `style-report/references/` 中的阿里双轨制内容同源；2026-10-25 description 首行判别化，v1.0.0 |

| style-amazon | local (from user's own store) | `~/.claude/skills/style-amazon` (2026-10-25 提升进 vault)；与 `style-report/references/` 中的 Amazon 叙事内容同源；2026-10-25 description 首行判别化，v1.0.0 |

| style-bytedance | local (from user's own store) | `~/.claude/skills/style-bytedance` (2026-10-25 提升进 vault)；与 `style-report/references/` 中的字节 OKR 内容同源；2026-10-25 description 首行判别化，v1.0.0 |

| style-google | local (from user's own store) | `~/.claude/skills/style-google` (2026-10-25 提升进 vault)；与 `style-report/references/` 中的 Google OKR/GRAD 内容同源；2026-10-25 description 首行判别化，v1.0.0 |

| style-microsoft | local (from user's own store) | `~/.claude/skills/style-microsoft` (2026-10-25 提升进 vault)；与 `style-report/references/` 中的 Microsoft Connects 内容同源；2026-10-25 description 首行判别化，v1.0.0 |

| process-motivation-design + 3 (process-reward-boost / process-friction-cut / action-substitution) | local (distilled from video) | B 站《长期持续做事，只能靠足够的低级动力》`BV1Evnb6eEbS`（UP 主：奥德修斯的绳索）；素材在 `C:\Git-repo-my\个人成长/bili-low-level-motivation`。父 skill 按「能开始吗 / 能维持吗 / 做不做得到还是停不下」三问路由到三个子 skill；**装进 vault 时修了 9 处跨目录引用**：原版用 `../process-friction-cut/SKILL.md` 指向同级包，只在四个包并排安装时才解析得开，已全部改成按 skill 名引用（父子关系仍写在 description 里）。自包含校验：`docs/skill-capacity-audit/check_selfcontained.py` 7/7 OK |

| style-tencent | local (from user's own store) | `~/.claude/skills/style-tencent` (2026-10-25 提升进 vault)；与 `style-report/references/` 中的腾讯产品指标内容同源；2026-10-25 description 首行判别化，v1.0.0 |

| doubaofeishu_industry-analysis | local (distilled 2026-11-10) | 上游为单篇方法稿、**没有 SKILL.md**：`F:\XD\DistillSkills\飞书豆包distill\doubao-industry-analysis（行业分析报告）.md`（16 KB，逐字收录在 `references/industry-analysis-report-source.md`），本 vault 补写指针层 SKILL.md。内容 = 行业深度报告的五条质量标准 + 判断主线底稿（七格表/三情景/子命题）+ 五大板块 + 三级数据分级 + 六步流程 + 12 条硬约束 + 交付标准，外加**飞书文档写作方法论**（四原则/三类模板/五步流程/操作实践/常见坑） |



### math/

| skill | origin | source |

|-------|--------|--------|

| rigorous-proof | local | written from scratch |



### software-development/mattpocock/（原 MattSkills/，2026-10-24 迁移）

| skill | origin | source |

|-------|--------|--------|

| 19 kept (engineering 17 + productivity grilling/handoff) | repo (submodule) + local fork | upstream `github.com/mattpocock/skills` (MIT) 已挂为 `vendor/mattpocock-skills` submodule @ `5beb35b`（2026-10-19）；本目录是**裁剪过的 fork**：base ≈ `e38b908`（2026-08-19），裁掉 16 个（in-progress/ + misc/ + productivity aliases/non-dev + grill-with-docs），recoverable via submodule or `npx skills add matt-pocock`。**本地 delta（勿被 upstream 覆盖）**：`tdd/SKILL.md` +25 行 DoD laws（vault commit `f9d9280`）；`resolving-merge-conflicts` 保留为 skill（upstream 已从 skills/ 移除）；`~/.kilo/skills` 内 19 个安装副本与本目录 byte-identical，更新 upstream 后需手动 re-apply delta 再镜像 |

| grill-me | repo (submodule) + local fork | `github.com/mattpocock/skills` (MIT) 的 productivity 家族（vault 内 19 个已保留）；本 skill 2026-10-25 从用户 store 提升进 vault，description 首行判别化（只追问、不产出文档），v1.0.0 |

| grill-with-docs | repo (submodule) + local fork | `github.com/mattpocock/skills` (MIT) 的 productivity 家族；本 skill 2026-10-25 从用户 store 提升进 vault，description 首行判别化（追问 + ADR/术语表），v1.0.0 |



### software-development/

| skill | origin | source |

|-------|--------|--------|

| pstack | repo (host-neutral port) | `github.com/cursor/plugins` 的 `pstack` @ `e58dd043600587dbaf58ba315e7f2b38373eeb43`（MIT，v0.15.44，2026-11-19 移植）。整棵上游树复制到 `SKILL/software-development/tier0/pstack/references/upstream/`；内层 61 个 `SKILL.md` 改名为 `RULE.md`，避免 `build-manifest.ps1` 把 58 个内层 skill 误认成独立安装项；所有 `SKILL.md` 文本引用同步改写。新增宿主无关层：`SKILL/software-development/tier0/pstack/RULES.md`（人机共用规矩）、`SKILL/software-development/tier0/pstack/TEAM.md`（角色/门禁/证据标准）、`SKILL/software-development/tier0/pstack/HOST-ADAPTER.md`（Cindy/Claude Code/Codex/普通 LLM 能力探测与降级）、`SKILL/software-development/tier0/pstack/models.md`、`SKILL/software-development/tier0/pstack/scripts/pstack.mjs`（任务脚手架 + 证据检查）、`SKILL/software-development/tier0/pstack/references/templates/`、`SKILL/software-development/tier0/pstack/examples/sample-task/`，以及 58/22/24 三个路由索引。不依赖 Cursor/Claude Code/Grok 插件市场或 `~/.cursor/rules`。v0.1.0 |

| agent-desktop | repo (extracted from a CLI's bundled skill) | `github.com/vercel-labs/agent-desktop`（Apache-2.0，npm `agent-desktop` v1.0.2）；用 `agent-desktop skills get desktop|platform|<reference>` 导出，导出脚本见 `C:/Git-repo-my/个人成长/bili-ai-desktop-control/export_skill.py`。桌面操控走 OS 无障碍树（不截图、不靠像素）；SKILL.md 正文 + `references/` 5 份（platform / commands-observation / commands-interaction / commands-system / workflows）。装进 vault 时修了 1 处引用歧义：正文 `commands-system.md` 改为 `references/commands-system.md` |

| agent-eval-loop | local (distilled from a talk) | 素材在 `C:/Git-repo-my/个人成长/agent-eval-from-spacexai/skill/agent-eval-loop`（MIT）。方法论 skill：给任何 agent 工作流搭 Skill + Eval + Verification 三件套，再沿信任曲线从本地观察升到云端自动化。随包 4 份 references（eval-playbook / skill-design / trust-curve / verification-patterns）、`scripts/eval-runner.sh`、2 个模板，以及 `examples/01-bug-repro-skill` 示例。评分 9.70（tier0），`check_selfcontained.py` 14 refs 全通过；缺陷：正文用 ``/loop`` 指斜杠命令，曾让自包含检查器误判为绝对路径，已在检查器中修正 |

| aisides-ai-self-review | local | written for the AISides project |

| debugger-persona (retired) | local | written — debug diagnosis + Chinese doc writing + code discipline persona |

| journey | local | written (two-column ME/YOU history) |

| software-dev-loop | local | written — composes goal / docs / test / memory into one dev loop ；2026-10-25 本地 fork：description 首行判别化（消除 shadowing），v1.3.1 |

| llm-friendly-dsl-verification | local (distilled) | distilled from gdsl project — `D:\GitRepo-My\godot` (Godot GDExtension recipe-DSL methodology: compile→run→semantic-golden→fix-feedback→scene closed loop) |

| technical-research-analysis-doc | local | written — TorchLight 调研分析 format |

| skill-auto-improve-mirror (retired) | local | written by agent (Hermes) — skill improvement + version-aware cross-harness mirror (scripts/mirror_agent_skills.py) |

| multi-agent-repo-governance | local (distilled 2026-11-08) | 从 Aholo 黑客松仓 `yhyu13/Hackthon_Aholo_20261107` 的 R1~R5 治理体系蒸馏成**通用**多 Agent 协作仓骨架：`templates/AGENTS.md`（五条硬规则 + 提交格式 + 命名 + §1.5 引用检查归属分级）、5 个脚本（pre-merge-check / new-slice / pr-grade / check-refs）、2 个 workflow（pr-gate 五闸门 / dev-sync）、`.agent-gate.conf` 配置化项目特定项、docs 目录骨架；`references/` 4 篇讲治理模型、CI 闸门与账单假红排障、文档正本与引用三级分类、10 个真实踩过的坑。全部引用相对路径，自带检查器自检（0 处不可达引用）；v1.0.0 。版本沿革：v1.0.0 初版 → v1.1.0 模板 pr-grade.sh 补 `--check-refs`（初版从本仓 main 拷模板时该子检查还在分支上，导致装完第 5 个闸门必然失败）→ v1.1.1 模板治理面自保护（`.agent-gate.conf` 能覆盖 `GOV_PATHS_RE`，故把它无条件并入生效正则） → v1.2.0（2026-11-12）ci-gates.md 新增「七个自举陷阱」：作者不能自审导致单管理员死锁、跳过的 required check 永久阻塞（开关须做进检查内部）、rerun 重放旧 workflow、检查代码取自 PR head 的自举悖论、外部扫描器只读默认分支配置、enforce_admins 无旁路、整批搬移把变更检查变成历史债务扫描器；另加「生成物路径陷阱」一节（manifest 类脚本必须按相对路径过滤，判据是干净树上重生成零 diff） |

| governance-doc-design | local (distilled) | distilled from `F:\XD\git-repo\cindy\docs` conventions (product/design/dev/legal rule buckets, 状态+读取时机+事实来源 skeleton, append-only decision log) |

| truth-seeking-research | local | 用户系统提示词蒸馏：求真优先、0–4 级可信度、检索边界、脚本计算、固定输出格式（英文改写 → 结论先行 → `[判断与建议]` → 免责声明）。**2026-11-01 v1.1.0**：输出格式改为「结论粗体/标题 + 数字带口径加下划线 + 结尾 ROI 对照表（我n/你n × 代价/影响/ROI）+ 必答 ROI」，检查清单加 2 条；改动源头为 `~/.claude/skills` 实体副本。分发：vault → `~/.claude/skills`（实体）→ `~/.codex/skills`、`~/.kilo/skills`、`~/.agents/skills`（junction 视图）+ `%LOCALAPPDATA%\hermes\skills\software-development\`（副本） |

| prompt-pro | local | 用户本地 skill：`C:\Users\yuhang\.minimax\skills\prompt-pro`。把粗请求补成可执行提纲（目标/验收/范围/约束/输出 五槽位），先 grounding 再落笔，提纲不单独成篇。先看真实系统再下笔的纪律 + 缺信息则问。**2026-11-01 v1.1.0**：Output contract 增加「结尾 ROI 对照表（我n/你n）+ 结论加粗/标题 + 数字带单位下划线」，与全局输出规则对齐。分发：vault → `~/.claude/skills`（实体）→ `~/.codex/skills`、`~/.kilo/skills`、`~/.agents/skills`（junction 视图） |

| skill-distill | local | 用户贴出的 skill 文本（原出处未指明，标记 local）。会后沉淀流水线：四道闸（可复用/有判断/有证据/有边界）+ 粒度 + 归属 + 三段式写法 + 防重复防膨胀 + PR 流程 + 自检清单 + 红线。规范 skill 沉淀本身。**2026-11-01 v1.1.0**：自检清单加「收尾汇报用 ROI 对照表，不用反问」，与全局输出规则对齐。分发：vault → `~/.claude/skills`（实体）→ `~/.codex/skills`、`~/.kilo/skills`、`~/.agents/skills`（junction 视图） |

| perf-tracking-platform | local (imported) | 用户提供：`C:\Users\1\Downloads\perf-tracking-platform`（XD 游戏引擎侧「性能跟踪分析平台」领域知识与工作指引：OKR/进度快照、指标口径、瓶颈判定、看板与报告要求；进度以 Feishu 进度文档为准）。分发：vault → `~/.claude/skills`（实体）→ `~/.codex/skills`、`~/.kilo/skills`、`~/.agents/skills`（junction 视图） |

| brainstorming / systematic-debugging / writing-plans (retired) / writing-skills (retired) / verification-before-completion / using-git-worktrees / receiving-code-review / requesting-code-review (retired) | repo (submodule) | `github.com/obra/superpowers` @ `2ce8aa1` (MIT) — 上游 `skills/<name>`；只装 8 个方法论 skill，`executing-plans` `finishing-a-development-branch` `subagent-driven-development` `using-superpowers` `diagnosing-superpowers` `dispatching-parallel-agents` 与 vault 自有 `software-dev-loop` / `tdd` / `diagnosing-bugs` 重叠，留 vendor |

| skill-inspector | repo (submodule) | `github.com/NVIDIA/SkillSpector` @ `d7338f5` (Apache-2.0) — 上游 `skills/skill-inspector`：装第三方 skill 前的注入/外泄/供应链扫描（**建议作为以后装任何第三方 pack 的前置闸**） |

| skillopt-sleep | repo (submodule) | `github.com/microsoft/SkillOpt` @ `84b36cd` (MIT) — 上游 `plugins/claude-code/skills/skillopt-sleep`：让 agent 自我优化 skill（配套 prompt 模板在 `skillopt/prompts/`，未装） |

| distilly | repo (submodule) | `github.com/titanwings/distilly` @ `0afc45c` (MIT) — 上游根即 skill（分支 `dot-skill`）：Work + Persona 分离的蒸馏流程；裁剪掉 `tests/` `.github/` |

| skill-doctor | local (distilled from a talk) | 上游方法 `github.com/warpdotdev/common-skills` 的 `.agents/skills/skill-doctor`（MIT，2026-11-11 抓取；沿用了它的四维标签语义、`insufficient_evidence` 规则、加权公式与「只从失败会话取证」的改写纪律），讲解为 B 站 `BV1dYt46kEMw`《Skill Doctor：会自我改进的 Agent》（531.64 秒），交付在 `C:/Git-repo-my/个人成长/skill-doctor-bili/`。用途：从真实会话记录给 Agent 与它用的 Skill 打分，只按失败会话取证起草一处最小改动，再走 PR + 人审 + 回滚 + 黄金集回归；正文、脚本、模板、闸门与边界为本版重写。原版依赖它自己的会话收集器与报告渲染器，本版收成 3 个可独立跑的脚本（收集校验 / 加权计分 / 改动闸门）加 `scripts/selftest.py`。容量分 10.0（A3.0 B2.0 C2.0 D2.0 E1.0），78 refs 自包含 |

| pstack-trust-ladder | local | `C:/Git-repo-my/个人成长/pstack-ai-automation/review/incoming/pstack-trust-ladder`（MIT，v1.0.0）。按「人该看证据 / 抽查 / 继续盯」三档给出信任阶梯，配 `scripts/check_ladder.py` 与 `agents/openai.yaml`。**导入的是 store 里 2026-11-15 的当前版**：它把 description 改成判别式触发语（「同一个 AI 错误反复出现」而非抽象的「AI 协作错误」），个人成长 的快照还停在 11-14 的旧描述。容量分 9.50（A2.5 B2.0 C2.0 D2.0 E1.0），28 refs 自包含 |

| next-token-agent-loop | local (distilled from a talk) | `C:/Git-repo-my/个人成长/ai-engineering-leap-BV1xsWQ6nEky/skills/next-token-agent-loop`（v2026.11.14）。排查「Agent 该调工具却没调 / 拿陈旧记忆答 / 停在错的一步」的账本式方法：`templates/` 的 CASE + CHECK + SOURCES + TRACE 四件套、`examples/filesystem-gap/` 一份完整案例、`demo/` 可复现的输入输出，随包 `check_case.py`（在 skill 的 scripts/ 下）。**store 版比 个人成长 版少一个 `review/` 目录**（评审快照，不进安装面），本次取 store 版。容量分 9.30，9 refs 自包含 |

| skill-trigger | local (distilled from a video) | `C:/Git-repo-my/个人成长/skill-trigger`（MIT，v2026.11.15.4，`metadata.source: BV1BqnJ63E4h`）。写「会在该用时被 Agent 自己选中」的 Skill：description 怎么判别化、正文多长、步骤该多死、要不要放脚本、谁来验收、模型升级后怎么删旧补丁；`references/` 六份（claims / description / maintenance / perplexity-six / pocock-manual / verification-trust），随包 `check_skill.py`（在 skill 的 scripts/ 下）。容量分 9.30，7 refs 自包含 |

| long-ai-project | local (distilled from a video, imported 2026-11-18) | 只在 store 存在；`metadata.source: oil欧呦 BV1rPWd6nEpP`，vault 与 manifest 都没有。内容：把长期 AI 开发复杂项目的经验收成治理流程——多轮功能迭代、多模型分工、工作区并行、测试分层、文档巡检、缺陷止损、发布回滚。容量分 9.30（A3.0 B1.3 C2.0 D2.0 E1.0），5 refs 自包含 |

| quality-first-delivery | local (imported 2026-11-18) | 只在 store 存在；`metadata.provenance: local`。内容：复杂交互 / 视觉 / 游戏 / 软件产物按证据化的质量线交付，而不是对着功能清单打勾；`references/` + `scripts/` 共 9 个文件。评审史在个人成长账本里：初版 7.0，2026.11.14.5 复核 8.0 HIGH。容量分 9.20（A3.0 B1.7 C1.5 D2.0 E1.0），6 refs 自包含 |
| testing-workbench | local | written 2026-12-16 — 通用单文件测试 Workbench：先定验收线，再做服务端/构建/真机/边界分层取证，产出脱敏、自包含、离线可打开的 HTML；来自 PBL 测试服 Pad 火山 ASR 验收（issue #332）的沉淀；随包附 HTML 构建脚本与示例 manifest，v1.0.0 |



### video/

| skill | origin | source |

|-------|--------|--------|

| bili-video-brief | local (distilled 2026-11-17) | 从 `C:/Git-repo-my/个人成长/herdr-multi-agent-BV1xz8Y6SEX1` 的一次真实交付蒸馏：BV1xz8Y6SEX1《多Agent瓶颈是人类注意力，是时候使用 Herdr 了》562 秒中文原片。交付为 216 行逐字稿（93 条校正）、12 章摘要（13 条整句引语全部回溯成功）、15 页课件、17 段口播 228.09 秒 1920×1080 MP4（6843 帧、3.71 汉字/秒）。沉淀的是摘要优先的纪律与可执行闸门：取源探字幕、分块转写、校正账本命中 0 次即失败、摘要时间戳与引语回溯、课件结构检查、口播真实时长排轴。容量分 10.0（A3.0 B2.0 C2.0 D2.0 E1.0，断链 0）；三轮独立评审 5.65 → 5.60 → 8.8 HIGH，阻断项已逐条关闭；评审记录在 `C:/Git-repo-my/个人成长/agent-skill-vote/`。 |

| ai-video-production | local (distilled) | 余弦博客《用 Opus 5.5 做视频：制作流程与提示词资源记录》(2026-09-27) + 已 vendor 的开源 skill 清单；含 `references/prompts.md`（提示词模板）与 `references/resources.md`（仓库/工具清单）。分发：vault → `~/.claude/skills`（实体）→ `~/.codex/skills`、`~/.kilo/skills`、`~/.agents/skills`（junction 视图） |

| h3-seedance-prompt-library | local (HOST import) | 用户本机已装 skill：`C:\Users\XINDONG\.claude\skills\h3-seedance-prompt-library`（canonical；`~/.agents/skills` 为 junction view）。无上游 git 仓库，`NOTICE.md` 声明自有内容 MIT、官方原件不随包分发。MiniMax H3（海螺 03）三字段 + Seedance 2.5 七段提示词库：22 个维度共 603 条可拼装片段、`agents/h3-seedance-translator.md` 翻译 Agent、`library/intel/` 官方原件差异清单。**导入时未改动内容**（与源树哈希 `1788110e…` 一致）；已知缺陷见 `SKILL_CANDIDATES.md` #52–#54 |

| remotion-best-practices (retired) / -create / -render / -captions / -markup / -multimedia / -maps / -interactivity / -docs / -saas / -studio / -upgrade | repo (submodule) | `github.com/remotion-dev/skills` @ `6c67adc` — Remotion 官方 Agent Skills（12 个），上游 `skills/<name>` |

| anidoodle | repo (submodule) | `github.com/alexgreensh/anidoodle` @ `f746cbd` — 手绘风插画与动画（自带配乐与故事线） |

| guizang-product-video-skill | repo (submodule) | `github.com/op7418/guizang-product-video-skill` @ `18842e0` — 读代码库做产品更新宣传片 |

| video-use | repo (submodule) | `github.com/browser-use/video-use` @ `43cfc56` — Agent 剪真实素材（上游根 SKILL.md） |

| manim-video | repo (submodule) | `github.com/browser-use/video-use` @ `43cfc56` — 上游 `skills/manim-video` |

| make-interfaces-feel-better | repo (submodule) | `github.com/jakubkrehel/make-interfaces-feel-better` @ `35545ea` — UI 与动效细节打磨 |

| onetake | repo (submodule) | `github.com/feitangyuan/onetake` @ `013a61a` — 一镜到底产品发布片（PolyForm Noncommercial；样片 mp4 未复制） |

| lemo-opuscar | repo (submodule) | `github.com/lemomo-ai/lemo-opuscar` @ `413a6bd` — 39 种纯代码影片风格库 |

| bili-video-repack | local (distilled from video + skill eval) | B 站《调情力：会让你的生活更美好》`BV1bCn36NEF1`（12:21，UP 主：脑神经科学）；素材在 `C:\Git-repo-my\个人成长/flirting-power-motion`。把一支 B 站视频重做成「中文 PPT + 口播动效网页 + MP4」三件套；bathtub 版（baseline）与本 skill（with-skill）做过对照 eval，见同目录 `qa/eval/verdict.md`——差距在「照抄能否跑通」：baseline 的 yt-dlp/faster-whisper/edge-tts/soffice 四步在本机跑不起来。**装进 vault 时修了 2 处非自包含引用**：写死的 `~/.minimax/skills/...` 复制路径改为「本 skill 目录」；外部绝对路径 `render_pptx.py` 已随包复制进 `scripts/` |

| motion-showreel | repo (submodule) | `github.com/ConardLi/garden-skills` @ `2b9a893` (MIT) — `vendor/garden-skills`；已复制进 `video/motion-showreel`（上游 `skills/motion-showreel`，整目录含 `references/styles/` 40 风格、`scripts/` 渲染与质检工具、`assets/` starter+editor）。代码渲染动效视频：页面暴露确定性 `render(t)` → Playwright 逐帧截图 → ffmpeg 合成 MP4，画面/口播/配乐共用 `timeline.js`，最长 20 分钟；先预览后导出。安装前经 skill-inspector 静态人工审查（无注入/外传；仅调用本机 ffmpeg/python 与用户自备 key 的 Gemini/MiniMax TTS）。仓库另含 beautiful-article / gpt-image-2 / kb-retriever / web-design-engineer / web-video-presentation 未安装 |

| mengto/* (29) | repo (submodule, 筛选) | `github.com/MengTo/Skills` @ `398cd41` — `3d/`(16) + `media/`(2) + `codex/`(11)；`web-design/`、`game-*/`、`illustration/` 未复制 |

| kinetic-reel (retired) | repo (submodule) | `github.com/tuzhechen2005/opus-video-skills` @ `59744a6` — 纯代码动效字 reel：Canvas 2D + three.js 生成层 + WebGL 后期，无头 Chrome 逐帧 + ffmpeg 编码，Node 按同一份 `cues.js` 合成节拍对齐配乐；上游 `skills/kinetic-reel`；已复制进 `video/kinetic-reel` |

| painted-animation (retired) | repo (submodule) | `github.com/tuzhechen2005/opus-video-skills` @ `59744a6` — p5.js + p5.brush 手绘水彩/墨线动画：逐帧渲染、模型表（emotions/views）、音乐与歌词同步；上游 `skills/painted-animation`；已复制进 `video/painted-animation` |

| opus-video-prompts | repo (submodule, 补写指针层) | `github.com/joeseesun/opus-video-prompts` @ `7977c80` — 上游**没有 SKILL.md**（18 份提示词 + 54 案例 `cases.json` + README），本 vault 补写一层指针式 SKILL.md（说明怎么挑提示词、技术路线与边界）；上游原文逐字保留；已复制进 `video/opus-video-prompts` |

| video-shotcraft (retired) | repo (submodule) | `github.com/Vincentwei1021/video-shotcraft` @ `43bd349` (Apache-2.0) — 上游根即 skill（152 张 shot recipe 卡片 + 209 段 motion preview）；裁剪掉 `assets/ demos/ gallery/ videos/ workbench/ publish/`（保留 `references/ shot-polish/ template/`） |

| ffmpeg / moviepy (retired) / elevenlabs (retired) / playwright-recording (retired) / qwen-edit (retired) / ideogram4 (retired) / ltx2 (retired) / acestep (retired) / runpod (retired) / synthetic-ui-demo (retired) / video_toolkit (retired) | repo (submodule) | `github.com/digitalsamba/claude-code-video-toolkit` @ `da3f474` (MIT) — 上游 `.claude/skills/<name>`（11 个）+ `skills/openclaw-video-toolkit`；`video_toolkit` 的 frontmatter 名是 `video_toolkit`，目录按其改名；`remotion` / `remotion-official` / `frontend-design` 未装（与 vault 既有 remotion 系列 / taste-frontend 重叠） |

| remotion-video-engineering-distilled | local (imported 2026-11-08) | 源：`E:\XD\P4V\tl_yuhang_preUGS\frontend\trunk\Remotion视频工程技能蒸馏\remotion-video-engineering-distilled\`（SKILL.md + 11 份 `references/0*.md` + `scripts/`，共 13 个文件；同目录的 zip 是同一内容的打包副本）。Remotion 工程知识蒸馏：架构 / core composition / 渲染管线 / Studio 与 devtools / 云端规模化 / Player 嵌入 / 生态特效 / 资产与字幕 / AI 集成 / 质量验收 / 用法配方 / 源索引 |

| hyperframes-video-director | local (wrapper 2026-11-09) | 上游**没有 SKILL.md**：源 `E:\XD\P4V\tl_yuhang_preUGS\frontend\trunk\我的SKILL\HyperFrames视频导演\` 只有 7 份整理稿（README / 总览 / 能力路由 / 制作方法 / 验收规则 / 项目卡模板 / 来源与依赖），逐字收录进 `references/`，本 vault 补写指针层 SKILL.md（状态判断 → 选路线 → flow/storyboard/mode → 项目卡 → 分阶段验收）。**可用性矩阵写进正文**：被路由的 19 个 skill 本机只有 `hyperframes`、`slideshow` 两个，其余明确标"未安装，不要假装有"。 |

| course-repack | local (distilled 2026-11-14) | `C:/Git-repo-my/个人成长/course-repack`（MIT，v2026.11.14）。整门多集网课（几十到上百节）→ 分集 PPTX + 口播成片 + 内嵌字幕 / SRT，随包 6 个机器验收闸（内容 / 版式 / 字幕 / 影像 / 可见性 / 附件）。与 film-repack、video-to-deck-reel 按「集数 × 片长」分流：整门课走这个，单支长片走 film-repack，单支中文讲解走 video-to-deck-reel。容量分 10.0（A3.0 B2.0 C2.0 D2.0 E1.0），42 refs 自包含 |

| film-repack | local (distilled 2026-11-17) | `C:/Git-repo-my/个人成长/musk-work-method/skill/film-repack`（MIT，v2026.11.17）。30 分钟以上的纪录片 / 访谈 / 长演讲（含英文等非中文原声）→ 带原片时间码的逐字稿 + 可核对的中文压缩总结 + 带原片静帧的 PPTX + 用 motion-showreel 渲染的 1920×1080 口播 MP4。容量分 10.0（A3.0 B2.0 C2.0 D2.0 E1.0），62 refs 自包含 |

| video-to-deck-reel | local (distilled 2026-11-17) | `C:/Git-repo-my/个人成长/skill-build/video-to-deck-reel`（MIT，v2026.11.17）。一条命令把单支中文讲解视频跑成课件 + 可播放的画布口播网页 + 1920×1080 MP4（取源 → 转写 → 口播 → 时间轴 → 逐帧渲染 → 合成 → 查错）。容量分 10.0（A3.0 B2.0 C2.0 D2.0 E1.0），128 refs 自包含 |

| deliberate-practice-talk | local (distilled from a video) | `C:/Git-repo-my/个人成长/deadlock-improvement-bili/skill/deliberate-practice-talk`（MIT，v2026.11.15）。把「刻意练习 / 复盘 / 变强方法」类讲解视频做成可核对的中文总结 + 课件 + 口播成片；纪律是引语与数字必须能回溯到原片（`references/claims.md` 是判据，`examples/bad-number.json` 是反例），随包 `check_talk.py`（在 skill 的 scripts/ 下）。与 talk-repack / bili-video-repack 的分工：这支只吃「方法论讲解」题材。容量分 9.30，3 refs 自包含 |

| bili-talk-showreel | local (distilled, imported 2026-11-18) | 只在 store 存在，v2026.11.14，MIT。把已有逐字稿或可转写的 B 站讲解视频做成中文课件 + 画布口播网页 + 1920×1080 MP4；与 bili-talk-repack（DOM 成片）、bili-video-repack（MiniMax 流程）、course-repack（多集课程）按产物形态分流。容量分 9.50（A2.5 B2.0 C2.0 D2.0 E1.0），41 refs 自包含 |



### vendor/

| skill | origin | source |

|-------|--------|--------|

| anthropics-skills (19 upstream) | repo (submodule) | `github.com/anthropics/skills` pinned @ `dbd4588f9e1033efb41dad4bef2f7947c8993d44` — submodule 路径 `vendor/anthropics-skills`，**不复制进分类目录**；用户级分发时从 `vendor/anthropics-skills/skills/<name>` 取 |

| tripo-skills (`tripo-3d-generation (retired)`) | repo (submodule) | `github.com/meterlong/tripo-skills` @ `ce707a6` — submodule 路径 `vendor/tripo-skills`；上游 SKILL.md 在仓库根，用户级实体装到 `~/.claude/skills/tripo-3d-generation`（**不复制进 game-dev/**，分发时从 `vendor/tripo-skills` 取） |

| blender-mcp | repo (submodule) | `github.com/ahujasid/blender-mcp` @ `febcd90` — submodule 路径 `vendor/blender-mcp`（MCP server + Blender 插件源码；安装陷阱见 `game-dev/ai-3d-toolchain`） |

| tripo-3d-for-blender | repo (submodule) | `github.com/Tripo-Developer/tripo-3d-for-blender` @ `d65412f` — submodule 路径 `vendor/tripo-3d-for-blender`（Tripo 官方 Blender 插件，MIT） |

| unity-mcp | repo (submodule) | `github.com/CoplayDev/unity-mcp` @ `ed4e205` — submodule 路径 `vendor/unity-mcp`（MCP for Unity，MIT；官方 Unity MCP 走 Unity 6.3 `com.unity.ai.assistant` 包） |

| remotion-skills (12 upstream) | repo (submodule) | `github.com/remotion-dev/skills` @ `6c67adc` — submodule 路径 `vendor/remotion-skills`；上游在 `skills/<name>`，**已复制进 `video/remotion-*`**（12 个） |

| anidoodle | repo (submodule) | `github.com/alexgreensh/anidoodle` @ `f746cbd` — `vendor/anidoodle`；已复制进 `video/anidoodle` |

| guizang-product-video-skill | repo (submodule) | `github.com/op7418/guizang-product-video-skill` @ `18842e0` — `vendor/guizang-product-video-skill`；已复制进 `video/guizang-product-video-skill` |

| video-use (+ manim-video) | repo (submodule) | `github.com/browser-use/video-use` @ `43cfc56` — `vendor/video-use`；已复制进 `video/video-use`（上游根 SKILL.md）与 `video/manim-video`（上游 `skills/manim-video`） |

| make-interfaces-feel-better | repo (submodule) | `github.com/jakubkrehel/make-interfaces-feel-better` @ `35545ea` — `vendor/make-interfaces-feel-better`；已复制进 `video/make-interfaces-feel-better`（上游在 `skills/<name>`） |

| onetake | repo (submodule) | `github.com/feitangyuan/onetake` @ `013a61a` — `vendor/onetake`；已复制进 `video/onetake`（PolyForm Noncommercial；**未复制 `cases/*.mp4` 与 `assets/*.gif`**，只保留 README 与 logo，样片看 vendor） |

| mengto-skills | repo (submodule) | `github.com/MengTo/Skills` @ `398cd41` — `vendor/mengto-skills`；**筛选复制**进 `video/mengto/`：`3d/`(16) + `media/`(2) + `codex/`(11，视频/动画/审查相关)；`web-design/`(85MB)、`game-*/`、`illustration/` 未复制 |

| lemo-opuscar | repo (submodule) | `github.com/lemomo-ai/lemo-opuscar` @ `413a6bd` — `vendor/lemo-opuscar`；已复制进 `video/lemo-opuscar`（上游在 `plugin/skills/lemo-opuscar`，脚本运行时会自行 clone 完整库） |

| awesome-opus-5-5-videos | repo (submodule) | `github.com/athemeroy/awesome-opus-5-5-videos` @ `87e5cbf` — `vendor/awesome-opus-5-5-videos`（纯资料：1000+ 视频索引，不装成 skill） |

| awesome-claude-video | repo (submodule) | `github.com/opusvideo/awesome-claude-video` @ `4b74fdb` — `vendor/awesome-claude-video`（纯资料） |

| awesome-opus-5.5-video | repo (submodule) | `github.com/zhuyansen/awesome-opus-5.5-video` @ `a359f1c` — `vendor/awesome-opus-5.5-video`（纯资料） |

| awesome-claude-video-skills | repo (submodule) | `github.com/zhuyansen/awesome-claude-video-skills` @ `a613dcc` — `vendor/awesome-claude-video-skills`（纯资料：180 个开源视频 skill 索引 + 安全评级） |

| ai-animation-skill | repo (submodule) | `github.com/Unclecheng-li/AI-Animation-Skill` @ `4b107dd` — 科普文本 → 仿 PPT 轮播单页 HTML（含 14 个 Animation 模板），MIT；**只 vendor 不装**：产物是 HTML 演示，与 `frontend-slides` / `html-ppt` 重叠 |

| frontend-slides (retired) | repo (submodule) | `github.com/zarazhangrui/frontend-slides` @ `9906a34` — 单文件零依赖 HTML 演示（bold-template-pack / STYLE_PRESETS / viewport-base.css），MIT；已由并行会话装进 `design/frontend-slides`（它的 `html-slides` router 依赖它） |

| generating-slides | repo (submodule) | `github.com/whq217/generating-slides` @ `0e2fa3a` — 自述「基于 Zara Zhang 的 Frontend Slides 二次开发」：22 套风格预设 + 七阶段引导 + 版面率/字号/秩序三层硬约束 + 机验脚本 + P 键出 PDF；**只 vendor 不装**：与已装的 `frontend-slides` 是同一条工作流的前后版本 |

| html-ppt-skill | repo (submodule) | `github.com/lewislulu/html-ppt-skill` @ `fd16290` — `vendor/html-ppt-skill`（上游仓库根即 skill）；MIT；已复制进 `design/html-ppt` |

| opus-video-prompts | repo (submodule) | `github.com/joeseesun/opus-video-prompts` @ `7977c80` — `vendor/opus-video-prompts`（提示词库，无 SKILL.md）；已包一层装成 `video/opus-video-prompts` |

| opus5.5-video-prompts | repo (submodule) | `github.com/Reger-c/opus5.5-video-prompts` @ `7977c80` — 与 `joeseesun/opus-video-prompts` **同一 commit**（`cases.json` 逐字节相同，镜像仓）；不重复安装 |

| opus-video-skills | repo (submodule) | `github.com/tuzhechen2005/opus-video-skills` @ `59744a6` — `vendor/opus-video-skills`，上游 `skills/kinetic-reel` + `skills/painted-animation`；已复制进 `video/` |

| opus55-3d-games | repo (submodule) | `github.com/yhyu13/opus55-3d-games` @ `05966a9` — 本仓自有 repo（3 个 three.js skill + 3 个游戏 + site）；上游 `.claude/skills/{procedural-3d-scenes,three-clay-scenes,three-procedural-scenes}` 已是 **v1.0.1**（commit `05966a9` "Harden procedural scene skill guidance"），与用户级已装内容一致 → 已按 submodule 更新指针，并把三个 skill 复制进 `game-dev/`，用户级实体随之刷新为**逐字节一致** |



### 雷达采纳批次（2026-10-24，34 个新 submodule）



浅 clone（`git clone --depth 1` 后手工注册 gitlink），指针见 `git submodule status`；完整清单与「装/不装」理由见 `SKILL_RADAR/2026-10-24-radar-adoption-install-record.md`。



| vendor 路径 | upstream | commit | license | 处置 |

|---|---|---|---|---|

| `vendor/genoffice (retired)` | genspark-ai/genoffice | 28cee5c | Apache-2.0 | 装 content/genoffice + content/okr-planner |

| `vendor/legalrabbit-docx-mcp` | LegalRabbit-AI/legalrabbit-docx-mcp | a1c9be8 | MIT | 装 content/legalrabbit-docx |

| `vendor/excel-hygiene` | BayramAnnakov/excel-hygiene | bca5a74 | Apache-2.0 | 装 content/excel-hygiene |

| `vendor/document-SKILLs` | appautomaton/document-SKILLs | dfb5685 | MIT | **只 vendor**：docx/pdf/pptx/xlsx 与 anthropic 集同名 |

| `vendor/market-intel (retired)` | DaizeDong/market-intel | 1046cd8 | MIT | 装 content/market-intel |

| `vendor/hands-on-deck` | EveryInc/hands-on-deck | a24b996 | MIT | 装 design/hands-on-deck |

| `vendor/presentation-skill` | siril9/presentation-skill | efd899c | MIT | 装 design/presentation-skill |

| `vendor/html-to-editable-pptx` | Hasasasa/html-to-editable-pptx | 17c1dbb | MIT | 装 design/html-to-pptx（目录改名） |

| `vendor/brand-docs` | ferdinandobons/brand-docs | 97a6e38 | MIT | 装 design/brand-docx + brand-pptx + brand-xlsx |

| `vendor/huashu-design` | alchaincyf/huashu-design | 4fc7bfd | MIT | 装 design/huashu-design |

| `vendor/xiaoma-studio` | crawfordxx/xiaoma-studio | 2907bd6 | MIT | 装 design/xiaoma-studio |

| `vendor/visual-learner` | huseyingayiran/visual-learner | e3c6497 | MIT | 装 design/visual-learner |

| `vendor/opendeck` | open-deck-org/opendeck | d0dbe02 | MIT | 装 design/opendeck |

| `vendor/storyboard-claude` | gRAYESS123/storyboard-claude | e6b1597 | MIT | 装 design/storyboard（目录改名） |

| `vendor/video-production-skill` | speechlab0210/video-production-skill | 8c46c40 | MIT | 装 design/video-production（目录改名） |

| `vendor/visual-explainer` | nicobailon/visual-explainer | 5f37886 | MIT | **只 vendor**：与 vault 既有 design/visual-explainer 同名 |

| `vendor/claude-skills` | alirezarezvani/claude-skills | 6d2f02e | MIT | 装 management/prd 等 7 个 |

| `vendor/everything-claude-finance` | brainbytes-dev/everything-claude-finance | 71f43fc | MIT | 装 management/finance/**（15） |

| `vendor/marketingskills` | coreyhaines31/marketingskills | e85f3cb | MIT | 装 management/marketing/**（3） |

| `vendor/grafana-skills` | grafana/skills | 3b653d9 | Apache-2.0 | 装 devops/grafana/**（36，`grafana-` 前缀）；2026-10-26 退役 15 个 Cloud-only，现装 16 个 |

| `vendor/mc-agent-toolkit` | monte-carlo-data/mc-agent-toolkit | d3915f3 | Apache-2.0 | 装 devops/monte-carlo/**（9）；2026-10-26 全部退役，submodule 留作上游 |

| `vendor/planetscale-skills` | planetscale/skills | 999045c | MIT | 装 devops/planetscale/**（15）；2026-10-26 全部退役，submodule 留作上游 |

| `vendor/dynatrace-for-ai` | Dynatrace/dynatrace-for-ai | 4f9aa71 | Apache-2.0 | 装 devops/dynatrace/**（11）；2026-10-26 全部退役，submodule 留作上游 |

| `vendor/superpowers` | obra/superpowers | 2ce8aa1 | MIT | 装 software-development/ 8 个 |

| `vendor/skillspector` | NVIDIA/SkillSpector | d7338f5 | Apache-2.0 | 装 software-development/skill-inspector |

| `vendor/skillopt` | microsoft/SkillOpt | 84b36cd | MIT | 装 software-development/skillopt-sleep |

| `vendor/distilly` | titanwings/distilly | 0afc45c | MIT | 装 software-development/distilly |

| `vendor/agentskills-spec` | agentskills/agentskills | 69ef37e | Apache-2.0 | **只 vendor**：skill 格式规范，无 SKILL.md |

| `vendor/investment-masters` | AlphaGBM/investment-masters | b1a304f | MIT | **只 vendor**（投研主题，与 FDE 无关；不再复制进分类目录） |

| `vendor/company-brain` | nemock/company-brain | c82e2de | MIT | **只 vendor**：`derived_from` 边 + 置信度半衰期是设计模式 |

| `vendor/claude-code-video-toolkit` | digitalsamba/claude-code-video-toolkit | da3f474 | MIT | 装 video/ 11 个 |

| `vendor/video-shotcraft (retired)` | Vincentwei1021/video-shotcraft | 43bd349 | Apache-2.0 | 装 video/video-shotcraft |

| `vendor/html-video` | nexu-io/html-video | c414ecc | Apache-2.0 | **只 vendor**：BGM/TTS 混音契约参数来源 |

| `vendor/openai-edge-tts` | travisvn/openai-edge-tts | edaed2a | GPL-3.0 | **只 vendor**：本地 TTS 兜底服务，无 SKILL.md |



**anthropic 集的取舍（2026-10-24）**



| 上游 skill | 处置 | 理由 / 吸收方 |

|------------|------|---------------|

| `academy-guide (retired)` `algorithmic-art` `canvas-design` `claude-api` `discernment-nudge` `docx` `mcp-builder (retired)` `pdf` `pptx` `slack-gif-creator` `web-artifacts-builder` `xlsx` | **装** | vault 内无同类，能力不重复 |

| `frontend-design` | 弃 | 与 `taste-frontend` / `taste-redesign` 重叠（同一套「别像 AI 默认」的审美判据） |

| `brand-guidelines` | 弃 | 只讲 Anthropic 品牌色/字体，与 `taste-brandkit` / `taste-stitch` 重叠 |

| `theme-factory` | 弃 | 主题配色/字体，与 `taste-brandkit` / `taste-stitch` / `lieflat-charts` 色彩预设重叠 |

| `internal-comms` | 弃 | 与 manage-up 全套（`weekly-report` `project-update` `meeting-summary` `one-on-one-prep` `upward-email`）重叠 |

| `doc-coauthoring` | 弃 | 与 `proposal` / `technical-design-document` / `content-craft` / `gracker-writing` 的写作流程重叠 |

| `skill-creator` | 弃 | 与 `skill-distill` / `skill-auto-improve-mirror` / `self-improvement` 重叠 |

| `webapp-testing` | 换版本 | 保留 vault 版本（ComposioHQ `awesome-claude-skills`），弃 anthropic 版本（同名会覆盖 vault 副本） |



### 用户级分发（2026-10-24 定：单实体 + junction 视图）



```

~/.claude/skills/     ← 唯一实体（canonical store）

~/.kilo/skills/       ← junction 视图 → ~/.claude/skills/<name>

~/.codex/skills/      ← junction 视图

~/.agents/skills/     ← junction 视图

~/.workbuddy/skills/  ← junction 视图

~/.hub/skills/        ← junction 视图

~/.mavis/skills/      ← junction 视图

~/.minimax/skills/    ← junction 视图

~/.cursor/skills/     ← junction 视图

~/.copilot/skills/    ← junction 视图

~/.kiro/skills/       ← junction 视图

~/.lingma/skills/     ← junction 视图

~/.qoder-cn/skills/   ← junction 视图

~/.codebuddy/skills/  ← junction 视图

```



2026-11-08 起视图从 3 个扩到 13 个（用户要求「安装给其他 agent 包括 workbuddy」）。

`.cc-switch/skills` 不含 skill（配置目录），故意排除。6 个 hyperframes 店

（cursor/copilot/kiro/lingma/qoder-cn/codebuddy）另有安装器放的

`hyperframes-cli` / `hyperframes-registry` / `media-use` 真身目录——它们在 retired 表里，

但**不是 vault 装的，不清**；sync 只删自己建的 junction。



规则：



1. **只往 `~/.claude/skills` 写实体**，另外 13 个视图目录只放 junction（`cmd /c mklink /J <link> <target>`，junction 不需要管理员权限）。

2. 删 junction 用 `cmd /c rmdir <link>`（只删链接）；`Remove-Item -Recurse` 对 junction 在 PS 5.1 上有误删目标内容的风险。

3. 覆盖前先比 hash：`robocopy /E` 会覆盖同名 `SKILL.md`（实测 anthropic `webapp-testing` 盖掉 vault 版本）。

4. 加新 skill：实体复制进 `~/.claude/skills/<name>`，再给另外 13 个视图目录补 junction（`mklink /J`）。

5. 改完用 `Get-ChildItem <dir> -Directory | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }` 验证视图是 junction 而不是实体副本。



### writing/

| skill | origin | source |

|-------|--------|--------|

| karpathy-explain-better | local | distilled from Karpathy 2026-10-02 X post (4 AI uses: ASD-STE100 简化文字 → 结构图 → 可交互网页 → 讲解视频)；SKILL.md 含触发条件/形式组合/工作流/交付前自检/常见坑；references/modes.md 含每种形式的提示词模板与判断清单；**references/form4-video-delivery.md** 形式 4 交付细则（时长口径 / 逐帧亚像素渲染 / 校验三件套 / faststart+Range / 跨平台清单）；**references/scripts/** 四件可运行脚本（`ffmedia.py` 探测、`plan_timeline.py` 时长规划、`render_pipe.py` 逐帧渲染、`verify_video.py` 交付校验）+ README（含抖动阈值标定表）；分发：vault → `~/.claude/skills`（实体）→ `~/.codex/skills`、`~/.kilo/skills`、`~/.agents/skills`（junction 视图）

| truly-anti-ai-flavor | local (distilled 2026-11-18) | User-provided skills_export/distilled; distilled from a WorkBuddy long-form editing case. Raw WorkBuddy originals and private source files are excluded; public examples are anonymized. |



## Update workflow



### 1. Sibling repo (re-copy from `D:\GitRepo-AI\<repo>`)



```powershell

# e.g. re-sync a manage-up skill into the vault

Copy-Item -Recurse -Force "D:\GitRepo-AI\manage-up\skills\weekly-report" `

  "D:\GitRepo-AI\AgentSkillsVault\management\weekly-report"



# e.g. re-sync a content-repurposing skill (repo has skills at its root)

Copy-Item -Recurse -Force "D:\GitRepo-AI\content-repurposing-skills\blog-to-twitter-post" `

  "D:\GitRepo-AI\AgentSkillsVault\content\blog-to-twitter-post"

```



Then diff to confirm only intended changes, update this file if the source moved, and commit.



### 2. External repo



```bash

npx skills add <org>/<repo> --skill <name>       # installs/updates the skill

# then copy the resulting skill dir into the vault:

#   cp -r <installed>/<name> <vault>/<category>/<name>

```



Verify the vault copy stays byte-identical to the freshly installed one (`diff -rq`).



### 3. Local skill



No sync. Edit in place and bump the frontmatter `version:` (or the `metadata.version:`)

so downstream installs can tell it changed.



## Worked example — gracker-writing



`gracker-writing` is a single-skill repo at `D:\GitRepo-AI\gracker-writing`

(GitHub install: `npx skills add Gracker/gracker-writing`). To track + update it like

any other skill:



1. **Copy the whole skill dir** into the vault:

   ```powershell

   Copy-Item -Recurse -Force "D:\GitRepo-AI\gracker-writing" `

     "D:\GitRepo-AI\AgentSkillsVault\content\gracker-writing"

   ```

   (keeps `SKILL.md` + `references/` + `agents/openai.yaml`; drop `README.md`/`LICENSE` if

   you only want the skill payload).

2. **Record the origin** in the provenance table above:

   `gracker-writing | sibling | D:\GitRepo-AI\gracker-writing (GitHub: Gracker/gracker-writing)`.

3. **Update later** by re-running step 1 whenever the source repo changes.



## Add-a-new-skill checklist



0. **（第三方来源必做）先过安全扫描**：`software-development/skill-inspector`（NVIDIA SkillSpector）检查注入 / 数据外泄 / 供应链风险，再决定装不装。

1. Determine origin type: `repo` / `sibling` / `local`.

2. Copy the **whole** skill dir (SKILL.md + `references/` `scripts/` `templates/` `assets/` `examples/`).

   Copying only SKILL.md breaks relative links and helper scripts.

3. Add a row to the provenance table above.

4. Add the skill to `README.md` (layout tree + skills table).

5. Optionally add an `origin:` line to the SKILL.md frontmatter (the table here is authoritative).

6. Install to global agents (`~/.claude/skills`, `~/.kilo/skills`, `~/.codex/skills`) when requested.



## Not-yet-copied sibling sources



These repos exist under `D:\GitRepo-AI\` but are not yet in the vault. Track them here

so the origin is known before the copy happens:



| source | skills | suggested category |

|--------|--------|--------------------|

| `D:\GitRepo-AI\img2threejs` | img2threejs (image → procedural Three.js) | game-dev/ |

| `D:\GitRepo-AI\renderdoc\renderdoc-skill` | renderdoc-gpu-debug | game-dev/ |

| `D:\GitRepo-AI\threejs-game-skills\skills\*` | 9 × threejs-* | game-dev/ |

| `D:\GitRepo-AI\kilocode` / `kilo-marketplace` / `AutoUE` / `Unreal*` / `VibeUE-master` | (audit before copying) | tbd |



---



## 沉淀流程（Agent 必须遵守）



**不要在任务进行中顺手改 skill。** 沉淀走「候选队列 → 人工批量审核 → 才动 skill」：



1. 任务中发现可复用经验 → 追加到 vault 根目录 **`SKILL_CANDIDATES.md`**（一条一行，带证据、目标 skill、建议落位）。

2. 任务结束时不改任何 skill，只更新候选队列。

3. 用户批量审核后，才按候选条目改 skill（此时才 bump `version:` + 更新上面的 provenance 表）。

4. 判断标准是可以被复用的做法/判据/坑，不是一次性的项目细节。



### 改 skill 时的硬规则



- **改前先 `git pull`**：本 vault 可能同时有多个 Agent / 机器在改（2026-10-07 实测两个会话同改一个 skill，靠提交时撞在一起合并）。

- 同一 skill 一次只允许一个会话改；改完立刻提交并推送，别留未提交改动过夜。

- 改完要分发：**唯一实体写 `~/.claude/skills/<name>`**，另外 13 个视图目录只放 **junction**：`cmd /c mklink /J <link> <target>`（junction 不需要管理员权限；MSYS `ln -s` 在 Windows 上要 `MSYS=winsymlinks:nativestrict`，否则静默变成复制——所以统一用 `mklink /J`）。删 junction 用 `cmd /c rmdir <link>`（只删链接，不要 `Remove-Item -Recurse`）。

- 分发后用 `diff -rq <vault>/<cat>/<skill> <home>/<skill>` 验证**逐字节一致**。



### 2026-10-25 本地 fork（description 判别化）



这些 skill 的 INSTRUCTION.md 行是**合并行**（多个 skill 共一行），单独列在这里。

fork 原因：harness 预算不够时先砍 description 尾巴，首行必须自带判别词，否则兄弟 skill 会互相遮蔽

（证据：`docs/skill-capacity-audit/2026-10-25-skill-library-pressure.md`；候选单 `SKILL_CANDIDATES.md` #27-36）。



| skill | 版本 | description 首行改动 |

|---|---|---|

| brand-docx | v1.0.0 | "Word documents (.docx) only." + 不适用于 PowerPoint/Excel |

| brand-pptx | v1.0.0 | "PowerPoint decks (.pptx) only." + 不适用于 Word/Excel |

| brand-xlsx | v1.0.0 | "Excel workbooks (.xlsx) only." + 不适用于 Word/PowerPoint |

| style-report | v1.0.1 | "Router for six named company report styles ..." — 只在点名公司时用 |

| project-update | v1.0.0 | "One-off project status report, not a recurring cadence." + 不适用于 weekly-report |

| weekly-report | v1.0.0 | "Recurring weekly or monthly report." + 不适用于 project-update |

| aura-asset-images | v1.0.0 | "Aura Assets (aura.build) imagery only." + 不适用于 unsplash-asset-images |

| unsplash-asset-images | v1.0.0 | "Unsplash imagery only." + 不适用于 aura-asset-images |

| grafana-loki-label-analyzer | v1.0.0 | "Grafana Loki label schemas only." + 不适用于 Prometheus |

| grafana-prometheus-label-strategy | v1.0.0 | "Prometheus label schemas on Grafana Cloud only." + 不适用于 Loki |

| blog-to-linkedin-post / blog-to-twitter-post | v1.0.0 | 各自首行点名平台，并互相排除 |

| game-dev-loop / software-dev-loop | v1.1.1 / v1.3.1 | 首行点名领域，并互相排除 |

| hands-on-deck | v1.0.0 | 'Modify an EXISTING .pptx.' + 排除 pptx |



### 2026-11-13 · BV1RLeg6rEri TYGG AI Film Studio



| skill | origin | source |

|---|---|---|

| tygg-ai-film-studio | repo (submodule) | `github.com/SusamMinami/tygg-ai-film-studio` @ tag `v3.2.7`。视频 BV1RLeg6rEri 画面中的 `$tygg-ai-film-studio`。仓库根即 skill，submodule 路径 `SKILL/video/tier1/tygg-ai-film-studio`。安全审查 CAUTION：上游仓内的 `scripts/probe_hardware.py` 只跑固定的本机 CIM 查询；`exec` 只出现在测试里加载本仓校验器。未把 Higgsfield / 漫剧老李 / Seedance 整包装进可调用列表，原因见下载目录的分级说明。 |



### 2026-11-13 · skill-vault 雷达批次（vendor-only，不装）



> 来源笔记：`SKILL_RADAR/2026-11-13-agent-skill-vault-peers-top20.md`。本批**只 vendor、不复制进分类目录、不进 manifest**——

> 目的是把上游的方法（lockfile / harness 可见性验证 / 证据绑定 / 评估集）留在本地可读可 diff，而不是把 1,900 个未经本轮审核的 skill 装进库。

> 任何 skill 从本批提升为 curated 副本前，须按 `AGENTS.md` 走「先 `SKILL_CANDIDATES.md`、批量审核、再改 skill」并跑 skill-inspector。



| skill | origin | source |

|-------|--------|--------|

| claude-for-legal (151) | repo (submodule, vendor-only) | `github.com/anthropics/claude-for-legal` @ `4a6c651` — `vendor/claude-for-legal`；Apache-2.0。13 个法律子域（`corporate-legal` `litigation-legal` `ip-legal` `employment-legal` `commercial-legal` `ai-governance-legal` `law-student` `legal-clinic` …），仓库最小（1.7 MB）但补上了本库**完全空白**的领域。skill 在 `skills/<name>/SKILL.md` 与各子域目录下 |

| wondelai-skills (65 unique) | repo (submodule, vendor-only) | `github.com/wondelai/skills` @ `c526558` — `vendor/wondelai-skills`；MIT。196 个 `SKILL.md` 但按 git blob sha 去重后 **65**（其余是 `.agents/` `.claude/` `.cursor/` `.pi/` `.windsurf/` 镜像副本，与其 README「65 agent skills」一致）。**实测单位 skill 体量最高**：median 17.1 KB、100% 带 `references/` |

| aaron-marketing-skills (120) | repo (submodule, vendor-only) | `github.com/aaron-he-zhu/aaron-marketing-skills` @ `64bd94b` — `vendor/aaron-marketing-skills`；Apache-2.0。8 个营销分类 × 15 skill。**蒸馏重点不是 skill 而是机制**：`evals/<skill>/cases.md` 的 YAML eval-case（`status: real` 必须带 `evidence_ref` + `evidence_sha256`，否则解析器拒绝）+ `evals/routing-retrieval/`（intent → ≤3 skill） |

| anthropic-cybersecurity-skills (818) | repo (submodule, vendor-only) | `github.com/mukul975/Anthropic-Cybersecurity-Skills` @ `54a7988` — `vendor/anthropic-cybersecurity-skills`；Apache-2.0。**818/818 每个都同时带 `references/` 与 `scripts/`**，本批一致性最强。⚠️ 域即风险：`vendor/anthropic-cybersecurity-skills/skills/performing-credential-access-with-lazagne/scripts/agent.py` 等会主动读 `~/.ssh`、`/root/.aws/credentials`——**是域内正当行为，但绝不可在真实主机上盲跑**；提升任何一条前必须逐条读 `scripts/` |

| ecc (929 unique) | repo (submodule, vendor-only) | `github.com/affaan-m/ECC` @ `d2ef268` — `vendor/ecc`；MIT，302k star，本批最大。1,068 个 `SKILL.md` → 929 unique（13% 镜像重复），投影到 10 个 harness dotdir。**蒸馏重点**：每 harness 独立 `install.sh`/`uninstall.sh` + `vendor/ecc/scripts/doctor.js`、`vendor/ecc/scripts/catalog.js`、`vendor/ecc/scripts/eval-harness.js`，以及 README §Install hooks 记的「ECC-owned entries tracked by stable ID → 幂等更新 + 安全卸载」 |

| scenario-labs-skills (179) | repo (submodule, vendor-only) | `github.com/scenario-labs/skills` @ `94cab3f` — `vendor/scenario-labs-skills`；MIT。**单位 skill 体量第二高**（median 16.9 KB，112 带 references / 107 带 scripts）。蒸馏重点：根 `skills-lock.json` v1 = `{source, sourceType, skillPath, computedHash}` 四字段 |



## 2026-12-04 · 个人成长 待入库批次（52 个技能目录）



| skill | 来源 | 说明 |

|---|---|---|

| expert-thinking-distiller | repo (GitLab) | `git.xindong.com/rqs/ai_workflow` @ `05c302e9922ef8b4187ea3804b2ac7f2543de847`，分支 `skill/yuhang-expert-distiller-1223`，目录 `expert-thinking-distiller/`。逐段提炼专家决策方法，含交付契约、结构检查和同模型匿名对照。原样同步 6 个文件。运行上游结构测试须在同级提供同一提交的 `colleague-ue-tech-planner` 样本，日常调用无需该样本。 |
| agent-memory-eval | local（2026-11-28 本地编写） | 给 agent 记忆系统出可复现成绩单：冻结夹具 → 五类能力出题（抽取/跨会话/更新/时间/弃答）→ 配对条件（A 原话检索、B 加日记注入、C 加整理页）→ 三层指标（Recall@k、上下文成本、正确率与弃答校准）→ SKILL/agents/tier2/agent-memory-eval/scripts/score.mjs 配对 bootstrap 区间。核心纪律含「换条件必须换新会话」（2026-11-28 实测同会话会串历史）、判官与答题模型不同族并抽 <u>10%</u> 人工复核。容量分 7.25，落位 SKILL/agents/tier2/agent-memory-eval；源目录 C:/Git-repo-my/个人成长/skills/agent-memory-eval。 |



| ai-coworker-factory | local (distilled 2026-11-17) | 从 `C:/Git-repo-my/个人成长/ai-coworker-grok-bot` 的一次真实交付蒸馏：B 站 BV1GEsT66EQV《AI 同事如何工作：Grok Bot 团队的软件工厂与 Agent 协作》59:52 / 852×480 / 无官方字幕，本机 Paraformer 转写 552 句 19,483 字。交付含 12 页课件与 138 秒 1920×1080 口播片。沉淀的是可迁移的六件事：岗位卡（8 字段 + 四环 + 自持证据）、四级信任阶梯（带数字门槛）、循环四环判据、审查的倒金字塔与预算、多 bot 的所有者/渠道边界、三类发布门。附三个可执行检查器（岗位卡 / 循环 / 发布门），每个都带 `--self-test` 与对抗反例（人工触发、无数字停机、否定句误杀、tests=failed、嵌套与门面冻结路径、大小写路径、缺 reverts）。容量分 10.0（tier0），断链 0。质量评审记录见 `C:/Git-repo-my/个人成长/ai-coworker-grok-bot/docs/skill-review-log.md`。 |



| bili-talk-repack | local (distilled 2026-11-14) | BV144Hj6LEMh 的实测流程：英文逐字稿、中文口播、16 页课件、1920×1080 MP4。容量分 9.5；独立 DeepSeek 终评 HIGH 9.0。安装位置 `~/.agents/skills/bili-talk-repack`。 |



| blockbench-ai-modeling | local（从 B 站 BV1ozH56tEzk 的一次真实交付蒸馏） | 《使用任意AI+BlockBench创建MC风格模型》201.7 秒 / 852×480。交付含 skill、12 页课件、187.83 秒 1920×1080 口播片。skill 的机械阀门：spec 七项、.bbmodel/geo 体检、model/texture/animation 三维评分（原片 30:30:20 归一化）、打包交叉校验（导出一致、scorecard 可重算、clip/loop/length 契约）、9 例反例自测。两轮独立评审：native 8.64 HIGH、orca 8.00 HIGH，均无 P0/P1。落位 SKILL/game-dev/tier0/blockbench-ai-modeling；源目录 C:/Git-repo-my/个人成长/blockbench-ai-modeling。 |



| edithere | repo | `github.com/Inginnng/EditHere` @ `5b7fb78797af81f79e6f99c1f37d5ae3ac5e33ef`（`codex/native`，Release v0.13.1）的 `skills/edithere`。本机 `score_skills.py` 2026-11-14：补 `version: 0.13.1` 与 upstream metadata 前 8.75（tier1），补后 9.25（tier0）。落位 `SKILL/software-development/tier0/edithere`。许可 PolyForm Noncommercial 1.0.0，仅非商业。`references/local-installation.md` 是本机路径，不入库。 |



| harness-evidence-loop | local (distilled 2026-11-25) | Bilibili BV1DssE6NEJd and the HyperFrames engineering article Our harness beats Claude Code: here's how. Trace recurring rework, instrument observations, and evaluate a single plugin change with paired trials and an independent plan digest. Offline examples are synthetic; references/source-notes.md inside the skill records evidence and limits. |



| humanizer-zh | repo | `github.com/op7418/Humanizer-zh` @ `f4518a8eab97b8bfebc66a89d34320a89bef6930` (MIT); upstream revision `2026-09-23`; `SKILL.md` Git blob `ef07b54da21a41d4a7e4fe0b0afb928f597eb684`; unmodified upstream package in `SKILL/writing/tier1/humanizer-zh` |



| mg-code-to-video | local（B 站 BV1qhkkzgEzR 真实交付蒸馏） | 把一句话/主题做成代码绘制的 MG 短片：15 种风格签名、四段式提示词、renderAt(t) 确定性渲染、无头 Chrome + ffmpeg、check_film 技术闸门、七维独立评审。方法整理自 MIT 项目 Vincentwei1021/mg-styles-15（commit 96dbd78）。容量分 10.0；独立评审 Orca K3.1 Pro 8.48 HIGH、Sonnet 8.65 HIGH；首轮 deepseek 7.65 MEDIUM 的 P1 已修。落位 SKILL/video/tier0/mg-code-to-video；源目录 C:/Git-repo-my/个人成长/minimax-m4-code-to-video/skill/mg-code-to-video。 |



| papercraft-diorama-pipeline | local（BV1jS1UzAEYU 真实交付蒸馏） | 一句话 → 可验收纸艺立体场景的 30 分钟产线：vendored `xikhar/papercraft` 0.7.0（MIT，commit `30e9aaf`）、纸样规格、测试卡、`capture` / `measure` / 20 条清单三道闸门、12 秒运镜与口播片。容量分 10.0；三轮独立评审 opus 8.00 HIGH / sonnet 8.43 HIGH / fable 8.71 HIGH。落位 `SKILL/game-dev/tier0/papercraft-diorama-pipeline`；源目录 `C:/Git-repo-my/个人成长/大模型小游戏/skill-build/papercraft-diorama-pipeline`。 |






| skill-ablation-bench | local (distilled 2026-11-26) | BV1fp4E6WEBk 与原片引用的两篇 Google Cloud 研究。自然/强制触发、配对消融、隔离验证和留出签收；随附离线证据工具和合成回放；版本 1.0.0，结构 9.3，三个独立评审 9.08 / 9.20 / 9.00，不宣称真实模型增益。 |



| system-prompt-anatomy | local (distilled and rewritten 2026-11-28) | B 站 `BV1n47M6BEH7` 与 `asgeirtj/system_prompts_leaks` 快照 `c607f91`。`2.0.0` 以原文为依据审读规则、权限和例外，脚本只索引行号与哈希。目录 `SKILL/agents/tier0/system-prompt-anatomy`。容量分 9.0；三份独立模拟评审 8.80 / 8.45 / 8.90，均为 HIGH，未验证上线行为。 |

| agent-blast-radius-gate | local（从 grok-bot-claude-code 交付蒸馏） | 给每个改动算 GREEN/YELLOW/RED 爆破半径并按档位定审阅深度；blast_radius / correction_ladder / env_isolation_check 三个自检（80 / 20 / 17 例）。源目录 C:/Git-repo-my/个人成长/grok-bot-claude-code/skill/agent-blast-radius-gate。 |

| ai-task-shift-map | local（review-ai-task-shift-map 系列评审后定稿） | 把职业/生意拆成任务清单，按「可接手度 × 需求弹性」判定被拿走 / 被压缩 / 被放大 / 仍有护城河；audit_tasks.py 30/30、check_taskmap.py 11/11 自检通过。源目录 C:/Git-repo-my/个人成长/review-ai-task-shift-map-r6。 |

| blockbench-mcp-modeling | local（从 blockbench-course 交付蒸馏） | 用 Blockbench MCP 建 MC 模型：插件装载与权限、格式门控、灰模到像素上色、截图迭代、导出校验。源目录 C:/Git-repo-my/个人成长/blockbench-course/skill/blockbench-mcp-modeling。 |

| deepseek-stack + 29 个 ds-* | repo（上游 aicodeking/deepseek-stack，MIT） | 父技能只做路由，29 个子技能按叶子名并排（不嵌套）；每个子技能带 references/failure.md 与 check_child.py。源目录 C:/Git-repo-my/个人成长/deepseek-29-skills/pack/deepseek-stack。 |

| duo-engineering | local（从 Jeff Dean × Sanjay 对谈蒸馏） | 双人深度结对的工程制度：同一现场、互补分工、停止协议、重复即原语、长期节律。源目录 C:/Git-repo-my/个人成长/JeffDean-Sanjay-BV1b9J16aEfT/skill/duo-engineering。 |

| expert-team-orchestration | local（从 WorkBuddy 专家团视频蒸馏） | 把跨领域交付设计成「团长 + 独立上下文成员 + 阶段闸门」的专家团，并用机检规则验收规格。源目录 C:/Git-repo-my/个人成长/WorkBuddy-expert-team-BV1s3ns6eE9j/skill/expert-team-orchestration。 |

| reference-to-3d-scene | local（从 AI 网页艺术复刻四站蒸馏） | 从无源码的视频 / 截图反推 3D 网页场景的美术与技术规格，再生成并机器验收单文件场景。源目录 C:/Git-repo-my/个人成长/AI网页艺术复刻-四站/skill/reference-to-3d-scene。 |

| system-duo-decision-layer | local（DSH System Duo 交付蒸馏） | 双层 Agent loop：快模型分流 + 慢模型作答，工具防护、注入清理、隐私遮罩、完成检查放对钩子；audit_loop 39/39、check_install 32/32。源目录 C:/Git-repo-my/个人成长/skill-build/system-duo-decision-layer。 |

| ysm-ai-model-forge | local（从 astra-ysm-one-shot 交付蒸馏） | 参考图一轮生成 YSM 玩家模型：锁运行时契约、生成 brief、校验 ysm.json / 骨骼 / 贴图 / UV / 缩放与第一人称手臂；自检 25 例。源目录 C:/Git-repo-my/个人成长/astra-ysm-one-shot/skill/ysm-ai-model-forge。 |
| ds-adopt | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-best-of-n | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-blast-radius | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-blueprint | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-catchup | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-context-reset | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-design | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-design-audit | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-explain | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-help | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-jury | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-ledger | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-lessons | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-mode | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-plan-loop | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-pr | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-pr-comments | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-principles | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-ready | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-review-loop | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-revive | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-sharpen | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-ship | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-swarm | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-tdd | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-unslop | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-unstick | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-verify-loop | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |
| ds-watch-pr | repo（deepseek-stack 子技能） | 见 deepseek-stack 行；本子技能只补自己的停止条件与误用边界，检查器为 check_child.py。 |

## 2026-12-06 · 同步批次（8）

| skill | 来源 | 说明 |
|---|---|---|
| agent-visual-campaign | local（2026-12 本地编写） | 把一个宣传项目的事实、产品参考和视觉基准贯穿到活动提案 / 商品图 / TVC 下游，记录选稿与跨阶段资产复用，避免基线更新后旧产出悄悄过期。源目录 C:/Git-repo-my/个人成长/visual-agent/agent-visual-campaign。 |
| ai-composer-design | local（2026-12 本地编写） | 设计或审查 AI 聊天输入框：布局、附件与工具控件、模型 / 语音入口、草稿与提交状态，附带 composer 规格与 QA。源目录 C:/Git-repo-my/个人成长/composer/ai-composer-design。 |
| svg-fluid-shader | local（2026-12 本地编写） | 把域扭曲、流体大理石、翡翠鎏金、墨纹改写成原生 SVG 滤镜或离线单页；不适用于流体物理或逐像素复刻。源目录 C:/Git-repo-my/个人成长/大模型小游戏/skill-build/svg-fluid-shader。 |
| layered-landscape-motion | local（2026-12 本地编写） | 拆解山水 / 瀑布 / 云雾参考片的分层运动，写可复做提示词，或从单张静帧做无缝循环动景，附抽帧验收脚本。源目录 C:/Git-repo-my/个人成长/yun-ya-tian-pu/layered-landscape-motion。 |
| motion-visual-feedback | local（2026-12 本地编写） | 审查以时间变化为主的动效讲解与界面演示：开场空窗、主体辨认、口播拥挤、停留不足，交付可验证的时间定位与最小修订。源目录 C:/Git-repo-my/个人成长/fable52-aesthetics/candidate/motion-visual-feedback。 |
| spatial-cut-continuity | local（2026-12 本地编写） | 规划、生成并检查同一场景两段 AI 视频的硬切：人物位移、地标漂移、视线断裂，要求用上一段尾帧做首帧参考。源目录 C:/Git-repo-my/个人成长/video-blocking/spatial-cut-continuity。 |
| reference-to-playable-3d | local（2026-12 本地编写） | 把视觉参考转成可走通的灰盒关卡：场景解读、引擎 blockout、并行模块建模、资产交接与试玩验收，覆盖 Blender + UE。源目录 C:/Git-repo-my/个人成长/studio-BV1hf1vzUEbB/candidate/reference-to-playable-3d。 |
| unreal-mcp-workbench | local（2026-12 本地编写） | 连接、审计并安全操作 UE 5.8/5.9 的 Unreal MCP：点数工具、证明编辑器改动、协调并行 Unreal agent。源目录 C:/Git-repo-my/个人成长/documents/ue-mcp/unreal-mcp-workbench。 |

## 2026-12-06 · 同步第二批（2）

| skill | 来源 | 说明 |
|---|---|---|
| home-repo-workflow | local（2026-12 本地编写） | 多仓库协作的 Home Repo 工作模式：只读盘点、迁移表、路由与身份检查、跨仓验收；附 AGENTS 入口模板、routes 样例与 check_routes.py。机械容量分 9.3；三位独立评审 8.3 / 8.7 / 9.1，均 HIGH。源目录 C:/Git-repo-my/个人成长/home-repo-BV14RyRzFE5v/skill/home-repo-workflow。 |
| domestication-claim-audit | local（2026-12 本地编写） | 把猪 / 牛 / 羊等驯化叙事拆成可溯源主张表：一条记录只判一件事，按 supported / bounded / unresolved / folklore 出可发布句；附 claims 模板、羊猪示例与结构检查脚本。机械容量分 9.3；三位独立评审 8.5 / 8.7 / 9.2，一位指出示例中同一 DOI 兼作 direct 与 counter 的标注需澄清（已记入 SKILL_CANDIDATES #65）。源目录 C:/Git-repo-my/个人成长/sheep-domestication-study/skill/domestication-claim-audit。 |


## 2026-12-19 · 个人成长 第三批同步（27 技能）

| Skill | 来源 | 说明 |
|---|---|---|
| agent-live-wall | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/agents/tier0/agent-live-wall（tier0）；hash 6892816c6e76；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| agent-loop-guardrails | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/agents/tier0/agent-loop-guardrails（tier0）；hash 6b1e7000faff；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| anti-slop-design-gates | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/design/tier0/anti-slop-design-gates（tier0）；hash 4f1596125e06；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| creator-odyssey-growth | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/content/tier0/creator-odyssey-growth（tier0）；hash 5d96664aa68f；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| filesystem-to-system-of-record | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/knowledge-vault/tier0/filesystem-to-system-of-record（tier0）；hash bb7a2d91f341；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| game-ai-behavior-tree-llm | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/game-dev/tier0/game-ai-behavior-tree-llm（tier0）；hash ec1c24e96b52；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| growing-research-wiki | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/knowledge-vault/tier0/growing-research-wiki（tier0）；hash 58781067e9bc；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| harness-slimming-eval | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/agents/tier0/harness-slimming-eval（tier0）；hash 775111e312d3；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| linear-style-ui | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/design/tier0/linear-style-ui（tier0）；hash a500afc451a4；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| neural-manifold-geometry | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/math/tier0/neural-manifold-geometry（tier0）；hash d16c08f17991；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| one-page-gdd | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/game-dev/tier0/one-page-gdd（tier0）；hash 0f6ddd946bfc；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| private-club-launch | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/management/tier0/private-club-launch（tier0）；hash c06826366aef；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| stigmergic-agent-coordination | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/agents/tier0/stigmergic-agent-coordination（tier0）；hash 6f376f493cba；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| uiux-design-contract | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/design/tier0/uiux-design-contract（tier0）；hash 180e95bf13f5；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| uiverse-galaxy-ui | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/design/tier0/uiverse-galaxy-ui（tier0）；hash 1c14966b55d6；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| deep-learning-experiment-design | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/software-development/tier0/deep-learning-experiment-design（tier0）；hash 5e3f93137bef；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| agent-review-capacity | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/agents/tier0/agent-review-capacity（tier0）；hash e95b1a328d0e；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| ai-coding-pilot-decision | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/software-development/tier0/ai-coding-pilot-decision（tier0）；hash 0ba747d57d0e；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| anxiety-regulation-practice | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/content/tier0/anxiety-regulation-practice（tier0）；hash ed45654932d7；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| ceo-diary | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/content/tier0/ceo-diary（tier0）；hash 7dd480542e05；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| cofounder-working-trial | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/management/tier0/cofounder-working-trial（tier0）；hash afbe9ec23955；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| edithere-visual-feedback | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/design/tier0/edithere-visual-feedback（tier0）；hash 2fe881e22247；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| graphify-knowledge-graph | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/knowledge-vault/tier0/graphify-knowledge-graph（tier0）；hash 4ab6a4f4ddbe；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| huberman-compulsion-plan | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/management/tier0/huberman-compulsion-plan（tier0）；hash c872ce0d95fb；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| one-take-film-audit | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/video/tier0/one-take-film-audit（tier0）；hash 4c2cfd3be499；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| game-production-agent-workflows | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/game-dev/tier0/game-production-agent-workflows（tier0）；hash 7b93ad9fb8b0；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
| software-factory-anti-slop | local (personal-growth sync 2026-12-19) | 从个人成长目录同步入库；落位 SKILL/software-development/tier0/software-factory-anti-slop（tier0）；hash 6fd5f0cba120；check_refs 0 断链；来源为本机已安装并经三评审的个人成长技能。 |
