# 验证记录

日期：2026-11-23（r2 修复后作者实跑）。环境：Windows，Python 3.13.12，命令均用 `python -I -X utf8`。
当前记录是作者执行证据；独立评审轮次在评审完成后追加，不能把静态审阅写成实跑。
完整输出日志：交付项目 `system-duo-two-modes/skill-review/r2-run/author-run.log`；
r2 评审后的勘误修复复跑见 `skill-review/r2-postfix/author-run.log`（相邻负例重建后全量重跑，全绿）。

## 自检

```text
$ python scripts/audit_loop.py --selftest
SELFTEST PASS 39/39
exit=0

$ python scripts/check_install.py --selftest
SELFTEST PASS 32/32
exit=0
```

自检覆盖：五类反射缺失、钩子错位、id 重复、快速问题未定型、高风险 guard 全自动、
敏感数据 privacy 失败放行、done_check 无后续处理、阈值与校准缺失、非法验证类型；
以及 r1 评审后新增的负例——external 字符串/数字、sensitive 漏写 external、非敏感漏写 external 只警告、
本地慢模型不适用出域硬闸门、guard 缺失/大写/拼错 risk、batch/screen 重复、screen 走慢路、
非对象根节点报错且可渲染；安装侧新增 beta 预发布逐段排序、caret 0.0.z 边界、
稳定 DSH 下限、数字 version/依赖、非对象 engines、字符串 bundles。

## 算例（正例）

```text
$ python scripts/audit_loop.py examples/support-desk/loop.json
错误 0 / 警告 5 / 提示 1    PASS  exit=0

$ python scripts/audit_loop.py examples/desktop-agent/loop.json
错误 0 / 警告 4 / 提示 1    PASS  exit=0

$ python scripts/audit_loop.py examples/contract-review/loop.json
错误 0 / 警告 5 / 提示 1    PASS  exit=0

$ python scripts/audit_loop.py templates/loop.json
错误 0 / 警告 2 / 提示 2    PASS  exit=0
```

警告是故意保留的失败放行风险，不是误报；算例不用于证明线上模型准确率。

## 负例（随包 examples/negative/，每条必须 FAIL）

| 文件 | 对应闸门 | 实际 ERROR | 退出码 |
|---|---|---|---|
| bypass-external-string.json | P1-1 external 字符串绕过 | slow_model.external 必须是 JSON true/false | 1 |
| bypass-guard-no-risk.json | P2-4 guard 删 risk 降级 | guard 必须声明 risk 为 low/medium/high/critical | 1 |
| adjacent-negative-privacy-allow.json | 敏感出域 privacy 放行 | privacy 失败不得放行未脱敏内容（错误 1 / 警告 6 / 提示 1） | 1 |
| sensitive-missing-external.json | sensitive 漏写 external | 必须显式声明 slow_model.external | 1 |
| duplicate-batch.json | P2-3 batch 重复 | batch 扩展至多一个，当前是 2 个 | 1 |
| screen-slow-route.json | P2-5 screen 走慢路 | screen 的快速判断应走 fast | 1 |
| root-list.json | P2-2 非对象根节点 | 根节点必须是对象（无 traceback） | 1 |

相邻正例对照：contract-review 与相邻负例只差 privacy.on_error 一处（deny → allow_with_notice），
前者 PASS 后者 FAIL，证明闸门拦的是那一处而不是整份文件。单变量已用递归 diff 核实：
唯一差异路径为 `.decisions[3].on_error`，其余逐字节一致（r2 勘误后重建，见下节）。

## 本机 DSH 安装（两个 profile 分开）

web profile（离线，仅下载+登记）：

```text
$ npx -y -p node@24.22.3 -p @deepseek-ai/dsh@0.2.2-rc.5 -p pnpm@10.33.2 \
    -c "dsh plugin --profile web add @vllm-sr/dsh"
dependencies: + @vllm-sr/dsh ^0.9.1    Done in 1.4s

$ python scripts/check_install.py "$HOME/.dsh/profiles/web" \
    --node-version 24.22.3 --dsh-version 0.2.2-rc.5
错误 0 / 警告 0    PASS  exit=0
```

desktop profile（GUI 安装 0.9.0，清单契约）：

```text
$ python scripts/check_install.py "$HOME/.dsh/profiles/desktop" --node-version 24.21.0
插件：@vllm-sr/dsh 0.9.0（依赖 ^0.9.0）
WARN 未提供 --dsh-version，DSH 兼容性未验证
错误 0 / 警告 1    PASS  exit=0
```

两个 PASS 都只代表清单与版本契约，不代表运行激活；desktop 的激活另见下节。

## desktop 运行激活与在线功能测试（2026-11-22，真实观察）

证据链在交付项目 `system-duo-two-modes/evidence/dsh-install.md` 与 `evidence/gui/`（7 张 GUI 截图），
插件 trace 在 `C:/Users/yuhang/.dsh/system-one/trace.jsonl`（按设计脱敏，不含密钥）。

