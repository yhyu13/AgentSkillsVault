# Role: Skill Maintainer

## Inputs
- docs/skill-consolidation/hub-catalog.json
- docs/skill-consolidation/hubs/
- SKILL/ tree
- scripts/build-skill-hubs.py

## Execution items
1. 审阅 22 hub 的叶子归类；修正明显错配（改 HUBS include/default_for 后重跑生成）。
2. 处理重复/重叠叶子（prototype 两份路径已表内区分；评估合并/改名）。
3. 补 game-server-go 或记录缺口原因。
4. 每次改动后重跑 build-skill-hubs.py、audit、unittest，并更新 hub-index.md。

## Done criteria
- 320/320 叶子覆盖，无 orphan/duplicate path。
- 列表 ≤7,200 chars，单条 description ≤280 chars。
- 变更原因、影响的叶子列表写入 HANDOFF.md。

## Output
- 更新后的 hub catalog + SKILL.md + 变更记录。
