# Galaxy 事实快照与来源（2026-12-16）

所有数字都来自本机 2026-12-16 的实测或官方页面，星标与仓库状态会随时间变化，引用时写日期。

## 自动获取（无需 git）

首次使用时运行 `python scripts/fetch_repo.py --json`：从 `https://codeload.github.com/uiverse-io/galaxy/tar.gz/adbd2adde0a299a3956ea288fb444ec01891ca41` 下载 tarball（2026-12-17 实测 2,434,859 bytes，sha256 `1185545d18507404af8037fbac09eaf3b2f8071090d8a7eb8934a80627dab4da`；codeload 重新压缩时哈希可能变化，代码以内容校验为准），安全解包后校验 `LICENSE` 含 MIT、11 个分类目录与 3802 个 HTML。缓存目录 `~/.cache/uiverse-galaxy-ui/galaxy-adbd2adde0a2`（`--dest` 或 `GALAXY_CACHE` 可覆盖）；缓存命中不联网，`--offline` 无有效缓存退出 2，失败不破坏旧缓存。

## 官方仓库

| 字段 | 值 | 来源 |
|---|---|---|
| 仓库 | `uiverse-io/galaxy` | https://github.com/uiverse-io/galaxy |
| 描述 | The largest Open-Source UI Library! Community-made and free to use. Made with either CSS or Tailwind. | GitHub repo metadata |
| 默认分支 / 提交 | `main` / `adbd2adde0a299a3956ea288fb444ec01891ca41` | 2026-12-16 浅克隆核对；`scripts/fetch_repo.py` 固定此提交用 tarball 下载 |
| 创建 / 最后推送 | 2023-10-01 / 2024-09-02 | GitHub API `get_repo` |
| 星标 / Fork | 15,668 / 1,091（2026-12-16 时点） | GitHub API `get_repo` |
| 许可 | MIT，Copyright (c) 2023 Uiverse.io | 仓库根目录 `LICENSE` |
| 主页 | https://uiverse.io | repo metadata |
| Topics | community, css, tailwind, ui | repo metadata |
| 维护方式 | README：PR 会被忽略；在 uiverse.io 提交，审核通过后自动同步到仓库 | 仓库 README |

## 本地快照统计（3802 个 HTML，schema 2 索引）

由 `python scripts/galaxy.py index --repo source/galaxy --out galaxy-index.json` 生成，全部为确定性扫描（分类器排除组件自己在 `<style>` 中定义的类名；Tailwind focus/motion 信号只从真正的 Tailwind 类名读取；信号检测先剥注释与字符串）：

| 项 | 数量 |
|---|---|
| HTML 组件总数 | 3802 |
| 分类 | Buttons 1231、Cards 726、loaders 718、Toggle-switches 260、Inputs 226、Forms 180、Checkboxes 171、Patterns 103、Radio-buttons 102、Tooltips 62、Notifications 23 |
| 技术 | 纯 CSS 3317、纯 Tailwind 433、mixed 52 |
| 作者 | 927 个不同作者名，无 `unknown` / 无 `attribution-missing` |
| 含 hover / motion | 2083 / 3464 |
| 含 CSS `@keyframes` | 1358 个组件；`signals.keyframes` 还包含 Tailwind `animate-*` 类，合起来 1403 |
| focus 样式（CSS 或 Tailwind focus 变体） | 571 |
| `requires-tailwind-build` 警告（纯 Tailwind + mixed） | 485（433 + 52） |
| 有效 `prefers-reduced-motion` | 8；没有有效降级规则的 motion 组件共 3456（3454 个 `reduced-motion-missing` + 1 个空块 + 1 个只写 `no-preference`） |
| 空 `prefers-reduced-motion` 块 | 1：`loaders/VashonG_spicy-crab-68.html` |
| 只写 `no-preference` | 1：`Cards/aadium_fast-pig-0.html` |
| 含 JS 或内联事件 | 0 |
| 外部资源（真实 src/href/url(http)，已剥注释） | 30 个组件 |
| 有交互元素但缺可访问名称 | 593 个组件 |
| 缺 focus 样式（有交互元素） | 1895 个组件 |
| 有类型选择器 / 裸 `@keyframes` 的 CSS | 1687 / 1358 个组件（含递归发现的嵌套选择器） |
| 有 `#id` 选择器 / 带 `id` 属性 / `url(#id)` | 212 / 774 / 15 个组件 |
| `@font-face` | 0 |
| `<style>` 中混入整页 HTML / `<style>` 未闭合 | 工具信号 1 / 3；人工核对 4 个文件粘有整页 HTML（其中 3 个因未闭合先被 `style-unclosed` 拦下，不再重复报 `style-contains-markup`） |
| 源 CSS 括号不平衡 | 1 个：`loaders/isfan4ik_fuzzy-badger-100.html` |

