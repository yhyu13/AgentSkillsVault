# 图谱证据契约与交付模板

## 输出契约

| 对象 | 最低要求 | 不能证明的事 |
|---|---|---|
| graph.html | 非空 HTML，可交互入口存在 | 可能依赖 CDN；文件存在不等于离线可用或交互无脚本错误 |
| GRAPH_REPORT.md | 非空报告，与当前图一起重建 | 不能证明报告中的推断都有原文支持 |
| graph.json | 有 schema 版本、非空节点与边 | 不能证明项目覆盖完整 |
| 节点 | 唯一 ID，保留来源字段 | 社区或文件节点可能没有同一类来源 |
| 边 | source/target 指向真实节点，带置信标签；EXTRACTED 边必须有可验证来源 | INFERRED 也不替代人工阅读关键上下文 |
| 查询 | 保存命令、退出码、图路径与预算 | 0 只表示有答案，不表示答案充分 |

本技能的 `verify` 是结构与来源闸门；传 `--source-root` 时，它会检查节点和 EXTRACTED 边的 `source_file` 是否位于授权根、文件是否存在、`source_location` 是否在文件行数内，并对带 `_callable/_origin=ast` 的节点核对其名称是否出现在来源行附近；后者是启发式线索，不等同于 AST 定义级证明。视觉交互、语义覆盖和回答质量仍须分别抽查。0.9.129 的 README 只文档 `EXTRACTED/INFERRED`，但实际 `GRAPH_REPORT.md` 会统计 `AMBIGUOUS`。若存在此类边，统计中会出现 review_required；这些边需要回源，不应被当作直接事实。

## 来源回读

常见来源字段为 `source_file` 与 `source_location`，例如 `report.py`、`L1`。`build_graph.py` 会自动把授权根传给 verify，并把结果写入 `AUDIT_RECEIPT.json`；单独运行 verify 而不传 source root 只能证明“字段存在”，不能证明来源真实。回读时打开对应文件与行号，核对节点名称、关系类型和上下文。对 `INFERRED` 边，记录它由哪些直接边或解析步骤得到；找不到原文支持时，结论写成“图中推断”，不是“项目事实”。

## 交付记录模板

```markdown
# Graphify 构建记录

- 输入范围：
- 排除规则：
- 文件预算与实际文件数：
- CLI / 包版本：
- 语义后端：无 / 已确认的后端与模型
- 构建命令：
- 输出目录：
- schema_version：
- 节点 / 边 / 社区：
- EXTRACTED / INFERRED / AMBIGUOUS：
- 来源覆盖率：
- verify 结果：
- explain / path / query 样例与退出码：
- 已回读的源文件与行号：
- Token benchmark 的样本与方法：
- 未验证项：
```

## 反向测试的意义

`self_test.py` 会构造重复 ID、悬空端点、伪造来源、畸形节点/端点类型、无置信标签、无 schema、缺 HTML、未排除的 `.env` 与 `.env.*`、输出递归、文件预算超限和主目录输入。每个坏例都必须失败。若未来修改闸门，先确认坏例仍被拒绝，再运行真实样本。自写测试的全绿不能替代独立评审和真实数据抽查。
