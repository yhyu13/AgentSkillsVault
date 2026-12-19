# 对接角色文件夹

本文件夹把这次 skill 聚合改造拆成四个可交接角色。每个文件包含：输入、执行项、完成标准、交付物。

| 角色 | 对接人/执行者 | 责任 |
|---|---|---|
| product-owner | YuHang | 批准范围与破坏性 cutover |
| skill-maintainer | 后续 Agent（skill 维护会话） | 维护 22 hub 路由与叶子归类 |
| harness-integrator | 后续 Agent（安装/宿主接入会话） | 执行预览/正式安装与遥测 |
| qa-reviewer | 后续 Agent（验收会话） | 跑测试、路由评测、审查证据 |

入口文档：../PRODUCT-MANUAL.md、../TECHNICAL-MANUAL.md、../HANDOFF.md、../rollout.md。
