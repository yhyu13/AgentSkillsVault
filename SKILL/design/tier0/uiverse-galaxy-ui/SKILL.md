---
name: uiverse-galaxy-ui
description: 从 Uiverse Galaxy 开源 UI 组件库（3800+ 按钮、卡片、加载动画、表单、开关与提示）中离线检索、审计并集成组件到 HTML/CSS、Tailwind、React 或 Vue 项目。Use when 用户要找好看的按钮/加载动画/卡片/开关/输入框/表单组件、想用 Uiverse 或 Galaxy 的代码、需要复制前检查可访问性与 MIT 署名、要扫描本地 galaxy 仓库或自动下载固定提交的 galaxy 快照时使用。不用于从零设计整套 UI 系统、生成图片或替代无障碍人工验收。
version: "2026.12.16"
license: MIT
metadata:
  category: design
  outputs: component, css, preview, audit
  verified_on: windows / python 3.13 / galaxy adbd2ad
---

# Uiverse Galaxy UI 组件检索与集成

把“看到一个好看的按钮，直接复制粘贴”变成可验证的流程：**先搜、再审、带作用域提取、补可访问性、写明 MIT 来源**。Galaxy 的组件是独立 HTML 片段而不是 npm 包，类名、类型选择器、`:root` 和关键帧常全局裸写，动效默认全开；盲贴进宿主容易撞样式、漏焦点样式或破坏减弱动效设置。

## 先看事实与边界

| 项 | 核实值（2026-12-16） |
|---|---|
| 仓库 | `uiverse-io/galaxy`，默认分支 `main`，快照提交 `adbd2adde0a299a3956ea288fb444ec01891ca41` |
| 自动获取 | `scripts/fetch_repo.py` 下载固定提交 tarball 到 `~/.cache/uiverse-galaxy-ui/galaxy-adbd2adde0a2`（2026-12-17 实测 2,434,859 bytes / 3802 HTML / 11 类）；无需 git，校验 MIT 许可、目录与 HTML 计数，缓存命中不联网 |
| 规模 | 本地快照 3802 个 HTML 组件；11 个分类（Buttons 1231、Cards 726、loaders 718、Toggle-switches 260、Inputs 226、Forms 180、Checkboxes 171、Patterns 103、Radio-buttons 102、Tooltips 62、Notifications 23）；927 个作者 |
| 技术分布 | 纯 CSS 3317、纯 Tailwind 433、CSS+Tailwind 混用 52（分类器排除组件 `<style>` 中定义过的类名；仍属启发式） |
| 许可 | 根目录 `LICENSE` 为 MIT（Copyright (c) 2023 Uiverse.io）；保留版权与许可声明即可商用，README 说署名原创作者与 Uiverse.io 非强制但被重视 |
| 星标 | 15,668（GitHub API 时点值，不等于能力，不要写成固定值） |
| 维护方式 | 仓库最后推送 2024-09-02；README 明确直接 PR 会被忽略，贡献需在 uiverse.io 提交并审核，通过后自动同步。把本地仓库当**快照归档**，要最新组件去 uiverse.io |

原视频 `BV1UCyXzfE8v` 的“1.5 万 Star、一键复制、悬停点击动效调好、MIT 可商用、社区过审入库”与仓库一致；但原片是 41 秒宣传片，没有讲选择器/关键帧冲突、Tailwind 构建依赖、无障碍和减弱动效。细节与逐项核实见 `references/galaxy-facts.md`。

## 什么时候用，什么时候不用

| 场景 | 用本技能 | 说明 |
|---|---|---|
| 要一个霓虹按钮、加载动画、卡片、开关或表单控件 | 是 | 先按分类/标签搜本地快照，再审计与提取 |
| 已克隆或拿到 galaxy 仓库，想离线定位组件 | 是 | 没有本地仓库时按工作流第 0 步运行 `scripts/fetch_repo.py` 自动下载固定提交（无需 git） |
| 没有本地仓库，希望使用时自动拉取组件库 | 是 | `python scripts/fetch_repo.py --json` 幂等下载到本机缓存并返回 `repo_dir`；`--offline` 只认已有缓存，缺失退出 2 |
| 要把组件贴进 HTML/CSS、Tailwind、React、Vue | 是 | `extract` 拆分 HTML/CSS、作用域化并写 NOTICE |
| 需要整套设计系统、品牌规范或多页面产品 | 不单独用 | 只当零件库，整体设计另用设计流程 |
| 要保证真实屏幕阅读器、对比度或全键盘可用 | 不替代 | 审计只做静态启发式检查，必须真机复核 |

## 四条硬门槛

