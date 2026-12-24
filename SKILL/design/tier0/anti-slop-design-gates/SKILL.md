---
name: anti-slop-design-gates
description: 把 Hallmark 的反 AI 味设计方法（拒绝模板脸、一眼 AI 页面）独立蒸馏成可执行的设计合同与静态审计：90 条质量门（39 Floor / 50 Reflex / 1 Ledger）、50 个 material 主题、10 类 page job、21 种版式 macrostructure、26 项 Finish 检查、6 轴预发射自评、755 张开放授权照片许可统计（逐张元数据、50 张主题参考图与按需照片由 `scripts/fetch_assets.py` 自动下载到本机缓存，不随包分发），并实现 37 条映射 Hallmark gate 编号的静态规则。Use when 用户明确提到 Hallmark、反 AI 味设计、拒绝模板脸/一眼 AI 页面、Hallmark 风格的版式配色字体留白组件规范、Hallmark 的 50 个 material 主题/主题发牌/90 条质量门/Floor-Reflex-Finish 审计与改版，或要把 brief 变成可验收的反模板脸页面规范时使用。不用于与 Hallmark/反 AI 味无关的普通前端代码审计或普通改版、生成图片/视频、替代真实浏览器渲染（对比度/折行/首屏）或代替上游官方 Hallmark 的 Node 工具链；本技能是独立蒸馏，不隶属于 Nutlope/hallmark。
version: "2026.12.16"
license: MIT
metadata:
  category: design
  outputs: design-plan, static-audit, markdown, json
  verified_on: windows / python 3.13 / upstream 2.0.0 @ 04977e15f3df
---

# Anti-Slop Design Gates — Hallmark 反 AI 味方法蒸馏

原视频 `BV1iw1gzDEyW`（45 秒）介绍了 Hallmark：一个让 Claude Code / Codex / Cursor 拒绝“一眼 AI”页面的设计技能，包含 50 套主题素材、755 张开放授权照片、围绕核心任务组织的页面结构，以及在真实浏览器里检查机器味套路的 lint。首次使用时，`scripts/fetch_assets.py` 会按固定提交自动把上游 50 张主题参考图与 755 条照片元数据下载到本机缓存（大文件不塞进 skill 包）。本技能把它的 MIT 规则压成可校验的 `data/catalog.json` 快照，并补上可落地、可验收的两步：

1. **plan**：把 brief 落成有出处的设计合同（job、3 个候选主题或 `--pick` 主题、Floor/Reflex/Finish 清单、6 轴自评与 stamp 模板、21 种 macrostructure、pre-flight 与四个必问问题）。
2. **audit**：对真实 HTML/CSS/JSX/TSX/Vue/Svelte/Astro 做只读静态审计：37 条规则映射 Hallmark gate 编号，26 error（Floor，不可 accept）+ 11 warn（可用 `--accept` 精确接受），支持 `--strict`、可选 `--require-stamp`（CSS 首条非空行 stamp 注释）、JSON/Markdown 与确定性排序。

本技能不重新实现上游的 Node 工具链（sloplint / theme / capture / imagegen / hooks）；它把上游 MIT 数据压成可审计快照，补齐“生成前有合同、生成后有本地静态验收”这两步，渲染项仍交给浏览器或上游 sloplint。

## 先看事实与边界

