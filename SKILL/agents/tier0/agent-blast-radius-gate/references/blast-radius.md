# 爆破半径的算分细则

`scripts/blast_radius.py` 的规则照抄在这里，改脚本必须同步改这份文件，否则两者会漂。
每个数字下面都给了能自己复现的卡。

## 短路项（不算分，命中即 RED）

| 项 | 条件 | 怎么验 |
|---|---|---|
| 类级敏感 | dotfile、凭据目录（`.ssh`/`.kube`/`*keys`）、密钥文件名（`id_*`、`*keys.json`、`service_account*.json`、`*.p8`/`*.p12`/`*.jks`…）、迁移/DDL（`.sql`/`.ddl`/`.prisma`，或 `sql/`、`db/`、`schema/` 目录） | 同下 | 按类判 |
| 敏感路径 | 任一路径命中 `RED_PATHS`（认证、支付、迁移、基础设施、CI、部署、密钥）。**测试文件也参与**，只有 `*.md` / `docs/` 不参与 | `{"files":[{"path":"src/auth/session.ts","added":1,"removed":0}],"proof":"pytest -q -> ok","rollback":"revert"}` → RED |
| 付款 | `flags.payment` | 把路径换成 `src/lib/fees.ts`，flag 换 `payment` → RED |
| 认证 | `flags.auth` | 同上 |
| 删数据 | `flags.data_delete`（**带测试也是 RED**） | `scripts/purge.py` + flag + `tests_changed:true` → RED |
| 策略 always_red | `review-policy.json` 的 `always_red` 里列出的 flag | 把 `migration` 加进 always_red，任何迁移卡都 RED |
| 缺 proof | `proof` 少于 12 字符，或不同时具备「数字/箭头」与「结果词（passed/failed/exit/通过/失败）」 | `"tested by me"`、`"我把改动都看过一遍了"` → RED；`"改前 3 failed / 改后 9 passed"` → 通过 |
| 缺 rollback | `rollback` 少于 8 字符、没有动作词（revert/checkout/reset/回滚/改回/删掉/关掉 flag/迁移…）、或没有附件对象（改动里的文件名 / PR 号 / commit / 版本 / feature flag；`无迁移` 只在改动不含代码时才算） | 文档卡不写 rollback 也 RED |

这些做成短路是因为它们在真实事故里的代价与行数无关：「改了两行付款逻辑」和「改三百行付款逻辑」是同一档风险。
短路项不参与求和，所以补测试、拆小改动都降不下来。

## 加分类（只在没被短路时决定 YELLOW/GREEN）

| 项 | 条件 | 分值 | 归哪块 |
|---|---|---|---|
| 行数 | ≤80 → 0；≤200 → 8；≤600 → 20；>600 → 35 | 0–35 | 体量分 |
| 文件数 | >10 → 8；>25 → 15 | 0–15 | 体量分 |
| 跨顶层目录 | ≥3 个不同顶层目录 | +7 | 体量分 |
| 缺测试 | 有非测试的代码文件变更，但 `tests_changed` 为假（或声称改了却没有测试文件） | +10 | 语义分 |
| 依赖清单 | `package.json` / lock / `pyproject.toml` / `requirements.txt` / `go.mod` 等 | +25 | 语义分 |
| 迁移 | `flags.migration` | +40 | 语义分 |
| 公共接口 | `flags.public_api` | +30 | 语义分 |
| 只有文档/测试 | 全部路径落在 `GREEN_PATHS` 且不是依赖清单 | 体量分封顶 20 | — |
| 巨型体量 | 非测试、非文档的**代码**行数 >2000 → 至少 YELLOW；>4000 → 按 RED | 强制升档 | — |
| 删测试 | 任一测试文件 `removed > added`（没有行数下限：删 45 行断言和删 150 行一样拦） | 至少 YELLOW，且不自动合并 | — |
| 净删除 | 任一文件 `removed > added` 且 `removed > 50` | 至少 YELLOW，且不自动合并 | — |

档位：`score ≥ red_at → RED`，`≥ yellow_at → YELLOW`，其余 `GREEN`，上限 100。
两个阈值默认 60 / 25。策略里的 `thresholds` **只能往下调**——调高会让更多改动掉进 GREEN 自动合并，
调低才更严（这条方向在 2026-11-21 的第六轮评审里被抓过）。

`>2000 / >4000` 行这条只数**代码扩展名**（`.ts/.py/.go/.cpp/.vue/...`，见 `CODE_EXT`）且排除测试；
`.txt`、`.md`、未知扩展名不计入，所以它不会误伤文档。

**体量分 vs 语义分为什么分开**：只有文档的改动，封顶只压行数与文件数；
`flags.migration` 这类语义信号照常计分。否则一份 40 行的「迁移方案」文档会被封顶成 GREEN 自动合并
（2026-11-21 第二轮评审抓到的 P0-5）。

**每项 `files` 必须写 `added` / `removed`**：省略行数会把改动算成 0 行，
等于让 `{"path":"src/cart.tsx"}` 直接变 GREEN。缺就报错退出 2，与「拼错的 flag 报错」同一条原则。

## 为什么是这几个数

- **敏感路径一票否决。** 认证中间件改 3 行和改 300 行的风险不是一个量级。
- **依赖 +25 而不是 +60。** 加一个 UI 库和加一个网络层依赖的差别由人判断；脚本只提醒「这是供应链变更」。
  依赖清单**不算文档**：`requirements.txt` 曾同时命中 `*.txt` 和依赖表，被封顶砍成 20 分。
