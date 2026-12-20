---
name: linear-style-ui
description: 构建 Linear 风格的暗色 B 端界面（产品 UI 与极光玻璃两种方言）：设计令牌、90/1fr/420 应用外壳、渐变描边、磨砂面板、流光背景、进度条与微交互，并含 MasterGo/Figma 落地映射与可量化验收。Use when 用户要做 Linear 风格、暗色 SaaS、B 端后台、设计工具界面、磨砂玻璃面板、极光渐变官网，或要求把 Linear 视觉做成可交付的 HTML/Figma/PPT。
metadata:
  version: "1.1.0"
  license: "MIT"
  author: "Cindy"
---

# Linear 风格界面 · Linear-Style UI

Linear 的好看不是"暗色 + 紫色"，而是**用极少的材质层次，把信息密度做得很贵**。
本 skill 给你两样东西：一套可量化的令牌与配方，和一套能落地的实现路径（HTML / MasterGo / Figma）。

> 先读 `references/principles.md` 判断方言，再读 `references/tokens.md` 取数值。
> 要直接产出界面，从 `templates/tokens.css` + `templates/app-shell.html` 起步，不要从空白画布开始。

---

## 1. 先判断：两种方言，不能混着用

| 方言 | 用在哪 | 特征 | 失败信号 |
|---|---|---|---|
| **A. Product UI（Linear 本体）** | 数据密集的后台、看板、列表、设置页 | 近黑底、4 级表面阶梯、1px 发丝线、单一薰衣草紫、12–14px 紧排文字 | 到处磨砂、发光文字、2px 描边 |
| **B. Aurora / Glass（教程与官网）** | 落地页首屏、空状态、演示稿、产品发布页 | 渐变底、磨砂纹理、紫色光晕、玻璃卡片、缓慢流光 | 把它铺到表格和表单上，可读性立刻崩 |

**决策规则（经验阈值，非测量结论）**：一屏需要读超过约 30 个字或 3 列数据 → A；一屏只讲一个主张 → B。
混用时，B 只允许出现在 **hero、空状态、单个强调卡**，且面积不超过视口 40%。

## 2. 五条视觉公理

1. **暗场不是纯黑**：底色 #08090A 附近，比 #000 多一点点蓝，才显得是"材质"而不是"关屏"。
2. **层次靠透明度，不靠阴影**：白色 4%→6%→8%→10% 叠出表面，阴影只用于浮层（菜单、命令面板）。
3. **边缘靠发丝线**：1px、白 8%–40%，必要时单边；描边负责"切割"，不负责"装饰"。
4. **只留一个强调色**：薰衣草紫 #5E6AD2 只出现在主操作、选中态、进度、焦点环；一屏最多 3 组（导航、主操作、进度各算一组）。
5. **动效要"稳"**：UI 过渡 120–240ms，环境流光 18–24s；除 hero 外不允许持续运动。

## 3. 设计令牌（速查）

完整表与 CSS 变量见 `references/tokens.md` 和 `templates/tokens.css`。

```css
:root{
  --ls-bg:#08090a; --ls-s1:#0f1011; --ls-s2:#191a1b; --ls-s3:#202122; --ls-s4:#28282c;
  --ls-text:#f7f8f8; --ls-text-2:#8a8f98; --ls-text-3:#62666d;
  --ls-line:#23252a; --ls-line-2:#34343a; --ls-accent:#5e6ad2; --ls-accent-2:#7170ff; --ls-accent-3:#828fff;
  --ls-r-md:8px; --ls-r-lg:12px; --ls-r-xl:16px; --ls-r-2xl:20px;
  --ls-ease:cubic-bezier(.2,.8,.2,1);
}
```

| 用途 | 值 | 备注 |
|---|---|---|
| 页面底 | #08090A | 不用 #000 |
| 抬升表面 | #0F1011 → #202122 | 每级 +4–6 亮度，最多 4 级 |
| 正文 / 次级 / 元信息 | #F7F8F8 / #8A8F98 / #767B84 | 18.7 / 6.1 / 4.7 : 1；#62666D 仅装饰 |
| 发丝线 | #23252A；强调 #34343A | 教程玻璃版：rgba(255,255,255,.4) 单边 |
| 强调色 | #5E6AD2，交互 #7170FF，hover #828FFF | 只做一件事：指示"当前/主操作" |
| 圆角 | 4 / 6 / 8 / 12 / 16 / 20 | 卡片 8–12，面板 16–20，胶囊 999 |
| 间距 | 4 的倍数，常用 8/12/16/24/32 | 8px 网格 |
| 字号 | 12 / 13 / 14 / 16 / 20 / 32 | 正文 13–14，行高 1.5；标题字重 590 感（600） |

