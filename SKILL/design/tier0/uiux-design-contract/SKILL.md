---
name: uiux-design-contract
description: 把产品 brief 落成可追溯、可验收的 UI 设计合同，并对 HTML/CSS/React/Vue/Svelte/Astro 页面做静态验收：基于 UI UX Pro Max 快照（80 种可搜索风格、194 个行业 profile 与配色、74 组字体、141 条 UX 规则、25 种图表、20 个动效预设、23 个技术栈 1346 条指南）生成风格/配色/字体/图表/动效选择，检查 AI 模板感、可访问性缺口与配色/字体漂移。Use when 用户提到 UI UX Pro Max / UI/UX Pro Max 同款设计系统生成、配色字体风格选型、设计 tokens、页面“一眼假 AI 感”整改、HTML/CSS/Tailwind/React/Vue 界面静态验收，或要把产品 brief 变成可执行设计规范时使用。不用于生成图片/视频、纯后端、替代真实浏览器/读屏/键盘/响应式人工验收，也不替代完整上游 UI UX Pro Max skill。
version: "2026.12.16"
license: MIT
metadata:
  category: design
  outputs: design-contract, static-audit, markdown, json
  verified_on: windows / python 3.13 / upstream 2.15.0 @ 4c3e245
---

# UI UX Design Contract — 从设计智能到可验收合同

原视频 `BV1gj1WzUEfA` 把 UI UX Pro Max 说成“给 AI 编码助手的设计技能”：一键生成风格/配色/字体/布局/动效，内置 80+ 风格与 192 条行业推理规则，按技术栈给指导，让页面“不再是一眼假的 AI 风格”。本技能把这句话拆成可验证的两步：

1. **plan**：从 brief 生成有出处的设计合同（产品 profile、风格、对比度门禁后的配色、字体、可选的图表/动效、UX 护栏、技术栈指南、反模式）。
2. **audit**：对真实 HTML/CSS/JSX/TSX/Vue/Svelte/Astro 文件做只读静态审计，查可访问性硬缺口、通用 AI 模板感、以及配色/字体是否偏离合同；输出 Markdown/JSON、可精确接受规则、可 strict 失败。

它不重新实现上游的 CLI；它把上游 MIT 数据压成可校验快照，补上“生成之后怎么验收”这一半。首次使用时，`scripts/fetch_upstream.py` 会把固定提交的完整上游仓库（7 个 skill、36 个 CSV、上游脚本）自动下载到本机缓存供查阅，其余大表与脚本不塞进 skill 包。

## 先看事实与边界

| 项 | 核实值（2026-12-16） |
|---|---|
| 原视频 | `BV1gj1WzUEfA`，宝藏青临，38 秒；画面与口播都在介绍 UI UX Pro Max 的设计系统生成器、风格库、行业规则与“告别一眼假 AI 风格” |
| 上游仓库 | `nextlevelbuilder/ui-ux-pro-max-skill`，默认分支 `main`，提交 `4c3e245ba35b05be63768977a7e185acb95d77d4`（2026-12-16），`skill.json` 版本 2.15.0，MIT |
| 星标 | GitHub API 2026-12-16 为 **164,400**（视频标题写 154.4k，二者都是时点值，不要写死成永久事实） |
| 仓库结构 | 794 个文件、7 个 skill；本技能只取 `.claude/skills/ui-ux-pro-max` 的 CSV 数据并归一化，其余 6 个（`banner-design / brand / design / design-system / slides / ui-styling`）未收，上游 Python 脚本也未收 |
| 数据规模 | styles 89（active 51 + supplemental 29 + deprecated 9；前两类合计 80 条可搜索风格）、products 194、palettes 194、ui-reasoning 194、typography 74、charts 25、motion 20、ux-guidelines 141、app-interface 32、landing 34、stacks 23 / stack guidelines 1346 |
| 未收的大表 | google-fonts 1934、curated icons 105、Phosphor 1512、字体许可 JSON 等；避免把 3.9 MB 整包复制进 vault |
| 自动下载 | `scripts/fetch_upstream.py` 按固定提交下载完整上游 tarball 到 `~/.cache/uiux-design-contract/ui-ux-pro-max-skill-4c3e245ba35b`（2026-12-17 实测 8,699,963 bytes / 36 CSV / 7 skills）；校验 `skill.json` 版本 2.15.0、`ui-ux-pro-max/SKILL.md` 与 CSV 计数，缓存命中不联网 |
| 快照完整性 | `data/catalog.json` 1,390,820 bytes；`data/manifest.json` 记录 sha256 `73067d76e546278b...`、上游 36 个 CSV 的 LF 归一化 sha256（CRLF→LF）与逐项计数；`scripts/catalog.py verify` 校验形状、别名与对比度门禁，任一失败退出 2 |
| 对比度门禁 | 194 个配色 × 7 组前景/背景 = 1358 对，最低 4.60:1、最高 20.17:1、均值 8.97:1，全部 ≥ WCAG AA 4.5:1 |
| 自测 | `python scripts/selfcheck.py` 返回 0：**141** 项 unittest + catalog 校验 + contract/audit 冒烟 + deterministic 检查 |

