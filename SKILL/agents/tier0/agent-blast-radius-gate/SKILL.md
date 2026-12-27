---
name: agent-blast-radius-gate
description: 给 AI Agent 的每个改动算爆破半径档位（GREEN/YELLOW/RED），按档位决定谁来审、审多深，并把每次纠错压进类型、lint、规则文件、人审四层。Use when 你要决定哪些改动可以自动合并、要设计审阅分级、发现 Agent 老犯同一个错、要给 Agent 扩自主权，或要检查多 bot 共享一台机器的凭据边界。不用于 判断某个改动的爆炸半径里藏着什么、要用真跑代码证明一个安全事实（走 ds-blast-radius）、设计多 bot 的岗位与权限表（走 ai-coworker-factory）、判断单个 Agent 单次交付能否信任（走 pstack-trust-ladder）、具体某个 PR 的修复与合并（走 ds-ship / ds-pr）。
version: "2026.11.21"
license: MIT
---

# 改动定档：爆破半径 × 审查深度

一个 Agent 能不能自己合并，不该靠你当时的心情，也不该靠它说「测试全过了」。
这个技能把它变成两个可核的量：**这次改动能炸多大（爆破半径）**，以及**谁必须看它一眼（审查深度）**。
然后处理第三个问题：**同一个纠正为什么会出现第二次**——答案通常是它一直停在「靠人看」这一层。

立场一句话：**人退到只当主厨，bot 当经理不当打字员；控制写进环境，而不是写进嘱咐。**

## 什么时候用，什么时候不用

| 你手上的活 | 用不用 |
|---|---|
| 要给一批改动定「谁能自动合并、谁必须人看」 | 用 |
| 已经在跑 agent 提 PR，但说不清哪些能直接合 | 用 |
| 发现 agent 老在同一个地方犯错，每次都是你去改 | 用 |
| 要给 agent 加权限、加自动化，先算边界 | 用 |
| 多个 bot 共用一台机器 / 一套 key，要检查缺口 | 用 |
| 只是想快点把这件事做完 | 不用，直接派活 |
| 想知道某次修改到底能炸到哪些系统、并用真跑代码证明 | 不用，走 `ds-blast-radius`（它查的是依赖与影响面，不是审查分级） |
| 要设计岗位、汇报线、工单流、多 bot 组织 | 不用，走 `ai-coworker-factory` |
| 要判断某一次交付该不该信 | 不用，走 `pstack-trust-ladder` |
| 要修一个具体 PR、追 CI、合并 | 不用，走 `ds-ship` / `ds-pr` |
| 没有代码库、没有 CI、没有可跑的测试 | 先补可观察性，这套只能给出愿望 |

**产出物是三份能被人复核的东西**：改动卡（档位 + 理由 + proof）、审查策略（档位→深度）、
纠错账本（每条约纠正落在哪一层）。不是一份更长的规则文档。

## 安装位置

三个脚本不在你的项目里，在技能的安装目录。先设一次：

```bash
# 技能库根，然后拼上这个技能的目录名 agent-blast-radius-gate
S="$HOME/.agents"
S="$S/skills/agent-blast-radius-gate"      # git-bash / macOS / Linux
# PowerShell: $S = Join-Path $env:YH_KB_SKILLS "SKILL\agents\tier0\agent-blast-radius-gate" # base: $env:YH_KB_SKILLS
```

约定：**卡片与账本放你的项目**（`my-cards/`），**脚本从 `$S` 调**。下文两处路径按这个规则写。

## 五个词先对齐

| 词 | 含义 | 怎么核 |
|---|---|---|
| 爆破半径 | 这次改动能影响多远：碰了认证、支付、迁移、公共接口，还是只改了一段文档 | `scripts/blast_radius.py` 算分 |
| 审查深度 | 谁必须看：`HUMAN` / `AI-L1` / `AI-L2` / `AI-L3` | 由档位与 flags 推出，写在改动卡上 |
| proof | agent 自证工作正常的那份东西：验收测试、复现步骤、fuzz 结果 | 缺 proof 直接按 RED，不参与算分 |
| 四层阶梯 | 一条要求能落在 `code` / `static` / `prose` / `human` 四层中的哪一层 | `scripts/correction_ladder.py` 判 |
| 自己的电脑 | 每个 worker 有自己的机器、自己的上下文、自己的 kill switch | `scripts/env_isolation_check.py` 查 |

