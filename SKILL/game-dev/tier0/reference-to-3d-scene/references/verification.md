# 验收闸：阈值与判定

## 为什么必须机器验收

"我看了一眼，挺像"不是证据。渲染管线里最常见的假象：本地看着 60 fps，换台机器 12 fps；截图是上一帧；页面报错但画面还在。

## 五道闸

| 闸 | 检查 | 通过线 | 工具 |
|---|---|---|---|
| G1 | `pageerror` 与控制台 error | 0 条 | Playwright |
| G2 | 截图非空白 | 像素方差 > 50 | PIL ImageStat |
| G3 | 帧率 | 加载后 3 次 1 秒采样平均 ≥ 55（桌面） | `window.__vm.fps` |
| G4 | draw call | 0 < calls ≤ 30 | `renderer.info.render.calls` |
| G5 | 色板偏差 | 主色 CIE76 ΔE 均值 ≤ 10（传 `--spec` 时才跑） | `verify_render.py --spec` |

## 怎么暴露指标

页面里挂一个只读对象，验收脚本直接读：

```js
// rolling 1-second fps: count frames in a window, not an instant guess
let _fps = 0, _n = 0, _t0 = performance.now();
function tick(now) {
  _n++;
  if (now - _t0 >= 1000) { _fps = (_n * 1000) / (now - _t0); _n = 0; _t0 = now; }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);

window.__vm = {
  get fps() { return _fps; },                       // 1 s 滚动窗口
  get calls() { return renderer.info.render.calls; },
  get voxels() { return inst.count; },
};
```

验收脚本连续 3 次、每次间隔 1 秒读取 `fps` 并取平均。页面自报的值无法自证，所以无头帧率默认只记录、不阻断；真机验收时再加 `--enforce-fps`。

没有这个对象时，G3/G4 判为未通过，不允许"目测代替"。

## 色板比对

1. 参考帧跑 `palette.py` 得 5–7 个主色，写进 `spec.json` 的 `visual.palette`。
2. `verify_render.py --spec spec.json` 会从成品截图提取同数量主色，逐项算最近邻 ΔE。
3. 均值 > 10 说明打光或材质跑偏：先修光照，再修材质。没传 `--spec` 时 G5 记 `not_run`，不算通过。

ΔE 用 CIE76 近似即可：`sqrt((ΔL)^2 + (Δa)^2 + (Δb)^2)`，Lab 由 sRGB 转换。

## 帧率口径

- 无头 Chromium + SwiftShader 的数字只证明"代码没有明显卡顿"，不等于真机帧率。
- 真机验收要在目标设备上再跑一次；未跑就写"未在真机验证"。

## 什么时候可以放行

五道闸全绿 + 三张固定机位截图 + 未核实清单，才叫交付。缺一项就写"已写入，尚未验证"。
