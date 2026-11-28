# 几何与材质速查

所有图元都写在 `build(seed)` 里，调用 `S.bake()` 之后再用 `B.finish()` 收尾。

## 调色板

```js
const palette = [0x05090f, 0x0d2230, 0x1b3b4a, 0x2f6470, 0x63a89f,
                 0xe7ecd9, 0xffd97a, 0xf59b4a, 0xd9652f, 0xfff3d6];
```

- 8–12 色最好；超过 16 色就开始像低分辨率 3D，不像像素画。
- 材质只写下标，不写十六进制：`{ r: [8, 7, 9] }`。
- 下标顺序通常是暗→亮；同一组 `r` 在受光面会自然取到后面的亮色。
- 想发光：`{ r: [9, 9, 9], em: true }`。

## 片段用的材质变量

```js
const stone = { r: [1, 2, 3] };
const dark  = { r: [0, 1, 1] };
const gold  = { r: [6, 6, 8] };
const mat   = stone;
```

## 图元

| 调用 | 形状 | 关键参数 |
|---|---|---|
| `S.ball(c, r, mat, o)` | 球 / 椭球 | `r` 数字或 `[rx, ry, rz]` |
| `S.box(c, half, mat, o)` | 盒 | `half` 是半边长 |
| `S.tube(path, r1, r2, mat, o)` | 管 | `path` 是点数组 |
| `S.lathe(c, h, r, mat, o)` | 车削 | `r` 数字、区间或 profile 函数 |
| `S.torus(c, R, r, mat, o)` | 圆环 | 默认在 XZ 平面，`ax` 转向 |
| `S.ground(mat, { rad, res })` | 地面 | `rad` 半径 |
| `S.rock(c, r, mat, o)` | 岩石 | `r` 数字或三元组 |

椭球是角色造型的主力：胖鱼身 `[1.9, 1.3, 1.15]`，Cindy 的头 `[1.15, 1.0, 1.0]`，耳盘 `[0.22, 0.42, 0.42]`。

## 布尔：neg 与 join

裸 `neg` 会从整个已累积的场里减，不只是上一个实体：

```js
S.ball([0, 2.05, 0], [0.55, 1.05, 0.14], finMat);       // 尾鳍
S.ball([-2.95, 2.05, 0], 0.5, dark, { neg: true });     // 从体外咬一口
```

要精确挖洞，两边都用 `hold: true` 藏起来，再 `join` 出结果：

```js
const held = { hold: true };
const block = S.box([0, 1, 0], [1.2, 1, 0.45], mat, held);
const hole  = S.tube([[0, 0.7, -1], [0, 0.7, 1]], 0.65, 0.65, mat, held);
S.join('cut', block, hole, { res: 0.12 });  // cut 永远是锐切；r 只影响采样范围，不改刃口
```

`cut` 不收 `r`：它按 `max(a, -b)` 硬切。要圆角槽写 `join('cutRound', a, b, { r: 0.12 })`，要斜角写 `cutChamfer`，要阶梯/柱状缺口写 `cutStairs` / `cutColumns`。

`join` 种类：union / cut / common / round / chamfer / stairs / columns / pipe / engrave / groove / tongue，以及对应的 `cutRound / cutChamfer / cutStairs / cutColumns`、`commonRound / commonChamfer / commonStairs`。倒角、开槽、刻字优先用 join。

## 圆环方向

```js
// 默认：环躺在 XZ 平面，从正面只看到一条边
S.torus([0, 1.5, 0.9], 0.32, 0.08, gold, { res: 0.04 });

// 面向相机：把局部 Y 轴转到世界 Z 轴
S.torus([0, 1.5, 0.9], 0.32, 0.08, gold, {
  res: 0.04,
  ax: [[1, 0, 0], [0, 0, 1], [0, -1, 0]]
});
```

切 C 字：圆环 + 一个负盒从右侧咬掉一段，负盒要覆盖管径的整个厚度。

## 相机与收尾

```js
return B.finish({
  cam: { target: [0, 2.0, 0], dist: 9.5, pitch: 0.12, yaw: 0.55 },
  detail: 15,
  dither: 0.22,
  radius: 6
});
```

- `target` 看向哪里，`dist` 多远，`pitch` 俯仰，`yaw` 水平角。
- 角色类把 `target` 放在身体中心，`dist` 8–10。
- `detail` 14–15 足够；再加收益很小。
- `radius` 是包围半径，影响光照与阴影范围。

## splat 数据

`world.data` 是 Float32Array，每颗 16 个浮点：

```text
[x, y, z, density]
[c00, c01, c02, packedRGB]
[c11, c12, c22, kind]
[phase, speed, range, extra]
```

协方差描述每颗点的形状。不要手改数组；用 KIT 提供的系统改，协方差、颜色和行追踪才一致。

## 采样密度

`res` 是表面采样间距。鱼身 0.09 得到数千颗点（具体数字见 `references/cli-cookbook.md`）；首版可以用 0.12 先看形状，定了再降到 0.08–0.09。`res` 越小，splat 越多，构建与渲染越慢。