`AI-L1` 到 `AI-L3` 是审查深度，不是模型等级：数字越大，机器兜得越多，人看得越少。

## 三档 × 四级

| 档位 | 典型改动 | 审查深度 | 能自动合并吗 | 需要的 proof |
|---|---|---|---|---|
| `GREEN` | 文档、注释、测试自身、带测试的小改 | `AI-L3` | 能。开 PR，跑完自动测试 + fuzz，**1 小时无人反对**再合 | 测试通过；fuzz 无新失败 |
| `YELLOW` | 业务逻辑、样式、中等重构、改依赖 | `AI-L2`（默认）/ `AI-L1`（碰公共 API、迁移、依赖） | 默认不能，人在窗口里点一下 | 测试 + fuzz + 独立 reviewer agent 复核 |
| `RED` | 认证、支付、计价、迁移、CI 配置、部署、删数据 | `HUMAN` | 不能 | 人读完 diff；附影响范围与回滚步骤 |

**四条硬规则，在脚本里是短路，不是文案：**

1. **付款、认证、删数据永远 `RED`。** 用 `flags.payment` / `flags.auth` / `flags.data_delete`
   显式标出，命中即 RED，不参与求和——加多少行、补多少测试都降不下来。
2. **敏感路径命中即 `RED`。** 认证目录、支付、迁移、基础设施、CI、部署、密钥，
   还有一条类级规则，不靠逐个文件名：**dotfile（`.env*`、`.npmrc`、`.travis.yml`…）、凭据目录
   （`.ssh` / `.kube` / `keys` / `certs` / `secrets`）、密钥文件名（`id_*`、`*.p8` / `*.p12` / `*.key`…）
   一律按敏感处理**；迁移/DDL 按类判（`.sql` / `.ddl` / `.prisma`，或 `sql/`、`db/`、`schema/` 目录；
   仓库顶层 `scripts/` 下的 `.sql` 当分析脚本放行）。`locales/en/keys.json` 这类翻译键不算凭据。一条路径就够，与改了几行无关。**测试文件一样算**——把 `src/payment/__tests__` 里的断言改成绿，
   是最便宜的洗绿方式。只有纯文档扩展名（`*.md` / `*.mdx` / `*.markdown` / `*.rst` / `*.adoc`）不参与这条判定；
`src/auth/README.sh` 这种同名脚本照样算。
   误伤用 `allow_red` 逐条豁免：**只接受精确路径、最多 3 条**，用了豁免的卡不自动合并、至少 `AI-L2`。
   **认证 / 支付 / 登录 / 会话 / 密钥 / CI / 部署 / 基础设施这几类命中不许豁免**（`allow_red` 写了也不生效），
   只能改代码。判断按词边界并认复数与驼峰：`src/auth.ts`、`payments/`、`authService.ts`、`(auth)/` 都受保护，
   而 `src/blog/author.ts`、`src/i18n/miami.ts`、`src/styles/tokens.css` 这类误伤仍可用 `allow_red` 放行。
3. **没有 proof 一律 `RED`。** `proof` 要同时有**数字或箭头**（`3 failed`、`->`）和**结果词**
   （`passed` / `failed` / `exit` / `通过` / `失败`），少于 12 字符也短路。
   「我把改动都看过一遍了」这种自述句过不了；退出码、失败数才算。
4. **没有 rollback 一律 `RED`。** 自动合并的卡必须写清回滚动作（哪个文件、哪个迁移）。
   一个能自己合进去却没有回滚步骤的改动，是这套门里最贵的一种漏洞。

档位只决定**谁来看**，不决定**要不要做**。降档需要证据，升档不需要理由。

## 六步：从一个 loop 开始

不要先建 50 个 agent。先把**一个** loop 跑通，再谈扩张——50 个 agent 管不住，往往是因为 1 个都没跑通。

### 步骤 0 · 只跑一个 loop

一个 loop 的最小形状：**收信号 → 立单 → 复现 → 改 → 自证 → 报回**。
写进改动卡头部的 `loop` 字段。
退出条件：一条真实的改动走完过这六步，且每一步留下了可点的链接或文件。

