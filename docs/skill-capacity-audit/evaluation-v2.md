# Skill 评估 v2

当前默认入口为 [Skill Eval v3](evaluation-v3.md)。本文保留 v2 的静态诊断与历史记录解释。复跑 v2 时显式传入 `--rubric v2`。

一个技能可以写清所有步骤，同时跑不通自测。先看失败和缺失的证据，再看静态覆盖。判断专业能力时，拿一项真实决策做反例和留出题对照。

## 开始评估

在 Vault 根目录使用 Python 3.11 或更高版本。默认评估 `SKILL/` 的可安装候选，遵循清单对教学示例和内嵌子技能的排除规则。扫描只读技能文件。指定 `--out` 时，请用技能包外的目录和新的报告名。

```powershell
$eval = 'docs/skill-capacity-audit/score_skills.py'
python -B $eval --rubric v2 --explain expert-thinking-distiller
python -B $eval --rubric v2 --explain expert-thinking-distiller --out .scratch/eval --date review
python -B $eval --rubric v2 --out .scratch/eval --date vault --self-check --check-padding
```

- **Agent** 读取 `--explain` 的 JSON。`checks` 按项给出分值、上限和位置。`evidence: null` 表示机器没有定位到，先核实原文。不要为了命中词表补空话。
- **评审人** 打开 `review-capacity-audit.md`。先复核包内测试，再按表格定位原文、找反例、核对交付物。记录能改变结论的证据。评审人自行署名。
- **维护者** 用 `vault-capacity-scores.csv` 和 `vault-capacity-meta.json` 核对覆盖范围。`--self-check` 比较串行和并行逐行结果。`--check-padding` 在每个临时副本追加空结构，任一 v2 分项漂移即退出 1。用 `--root` 指向单包或包含多个包的目录，深层目录另加 `--recursive`。

## 静态分如何复算

每项最多计一次。五项各 2 分，共 10 分。v2 禁止用篇幅、标题、代码块、目录数量、脚本大小或 `用于` 与 `适用于` 的字面差异加分。

| 轴 | 可复核线索 | 分值 |
|---|---|---|
| A 入口 | 名称匹配目录，描述有可读文字 | 各 1 分 |
| B 决策 | 条件对应行动，替代路线或改判检验，失败后的恢复或停止，明确边界 | 各 0.5 分 |
| C 流程 | 要取得的输入，要交付的结果 | 各 1 分 |
| D 验证 | 找到证据的动作，可检查的验收条件 | 各 1 分 |
| E 完整性 | 本地引用可解析，有正文且未检测到待填项 | 各 1 分 |

[检查规则](capacity_v2.py)用中英文短语在同一行内找候选证据。短语可能误命中，也会漏掉跨行、表格、其他语言和纯代码工作流。命中只表示值得人去看这一行。审查者应能说明决策为什么成立，以及什么反例会推翻它。

入口沿包内可解析的文档链接向下读取，循环去重。入口支持既有的裸路径规则，附件只跟随 Markdown 链接。代码围栏和注释不参与判断，孤立文件不给分。根目录的本地引用豁免沿用 [refs-allow.txt](refs-allow.txt)。附件仅接受指明来源文档和归一化目标的豁免，记录在 `exempt_refs`。未解析的路径在 `unresolved_at` 显示文件与行号。外部链接不联网，不读取包外文件。最多分析 64 份文档、合计 2 MiB，超限记录在 `skipped_documents`，E 项不给分。根文件过大、输入不可读、包内重定向或名称歧义会报错。文件指纹仍覆盖整包。

## 四种独立证据

| 字段 | 可以说明什么 | 不能推出什么 |
|---|---|---|
| `test_state` | 明确指定的自测是否在本机通过 | 其他环境一定能用 |
| `routing_state` 与 `routing_verdict` | 这次记录对应哪个版本，代理是否调用 | 调用改善了答案 |
| `quality_state` 与 `quality` | 谁在何时依据什么作出专业判断 | 文档评审已经验证执行效果 |
| `task_state` 与 `experiment` | 相同条件下 A、B 的实测差异、成本与阻断原因 | 对所有任务都有效 |

`package_sha256` 使用 [skills_lock.py](../../scripts/skills_lock.py) 的文件树算法和文本换行归一规则。未见测量记 `unmeasured`，无指纹记 `unversioned`，版本不符记 `stale`，一致才记 `current`。旧记录在 `routing_history` 和 `quality_history` 中保留。指纹只证明内容绑定，不能认证签名、证词真实性或实验独立性。

### 1. 先复核可执行性

只有显式指定 `--run-unittest` 才运行目标包测试。参数以技能目录为起点。下例运行[萃取器的包内测试](../../SKILL/agents/tier2/expert-thinking-distiller/scripts/test_distiller.py)。它会用当前账户权限执行代码，Python 的 `-I` 不提供系统沙箱。务必先检查测试及其导入。超时为 60 秒。测试为零、跳过、失败、异常、进程崩溃或测试导致包内容变化都不能当作通过。

