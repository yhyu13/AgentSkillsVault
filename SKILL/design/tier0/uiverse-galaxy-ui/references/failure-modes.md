# 失败模式与实测坏例

以下数字来自 2026-12-16 对 `uiverse-io/galaxy` 快照（提交 `adbd2ad`）3802 个 HTML 的扫描，不是估计。复现方式：`index` 生成索引后统计，或直接对文件跑 `audit`。

## 1. 类名全局冲突

- 现象：`.card`、`.btn`、`.loader` 这类短类名直接进入宿主，覆盖别的组件。
- 实测：纯 CSS 3317 个、mixed 52 个，大多数依赖自身 `<style>` 里的短类名。
- 处理：纯 CSS 用 `extract --prefix <name>`，HTML 与 CSS 同步改名，并保留 `<prefix>-scope` 包裹层。不要只手改一边。

## 2. 类型选择器、根选择器与裸关键帧

- 实测：1687 个组件含类型选择器（`figure`、`button:hover`、`BODY`、`:root` 等，含嵌套规则里发现的），1358 个组件含 CSS `@keyframes`（`signals.keyframes` 含 Tailwind `animate-*` 时是 1403）；774 个带元素 `id`，212 个含 `#id` 选择器，15 个含 `url(#id)`。
- 现象：只给 `.class` 加前缀不够——`figure { ... }` 会命中宿主所有 `figure`，裸 `@keyframes spin` 与宿主同名动画冲突；样本 `loaders/VashonG_spicy-crab-68.html` 就完全没有类名。
- 处理：`extract --prefix` 把所有规则选择器包进 `<prefix>-scope`（大小写不敏感处理 `html`/`body`/`:root`，属性选择器里的值受保护），把 `@keyframes`（含 webkit/moz/o/ms 前缀）名字与 CSS、被动画引用的自定义属性、内联 `style` 的 `animation` 引用改成 `<prefix>-<name>`，并给 HTML 加包裹层；之后二次解析产物校验，发现任何未作用域选择器、嵌套 CSS 内部选择器、未改名关键帧或动画上下文里的旧关键帧名都直接退出 2。`@starting-style` 会递归作用域化；未知 at-rule 里的规则与 CSS 嵌套语法按失败关闭（快照有 8 个嵌套组件被拒）。`id`/`#id`/`url(#id)`/`@font-face` 不改写，作为残留警告要求人工处理或 `--accept-warn` 登记。

## 3. 背景/布局写在 body 上

- 现象：组件写 `body{display:flex;background:#1a1a2e;min-height:100vh}`，早期版本把它改成 `.ui-scope{...}` 但包裹层带 `display:contents`，内联样式压过类规则，背景和高度全部失效。
- 处理：检测根规则里除自定义属性外是否有真实声明（`display`/`background`/`min-height` 等）；有则关闭 `display:contents`，让包裹层成为真实块级画布（`scope_wrapper_mode=block`）；只有纯 `:root{--vars}` 或无根规则时才用 `.ui-scope{display:contents}`（`contents`）。`@import`/`@charset` 始终排在基规则之前。两种路径与 `@import` 顺序都有回归测试。

## 4. Tailwind 不是自包含 CSS

- 实测：纯 Tailwind 433 个，mixed 52 个；分类器会排除组件自己在 `<style>` 中定义的类名，Tailwind focus/motion 信号也只从真正的 Tailwind 类名读取，但整体仍是启发式。`requires-tailwind-build` 现在对 tailwind 与 mixed 都发出（485 个组件），`extract` 会把 mixed 的提示也写进 manifest `info`。
- 现象：复制到没有 Tailwind 构建的项目 → 没有样式；用 `--prefix` 改名 → 工具类全部失效；用 `--tech css` 硬覆盖会把 `flex` 等工具类也改名，静默毁掉组件。
- 处理：保留类名，接入宿主 Tailwind，确保 content 路径覆盖；预览只在临时查看时用 `--with-tailwind-cdn`。`--tech` 覆盖必须同时 `--force-tech`，且一旦改写了 Tailwind 工具类会留下 `tailwind-classes-renamed` 警告并令 `scoping_complete=false`。

## 5. 减弱动效形同虚设

- 实测：3464 个组件含 motion，其中 3456 个没有有效 `prefers-reduced-motion`（3454 个缺规则 + 1 个空块 + 1 个只写 `no-preference`）；有效降级共 8 个（CSS `@media` 块或 Tailwind `motion-reduce:` 变体）。空块例子：`loaders/VashonG_spicy-crab-68.html` 的 `@media (prefers-reduced-motion) { }`；反向条件例子：`Cards/aadium_fast-pig-0.html` 只写 `no-preference`。
- 现象：只搜关键字会误判为已支持；空块不产生任何降级，`no-preference` 是反向条件。
- 处理：审计只认非空、非注释的 `reduce` 块（`reduced-motion-empty` / `reduced-motion-no-preference` 单独警告）；按 `references/integration-recipes.md` 写真实停用规则，覆盖伪元素与动画。