**与视频口径的差异**：视频说“192 条行业推理规则”，快照里是 **194** 个产品 profile/palette/reasoning；“80 种风格”对应 89 条记录里的 80 条可搜索风格（51 active + 29 supplemental），另有 9 条 deprecated。“覆盖九大类”在数据里不是一个字段，快照保留 194 个 product type，不把视频的概数伪装成精确数据。

## 什么时候用，什么时候不用

| 场景 | 用本技能 | 说明 |
|---|---|---|
| 用户要把产品 brief 变成 UI 设计方向/配色/字体/着陆页结构 | 是 | `contract.py plan` 产出可追溯合同，带 catalog 行号引用 |
| 用户贴了 UI UX Pro Max、设计系统生成器、80 风格/配色字体选型 | 是 | 用本技能的快照检索与合同；需要上游完整仓库（7 个 skill、原始 CSV、上游脚本）时按下方自动下载到缓存查阅 |
| 需要上游完整仓库供查阅（其余 6 个 skill、google-fonts/icons 大表、上游脚本） | 是 | `python scripts/fetch_upstream.py --json` 自动下载固定提交并返回 `repo_dir`；不写入技能包，也不自动执行上游脚本 |
| 已有 HTML/CSS/React/Vue/Svelte/Astro 页面，要查无障碍缺口、AI 模板感、视觉 token 漂移 | 是 | `audit.py` 静态只读扫描，17 条规则，定位到 file:line |
| 需要检测“配色是否偏离合同/字体是否换了” | 是 | 传 `--contract` 启用 `contract-color-drift` / `contract-font-drift` |
| 要求保证真实渲染对比度、响应式溢出、读屏、焦点顺序、触摸热区 | 不单独用 | 静态审计不渲染页面；必须浏览器 + 键盘 + 读屏人工复核 |
| 从零生成图片、插画、视频、PPT，或纯后端/API 工作 | 不用 | 不生成视觉资产 |
| 需要完整 23 个技术栈的构建集成或双语全量文档 | 部分适用 | 只输出 top 5 栈指南与合同；完整表在快照中可查，构建仍需人工 |

## 快速开始

在包含本 `SKILL.md` 的目录运行（若已在项目根，用脚本的绝对路径）：

```bash
# 首次使用自动下载固定提交的完整上游仓库到本机缓存（幂等；无需 git）
python scripts/fetch_upstream.py --json
# 内核校验与合同/审计仍只读随包 data/catalog.json
python scripts/catalog.py verify
python scripts/contract.py plan "healthcare booking for seniors, calm and trustworthy" \
  --product "Healthcare App" --stack react --data "trend over time" --motion 3 \
  --project "CareLoop" --out contract.json --md contract.md
python scripts/audit.py ../my-app --contract contract.json --strict
python scripts/audit.py ../my-app --contract contract.json --json --accept slop-purple-gradient
python scripts/selfcheck.py
```

