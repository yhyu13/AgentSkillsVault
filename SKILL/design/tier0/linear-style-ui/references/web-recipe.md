# 网页实现手册

目标：用纯 CSS 复刻 Linear 的材质，不依赖 UI 库。所有片段在 Chrome/Edge/Safari 16+ 可用。

## 1. 应用外壳

```css
.shell{
  width:min(1300px, calc(100vw - 48px));
  height:min(760px, calc(100vh - 48px));
  margin:0 auto; position:relative; overflow:hidden;
  border-radius:20px;
  background:
    linear-gradient(180deg,#0d0e10 0%,#090a0b 60%,#0a0b0d 100%);
  box-shadow:0 0 0 1px rgba(255,255,255,.10), 0 40px 120px rgba(0,0,0,.6);
  display:grid; grid-template-columns:90px minmax(0,1fr) 420px;
}
@media (max-width:1100px){ .shell{grid-template-columns:72px minmax(0,1fr)} .rail-right{display:none} }
@media (max-width:720px){ .shell{grid-template-columns:1fr; height:auto} .rail-left{display:none} }
```

要点：
- 容器本身承担圆角与 1px 外描边（box-shadow 0 0 0 1px），不要在子元素重复。
- `overflow:hidden` 让内部光晕与噪点不溢出圆角。
- 中间列用 `minmax(0,1fr)`，否则长文本会把网格撑破。

## 2. 玻璃面板（方言 B）

```css
.glass{
  position:relative; border-radius:16px; border:1px solid transparent;
  background:
    linear-gradient(180deg,rgba(255,255,255,.065),rgba(255,255,255,.028)) padding-box,
    linear-gradient(150deg,rgba(255,255,255,.30),rgba(255,255,255,.05) 45%,rgba(124,140,255,.22)) border-box;
  -webkit-backdrop-filter:blur(20px) saturate(140%);
  backdrop-filter:blur(20px) saturate(140%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.10), 0 24px 60px rgba(0,0,0,.35);
}
.glass::after{
  content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
  background:radial-gradient(120% 80% at 20% 0%, rgba(124,140,255,.12), transparent 55%);
}
```

**为什么双背景**：padding-box 画填充，border-box 画 1px 渐变边；`border:1px solid transparent` 让边透明，渐变从缝里透出来，圆角不会被切。

**性能坑**：`backdrop-filter` 会创建包含块，内部 `position:fixed` 会失效；嵌套玻璃会让模糊叠加。一屏最多两层。

## 3. 噪点

```css
.grain{position:absolute; inset:0; pointer-events:none; opacity:.04; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='140'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='140' height='140' filter='url(%23n)'/%3E%3C/svg%3E");
}
```

用 `mix-blend-mode:overlay` 而不是 `soft-light`：暗底上 overlay 的颗粒更清晰；opacity 3–4% 足够，超过 6% 会像脏屏。

## 4. 极光背景

```css
.aurora{position:absolute; inset:-25%; overflow:hidden; pointer-events:none; filter:blur(90px); opacity:.55}
.aurora span{position:absolute; display:block; border-radius:50%; will-change:transform}
.aurora .a1{width:44%; aspect-ratio:1; left:8%; top:6%; background:radial-gradient(circle at 40% 40%,#5e6ad2,transparent 62%); animation:drift1 22s ease-in-out infinite alternate}
.aurora .a2{width:38%; aspect-ratio:1; right:6%; top:18%; background:radial-gradient(circle at 55% 45%,#8b5cf6,transparent 62%); animation:drift2 26s ease-in-out infinite alternate}
.aurora .a3{width:30%; aspect-ratio:1; left:42%; bottom:-8%; background:radial-gradient(circle at 50% 50%,#22d3ee,transparent 60%); opacity:.5; animation:drift1 30s ease-in-out infinite alternate-reverse}
@keyframes drift1{to{transform:translate3d(14%,-10%,0) scale(1.12)}}
@keyframes drift2{to{transform:translate3d(-12%,8%,0) scale(1.08)}}
@media (prefers-reduced-motion:reduce){.aurora span{animation:none}}
```