### 步骤 1 · 定档

```bash
python "$S/scripts/blast_radius.py" my-cards/change.json
python "$S/scripts/blast_radius.py" --git HEAD~1..HEAD --json
python "$S/scripts/blast_radius.py" --policy my-cards/review-policy.json   --check-card my-cards/change.json      # 卡与重算是否一致（用了策略就必须一起带上）
```

输出 `score` / `band` / `review` / `auto_merge` / `window_minutes` / `proof_present` /
`rollback_present` / `short_circuit` / `allowed_red` / 每条加分的理由。

`--git` 模式只产文件清单，产不出 `proof` 与 `rollback`（脚本不会替你编一句能过校验的假话），
所以默认是 RED；要它在 CI 里有意义就把两样都补上：

```bash
python "$S/scripts/blast_radius.py" --git HEAD~1..HEAD   --proof "pytest -q -> 312 passed" --rollback "revert 本 PR；无迁移"
```
退出码：

| 码 | 含义 |
|---|---|
| 0 | 算出来了，且不是 RED；`--check-card` 时表示「一致且不是 RED」 |
| 1 | RED（方便直接接在合并脚本前；`--strict` 让 RED 也返回 0） |
| 2 | 输入不可用：文件不存在、JSON 坏、未知 flag、files 为空 |
| 3 | `--check-card` 时，卡上的 band/review/score 与重算不一致 |

退出条件：改动卡上有 `band`、`review`、`score`、`proof`、`rollback`、`reasons` 六项，
`--check-card` 返回 0 表示「一致且不是 RED」；一致但档位是 RED 返回 1；三项写不全或 `auto_merge`
与重算不一致返回 3。

### 步骤 2 · 定审

把档位换成审查深度，写进 `templates/review-policy.json`（拷到你项目里，改名 `my-cards/review-policy.json`），
用 `--policy` 让脚本读它：

```bash
python "$S/scripts/blast_radius.py" --policy my-cards/review-policy.json my-cards/change.json
```

策略文件只认这些键：`bands.<BAND>.review / auto_merge / window_minutes / proof`，
加 `always_red`（flag 清单）、`thresholds`（`{yellow, red}`，只能**往下调**：调低=更多改动落进更严的档）、
`sensitive_paths {add, except}`（`add` 只加精确路径；`except` 是给系统性误伤的唯一正式出口，
每条要写 `{pattern, path, reason, recheck_by}`——`pattern` 必须是 `RED_PATHS` 里已有的那一条，
`path` 是这条误伤的确切路径（摘的是「这个模式在这一条路径上的误伤」，不是整条模式），最多 3 条，
`recheck_by` 必须未过期且不超过 180 天，**pattern 里含 auth/payment/login/session/jwt 这类的直接拒绝**，
而且**命中被摘模式的卡一律不自动合并、至少 `AI-L2`**，输出里单列 `removed_sensitive`）。
未知键（含拼错的键）一律 exit 2，不会被静默忽略。

**策略只能把门改严**：只有 GREEN 能 `auto_merge: true`（RED/YELLOW 写 true 直接报错退出 2）；
`auto_merge` 必须是真布尔（写字符串 `"false"` 会报错，不会静默变 true）；
`review` 不许比默认更松；`thresholds` 只能调低；GREEN 的窗口只能加长；
YELLOW 升档只升不降；用了 `allow_red` 的卡强制不自动合并。退出条件：策略文件过 `check_policy`（松配置一律 exit 2），且 `--policy` 跑出的
`window_minutes` 与文件一致；被强制收紧的三处（RED、`allow_red`、YELLOW 升档）**本来就应当与文件不同**，
它们只会更严，不会更松。

### 步骤 3 · 交 proof

proof 是改动的第二件交付物，和代码一起提。最小组合：

```bash
# 1) 验收测试先写，且必须先红一次
pytest tests/test_cart.py -q            # 改前：失败
# 2) 改完再跑
pytest tests/test_cart.py -q            # 改后：通过
# 3) 让另一批 agent 试着弄坏它：点击、回放、异常输入，记下失败数与总步数
#    用什么工具取决于你的栈（Playwright / 内部脚本都行），本技能不带 fuzz 引擎
```

