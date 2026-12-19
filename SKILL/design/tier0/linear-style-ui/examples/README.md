# 示例

## app-shell.html

一个可直接打开的 Linear 风格应用外壳，包含：

- 90 / 1fr / 420 三段式
- 左栏 54px logo、5 个导航图标、52px 选中胶囊
- 主区 6 条任务、项目标签、渐变虚线进度条
- 右栏 60px 头像、三枚 94×110 统计片、372 宽日历、选中区间

文件自包含：无外部字体、无图片请求，断网可渲染。

## 前置条件

- Python 3.9+
- `pip install playwright`，再执行 `playwright install chromium`
- 截图脚本会强制 `prefers-reduced-motion: reduce`，并等待字体与图片加载完成，避免环境光斑落在不同帧。

## 截图

| 文件 | 视口 | 说明 |
|---|---|---|
| app-shell-1440.png | 1440×900 @2x | 桌面验收图 |
| app-shell-390.png | 390×844 @2x | 移动端降级（单列、无 blur） |

## 复现

```bash
python scripts/render_preview.py templates/app-shell.html examples/app-shell-1440.png --w 1440 --h 900 --scale 2
python scripts/render_preview.py templates/app-shell.html examples/app-shell-390.png --w 390 --h 844 --scale 2
python scripts/check_linear_ui.py templates/app-shell.html
python scripts/audit_layout.py templates/app-shell.html
```

## 人工验收

12 条人工门槛的实际结论、Tab 实测与阴影计数口径见 `examples/manual-qa.md`。

## 实测结果

- 渲染尺寸：shell 1300×760，居中于 1440×900；无子元素溢出。
- 移动端：390 宽下单列，内容高约 913（页面滚动），左栏隐藏，横向溢出 0。
- 静态体检：0 fail / 0 warn（3 条 info：纯白提示、10–11px 微标签、阴影数量）。
- 检查器回归：8/8 用例通过（含低对比、粗边框、编码选择器、编码文本、三层 blur、9px 字号、硬编码低对比）。
