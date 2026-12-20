# Role: Harness Integrator

## Inputs
- docs/skill-consolidation/rollout.md
- docs/skill-consolidation/preview-store/
- %USERPROFILE%\.agents\skills

## Execution items
1. 在任何移动前导出当前 store 文件名清单并备份。
2. 只移动已批准归档的目录到 archive 目录。
3. 安装 22 个 hub 到主 store（install-skill-hubs.py 或 install-scope mode=hubs + sync）。
4. 处理外部 128 个目录：按产品负责人选择保留/归档。
5. 接入每轮 hub/leaf 选择日志（遥测字段：turn_id, hub, leaf, timestamp）。

## Done criteria
- verify-skill-hubs.py --strict 通过（严格 22）或输出批准的 partial 状态。
- 可一键回滚（把 archive 移回并移除 hub）。
- 遥测能回答“每个 hub/leaf 被打开几次”。

## Output
- 安装记录、回滚步骤、遥测样例。
