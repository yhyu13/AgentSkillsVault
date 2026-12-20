# 失败场景与恢复

> 原则：所有失败都明确退出码并尽量不留下半成品。静态审计退出 0/1/2，plan 退出 0/2。

## 1. 目录与快照

| 现象 | 原因 | 处理 |
|---|---|---|
| `CATALOG ERROR: catalog sha256 mismatch` | `data/catalog.json` 或 `manifest.json` 被改动/损坏；或手工换了 catalog 没更新 manifest | 从 skill 目录恢复两文件；若确需重建，用 `scripts/build_catalog.py --repo <upstream>` 同时生成两文件再跑 `catalog.py verify` |
| `CATALOG ERROR: manifest count … does not match` | 只改了 JSON 没更新 manifest 计数 | 重建快照并重跑 `selfcheck.py` |
| `CATALOG BUILD ERROR: checkout HEAD is …` / `checkout has uncommitted tracked changes` / `pinned upstream file hash mismatch` | `build_catalog.py` 要求 clean checkout 且 HEAD 精确等于固定提交，并核对 tracked 187 文件 / 7,079,805 bytes 与 7 个 pinned LF 哈希（无 git 时仍核对 7 个哈希）；回滚失败会在消息里列出需人工恢复的路径 | 检出 `04977e15f3dfd6ee4b74c887dac3eb52665d6c92` 的 clean checkout 后重建；失败时不写 `data/`；若消息含 `rollback incomplete` 按列出的路径手工恢复 |
| `CATALOG ERROR: invalid JSON` / `cannot read` | 文件缺失、非 UTF-8 或路径不在 skill 目录内 | 确认在 skill 根运行，恢复 `data/` |
| `CATALOG ERROR: invalid UTF-8` | `data/manifest.json` 或 `data/catalog.json` 不是 UTF-8 | 恢复 UTF-8 文件；catalog 读取会包成 `CatalogError`，CLI 退出 2 而不是 traceback |
| 上游更新后测试失败 | 计数/结构硬校验（50 主题、39 Floor、50 Reflex、26 F 检查等）发生变化 | 重新比对上游 `gates.md` / `themes/index.json`；同步更新 `scripts/catalog.py` 的硬校验与 `tests/test_catalog.py`，不要静默放宽 |

## 2. plan.py

| 现象 | 原因 | 处理 |
|---|---|---|
| `PLAN ERROR: cannot infer a job` | brief 没有任何 job 关键词（常见于“developer api docs”这类只描述领域不描述动作的 brief） | 传 `--job` 显式指定 10 个 slug 之一 |
| `PLAN ERROR: brief is ambiguous between jobs` | 例如 “book tickets” 同时命中 book 与 attend | 传 `--job` 明确选择；工具不猜 |
| `themes-dealt-by-seed` 警告 | brief 没命中任何主题关键词，按 seed 发了 3 个 | 补充更具体的行业/受众/语气词，或 `--genre`、`--pick`；结果本身仍可用但匹配度为 0 |
| `pick-outside-shortlist` 警告 | `--pick` 选的 slug 合法但不在本次 3 个候选里 | 正常，仍会加载该主题完整 tokens/do-nots/build hint |
| `PLAN ERROR: picked theme … is in genre …` | `--genre` 与 `--pick` 互相矛盾 | 去掉 `--genre` 或换同 genre 的主题 |
| `PLAN ERROR: picked theme … is also in --exclude` | 同一主题既排除又选中 | 从 `--exclude` 移除该 slug |
| `PLAN ERROR: output exists (pass --force to overwrite)` | 目标文件已存在且无 `--force`；预检失败时所有目标都不写 | 换路径或加 `--force` |
| `PLAN ERROR: two outputs resolve to the same path` / `--out and --md resolve to the same path` | JSON 与 Markdown 指向同一文件 | 给两个不同路径 |
| `PLAN ERROR: output path is a directory` / `output parent is not a directory` | 路径类型冲突 | 修正路径 |
| `PLAN ERROR: failed to write outputs` | 写入/替换阶段 OS 错误（磁盘满、权限、文件占用） | 正常会回滚已替换文件并清理临时文件；若消息含 `rollback incomplete, manual recovery needed for:`，说明回滚本身也失败，按列出的路径手工恢复后再重试 |
| 运行位置错误 | 脚本用 `Path(__file__)` 定位 skill 根，可在任意 cwd 调用；但相对输出路径按当前 cwd 解析 | 输出用明确路径 |

