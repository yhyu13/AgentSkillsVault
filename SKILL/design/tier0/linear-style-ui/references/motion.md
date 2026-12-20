# 动效规范

Linear 的动效像"机械表"：短、准、可预期。目标不是炫技，而是让状态变化被看见。

## 1. 时长与缓动

| 类型 | 时长 | 缓动 | 说明 |
|---|---|---|---|
| 颜色/边框反馈 | 120ms | ease-out | hover、选中、focus |
| 位移/缩放 | 180ms | cubic-bezier(.2,.8,.2,1) | 按钮按下、卡片抬起 |
| 面板/抽屉 | 220–240ms | cubic-bezier(.16,1,.3,1) | 命令面板、侧栏 |
| 页面切换 | 280–320ms | 同上 | 只做 opacity + 4px 位移 |
| 环境流光 | 18–24s | ease-in-out alternate | 仅 hero |

超过 320ms 的 UI 动效会被感知为"慢"；低于 100ms 又像没动。120–240 是甜区。

## 2. 什么该动

- **状态确认**：hover 提亮、选中胶囊、按钮按下 0.98 缩放。
- **空间关系**：面板从触发点方向展开（transform-origin 跟随）。
- **进度**：进度条宽度 400ms ease-out；数字用 tabular-nums 直接跳，不做滚动（表格里滚动会晕）。
- **焦点**：焦点环 120ms 淡入，不要闪烁。

## 3. 什么不该动

- 表格行逐个飞入。
- 文字逐字打字机（除非 hero 主张）。
- 背景持续旋转/呼吸（除 hero 光斑）。
- 滚动视差（B 端不需要）。
- 数字从 0 跳到 70% 的长时间滚动（超过 600ms 会烦）。

## 4. 编排

一个面板打开，最多三段：

1. 遮罩 opacity 0→1（120ms）
2. 面板 opacity + translateY(6px)→0（180ms，延迟 30ms）
3. 内容 stagger 20ms/项，最多 5 项

超过三段就是在表演。

## 5. 实现

```css
:root{--ls-ease:cubic-bezier(.2,.8,.2,1);--ls-ease-out:cubic-bezier(.16,1,.3,1)}
.btn{transition:background .12s var(--ls-ease),transform .12s var(--ls-ease)}
.btn:active{transform:scale(.98)}
.panel{transition:opacity .2s var(--ls-ease),transform .2s var(--ls-ease)}
.panel[hidden]{opacity:0;transform:translateY(6px)}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.001ms!important;animation-iteration-count:1!important;transition-duration:.001ms!important}
}
```

## 6. 验收

- 录屏 10 秒，逐帧看：有没有 >320ms 的 UI 过渡。
- 开启系统"减少动态效果"，确认无持续动画。
- 在 60Hz 屏幕上用 Performance 面板看：动画期间无 layout/paint 峰值。
- 一屏同时运动元素 ≤3 组。
