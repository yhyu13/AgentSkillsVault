# Graphify 可复用工作流与实测边界

## 1. 来源与版本口径

本技能从 B 站 `BV1wv1WziEw9` 的短片提炼主题，并以 `Graphify-Labs/graphify` 默认分支 `v8` 的 README 和本地 CLI 实测校正。证据快照的提交为 `464e551a0dea57f821965c5b2085ab0aa99dfc53`，抓取日期为 2026-12-12。实测 PyPI 包与 CLI 为 `graphifyy 0.9.129`。这些值用于复现本次交付，不应写成未来版本的固定接口。

原片说 Graphify 能读取代码、PDF、Markdown、截图、图表和白板照片，提取概念与关系，输出交互网页并支持节点点击、搜索和社区筛选。官方 README 与 CLI 还支持文档、图片、视频、SQL schema 和多种导出。官方 Privacy 段称视频/音频由本地 faster-whisper 转录，概述段却称视频也走语义模型；本技能把这条冲突列为未决边界。原片提到 Obsidian；当前默认三件套仍是 `graph.html`、`GRAPH_REPORT.md`、`graph.json`，Obsidian 由 `graphify export obsidian` 单独生成。

## 2. 安装：隔离、认包、不擅自注册宿主

官方包名是 `graphifyy`，双 y；其他 `graphify*` 包不能因名字相似就当作官方。基础安装只保证代码 AST；PDF、Office、视频分别用 `graphifyy[pdf]`、`graphifyy[office]`、`graphifyy[video]` extras。Windows 实测使用项目内虚拟环境：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: graphifyy
# 需要 PDF / Office / 视频时：pip install "graphifyy[pdf,office,video]"
.\.venv\Scripts\graphify.exe --version
```

`--only-binary=:all:` 是本次 Windows/Python 3.13 的可复用排障措施：普通 pip 安装在依赖解析阶段长时间消耗 CPU，限定 wheel 后安装完成。它不是 Graphify 的长期强制参数；在新平台先按官方推荐用 uv/pipx，遇到源码构建或依赖回溯再采用并记录原因。

`graphify install`、`graphify codex install`、`graphify claude install` 会修改宿主配置，部分平台还写 hook。构建图不需要先注册这些集成。只有用户明确要求“安装到某宿主”时才执行对应命令，并在回执中列出实际写入位置。不要运行 `uninstall --purge`，它会连输出目录一起删除。

## 3. 范围审计：在模型看到文件之前完成

先写授权根目录与输出目录，再运行：

```powershell
python scripts/graphify_gate.py scope "<authorized-root>" --output "graphify-out" --max-files 5000
```

闸门做四类事情：拒绝盘根和用户主目录；跳过依赖、虚拟环境、缓存、版本控制与旧输出；发现未排除的 `.env`、私钥、凭据文件就失败；限制文件总数。它只报告文件名和统计，不读取敏感文件内容。

`.graphifyignore` 示例：

```gitignore
.env
.env.*
*.pem
*.key
node_modules/
.venv/
dist/
build/
graphify-out/
```

本技能的 scope 闸门支持字面路径与 fnmatch 风格通配，不支持否定规则；遇到 `!` 会直接失败，不假装理解完整 gitignore 语义。官方 Graphify 另有自身 ignore 规则，不能用本闸门替代官方文档，也不能因为官方会忽略某些文件就跳过前置审计。单独运行 scope 只是检查组件；实际构建必须走 build_graph.py，才能把审计、构建和验收绑定在同一回执中。

曾实测一个回归：路径规范化用 `lstrip("./")` 会把 `.env` 的前导点删掉，使敏感文件漏检。修复方式是只在字符串确实以 `./` 开头时移除这两个字符，并用反向测试锁住。这一例说明“支持 ignore 文件”必须靠敏感文件名样例验收，不能只测普通目录。

## 4. 无后端最小试跑

`examples/mini-repo` 有三个 Python 文件：`main.py` 调用 `load_config` 和 `build_report`，`config.py` 提供配置，`report.py` 生成标题。它不包含文档或媒体，适合验证 AST 链路：

```powershell
python scripts/build_graph.py --root examples/mini-repo --code-only
```

包装入口先执行目录审计并取得实际文件清单；审计通过后只对该清单计算输入树哈希，把清单复制成冻结临时快照，并让 `--version`、`extract --no-cluster --code-only`、`cluster-only --no-label` 全部作用于快照。结构验收后先重算原目录清单与哈希；只有前后一致才把 staging 目录整体换入正式 `graphify-out`。输出目录解析到预期路径之外时拒绝发布；整组三件套与回执先写入独立 staging，再通过目录 rename 事务换入，失败会恢复旧目录。失败时只写 `graphify-build-failure.json`，不创建或改写正式 `graphify-out`；成功时删除旧失败标记。结果写入 `AUDIT_RECEIPT.json`。本次实测得到 6 个节点、9 条边和 2 个社区；6 个来源文件均通过存在性与行号校验，9 条边均为 `EXTRACTED`。收据记录输入树哈希、CLI 版本、审计统计和输出统计。

如果只手动跑 `extract --code-only`，它先写 `graph.json`，不会得到完整三件套；再跑 `cluster-only --no-label` 才生成 `GRAPH_REPORT.md` 与 `graph.html`。单独跑 `scope` 或 `verify` 也不能证明构建来源，只有 `build_graph.py` 把三者串起来。

## 5. 真实项目构建与更新

代码优先或完全离线试跑时，走同一个入口：

```powershell
python scripts/build_graph.py --root "<authorized-root>" --code-only
```

需要文档与图片语义提取时，先确认用户已授权后端、模型、费用和数据边界，再显式开启：

```powershell
python scripts/build_graph.py --root "<authorized-root>" --allow-semantic --backend <name> --model <name>
```

默认模式强制 `--code-only`。没有 `--code-only` 或 `--allow-semantic` 时以退出码 2 拒绝；`--allow-semantic` 还必须有显式 `--backend`，防止环境 API key 触发自动后端选择。不要在对话里索要 key，不要自动把材料发往外部模型。`--mode deep` 会更积极地产生 `INFERRED` 边，属于更激进的推断模式，不应作为默认质量升级。

官方 Privacy 段称视频/音频由本地 faster-whisper 转录，但 README 概述又写视频需要语义模型；同一份材料存在段落冲突。处理敏感媒体时，以当前 CLI 配置、可选依赖和实测网络行为为准，不写“视频一定离线”或“视频一定外发”。

交互网页从 CDN 加载图形库，`--code-only` 只保证构建阶段不需要语义后端，不保证页面在断网环境下可交互。离线验收要么保留依赖缓存，要么明确记录页面存在网络依赖。

代码变化后可用 `graphify update "<authorized-root>"` 做本地 AST 增量更新。官方说明 `--force` 会在重构删除代码后允许较少节点覆盖旧图；它不是“修复一切”的开关。先检查节点差异与删除原因，再决定是否使用。

## 6. 查询：把业务退出码与故障分开

`explain "build_report()"` 在本次样本中返回 `report.py L1`、所在社区和 3 条连接。`query` 返回与问题相关的节点和边，并在结果超出预算时解释图为何不继续丢边。`path "main()" "load_config()"` 曾因 `main()` 同时匹配文件与函数而返回退出码 3；改用 `main_main` 和 `config_load_config` 后得到一条 `calls [EXTRACTED]` 路径。

`query`、`path`、`explain` 默认写查询日志到 `~/.cache/graphify-queries.log`，包含问题文本与返回统计；敏感问题先设置 `GRAPHIFY_QUERY_LOG_DISABLE=1`。因此调用方要区分：0 是有答案；3 是名称歧义，应展示候选并改用完整 ID；4 是没有匹配，应改写问题或检查图覆盖；其他非零才继续排查安装、参数或运行故障。不要为追求“命令全绿”隐藏歧义结果。

推荐查询顺序：

1. 加入陌生项目：先读 `GRAPH_REPORT.md` 的枢纽和社区，再 `explain` 核心节点。
2. 修改共享组件：用 `path` 或 `affected` 找依赖与影响范围，再回读关键源文件。
3. 调查 bug：用 `query` 取子图，保留遍历深度与预算，沿 `EXTRACTED` 边定位入口和存储。
4. 恢复历史决策：查 `# NOTE:`、`# WHY:`、ADR/RFC 节点；若关系是 `INFERRED`，必须找到原始决策文字。