只动 transform，blur 放在父层一次算完；不要给每个光斑单独加 blur，否则每帧重新做高斯。

## 5. 图标栏与选中胶囊

```css
.rail{display:flex; flex-direction:column; align-items:center; gap:12px; padding:20px 0;
  background:linear-gradient(180deg,rgba(255,255,255,.03),rgba(255,255,255,.012));
  border-right:1px solid rgba(255,255,255,.10)}
.logo{width:54px;height:54px;border-radius:50%;background:linear-gradient(150deg,#6d5efc,#5e6ad2);
  display:grid;place-items:center;color:#fff;font-weight:700;font-size:22px;
  box-shadow:0 0 0 1px rgba(255,255,255,.35), 0 0 0 5px rgba(255,255,255,.04);}
.rail button{width:52px;height:52px;border-radius:14px;display:grid;place-items:center;
  color:#8a8f98;background:transparent;border:1px solid transparent;
  transition:background .12s var(--ls-ease),color .12s var(--ls-ease),box-shadow .12s var(--ls-ease)}
.rail button:hover{background:rgba(255,255,255,.06);color:#c9ccd1}
.rail button[aria-current="page"]{
  color:#7c8cff;background:rgba(255,255,255,.10);
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.22), 0 0 24px rgba(94,106,210,.18)}
```

用 `aria-current` 而不是 class，选中态天然只有一个。

## 6. 统计片

```css
.stat{width:94px;height:110px;border-radius:8px;background:rgba(255,255,255,.10);
  border:1px solid rgba(255,255,255,.10);padding:12px;display:flex;flex-direction:column;justify-content:flex-end}
.stat .num{font-size:20px;font-weight:600;color:#f7f8f8;font-variant-numeric:tabular-nums}
.stat .label{font-size:11px;color:rgba(255,255,255,.5);margin-top:4px}
```

数值用 tabular-nums，三片并排时小数点才会对齐。

## 7. 日历

```css
.cal{width:100%;border-radius:20px;background:rgba(255,255,255,.05);
  border:1px solid rgba(255,255,255,.14);padding:18px}
.cal-grid{display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
.day{height:32px;display:grid;place-items:center;font-size:12px;color:#b9bcc2;border-radius:999px;position:relative}
.day.muted{color:#62666d}
.day.selected{background:#5e6ad2;color:#fff}
.day.in-range::before{content:"";position:absolute;inset:4px -2px;background:rgba(94,106,210,.20);z-index:-1}
```

区间高亮用 `::before` 垫底，不要用外框；否则相邻日期的圆角会互相咬。

## 8. 任务行

```css
.task{display:grid;grid-template-columns:30px minmax(0,1fr) auto;gap:12px;align-items:center;
  padding:14px 16px;border-radius:12px;border:1px solid transparent;
  transition:background .12s var(--ls-ease),border-color .12s var(--ls-ease)}
.task:hover{background:rgba(255,255,255,.035);border-color:rgba(255,255,255,.06)}
.task .title{font-size:16px;font-weight:550;color:#f7f8f8;letter-spacing:-.01em}
.tag{display:inline-flex;align-items:center;height:22px;padding:1px 8px;border-radius:6px;
  background:rgba(255,255,255,.06);color:#9aa0a8;font-size:12px}
```

标签高度 22、内边距 1/8 对应教程的自动布局参数（上下 1 / 左右 8）。

## 9. 进度条（含虚线渐变描边）

**结构**：

```html
<div class="progress" role="progressbar" aria-valuenow="70" aria-valuemin="0" aria-valuemax="100">
  <div class="progress-track"><div class="progress-fill" style="--p:70%"></div></div>
  <span class="progress-num">70%</span>
</div>
```