只看 stdout 时：`python scripts/contract.py plan "calm clinic" --product "Healthcare App" --format json`；审计默认输出 Markdown，加 `--json` 输出机器可读报告。两个脚本只依赖 Python 3.9+ 标准库。

`fetch_upstream.py` 只把上游完整仓库放进缓存（默认 `~/.cache/uiux-design-contract/ui-ux-pro-max-skill-4c3e245ba35b`，`--dest` 或环境变量 `UIUX_UPSTREAM_CACHE` 可覆盖），安全解包 tarball 并校验 `skill.json` 版本 2.15.0、`.claude/skills/ui-ux-pro-max/SKILL.md` 存在、CSV ≥ 33；任一不符退出 2 且不破坏旧缓存。`--offline` 只用已有缓存，缺失退出 2。自动下载不替代随包 `data/catalog.json`：合同与审计的唯一快照仍是内置文件。网络不可用且无缓存时，继续用内置 catalog 完成 plan/audit，并在交付中注明未取到完整上游仓库。

## 工作流

### 第 0 步：识别技术栈，绝不默认假设

需要核对上游原始表、其余 6 个 skill 或上游脚本时，先运行 `python scripts/fetch_upstream.py --json`（缓存命中直接返回）；本技能自身的合同与审计始终只读随包 `data/catalog.json`。

读项目的 `package.json`（react / next / vue / nuxt / svelte / astro / @angular）、`pubspec.yaml`（flutter）、`*.xcodeproj / Package.swift`（swiftui）、`composer.json`（laravel）等，确定栈后传 `--stack`；确定不了就省略，`contract.json` 会记录 `stack: null`，不要猜一个写进合同。支持的 23 个 key：`angular, astro, avalonia, flutter, html-tailwind, javafx, jetpack-compose, laravel, nextjs, nuxt-ui, nuxtjs, pyside6-qss, react, react-native, shadcn, svelte, swiftui, threejs, uno, uwp, vue, winui, wpf`。

### 第 1 步：把 brief 落到产品 profile

`contract.py plan "<brief>"` 用确定性打分找产品 profile：完整产品名命中（+100）、中文/常用别名（+70）、名称实词（+10/词）、行业关键词（+5/词，忽略 app/tool/platform 等通用词）。**失败关闭**：无匹配或前两名分差 < 5 时不猜，退出码 2；歧义时打印前 3 候选，无匹配时提示显式指定。确认目标后用 `--product "<Product Type>"`（大小写不敏感，或产品目录编号）。中文别名覆盖医疗、远程医疗、电商、SaaS、设计系统、数据看板、预约等常见入口；具体见 `references/design-method.md`。

### 第 2 步：生成设计合同

`contract.py plan` 用同一快照产出：

