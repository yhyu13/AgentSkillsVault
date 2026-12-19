# Audit rules — 17 条静态规则（边界、误报与依据）

## 0. 扫描契约

- **只读**：不写目标目录；不执行目标中的代码；不安装依赖。
- **目标**：单文件或目录；扩展名 `.html .htm .css .jsx .tsx .vue .svelte .astro`。目录遍历跳过 `.git node_modules dist build out .next .nuxt .svelte-kit coverage .venv venv __pycache__ .cache target vendor` 与隐藏目录/符号链接；目录里 > 1 MiB 文件记入 `skipped_large`（显式单文件超限直接退出 2）；含 NUL 字节的文件记入 `skipped_binary` 后跳过；没有可读 UI 文件时退出 2。
- **遮罩**：HTML 注释、CSS 注释、`<pre><code>...<</code></pre>` 与 `<code>...<</code>` 内容在规则匹配前替换为空格（保留行号），避免把文档示例误判成页面本身。
- **输出**：findings 按 `(file, line, column, rule)` 排序，键 `(rule,file,line,column)` 去重；同一输入两次 JSON 逐字节一致。每条 finding 包含 `rule, severity, file, line, column, title, message, fix, cite, excerpt`。
- **退出码**：`0` 通过（非 strict 允许 warning）；`1` 有 error，或 strict 下有 warning；`2` 参数/目标/合同/规则 ID/栈名无效。
- **--accept**：逗号分隔的**精确**规则 ID；未知 ID 直接退出 2；被接受项移到 `accepted_findings`，不计入失败，但仍在报告里列明。不能使用前缀或通配符。
- **--strict**：把 warning 也判为失败。`--contract` 提供时，[allowed_colors] 与 [allowed_fonts] 启用两条漂移规则；`stack` 可从合同继承，也可由 CLI 覆盖（必须存在于 23 个栈中）。

## 1. 规则明细

### 可访问性（error）

**a11y-img-alt** — `<img>` 没有 `alt` 属性，且没有 `aria-hidden="true"` 或 `role="presentation"/"none"`。依据 `ux-guidelines.csv#38`。
命中示例：`<img src="x.png"> `；通过示例：`<img alt=""> `、`<img alt="A dog"> `、`<img aria-hidden="true"> `。JSX 动态 `alt={x}` 视为存在。

**a11y-control-label** — `<button>...` 没有可见文字（去掉标签、实体的空白）、没有带非空 alt 的子 img、没有子元素 aria-label/title，只有 emoji、无动态子节点 `{expr}`，也没有 `aria-label / aria-labelledby / title`。属性匹配支持 Vue 的 `:aria-label / v-bind:title` 写法；含 `{...spread}` 时跳过（转人工）。依据 `ux-guidelines.csv#40`。

**a11y-form-label** — `<input`（除 hidden/submit/button/reset/image）、`<textarea>`、`<select>` 不满足任一：有 aria-label/aria-labelledby/title；被 `<label>...` 包裹；`id` 被 `<label for=...>`（或 JSX `htmlFor`）引用。遇 `{...spread}` 跳过；文件里存在动态 `for={...}` 且控件 id 为动态时跳过。依据 `ux-guidelines.csv#43 / #54`。

**a11y-outline-removed** — 任一文件出现 `outline: none`、`outline: 0`、`0px`、`0rem`、`0em`、`0pt`，且整个扫描集合里找不到可见的 `:focus-visible` 规则（需含非 none/0/0.0em 的 outline，或非 none 且至少一个非零数值的 box-shadow；`box-shadow: none` / `0 0 0 0 red` / transparent / comma 或 slash 写法 alpha=0 如 `rgba(0,0,0,0)`、`rgba(0,0,0,0%)`、`rgb(0 0 0 / 0)`、`hsl(0 0% 0% / 0)` / `#00000000` / `#0000` 都不算）。HTML 注释、CSS 注释和 `<pre>/<code>` 中的示例不参与判定。依据 `ux-guidelines.csv#28`。

**a11y-zoom-disabled** — viewport meta 的 content 含 `user-scalable=no` 或 `maximum-scale` 数值 < 5。依据 `ux-guidelines.csv#112`。

### 可访问性（warn）

**a11y-html-lang** — `<html` 缺非空 `lang`（动态属性跳过）。依据 WCAG 3.1.1（外部标准，非快照条目）。
**a11y-iframe-title** — `<iframe` 缺非空 title（spread 跳过）。依据 WCAG 4.1.2。
**a11y-tabindex-positive** — `tabindex="1..9..."`（带左侧边界，`data-tabindex` 不报）。依据 `ux-guidelines.csv#41`。
**a11y-keyboard-click** — div/span 带 onclick/@click/v-on:click/on:click（支持 `.` 与 `|` 修饰符，如 `on:click|preventDefault` / `v-on:click.prevent`，大小写不敏感），但缺任一：有效交互 role（只接受 button / link / menuitem / tab / checkbox / radio / switch / option，空值、`banana`、`presentation` 不算）；非负整数 tabindex（`tabindex="-1"`、`foo`、`+1`、`0px` 不算，支持 JSX `tabIndex={0}`）；非空 keydown 处理（`onkeydown / @keydown / v-on:keydown / on:keydown`，支持 `.` 与 `|` 修饰符与大小写不敏感）。`onkeydown=""` 不算。原生 `<button>` 不受此规则约束。依据 `ux-guidelines.csv#41`。
**a11y-motion-preferences** — 扫描集合出现 `transition: all 0s` / `animation: spin 0s` 这类全零时长声明也算非运动并跳过；真正的 @keyframes 或非 none/非全零 animation/transition 且全项目没有 `prefers-reduced-motion` 媒体查询时，在首个位置报一次。依据 `ux-guidelines.csv#9 / #12`。