## 3. audit.py

| 现象 / 退出码 | 原因 | 处理 |
|---|---|---|
| 退出 2 `path does not exist` / `not a file or directory` | 目标路径不存在 | 修正路径 |
| 退出 2 `unsupported file extension` | 直接传了单个非支持文件（支持 `.html .htm .css .jsx .tsx .vue .svelte .astro`） | 传目录或支持的文件 |
| 退出 2 `no supported files found` | 目录里没有支持文件，或全部超过 `--max-file-bytes`（默认 1 MB）被跳过 | 检查目录/放宽上限；注意跳过文件可能掩盖问题 |
| 退出 2 `file is not UTF-8` | 源文件不是 UTF-8（如 GBK 保存） | 转成 UTF-8 再审计 |
| 退出 2 `snapshot check failed` | `data/catalog.json` / manifest 缺失、损坏或 sha 不符 | 恢复 `data/`；audit 现在也会校验快照，不再在快照损坏时给 PASS |
| 退出 2 `parse error` | 标记解析器异常 | 定位报错文件；这是失败关闭，不会给假 PASS |
| 退出 2 `unknown --accept rule id` / `cannot accept Floor error rule` | `--accept` 只接受 warn 规则的精确 ID；Floor error 永不豁免 | 运行 `--list-rules` 查 ID；Floor 问题修根因，不能靠 accept 放行 |
| 退出 1（有 error） | 命中未接受的 Floor 规则 | 修根因；Floor error 不能用 `--accept` 放行（传入会退出 2） |
| 退出 1（仅 warn，且带 `--strict`） | Reflex/人工核验警告在严格模式下视为失败 | 修复或在 stamp/记录里写明豁免理由；需要放行某个 warn 时用 `--accept <warn-id>` 精确接受 |
| 退出 0 但有 warn（未带 `--strict`） | 默认只有 error 导致失败 | 发布前建议用 `--strict` 或逐条看 warn |
| `floor-stamp-missing` 默认不出现 | gate 20 是工作流标记，第三方项目常无 stamp，故默认不启用 | 用本方法建页时加 `--require-stamp`；stamp 必须是 CSS 第一条非空行（只有 `@charset` 可在其前），以 `/* Hallmark` 开头（对齐上游 sloplint check20） |
| 误报（由 heuristic 引起） | 见下节边界 | 修代码或把误报场景补进测试；warn 级误报可用 `--accept` 精确接受，Floor 误报不能靠 accept 掩盖 |

## 4. 已知静态边界（不是 bug，但要知道）

