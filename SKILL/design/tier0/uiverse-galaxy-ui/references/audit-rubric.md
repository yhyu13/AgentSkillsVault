# 审计规则与未覆盖范围

`scripts/galaxy.py audit` 是**静态启发式检查**，作用是把明显会坏的事拦在复制前，不替代浏览器、屏幕阅读器和人眼。

## 严重级别

| 级别 | 行为 | 例子 |
|---|---|---|
| ERROR | `audit` 非零退出（2），`extract` 拒绝执行（退出 2） | `css-braces-unbalanced`、`style-contains-markup`、`style-unclosed` |
| WARN | 默认退出码 0；`--strict` 返回 2；`extract` 写入 `warnings`，`--strict` 下未接受则退出 2 | 缺 a11y 名称、缺 focus、缺减弱动效、外部资源、JS、Tailwind 构建依赖、类型选择器、关键帧、`#id`、元素 `id`、`url(#id)`、`@font-face` |
| INFO | 只提示，不改变退出码 | mixed 技术栈需两层核对 |
| 提取附加 | 由 `extract` 生成的残留警告（校验失败会直接退出 2，不写出产物） | `tailwind-classes-renamed`、`js-not-rewritten`、`css-unscoped` |

## 每条 WARN 的含义与处置

| 信号 | 触发条件 | 处置 |
|---|---|---|
| `js-present(...)` | 存在 `<script>`、`on*` 内联事件或 `javascript:` URL | 默认拒绝提取；人工审来源后 `--allow-js`，并在宿主中重写成框架代码；若同时 `--prefix`，还会多出 `js-not-rewritten` 警告（脚本里旧类名不会改） |
| `external-assets=N` | `src`/`poster`/`link href`/CSS `url(http...)` 指向外部（注释里的网址不算） | 下载到本地、核对来源许可；或向用户声明网络依赖 |
| `a11y-name-missing=tags` | 交互元素（button/a/input/select/textarea/summary）既无文本也无 aria-label/labelledby/title，且不在 label 内 | 补可见文本、`aria-label` 或 `<label for>` |
| `img-without-alt=N` | `<img>` 没有 `alt` 属性 | 装饰图 `alt=""`，内容图写描述 |
| `focus-style-missing` | 有交互元素，但 CSS 中没有 `:focus` / `:focus-visible` / `:focus-within`，Tailwind 类也没有 `focus:` 变体 | 加可见焦点轮廓；浏览器默认焦点不等于设计验证过 |
| `reduced-motion-missing` | 有 hover/animation/transition/动画类，但没有有效 `prefers-reduced-motion: reduce` 规则或 `motion-reduce:` 变体 | 补非空降级规则，停用动画与过渡 |
| `reduced-motion-empty` | 只有空白或注释的 `@media (prefers-reduced-motion...) { }`，且没有其他有效块 | 写真实规则；空块不算通过 |
| `reduced-motion-no-preference` | 只写了 `prefers-reduced-motion: no-preference` 块 | 那是“未要求减弱时启用”，不是降级；补 `reduce` 规则 |
| `requires-tailwind-build` | 类名含 Tailwind 工具类（纯 Tailwind 与 mixed 都发） | 接入宿主 Tailwind 构建；不要加前缀；`--tech css --force-tech` 不会消除这条警告（仍需 `--accept-warn` 登记），若加 `--prefix` 还会新增 `tailwind-classes-renamed` |
| `type-selectors-present=N` | CSS 规则选择器含类型选择器（如 `figure`、`button:hover`、`BODY`）或 `:root` | `extract --prefix` 会把它们收进 `<prefix>-scope` 作用域；不带前缀提取时属于未隔离风险 |
| `keyframes-global=N` | CSS 含 `@keyframes` | `extract --prefix` 会同步改关键帧名与 CSS/内联 style 的 `animation` 引用；不带前缀提取时属于全局冲突风险 |
| `id-selectors-present=N` | CSS 规则选择器含 `#id` | 本工具不改 ID；人工改成类或补作用域，或 `--accept-warn` 登记 |
| `element-ids-present=N` | HTML 元素带 `id` 属性 | 多组件同页会碰撞；人工加唯一前缀并同步引用，或登记；会让 `scoping_complete=false` |
| `url-id-refs-present=N` | CSS 有 `url(#...)`（如 SVG 渐变/滤镜引用） | 同 ID 风险；人工改唯一名或登记 |
| `font-face-global=N` | CSS 含 `@font-face` | 字族名全局注册；改唯一字族名或登记 |
| `attribution-missing` | 找不到 `From Uiverse.io by ...` 来源行 | 无法确认作者与来源，默认不要用 |
| `html-parse-error` | 内置 HTML 解析器抛异常 | 人工查看破损标签，必要时换组件；`extract` 直接拒绝（退出 2） |
| `css-braces-unbalanced`（ERROR） | `<style>` 中 `{` 与 `}` 数量不相等（忽略字符串与注释） | 换组件或人工修好后再审计 |
| `style-contains-markup`（ERROR） | `<style>` 内容里出现 `<!doctype`、`<html`、`<style` 或闭合标签 | 源文件把整页 HTML 粘进了样式块（快照工具信号 1 例；人工核对 4 个文件粘有整页 HTML，另 3 个先被 `style-unclosed` 拦下）；换组件或人工重写 |
| `style-unclosed`（ERROR） | `<style` 出现次数多于 `</style>` | 未闭合样式会吞掉宿主后续 HTML；拒绝提取（快照 3 例） |

