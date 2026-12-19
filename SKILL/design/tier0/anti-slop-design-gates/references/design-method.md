# Hallmark 设计方法与本技能的落地

> 上游方法来自 Nutlope/hallmark 提交 `04977e15f3df`（MIT）。本文件是中文提炼，并与本包 `scripts/plan.py` 的行为逐条对应。

## 1. 三句总纲

1. **主题是材料，不是布局方案。** 一个 theme 定义纸面、油墨、字体、色板、表面、组件与质感（tokens + do-nots + build hint）；它不规定页面该有哪些区块，也不规定顺序。同一个主题喂两个不同 brief，应产出两个不同页面。
2. **页面围绕 visitor 来做的那件事。** 先定 page job（10 类之一），动作放在该类页面的自然位置，页面在动作或该类页面的自然收束处结束；不要默认“顶部导航 + 三个卖点卡 + CTA + 页脚”。
3. **先写页面，再命名结构；先过 Floor，再谈风格。** 21 种 macrostructures 是写完之后用来命名与检查重复的形状，不是开工前的模板菜单。Floor 永不豁免；Reflex 有真实理由才可记录豁免；Finish 只报告不阻塞。

## 2. Pre-flight 与 Ask once

开工前先读项目：

- `design.md` / `DESIGN.md` / `.hallmark/brand-spec.md`（若存在）里的既定决策；
- 框架、现有字体、配色 tokens、组件；
- 产品 URL、dev server 或应用截图（能拿到就用真实产品，不用假仪表盘）；
- 真实内容：数字、日期、人名、logo、客户评价、照片授权。**没有就说没有，绝不编造。**

然后只问一次四件事（`plan.py` 输出的 `ask_once`）：

| 问题 | 回答 |
|---|---|
| Material | 你能提供哪些真实素材：照片、产品截图、真实数字、logo、文案？ |
| Audience | 谁读这页、他们已经知道什么？ |
| Use | visitor 要做什么？推断的 page job 对不对？ |
| Tone | 有没有必须遵循的语气或参考？ |

内容缺失时，构建一个可见的样例行并在交接里标明；不要把价格、日期、人物、数量、评价、客户名写成事实。

## 3. 10 个 page job（`anatomy.md`）

| job | 动作在哪 | 页面怎样结束 |
|---|---|---|
| `subscribe` | hero 里（常就是 hero）：名字、一句说明、邮箱输入；播客把最新一期与播放控件放它下面 | 归档下方第二个邮箱输入，或归档本身；唯一可以用邮箱收尾的 job |
| `book` | 导航与 hero 的预订 picker，或直接列出可约时间；在菜单/课程旁重复，不只放页脚 | 营业时间、地址与再次预订 |
| `visit` | 今日开放时间、地址、路线 | 实用到访信息（hours / address） |
| `attend` | 标题给日期与地点；票务在导航与 hero | 日期、地点、购票入口 |
| `buy` | 商品、价格、加购；邮箱在页脚而非收尾 | 购买动作（buy box）或再次加购 |
| `try` | 标题下方的下载/试用按钮，列出平台要求 | 再次下载/安装或商店入口 |
| `sign-up` | hero 的 “Start free” 与条款说明 | hero 动作或代码示例；**不要用 newsletter 收尾** |
| `hire` | 直白联系入口，不一定需要表单 | 联系方式与职位列表 |
| `join` | 会员/社群的首访说明与加入入口 | 再次加入或会员权益 |
| `listen` | 最新一期/专辑与播放控件 | 再次播放或节目列表 |

上游另有 `How pages end` 一节总结收尾规则；本包只取 10 个 job 与总览。

## 4. 50 个主题、4 个 genre、21 种结构