- **风格**：解析产品 `primary_style` 链（如 Healthcare App → `Neumorphism + Accessible & Ethical`），`style` 是首项，`style_chain` 保留整条链；另有 `secondary_styles`（带 status）。每条都带 `styles.csv#No`。链上任一项非 active 写 `style-not-active:<id>`，次要风格非 active 写 `secondary-style-not-active:<id>`；若风格 `do_not_use_for` 与产品注意事项冲突（如都出现 accessibility）写 `style-boundary-conflict:<term>`，不静默掩盖。
- **配色**：194 个产品各有自己的 16 色 token；生成前跑 7 组对比度（正文/背景、卡片、弱化、主/次/强调/危险），任一组 < 4.5:1 直接失败关闭，不输出合同。每个对比项输出 surface / text 语义角色（`fg` = text，`bg` = surface）。
- **字体**：按 brief + 产品 + 风格 + reasoning 的 typography mood 打分选 74 组字体之一；全部 0 分时退回 `Modern Professional` 并在 `warnings` 写 `typography-fallback`，不伪装成高分命中。可 `--typography "Classic Elegant"` 显式指定。
- **图表（可选）**：传 `--data "trend over time"` 按数据描述检索 25 种图表；歧义或无匹配时退出 2（歧义打印候选，无匹配提示显式指定）；也可 `--chart-type "Line Chart"`。
- **动效（可选）**：`--motion 1..10` 映射到 Subtle（1–4）/ Standard（5–7）/ Complex（8–10）并选一条 motion 预设。
- **着陆/流程结构（可选）**：产品的 `landing_pattern` 映射到 34 条 landing 记录；纯仪表盘类产品标 `N/A` 时 `pattern: null`。
- **护栏**：top 5 条 `ux-guidelines` + 若指定栈 top 5 条 `stacks/<stack>.csv` 指南（未命中写 `stack-guidance-no-match` 警告）+ reasoning 里的反模式 + 风格 `do_not_use_for`。
- **引用**：每个选择写 `ref`（如 `products.csv#8`、`ux-guidelines.csv#38`、`stacks/react.csv#12`）与快照 sha256，不靠模型记忆编造。
- **安全写盘**：`--out / --md` 先预检全部目标路径（存在性、目录、父路径），无 `--force` 时整组拒绝、原文件不动；随后写入同目录临时文件并逐个替换，第二个失败会回滚第一个；`--out` 与 `--md` 不能同路径。

```bash
python scripts/contract.py plan "远程医疗 视频问诊" --stack nextjs --out contract.json --md contract.md
python scripts/contract.py plan "healthcare booking" --product "Healthcare App" --force --out contract.json
```

### 第 3 步：按合同实现，而不是按“感觉”实现

把 `palette` 的 16 个 token 落成 CSS 变量或主题配置；用 `typography.heading / body` 与 `css_import`；遵循 `pattern.sections / cta_placement`、`anti_patterns` 与 `ux_guidelines`。合同只约束“选什么、为什么、出处在哪”，具体组件排版仍由实现者决定。不要直接修改 `data/catalog.json` 当自定义主题库；定制需求放项目 token 层。

### 第 4 步：静态验收

```bash
python scripts/audit.py ../my-app --contract contract.json --strict
python scripts/audit.py ../my-app --contract contract.json --json --accept slop-purple-gradient
```

- **只读**：不修改目标文件；默认扫描 `.html .htm .css .jsx .tsx .vue .svelte .astro`，跳过 `node_modules/.git/dist/build/out/.next/.nuxt/coverage/.venv/...`、隐藏目录、符号链接、> 1 MiB 文件（目录扫描记入 `skipped_large`；显式单文件超限直接退出 2）；含 NUL 的二进制文件记入 `skipped_binary` 后跳过。
- **退出码**：`0` 通过（非 strict 下允许 warning）；`1` 失败（有 error，或 `--strict` 下有 warning）；`2` 输入/合同/参数错误（目标不存在、无支持文件、合同损坏、未知规则/栈等）。
- **接受规则**：`--accept` 只接受精确规则 ID（如 `slop-purple-gradient`），未知或过宽（如 `a11y`）直接退出 2；被接受项进入 `accepted_findings`，不再计入错误/警告，报告仍列明。
- **结果排序**：按 `file, line, column, rule` 排序并去重；同一输入两次输出逐字节一致（selfcheck 验证）。

### 第 5 步：必须做的人工复核

静态规则只能证明“代码里有/没有某个模式”，不能证明页面好看或无障碍达标。发布前至少：在真实浏览器 320px 与桌面宽度检查溢出、色彩对比与层级；只用键盘走完所有交互并确认焦点可见；用读屏抽查图片/图标按钮/表单；确认减弱动效生效；对配色漂移和文案警告逐条裁决。报告里的通过不等于验收签发。

### 第 6 步：迭代与重跑

改 brief 或换产品时重新 `plan`（需要覆盖旧文件才加 `--force`）；改代码后重跑 `audit --contract ... --strict`。若上游数据更新，先更新快照与 manifest（见 `references/catalog-facts.md` 的刷新步骤），不要手改 catalog 而留旧 hash。