## 作用域与提取规则

- `--prefix` 必须匹配 `^[a-z][a-z0-9-]*$`。
- 纯 CSS 组件：类名改为 `<prefix>-<class>`；所有规则选择器包进 `<prefix>-scope`（`html`/`body`/`:root` 大小写不敏感地映射到该容器，重复根 token 折叠）；`@keyframes` 名与 CSS/内联 `style` 的 `animation`/`animation-name` 值同步改名；HTML 外层包 `<div class="<prefix>-scope">`。
- 包裹层布局：若原组件没有根规则，或根规则只有自定义属性（`:root{--vars}`），`component.css` 写 `.<prefix>-scope{display: contents;}` 保持布局透明；若根规则含非自定义属性声明（`body{background;min-height;display}` 等），则不写 `display: contents`，包裹层是真实块级画布，`manifest.scope_wrapper_mode` 记录 `contents` 或 `block`。`@import`/`@charset`/`@namespace` 保持在基规则之前。
- 提取后二次校验：`verify_scoped_css` 重新解析产物（递归进分组 at-rule，`@starting-style` 会被作用域化，未知 at-rule 内的未作用域规则也会被发现），要求每条规则选择器都以 `.<prefix>-scope` 开头、每个关键帧名都带前缀、动画/CSS 自定义属性/内联 style 动画上下文里不再残留旧关键帧名；失败直接 `CliError` 退出 2，不写出产物。CSS 属性选择器 `[...]` 与引号内内容不参与类名/根 token 改写。
- Tailwind/mixed 组件：拒绝 `--prefix`。`--tech` 覆盖必须加 `--force-tech`；覆盖后若仍改写了 Tailwind 工具类，会追加 `tailwind-classes-renamed` 警告并令 `scoping_complete=false`。
- `--strict`：任何残留警告未在 `--accept-warn` 中逐字列出就退出 2；`--accept-warn` 只认当前组件实际出现的警告 code（已解决的历史 code 可写但忽略；未知/过宽 token 直接拒绝），`accepted_warnings` 与 `unaccepted_warnings` 写入 `extract.json`。已解决且校验通过的类型/关键帧警告进入 `resolved_warnings`。
- 输出目录安全：先校验并写临时目录，全部通过后再替换 `--out`；只清理或覆盖带本工具标记的 `component.*`/`preview.html`/`NOTICE.txt`/`extract.json`；目录若属于另一个组件或含用户自己的 `NOTICE.txt` 等非工具文件，拒绝写入，且拒绝时保留原有产物不动。
- 越出仓库的路径、非 `.html` 文件、含 JS 未加 `--allow-js`、括号不平、`<style>` 含整页标记或未闭合都退出 2。