- **50 themes**：每个是一个 material。`data/catalog.json` 保存 name / slug / genre / posture / paper / display / accent / keywords / material / photo / pictured，以及从主题 md 提取的 `tokens_css`、`do_nots`、`build_hint`。上游的成品参考图 JPG 未随包分发。
- **4 genres**：`atmospheric`、`editorial`、`modern-minimal`、`playful`。
- **21 macrostructures**：01 Bento Grid · 02 Long Document · 03 Marquee Hero · 04 Stat-Led · 05 Workbench · 06 Conversational FAQ · 07 Manifesto · 08 Photographic · 09 Quote-Led · 10 Specimen · 11 Catalogue · 12 Letter · 13 Index-First · 14 Narrative Workflow · 15 Split Studio · 16 Feature Stack · 17 Type Specimen · 18 Portfolio Grid · 19 Map / Diagram · 20 Ecosystem Index · 21 Component Playground。每一篇全文在 `data/catalog.json` 的 `macrostructures` 中，写完后挑最接近的一两个命名，并检查是否与最近构建重复。

## 5. 质量门三层级 + Ledger

- **Floor（39 条，永不豁免）**：正确性、可及性、诚实、明确禁止项，以及上游四条 house rule（54 eyebrow、58 screen budget、63 template punctuation、67 tracked-caps label）。`audit.py` 对可静态判定的 Floor 规则报 error。
- **Reflex（50 条，默认可改，但要在记录里豁免）**：语言模型常落入的默认套路。有真实理由可豁免，写在 CSS stamp 的 critique 行下方；超过 3 个豁免会被上游 sloplint 视为 house style，应写进 `design.md`。本包在 `plan.py` 输出里逐条列出，供人工判断。
- **Finish（26 条 F1–F26，只报告不阻塞）**：细节工艺（引号、省略号、text-wrap: balance、按钮层级、图标底托、tabular figures、容器配方重复度等）。`audit.py` 不实现 F 检查，留给人或上游 sloplint。
- **Ledger（1 条，gate 32）**：与日志里最近构建的构图重复度，NOTE 级，不计入裁决；本包通过 `--exclude` / `--seed` 手动避重，不读取 `.hallmark/log.json`。

### 预发射自评六轴与 stamp

在建页前按 1–5 分给计划打分；低于 3 分先修改：

| 轴 | 3 分锚点 | 5 分锚点 |
|---|---|---|
| P Philosophy | has a tone | has an argument a reader could disagree with |
| H Hierarchy | needs a second look | survives the squint test |
| E Execution | two or three loose details | would pass the gates first time |
| S Specificity | fits the category | could belong to no other product |
| R Restraint | keeps one decoration too many | lost something you liked |
| V Variety | differs from the log on three of six structural axes | shares almost nothing with the last three runs |

CSS 第一条非空行写 stamp（对应 gate 20，只有 `@charset` 可在其前；本包需 `--require-stamp` 才检查）：

```css
/* Hallmark · pre-emit critique: P5 H4 E5 S3 R5 V4 · weakest: S, hero could be any dev tool; led with the real deploy log instead of a stock dashboard */
```

- 写出最弱轴与已做的修正；全 5 分要写清“为了拿到 5 分砍掉了什么”。不要硬编一个弱点。
- Reflex 豁免写在 critique 行下面，例如 `/* waive 37: brand mandates Inter for product UI, paired with Fraunces display */`。
- 用户坚持的原话是素材而不是输出：stamp 可标 `copy: verbatim` 把 copy gates 当作记录项。

## 6. `plan.py` 如何落地

```bash
python scripts/plan.py "clinic appointment booking for seniors, calm and trustworthy" --job book --project CareLoop
python scripts/plan.py "clinic appointment booking for seniors" --job book --pick cobalt --audience "older adults" --tone "calm" --out plan.json --md plan.md
```

