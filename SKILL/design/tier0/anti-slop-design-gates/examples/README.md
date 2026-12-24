# Examples — 对照示例与设计合同

> 所有示例由本包脚本直接跑过；修改示例后请重新运行 `python scripts/selfcheck.py`。

## 1. demo-clean/ — 严格模式 0 命中

- 文件：`index.html` + `styles.css`（虚构的 CareLoop 诊所预约样例，Cobalt 风格：冷纸面、蓝色 signal、tokens-only 颜色与间距、带 `action` 属性的示例表单（未接后端）、可见 `:focus-visible`、`prefers-reduced-motion`、两个 labelled/aria-hidden SVG、无 eyebrow/无 tracked caps/无 em dash）。
- 运行：

```bash
python scripts/audit.py examples/demo-clean --strict --require-stamp --json
```

- 预期：退出 0，`verdict` 为 `PASS`，`findings` 为空，`files_scanned` 为 `["index.html", "styles.css"]`。
- 说明：CareLoop、地址、开放时间与 `/api/appointments` 均为虚构样例；`floor-fake-send` 只做静态接线信号检查（非占位 `action`、表单/后代内联 `on*` 或 `data-endpoint`、被 `onSubmit` 引用的 handler、或与表单关联的 submit 监听中的网络调用），同文件无关的顶层 fetch 不再压制假表单，也不验证后端是否可达或提交成功。

## 2. demo-slop/ — 命中全部 37 条规则

- 文件：`index.html` + `styles.css`，故意堆叠：紫色渐变、`100vh/100vw`、`transition: all`、缺 `prefers-reduced-motion`、`outline: none` 且无 `:focus-visible`、emoji 图标、卡片套卡片、heading 斜体词、文案空话与破折号、模板标点、裸颜色/字体/间距、假成功表单、无标签 SVG、双 sticky、reveal 隐藏、uppercase 小标签、uppercase 紧凑行高、裸 `1fr` 图片网格、超长标题 token、缺 stamp、Inter/Roboto 显示字体、4+ 字体、blur/radial glow、Tailwind indigo/slate 色块、11px 正文、90ch 行宽、强调词、三列图标卡、编造指标、库存页脚，以及若干 Tailwind 工具类。
- 运行：

```bash
python scripts/audit.py examples/demo-slop --strict --require-stamp --json
```

- 预期：退出 1，`verdict` 为 `FAIL`；`--require-stamp` 时命中全部 37 个规则 ID（68 findings：53 error + 15 warn）；不加 `--require-stamp` 时命中 36 条（`floor-stamp-missing` 为 opt-in）。
- 该示例也用于 `scripts/selfcheck.py`：Floor error 规则传入 `--accept` 必须退出 2（Floor 永不豁免）；只有 warn 级规则可用 `--accept` 精确接受（warn-only 样例接受后为 PASS）。

## 3. demo-plan.md / demo-plan.json — plan.py 输出样例

由下列命令生成（同一输入重复生成字节一致）：

```bash
python scripts/plan.py "clinic appointment booking for seniors, calm and trustworthy" \
  --job book --pick cobalt --project CareLoop \
  --audience "older adults and caregivers" --tone "calm, plain-spoken" \
  --out examples/demo-plan.json --md examples/demo-plan.md --force
```

- `job`：`book`（预订 picker 在 nav+hero，收尾为 hours/address + 再次预订）。
- `direction`：3 个候选主题（seed 0 下匹配得分排序），并选定 `cobalt`；`selected_theme` 带完整 Tokens、Do-nots、Build hint；短名单条目不重复携带大段 tokens。
- `gates`：39 Floor + 50 Reflex + 1 Ledger + 26 Finish 检查 + 6 轴自评 + stamp 规则与模板。
- 想要不带主题的纯 “custom” 方向：把 `--pick cobalt` 换成 `--pick custom`；想换主题：传其它 slug 或 `--genre` / `--seed` / `--exclude`。