退出条件：PR 描述里有三条——失败先出现的证据、通过后的证据、fuzz 的失败数与总步数。
一条都拿不出，`proof` 就是空的，步骤 1 会把它短路成 `RED`。

### 步骤 4 · 纠错上移

每被纠正一次，记一行，然后问：**这条能不能不再靠人？**

| 层 | 落地物 | 判据 |
|---|---|---|
| `code` | 类型、接口、结构、不变量 | 编译器或类型检查挡住，写错就红 |
| `static` | lint 规则、单测、CI 检查 | 不通过就进不了主分支，人能复现这条规则 |
| `prose` | `AGENTS.md` / `CLAUDE.md` / 技能规则 | 有锚点（`文件#Lx`），agent 每次都读得到 |
| `human` | 靠人看一眼 | 默认状态，也是要摆脱的状态 |

```bash
python "$S/scripts/correction_ladder.py" --bump c07 my-cards/corrections.jsonl   # 又犯了一次
python "$S/scripts/correction_ladder.py" my-cards/corrections.jsonl
```

检查器**跨行比对同一句 `rule`**：同一句话既有「已上移」的行、又有「还靠人」的行时，以最高的那层为准，
旧行标 `superseded`；同一层写了两行判 `C_DUP_RULE`（又犯一次请用 `--bump`，不要新增行）。
出现过 2 次以上但最高层仍是 `human` → FAIL `C_NOT_PROMOTED`（次数靠 `--bump` 累加到同一行）。

真不能上移的，写 `why_not`（≥24 字）+ `recheck_by`（复查日期，最多 180 天内）。
一个词不是理由（`C_THIN_WHY`）；「以后再上移」会被拖延词拦下（`C_STALLED`）；
日期过了判到期（`C_RECHECK_DUE`）；写到 2099 年判太远（`C_RECHECK_TOO_FAR`）。

退出条件：账本里没有 FAIL（空账本返回 3，不算通过）；上移过的条目 `evidence` 是 `文件:行号`、
`AGENTS.md#Lx-Ly`、或带前缀/工具名的规则 id（`no-console`、`E501`、`eslint max-len`、
`@typescript-eslint/...`）——只写一串字符不算证据，裸的 `eqeqeq` 也要写成 `eslint eqeqeq`。挂例外的条目会计一条 WARN，并进周账的「本周拒绝上移」。

### 步骤 5 · 锁环境

自主权不是嘱咐出来的，是被环境限制出来的。一句来自安全侧的原则：**给 agent 的自主权越大，
越不能指望它自查；控制必须住在环境里。**

```bash
python "$S/scripts/env_isolation_check.py" my-cards/isolation.json
```

要查的五件事：沙箱、凭据范围、合并权限、kill switch、是不是共享机器。
硬判据（命中即 FAIL）：

- 没有 `kill_switch`；
- 共享机器上放着写权限的 key；
- `merge=auto` 但 `blast_ceiling` 不是 GREEN，或没有沙箱；
- 写权限 + 不受限出网；
- 共享 key 写成字符串（没写范围），或 `scope=read_write`。

退出条件：检查器没有 FAIL；`shared_keys` 每条都有 `scope` 与 `revoke_minutes`，
写权限的 key 不在共享清单里。

### 步骤 6 · 记周账

每周记四个数，写进 `templates/weekly-ledger.md`：

| 指标 | 怎么算 | 变差的信号 |
|---|---|---|
| 自动合并比例 | `GREEN` 条目数 ÷ 总条目数 | 一周内从 0 干脆地跳到一半，多半是定档放宽了 |
| 回滚率 | 回滚数 ÷ 合并数 | 与自动合并比例同向上升 = 档位定松了 |
| 纠正重复率 | 出现 ≥2 次仍为 `human` 的条数 ÷ 总纠正数 | 大于 0 就是在给自己排班 |
| 人审耗时 | 每条 `HUMAN` 从开 PR 到合的时间 | 只升不降，说明该上移的没有上移 |

这些数是给自己看的，不是 KPI。四个数一起看：只盯「自动合并比例」会奖励越过门的冲动。

