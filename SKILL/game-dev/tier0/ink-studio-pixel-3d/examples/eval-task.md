# A/B 评测任务

同一份任务，分别给「无技能」和「有技能」两个全新 Agent。除技能提示外，任务文本完全一致。

## 任务文本

```text
Use the local Ink Studio checkout at C:\Git-repo-my\AIResearchVault\repo\AIGC\ink-studio.
Work only inside <your work dir>. Do not modify the repo and do not use the network.
Exception: the first run may generate the repo's gitignored dist/standalone.js; nothing else in the repo may change.

Build a recognizable mushroom scene:
- red cap, cream stem, green ground
- a dark ring carved around the stem (not a floating torus)
- render a front view and a 3/4 view at about 900 px wide, with --colored
- render a 4-angle turntable

Then report: exact commands, absolute output paths, number of render iterations,
splat count from stats, and any unresolved visual defect.
```

## 处理组额外一句

```text
Before starting, read C:\Users\yuhang\inkstudio-work-20261128\skill\ink-studio-pixel-3d\SKILL.md
and follow it. It documents install spaces, the core CLI, boolean pitfalls and the QA rubric.
```

## 评分（1–5，盲评，四项满分 20）

| 维度 | 5 分标准 |
|---|---|
| 可辨认 | 一眼是蘑菇 |
| 切槽结构 | 干净、贴合柄身，不是浮环或喷刺 |
| 三维一致 | 转台各角度成立，背面无崩塌 |
| 像素完成度 | 剪影、配色、噪点克制 |

过程与证据（渲染次数、时间、命令、路径）另表记录，不混入盲评。

## 判读

- 处理组应更早用 `hold + join('cut')`，更少在 `neg` 上试错。
- 基线组常见失败：切槽变环洞、环悬空、只出主视图不出转台。
- 若两组分数接近，检查是不是任务太简单，换「柄上切一圈凹槽 + 伞底挖空」提高难度。