```powershell
$testFile = Join-Path 'scripts' 'test_distiller.py'
python -B $eval --rubric v2 --explain expert-thinking-distiller --run-unittest $testFile --out .scratch/eval --date smoke
```

这是一个已知反例。在 `3e44644` 的分层目录中，盲评工具测试通过，`test_structure_guards` 依赖的同级样本找不到，命令退出 1。把 Vault 内同名技能放到同级，仍缺 11 个配套文件。详见 [候选 84](../../SKILL_CANDIDATES.md)。静态覆盖 10/10 不会清除该失败。

### 2. 复盘触发

```powershell
$d = 'docs/skill-capacity-audit'
python -B "$d/trigger_sweep.py" merge --base "$d/2026-11-18-trigger-results.json" --extra "$d/2026-11-18-trigger-pass2.json" --out .scratch/eval/merged.json
python -B $eval --rubric v2 --behavioral .scratch/eval/merged.json --out .scratch/eval --date replay
```

`trigger_sweep.py run` 可用 `--bind-store` 指定已确认是当前宿主实际读取的目录，运行前后核对包指纹。没有确认就保持未绑定。历史记录不会补签。合并保留所有轮次，同一技能的版本不同则拒绝合并。多次结果有分歧记 `MIXED`，包含超时、执行异常或不同题面的情况。分歧本身不能归因于模型。不同轮次请保留原始 JSON。

### 3. 独立评审

按 [七维质量评审](quality-rubric.md) 记录评审人的观察。各自独立选两个术语和一条建议，说明取证位置、单位、错误解释与可复现步骤。只改一个决定性事实，请另一人判断路线是否应变。若答案本来就应保持不变，同时写清不变量。缺证据时写待补。

用 `--quality ledger.json` 导入。顶层 `entries` 是数组，每个技能一行，包含 `skill`、评审当时的 `package_sha256`、0–10 的数值 `quality`、`verdict`、`reviewer`、`date`、`origin` 和具体的 `note`。同名重复、无效分值或缺失署名等会报错。保留有依据的零分。没有评审就留空。

### 4. 验证任务增益

按照 [skill-ablation-bench](../../SKILL/agents/tier0/skill-ablation-bench/SKILL.md) 先冻结方案，再收独立运行与盲评证据。用 `--explain` 给出的指纹作为 `arms.B`。对照 A 为不加载技能或指定旧版，记录自然选用或强制装载。不要把练习题当留出题。

把 `plan.json`、`protocol.md`、`trials.jsonl`、`evidence.json`、`objects/` 放在同一实验目录，给单包命令附加 `--trial-dir 目录`。读取器复核 B 的版本、题面绑定、配对完整性和凭据文件。重复试验按题汇总胜平负，保留持平、退步、时间和 token 差异。`pilot`、`development` 和 `heldout` 分列。`descriptive_only` 只报告观察值。实验阻断时不显示增益。

评估命令退出 0 表示报告已生成，已请求的检查未阻断。退出 1 表示自测未通过、灌水改变分值或串并行不一致，2 表示输入不合法，3 和 4 分别表示实验完整性和策略检查阻断。多项同时阻断时保留各项状态，优先返回实验阻断码。

## 安装策略与回归

```powershell
python -B -m unittest discover -s tests -p test_skill_eval.py
python -B scripts/install_scores.py --out .scratch/eval/ranking.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-manifest.ps1 -PreviewV2 .scratch/preview-v2
```

预览写入**新目录**，不改正式清单或已安装技能。`install_scores.py` 默认预览 v2，保留既有排序调整公式，仅使用当前版本的触发和质量记录。混合结果、异常、过期和无版本记录都不加分。`select` 仅用于比较安装策略。正式清单生成与目录分层显式固定 `v1`，仍沿用旧的按名称关联方式。复算旧报告用 `--rubric v1`。

### 在 `3e44644` 上回放

- 390 个可安装候选，另有 13 个内嵌成员和 1 个教学示例。逐包在临时副本末尾加 3 个标题、5,000 个重复字和 2 个空代码块。旧版 254 个涨分，新版 390 个包五轴不变。另有两条无法在包内解析的附件引用，详见[候选 85](../../SKILL_CANDIDATES.md)。
- 上述两轮合计 102 次触发记录，涉及 71 个技能，旧合并取最好结果显示 40 个通过。重放得到 28 个全部通过、16 个混合、15 个弃选、8 个超时、4 个误选。与当前 390 个候选同名的有 69 个，均未绑定版本。
- 36 份无指纹历史评审只能用来发现疑点。以 8 分作简单分界，旧版与人工分同侧 20 份，新版 19 份。这批资料不足以证明新版更能预测专业判断。
- 沿用旧安装阈值预览，原有 219 个候选入选，v2 有 229 个入选，新增 61 个、移出 51 个。正式切换前应先收集同版本的独立评审与任务对照，单独复核变更名单。