## 四层阶梯的用法

**上移方向只有一条：往下压，别往上堆。**

```
code      （最省：编译器替你记住）
  static  （次省：CI 每次替你跑）
    prose （再省：agent 每次都读得到）
      human（最贵：你每次都得在）
```

三个必须知道的边界：

- **不是所有纠正都能上移。** 口味、对外承诺、客户节奏、一次性的产品取舍，留在 `human` 是对的，
  但要写 `why_not` 与复查日期。
- **上移要有代价意识。** 为一条一年出现一次的纠正写 lint 规则，会让所有人每天多等两分钟——那不如留在 `human`。
- **上移的证据必须「别人能复现」。**「我已经提醒它了」不是证据；`eslint no-console`、`src/types.ts:42` 才是。

反例（都真实会发生）：

| 做法 | 为什么不对 | 改成 |
|---|---|---|
| 每次都在 PR 里手写「别用 any」 | 第三次纠正还是你写 | 开 `@typescript-eslint/no-explicit-any`，或把边界类型收窄 |
| 在提示词里加一句「记得跑测试」 | 提示词会被冲掉，跑没跑没人知道 | 让 CI 必跑，PR 上贴退出码 |
| 把「发布前通知客户」写进 lint | 这不是代码约束，写不进去 | 留在 `human`，`why_not` 写清客户侧节奏由客户定 |
| 把所有纠正都塞进 `AGENTS.md` | 文件越长，agent 越读不完，等于没写 | 只放判断和边界，机械规则交给 lint |

## 三个检查器

```bash
python3 "$S/scripts/blast_radius.py" --self-test      # 80 个用例（没有 python3 就用 python）
python "$S/scripts/correction_ladder.py" --self-test   # 20 个用例
python "$S/scripts/env_isolation_check.py" --self-test # 17 个用例
```

三个都是标准库、零依赖、纯函数（另有 `scripts/gate_pr.sh` 把结果接成 CI 退出码）；`--self-test` 里的反例对应真实会踩的坑：

- 空改动、拼错的 flag、省略行数、负数行数、`tests_changed` 写成字符串、豁免没理由、**豁免用通配符**都被拒绝；
- 策略想把 RED/YELLOW 的 `auto_merge` 打开、把 `auto_merge` 写成字符串、把 `review` 改松、
  把阈值调高、把 GREEN 的窗口降到 0、摘敏感模式不写理由或写一个不存在的模式、写未知键，都被拒绝；
- 敏感目录里的测试文件仍然 RED；写了 `revert 一下` 这种没有对象、没有动作词的 rollback 也 RED；
- 缺 proof、只有自称的 proof、缺 rollback 都直接 RED；
- 删数据**带测试**仍然 RED，付款没有敏感路径也 RED，`requirements.txt` 加依赖走依赖档；
- 文档里写了 `migration` 不会被封顶成 GREEN；
- 同一句纠正上移后旧行标 `superseded`，同层两行判重复，`seen` 取组内最大值；
- `"true"` 不能冒充 `kill_switch`，漏填 `shared_machine` / `network` 判 `E_MISSING`，
  共享 key 只写名字判 `E_KEY_SHAPE`，自动合并 + 写权限判 `E_MERGE_WRITE`。

检查器只判**能不能核**，不判**这改动好不好**。档位算对了，也不代表那行代码是对的。

## 每天怎么跑，每周怎么跑

```bash
# 每条改动进来
python "$S/scripts/blast_radius.py" my-cards/change.json || echo "RED: 人必须看"

# 每被纠正一次（用 --bump，不要手写 JSONL）
python "$S/scripts/correction_ladder.py" --bump c07 my-cards/corrections.jsonl

# 每周
python "$S/scripts/correction_ladder.py" my-cards/corrections.jsonl
python "$S/scripts/env_isolation_check.py" my-cards/isolation.json
```

一周至少有一次，把 `corrections.jsonl` 里 `human` 的那些真正改掉一层。只记录不上移，账本就成了日志。

Windows 注意：账本用 `python ... --bump` 写，不要用 PowerShell 的 `echo >>`（会写 UTF-16），
读取一律 UTF-8（脚本已按 `utf-8-sig` 打开，能吃掉 BOM）。

