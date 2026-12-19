---
name: graphify-knowledge-graph
description: Build and verify source-linked knowledge graphs from an authorized folder with the official Graphify CLI. Use when code, docs, PDFs, images or video should become a queryable graph with graph.html, GRAPH_REPORT.md and graph.json, or when an existing graph needs explain/path/query, source verification, scope checks or a token benchmark. Not for vector-RAG implementation, unrelated Graphviz diagrams, or registering global assistant integrations without an explicit request.
metadata:
  version: "1.0.0"
  category: knowledge-vault
  official_package: graphifyy
  verified_cli: "0.9.129"
  entry: scripts/build_graph.py
---

# Graphify Knowledge Graph

把已授权目录变成可查询、可回源的知识图谱。官方 Graphify 负责 AST、语义提取、聚类、图输出与查询；本技能补上目录边界、无后端试跑、结构验收、证据使用和消耗测量。不要把本技能的补充闸门写成官方承诺。

## 先分清三件事

1. **安装 CLI**：官方 PyPI 包是 `graphifyy`，双 y；命令仍是 `graphify`。基础包只保证代码 AST，PDF、视频、Office 分别需要官方 extras。优先隔离环境，不装名字相似的非官方包。
2. **注册宿主集成**：`graphify install` 会写宿主配置。只有用户明确要求注册到 Claude Code、Codex 或其他宿主时才执行；装 CLI 不等于授权修改宿主。
3. **构建与查询图谱**：可直接用 `graphify extract`、`cluster-only`、`explain`、`path`、`query`，不必为了跑一次构建修改全局配置。

代码 AST 解析在本地完成。文档、PDF 和图片的语义提取可能使用助手模型或配置的后端；视频/音频的转录与语义路径在官方 README 不同段落中描述不一致，敏感媒体必须按当前版本核实。“本地优先”不等于所有输入都离线。不要索要或打印 API key，不要自动选择付费后端。

## 主流程

以下命令从本技能目录运行；在其他目录运行时，把 `scripts/` 换成已加载技能的真实脚本路径。

### 1. 一个入口完成审计、构建与验收

```powershell
python scripts/build_graph.py --root "<authorized-root>" --code-only
# graphify 不在 PATH 时：加 --graphify <path>，或设置 GRAPHIFY_BIN
```

`build_graph.py` 先执行目录审计，把审计清单冻结到临时快照，仅让 CLI 处理该快照；随后运行 `extract --no-cluster`、`cluster-only --no-label`，三件套验收通过后先重算原目录清单与哈希，全部一致才把 staging 目录整体换入原目录并写 `graphify-out/AUDIT_RECEIPT.json`；复制拒绝输出目录解析到其他位置，并在独立 staging 目录生成完整三件套与回执后整目录事务换入。验收失败只写根目录的 `graphify-build-failure.json`，不创建或改写 `graphify-out`；下次成功时清理该失败标记。回执只对 scope 实际审计通过的普通文件计算构建前/后哈希；被 ignore、默认排除或符号链接的内容不读取。两种文件清单或哈希不一致即判定输入在构建期间变化并使验收失败。回执还绑定 CLI 版本、后端、输出统计与时间。只有走这个入口，才能声称“审计结果约束了本次构建”；单独运行 `graphify_gate.py scope` 或 `verify` 只是检查组件，不能证明构建来源。

只处理用户授权的目录。默认排除依赖、版本控制、虚拟环境、构建缓存和 `graphify-out`。出现 `.env`、`.env.*`、私钥或其他 secret-like 文件时，把它加入 `.graphifyignore` 或换更窄目录；不要读取内容来“确认是不是密钥”。不要直接对用户主目录或盘根建图。文件预算默认 5000，超出时先缩小范围。

### 2. 用最小代码样本验证 CLI

```powershell
python scripts/build_graph.py --root examples/mini-repo --code-only
```