**表面阶梯校验**：相邻 ΔL* 2–5（实测 2.2 / 4.6 / 3.5 / 3.6）；<1.5 看不见，>8 像贴片。

## 4. 应用外壳：90 / 1fr / 420

教程里的黄金比例，适合 1280–1512 宽的桌面：

```text
┌──────┬──────────────────────────────┬─────────────┐
│ 90px │  主区（看板 / 列表 / 详情）   │  420px 侧栏  │
│ 图标栏│  最大内容宽 760–880           │  资料/日历    │
└──────┴──────────────────────────────┴─────────────┘
容器 1300×760 · 圆角 20 · 内边距 24/32
```

- 左栏只放 **logo + 5–7 个图标 + 底部设置**；选中态是 52×52 的 10% 白胶囊 + 渐变描边，不是整条高亮。
- 右栏放"人的信息"：头像 60、姓名/邮箱、通知、三枚 94×110 统计片、日历 372×430。
- 主区保持一个视觉主角：任务行或编辑区。标题 16/590，标签 12，元信息 12 且用 --ls-text-3。

## 5. 组件配方

| 组件 | 关键数值 | 易错点 |
|---|---|---|
| Logo 圆 | 54×54，紫底，白→白渐变描边走 100%→0%，层透明度 30% | 渐变描边要做成可复用样式，否则每个图标都要重调 |
| 图标栏选中 | 52×52，白 10%，复用渐变描边，图标 32 紫 | 先画胶囊再放图标，图层顺序错了会盖住 |
| 玻璃面板 | 白 5–6% 填充 + 白 12–14% 1px 边 + blur 20px | 面板内再叠玻璃 → 文字发灰，最多两层 |
| 统计片 | 94×110，r8，白 10%，数值 Roboto/等宽 20，标签白 50% | 数值与标签同色会失去层级 |
| 日历 | 372×430，r20，白 5%，边白 40%；选中日 32 圆紫，区间紫 20% | 区间条要垫在日期数字下，不要盖住 |
| 任务行 | 头像 30，标题 16，项目标签自动布局（上下 1 / 左右 8） | 标签用手动内边距，改文案就会破 |
| 进度条 | 轨道白 10%；填充白→紫 0→35%；1px 虚线 2/2 渐变描边；百分比自动布局钉右 | 虚线描边要用"渐变 + 虚线"，纯色会显脏 |
| 焦点环 | 0 0 0 1px #5E6AD2 + 0 0 0 4px rgba(94,106,210,.25) | 只改 outline 颜色在暗底上几乎看不见 |

## 6. 网页实现：四个必会片段

完整可运行示例：`templates/app-shell.html`；逐段解释：`references/web-recipe.md`。

**渐变发丝边**（圆角不破）：

```css
.glass{
  border:1px solid transparent; border-radius:16px;
  background:
    linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.03)) padding-box,
    linear-gradient(160deg,rgba(255,255,255,.28),rgba(255,255,255,.06) 40%,rgba(124,140,255,.25)) border-box;
  backdrop-filter:blur(20px) saturate(140%);
}
```

**噪点**（让暗色不"塑料"）：

```css
.noise::after{
  content:""; position:absolute; inset:0; pointer-events:none; opacity:.035;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E");
  mix-blend-mode:overlay;
}
```

**极光**（只动 transform，别动 filter）：

```css
.aurora{position:absolute;inset:-20%;filter:blur(80px);opacity:.5;pointer-events:none}
.aurora i{position:absolute;width:46%;aspect-ratio:1;border-radius:50%;
  background:radial-gradient(circle,#5e6ad2,transparent 65%);
  animation:drift 22s var(--ls-ease) infinite alternate}
@keyframes drift{to{transform:translate3d(18%,-12%,0) scale(1.15)}}
@media (prefers-reduced-motion:reduce){.aurora i{animation:none}}
```

**虚线渐变进度描边**：用 SVG 或两层 mask；CSS 版见 `references/web-recipe.md` 的 `progress-ring` 段。