| 项 | 核实值（2026-12-16） |
|---|---|
| 原视频 | `BV1iw1gzDEyW`，UP 主「宝藏青临」，45 秒，852×480；标题「反 AI 味设计这块最高的山来了！…hallmark，版式、配色、字体、留白、组件规范…」；描述指向 `https://github.com/Nutlope/hallmark` |
| 上游仓库 | `Nutlope/hallmark`（Together AI 出品），默认分支 `main`，提交 `04977e15f3dfd6ee4b74c887dac3eb52665d6c92`（2026-11-11T11:56:04Z），MIT；上游技能在 `skills/hallmark/`，其 `SKILL.md` frontmatter 版本 2.0.0（仓库根没有 `skill.json`） |
| 星标（时点） | GitHub API 2026-12-16 为 **70,752** stars / 4,035 forks；视频口播 60K 是较早时点，不要写成永久事实 |
| 上游 skill 规模 | 187 文件 / 7,079,805 bytes：`SKILL.md` 18,239 bytes；`references` 151 文件、`scripts` 33 文件；另有仓库级 `site`、`eval`、`.claude-plugin` 等 |
| 本包快照 | `data/catalog.json` 269,571 bytes，sha256 `dc5771549102…3312b2`；`data/manifest.json` 记录该 sha、字节数、全部计数与 7 个上游文件的 LF 归一化 sha256；`scripts/catalog.py verify` 与 `audit.py` 启动时校验 catalog sha、字节数、计数与提交，`scripts/build_catalog.py` 重建时另校验 7 个上游文件的 LF 归一化 sha256（重建须逐字节一致），不符即退出 2 |
| 核心数据 | **90 gates**：Floor 39 · Reflex 50 · Ledger 1（gate 32）；**26** Finish checks（F1–F26）；**6** 预发射自评轴（P/H/E/S/R/V，见下）；**50** themes（editorial 20 · modern-minimal 12 · atmospheric 9 · playful 9）；**10** page jobs；**4** genres；**21** macrostructures；**755** 张照片许可统计（Wikimedia Commons 许可分布：CC BY-SA 4.0 405 / CC BY-SA 3.0 106 / CC0 73 等；逐张元数据与 50 张主题参考图由 `scripts/fetch_assets.py` 自动下载到本机缓存，照片二进制按需 `--photo` 下载） |
| 自测 | `python scripts/selfcheck.py` 返回 0：**133** 项 unittest + catalog 校验 + plan/audit 冒烟；`examples/demo-clean` 严格 + stamp 0 命中；`examples/demo-slop` 用 `--require-stamp` 命中全部 37 条（68 findings：53 error + 15 warn） |

**与视频口播的差异**：① 「60K 星」是较早时点，核实为 70,752；② 「Finch 层」是听写误识，上游三层质量门是 **Floor / Reflex / Finish**，另有 **Ledger**（重复记账 NOTE）；③ 「指措检查」对应上游 `/hallmark audit <path>`（只报告）与 `/hallmark redesign <path>`（保留内容与接线重建）；④ 「50 种主题」是 50 个 **material**（纸面/字体/配色/表面/组件/质感 + 成品参考图），不是 50 套页面模板——主题不规定区块与顺序，包内不内置 50 张参考图，但 `scripts/fetch_assets.py` 首次使用时会自动下载到本机缓存；⑤ 755 张照片在包内只有许可分布统计，`scripts/fetch_assets.py` 会按固定提交下载逐张元数据，`--photo` 按需取图并输出 author、licence、page 链接，图片使用时必须署名。

## 什么时候用，什么时候不用

| 场景 | 用本技能？ | 说明 |
|---|---|---|
| 用户提到 Hallmark / 反 AI 味设计 / 拒绝模板脸 / 一眼 AI | 是 | `plan.py` 产出设计合同；`audit.py` 做页面静态验收 |
| 普通前端代码审计或普通页面改版（未提 Hallmark / 反 AI 味） | 否 | 本技能只针对反模板脸设计门禁；普通工程审计请用对应工具 |
| 要把 brief 变成可执行页面规范（job/主题/色板/字体/版式/质量门） | 是 | 推断或 `--job` 指定 job；发 3 个候选主题；`--pick` 取 tokens/do-nots/build hint |
| 已有 HTML/CSS/JSX/TSX/Vue/Svelte/Astro 页面要查机器味与 Floor 缺口 | 是 | `python scripts/audit.py <dir> --strict`；输出 Markdown 或 `--json` |
| 需要 50 主题参考图或按需下载一张授权照片 | 是 | `scripts/fetch_assets.py` 自动下载主题参考图与 755 条照片元数据到本机缓存；`--photo "<id 或 tag 片段>"` 取单张并输出 author / license / page，页面必须署名 |
| 需要图像生成、截图抓取或真实浏览器 lint | 否（换上游） | 用官方 Hallmark 的 Node 工具链（sloplint / capture / imagegen） |
| 需要测对比度、首屏折线、320–1920 折行、900px 词数、读屏/键盘实测 | 否（补渲染） | 本包不做渲染；用真实浏览器或上游 `sloplint --render` |
| 纯后端、生成视频/图片、或无页面产出的任务 | 否 | 不在范围 |

## 工作流（8 步，0–7）