- **不做渲染**：不解析浏览器计算样式；不测对比度、不测 1280×800 首屏、不测 320–1920 折行、不测 900px 词数、不检查 F1–F26。上游 `sloplint --render` / 真浏览器必须补上。
- **不是 CSS AST**：用轻量 tokenizer/递归块解析，处理注释、字符串、嵌套括号、`@media/@supports/@keyframes/@font-face/@property/@theme/@starting-style` 与一层嵌套；CSS-in-JS 对象、动态模板字符串、CSS Modules 运行时类名、深层嵌套 CSS、`@import` 外部表不展开。
- **标记解析**：HTMLParser 对 HTML/JSX/TSX/Vue/Svelte/Astro 做启发式解析；JSX 属性里含裸 `>` 的箭头函数可能截断标签；TypeScript 泛型尖括号可能被当作标签；`className` 的动态表达式只提取静态可读 token。
- **变量解析**：`:root` / `@theme` 默认值优先，主题覆盖（`[data-theme]` / `.dark` / `.theme-*` / 内联）只作回退；`var()` 最多展开两层，动态嵌套、运行时主题切换无法判定。token 块只认纯 token 选择器，`:root .hero` 不再豁免；focus / outline / break-word 覆盖按完整选择器与解析出的元素树近似（简单解包 `:where/:is`，复杂伪类与运行时 class 不完整求值）；`var()` 会尝试解析 fallback。
- **规则本身的启发式边界**：`floor-hero-vh` 对排查 selector 含 hero/banner/masthead/cover/fold/splash 或 ≥95vh 的声明；`floor-overflow-x-missing` 对每个完整 `<html>/<body>` 文档检查共享 CSS 的 `overflow-x/overflow`（仅无条件或纯 `@media screen/all` 规则；print/特性查询/`@supports`/`@container`/`@scope` 内不算）与该文档内联/Tailwind `overflow-x-clip/hidden`、`overflow-clip/hidden` 类；响应式/状态变体改成 `visible/auto/scroll` 或同元素冲突类时失败关闭；`floor-reduced-motion-missing` 按每个源文件（CSS 文件或每个含 `<style>` 的标记文件）成组判定，reduce 媒体查询内需有真正禁用 motion（`none` / ≤1ms / transform none 等）且属性族对应（animation / transition / transform）的声明，选择器保留运行态伪类并逐项覆盖 motion 选择器列表，仅 `*` 视为通用覆盖（`body`/`html`/`:root` 不兜底后代，`animation-iteration-count` 不算禁用；通用 `*` 须带 `!important`；`!important` reduce 只压非 `!important` motion，同级别时按特异性与源码顺序比较）；同特异性 reduce 规则须排在 motion 规则之后或带 `!important`；无关选择器、仅 hover 兜底、继续播放动画或空块不算；内联 motion 只由当前文件带 `!important` 的 reduce 声明按同属性族兜底（内联 `!important` motion 总是报）；否定媒体查询（`@media not all and (prefers-reduced-motion: reduce)`）不算 reduce 兜底；`reflex-many-fonts` 在第 4 个不同字体处报一次；`floor-focus-visible-missing` / `floor-focus-outline-removed` 按交互元素逐个匹配完整选择器（原生 `disabled` 控件不算交互；HTML 文档只套用 `<link>` 解析到的外部 CSS（`/` 开头相对扫描根目录），未链接的 CSS 不覆盖该文档；焦点态级联合并基线规则，基线 `outline: none` 可压过较弱的焦点规则；混合选择器列表按匹配分支判定焦点信号；overflow 的 html/body 覆盖按完整选择器匹配实际元素）（按实际匹配分支算特异性；主题带伪元素或不可解析属性标志的选择器不算覆盖）并按 cascade 合并有效 outline/box-shadow 声明（后续同/高特异性 `outline: none` 会撤销先前可见声明；`outline-width: 0` 算零宽）（后代/子/通用兄弟，可内联的 `:where/:is`、`:not` 与静态可判伪类（`:not` 内运行时伪类也失败关闭）；`:hover`/`:active`/`:focus-within` 等运行时伪类不视为已覆盖，裸 `:focus-visible` 视为通用近似；`input[type=hidden]` 不算交互元素；`role=presentation/none` 不单独算交互，但可聚焦原生元素、tabindex 或点击事件（含 Vue `@click`/`v-on:click`、Svelte `on:click`）仍算；框架文件中的大写组件 `<Button>`/`<Input>` 不按原生标签判交互；CSS 嵌套 `&` 解析为父选择器复合；限制性 `@media`（print/纯特性查询）/`@supports`/`@container`/`@scope` 内规则不算通用焦点覆盖；仅无条件或纯媒体类型 `screen`/`all`/`only screen`（不含 `and (…)` 条件）算覆盖）；Tailwind focus 综合同元素 base 与 `focus-visible:` 类（含 `dark:focus-visible:` 前缀；base 宽度可与 focus-visible 非透明颜色组合），零宽/透明/`none`/offset、`black/0` / `blue-500/0` slash 透明度、base `ring-transparent` / `outline-transparent`、未解析 `[color:var(--x)]` 与 `outline-[none]` / `ring-[0.0px]` 均失败关闭；CSS outline 按规则最终有效声明（仅 `outline-width` 无可见 style 不算）；`var()`（含 fallback）最多展开 2 层；卡片识别排除 `card__body` 等 BEM 子部件与 `bg-card` / `text-card-foreground` / `border-card` / `card-shadow` 等工具类；`line-height` 的 `em` 按比率、`px/rem` 按字号换算；负长度按裸间距报；完全透明渐变停靠点对紫色与渐变文字 ramp 都忽略；`floor-decorative-unlabeled` 接受 Vue `:aria-hidden="true"` / `v-bind:aria-hidden="true"`；`floor-fake-send` 按表单核对 `action`、表单/后代内联 `on*`、表单/后代 `data-endpoint`、`onSubmit` 引用的 handler 函数或与表单关联的 `submit` 监听（监听回调按平衡括号解析，具名回调在监听前/后定义都解析；无关顶层 fetch、无关 data-endpoint、其他表单监听不压制；HTML 注释/脚本字符串里的 `onclick` 不算）；脚本 setter 必须在屏蔽注释/字符串后的代码中真实出现，成功词可来自脚本字符串或 DOM；JSX/TSX 标签属性里 `{...}` 表达式中的 `>`（如箭头函数 `onClick={() => …}`）先替换为实体再交给 HTMLParser，不会提前截断标签；未加花括号的裸 `>` 或 TS 泛型仍可能误读；`.vue` SFC 的顶层 `<template>` 是可见内容容器（其文本参与 `floor-copy-tells`、`reflex-unverified-metric`、`floor-template-punctuation` 与 `floor-fake-send` 成功提示判定），`.html/.htm` 中的 `<template>` 仍按惰性内容跳过；`floor-reveal-hidden-at-rest` 只认正向 `.js` / `[data-js]` 作用域；`floor-stamp-missing` 大小写敏感且 `/*` 后至少一个空白（`/*Hallmark` 不算）；`floor-tracked-caps-label` 对未声明 font-size 的规则仅在 label/caption/nav/tag/chip 等选择器上判定；`reflex-unverified-metric` 只提示核验，是否编造必须由人确认（若编造则属于 Floor gate 46a，不可豁免）。
- **路径与大小**：跳过 `node_modules/.git/dist/build/out/.next/.nuxt/.svelte-kit/coverage/.venv/venv/__pycache__/.cache/target/vendor`；单文件 >1 MB 跳过并记录在 `files_skipped`；零文件、全部被跳过或存在被跳过文件都会失败关闭（`audit_paths` verdict=FAIL，CLI 退出 2）。

