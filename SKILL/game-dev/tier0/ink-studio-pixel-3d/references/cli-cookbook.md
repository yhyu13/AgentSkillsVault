# CLI cookbook

所有命令都在仓库根目录执行；消费项目里把 `node cli/ink-studio.js` 换成 `npx ink-studio`。

## 四条核心命令

### scenes

```sh
node cli/ink-studio.js scenes
```

输出 7 个场景：watcher / burn / idol / bench / stuff / cabinet / rehearsal。用时约 1 秒。

### render

```sh
node cli/ink-studio.js render watcher --t 2.6 --colored --out out/watcher.png
node cli/ink-studio.js render my-scene.js --colored --out out/my.png
```

- `--t`：采样时刻。动画场景 t=0 可能只有地面，必须给。
- `--colored`：保留内部细节并平滑剪影；默认已经做调色板量化与抖动，不是单色或线稿。
- `--out`：显式输出路径；默认进 `studio/out/`。
- `--style`：JSON 场景可用 slate / moss / ember。

实测：watcher 2.52 秒（首次含构建）；鱼 0.42 秒；Cindy 0.30 秒；burn 3.48 秒。

### turn

```sh
node cli/ink-studio.js turn my-scene.js --n 8 --t 2.6 --colored --out out/turn.png
```

八角度拼一张 2400×840 的验收图。检查背面空洞、悬空、穿模。用时 < 4 秒。`turn` 和 `render` 一样默认 `t=0`；动画场景要给 `--t`，否则八格全是空镜。

### stats

```sh
node cli/ink-studio.js stats my-scene.js
```

给出构建耗时、splat 数、包围盒、像素画布尺寸、每种颜色的屏幕占比。鱼：8,319 splats，150×104 画布，built in 78 ms。

## 其余入口（仓库有，未逐一验收）

| 命令 | 用途 |
|---|---|
| `help` | 971 行命令总表；按关键词 grep，不要通读 |
| `validate` | JSON 场景校验，返回全部问题 |
| `clip` | 序列帧 / 视频式输出 |
| `sheet` | 同一视角的多个时刻 |
| `ghost` | 前后时刻残影叠图 |
| `mesh` | 导入 OBJ / glTF / GLB 并检查 |
| `snap` / `check` | 图像基线快照与对比 |
| `selftest` | 包内自检 |

## 参数与预算

| 参数 | 作用 | 建议 |
|---|---|---|
| `res` | 表面采样间距 | 首版 0.09–0.12；越小越密越慢 |
| `detail` | 渲染细节 | 14–15 |
| `dither` | 抖动 | 0.2–0.25 |
| `radius` | 场景包围半径 | 按目标物尺寸给 5–6 |
| `--t` | 时刻 | 动画场景 ≥ 2 |

## 典型耗时（Windows 10 / Node 22.16 / 无独显）

| 场景 | 分辨率 | 耗时 |
|---|---|---|
| watcher | 900×620 | 2.52 s |
| fat-fish | 900×624 | 0.42 s |
| cindy | 903×623 | 0.30 s |
| burn | 900×621 | 3.48 s |
| turn ×8 | 2400×840 | < 4 s |

## 组合命令

```sh
# 一版三验：主视图 + 转台 + 数字
node cli/ink-studio.js render my-scene.js --colored --out out/main.png
node cli/ink-studio.js turn   my-scene.js --n 8 --t 2.6 --colored --out out/turn.png
node cli/ink-studio.js stats  my-scene.js > out/stats.txt
```

输出尺寸会随场景变化（900×620、900×621、903×623、904×624 都出现过），验收时用范围，不要写死等号。