0. **自动准备素材（首次使用时）**：在技能目录运行 `python scripts/fetch_assets.py --json`。它按固定提交 `04977e1…` 从上游下载 50 张主题参考图与 `photos.json`（755 条照片元数据）到 `~/.cache/anti-slop-design-gates/hallmark-04977e15f3df`，并对 `photos.json` 做 LF 归一化 sha256 校验、对 JPG 做 magic 校验；缓存已存在时不联网直接返回。`--offline` 只用已有缓存，缺失时退出 2；下载或校验失败退出 2，不要静默改用未校验素材。需要某张照片时运行 `python scripts/fetch_assets.py --photo "<id 或 tag 片段>" --json`（输出 `path / author / license / page`，页面必须保留署名）；可用 `--dest <dir>` 或环境变量 `HALLMARK_ASSETS_CACHE` 覆盖缓存目录。若网络不可用且无缓存，继续用包内 `data/catalog.json` 的 tokens 与规则完成 plan/audit，并在交付里说明未取得主题参考图/照片。
1. **Pre-flight 与四个必问问题**：读项目里已有的 `design.md / DESIGN.md / .hallmark/brand-spec.md`（若有），盘点框架/字体/配色/组件；准备真实素材（产品 URL 或 dev server 截图、真实数字、照片授权、文案）。只问一次 Material / Audience / Use / Tone（`plan.py` 的 `ask_once` 块）。缺失内容做成可见的样例行并在交接中标注，绝不把价格、日期、人物、数量、评价、客户名写成事实。
2. **生成设计合同**：`python scripts/plan.py "<brief>" --job <job> --project <name>`。Job 可自动推断（10 类之一：subscribe / book / visit / attend / buy / try / sign-up / hire / join / listen），但零命中或并列歧义一律退出 2，此时显式传 `--job`。主题打分按关键词命中 + 确定性 tie-break；无关键词命中时按 seed 发 3 个并给出 `dealt_by_seed` 警告。用 `--genre` 限定、`--exclude` 避重、`--seed` 换发牌；选定候选后加 `--pick <slug>` 载入完整 tokens / do-nots / build hint，或 `--pick custom` 放弃主题只按 Floor 与 gates 走。
3. **先写页面，再命名结构**：按选定 job 的 `action / sections / ends` 组织页面，动作放在该类页面的自然位置，页面在该 job 的自然收束处结束（详见 `references/design-method.md`）。Hero 先写：headline、lede、主操作、视觉焦点需在 1280×800 内同时可见；主操作前 hero 最多两个文本块。写完再从 21 个 macrostructures 中命名你的形状，并检查是否与最近构建重复。
4. **Tokens 与 stamp**：颜色、字体、间距进 `:root`；黑色/白色朝 anchor hue 偏色；不写裸色值/裸字体/裸间距；图片轨道用 `minmax(0, 1fr)`；展示标题加 `overflow-wrap: break-word; min-width: 0`。在 CSS 第一条非空行（只允许 `@charset` 在它之前）写 `/* Hallmark · pre-emit critique: P# H# E# S# R# V# · weakest: <axis>, <fix taken> */`；低于 3 分的轴先改。Floor 永不豁免；Reflex 只可在 stamp 下方按记录豁免（>3 个豁免视为 house style）；Finish 回答但不阻塞。
5. **静态验收**：`python scripts/audit.py <page-dir> --strict`（建页时加 `--require-stamp` 启用 gate 20）。退出 0 = 通过，1 = 有未接受 error（`--strict` 下 warn 也算失败），2 = 输入/环境错误。修复 Floor 根因；Reflex 要么修、要么在 stamp 记录豁免；确需放行某条 warn 时用精确 `--accept <rule-id>`（只接受 warn 规则；Floor error 传入会退出 2，永不豁免）。
6. **真实浏览器补渲染项**：正文对比度 4.5:1（大字/图标/焦点环 3:1）、焦点环即时显示、`prefers-reduced-motion` 实测、320–1920 按钮与导航不换行、1280×800 首屏四要素、900px 窗口约 80 词预算、图片加载与授权署名。上游 `sloplint --render --stage hero` 可用时优先跑上游。
7. **Fresh-context reviewer**：构建线程是自己页面最弱的评审者。hero 完成后做一次 hero review；整页完成后做 finish review；用无继承上下文的独立会话，并按它的第一条结论处理。

## 两条命令的最小示例