- **缺测试 +10。** 它把「改了业务代码、没测」推到 30 分，落在 `YELLOW / AI-L2`。
  3 行的业务改动只有 10 分，仍是 GREEN——**小改动默认可以快**，这是有意设计。
- **只有文档封顶 20（只压体量分）。** 一页 900 行的大纲不会让服务挂掉。

## 档位到审查深度

| 档位 | 默认 | 升档条件 | 自动合并 |
|---|---|---|---|
| `GREEN` | `AI-L3` | 用了 `allow_red` → 至少 `AI-L2` 且不自动合并 | 允许，窗口来自策略（默认 60 分钟） |
| `YELLOW` | `AI-L2` | 命中 `public_api` / `migration` / 依赖 → `AI-L1` | 不允许 |
| `RED` | `HUMAN` | — | 永远不允许（策略写 true 会报错） |

`AI-L1` 与 `AI-L2` 的差别只有一条：**人要不要读 diff 摘要**。读，就是 L1；不读、只看自动化结果，就是 L2。

策略文件（`--policy`）能改的只有四样：`review` / `auto_merge` / `window_minutes` / `proof`，
外加 `always_red`、`thresholds`（只能调低）与 `sensitive_paths {add, except}`。
`except` 是唯一的「改松」通道：每条 `{pattern, path, reason, recheck_by}`、`pattern` 必须在 `RED_PATHS` 里、
`path` 是确切路径、最多 3 条、pattern 里含 auth/payment/login/session/jwt 的直接拒绝；
命中被摘模式的卡强制 `auto_merge=False` 且至少 `AI-L2`，输出里单列 `removed_sensitive`。
`auto_merge` 必须是真布尔；GREEN 的窗口只能加长；RED 的 `auto_merge`、`review` 改松一律 exit 2。**策略只能把门改严**：RED 的 `auto_merge` 写 true 直接 exit 2；
YELLOW 升档只升不降；`allow_red` 一旦用上就强制不自动合并。

## 误伤与豁免

敏感路径是子串匹配，误伤是设计的一部分：

| 真实文件 | 命中 | 处理 |
|---|---|---|
| `src/styles/tokens.css` | `*token*` | `allow_red` 写精确路径 + 理由 |
| `src/blog/author.ts` | `*auth*` | 同上 |
| `src/release-notes.ts` | `*release*` | 同上 |
| `src/badminton-score.ts` | `*admin*` | 同上 |
| `src/i18n/miami.ts` | `*iam*` | 同上（`iam` 属于受保护词，`except` 摘不掉，只能精确路径豁免） |

免责有三条硬约束，写在代码里：

1. **只接受精确路径**，写 `src/*` 会直接报错退出 2——一条通配符就能关掉整条硬规则。
   **认证 / 支付 / 密钥 / CI / 部署路径不许豁免**：`allow_red` 写了也不生效，改了照样 RED。
   判断认复数与驼峰（`payments/`、`authService.ts`、`(auth)/` 都算），所以作者模块 `author.ts` 仍可豁免。
2. **最多 3 条**，第 4 条直接报错。这条把「豁免越用越多」从口头提醒变成机器判据。
3. **用了豁免的卡不自动合并**，`review` 至少 `AI-L2`，输出首行写「本卡用了 N 条 allow_red 豁免」。

豁免的路径与理由都会出现在 `--json` 的 `allowed_red` 里，评审时能看到。
不要为了少几眼去改安装目录里的 `RED_PATHS`：升级即丢，而且没人知道你放宽了什么。

## `--git` 模式

`--git HEAD~1..HEAD` 只产出**文件清单**，产不出 `proof` 与 `rollback`，所以默认结果是 RED。
要在 CI 里用它，必须补上：

```bash
python scripts/blast_radius.py --git HEAD~1..HEAD \
  --proof "pytest -q -> 312 passed; fuzz 180s / 0 fail" \
  --rollback "revert 本 PR 的提交；无迁移"
```

重命名 `src/{auth => shared}/x.ts` 会展开成两条路径分别判，任一命中即 RED
（把认证代码搬出 auth 目录，也是认证改动）。

## 已知误差

- 行数取 `added + removed`，重命名会被算成整份重写。
- 路径匹配大小写不敏感，`SRC/Auth/x.ts` 一样命中。
- 不认识的语言扩展名按「非代码」处理，可能漏掉 `+10` 的缺测试提醒。
- 空 diff（`HEAD..HEAD`）返回 exit 2「输入不可用」——CI 里当正常事件处理时用 `|| true` 包一层。
- `proof` 只查形态（长度 + 结果痕迹），不查它是不是真的跑过；这一条在 SKILL.md 的「拦不住什么」里写明。
- 脚本不知道这个仓有没有历史包袱：同样的 60 分，成熟仓和新仓的风险不同，人要在 `notes` 里补一句。

## 先跑一遍自测

```bash
python scripts/blast_radius.py --self-test     # 80 个用例：64 正例 + 10 个必须被拒绝 + 6 个策略校准
```

反例覆盖：空 `files`、拼错的 flag、豁免没理由、豁免用通配符、file 没 path、缺行数、行数为负、以及「把 RED 的 auto_merge 改成 true」的松散策略。
这几个方向最容易写漏——**静默忽略一个拼错的 flag、或静默把行数当 0，都是静默降档**。
