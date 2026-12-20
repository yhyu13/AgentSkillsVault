# Failure modes — 失败场景、原因与恢复

| 症状 | 原因 | 恢复 / 避免 |
|---|---|---|
| `CONTRACT ERROR: ambiguous product match; pass --product explicitly`（退出 2） | brief 同时命中多个产品 profile（如 “healthcare booking” → Healthcare App 与 Booking & Appointment App 同分） | 按 stderr 列的候选加 `--product "<Product Type>"`；不要靠猜或反复改词碰运气 |
| `no product profile matched ...` | brief 太短或是目录外说法；中文别名未覆盖 | 用英文产品类型或 `--product`；若确实新增产品，应先更新上游快照，不是在运行时编造 profile |
| `unknown --product "Clinic"; nearest catalog entries: ...` | 显式名字不是完整 product_type | 复制候选项的完整名称（如 `Medical Clinic`），大小写不敏感 |
| `unknown --stack "cordova"` | 栈不在 23 个键中 | 用 `--stack` 的合法 key（react/nextjs/vue/svelte/astro/html-tailwind/flutter/swiftui...）；没有合适 key 就省略，合同写 stack:null，不要编造栈名 |
| `CONTRACT ERROR: palette contrast gate failed` | 当前配色有前景/背景对低于 4.5:1（快照全过；出现说明数据被改坏或被自定义） | 恢复 catalog/manifest 原文并跑 `catalog.py verify`；不要绕过门禁 |
| `warnings: typography-fallback` | 74 组字体的 mood/best_for 与 brief 完全无交集 | 正常可接受但字体验证偏弱；用 `--typography "<Font Pairing Name>"` 明确选择，或给 brief 补风格/人群词 |
| `warnings: style-not-active:<id>` / `secondary-style-unresolved:<ref>` | 产品指向 deprecated 风格或名称拼写不匹配 | 检查合同 style_chain；若风格不适用，显式改选或更新快照；不要静默忽略警告 |
| `CONTRACT ERROR: output already exists (use --force)` | 默认防覆盖，保护已有合同/团队决议 | 先读旧合同确认；确定重写才加 `--force`；旧文件在失败前保持不动（原子替换） |
| `--out and --md must not be the same path` | 两个输出指向同一文件 | 给 .json 与 .md 不同路径 |
| `CONTRACT ERROR: output parent is not a directory` | 输出路径的父级是普通文件 | 换路径/创建目录；不要删除无关文件 |
| `AUDIT ERROR: no supported UI files found` | 目录里只有 .md/.js/.ts/.txt，或全在跳过目录/超 1 MiB | 确认目标确实含 HTML/CSS/JSX/TSX/Vue/Svelte/Astro；单文件传入；必要时调大 `--max-file-bytes` |
| `AUDIT ERROR: target does not exist` / `unsupported file extension` | 路径错了或给了 .txt 等非支持扩展 | 修路径；把样式片段放 .css/.html，不要用审计读普通文本 |
| `AUDIT ERROR: unknown --accept rule id(s): ...` | 接受列表写了前缀/通配符/拼错 | 只写完整规则 ID（见 audit-rules.md）；不确定时先跑一次 `--json` 看实际 rule 字段 |
| `AUDIT ERROR: unknown --stack "x"` | 审计的 --stack 也会校验 | 同上，用 23 个合法 key 或从合同继承 |
| `AUDIT ERROR: cannot read contract` / `missing palette or typography` / `no allowed_colors or allowed_fonts` | 合同文件损坏、schema 不是 1、缺关键节，或 allowed 列表为空 | 用 `contract.py plan ... --out contract.json --force` 重新生成；不要把随手写的 JSON 当合同 |
| 静态审计报 `a11y-img-alt` / label 类 error | 目标代码真的有未命名图片/控件，或 JSX 动态标签被静态跳过后另有问题 | 认真修代码；动态 label 场景若已可证明有名称，可按规则 ID 精确 `--accept` 并写清理由 |
| 出现 `contract-color-drift` 但颜色是第三方的 | 页面嵌入第三方组件/品牌色，不归本合同管 | 把品牌色移入项目 token 或接受该规则的精确 ID；不要扩大会话范围或删合同色 |
| 出现 `contract-font-drift` 但用了 `font-family: var(--font-body)` | 不报，变量被跳过；若仍报，可能是其他字面量字体（如 fallback 首字不是合同字体） | 把合同字体放首位；或把系统字体放后备（只有首字体计入） |
| 出现 `slop-copy` / `slop-purple-gradient` 但属于有意设计 | 词表/紫色列表是启发式，会误报品牌口号或有意视觉 | 人工裁决后精确 `--accept`；接受项仍列在报告的 accepted_findings 里可审计 |
| 有真实问题但 audit 没报 | 静态正则不是 AST：CSS-in-JS、运行时 class、shadow DOM、跨文件变量、动态值可能漏检；图片内容/布局也看不到 | 用浏览器、键盘、读屏与视觉走查补足；不要用“audit PASS”当验收签发 |
| `CATALOG FAIL: catalog sha256 mismatch` / count mismatch | catalog.json 被手改、损坏、或更新后忘了重算 manifest | 还原原始快照或按 `references/catalog-facts.md` 的刷新步骤重建 catalog 与 manifest，再跑 selfcheck |
| `demo-clean` 不再通过 | 合同换了产品/字体/配色，或 demo 文件被改了值 | 重新用同一 brief 生成 contract.json；检查是否仍在用旧合同（Healthcare App 示例色/字体） |
| 两个审阅者看到不同合同 | 快照版本或 brief/参数不同 | 对比 `catalog.catalog_sha256`、brief、--product/--stack/--data/--typography/--motion；合同不含时间戳，参数相同应逐字节一致 |