- **Job 推断**：英文短语按词边界、中文按 CJK 概念映射（如 医疗→health/healthcare/clinic，预约→book/booking/appointment，订阅→subscribe/newsletter）后同表打分。空 brief、零命中或并列歧义一律失败退出 2，不猜；用 `--job` 显式指定。
- **主题发牌**：对每个主题的关键词做短语命中，按得分降序；同分时按 `sha256(normalize(seed) + "|" + slug)` 升序，再按 slug，保证同输入同输出。全部 0 分时按 seed 发 3 个（输出 `mode: dealt_by_seed` 并给出 warning）。`--genre` 限定 genre；`--exclude` 排除主题（逗号分隔）；`--pick <slug>` 载入该主题的 tokens / do-nots / build hint；`--pick custom` 放弃主题，只用 Floor、gates 与 brief 的方向。
- **输出结构**：schema 1 JSON 含 `job`、`direction`（短名单 3 个 slim 条目；只有 `selected_theme` 带完整 tokens/do-nots/build hint）、`ask_once`、`preflight`、`shape_reference`（21 项）、`gates`（39 Floor + 50 Reflex + 1 Ledger + 26 Finish + 6 axes + stamp 规则）、`next_steps`、`warnings`、`limits`、`snapshot`。Markdown 由同一对象渲染，内容一致。
- **输出安全**：先校验所有目标路径（存在且无 `--force`、是目录、父路径是文件、两输出同路径都会拒绝），再写临时文件、备份旧文件、逐个原子替换；任一替换失败则恢复旧文件/删除新建文件并清理临时文件，退出 2。无时间戳、无随机顺序，同输入字节级确定。
- **失败关闭**：`catalog.load_catalog` 在任何时刻校验 manifest sha256、字节数与全部计数/结构；任一不符退出 2。

## 7. 建页时的硬约束（Floor 摘要）

- tokens 进 `:root`；颜色、字体、间距不在 token 块外写裸值；黑色白色要朝 anchor hue 偏色。
- 首屏 hero 用 `dvh/svh`；`html, body` 都设 `overflow-x: clip`，不用 `100vw`。
- `:focus-visible` 必须有可见环（≥3:1），不能只删 outline；keyframes 与 transform 过渡必须有 `prefers-reduced-motion: reduce` 兜底。
- 页面在 1280×800 内同时看到 headline、lede、主操作、视觉焦点；900px 窗口不超过约 80 词；hero 在主操作前不超过两个文本块。
- 不用 eyebrow、tracked-caps 小标签、heading 里的单个斜体词或单个强调词、中圆点串 meta、箭头粘在按钮上、装饰状态点、`WORD - fragment`。
- 文案用产品自己的名词：不写 seamless / robust / world-class / elevate / unleash 等空话，不写 Jane Doe / Acme / Nexus，不用 em/en dash，不编造指标、证言、logo wall、案例数。
- 装饰 svg/canvas 加 `aria-hidden="true"` 或标签；不用 emoji 当图标；卡片不套卡片；两个 sticky 不共顶 0；不写“假成功”表单。
- 图片网格轨道用 `minmax(0, 1fr)`；展示标题加 `overflow-wrap: break-word` 与 `min-width: 0`。

## 8. Sweep 与评审

1. 先跑本包静态审计（`python scripts/audit.py <dir> --strict`）；修完所有 Floor。
2. 再用真实浏览器补渲染项：对比度（正文 4.5:1 / 大字 3:1）、320–1920 折行、按钮文字不换行、1280×800 首屏、900px 词数预算、焦点环即时显示、reduced-motion 实测。上游 `sloplint.mjs --render --stage hero` / `--url` 可用时优先跑上游。
3. **Fresh-context reviewer**：构建线程是自己页面最弱的评审者。hero 完成后（进入旁支区块前）做一次 hero review；全部完成后做 finish review，均用无继承上下文的独立会话；不要把自己写的提示词念给它听，按它的第一条结论先处理。

## 9. 本技能的边界

- 不替代上游官方 Node 工具链：没有浏览器渲染、没有截图抓取、没有图像生成；50 张主题参考图与 755 条照片元数据由 `scripts/fetch_assets.py` 下载到本机缓存（照片按需 `--photo` 取单张并署名），但不随包分发。
- 不判断“审美是否高级”；静态规则只覆盖可写死检查的机器味与 Floor 缺口。
- 不读 `.hallmark/log.json`；重复控制靠 `--seed` / `--exclude` 与人工记忆。