```bash
# 0) 首次使用自动下载主题参考图与照片元数据到本机缓存（缓存幂等）
python scripts/fetch_assets.py --json
# 按需下载一张 Wikimedia 照片（输出 author / license / page，用到页面须署名）
python scripts/fetch_assets.py --photo "seoul" --json

# 1) 设计合同：先看 3 个候选主题（短名单不带大段 tokens）
python scripts/plan.py "clinic appointment booking for seniors, calm and trustworthy" --job book --project CareLoop

# 选定主题 / 自定义方向，写出 JSON 与 Markdown
python scripts/plan.py "clinic appointment booking for seniors" --job book --pick cobalt \
  --audience "older adults and caregivers" --tone "calm, plain-spoken" \
  --out plan.json --md plan.md --force
python scripts/plan.py "clinic appointment booking for seniors" --job book --pick custom --format json

# 2) 静态审计
python scripts/audit.py examples/demo-clean --strict --require-stamp --json
python scripts/audit.py examples/demo-slop --strict --require-stamp
python scripts/audit.py --list-rules
```

`plan.py` 的 JSON 为 schema 1：`job`、`direction`（`shortlist` 3 条 slim 候选；`selected_theme` 才带完整 `tokens_css / do_nots / build_hint`）、`ask_once`、`preflight`、`shape_reference`（21 项）、`gates`（Floor 39 + Reflex 50 + Ledger 1 + Finish 26 + axes 6 + stamp 规则/模板）、`next_steps`、`warnings`、`limits`、`snapshot`。输出文件预检全部通过后才写：存在且无 `--force`、是目录、父路径是文件、两个输出同路径、或写入时 OS 失败，都会拒绝；替换失败会恢复旧文件/删除新文件并清理临时文件。

## 质量门与 stamp

| 层级 | 数量 | 约束力 |
|---|---|---|
| Floor | 39 | 永不豁免：正确性、可及性、诚实、明确禁止项 + 4 条 house rule（54/58/63/67） |
| Reflex | 50 | 默认可改，但有真实理由才可豁免，写在 stamp critique 行下方；>3 个豁免即 house style |
| Finish | 26（F1–F26） | 细节工艺，只报告并回答，永不阻塞 |
| Ledger | 1（gate 32） | 构图重复度 NOTE，不计入裁决；本包用 `--exclude` / `--seed` 手动避重 |

预发射自评 6 轴：**P** Philosophy · **H** Hierarchy · **E** Execution · **S** Specificity · **R** Restraint · **V** Variety（1–5 分，<3 先修改）。stamp 模板与完整锚点见 `references/design-method.md`；gate 20 在本包是 opt-in（`--require-stamp`）：stamp 必须是 CSS 第一条非空行（只有 `@charset` 可在其前），且以 `/* Hallmark` 开头。

```css
/* Hallmark · pre-emit critique: P5 H4 E5 S3 R5 V4 · weakest: S, <fix taken> */
```

## 37 条静态规则速查

完整触发/不触发边界见 `references/audit-rules.md`。

- **Floor（26 error）**：`floor-purple-gradient`(2a) · `floor-raw-black-white`(7a) · `floor-transition-all`(10a) · `floor-hero-vh`(6a) · `floor-overflow-x-100vw`(34) · `floor-overflow-x-missing`(34) · `floor-focus-visible-missing`(26a) · `floor-focus-outline-removed`(26a) · `floor-reduced-motion-missing`(27) · `floor-emoji-icon`(30a) · `floor-card-in-card`(4) · `floor-italic-heading`(38i) · `floor-copy-tells`(19) · `floor-template-punctuation`(63) · `floor-raw-color-literal`(48) · `floor-raw-font-literal`(48) · `floor-raw-spacing`(24a) · `floor-fake-send`(70) · `floor-decorative-unlabeled`(33) · `floor-two-sticky`(56) · `floor-reveal-hidden-at-rest`(62) · `floor-tracked-caps-label`(67) · `floor-uppercase-tight-heading`(55a) · `floor-bare-1fr-image-grid`(50) · `floor-display-head-unbreakable`(50) · `floor-stamp-missing`(20, opt-in via `--require-stamp`)
- **Reflex / 人工核验（11 warn）**：`reflex-gradient-text`(2b) · `reflex-generic-display`(1) · `reflex-many-fonts`(37) · `reflex-glow-blur`(29) · `reflex-tailwind-swatch`(74) · `reflex-small-body-text`(75) · `reflex-line-length`(25) · `reflex-accented-heading`(38iii) · `reflex-three-icon-cards`(3) · `reflex-unverified-metric`(46a，人工核验；编造即 Floor) · `reflex-stock-footer`(19 WARN)