1. **先审计再复制，警告要处理或明确登记。** `audit` 对 CSS 括号不平衡、`<style>` 混入整页 HTML、未闭合 `<style>` 直接报 ERROR；`extract --strict` 下任何残留警告都必须修复，或用 `--accept-warn <code,...>`（只接受当前组件实际出现的警告码，已解决的旧码会忽略，写错/写泛都会退出 2）明确登记到 `extract.json` 的 `accepted_warnings`。
2. **纯 CSS 组件必须带前缀提取。** `extract --prefix <name>` 做四件事（凡有 CSS 产物且未加前缀时，`extract.json` 的 `warnings` 会有 `css-unscoped`，`--strict` 会拒绝）：同步给 HTML/CSS 类名加前缀、把所有规则选择器（含 `figure`、`BODY`、`html body .x`、`:root` 等类型/根选择器，属性选择器 `[...]`/引号内值除外）收进 `<name>-scope` 容器、把 `@keyframes`（含 webkit/moz/o/ms 前缀）名与 CSS/动画引用的自定义属性/内联 `style` 里的 `animation` 引用同步改名、对产物做二次解析校验（任何未作用域选择器、嵌套 CSS 内部选择器或残留旧关键帧名都直接退出 2）。HTML 外层生成 `<div class="<prefix>-scope">` 包裹层：组件没有会画盒/绘制的根规则（如仅 `:root{--vars}` 或无根规则）时 `component.css` 会给容器加 `display: contents` 保持布局透明；有 `body{background;display;min-height}` 等非自定义属性根规则时容器是真实块级画布（`extract.json` 的 `scope_wrapper_mode` 记为 `contents` 或 `block`）。`@import`/`@charset` 保持在基规则之前，内联 `style` 与被动画引用的自定义属性里的关键帧引用同步改名；提取后二次解析校验失败会直接退出 2，不写出坏产物（CSS 嵌套语法与未知 at-rule 内部规则也按失败关闭）。宿主必须保留包裹层与 `component.css`。Tailwind 或 mixed 组件禁止改类名；若分类器误判可人工确认后 `--tech css --force-tech`，`requires-tailwind-build` 不会被当作已解决，若加了 `--prefix` 还会留下 `tailwind-classes-renamed` 警告且 `scoping_complete=false`。
3. **安全默认拒绝。** 含 `<script>`、内联事件或 `javascript:` URL 的组件，`extract` 默认退出；确认来源并人工审查后才能加 `--allow-js`。带 JS 又加前缀时会留下 `js-not-rewritten` 警告（脚本里引用的旧类名不会自动改）。外部图片、字体和 `url(http...)` 必须在集成前改为本地资源或明确接受网络依赖。
4. **来源与许可随代码走。** `extract` 自动生成 `NOTICE.txt`（作者、原文件、仓库链接、MIT 全文）并在 HTML/CSS 顶部加注释；不要删除署名头后再分发。

## 工作流

以下命令在技能目录下执行；`<galaxy>` 为第 0 步输出的本地缓存目录（固定提交 tarball 解压，只读快照）。

```bash
# 0. 首次使用自动下载固定提交的 galaxy 仓库到本机缓存（无需 git；缓存幂等）
python scripts/fetch_repo.py --json        # 输出 repo_dir / html_files / cached；也可 --path 只取目录
GALAXY="$(python scripts/fetch_repo.py --path)"   # 作为后续命令的 <galaxy>
# 离线只用已有缓存（缺失退出 2）：python scripts/fetch_repo.py --offline --path

# 1. 建索引（无网络，标准库，确定性输出）
python scripts/galaxy.py index --repo <galaxy> --out galaxy-index.json

# 2. 搜索：可组合关键词、分类、技术、标签、动效、安全过滤
python scripts/galaxy.py search --index galaxy-index.json --query "neon loader" --tech css --limit 5
python scripts/galaxy.py search --index galaxy-index.json --category Buttons --tag hover --motion --safe

# 3. 审计单个组件（--strict 让警告也返回退出码 2）
python scripts/galaxy.py audit --repo <galaxy> --file Buttons/0x-Sarthak_hungry-penguin-30.html --strict

# 4. 提取：拆分 HTML/CSS，作用域化，加署名；--strict 拒绝未接受警告
python scripts/galaxy.py extract --repo <galaxy> --file Buttons/0x-Sarthak_hungry-penguin-30.html \
  --out ./ui/cta --prefix ui --strict \
  --accept-warn focus-style-missing,reduced-motion-missing --json

# 5. 自测整包
python scripts/selfcheck.py
```

