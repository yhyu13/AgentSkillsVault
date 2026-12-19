# galaxy-sample

这是 `uiverse-io/galaxy`（提交 `adbd2adde0a299a3956ea288fb444ec01891ca41`）里 3 个真实组件的迷你样本，文件内容未改，仅用于离线自测与演示：

| 路径 | 作者 | 技术 | 用途 |
|---|---|---|---|
| `Buttons/0x-Sarthak_hungry-penguin-30.html` | 0x-Sarthak | 纯 CSS | 演示 `extract --prefix`、focus/reduced-motion 警告 |
| `Buttons/0x3ther_afraid-eagle-38.html` | 0x3ther | Tailwind | 演示 Tailwind 组件拒绝加前缀、focus 变体识别 |
| `loaders/VashonG_spicy-crab-68.html` | VashonG | 纯 CSS | 演示空 `prefers-reduced-motion` 块、类型选择器作用域与关键帧改名 |

许可为 MIT，见同目录 `LICENSE`（Copyright (c) 2023 Uiverse.io）。原始来源：
`https://github.com/uiverse-io/galaxy/tree/adbd2adde0a299a3956ea288fb444ec01891ca41`

试跑：

```bash
python scripts/galaxy.py index --repo examples/galaxy-sample --out out/sample-index.json
python scripts/galaxy.py search --index out/sample-index.json --query button --limit 3
python scripts/galaxy.py audit --repo examples/galaxy-sample --file loaders/VashonG_spicy-crab-68.html --strict
python scripts/galaxy.py extract --repo examples/galaxy-sample --file loaders/VashonG_spicy-crab-68.html \
  --out out/loader-ui --prefix ui --strict --accept-warn reduced-motion-empty
```
