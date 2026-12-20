# Examples

`demo-slop` 是一个故意写坏的静态页面（无 lang、禁缩放、缺 alt、无标签控件、emoji 图标、紫色渐变、Inter 字体、模板文案、placeholder 身份、无 reduced-motion、outline:none、合同外色值），用于展示 17 条规则全部命中；`demo-clean` 按同一合同写出的可访问页面（原生 button、带 alt 的 `care-team.svg`、有 title 的 `map.html` 与 styles.css 共 3 个可审计文件），--strict 下 0 finding，并包含被遮罩的 `<pre><code>` 坏示例。`contract.json` 是两者共用的 Healthcare App 合同（`demo-contract.md` 为对应可读版）。

```bash
python scripts/contract.py plan "healthcare booking for seniors, calm and trustworthy" \
  --product "Healthcare App" --stack react --data "trend over time" --motion 3 \
  --project CareLoop --out examples/demo-slop/contract.json \
  --md examples/demo-contract.md --force
python scripts/audit.py examples/demo-slop --contract examples/demo-slop/contract.json --strict
python scripts/audit.py examples/demo-clean --contract examples/demo-slop/contract.json --strict
```

预期：slop 退出 1（17 条规则全部命中：8 error / 18 warning），clean 退出 0（0 finding）。若你改了 demo 文件或合同，请按失败恢复文档核对。