第 0 步脚本固定提交 `adbd2adde0a299a3956ea288fb444ec01891ca41`，从 codeload 下载 tarball 并在临时目录安全解包（拒绝路径穿越/绝对路径/盘符），校验 `LICENSE` 含 MIT、11 个分类目录与 3802 个 HTML；任一不符退出 2 且不破坏已有缓存。默认缓存 `~/.cache/uiverse-galaxy-ui/galaxy-adbd2adde0a2`（`--dest` 或环境变量 `GALAXY_CACHE` 覆盖）；`--force` 强制重下；网络不可用且无缓存时直接退出 2，不要拿空目录冒充组件库。下载失败时也可把已有的可信 galaxy checkout 通过 `--repo` 传给 `galaxy.py`。

搜索输出会带上风险标记：`js`、`ext=数量`、`a11y-name-missing`、`no-reduced-motion`。先看标记再决定候选，不要只看视觉效果。`--tech` 覆盖必须配 `--force-tech`；`extract --json` 记录 `detected_tech`、`tech_override` 与 `force_tech`。旧 schema 的索引会被拒绝，需重建（schema 2）；`--force-tech` 必须与 `--tech` 一起用。提取先写临时目录、全部校验通过后再替换 `--out`，拒绝时不会破坏已有的上次产物；成功重提取会清掉同源旧产物。完整参数以 `python scripts/galaxy.py --help` 为准。

### 提取产物怎么读

| 文件 | 用途 |
|---|---|
| `component.html` | 去掉 `<style>`、带署名头、类名前缀与 `<prefix>-scope` 包裹层的 HTML 片段 |
| `component.css` | 带前缀时：作用域化 CSS（所有选择器在 `<prefix>-scope` 下、关键帧已改名、按需带 `display:contents` 基规则，CSS 注释会被剥离，产出统一 LF）；不带前缀时按原样输出，仍可能含全局选择器/关键帧 |
| `preview.html` | 自包含预览；Tailwind 组件默认只留提示，加 `--with-tailwind-cdn` 才接 CDN |
| `NOTICE.txt` | 作者、原文件、标签、仓库链接、MIT 全文 |
| `extract.json` | 源哈希（原始字节）、作用域信息、`scope_wrapper_mode`、`scoping_complete`、`resolved_warnings`、`accepted_warnings`、`unaccepted_warnings` |

本地预览可以起一个临时静态服务器：

```bash
python -m http.server 8080 --directory ./ui/cta
# 打开 http://localhost:8080/preview.html
```

## 集成要点

- **HTML/CSS**：把 `component.html` 放进页面，把 `component.css` 引入；保留 `<prefix>-scope` 包裹层，不要只拿里面的标签而丢掉外层。宿主已有 reset 时复核字号、`line-height`、`box-sizing`。
- **React**：把 `class` 改为 `className`，`for` 改为 `htmlFor`，自闭合标签补 `/`；保留包裹层 `className="<prefix>-scope"` 并 import `component.css`（`display:contents` 已写在 CSS 里，不需要内联 style）。带 JS 的组件需改写成 `useEffect`/事件处理，不直接把 `<script>` 塞进 JSX。
- **Vue**：模板部分放 `<template>`，CSS 放非 scoped 的 `<style>` 或配合 `:deep()` 使用；`v-html` 注入的内容拿不到 `data-v-*`，`<style scoped>` 对它无效。纯 CSS 组件用 `--prefix` 的作用域包裹层兜底。
- **Tailwind**：确认宿主已有 Tailwind 构建和对应的 `dark:`/`hover:`/`focus:`/`motion-reduce:` 变体；`extract.json` 的 `warnings` 含 `requires-tailwind-build` 时不要假装离线可用。预览页加 `--with-tailwind-cdn` 只用于临时查看，生产不要引 CDN。Tailwind 的 focus/动效信号来自类名启发式（`focus:`、`hover:`、`animate-*`、`motion-reduce:`），仍需浏览器复核。
- **无障碍补丁**：`a11y-name-missing` 补可见文本、`aria-label` 或 `<label>`；`focus-style-missing` 补 `:focus-visible`；`reduced-motion-missing` / `reduced-motion-empty` / `reduced-motion-no-preference` 补真实的 `@media (prefers-reduced-motion: reduce)` 停用规则（空块和 `no-preference` 不算）。代码模板见 `references/integration-recipes.md`。
- **ID 与字体**：本工具不改写 `id`、`#id` 选择器、`url(#id)` 或 `@font-face`；这些会以 `element-ids-present`、`id-selectors-present`、`url-id-refs-present`、`font-face-global` 警告出现，并让 `scoping_complete=false`，需人工改唯一名或 `--accept-warn` 登记。