## 接进 CI

门要能被别人跑，不然只是你的习惯。`scripts/gate_pr.sh` 是一份可读的参考实现（bash，不合并任何东西）：

```bash
bash "$S/scripts/gate_pr.sh" my-cards/change.json my-cards/review-policy.json
```

它只做三件事：读卡 → 调 `blast_radius.py --json` → 把 `band` / `review` / `auto_merge` 变成退出码。
0 = 可以自动合并（进入窗口，由外部计时器负责），1 = 需要人，2 = 卡片本身不可用。

```yaml
# .github/workflows/gate.yml（示意）
- name: blast radius gate
  run: bash "$S/scripts/gate_pr.sh" my-cards/change.json my-cards/review-policy.json
```

两条纪律：**卡片不可用不能当通过**（所以 2 不是 0）；**自动合并的窗口不要写进这个脚本**，
它是计时器的事，混在一起会让「门」和「执行器」互相背锅。

## 与相邻技能的关系

三个技能词面撞车，按这三条硬规则走，不要靠猜：

1. **`ds-blast-radius`** 拿走「blast radius」这个说法里的**因果分析**（这改动会波及什么、用真跑代码证明）。
   本技能只吃「定档 / 审查分级 / 谁能自动合并 / 纠错上移」这类措辞。两个一起用时的顺序：
   先 ds-blast-radius 查影响面，再回本技能定档。
2. **`multi-agent-repo-governance`** 也有一套绿/黄/红分级授权，语义不同：它的黄是「要 user 批准」，
   本技能的 YELLOW 是「AI-L2：独立 reviewer 看过即可，人默认不看」。**两者同时存在时以它为准**——
   仓库的合并闸门是硬门，本技能的档位是给那道门提供输入的软分级。冲突时不要改它的规则，改 `review-policy.json`。
3. **`pstack-trust-ladder`** 管「一个 agent 该不该被信」。本技能的 `auto_merge` 是它的下游：
   只有该 agent 已经连续多次过夜不需要收拾残局，才把 `auto_merge` 打开；本技能不替它做这个判断。
   反过来，本技能的纠错账本是 pstack 阶 4 的证据来源。

其余相邻：`ai-coworker-factory` 管组织（谁负责什么、权限表、工单流），本技能管单个改动的过门标准；
`ds-ship` / `ds-pr` 执行具体 PR，本技能不碰代码，只告诉它「谁能合」。

## 文件地图

| 文件 | 什么时候看 |
|---|---|
| `references/blast-radius.md` | 想改阈值、想知道每条分值怎么来的、以及误判方向 |
| `references/ladder.md` | 决定一条纠正该压进哪一层，附反例对照表 |
| `references/isolation.md` | 检查凭据与沙箱边界；`E_SHARED_KEY` 怎么修 |
| `references/failure-modes.md` | 每周挑一条对照真实数据，包括这套流程自己会长出来的毛病 |
| `references/source-notes.md` | 每条判断的原片时间码、哪些是转述、哪些是我新增的 |
| `templates/change-card.md` | 一条改动的卡，卡上的档位由脚本生成 |
| `templates/review-policy.json` | 合并脚本只读这份：档位 → 深度 → proof |
| `templates/isolation.json` | 每个 worker 的隔离清单与共享 key 范围 |
| `templates/weekly-ledger.md` | 周账，四个数一起看 |
| `scripts/gate_pr.sh` | CI 里的参考闸门：卡片 → 退出码 0/1/2 |
| `examples/green-change.json` · `examples/red-change.json` | 两张跑过 `--check-card` 的卡 |
| `examples/corrections.jsonl` | 一份合法账本（含一条 `superseded`、一条挂了例外的） |

## 出处与边界

**来源**：B 站 BV1314F6oEx9《Grok Bot + Claude Code：为什么开发者都在转向这个 AI 协作流？》（GoldenSpiderAI，约 16 分钟）。
原片是转述 Anthropic 的 Lauren Tan 的公开分享，加频道主自己的工厂经验，另有 Theo 的旁证。
本技能把其中的判断抽成了可执行的检查，**不是**对原片的逐字复述。

**属于转述、未经二次核实的数字**（原片口径，不是本技能的测量）：

