# 例子与最小演练

本目录的东西都能离线运行，只依赖 Python 3.10+ 标准库（本机在 Python 3.13 上实测）。Linux 上若命令名是 `python3`，把示例里的 `python` 换成 `python3`。

| 文件 | 用途 |
|---|---|
| `designs/good.json` | 可执行的正例：四个任务、每项带 `verification`、共享记忆规则、五个必选闸门 + 两个推荐闸门、单写者、传感器 |
| `designs/bad-group-chat.json` | 反例：把群聊/Slack 当介质与事实源、缺验收契约、预算为 0、缺闸门、审计不是哈希链 |
| `designs/bad-no-evidence.json` | 反例：有账本但缺验收契约与 `verification`、`done_when` 含糊、审计无哈希链、预算总和超上限、缺必选闸门 |
| `walkthrough.py` | 用 `scripts/ledger.py` 实跑一遍认领→执行→记忆→预算闸门→完成→核验 |

## 1. 检查设计

```bash
python scripts/check_design.py examples/designs/good.json
python scripts/check_design.py examples/designs/bad-group-chat.json
python scripts/check_design.py examples/designs/bad-no-evidence.json
```

- 正例退出码 0，只有一条 `hybrid_mode` warning（提示写清哪些决定走拍板）。
- 群聊反例退出码 1，报告 `chat_medium`、`missing_gate`、`missing_verification`、`vague_done_when`、`audit_log_hash_chain` 等错误。
- 无验收反例退出码 1，报告 `missing_verification`、`vague_done_when`、`audit_log_hash_chain`、`budget_sum_exceeds_total`、`missing_gate` 等错误。

脚本内部已把 stdout/stderr 设为 UTF-8。Windows 旧控制台若仍显示乱码，请在终端先执行 `chcp 65001` 或使用 Windows Terminal（`PYTHONIOENCODING` 不能改变终端代码页）。

## 2. 跑最小演练

```bash
python examples/walkthrough.py
```

它会在临时目录里初始化账本（使用 `LEDGER_TEST_CLOCK=1` 测试时钟，让租约时间可重复），模拟三个 Agent 的协作：

1. A 认领 T1；B 同时认领同一任务被拒（exit 3）。
2. A 完成 T1，写入 commit 证据。
3. B 认领依赖 T1 的 T2，先记用量，再带证据完成。
4. B 提议一条共享记忆，B 自己验证被拒（exit 2）；A 验证成功。
5. C 认领 T3，记录用量时超额被拒（exit 5）；负责人 `decide --gate budget_overrun ... --extra-tokens 500` 后，C 用 `--gate-ref <id>` 重试成功并完成。
6. `verify` 校验哈希链、状态与用量不变量、闸门记录，退出码 0。

## 3. 在自己的项目里开始

把 `templates/coordination-contract.md` 复制到项目中填写，或直接写一份 `design.json`（字段说明见 `references/design-rubric.md`），然后：

```bash
python scripts/check_design.py path/to/your-design.json
python scripts/ledger.py init --db .coord/ledger.sqlite --policy templates/policy.json
python scripts/ledger.py add-task --db .coord/ledger.sqlite --id T1 --title "冻结接口契约" --done-when "contracts/payments.md 提交且三方确认" --budget 10000
python scripts/ledger.py claim --db .coord/ledger.sqlite --task T1 --agent agent-a --lease 300
python scripts/ledger.py complete --db .coord/ledger.sqlite --task T1 --agent agent-a --evidence "commit:abc123; tests:pass"
python scripts/ledger.py verify --db .coord/ledger.sqlite
```

数据库文件是本地单文件（SQLite）；多机协作需换成事务型数据库或工单系统，并保留相同的 CAS/租约/证据/审计规则。`--now` 是测试钩子，只在 `LEDGER_TEST_CLOCK=1` 时可用，生产命令不要带它。