## 硬门槛

1. **不编造匹配**：产品模糊/无匹配、栈未知、字体/图表显式值未知、配色对比度不足 → 退出 2，不写半成品文件。
2. **对比度先于输出**：7 组文本/背景全部 ≥ 4.5:1 才生成合同。
3. **只读审计**：审计不写目标目录；合同写盘原子替换且默认不覆盖。
4. **接受必须精确**：`--accept` 只认完整规则 ID；未知 ID 拒绝。
5. **静态 ≠ 验收**：任何报告都声明需要浏览器/键盘/读屏复核；不得把 audit 结果当真实渲染证据。

## CLI 速查

| 命令 | 用途 | 关键选项 |
|---|---|---|
| `catalog.py verify` | 校验 sha256、计数、唯一性、别名、对比度 | 失败 stderr 打印原因并退出 2 |
| `catalog.py stats` | 输出快照摘要 | `--json` |
| `contract.py plan "<brief>"` | 生成设计合同 | `--product --stack --data --chart-type --typography --motion 1-10 --project --out --md --format md|json --json --force` |
| `audit.py <target>` | 静态审计（文件或目录） | `--contract --stack --accept --strict --json --format md|json --max-file-bytes` |
| `selfcheck.py` | 141 项测试 + 端到端冒烟 | 失败非 0 |

## 审计规则索引（17 条）

| 规则 ID | 级别 | 查什么 | 依据 |
|---|---|---|---|
| `a11y-img-alt` | error | `<img>` 无 alt 且无装饰标记 | ux-guidelines#38 |
| `a11y-control-label` | error | button 无可见文本/emoji/动态子节点，且无 aria-label/title | ux-guidelines#40 |
| `a11y-form-label` | error | input/select/textarea 无 label/for、包裹 label 或 aria-label | ux-guidelines#43/#54 |
| `a11y-outline-removed` | error | 有 `outline:none/0/0px/0rem` 且全项目无**可见**的 `:focus-visible` 替代（outline 非零非 transparent；box-shadow 非 none/非全零/非 transparent；comma/slash alpha=0 与 #RGBA/#RRGGBBAA 透明端都不算） | ux-guidelines#28 |
| `a11y-zoom-disabled` | error | viewport 禁缩放（user-scalable=no / maximum-scale<5） | ux-guidelines#112 |
| `a11y-html-lang` | warn | `<html>` 缺非空 lang | WCAG 3.1.1 |
| `a11y-iframe-title` | warn | iframe 缺 title | WCAG 4.1.2 |
| `a11y-tabindex-positive` | warn | 正 tabindex 打乱焦点顺序 | ux-guidelines#41 |
| `a11y-keyboard-click` | warn | div/span 绑点击但缺有效交互 role（button/link/menuitem/tab/checkbox/radio/switch/option）、非负整数 tabindex（0/1…，拒绝 -1/foo/+1/0px）或非空 keydown 处理之一（支持 . 与 | 修饰符、大小写不敏感） | ux-guidelines#41 |
| `a11y-motion-preferences` | warn | 有动画/过渡但全项目无 prefers-reduced-motion | ux-guidelines#9/#12 |
| `slop-purple-gradient` | warn | 紫色/靛蓝渐变陈词（CSS 渐变或 Tailwind from-purple to-indigo） | ui-reasoning 反模式 + 启发式 |
| `slop-gradient-text` | warn | background-clip:text 配渐变 / Tailwind bg-clip-text | 启发式 |
| `slop-emoji-icon` | warn | emoji 充当按钮/icon/badge 图标 | 上游规则类别 + 启发式 |
| `slop-copy` | warn | “Elevate your / Unlock the power / seamless / 赋能 / 一站式解决方案”等模板文案 | 启发式词表 |
| `slop-lorem-identity` | warn | Lorem ipsum、John/Jane Doe、Acme、示例公司 | ux-guidelines#87 + 启发式 |
| `contract-color-drift` | warn | CSS 声明值里 hex 或数值 rgb()/rgba()/hsl()/hsla() 不在合同 allowed_colors（alpha=0 忽略；选择器 hex 跳过） | 合同约束 |
| `contract-font-drift` | warn | font-family 首字体不在合同 allowed_fonts | 合同约束 |

