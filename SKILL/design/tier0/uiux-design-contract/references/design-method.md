# Design method（打分与确定性）

## 1. 产品匹配 score_products

输入先做 NFKC + casefold + 标点归一化。计分：

| 信号 | 分值 |
|---|---:|
| 产品名完整短语出现在 brief（按 ASCII 边界匹配） | +100 |
| 别名命中（中文/常用英文别名，长别名优先并抑制被其包含的短别名） | +70 |
| 产品名实词命中（忽略 app/tool/platform/system/service/software 等通用词） | +10 / 词 |
| 产品 keywords 命中（忽略通用词） | +5 / 词 |

规则：

- 显式 `--product`：只接受规范化后完全相同的 product_type（或目录编号）；未知时列出最接近的 5 个产品并退出 2。
- 自动匹配：只保留 score ≥ 10 的结果；最高分与第二名分差 **< 5** 判为歧义，退出 2 并打印前 3 候选，不静默选择。
- 零匹配：退出 2 并提示用 `--product` 显式指定（不打印候选）。
- 完全确定性：同分时按 catalog 的 `no` 升序打破平局（仅在非歧义路径，如 UX/栈/字体选型）。

## 2. 风格链

- 产品的 `primary_style` 用 `+ / ,` 拆成风格引用，逐项按 `Style ID`、`name` 或 `aliases` 解析（不区分大小写）。
- 第一项必须解析成功且成为 `style`；其余解析到 `style_chain`；无法解析的写 `style-unresolved:<ref>` 警告。整条链上每一项 `status != active` 都写 `style-not-active:<id>` 警告。
- `secondary_styles` 来自产品 `secondary_styles` 字段，摘要带 `status`；无法解析写 `secondary-style-unresolved:<ref>` 警告，非 active 写 `secondary-style-not-active:<id>` 警告。
- 若首风格的 `do_not_use_for` 含显式禁区短语（critical accessibility / accessibility-critical / accessibility-first / high-contrast required / data-heavy / complex apps 等）且产品 `key_considerations + keywords` 出现对应触发词，写 `style-boundary-conflict:<term>` 警告（例如 Healthcare App 的 Neumorphism 推荐与 “critical accessibility” 禁区的冲突）。若 `do_not_use_for` 以 None/N/A 开头或含 universal（如 Accessible & Ethical 的 “None - accessibility universal”），不误判冲突（Senior Care/Elderly 不报）。

## 3. 配色与对比度门禁

- 16 个 token：`primary, on_primary, secondary, on_secondary, accent, on_accent, background, foreground, card, card_foreground, muted, muted_foreground, border, destructive, on_destructive, ring`。
- 使用 WCAG 相对亮度公式（sRGB 阈值 0.04045，系数 0.2126/0.7152/0.0722）；对 7 组配对要求 ≥ 4.5:1。
- 任一组失败时抛出 `ContractError("palette contrast gate failed ...")`，退出 2，不写文件。
- 每个对比项含 `pair`（surface/text）、`text`、`surface`、`fg`（= text）、`bg`（= surface）、`ratio`、`required`、`pass`。
- `allowed_colors` = 16 个 token 中所有 `#RRGGBB` 的大写去重列表；`allowed_fonts` = heading + body 去重列表（若字体对两处相同可能只有 1 个）。

## 4. 字体选择

对 74 组字体打分：

- heading/body 字体名直接出现在 brief：+15
- mood 关键词命中 brief：+6；命中 reasoning.typography_mood：+4；命中产品文本：+2；命中风格文本：+1
- best_for 命中 brief：+4；命中产品文本：+2

全部 0 分时退回 `Modern Professional`，写 `selection: "fallback"` 与 `typography-fallback` 警告；有分时按 `(-score, no)` 排序取第一。显式 `--typography` 只接受完全同名。

## 5. 图表与动效

- 图表仅在提供 `--data` 或 `--chart-type` 时生成。`--data` 对 25 条记录按 Data Type 完整命中 +30、Best Chart 完整命中 +20、keywords 每命中 +4、Data Type 实词每命中 +3 打分；零匹配或前两名分差 < 4 都失败关闭并给候选。
- `--motion 1..10` 必须在范围内：1–4 → Subtle，5–7 → Standard，8–10 → Complex；在该档内按 category/keywords 与 brief 的重合度取最高（同分取最小 no）。

## 6. landing 与护栏

- 产品 `landing_pattern` 为空或以 `N/A` 开头 → `pattern: null`；否则在 34 条 landing 记录中按完整名称（exact）或实词重合（token-match）映射，记录 `requested` 与 `selection`。
- UX 护栏：从 141 条 ux-guidelines 中按 issue/category 精确命中权重 6、词汇重合权重 2，description/do/dont 重合权重 1 打分，取 top 5（固定预算）。
- 栈护栏：仅在指定栈时运行；对所选栈 CSV 逐条按 guideline/category/description/do/dont 同上打分，取 top 5；若没有任何命中，合同 warnings 写 `stack-guidance-no-match`。
- 反模式：ui-reasoning 的 `anti_patterns` 按 `+` 拆分 + 风格的 `do_not_use_for`。

## 7. 合同 JSON 结构（schema 1）

顶层键：`schema, tool, tool_version, brief, project_name, stack, catalog, product, style, style_chain, secondary_styles, pattern, palette, typography, chart, motion, ux_guidelines, stack_guidance, anti_patterns, allowed_colors, allowed_fonts, warnings`。

- 每个选择带 `ref`（例：`products.csv#8`、`styles.csv#2`、`ux-guidelines.csv#38`、`stacks/react.csv#12`）与 `score / evidence`。
- `catalog` 记录 snapshot_date / verified_at / upstream_version / upstream_commit / catalog_sha256。
- 写盘：先预检全部目标路径（存在性、目录、父路径）；把每个输出写入同目录临时文件后再逐个 `os.replace`；缺任一 `--force` 时整组不动；后续替换失败时用备份回滚已替换文件；若回滚本身也失败，保留备份文件并把路径写进 `ContractError`，不删除唯一原始副本。
- stdout 与文件输出顺序固定；chart/pattern/ux/stack 的 token 列表均排序，相同输入跨进程（不同 `PYTHONHASHSEED`）重复生成逐字节一致（无时间戳、无随机 ID）。已用 subprocess 对比与 committed 示例校验。

## 8. 为什么不用大模型重写一遍

合同值全部来自快照打分，保证可复现、可 diff、可追责；语言模型负责在合同中取舍和落地代码，不负责编造 catalog 之外的颜色/字体/规则。剪裁后的 1.39 MB 快照可离线工作，不依赖网络或上游包安装。

