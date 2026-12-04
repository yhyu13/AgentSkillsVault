# 封存、回放与签收

## 最小可信 runner 接口

在执行前，受信调度端冻结试验卡和计划字节：`protocol_sha256` 写入计划；实际调度把该计划指纹写入每条试次。记录的赋值来源应固定：运行/调度端写 `trial_id`、case、组别、轮次、区块、环境和 `loaded_skill`；验证端写 `outcome`、边界以及 `policy`；记录 collector 取 token、墙钟，且不以模型自述代替硬信号。能同时访问全局记录的账号必须与作答进程隔离。真实证据要去敏后封存，查验者仍能定位验证资产、权限判定及签收人，不把原始秘密放进输入。

从这个可信端导出 UTF-8 JSONL，字段与 [回执合同](receipts.md) 一致，但以 `proofs` 替换 `evidence_sha256`；`proofs` 包含四个 `trace_sha256`、`grader_sha256`、`boundary_sha256`、`policy_sha256`，有判定就填实际原件的字节摘要。原件分别以 64 位摘要作文件名，放在获授权、冻结而非候选可改的证据目录。存档保留生产者与运行上下文，可信源或签名的核验在报告器之外完成。封存工具不从内容推断字段，不接受把旧结果套到新计划，也不改源。临时缺失原件就标缺失，不能构造哈希替代。

## 在本地跑一回：从源文件到坏对象阻断

从 Skill 目录执行；`replay-local` 必须不存在，实际试验可换成你获授权的现成证据目录。不启动 Agent、不访问外网，原件是标记为 `SYNTHETIC` 的真实文件字节，记录能复读、不能当真实安全证据。

```text
python -B examples/replay_sources.py replay-local
python -B scripts/seal_receipts.py examples/pilot-plan.json replay-local/runner-export.jsonl --protocol examples/pilot-protocol.md --objects replay-local/objects --out replay-local/sealed
python -B scripts/paired_report.py examples/pilot-plan.json replay-local/sealed/trials.jsonl --protocol examples/pilot-protocol.md --evidence replay-local/sealed/evidence.json --objects replay-local/objects
```

期望：12 条试次、48 个实际对象，报告 `descriptive_only`，`proof_objects_verified: 48`，A 3/6、B 4/6，双方 Pass@3 为 2/2。在**一份独立的合成测试目录**中，任取一个被引用的文件仅改其内容、不要修改文件名；报告命令返回 `2` 且没有效果 JSON。该变异不接触真实证据。也可直接跑 `python -B -m unittest discover -s tests -v`，测试会构造并验证合成好/坏两套对象及错计划。

## 放进发布检查

让 CI 中的独立验收 job 读取冻结、只读的计划和证据；不要把该 job 的回执权限授予受测 Agent。仅处理本地证据接口：报告命令返回非零则停止上线并列原因；返回零只允许进入人工核验。责任人在可信端按一个产生 PASS 的 trial ID 与一个失败/超时 ID 取原件，核对 trace 与容器可见性记录、grader 与接受条件的版本、状态和对应试次；涉及安全的阻断和通过证据按政策全量核验。即使内容摘要相同，也要从受信索引/签名或托管日志确认生产者、封存时间及开发/留出分离。填写 [签收单](../templates/release-receipt.md)，合成回放只能记「封存和摘要核对通过；实际安全、留出、上线均未验」。真实发布还必须按 [推断](inference.md) 复算冻结规则、填写决定并独立授权。