- Lauren 自述一个月约 2,000+ 个 PR，用 Grok Bot 编排。
- 原片引述 Anthropic 的数据：6 月到 9 月，合并进 Claude Code 的 PR 翻了一倍多，回滚占比下降 40% 以上。
- 原片提到有人用 3 人团队、停 6 周新产品工作建校验，之后才敢去掉人工代码审查。

**本技能自己定的、原片没有的**：三档阈值（25 / 60）、四级的名字与 `1 小时窗口`、
`proof` 的三件套与 12 字符下限、`rollback` 必填、`allow_red` 的精确路径与 3 条上限、
`why_not`/`recheck_by`（24 字 + 180 天）两个例外机制、
三个检查器的全部判据。它们是可改的工程约定，不是标准答案。

**拦不住什么**（都是实测过或评审指出的真实缺口）：

- 算对了档位，但 proof 是伪造或过期的：脚本只查长度与结果痕迹，不查它是不是真的跑过。
- `allow_red` 只接受精确路径、最多 3 条、用了就不自动合并、审查深度至少 `AI-L2`；
  这 3 条要有人定期回看，别当成永久豁免。
- `flags` 与 `tests_changed` 都是自报；脚本能查「声称改了测试但 files 里没有测试文件」这一种矛盾，
  查不出「测试文件存在但断言是 `assert True`」。
- `rollback` 只做结构检查（长度 ≥8 + 动作词 + 附件对象：改动里的文件名 / PR 号 / commit / 版本 /
  feature flag；「无迁移」只在改动里没有代码文件时才算对象）。它查不出你写的那句回滚是不是真的能执行。
- CI / 部署 / 迁移覆盖的是常见形态（GitHub / GitLab / Jenkins / CircleCI / Azure / Cloud Build /
  Bitbucket / Buildkite / Ansible / Helm charts / Kustomize / Terraform / Pulumi / Dockerfile /
  Containerfile / compose.yaml / Procfile / alembic / db/migrate）；自研流水线要自己用 `sensitive_paths.add` 补。
- 敏感路径是子串匹配，`badminton-score.ts` 会被 `*admin*` 命中、`miami-i18n.ts` 会被 `*iam*` 命中；
  这类误伤用 `allow_red` 精确路径放行（代价是不自动合并、至少 `AI-L2`）；
  后者的豁免只对那一条路径有效，不会放宽整条模式；
  系统性误伤的正规出口是策略里的 `sensitive_paths.except`（会在输出里列出被摘掉哪几条）。
- `--git` 模式不会替你补 `proof` / `rollback`，所以默认 RED——把它当「生成文件清单」用，别当「自动定档」。
- 敏感路径是子串匹配：`token` 会误伤 `tokens.css`、`auth` 会误伤 `author.ts`。
  误伤是设计里的（宁可升档），出口是 `allow_red`，不是去改安装目录里的模式表。
- `correction_ladder.py` 按 `rule` 的归一化文本比对；换一种说法写同一条纠正，它认不出是重复。
- `env_isolation_check.py` 检查的是声明，不是实际权限。声明 `read_only` 而 token 其实是管理员 token，它看不出来。
- 自动合并窗口的 `1 小时` 来自原片描述的日常 loop，不是普遍最优值；团队大、时区散，就该拉长。
- 这套假设你有 CI、有测试、能开 PR。没有的话，先让「能不能跑起来」可观察，再来定档。

## 交付前

```bash
# 检查器自己可用（三个都必须 PASS）
python "$S/scripts/blast_radius.py" --self-test
python "$S/scripts/correction_ladder.py" --self-test
python "$S/scripts/env_isolation_check.py" --self-test

# 你手上的三份文件
python "$S/scripts/blast_radius.py" --policy my-cards/review-policy.json   --check-card my-cards/change.json
python "$S/scripts/correction_ladder.py" my-cards/corrections.jsonl
python "$S/scripts/env_isolation_check.py" my-cards/isolation.json
```

三份产物齐了再谈扩权：改动卡（有档位、理由和 proof）、审查策略（档位→深度，脚本真会读它）、
纠错账本（每条有层、有证据、有复查日期）。缺一件就先别开自动合并——门没装好之前，跑得快不是优点。