## 7. Token 与质量测量

原片声称图查询比直接读原文件省 Token，但没有给模型、问题、语料和计数器，不能据此写固定节省比例。官方 CLI 提供 `graphify benchmark [graph.json]`。本次只在 3 文件玩具样本上执行过 `graphify benchmark`；样本与原始输出留在交付验证目录，不随技能包分发，因此不把单次数字写成通用收益。

要形成可复用结论，至少固定：同一输入快照、同一问题集合、同一模型与预算、同一查询深度、同一 Token 计数器。分别保存原始阅读与图查询的输入、输出、缓存和总消耗。若只看返回字符数或一次对话的估算，不足以证明节省。图构建本身的 AST、语义提取、社区命名成本也要单列，不能把建图成本藏起来只算查询。

## 8. 交付与重建

建议交付一张简短清单：授权根目录、排除项、文件数、CLI 版本、完整构建命令、输出路径、schema 版本、节点/边/社区数、三类置信标签数量、来源覆盖率、实际查询与退出码、回读文件行号、未验证项。保留 `graphify-out`，否则无法复验查询。

版本升级后重新运行 `--version`、最小样本和 verify；不要假设旧版字段名永久不变。本闸门接受 `links` 或 `edges`，接受几种常见来源字段与置信字段，但仍要求真实 schema 版本。若官方格式改变，应更新闸门与自测，而不是放宽到“JSON 能打开就算通过”。