## 5. fetch_assets.py

| 现象 / 退出码 | 原因 | 处理 |
|---|---|---|
| 退出 2 `FETCH ERROR: --offline but no valid cache at …` | 本地缓存缺失、不完整，或 commit / photos.json sha 不符 | 联网运行一次 `python scripts/fetch_assets.py --json` 重新下载；不要绕过校验 |
| 退出 2 `FETCH ERROR: photos.json LF sha256 mismatch` | 下载到的元数据与 `data/manifest.json` 固定哈希不一致（上游变动或网络中间页） | 重试；仍失败则不要使用该文件，核对上游提交是否为 `04977e15f3dfd6ee4b74c887dac3eb52665d6c92` |
| 退出 2 `FETCH ERROR: theme image … is not a JPEG` / `photo payload is not …` | 下载到 HTML 错误页或损坏图片 | 检查网络/代理；缓存不被写入坏文件，重试即可 |
| 退出 2 `FETCH ERROR: no photo matched: …` / `refusing non-Wikimedia photo URL` | `--photo` 片段没命中 `photos.json`，或元数据 URL 不是 Wikimedia | 用 `photos.json` 里的 id/tag 片段重试；工具拒绝非 Wikimedia URL 是安全闸门 |
| 退出 2 `FETCH ERROR: cannot read bundled catalog/manifest` | skill 包不完整 | 重新安装 skill，确认 `data/catalog.json` 与 `data/manifest.json` 存在 |
| `--photo` 输出的 author / license / page 被丢掉 | 只取了图片，没有随页面保留署名 | 下载的 Wikimedia 照片不是 MIT 自动覆盖；页面或交付说明必须保留输出的 author、license 与 page 链接 |

## 6. 安装与调用注意

- skill 根为 `anti-slop-design-gates/`；所有脚本用 `Path(__file__).resolve().parent.parent` 定位自身数据，不依赖 cwd。
- 只依赖 Python 3.9+ 标准库；Windows PowerShell 下用 `python`（装有 py launcher 时也可用 `py -3`）；不要用 `&&` 连接命令（PowerShell 5.1）。
- 旧版 Windows 控制台若中文乱码，脚本内部会 `reconfigure(encoding="utf-8")`；在 PowerShell 可先设 `[Console]::OutputEncoding = [Text.Encoding]::UTF8` 与 `$env:PYTHONIOENCODING="utf-8"`。
- `python -B` 或 `PYTHONDONTWRITEBYTECODE=1` 可避免生成 `__pycache__`；`selfcheck.py` 自己会设置。
- `selfcheck.py` 在导入 `catalog`/`audit` 前设置 `sys.dont_write_bytecode = True`，避免在包内生成 `__pycache__`；快照与安装目录发布前仍应清掉任何残留字节码。