## 6. 无障碍缺口

- 实测：593 个组件有交互元素但缺少可访问名称；1895 个有交互元素但没有 focus 样式（含 Tailwind focus 变体检测后）；2 个 `<img>` 没有 `alt`。
- 现象：只有图标没有文字的按钮、只有 placeholder 的输入框在无 CSS 或读屏下不可理解。
- 处理：补可见文本 / `aria-label` / `<label for>`；补 `:focus-visible`；装饰性 SVG 加 `aria-hidden="true"`，图标按钮必须有名称。

## 7. 外部依赖

- 实测：30 个组件引用真实外部资源（`src`/`href`/CSS `url(http...)`，已剥离注释里的网址）；另有指向 CodePen/Behance 的 Source/Website 注释。
- 现象：离线预览裂图、字体加载失败、第三方素材许可与 MIT 不一致。
- 处理：看 `external-assets` 与 `source` 字段；下载到本地并单独核对许可；无法本地化时在交付说明写明。

## 8. 源文件本身损坏

- 实测 1：`loaders/isfan4ik_fuzzy-badger-100.html` 的 `<style>` 括号不平衡，`audit` 报 `css-braces-unbalanced`，`extract` 拒绝。
- 实测 2：4 个组件的 `<style>` 里粘进了整页 HTML（`Buttons/ArturCodeCraft_bad-mayfly-19.html`、`...big-chipmunk-22.html`、`...calm-dingo-44.html`、`loaders/hoi-du_dull-stingray-6.html`），其中前 3 个 `<style>` 未闭合，`audit` 报 `style-unclosed` ERROR；第 4 个报 `style-contains-markup` ERROR，`extract` 拒绝。
- 处理：换组件或人工修复；不要绕过 ERROR。

## 9. 关键帧字符串里的大括号

- 实测：`Buttons/Galahhad_ancient-emu-61.html` 的 `@keyframes` 用 `content: "{"`、`"}"` 做 glitch。早期版本用裸字符计数，提取后括号失衡；已修复为跳过引号与注释内字符，并纳入测试 `test_scope_css_handles_braces_inside_strings`，全量 3304 个可提取纯 CSS 组件复验通过（另有 8 个嵌套 CSS 组件按失败关闭拒绝）。

## 10. 注释格式与元数据

- 实测：来源注释有的在文件头 `<!-- From Uiverse.io by ... -->`（433 个），有的在 `<style>` 内 `/* ... */`（3369 个）；少数还夹着 `Website:`、`Source:`、`Name:`，或没有 `Tags:`（28 个）。
- 处理：`parse_source_meta` 按整行查找 `From Uiverse.io by`，从 `Tags:` 到行尾/注释尾截取；当前快照 3802 个都能解析出作者。

## 11. 许可与署名

- 实测：根目录 MIT 覆盖仓库组件；README 希望但不是强制署名作者与 Uiverse.io。
- 风险：只复制 `<style>` 与标签、删掉来源注释后，MIT 要求的版权与许可声明可能丢失。
- 处理：`extract` 生成 `component.html`/`component.css` 头注释与 `NOTICE.txt`（含 MIT 全文、作者、原文件路径）；分发时一并保留。

## 12. 自动下载与缓存

- 现象：离线运行 `fetch_repo.py --offline` 退出 2，提示 `--offline but no valid cache`。原因：缓存不存在、marker 不匹配固定提交、缺分类目录或 HTML 计数不是 3802。处理：联网运行一次 `python scripts/fetch_repo.py --json`；不要手工放一个不完整的目录冒充缓存。
- 下载内容校验失败（HTML 计数不符或缺少分类目录）：退出 2，不写缓存；检查网络/代理或 GitHub 上游是否变动，必要时更新脚本固定提交与事实表并重跑 `selfcheck.py`。
- 缓存替换：下载先落在同父目录临时目录，校验通过后把旧缓存改名为 `.old-*`、换入新目录、再删旧目录；换入失败会尝试恢复旧缓存。失败退出 2 时旧缓存仍可用。
- 网络不可用但本机已有可信 galaxy 克隆：直接把该目录传给 `galaxy.py --repo <path>`；不要跳过第 0 步的校验去猜路径。

## 13. 静态审计的盲区

- Tailwind 工具类只按类名模式推断（`focus:`、`hover:`、`animate-*`、`motion-reduce:`），不代表宿主实际编译出这些规则。
- CSS 嵌套、`@supports` 内嵌的 `@media (prefers-reduced-motion)`、`outline:none` 是否移除焦点环、`#id`/`@font-face` 不自动改写；ID 与 @font-face 会以警告出现。
- 对比度、真实键盘、读屏、响应式、动画帧率不在检查内，见 `references/audit-rubric.md` 的“明确不检查”。