## 明确不检查

- **颜色对比度**：不计算 WCAG 对比度；浅灰字、透明叠层、渐变背景必须用真实页面或对比度工具查。
- **真实键盘与读屏**：不模拟 Tab 顺序、焦点陷阱、ARIA 展开状态与读屏朗读；也不判断 `:focus{outline:none}` 是否移除了唯一焦点提示。
- **响应式与溢出**：不跑浏览器；固定像素宽度、绝对定位在窄屏是否溢出需人工看。
- **动画性能与眩晕**：只查是否存在降级声明，不测帧率、闪烁频率与视差强度。
- **Tailwind 真实编译结果**：Tailwind 的 focus/motion 信号由类名启发式（`focus:`、`hover:`、`animate-*`、`motion-reduce:`）推断，宿主是否配置了对应版本/主题/内容路径必须实跑构建确认；未在 `<style>` 中定义的类名可能被误判为 Tailwind。
- **许可兼容性**：只确认仓库根 MIT 与来源注释；组件内引用的第三方图片、字体、CodePen 来源不等于 MIT，需单独核对。
- **安全消毒**：不是 HTML sanitizer；含脚本组件即使 `--allow-js` 也需人工审查。
- **CSS 语义完整性**：括号平衡不代表选择器有效或声明顺序正确；本工具不处理 CSS 嵌套语法，遇到内层选择器会在二次校验时失败关闭（退出 2，不写产物）；只按 Galaxy 常见的扁平规则 + 分组 at-rule 处理，嵌套在 `@supports` 里的 `prefers-reduced-motion` 也可能漏检；宿主状态选择器如 `body.dark .x` 映射到 `.scope.dark .x`，需要宿主给包裹层加对应状态类；`html{font-size:...}` 作用域化后不会重定基组件内 `rem` 语义，`@property`/`@counter-style` 注册名也不审计；`@media not (...)` 会被视为非降级（记 `reduced-motion-no-preference`）。

## 自测证据

`python scripts/selfcheck.py` 运行 62 项测试与 CLI 冒烟（含 fetch_repo 离线缺失/有效缓存正反例）：索引确定性、schema 校验与损坏索引拒绝、原始字节哈希、分类器排除自有类名、Tailwind focus/motion 信号、搜索过滤、审计各类信号、空/注释/no-preference 减弱动效、括号不平衡、整页标记与未闭合 `<style>` ERROR、类名/类型选择器/大写根/`:root`/关键帧/内联动画/字符串大括号/`@import` 作用域、body 画布背景与 `display:contents` 基规则切换、作用域二次校验正反例、`@import` 顺序、`:root` 变量/`body` 画布模式、`@starting-style` 与未知 at-rule 关闭、关键帧自定义属性、属性选择器保护、未加引号 class、`scope` 类名防碰撞、严格提取与精确 `--accept-warn`（未知码拒绝）、Tailwind 拒绝前缀与 `--force-tech` 标记、JS 闸门与 `js-not-rewritten`、元素 `id` 与 `#id` 选择器警告、路径穿越（相对与绝对）、输出目录归属/外来 NOTICE 保护、拒绝保留原产物/成功清旧产物、嵌套 CSS 失败关闭、`requires-tailwind-build` 对 mixed 生效、override 保留未解决警告、非动画自定义属性/字符串不被改写、传递式 `var()` 关键帧链（含内联自定义属性）、`@media not` 不误算降级、`@charset` 顺序与重复提取、失败恢复与备份保留、--out 位于仓库内拒绝、未加前缀且有 CSS 即 `css-unscoped`、退出码 2。样本仓库是 `examples/galaxy-sample/` 的 3 个真实组件。