## 常见失败与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| 页面样式互相污染 | 组件有全局短类名、类型选择器、裸 `@keyframes` 或 `:root` | 纯 CSS 用 `extract --prefix ui` 并保留 scope 包裹层；不要只改 HTML 或只改 CSS |
| 背景/布局规则不生效 | 组件写了 `body{background}` 却套在 `display:contents` 容器上 | 已按根规则自动切换为真实块级画布；仍要保留生成的 `component.css` 包裹规则 |
| Tailwind 组件粘进项目没样式 | 宿主无 Tailwind 构建或类被改名 | 保留原类名，接入宿主 Tailwind；`--prefix` 会明确拒绝 |
| 复制后字体不对 | 组件引用 Google Fonts 或系统缺失字体 | 看 `external-assets` 警告，换成本地/系统字体或在宿主加载并记录来源 |
| 动效让前庭敏感用户不适 | 组件默认无限动画，`prefers-reduced-motion` 缺失、为空块或只写 `no-preference` | 补 `reduce` 降级规则；审计不把空块/no-preference 算通过 |
| 提取报 `css-braces-unbalanced` / `style-contains-markup` / `style-unclosed` | 源文件本身损坏：快照工具信号 1 个 `style-contains-markup` + 3 个 `style-unclosed`（4 个文件粘有整页 HTML），另有 1 个独立文件括号不平衡，共 5 个 ERROR 组件 | 换组件或人工修好再提取；不要绕过闸门 |
| 提取报 `scoping verification failed` | CSS 用了本工具不处理的嵌套语法（快照 8 个嵌套 CSS 组件因此被拒；未知 at-rule 内规则也按失败关闭，但快照未触发） | 人工改成扁平规则，或换组件；不要把失败当通过 |
| `--prefix` 被拒绝 | 技术为 Tailwind 或 mixed；或纯 CSS 被启发式误判 | 不加前缀提取（有 CSS 产物时会得到 `css-unscoped` 警告）；确认纯 CSS 后用 `--tech css --force-tech` 并接受相应警告 |
| 严格模式拒绝提取 | 有未接受警告，或 `--accept-warn` 写了不存在的码 | 修代码，或用当前警告的实际 code 列表登记；`extract.json` 保留 accepted/unaccepted |
| 提取时输出目录已有别的组件产物 | 防止旧文件冒充本次结果 | 换新 `--out`；工具会拒绝覆盖非自己生成的文件（例如项目自己的 `NOTICE.txt`），拒绝时保留原有文件不删除 |
| 预览里没有样式 | Tailwind 组件没接构建，或 CDN 选项没开 | 只把 CDN 当预览开关；生产用宿主构建 |

更多实测数据与边界见 `references/failure-modes.md`，审计规则与未检查项见 `references/audit-rubric.md`。

## 交付前检查

1. 改动来自真实 galaxy 文件，记录源路径与原始字节 `sha256`（`extract.json` 有）。
2. 纯 CSS 组件保留 scope 包裹层，`scoping_complete=true`（若有 id/@font-face/未改写 JS 等残留，逐条处理或登记）；Tailwind 组件没有被改类名。
3. `audit` 无 ERROR；所有 WARN 要么已修，要么在 `extract.json` 的 `accepted_warnings` 里明确登记，`unaccepted_warnings` 为空。
4. 可交互元素有可访问名称、焦点样式和减弱动效规则；外部资源已本地化或已声明。
5. `NOTICE.txt` 随代码交付，MIT 声明未删。
6. `python scripts/selfcheck.py` 返回 0（62 项测试）；有页面渲染条件时打开 `preview.html` 人工看一眼。

## 文件地图

- `scripts/galaxy.py`：索引、搜索、审计、提取 CLI（仅标准库）。
- `scripts/fetch_repo.py`：按固定提交下载并校验 galaxy 仓库到本机缓存（无需 git；`--json / --path / --offline / --force / --dest`）。
- `scripts/selfcheck.py`：跑单元测试与 CLI 冒烟路径。
- `tests/test_galaxy.py`：27 项基础单元/集成测试。
- `tests/test_regressions.py`：35 项第 3/4/5/6/7 轮回归测试（作用域二次校验正反例、传递式自定义属性动画、根画布与 `@import`/`@charset` 顺序、嵌套 CSS 与未知 at-rule 关闭、属性选择器保护、ID 闸门、失败恢复与输出目录保护等）。
- `references/galaxy-facts.md`：2026-12-16 快照数据、原视频说法核实与来源。
- `references/integration-recipes.md`：HTML/CSS、React、Vue、Tailwind 与无障碍补丁模板。
- `references/audit-rubric.md`：每项审计信号的含义、处置与未覆盖范围。
- `references/failure-modes.md`：实测坏例与处理方式。
- `examples/galaxy-sample/`：3 个真实组件的迷你样本仓库（MIT，含原文件名与 `LICENSE`）。
