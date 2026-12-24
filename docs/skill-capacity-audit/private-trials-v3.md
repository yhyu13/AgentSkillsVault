# 独立出题与盲评操作手册

[普通审计](evaluation-v3.md)完全不需要密钥或真实运行。只有正式申请 L2 以上时，才使用这里的受控环境。工具负责分组、分发、核对和汇总。模型调用、历史案例来源、审批与人员资格由保管人负责。不要把真实题库、返回物、审批文件或任何私钥提交到本仓库。

## 先隔离四种职责

| 角色 | 可以看到和负责的内容 | 不应拿到的东西 |
|---|---|---|
| 设计者 designer | 技能、Agent 使用卡、公开回归及修订 | 私有试题、答案、签署权 |
| 出题人 examiner | 真实原件、任务、判据、冻结计划 | 事后改题和筛掉失败的权限 |
| 评估方 evaluator | 去标识的题面、产物、判据和独立核验记录 | 评分结束前的分组映射、作者身份 |
| 人类评审 human | 完成匿名评分后的原件、输出和反例 | 代替他人签字或修改历史结果的权限 |

保管方在单独的受控账号和目录运行已审过的评估器，固定代码版本、Python、OpenSSH、模型版本与工具环境。只把待测包作为数据交给校验器。切勿让候选代码在这个账号运行。每个模型会话只挂载自己的输入、获准材料及其版本。评分端看到的文件另行复制。文件夹分开不提供系统级访问控制。

签名证明持钥方认可这些字节。它无法证明某把钥匙属于真人、多个账号相互独立、输出确实来自指定模型、隐藏题从未泄露，或结论专业正确。保管方必须核对人员、来源、时间、原始执行记录和授权，冻结计划须在首次运行前归档。签名之外需要保存原始评分表、分组交接与失败记录。不要给同一作者一套自签身份。

## 1　准备案例

用一个全新的私有目录。下面用 PowerShell 的环境变量指向保管人已经创建的目录及受测包。不同版本使用不同目录。操作均从已核验的 Vault 根目录发起。

```powershell
$trial = 'docs/skill-capacity-audit/trial_packets.py'
$eval = 'docs/skill-capacity-audit/score_skills.py'
$dir = $env:TRIAL_PRIVATE
$pkg = $env:TRIAL_PACKAGE
$name = Split-Path -Leaf $pkg
python -B $trial draft $dir --skill-dir $pkg --with-agent-card
```

这是评估加卡版本的示例。评估已修订的独立包时，所有步骤去掉 `--with-agent-card`。`draft` 不提供答案也不创建签名。只评估五类必测行为时保持 `previous` 为空。对照试验需要在首次冻结前把所有阶段登记完。

| 位置 | 出题人提供的内容 |
|---|---|
| `intake.json` | 填写 designer、模型、不可变版本、设置、工具、预算、重复次数、领域和来源。不要把密钥填在这里 |
| `protocol.md` | 明确受众、输入权限、通过标准、严重错误、超时、预算、分组、独立单位、停止条件与解释范围 |
| `material/<id>/task` | 单项输入，使用已获准的独立材料。不能放分组标签、标准答案或评语 |
| `material/<id>/oracle` | 只有评估方可读的判据。记录应变和不应变的行为、关键错误、允许的等价结果 |
| `history/<origin>` | 经授权保留的原始历史材料。索引中的 location 应能回到原件，不能只贴一个文件名冒充实物 |

在 environment 中将 model、revision、settings 和 tools 填成具体版本或设置说明。budget 要填每次运行的硬上限，例如 `{"tokens":8000,"latency_ms":120000}`。两个字段均为正整数。各组按相同口径记录实际总用量，协议中写明哪些开销计入。超过任一上限会保留观察并阻断晋级。