### AI 模板感（warn；启发式，非上游规则）

**slop-purple-gradient** — CSS 的 linear/radial/conic-gradient（支持一层嵌套括号，如 rgba(...)）使用 AI 紫/靛蓝色板（#667EEA #764BA2 #7C3AED #8B5CF6 #A855F7 #6366F1 #4F46E5 #C084FC #E879F9 #D946EF #EC4899），渐变里至少 2 个色值，或碰到典型 #667EEA/#764BA2；或同一 class 字符串同时出现 `from-(purple|violet|indigo|fuchsia|pink)` 与 `to-(purple|violet|indigo|fuchsia|pink|blue|cyan)`。依据：ui-reasoning 的反模式提到 “AI purple/pink gradients”；列表本身是启发式，不禁止有意的品牌紫。

**slop-gradient-text** — CSS `background-clip:text` / `-webkit-background-clip:text` 配渐变（同文件出现 gradient）；或 Tailwind class 同时含 `bg-clip-text + text-transparent + bg-gradient-`。启发式。

**slop-emoji-icon** — Emoji（Unicode U+1F300–1FAFF / U+2600–27BF）出现在：只有 emoji（和标点）的 button；class 含 `icon` 或 `badge` 的元素内容。普通正文/按钮文字里的 emoji 不报。启发式。

**slop-copy** — 命中模板文案词表：英文 elevate your / unlock the (full) power / seamless(ly) / revolutioni(s|z)e / game-changer / empower your / supercharge / cutting-edge / next-level / transform your / take your ... to the next level / world-class / state-of-the-art；中文：赋能、打造极致、极致体验、一站式解决方案、全新升级、颠覆传统、开启全新。每行一条，message 列出命中的模式。启发式，可能误报真实品牌口号，按需裁决或 --accept。

**slop-lorem-identity** — 命中 Lorem ipsum、John/Jane Doe、Acme Corp/Inc/Co/Corporation、your company (name)、your brand (name)、示例公司。到期阈值低，属“未编辑模板”信号。依据 `ux-guidelines.csv#87`。

### 合同漂移（需要 --contract）

**contract-color-drift** — 扫描 CSS 文件全文、HTML 的 `<style>` 块、`style=""` 内联属性，以及 Tailwind 任意色 `[#rrggbb]`；解析 3/6 位 hex 与数值 `rgb()/rgba()/hsl()/hsla()`（逗号/空格语法，alpha=0 忽略），统一转成 6 位大写 hex 后，不在合同 `allowed_colors` 中的色值汇总成每文件一条 warning。只扫描 CSS 区域的声明上下文（hex 前同一段需有 `:`，或位于 `[#rrggbb]` 任意值里），`<a href="#ff00aa"> ` 与 `#abc { / #abc:hover / #abc, .x {` 这类选择器不误报；`#000/#fff` 若在合同里（通常在）也合法。

**contract-font-drift** — 在上述 CSS 区域里读 `font-family` 声明的首字体（去引号），跳过 `var(...)`、通用族（serif/sans-serif/monospace/system-ui/...）、继承/初始值、含模板变量的值；不在合同 `allowed_fonts` 中报 warning，每文件汇总。只检查字面量字体名，不解析 Tailwind `font-*` 类或 CSS 变量最终值。

## 2. 明确不检查 / 留给人或浏览器

- 真实渲染后的颜色对比、字体可读性、深色模式、动态状态。
- 触摸目标实际尺寸（44×44 是合同里的 UX 指南，不是本静态审计的输出）、响应式溢出、布局层级、z-index。
- 读屏树、ARIA 角色/状态合法性全量校验、焦点陷阱、键盘顺序、动态公告。
- 图片内容、品牌版权、文案质量与事实准确性。
- CSS-in-JS / styled-components / Svelte 样式的完整解析、运行时 class、shadow DOM、跨文件设计 token 值追踪。
- 安全漏洞、性能、包体积、SEO、i18n/RTL 渲染。
- CSS 命名色、color-mix()、相对颜色语法、lab/lch/oklch 与运行时计算颜色不被 contract-color-drift 解析；变量定义处按 hex/rgb/hsl 检查，引用处 var(...) 跳过。

## 3. 示例与测试对应

- `examples/demo-slop` 同时命中 17 条规则中的全部 17 条（8 error + 18 warning，含同一规则多行）；`examples/demo-clean` 在 --strict 下 0 finding（含被 `<pre><code>` 遮罩的坏例子）。
- 每条规则在 `tests/test_audit.py` 至少有命中示例与通过示例；另覆盖 accept 精确匹配、strict、跳过目录/大文件/二进制、确定性、合同非法输入、CLI 退出码 0/1/2。
- `examples/demo-clean` 现在包含 `care-team.svg`（被 img 引用）与 `map.html`（被 iframe 引用），目录扫描 3 个可审计文件：`index.html`、`map.html`、`styles.css`；clean 用原生 button 而非 div[role=button]。
- JSON/Markdown 报告都带静态边界声明（`disclaimer` 字段 / 页脚）：静态启发式不等于浏览器/键盘/读屏验收。