`--code-only` 只做本地 AST，不需要 API key；入口会补跑 `cluster-only --no-label`，得到三件套且不为社区命名调用 LLM。不要手动给 `cluster-only` 加 `--no-viz`，否则 `graph.html` 会被有意跳过，三件套验收应失败。仓库内附带的是已验收的示例快照；命令成功后会用当前 CLI 重新生成。

### 3. 构建真实目录

先做代码优先试跑，确认范围、输出和查询符合预期。需要文档与图片语义提取时，必须得到用户对后端、模型、费用和数据边界的授权，再显式开启：

```powershell
python scripts/build_graph.py --root "<authorized-root>" --allow-semantic --backend <name> --model <name>
```

默认模式强制 `--code-only`；没有 `--code-only` 或 `--allow-semantic` 会以退出码 2 拒绝。`--allow-semantic` 还必须提供显式 `--backend`，避免环境里的 API key 触发自动外发。不要替用户配置凭据。官方 README 对视频/音频是否本地转录与语义外发的描述存在段落差异；处理敏感视频前以当前版本配置和实测为准，不要承诺全离线。

### 4. 独立重验已有输出

```powershell
python scripts/graphify_gate.py verify "<authorized-root>/graphify-out" --source-root "<authorized-root>"
```

这一步检查非空 `graph.html`、`GRAPH_REPORT.md`、`graph.json`；图根要有 `graph.schema_version`；节点 ID 唯一；边端点存在；每条边带 `EXTRACTED`、`INFERRED` 或 `AMBIGUOUS` 标签；至少部分节点有来源指针。`AMBIGUOUS` 不等于已通过事实核验。该命令只验结构，不证明目录审计或构建来源。交互网页可能从 CDN 加载图形库，因此“构建无需语义后端”不等于“网页查看完全离线”。

### 5. 带具体问题查询，并回读原文

```powershell
graphify explain "build_report()" --graph "<authorized-root>/graphify-out/graph.json"
graphify path "main_main" "report_build_report" --graph "<authorized-root>/graphify-out/graph.json"
graphify query "How does main build a report?" --graph "<authorized-root>/graphify-out/graph.json" --budget 300
```

`explain` 看一个节点，`path` 看关系路径，`query` 取问题相关子图。`path` 的整体置信度由最弱一跳决定。名称有歧义时官方命令返回退出码 3 并列出候选，改用完整节点 ID；没有匹配返回 4。不要把这两种业务结果写成安装崩溃；查询命令没有 `--force`，它不是修复歧义的开关。

## 证据与交付

- 把图当关系索引，不当真理数据库。`EXTRACTED` 也要能定位来源；`INFERRED` 必须标明推断；关键结论回读 `source_file` 与 `source_location`。
- 星标、版本、语言数量、benchmark 都带抓取日期、CLI 版本和样本范围。原片或 README 的数字不是永久属性。
- 不宣称固定 Token 节省比例。先固定问题、语料、模型、查询深度与计数器，再比较原始阅读和图查询；可用 `graphify benchmark` 作单项证据，但不能外推。
- 交付至少包含：目录范围、排除项、CLI 版本、构建命令、节点/边/标签统计、查询样例、回源结果、未验证项。
- `query`、`path`、`explain` 默认把时间、问题文本、语料、返回节点数和耗时写入 `~/.cache/graphify-queries.log`。处理敏感问题时先在当前命令环境设置 `GRAPHIFY_QUERY_LOG_DISABLE=1`，或明确告知用户日志落点。
- 原片提到的 Obsidian 是可选导出，不是默认三件套；需要时用 `graphify export obsidian`，并单独验收导出目录。

详细步骤与故障边界见 [references/workflow.md](references/workflow.md)，证据报告模板见 [references/evidence.md](references/evidence.md)。

## 自测

```powershell
python scripts/self_test.py
```

自测包含有效图、重复节点、未知端点、缺失置信标签、缺失 schema、缺失三件套、敏感文件排除、`.env.*` 变体、输出递归排除、文件预算和过宽目录。通过自测只证明闸门能识别这些缺陷，不证明某个真实项目的语义关系都正确。