## 恢复原则

1. **失败关闭优先**：退出 2 时没有写半成品；先读 stderr 的候选与原因，再补显式参数。
2. **不修改他人物**：审计不改目标；合同覆盖需 `--force`；不手改 `data/catalog.json` 或 manifest 来让门禁变绿。
3. **保留证据**：修完后重跑 `selfcheck.py` 与目标 audit，把 warning 裁决（--accept 或修代码）写进交付记录。


## 补充失败场景

- `warnings: style-boundary-conflict:accessibility`：首风格 `do_not_use_for` 含显式禁区短语且与产品注意事项冲突（如 Healthcare App 推荐 Neumorphism，但 Neumorphism 禁区含 “critical accessibility”）。以 None/N/A/universal 开头的边界（如 Accessible & Ethical 的 “None - accessibility universal”）不会误报；按合同与人工取舍确认或换风格。
- `warnings: style-not-active:<id>` / `secondary-style-not-active:<id>`：风格链或 secondary_styles 里出现 supplemental/deprecated 风格；确认是否仍适用，或显式改选。
- `CATALOG FAIL: palette contrast gate failed (< 4.5:1)`：`catalog.py verify` 与 `load_catalog` 已把对比度纳入校验；出现即恢复快照或重建 catalog/manifest，不要绕过。
- 双输出（`--out + --md`）任一目标已存在且无 `--force`：整组预检失败，不会只替换 JSON；替换阶段第二份失败会用备份回滚第一份；若回滚本身也失败，保留备份文件并在 `ContractError` 中给出路径。单文件/单输出仍保留原子替换。
- `AUDIT ERROR: unknown --stack ...`：从合同继承的 stack 也会在扫描前校验；旧合同 stack 不合法时重新生成合同。
- `examples/demo-clean` 用原生 `<button>` 承载点击交互；`div role=button` 只有 role+tabindex 而无 keydown 仍会被 `a11y-keyboard-click` 标记。
- `skipped_large` 只记录目录扫描中跳过的超限文件；显式传入单个超限文件会直接退出 2。`skipped_binary` 记录含 NUL 字节的文件，避免静默缩小扫描范围。
- `FETCH ERROR: --offline but no valid cache at …`（退出 2）：缓存缺失、marker 不匹配固定提交、缺 `ui-ux-pro-max/SKILL.md`、版本不是 2.15.0 或 CSV < 33；联网跑一次 `python scripts/fetch_upstream.py --json`，不要拿残缺目录冒充缓存。
- `FETCH ERROR` 网络/解包/版本不符（退出 2）：下载先落到同父目录临时目录，校验通过后把旧缓存改名备份再换入；失败会恢复旧缓存，不写半成品。网络不可用且无缓存时，继续用随包 `data/catalog.json` 完成合同与审计，并在交付里说明上游完整仓库未缓存。