- GUI 插件详情页：`Components 1 total · 1 running`。
- trace：`{"ev":"keys","store":true,"allocated":["https://app.vllm-sr.ai"],"failed":[]}`，
  免费 key 经工作量证明领取成功；密钥存凭据库，未读取未打印。
- 会话 `session-8819b843…`，模型选 `vllm-sr/auto`，4 条*虚构*工单批量分类，Completed in 44s：

| System One 反射/工具 | 模型 | 耗时 | 结果 |
|---|---|---|---|
| Triage | vllm-sr/d3-ultra | 2976 ms | kind=chat p0.63，effort=Small，risky 0 |
| system_one 批量 | vllm-sr/d3-ultra | 320 ms | 4 items，high 2 / medium 1 / low 1，failed 0 |
| Shield | vllm-sr/d3-ultra | 377 ms | verdict clean，removed 0 |
| Privacy | vllm-sr/vela3-turbo | 333 ms | masked 0（合成数据） |

- System Two：`vllm-sr/auto` 路由到 `deepseek/deepseek-v4.1-flash`（lane agentic，reasoning on），
  产出中文汇总表；t1 high p1.000 / t2 medium p0.862（low 0.138）/ t3 low p1.000 / t4 high p1.000，
  与输出文件 `.dsh-tmp/ticket-triage.jsonl` 逐位一致，分类全部正确。

边界：这证明该插件在本机 desktop 环境真实激活并跑通一次在线链路，不证明模型在其它任务上判得准、
不证明服务长期可用、不构成对服务条款的接受。Guard 反射本次未触发（无危险命令）；
0.9.1 更新可用但未安装。免费 key 限研究评估，服务会记录请求用于训练——真实私有数据上线前需先审条款。

## P2-7 复核：caret ^0.0.z 的 semver 语义

r1 评审认为 `caret_satisfies("0.0.5","^0.0.3")` 应返回 True。用 node-semver 7.7.4
（pnpm 内置副本）实测，结论相反，原实现正确，保留并补了自测断言：

```text
$ node -e "const s=require('.../pnpm/dist/node_modules/semver'); ..."
satisfies("0.0.5", "^0.0.3") => false
satisfies("0.0.3", "^0.0.3") => true
satisfies("0.0.4", "^0.0.3") => false
satisfies("0.0.3-rc.1", "^0.0.3") => false
^0.0.3 expands to: >=0.0.3 <0.0.4-0
```

完整输出：`skill-review/r2-run/semver-p2-7.log`。其余六个对照用例（0.9.x caret）也与检查器一致。

## 独立评审

r1（2026-11-22，快照 review-system-duo-decision-layer-r1）：

- deepseek-v4-pro（Orca worker，只读静态评审）：加权 7.975，NOT HIGH；1 个 P1 + 9 个 P2，无 P0。
  七维：触发 9 / 方法来源 8 / 脚本逻辑 8 / 安全隐私 7 / 验证负例 8 / 渐进披露 9 / 算例一致 8。
- qwen4-max（Orca worker）：会话中断后恢复，未产出 r1 报告；其首轮完整评审并入 r2。

r1 发现处置（r2 修复，2026-11-23）：

| 编号 | 发现 | 处置 |
|---|---|---|
| P1-1 | external 无校验，敏感隐私闸门可静默绕过 | external 强制 JSON 布尔；sensitive 漏写判错；非敏感漏写警告。负例 bypass-external-string / sensitive-missing-external 均 FAIL |
| P2-2 | 非对象根节点 render 崩溃 | render 安全分支；root-list.json FAIL 且无 traceback |
| P2-3 | batch/screen 重复不拦 | 至多一个硬错误；duplicate-batch.json FAIL |
| P2-4 | risk 无枚举校验 | guard 必须声明 risk ∈ 四值；bypass-guard-no-risk.json FAIL |
| P2-5 | screen 未强制 fast | 加入 fast 集合；screen-slow-route.json FAIL |
| P2-6 | 非 rc.N 预发布字符串比较 | semver 第 11 条逐段比较；beta.10 > beta.2 自测通过 |
| P2-7 | caret ^0.0.x 应允许 patch 升级 | 复核不成立：node-semver 实测 ^0.0.3 = >=0.0.3 <0.0.4-0，保留原行为并补断言 |
| P2-8 | DSH 稳定下限正则误报 | 预发布后缀改可选；>=0.3.0 自测通过 |
| P2-9 | 非字符串 version/依赖崩溃 | 类型前置校验转明确 ERROR；另加固 engines/dependencies/bundles 类型 |
| P2-10 | 官方断言无随包证据 | evidence/ 随包 7 份逐字节快照 + PROVENANCE.md 关键行号 |