## 7. MasterGo / Figma 落地映射

教程用 MasterGo，数值可 1:1 搬到 Figma。完整步骤与插件清单见 `references/design-tool-map.md`。

```text
R 矩形 / O 椭圆 / T 文本 / Shift+A 自动布局 / Ctrl+G 编组
尺寸 1300×760 · r20 · 居中对齐
填充：线性渐变（比底色亮一档）+ 图片填充（磨砂纹理，铺满，混合 8–12%）
描边：内部 1px，白 40%；单边用"描边位置"关掉其余三边
复用：描边右侧四点 → 创建样式；后续所有卡片引用同一 style
自动布局：选中文字+底 → Shift+A；内边距 上下1 / 左右8；进度条 70% 用"第二排第三"布局钉右
插件：IconPark（图标）/ Unsplash（头像）；导出 2x PNG 做验收截图
```

## 8. 动效预算

| 场景 | 时长 | 缓动 | 属性 |
|---|---|---|---|
| hover / 选中 | 120ms | ease-out | background, border-color, color |
| 面板展开 | 200–240ms | cubic-bezier(.2,.8,.2,1) | transform + opacity |
| 页面切换 | 280–320ms | 同上 | opacity, translateY(4px) |
| 极光漂移 | 18–24s | linear alternate | transform only |
| 数字滚动 | 400ms | ease-out | 只用于仪表盘，不用在表格 |

规则：**一屏同时运动的元素 ≤ 3 组**；除 hero 外不允许无限循环；`prefers-reduced-motion` 必须关闭环境动画。
细节见 `references/motion.md`。

## 9. 验收：能测的才算过

跑 `scripts/measure_tokens.py --check` 确认令牌未漂移；再跑 `scripts/check_linear_ui.py` 做静态体检（真实 token 对比度、粗描边、编码残留、模糊预算、reduced-motion 等）；再跑 `scripts/audit_layout.py` 在 1440/390 两种视口验证溢出、rail 显隐、分组线与 progressbar 语义。
人工核对 `references/qa.md` 的 12 条，其中 5 条硬门槛：

- 主文字 ≥ 7:1；次级、可点文字、元信息均 ≥ 4.5:1；#62666D 只做装饰/禁用。
- 一屏 backdrop blur ≤ 2 层、覆盖 ≤ 40% 视口；背景 `filter:blur` 光晕单独计 1 层。
- 所有边框 CSS 1px（Retina 交给渲染，不手写 0.5/1.5px），同一套线色令牌。
- 强调色 ≤ 3 组，且都表示"当前/主操作"。
- 键盘 Tab 能走完全流程，焦点环可见；hover 不承载唯一信息。

## 10. 反模式（看到就改）

- 纯黑 #000 + 纯白 #FFF：对比过硬，像终端而不是产品。
- 每个卡片都磨砂 + 发光：三条 blur 叠在一起，帧率与可读性一起掉。
- 2px 以上彩色描边：Linear 的精致来自 1px，不是描边粗细。
- 紫色铺满按钮、链接、图标、标签：强调色一旦无处不在，就没有强调。
- 正文 12px 以下、行高 1.3：暗底小字会糊成一片。
- 动画全部 500ms 以上：界面会显得"黏"。
- 用阴影代替表面阶梯：暗底上的阴影几乎不可见，只会显脏。

## 11. 交付流程

1. 读 `references/principles.md`，确认方言与页面类型。
2. 复制 `templates/tokens.css`，先搭 90/1fr/420 外壳。
3. 按第 5 节配方填组件；每加一个材质，问"它是不是在替信息说话"。
4. 用 `templates/app-shell.html` 对照真实渲染，截图自查。
5. 跑 `scripts/check_linear_ui.py`，再过 `references/qa.md`。
6. 需要设计稿时按 `references/design-tool-map.md` 1:1 还原；需要讲解时用 `references/pitch.md` 的叙事顺序。

## 12. 参考

- 视频拆解：`references/sources.md`（MasterGo 实操，1300×760 三段式）
- 令牌与取值依据：`references/tokens.md`
- 网页实现细节：`references/web-recipe.md`
- 设计工具映射：`references/design-tool-map.md`
- 动效：`references/motion.md`
- 验收：`references/qa.md`
- 讲解/PPT 叙事：`references/pitch.md`
