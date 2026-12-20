# 集成配方

所有配方都假设已经跑过 `audit`，并接受或修掉了警告。命令示例中的 `btn` 是示例前缀，按项目改名。

## 1. 纯 HTML/CSS

```bash
python scripts/galaxy.py extract --repo <galaxy> \
  --file Buttons/0x-Sarthak_hungry-penguin-30.html \
  --out ./src/ui/cta --prefix btn --strict \
  --accept-warn focus-style-missing,reduced-motion-missing --json
```

在页面中：

```html
<link rel="stylesheet" href="./src/ui/cta/component.css">
<!-- 把 component.html 的内容放到需要的位置，保留 btn-scope 包裹层 -->
```

`component.html` 与 `component.css` 已同步把 `.cta` 改成 `.btn-cta`，把所有规则（含类型选择器 `figure`/`body`/`:root` 与 `@keyframes` 名）收进 `.btn-scope`，并生成 `<div class="btn-scope">` 包裹层；不要删除它。组件无根规则时 `component.css` 会写 `.btn-scope{display: contents}` 保持布局透明；有 `body{background;display}` 等根规则时包裹层是真实块级画布。`NOTICE.txt` 一起留在仓库或 THIRD_PARTY_NOTICES。

## 2. React / Next.js

1. 先 `extract`（纯 CSS 组件带前缀）；CSS 文件直接 `import './cta/component.css'`，它会带上 `.btn-scope` 的布局规则。
2. 把 `component.html` 转成 JSX：`class` → `className`、`for` → `htmlFor`、自闭合标签补 `/`；包裹层用 `className="btn-scope"`，`display:contents` 由 `component.css` 提供，无需内联 style。
3. 含 `<script>` 的组件（快照中为 0，但别假设永远为 0）不要直接塞 JSX；把行为改写成 `useEffect` 与事件处理器，并重新审计。

```jsx
import './cta/component.css';

export function Cta() {
  return (
    <div className="btn-scope">
      <button className="btn-cta">
        <span>Contact Us</span>
        <svg viewBox="0 0 13 10" height="10" width="15" aria-hidden="true">
          <path d="M1,5 L11,5" />
          <polyline points="8 1 12 5 8 9" />
        </svg>
      </button>
    </div>
  );
}
```

## 3. Vue 3

- 模板放 `<template>`，`class` 保留；CSS 放非 scoped 的 `<style>`（前缀 + scope 包裹层已隔离），或 `<style scoped>` 并配合 `:deep()`。
- `v-html` 注入的内容拿不到 `data-v-*`，`<style scoped>` 对它无效；必须用非 scoped 样式 + scope 包裹层，且只用于已审计、无脚本的片段。
- 表单控件用 `v-model` 绑定时，保留原有 `name`/`id` 并保证每个控件有 `<label for>`。

## 4. Tailwind

tailwind 组件的类名是工具类，**不要加前缀**：

```bash
python scripts/galaxy.py extract --repo <galaxy> \
  --file Buttons/0x3ther_afraid-eagle-38.html \
  --out ./src/ui/social-buttons --json
```

- 宿主必须已有 Tailwind 构建、content 扫描路径覆盖新文件，并支持 `hover:`、`focus:`、`dark:`、`motion-reduce:` 变体。
- 预览可临时加 `--with-tailwind-cdn`；生产不要引 CDN。
- `extract.json` 中 `tech: "tailwind"` 与 `warnings` 里的 `requires-tailwind-build` 表示这不是自包含 CSS。
- mixed 组件同时有 `<style>` 和 Tailwind 类：不加前缀，确认两层样式都生效，必要时把 `<style>` 中的规则迁到宿主 CSS；注意不加前缀时 `component.css` 按原样输出，仍可能带全局选择器/关键帧，需人工隔离。
- 纯 CSS 组件被误判为 mixed 时（组件自己定义了 `.block`/`.flex` 等短类名通常不会误判，因为分类器会排除 `<style>` 中定义过的类名），人工确认后可 `--tech css --force-tech`（只写 `--tech` 会被拒绝），`extract.json` 会记录 `tech_override: true` 与未解决的 `requires-tailwind-build` 警告。

## 5. 无障碍补丁模板

### 可访问名称

```html
<button type="button" aria-label="关闭对话框">×</button>
<label for="email-1">邮箱</label>
<input id="email-1" type="email" aria-describedby="email-hint">
```

### 键盘焦点

```css
.btn-scope .btn-cta:focus-visible {
  outline: 3px solid #7c9cff;
  outline-offset: 3px;
}
```

不要用 `outline: none` 且不补替代焦点样式。

### 减弱动效

审计只认非空、非注释的 `@media (prefers-reduced-motion: reduce)` 块；空块和 `no-preference` 都不算降级。按组件实际动效写：

```css
@media (prefers-reduced-motion: reduce) {
  .btn-scope .btn-cta,
  .btn-scope .btn-cta::before,
  .btn-scope .btn-cta svg {
    transition: none !important;
    animation: none !important;
  }
}
```

无限动画（loader、glitch）必须真的停住或改为静态状态。

### 外部资源

- `<img src="https://...">`：下载到本地，记录来源与许可（若来自第三方图库需单独核对），补 `alt`（装饰图用 `alt=""`）。
- Google Fonts `@import`/`<link>`：换成本地字体或系统字体栈；无法本地化时在交付说明写明网络依赖。
- `url(https://...)` 背景图：同上，优先本地化。

## 6. 颜色与暗色模式

- Galaxy 组件常写死颜色；接入设计系统时把主色、圆角、阴影、过渡时长抽成 CSS 变量。
- 暗色模式别只反相：检查边框与文字对比度，保留可见的 `:focus-visible`。
- 对比度、表格/窄屏换行、触控目标尺寸不在静态审计里，必须在真实页面复核。