r2（修复后快照 review-system-duo-decision-layer-r2，2026-11-23）：

- deepseek-v4-pro（Orca worker，只读静态评审）：加权 **8.83，HIGH**；无 P0/P1，2 个 P2。
  七维：触发 9 / 方法来源 9 / 脚本逻辑 9 / 安全隐私 9 / 验证负例 8 / 渐进披露 9 / 算例一致 8。
  r1 的 P2-7（caret ^0.0.z）经 node-semver 实测证据后撤回。
- qwen4-max（Orca worker，只读静态评审，无执行权限）：加权 **8.375，HIGH**；无 P0/P1，7 个 P2。
  七维：触发 9 / 方法来源 9 / 脚本逻辑 8 / 安全隐私 8 / 验证负例 8 / 渐进披露 9 / 算例一致 8。
  六条指定攻击面全部 exit=1 拦下，无任何声称的硬闸门能以 exit=0 绕过；
  其实跑数字取自作者日志，且与其读日志前的独立逐行静态推演逐条吻合（39+32 断言、各算例/负例计数、两 profile）。
  外部上游未联网核实，随包 evidence/ 快照内部自洽并经其对原文逐条核对；desktop 激活证据链在快照外，属作者报告。

deepseek r2 的 2 个 P2 处置（评审后勘误，只动文档/算例，不改闸门逻辑）：

| 编号 | 发现 | 处置 |
|---|---|---|
| r2-P2-1 | 相邻负例缺 batch d06，与 contract-review 不止一处差异，「只差一处」不成立 | 重建为 contract-review 的逐字节副本、仅改 privacy.on_error 一处；递归 diff 核实唯一差异 `.decisions[3].on_error`；复跑 FAIL exit=1（错误 1 / 警告 6 / 提示 1） |
| r2-P2-2 | method.md §7 仍写「两个算例」，漏 contract-review | 节标题改「三个算例怎样读」，补 contract-review 段与单变量对照说明 |

勘误另含 evidence/PROVENANCE.md 行号修正（L158–161 → L157–162，按快照 sed 核实）。
勘误文件清单：examples/negative/adjacent-negative-privacy-allow.json、references/method.md、
evidence/PROVENANCE.md、本文件。冻结 r2 快照保持评审原样，不改。

qwen r2 的 7 个 P2 处置（评审后勘误纪律：只动文档/证据，不改闸门逻辑；代码级修复留待维护轮并重新评审）：

| 编号 | 发现 | 处置 |
|---|---|---|
| r2q-P2-A | unhashable 值（id/risk/route 为对象/数组）触发 traceback 而非结构化 FAIL | 代码级，留待 v1.1 维护轮（成员测试前加类型守卫 + 补负例）。当前仍 exit=1 fail-closed，非 exit=0 绕过 |
| r2q-P2-B | check_install 非对象 JSON 根（如 []）崩溃 | 代码级，留待 v1.1（parse 后 dict 守卫）。当前 exit=1 fail-closed |
| r2q-P2-C | caret 预发布比 npm 宽（0.9.2-rc.1 under ^0.9.1 判满足） | 代码级，留待 v1.1（预发布须同 [M,m,p] + node 交叉核对）。版本边界，非安全闸门 |
| r2q-P2-D | 非 caret 精确钉不做判等只警告 | 已披露行为，留待 v1.1 严格化 |
| r2q-P2-E | DSH 上限正则忽略预发布后缀 | 快照 engines 用稳定上限 <0.3.0，无实害；留待 v1.1 |
| r2q-P2-F | selftest 基准 good_spec 对 shield/privacy/screen 一律 noul，与方法表矛盾 | 代码级（自测基准），留待 v1.1 按 kind 给正确类型；真实算例类型正确，闸门本身不受影响 |
| r2q-P2-G | 相邻负例与 contract-review 不止一处差异 | 与 deepseek r2-P2-1 同一发现（qwen 评审的是冻结快照旧件）；勘误已重建单变量副本并递归 diff 核实，见上节 |

非阻断观察（deepseek r2 提出，明示不改，留档）：数字 version 会打印两条相同 ERROR（可读性冗余，
不影响拦截与退出码）；DSH 三段版本上限正则的边界形态（当前 engines 契约未触发）。
qwen 观察项另含：负例 subject 保留 r1 历史措辞、screen 负例复用 batch 题干、PROVENANCE 引用边界 ±1–2 行、
facts.json 只钉 2/3 组演示数字（第三组仅在转写，已披露）、声明真实性边界（caveats.md 已披露）。

双侧 HIGH 达成：deepseek-v4-pro 8.83 / qwen4-max 8.375，七维均 ≥7，无 P0/P1；容量分 10.0（≥9.0）。
入库条件满足，按三处入库流程执行；代码级 P2（A–F）列入 v1.1 维护清单，修复后须重新独立评审，不混入本次勘误。