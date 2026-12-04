# 发布门：什么可以自动发，什么必须人签字

## 一、三类改动

| 类 | 判定 | 处置 |
|---|---|---|
| 维护类 | 用户报的 bug、性能、文案、依赖升级、日志、测试 | 工厂直接复现—修复—合并—发布，无人值守也可以 |
| 核心体验类 | 用户每天都要接触的界面元素：主界面、按钮位置、导航、默认值 | **人签字**。内部先大量自用，改动要相处够久 |
| 高风险类 | 计费、定价、权限、鉴权、数据迁移、对外承诺 | 人签字 + 证据（测试、回滚方案、影响面） |

分不清就归到「核心体验类」。误判成本不对称：多等一天不会出事，错发一次会被记很久。

## 二、判定顺序（`scripts/ship_gate.py` 就是按这个顺序，逐条对应）

```text
0 改动自述 kind = high-risk / freeze     → 冻结（exit 3）；自述只能让判定更保守
1 命中 freeze_paths                     → 冻结（exit 3），要人签字 + 回滚方案
2 internal_verdict 不在 passing_verdicts → 挂起（exit 2，rule=passing_verdicts）
3 tests 不在允许名单                     → 挂起（exit 2，rule=passing_tests）
4 reverts 缺失 / ≥ reverts_downgrade     → 挂起（exit 2）/ 人签字（exit 2）
5 命中 core_paths（或 kind=core）
   5a internal_days < internal_days_min  → 挂起（exit 2，rule=internal_days_min）
   5b 否则                              → 人签字（exit 2，rule=core_paths）
6 其余                                   → 自动合并（exit 0）
```

四个容易读错的地方：

- **顺序是先严后宽**：命中核心体验**不会**跳过评价、测试和回滚检查。一个测试失败的核心界面改动，拿到的是 `hold`（rule=passing_tests），不是「等签字」。
- **`reverts` 必须显式写**：缺这个字段不是 0，是「未知」，未知就挂起（rule=reverts_missing）。没有回滚历史就写 `"reverts": 0`。
- **`internal_verdict` 是白名单**：只有 `positive` 放行；`mixed`、`unknown`、`n/a`、没填，一律不发。
- **`kind` 是自述，只能往保守方向推**：写 `high-risk` 会冻结，写 `core` 会走人签字。绝不能靠 `kind: "fix"` 换来自动合并。

## 三、路径怎么写（这是最容易配错的地方）

匹配按**路径段**，不按字符前缀：

| 你写的键 | 命中 | 不命中 |
|---|---|---|
| `auth` | `auth/x.ts`、`src/auth/x.ts`、`packages/auth/deep/x.ts`、`src/auth.ts` | `src/author.ts`、`src/authz.ts` |
| `services/payments` | `apps/services/payments/x.ts` | `services/x.ts` |
| `ui` | `ui/button.css`、`apps/web/ui/x.tsx` | `build/…`、`utils/x.ts` |

规则：单词键按「路径段相等」或「去扩展名后的段相等」匹配（`billing` 命中 `src/billing.ts`）；多词键按「路径片段出现」匹配；大小写不敏感。**宁可多冻结**——把 `pricing` 写在 `src/pricing/calculator.ts` 里，也是冻结，这方向错得起。

`.github/workflows/ci.yml` 这类点目录会被规范成 `github/workflows/ci.yml`，仍然可以匹配 `github` 或 `workflows/ci.yml`。

## 四、参数（写在 `templates/ship-policy.json`）

| 键 | 含义 | 建议起点 |
|---|---|---|
| `freeze_paths` | 冻结路径 | `infra` `migrations` `auth` `billing` `pricing` `secrets` `github` |
| `core_paths` | 核心体验路径 | `ui` `components` `theme` `onboarding` |
| `internal_days_min` | 核心界面内部自用天数 | 7 |
| `passing_verdicts` | 哪些内部评价算通过（白名单） | `positive` |
| `passing_tests` | 哪些测试结果算通过 | `pass` |
| `reverts_downgrade` | 30 天内同类回滚几次降级 | 2 |
| `review_budget_tokens` | 单次审查 token 上限 | 10000000 |
| `on_exceed` | 超预算怎么办 | `stop_and_encode` |

政策文件是 JSON。写成标量（`"passing_verdicts": "positive"`）会被直接拒绝（exit 4），不会被当成子串匹配。数值键写成 `"七天"` 之类同样 exit 4。

## 五、两条反面经验

- **「上周末顺手做了个 PR」不是发布理由。** 东西做出来不等于该合并；零散副项目拼起来的产品会像科学怪人。
- **内部评价好坏参半就是不发。** 「内部都没形成契合」的东西，发出去只会让用户替你发现。

## 六、发布之后

自动发布不等于不管。要求：

- 每次自动发布留一条可检索的记录（改了什么、哪条规则允许它发）。
- 有回滚开关，且回滚本身也自动（否则凌晨出问题时没人）。
- 同类改动 30 天内回滚 ≥ 2 次，自动降级为人工签字，直到查明原因（`change.json` 的 `reverts` 字段按这个口径填）。

## 七、这个门的边界

`change.json` 通常由 bot 自己生成。所以它是**流程闸门，不是安全边界**：伪造一个 `tests: "pass"` 就能过。真正拦得住的是权限收敛、CODEOWNERS 和「它拿不到生产凭据」。发布门的作用是让正常路径默认保守，不是防恶意。