不静态检查、必须交给渲染/评审的 gate：对比度（40/41）、1280×800 首屏（44b）、320–1920 折行（49a）、900px 词数（58）、重复事实（69）、空槽（68）、section 标题字号（78）、stock close（85）、其余 Class 含 R/J 的项、全部 26 条 Finish 检查等——完整清单见 `references/audit-rules.md` 与 `references/failure-modes.md`。

## 包内文件

| 文件 | 作用 |
|---|---|
| `SKILL.md` | 本入口：事实边界、工作流、规则速查、限制与许可 |
| `data/catalog.json / data/manifest.json` | 可校验快照与完整性清单（sha256、计数、上游 7 文件 LF sha256） |
| `scripts/catalog.py` | 加载与校验、双语 job 推断、主题打分/发牌、`verify / stats / deal` CLI |
| `scripts/plan.py` | `plan` 子命令：设计合同 JSON/Markdown、确定性发牌、预检+临时文件原子替换与回滚 |
| `scripts/audit.py` | `audit` 子命令：CSS/标记解析、37 条规则、`--strict / --accept / --require-stamp / --json / --list-rules` |
| `scripts/build_catalog.py` | 从上游 checkout 重建 `data/` 快照（2026-12-16 验证与随包文件逐字节一致） |
| `scripts/fetch_assets.py` | 按固定提交下载 50 张主题参考图与 `photos.json`（755 条）到 `~/.cache/anti-slop-design-gates/hallmark-04977e15f3df`；校验缓存、`--offline` 失败关闭、`--photo` 按需下载单张照片并输出署名 |
| `scripts/selfcheck.py` | catalog 校验 + 133 项 unittest + plan/audit 冒烟 + 确定性 + accept 全路径 |
| `tests/test_catalog.py / test_plan.py / test_audit_core.py / test_audit_rules.py` | 43 + 25 + 26 + 39 = 133 项测试 |
| `examples/demo-clean` · `examples/demo-slop` · `examples/demo-plan.md` · `examples/demo-plan.json` · `examples/README.md` | 干净/命中全规则对照片（虚构样例，未接后端）与 plan 输出样例 |
| `references/catalog-facts.md` | 数据事实、分面统计、与视频口径差异、快照刷新方法 |
| `references/design-method.md` | Pre-flight、10 jobs、主题观、质量门、6 轴、建页硬约束与 sweep |
| `references/audit-rules.md` | 37 条规则的正反边界、CLI/退出码、解析器边界与未检查 gate 清单 |
| `references/failure-modes.md` | 报错/恢复表、静态边界、安装与调用注意 |
| `LICENSE` · `LICENSE-UPSTREAM` · `NOTICE.md` | 原创 MIT、上游 MIT、来源/采用范围/未包含声明 |

## 限制与未验证