```css
.progress{display:flex;align-items:center;gap:12px}
.progress-track{position:relative;flex:1;height:10px;border-radius:999px;background:rgba(255,255,255,.10);overflow:hidden}
.progress-fill{position:absolute;inset:0 auto 0 0;width:var(--p);border-radius:inherit;
  background:linear-gradient(90deg,rgba(255,255,255,.05),rgba(124,140,255,.55))}
.progress-track::after{content:"";position:absolute;inset:0;border-radius:inherit;
  border:1px dashed rgba(255,255,255,.35);
  -webkit-mask:linear-gradient(90deg,transparent,#000 30%,#000);
  mask:linear-gradient(90deg,transparent,#000 30%,#000)}
.progress-num{font-size:12px;color:#8a8f98;min-width:38px;text-align:right;font-variant-numeric:tabular-nums}
```

**渐变虚线边的关键**：先用 `border:1px dashed` 画虚线，再用 `mask` 让左侧淡出；这样比"渐变 border"更稳，且不会破圆角。
需要真正的渐变虚线颜色时，用 SVG：

```html
<svg class="ring" viewBox="0 0 200 10" preserveAspectRatio="none">
  <defs><linearGradient id="g"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>
  <rect x=".5" y=".5" width="199" height="9" rx="4.5" fill="none" stroke="url(#g)" stroke-width="1" stroke-dasharray="2 2"/>
</svg>
```

## 10. 命令面板

```css
.cmd{position:fixed;left:50%;top:18%;transform:translateX(-50%) translateY(-6px);
  width:min(560px,92vw);border-radius:14px;background:rgba(20,21,22,.86);
  border:1px solid rgba(255,255,255,.12);box-shadow:0 24px 64px rgba(0,0,0,.55);
  backdrop-filter:blur(20px);opacity:0;pointer-events:none;
  transition:opacity .18s var(--ls-ease),transform .18s var(--ls-ease)}
.cmd[data-open="true"]{opacity:1;pointer-events:auto;transform:translateX(-50%) translateY(0)}
```

`position:fixed` 的元素不要放进任何 `backdrop-filter` 容器，否则会以该容器为包含块。

## 11. 焦点环

```css
:where(button,a,input,textarea,[tabindex]):focus-visible{
  outline:1px solid #7c8cff; outline-offset:2px;
  box-shadow:0 0 0 4px rgba(94,106,210,.25);
}
```

暗底上单靠 outline 不够，必须叠加一层柔光。不要全局 `outline:none`。

## 12. 响应式

| 断点 | 变化 |
|---|---|
| ≤1100px | 右栏收起为抽屉；左栏 72 |
| ≤720px | 单列；隐藏左栏（示例不做底部 Tab）；容器圆角 0 |
| ≥1600px | 容器可放大到 1440×860，但保持 90/1fr/420 比例 |

移动端不要保留磨砂：低端 GPU 直接关 `backdrop-filter`，用 6% 实色替代。

## 13. 性能与可访问性

- 动画只改 `transform` / `opacity`；不要动画 `filter`、`box-shadow`。
- 长列表用 `content-visibility:auto`；每行 `contain:layout paint`。
- `backdrop-filter` 区域加 `contain:paint`，避免整页重绘。
- 正文 ≥7:1；说明文字用 `#8A8F98`（6.1:1），元信息用 `#767B84`（4.68:1）；`#62666D` 只做装饰。
- 所有图标按钮要有 `aria-label`；进度条要有 `role="progressbar"`。
- 尊重 `prefers-reduced-motion`，同时关闭噪点动画（如果有）。

## 14. Tailwind 映射（可选）

| 令牌 | Tailwind 任意值 |
|---|---|
| --ls-bg | `bg-[#08090A]` |
| --ls-s1 | `bg-[#0F1011]` |
| --ls-s2 | `bg-[#191A1B]` |
| 发丝线 | `border border-white/10` |
| 玻璃 | `bg-white/[.06] backdrop-blur-xl border border-white/[.14]` |
| 强调 | `bg-[#5E6AD2] hover:bg-[#7C8CFF]` |
| 胶囊 | `rounded-full` |
| 焦点 | `focus-visible:outline focus-visible:outline-1 focus-visible:outline-[#7C8CFF]` |