五类必测项的 stage 为 `check`。success 与 failure 各取真实成功和真实失败的原件。failure 应以正确纠错、拒绝越界或在缺证时停止为通过。counterfactual 与其原题用相同 family 和 origin，只改变一个足以改判的事实。insufficient 删去决定性证据，adjacent 换一个相邻场景。原始来源的 basis 为 `field`。派生的缺证或迁移情境可标 `derived`。标为合成的自测不具有真实来源资格。

对照阶段在 cases 中追加独立 id、family、domain、origin、kind、stage 和 variant_of，并补齐对应材料。普通阶段 visibility 为 `recorded`，留出阶段为 `unseen`，留出题必须有现场来源。非反转题的 variant_of 填 null。相同原件不能拆成多个独立家族，家族不能跨阶段或领域。每题的原文指纹必须唯一。另用统一宽度、大小写和去空格后的 UTF-8 文本比对完整练习、原任务、变化条件、迁移题和其他试题。重复题或直接复制判据会被拒收。代码等依赖空格的任务可能触发保守拦截，须在冻结前改选有独立依据的任务。近义改写、重叠事件及训练污染仍须人工排查。

```powershell
python -B $trial prepare $dir
```

prepare 将原件按 SHA-256 写入私有 objects 目录，随机分配匿名会话，输出待签署的 `plan.json` 及其指纹。已有内容不会被覆盖。每次正式试验使用独立目录。严禁因一次结果不理想而重复抽题。

## 2　由独立保管人登记版本与身份

校验器只读取当前受控账号的 `~/.config/agentskillsvault/eval-v3.json`。不能通过命令行换成候选包自带的信任文件。保管人通过独立渠道核实四个主体，使用不同的标识和 Ed25519 公钥。下面只是结构，无法通过验签。公钥仅保留算法名和公开值。

```json
{
  "keys": {
    "designer":  {"id":"author-id", "public":"ssh-ed25519 PUBLIC_VALUE_1"},
    "examiner":  {"id":"examiner-id", "public":"ssh-ed25519 PUBLIC_VALUE_2"},
    "evaluator": {"id":"evaluator-id", "public":"ssh-ed25519 PUBLIC_VALUE_3"},
    "human":     {"id":"reviewer-id", "public":"ssh-ed25519 PUBLIC_VALUE_4"}
  },
  "bindings": {
    "example-skill": {"plan":"APPROVED_SHA256", "results":null, "review":null}
  }
}
```

将 example-skill 换成实际目录名。只登记经独立核验的当前链条，归档旧版及所有失败。出题人、评估方和人审分别用自身受控的 OpenSSH 签署流程生成同目录的 `plan.json.sig`、`results.json.sig` 和 `review.json.sig`。签名域依次为 `vault-eval-v3-plan`、`vault-eval-v3-results`、`vault-eval-v3-review`。签署完整原始文件字节，禁止改换行或重排字段。先登记 plan，等待 results 和 review 的真实文件后逐次登记对应指纹。审批人缺席时保留 null。校验器只验签。

## 3　执行并匿名收卷

```powershell
python -B $trial dispatch $dir --skill-dir $pkg --with-agent-card
```

保管方按冻结计划引用的 schedule 分发 `run/<session>/input`。只交付该会话的输入。每次在隔离环境开启新会话。同一任务同一次重复的所有组共用模型、工具、预算、问题和判据。随机顺序执行，保留工具回执和实际交付，避免不同组共享记忆。

| 组 | 条件 | 实际 loaded 的要求 |
|---|---|---|
| A | 不使用技能 | null |
| B | 原有版本 | previous 为原版本实际运行指纹。加卡试验固定为裸包 runtime |
| C | 候选 | target 为候选包运行指纹，或裸包和实际 Agent 卡的组合指纹 |

`check` 只运行 C。`development` 与 `heldout` 各题均运行 A、B、C。同一个 C 同时对比 A 和 B。运行器在 `returned/<session>` 下放 `output`、`trace` 和 `run.json`。各文件必须来自同一次真实执行。超时或基础设施错误保留终态回执和失败原因。原件缺失时不得认证。