检测边界、正则摘要、误报处理与未检查项见 `references/audit-rules.md`；失败场景与修复见 `references/failure-modes.md`。

## 包内文件

| 文件 | 作用 |
|---|---|
| `SKILL.md` | 入口、事实、工作流、门槛 |
| `data/catalog.json / manifest.json` | 归一化快照与完整性清单 |
| `scripts/catalog.py` | 加载、sha256/计数/唯一性/别名/对比度校验、打分与选择函数 |
| `scripts/contract.py` | `plan` 子命令、合同 JSON/Markdown、原子写盘 |
| `scripts/audit.py` | 17 条静态规则、合同漂移、strict/accept/退出码、Markdown/JSON |
| `scripts/fetch_upstream.py` | 按固定提交下载完整上游仓库到本机缓存（无需 git；校验版本/CSV 计数；`--json / --path / --offline / --force / --dest`） |
| `scripts/selfcheck.py` | 141 测试 + 端到端冒烟 |
| `tests/test_catalog.py / test_contract.py / test_audit.py` | 50 + 32 + 59 = 141 项测试 |
| `examples/demo-slop / demo-clean / demo-contract.md / README.md` | 脏/净对照示例（clean 含 care-team.svg 与 map.html）与合同样例 |
| `references/catalog-facts.md` | 数据事实、来源、刷新方式 |
| `references/design-method.md` | 打分/歧义/对比度/确定性细节 |
| `references/audit-rules.md` | 17 条规则的正反例、边界与引用 |
| `references/failure-modes.md` | 常见失败与恢复 |
| `NOTICE.md / LICENSE-UPSTREAM / LICENSE` | 来源与许可 |

## 限制与未验证

- 审计是正则/行级启发式，不是 HTML/CSS/JS AST 解析；模板字符串拼接、运行时动态 class、CSS-in-JS、shadow DOM、SVG 内部文本可能漏检或误报。
- 不渲染页面：不测量真实对比度（只校验快照配色数据）、触摸目标实际尺寸、文本溢出、焦点陷阱、读屏树、RTL 镜像或性能。
- 只在 Windows + Python 3.13 实跑；脚本按 3.9+ 标准库语法编写但 macOS/Linux 未实跑。
- 颜色漂移只解析 hex 与数值 rgb()/rgba()/hsl()/hsla()；CSS 命名色、color-mix()、相对颜色、lab/lch/oklch 与运行时计算值不解析；变量定义处按上述格式检查。
- 快照固定为 2026-12-16 上游提交；`fetch_upstream.py` 下载的是同一固定提交的完整仓库快照（供查阅原始 CSV、其余 6 个 skill 与上游脚本），不会改变合同/审计使用的内置 catalog；上游更新后需同步更新脚本常量并重建快照与 manifest，否则不包含新风格/新规则。
- 自动下载脚本只依赖 Python 3.9+ 标准库，不依赖 git；2026-12-17 在 Windows 实测首次下载成功，缓存复用与离线缺失退出 2 有自动化测试。下载失败不静默伪造上游文件。
- 不验证“审美是否高级”；“AI 模板感”规则只覆盖已知陈词，不宣称能穷尽所有模板感。
- 未在真实浏览器逐页打开 demo 或用户项目；demo-clean 通过只证明无静态规则命中。

## 来源与许可

数据来自 MIT 许可的 `nextlevelbuilder/ui-ux-pro-max-skill`（提交 `4c3e245...`）。归一化快照与原创脚本见 `NOTICE.md`；上游许可全文保留在 `LICENSE-UPSTREAM`。`scripts/fetch_upstream.py` 按同一提交把完整上游仓库下载到本机缓存，许可仍归上游各作者所有。

