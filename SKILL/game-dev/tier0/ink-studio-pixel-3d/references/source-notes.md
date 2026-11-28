# 来源与证据

## 项目事实

- 仓库：`siliconjungle/shapeshift-labs-ink-studio`
- 许可证：MIT（GitHub API 与 LICENSE 一致）
- 版本：0.1.0，`private: true`
- 建仓：2026-11-16；stars 1,371（GitHub API，2026-11-28 抓取；同日评审复核为 1,380，属正常漂移）
- 快照：commit `8e4b878`；5,998 个文件；README 1,367 行；docs 642 个 Markdown；examples 473 个 JS（1,848 个文件）；cli 655 个 JS；help 971 行
- 依赖：Node 18+，零运行时依赖

## 视频主张与核对

源视频 BV1pk1EzxEYS，62.28 秒，480×852，2026-11-26 发布。

| 视频说法 | 实测 |
|---|---|
| 「一条安装命令装上」（原话） | 不成立：registry 404，只能 clone / 本地 / GitHub 安装 |
| 1200 多颗星 | 成立（抓取时 1,371） |
| 自带 7 个场景 | 成立 |
| 纯 CPU 出图 | 成立（无独显可渲） |
| Node 18+、零依赖 | 成立 |
| 浏览器 WebGL 实时 | 未验收 |

语音识别把「高斯点」「实体」「骰子」「果冻」「JavaScript」等词听错；本技能按仓库术语还原，属于推断。

## 本机测量

Windows 10 Pro 19045，Node v22.16.0，无 NVIDIA 显卡。

| 场景 | 分辨率 | 耗时 | 备注 |
|---|---|---|---|
| watcher | 900×620 | 2.52 s | 首次运行，含构建 |
| fat-fish | 900×624 | 0.42 s | 8,319 splats，150×104 画布 |
| cindy | 903×623 | 0.30 s | 10 色 |
| burn | 900×621 | 3.48 s | 树、石、火 |
| turn ×8 | 2400×840 | < 4 s | 八角度 |
| 本地 npm 安装 | — | 2.5 s | 软链接，仅 1 个包 |
| GitHub npm 安装 | — | 约 2 min | 拉整仓 |
| 冷启动到首图 | 900×620 | 5.9 s | 含启动 |

## 宿主测试

| 宿主 | 结果 | 证据 |
|---|---|---|
| Cindy | 通过 | 完整跑通鱼与 Cindy，含转台 |
| DeepSeek Harness | 未验证 | 桌面锁屏；UIA set_value 假成功，剪贴板与 SendToWindow 均 FOCUS_LOST |
| Kilo CLI 7.8.32 | 未验证 | gateway / DeepSeek 报 token invalid；Alibaba / ZAI 空回复 0 tokens；Kimi 无输出 |
| Kilo Code 扩展 | 未测 | 只有 GUI |

## A/B 评测（2026-11-28）

- 任务：红帽奶油柄蘑菇，柄上一圈真实切槽；主视 + 3/4 + 4 角度转台；最多 8 次渲染。
- 两组同一模型 `deepseek/deepseek-flash`、同一提示；处理组额外读本技能。盲评两次也是该模型，各自独立会话，只看去标签图。
- 处理组：8 次渲染，约 2 分钟（自报），12,164 splats，`hold + join('cut')`，槽口干净；菌盖顶部有补洞小台阶。
- 基线：8 次渲染，约 4 分钟（自报），10,448 splats，裸 `neg` torus，几何上切进去了但槽口锯齿、漂浮碎片。
- 盲评两次：第一次处理组 15/20、基线 13/20；等尺寸复评基线 16/20、处理组 14/20。两次都判处理组切槽结构 4、基线 2。完整分项见 `references/eval-log.md`。
- 原始图与分组映射：`C:/Users/yuhang/inkstudio-work-20261128/judge/eval1c`；命令与分项见 `references/eval-log.md`。

## 未验证清单

- WebGL 实时预览、tap / 物理交互、OBJ / glTF 导入。
- macOS / Linux。
- 大场景（> 50,000 splats）的耗时。
- 其他 Kilo provider 与 DSH 解锁后的注入。

## 交付证据

- 课件与报告：`C:\Git-repo-my\AIResearchVault\repo\AIGC\ink-studio-trial`
- 场景源码：`...\ink-studio-trial\scenes`
- 渲染图：`...\ink-studio-trial\renders`
- 报告：`...\ink-studio-trial\03-测试报告-Ink-Studio.html`