- 审计是确定性文本/结构启发式，不是浏览器也不是完整 CSS AST：不测对比度、不测真实渲染折行/首屏/词数、不检查 F1–F26；CSS-in-JS 对象、动态模板字符串、跨文件 JS、shadow DOM、`@import` 外部表、深层嵌套可能漏检或误报。
- JSX/TSX 用 `HTMLParser` 近似解析：标签属性 `{...}` 表达式中的 `>`（如 `onClick={() => …}`）会先替换为实体再解析，不会截断标签；未加花括号的裸 `>` 或 TS 泛型尖括号仍可能被误读（属性 `{...}` 表达式与其中引号字符串里的 `>` 已屏蔽）。`.vue` 单文件组件的 `<template>` 被视为可见内容（文本参与可见文案/成功提示检查），`.html` 的 `<template>` 仍按惰性内容跳过；无法区分 Vue `<template v-if>` 与真正的 HTML `<template>`。
- focus-visible / outline-removed 与 heading break-word 的覆盖按元素逐条近似匹配：完整选择器（后代、子、相邻/通用兄弟；可内联于 compound 的 `:where/:is`、`:not` 与 `:first/last-child`、`:disabled`、`:checked`、`:required`、`:link` 等静态可判伪类；`:not` 内运行时伪类同样失败关闭）对照解析出的元素树；`:hover`、`:active`、`:focus-within` 等运行时伪类不当作已覆盖，裸 `:focus-visible` 视为通用近似，复杂伪类与运行时 class 可能误报/漏报。CSS outline 按规则最终有效声明判断（只有 `outline-width` 而无可见 `outline-style`、`outline-style: none`、零透明色都不算可见）；`input[type=hidden]` 不算需要焦点的交互元素；`role=presentation/none` 本身不使元素变成交互控件，但原生可聚焦元素（button、a[href]、非 hidden input 等）、交互 role、tabindex≥0 或点击事件（含 Vue `@click`/`v-on:click`、Svelte `on:click`）仍会检查焦点。在 `.jsx/.tsx/.vue/.svelte/.astro` 中，首字母大写组件（`<Button>` / `<Input>`）不按原生标签判交互。CSS 嵌套 `&` 解析为与父选择器的复合选择器；限制性 `@media`（如 `@media print`、纯特性查询 `(min-width: …)`）/`@supports`/`@container`/`@scope` 内焦点规则不算通用覆盖；仅无条件或纯媒体类型 `screen`/`all`/`only screen`（不含 `and (…)` 条件；逗号列表各项都是这些媒体类型）算覆盖；`screen and (min-width: …)` 等条件查询不算通用覆盖。未解析的 `var()` outline/box-shadow 颜色不算可见；焦点覆盖按 cascade 求有效声明（`!important` → 特异性 → 源码顺序，内联 `style` 按 inline 优先级合入），同等/更高特异性的后续 `outline: none` 或 `box-shadow: none` 会覆盖先前的可见声明，元素内联 `outline: none` 会撤销非 `!important` 的 CSS/Tailwind outline 焦点环（Tailwind ring 来自 box-shadow，需内联 `box-shadow: none` 才撤销），`outline-width: 0`（无单位零）与 `outline: 0 solid …` 不算可见宽度。Tailwind 综合同元素的 base 与 `focus-visible:` 类（含 `dark:focus-visible:` 等前缀；base 宽度可与 focus-visible 颜色组合，如 `ring-2 ring-transparent focus-visible:ring-blue-500`）：`ring-0`、`outline-none`、offset、透明/零宽、`black/0` / `blue-500/0` 等 slash 透明度、base `ring-transparent` / `outline-transparent`、未解析的 `var()` 颜色都按不可见失败关闭；`outline-[none]` / `ring-[0.0px]` 等任意值同样拒绝。亚像素非零宽（如 `ring-[0.5px]`）按可见近似。
- 卡片识别排除 BEM 子元素（`card__body` / `card__header` / `card__footer` 等）与 `bg-card` / `text-card-foreground` / `border-card` / `card-shadow` 等工具类；`line-height` 的 `em` 按比率处理、`px/rem` 按字号换算；负长度也会报答裸间距；完全透明的渐变停靠点不参与紫色渐变与渐变文字 ramp 判断；`floor-overflow-x-missing` 识别 `html`/`body` 上的 `overflow-x-clip/hidden` 与 `overflow-clip/hidden` 工具类，并在响应式/状态变体改成 `visible/auto/scroll` 或同元素存在冲突类时失败关闭；CSS 侧只由无条件或纯 `@media screen/all` 规则满足（`@media print`、特性查询、`@supports`/`@container`/`@scope` 内不算）；`floor-decorative-unlabeled` 接受 Vue `:aria-hidden="true"` / `v-bind:aria-hidden="true"`；`floor-fake-send` 按表单核对接线：`action`、该表单/后代的内联 `on*`、该表单/后代的 `data-endpoint`、被 `onSubmit` 引用的 handler 函数，或与该表单匹配（id 匹配，或单表单的通用 `submit` 监听（含 document 级 submit 监听））的网络调用才算已接线（监听回调按平衡括号解析；具名回调在监听前/后定义均可）；无关的顶层 `fetch` 不再压制假表单；HTML 注释/脚本字符串里的 `onclick` 不算；脚本 setter 必须在代码中真实出现，成功词可在脚本字符串或 DOM 文本中。`prefers-reduced-motion` 需在 reduce 媒体查询内有真正禁用 motion（`none` / ≤1ms / transform none 等）且属性族对应（animation / transition / transform）的声明，选择器保留 `:hover`/`:active` 等运行态并逐项覆盖 motion 选择器列表，仅 `*` 视为通用覆盖（`body`/`html`/`:root` 不兜底后代，`animation-iteration-count` 不算禁用）；媒体查询只接受正向 `prefers-reduced-motion: reduce` 分支（`@media not all and (`prefers-reduced-motion: reduce)` 不算兜底）；`!important` reduce 声明只压过非 `!important` motion；双方同级别时按特异性再按源码顺序比较（`* { animation: none !important }` 压不过更具体的 `.card { animation: … !important }`），同特异性 reduce 须排在 motion 之后；内联 motion 只由当前文件带 `!important` 的同属性族 reduce 声明兜底，内联 `!important` motion 无法被作者 CSS 覆盖（总是报）；无关选择器、仅 hover 兜底、继续播放动画或空块都不算。
- `--max-file-bytes` 跳过的文件记录在 `files_skipped` 并使 verdict 为 FAIL、CLI 退出 2（存在被跳过文件即失败关闭）。焦点与 overflow 按文档求值：HTML 文档只应用其 `<link rel="stylesheet">` 解析到的外部 `.css`（相对文档路径，`/` 开头相对扫描根目录，`media` 非纯 screen/all、`alternate`、`disabled` 的 link 忽略，按 link 顺序；不跟随 `@import`；未链接的外部 CSS 不套用；只扫单个 HTML 时需把链接的 CSS 一起传入），框架文件（.jsx/.tsx/.vue/.svelte/.astro）外部 CSS 视为全量共享；内嵌 `<style>` 与变量只作用于本文档。焦点态级联也合并匹配元素的基线规则（如 `#submit { outline: none }` 可压过较弱的 `button:focus-visible`），原生 `disabled` 控件（含 disabled fieldset 后代，首个 legend 内除外）不算交互元素。
- 颜色/字体变量按作用域合并：`:root` / `@theme` 定义优先于 `[data-theme]` / `.dark` / 内联覆盖，避免主题覆盖掩盖默认页；`var()` 最多展开 2 层，运行时主题切换无法判定。
- 主题 tokens/do-nots/build hint 与 gate 文本来自上游 MIT 仓库（已注明）；50 张主题参考图与 755 条照片元数据不随包分发，由 `scripts/fetch_assets.py` 按固定提交下载到本机缓存（`--offline` 失败关闭）；照片二进制只在 `--photo` 时按需下载单张；上游 Node 工具链未随包。下载失败时不静默伪造素材，可用包内 catalog 继续 plan/audit 并在交付中注明。
- 下载脚本只用 Python 3.9+ 标准库，不依赖 git；2026-12-17 在 Windows 实测首次下载成功，缓存复用与离线缺失退出 2 有自动化测试。本包不声称复现上游浏览器渲染与真实 lint 的全部能力。
- 快照固定在 2026-12-16 提交；上游更新后需用 `scripts/build_catalog.py` 重建并同步更新硬校验与测试。
- 只在 Windows + Python 3.13 实跑；脚本按 3.9+ 标准库编写但 macOS/Linux 未实跑。
- `reflex-unverified-metric` 只提示“需核验”，不判断数字真假；`--accept reflex-unverified-metric` 视为人工确认该指标已核实，若确属编造仍按 Floor gate 46a 处理，不可豁免。
- 未在真实浏览器逐页渲染示例或用户项目；“demo-clean 严格 0 命中”只证明没有触发这 37 条静态规则。

## 来源与许可

上游数据来自 MIT 许可的 `Nutlope/hallmark`（提交 `04977e15f3dfd6ee4b74c887dac3eb52665d6c92`，Copyright (c) 2026 Hallmark contributors）：gates/anatomy/主题索引与 tokens·do-nots·build hint/photos 统计/macrostructure 等，见 `NOTICE.md` 与 `LICENSE-UPSTREAM`。本包原创脚本、37 条静态规则、测试、示例与文档为 MIT（`LICENSE`），与 Together AI / Nutlope 无隶属或背书关系。原视频信息来自 `BV1iw1gzDEyW`（宝藏青临，2026-12-16 快照）。主题参考图与 `photos.json` 元数据由 `scripts/fetch_assets.py` 按同一 MIT 提交下载到本机缓存；照片保留各自 Wikimedia Commons 许可，使用 `--photo` 时输出的 author / license / page 必须保留署名。
