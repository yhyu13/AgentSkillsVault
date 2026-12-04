---
name: duo-engineering
description: 把两个人的深度结对做成可运行的工程制度：同一现场、互补分工、停止协议、重复即原语、长期节律。Use when 用户要「两个人一起做核心系统」「结对编程怎么才有效」「双人搭档怎么分工」「为什么结对变成一个人干活」「双人核心怎么保持长期高产出（不是一般团队管理）」，或要给双人核心写章程、记会话、审查配对健康度。不用于：单人任务、把代码评审说成结对、超过 3 人的团队协作、招聘与绩效评估。
version: "2026.12.01"
license: MIT
metadata:
  category: management
  outputs: duo.json, sessions/*.json, audit.md
  entry: scripts/duo_audit.py
  verified_on: windows / python 3.13 / selftest 12 cases green
---

# Duo Engineering：两个人的核心

这个 Skill 处理一个问题：*两个很强的人坐在一起，为什么有时产出远超两人之和，有时却退化成一个人干活、另一个人陪坐。*

它不把「结对编程」当口号。它把双人合作拆成五个可以写进文件、可以在会话结束后检查的机制。模型读到这里，应当能直接产出一份 `duo.json` 章程、一份 `sessions/<日期>.json` 会话记录，并跑出 `duo_audit.py` 的审查回执。

素材来自一支 13 分钟的叙事视频（BV1b9J16aEfT，转写见 `references/source.md`），讲 Jeff Dean 与 Sanjay Ghemawat 二十年的合作。视频是改编自《纽约客》2018 年报道的故事，不是对照实验；它能提供机制假设，不能提供效果量。哪些能当事实、哪些只能当案例，写在 `references/caveats.md`。

## 包里有什么

| 文件 | 用途 |
|---|---|
| `references/method.md` | 五条机制的落地细节、走样信号、人类+AI 适配 |
| `references/evidence.md` | 视频时间码与主张的对应表 |
| `references/caveats.md` | 不能从故事推出的结论 |
| `references/source.md` | 原片元数据、转写流程与已知误识 |
| `references/transcript.md` | 带时间码的整理稿，随包分发，便于核对 |
| `templates/duo-charter.md` | 章程填写说明（给人读） |
| `templates/session-log.json` | 会话记录样例 |
| `examples/example-charter.md` | 一次两周配对的可复现示例 |
| `scripts/duo_audit.py` | 章程/会话/汇总审查 |
| `scripts/pair_session.py` | 记会话：交换、痛点、决策、结束 |

## 什么时候用，什么时候不要用

用：

1. 两个人要共同拥有一个核心系统，而不是一人写、一人看。
2. 结对已经开始，但出现「一个人敲、另一个人刷手机」「讨论变成审问」「每次交接都丢上下文」。
3. 要给双人搭档写协作章程、固定节律、停止信号、决策记录。
4. 想判断一段双人合作是否还健康，需要可复查的记录而不是感觉。

不要用：

- 单人任务。没有第二个人时，这套机制没有对象。
- 普通代码评审。评审是异步、抽样、以缺陷为目标；结对是同步、连续、以共同建模为目标。
- 三人以上团队。三个人坐在一台电脑前，注意力会分裂成观众与演员，机制不成立。
- 招聘、晋升、绩效。视频里的 L11 职级是公司制度，不是本 Skill 的评分依据。

## 五条机制

| 机制 | 一句话 | 失效信号 | 落到哪个文件 |
|---|---|---|---|
| 同一现场 | 一台机器、一个仓库、同一份上下文 | 交接超过半天；「我写完发你」成为常态 | `duo.json.shared_artifact` |
| 互补分工 | 油门与刹车，不只是强强相加 | 两人抢同一个角色；另一人只做旁观 | `duo.json.members[].primary` |
| 停止协议 | 速度不匹配时，先停再讲理 | 一方越说越快，另一方沉默或让步 | `duo.json.stop_protocol` |
| 重复即原语 | 同一个麻烦出现三次，就抽成原语 | 每次都打补丁；第三次仍在救火 | `sessions/*.json` 的 `pain_points` |
| 长期节律 | 固定配对日与不带评判的复盘 | 一方升管理后配对自然消失 | `duo.json.cadence` |

### 1. 同一现场

视频里最关键的一幕不是某个技术方案，而是两个人始终只开一台电脑：一个敲，一个在旁边出主意。十八年后记者再去，还是同一台电脑。

同一现场的作用不是省设备，是让两个人共享同一份*未写下来的上下文*：刚才试过什么、哪个假设被排除、哪一行看起来不对劲。异步交接会把这些丢掉，只留下结论。

检查方式：一次会话里，两人各自独立操作的时间占比。超过一半，就不是结对，是并行开发。`duo_audit.py` 读会话里的 `shared_minutes` 与 `duration_min`，比例低于 0.5 直接判失败，0.5–0.6 报 WARN。

### 2. 互补分工

故事里的分工不是「一个架构师、一个实现者」，而是：

- 杰夫负责冒出疯狂点子，先把原型搓出来，写得飞快，一个点子刚落地下一个已经做到。
- 桑杰负责把它做扎实，代码写给人看，接口提前留好，让别人加功能时发现位置早就留好了。

这是*生成器与稳定器*的分工，不是资历分工。两个人必须都能坐对方的位置，否则一旦一人请假，机制就停摆。所以章程要求每人写清 `primary` 与 `secondary` 两个角色，并且每次会话至少交换一次驾驶位；两小时以上的会话再按每小时一次递增。

### 3. 停止协议

视频里桑杰的动作很具体：觉得太快了，就把手从键盘上拿开，五指张开，意思是停。杰夫是油门，桑杰是刹车。两人合作二十年没红过脸。

可执行版本：

1. 任何一方都可以喊停，不需要证明「现在确实太快」。
2. 停下来的第一个动作不是解释，是复述：*我认为我们正在解决 X，你现在在解决 Y。*
3. 两分钟冷却。冷却期间不碰键盘，只允许补充事实。
4. 冷却后二选一：回到同一问题，或把分歧写进决策记录，先按其中一条走。

没有停止协议的结对，冲突不会消失，只会变成一个人不再说话。

### 4. 重复即原语

2003 年，他们把爬虫和索引重写了三遍。第三遍时发现：每次重写都在解决同一个麻烦——怎么让几千台随时会坏的机器一起把一件事干完。于是不再重写，而是把这个麻烦单独拎出来，做成 MapReduce。

规则：同一个痛点在会话记录里出现第三次时，禁止继续打补丁。必须做一次「原语设计」：

- 给麻烦起一个名字；
- 写清输入、输出、失败时的行为；
- 指定至少两个未来的使用位置；
- 原语落地后，旧补丁要删掉，而不是留在旁边。

`duo_audit.py` 会检查：`pain_points` 里 `count >= 3` 的条目，必须有 `resolution`，且 `resolution.kind` 为 `primitive` 或 `scheduled`；只写 `patched` 会被判失败。这不是文风要求，是防止「第三次还在救火」。

计数分两层：单个会话文件里的 `count` 只记当次；`pair_session.py pain` 会同时扫描同目录的其它会话，打印「本次 / 以往 / 累计」。累计到三次就提示做原语。跨会话的阻断由 `duo_audit.py report sessions/` 判定，所以每次会话结束或至少每周跑一次 `report`，不要只看单次 `session` 的 PASS。

### 5. 长期节律

视频结尾，杰夫成了管三千人的头，能跟桑杰一起写代码的时间只剩每周一天。桑杰还是自己写代码，不带人。两家人固定周五一起吃晚饭。

长期合作靠的不是热情，是日历上不被挪走的固定项：

- 每周至少一个配对日，写进日历，默认不取消；
- 每季度一次复盘，只谈机制，不谈人；
- 一人角色变化时，先重签章程，再继续工作。

## 三个流程

### 启动：写章程

```bash
python scripts/duo_audit.py init --out duo.json --names "A,B" --mission "共同拥有搜索索引的重建"
python scripts/duo_audit.py check duo.json
```

`init` 只生成骨架，不替你编分工。两个人各自填 `primary` / `secondary`、`owns`、`stop_protocol`，再跑 `check`。`check` 退出码 0 才算章程可用。

### 每次配对：记会话

```bash
python scripts/pair_session.py start --duo duo.json --out sessions/2026-12-01.json
python scripts/pair_session.py swap --session sessions/2026-12-01.json
python scripts/pair_session.py swap --session sessions/2026-12-01.json
python scripts/pair_session.py stop-used --session sessions/2026-12-01.json
python scripts/pair_session.py decide --session sessions/2026-12-01.json --what "先共用一条分支" --why "上周合并两次都丢了上下文"
python scripts/pair_session.py pain --session sessions/2026-12-01.json --what "每次都要手写重试逻辑"
python scripts/pair_session.py pain --session sessions/2026-12-01.json --what "每次都要手写重试逻辑"
python scripts/pair_session.py pain --session sessions/2026-12-01.json --what "每次都要手写重试逻辑"
python scripts/pair_session.py resolve --session sessions/2026-12-01.json --what "每次都要手写重试逻辑" --kind primitive --note "RetryPolicy：输入失败分类，输出重试或死信"
python scripts/pair_session.py end --session sessions/2026-12-01.json --shared-minutes 75 --duration-min 90
python scripts/duo_audit.py session sessions/2026-12-01.json --duo duo.json
```

`swap` 记录驾驶位交换；`stop-used` 记一次停止协议；`decide` 记一条决定与理由；`pain` 对同一句话累加计数，跨会话累计到第三次会提示原语。

### 卡住时：走双人调试法

视频里的调试顺序值得单独抽出来：

1. 先怀疑自己的代码。十次里有十次错的是代码，不是机器。
2. 逻辑逐段过完仍然失败，才把怀疑对象下移一层：运行时、数据、硬件。
3. 不要只看报错。把出问题的数据直接转成最原始的形式（二进制、原始字节、原始日志），看机器实际看见了什么。
4. 把失败样本摞在一起找共同点。视频里所有出错的词错得一模一样，这才指向内存条，而不是某个词。
5. 记住最难的故障是静默的：硬盘坏了会报错，机器死了会掉线，内存出错只是悄悄给你一个错的数据。

这五步不是只会用于硬件。任何「代码看起来全对但结果就是错」的场景都适用：先排除自己，再排除中间层，最后看最原始的输入输出。

## 机器闸门

```bash
python scripts/duo_audit.py --selftest          # 期望 SELFTEST PASS
python scripts/duo_audit.py check duo.json      # 章程
python scripts/duo_audit.py session s.json --duo duo.json   # 会话
python scripts/duo_audit.py report sessions/ --duo duo.json --out audit.md
```

退出码：`0` 通过，`1` 有阻断项，`2` 用法错误或文件不可读。`report` 会把多次会话汇总成一份 Markdown，包含配对时长、交换次数、重复痛点与原语清单；它也是**跨会话**的第三次判定：同一痛点在各会话累计达到三次而没有原语时，`report` 退出 1。

闸门检查的是*记录是否齐全、机制是否被执行*，不检查两个人是否真的默契。后者没有机器可判定的信号，不要假装有。

## 常见失败与处理

| 现象 | 根因 | 处理 |
|---|---|---|
| 一人敲，一人看 | 没有驾驶位交换 | 每 60 分钟（可更短）交换一次，且每次会话至少一次；交换时说出一句「我现在要做什么」 |
| 讨论变成审问 | 停止协议缺失 | 先复述对方目标，再提问题；问题不超过三个 |
| 每次都在救同一个火 | 没有痛点账本 | 用 `pain` 记录；第三次触发原语设计 |
| 一方升职后配对消失 | 节律没有写进日历 | 先重签章程，锁定每周一天 |
| 两个人越来越像 | 互补退化为同质 | 每人写一个对方不擅长的领域，下一次由对方主讲 |

## 与其它 Skill 的边界

- 不做代码评审流程，用你所在仓库的 review 规则。
- 不做团队拓扑与组织设计；三人以上不在本 Skill 范围。
- 不做绩效与晋升建议；视频里的职级只作为「长期合作可能达到什么程度」的案例。
- 双人调试法只保留结对场景下的用法；通用调试阶梯用 `systematic-debugging` 或 `diagnosing-bugs`，这里不重复展开。
- 不承诺「两个人一定比一个人强」。视频提供的是机制假设与一个高知名度案例，不是因果证据。

## 证据怎么读

`references/evidence.md` 把每条机制对应到视频时间码与转写原句。引用时保留时间码，方便回看。`references/caveats.md` 列出不能从故事里推出的结论：幸存者偏差、叙事压缩、把相关性当因果、把公司制度当普适规律。

一句话：*这套 Skill 帮你把双人合作变成可检查的制度；它不保证结果是传奇。*