验证脚本（作者执行，非评审推测；作者工作目录 `review/galaxy-validation-v8.txt` 有完整日志、13 条拒绝原因逐条可查，日志随交付项目保存、不随 skill 包安装）：

- `audit_component` 扫全部 3802 个文件：ERROR 5 个组件（3 个 `style-unclosed`，1 个 `style-contains-markup`，加 1 个 `css-braces-unbalanced`），其余可审计。
- 对 3317 个纯 CSS 组件逐个 `extract --prefix ui` 到临时目录：3304 个成功，且二次解析校验 `verify_scoped_css` 无失败项、输出 CSS 括号平衡、全部带 `ui-scope` 包裹层（纯 `:root{--vars}` 或无根规则用 `display:contents`，`body{background/display}` 等非自定义属性根规则用真实块级画布）；13 个被拒绝：5 个 ERROR 源文件（上面列的 5 个组件）+ 8 个使用 CSS 嵌套语法而触发失败关闭的组件（未知 at-rule 内部规则也会失败关闭，快照未触发）。期间修过并保留回归测试的问题：关键帧 `content` 字符串内含 `{`/`}`（`Buttons/Galahhad_ancient-emu-61.html`）、类型/根选择器未隔离、关键帧未改名、自定义属性/内联 `style="animation: spin"` 引用未改名、大写 `BODY{}` 失效、`@import` 顺序与吞首选择器、属性选择器值被误改、`body{background}` 在 `display:contents` 上不生效、未知 at-rule 内规则漏校验。

## 原视频说法核实

原片：`BV1UCyXzfE8v`《超大 UI 组件库，直接全部开源了！在 GitHub 上已经狂揽一万五千多 Star｜一天一个宝藏工具（第76期）》，UP 主 Ai北笙，41 秒，852×480，无字幕，逐字稿由 faster-whisper small 转写并人工校正（组件/加载/模态框/一键/悬停/GitHub）。

| 原片说法 | 核实 | 备注 |
|---|---|---|
| GitHub 1.5 万多 Star | 一致：15,668（2026-12-16） | 时点值 |
| 规模超前的开源 UI 库，从按钮卡片到加载动画、输入框、模态框分类归档 | 基本一致：3802 个组件、11 类；分类里没有单独 Modal，模态框类可能在 Cards/Forms/Patterns 标签中 | 用搜索按标签找，不要假设有 Modal 目录 |
| 每个组件自带悬停、点击、过渡动效 | 部分一致：3464 个含任意 motion（2083 个 hover、1403 个含关键帧/animate）；不是每个都有 | 搜索加 `--motion` 过滤 |
| 一键复制代码往项目里一贴秒级落地 | 部分一致：官网可复制 HTML/CSS/Tailwind；但类名/类型选择器/关键帧全局、Tailwind 需构建、部分引外部资源，直接贴有风险 | 本技能用审计 + 作用域提取 |
| 社区产出、MIT 协议随便商用、过审入库 | 一致：社区上传，uiverse.io 审核后自动同步；MIT 允许商用但要求保留版权与许可声明 | 见 `NOTICE.txt` 机制 |

## 不可从原片推出的结论

- 原片没有给出无障碍、性能、浏览器兼容或安全审计数据，不能把“好看”当“生产级”。
- 星标数不是质量证明；快照中仍有 593 个组件缺可访问名称、3456 个 motion 组件没有有效减弱动效规则、774 个组件带全局 `id`。
- 仓库最后推送是 2024-09-02，官网可能有更新组件；需要最新内容时去 uiverse.io，按同一套流程审计。
