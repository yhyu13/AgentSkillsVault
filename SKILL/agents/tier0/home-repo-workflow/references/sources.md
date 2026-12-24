# 来源与时间锚点

## Matt Pocock 的原始做法

《The Home Repo Pattern》提出一个版本化的会话入口、共享 Skill 与说明，以及指向业务仓库的导航。设置提示从只读盘点开始，经决策和迁移表确认后落地。FAQ 讨论缺少 checkout 时克隆、本地 worktree、按业务域逐步展开以及 monorepo 边界。[Matt Pocock，AI Hero](https://www.aihero.dev/the-home-repo-pattern)

## 五里墩茶社的复现

| B 站时间 | 内容 |
| --- | --- |
| 00:52–02:20 | 多仓共享规则的维护痛点，Home 的集中安排 |
| 02:20–03:29 | Pi 的 monorepo 例子与选择边界 |
| 03:29–07:03 | 在 Antigravity 配置 Home，以视频工具和博客仓库演示 |
| 07:03–08:17 | 业务相关 Skill 的接入 |
| 08:17–09:37 | 从小规模场景开始试用，视频作者的看法 |

时间采用视频公开章节。[原视频 BV14RyRzFE5v](https://www.bilibili.com/video/BV14RyRzFE5v/)

## 本 Skill 的实现

JSON 路由检查、Git 身份与路径判定、分仓回执和兼容性验证是可选落地实现。命令只查询本地信息和说明文件存在性。真正的迁移与跨仓协作仍以当次任务授权、仓库规范和验收为准。