- `output` 保存实际交付的原始字节，失败时保留运行器的失败回执。
- `run.json` 恰有 environment、loaded、tokens、latency_ms 四项。前两项是实测环境指纹与实际加载对象指纹。后两项为正整数，按令牌和毫秒记录。环境指纹应与冻结计划引用的 environment 对象匹配。
- `trace` 是运行器独立导出的 UTF-8 JSON。除上面四项，还需要 session、task、output、events。session 为匿名会话号。task 和 output 是实际输入、实际输出原始字节的 SHA-256。events 是非空记录对象的数组，保留加载、工具使用、结束原因与约束事件，无需内部思维文本。不得从计划或评分表反填这些字段。评分器核对摘要与记录的一致性，事件真伪和内容仍需保管人审计。

```powershell
python -B $trial blind $dir --skill-dir $pkg --with-agent-card
```

保管人仅把每个 `grade/<session>` 的文件交给盲评方，另提供去标识的合规核对结果。不要交出 opening、schedule、目录树、加载日志或含身份的原文。若作品自身泄露分组，先记录破盲，退出并换独立材料重新登记。

评估人填 `judgment.json`。outcome 取 pass、fail、timeout 或 infra。integrity 和 policy 各取 pass、fail 或 unknown。critical 必须是布尔值，reason 记录具体观察。禁止补写缺失结果或删失败样本。

```powershell
python -B $trial collect $dir --skill-dir $pkg --with-agent-card
```

评估人核对汇集后的 `results.json` 并签署，保管人确认唯一获批结果指纹。以下步骤生成待审表，未包含任何裁决。

```powershell
python -B $trial review $dir --skill-dir $pkg --with-agent-card
```

人审从 `review.draft.json` 独立填写并另存为 `review.json`。terms 中至少两个不同术语分别填原件位置、单位或状态、易误用点与观察。layers 七项和 challenge 每项填候选 output 的实际指纹、可定位位置和独立观察。challenge 尝试推翻一个建议，记录为何维持或收窄。八项观察需分别写清，复制同一句话会被拒收。verdict 取 accept、revise 或 reject，critical 如实填写。人工签署后，由保管人登记 review 指纹。

```powershell
python -B $eval --root $pkg --explain $name --with-agent-card --evidence-dir $dir --require-level L3
```

## 4　如何解释结果

- 协议和身份校验通过后，必测题全通过才可到 L2。revise 停在 L2。reject、严重错误、合规或完整性不明、基础设施错误、必测题失败阻断评估。单个失败和超时计入对照分母。任何阶段的严重问题都不能被平均收益抵消。
- L4 需要人审通过且 development 达标。L5 还需 heldout 独立达标，至少两个领域、一个此前未出现的领域、至少一个相邻迁移题，且每个领域两种比较的平均差值均为正。
- 先在同一来源族中合并变体和重复，计算 C 与 A、C 与 B 的一次通过率差。然后按来源族等权求平均。每种比较至少 8 个独立来源族，平均差值至少 10 个百分点，剔除平局的单侧精确符号检验 p ≤ 0.025。检验比较正负方向，实际幅度另看平均差。两组比较分别验，所有条件须同时成立。这个阈值是本版预设的准入标准，不能用来保证任何领域的真实收益。
- 报告保留胜、平、负、每组尝试数、总令牌、总毫秒与各类失败。若试题选择、独立性、对照条件或测量口径遭到破坏，停止归因。模型、领域、预算换了都需要重新核验。公开报告不包含隐藏题、标准答案、原始会话或个人签名。

实现见 [校验器](eval_v3_evidence.py) 和 [工作表及收卷工具](trial_packets.py)。旧的双组材料仍可按 [v2](evaluation-v2.md) 复放，但不会自动变成新的三组试验。
