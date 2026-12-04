# 四层阶梯：一条要求该压进哪一层

## 四层的判据

| 层 | 落地物 | 合格判据 | 谁来维护 |
|---|---|---|---|
| `code` | 类型、接口、结构、不变量、状态机 | 写错就编译不过，或构造不出来 | 写业务代码的人 |
| `static` | lint 规则、单测、CI 检查、schema 校验 | 不通过就进不了主分支；失败信息能指向具体行 | 平台 / 团队 |
| `prose` | `AGENTS.md`、`CLAUDE.md`、技能规则、骨架清单 | 有锚点，agent 每次会话都能读到 | 团队负责人 |
| `human` | 人看一眼 | 每次都得有人在 | 你 |

四层不是质量等级，是**成本等级**：从 `code` 到 `human`，每次拦截的边际成本依次上升。

## 上移的五个判据

一条纠正出现过之后，按这个顺序问：

1. **能不能让编译器挡住？** 类型收窄、用枚举代替字符串、把可选参数改成必填。
2. **能不能让 CI 挡住？** 一条 lint 规则、一个单测、一个 grep 检查（`! grep -r "console.log" src/`）。
3. **能不能让 agent 每次都读到？** 写进 `AGENTS.md` 的一行判断，比写进提示词可靠。
4. **是否只与判断有关？** 口味、对外承诺、客户节奏 → 留在 `human`，写 `why_not`。
5. **上移的代价是否小于收益？** 一年出现一次的纠正，写 lint 规则让所有人每天多等两分钟，不值。

前三条走完再考虑第四条。跳过前三步直接说「这个只能人看」，通常只是没想。

## 反例对照表

| 现象 | 上移到 | 具体动作 |
|---|---|---|
| 第三次写「别用 any」 | `code` | 收窄边界类型；实在要留，开 `no-explicit-any` 并加 `// eslint-disable` 注释说明 |
| agent 总忘记导出 | `static` | 加一个「公开 API 快照」测试，漏导出就红 |
| 每次都手改 import 顺序 | `static` | `eslint-plugin-import` + `--fix` |
| 老在某个目录用错时区 | `code` | 把 `Date` 换成封装好的 `UtcInstant` 类型 |
| 老忘记跑迁移 | `static` | CI 里加 `alembic check`，漂移即失败 |
| 老写错产品名 | `prose` | 写进 `AGENTS.md` 的术语表，附一个正确示例 |
| 「发布前先问客户」 | `human` | `why_not`：客户侧节奏由客户定，编不成约束 |

## 什么不该上移到 `code`

把业务判断塞进类型系统，会让每次产品调整都变成重构。判断留在 `prose`（写成一句可读的规则）
或 `human`（写成 `why_not`），代码只承接**结构**、不承接**意图**。

## 账本怎么记

```jsonl
{"id":"c01","date":"2026-11-18","rule":"不要用 any 逃类型","layer":"code","evidence":"src/types.ts:42","seen":5}
{"id":"c02","date":"2026-11-19","rule":"提交前不要留 console.log","layer":"static","evidence":"eslint no-console","seen":3}
{"id":"c05","date":"2026-11-19","rule":"发布前先跟客户确认窗口","layer":"human","seen":4,"why_not":"客户侧节奏由客户定，写不成代码约束；每次发布前由客户经理在群里确认窗口，我负责记录结果。","recheck_by":"2027-01-31"}
```

- `seen` 是你记得的出现次数，不是精确统计；它只用来决定「该不该上移」。
  又犯一次就 `python scripts/correction_ladder.py --bump c01 corrections.jsonl`，别手改数字，
  更不要用 PowerShell 的 `echo >>` 追加（那会写成 UTF-16，读的时候乱码）。
- `evidence` 必须是**可定位**的东西，三种形态都认：
  `文件:行号`（`src/types.ts:42`）、`规则文件锚点`（`AGENTS.md#L18-L21`）、
  或**带前缀/工具名**的规则 id：`no-console`、`E501`、`eslint max-len`、`@typescript-eslint/...`。
  裸的规则名（`eqeqeq`、`max-len`）要写成 `eslint eqeqeq` 这种带工具名的形式。
  写 `aaaaaaaa`、`nope-x`、`aaaa-bbbbb` 都会被判 `C_NO_EVIDENCE`——这一支是前缀启发式，不是规则库查询；
  一个根本不存在的规则名（`no-nonsense`）也会通过，所以评审时仍要打开配置看一眼。
  规则 id 这一支是启发式（看前缀与长度），它证明不了那个规则真的存在——评审时仍要打开配置看一眼。
- 同一句 `rule` 出现多行时，`correction_ladder.py` 按归一化文本把它们并成一组，
  取**最高的一层**为准，其余标 `superseded`。所以上移之后不要删旧行——旧行是这条纠错的来路。
- **同一层只能有一行**：同规则同层两行判 `C_DUP_RULE`。又犯一次用 `--bump`（`seen` 加在那一行上），
  不要新增行——新增行会让「出现过几次」这个判断失效。
- `why_not` 只在 `layer=human` 时有意义，且必须同时给 `recheck_by`（`YYYY-MM-DD`）：
  理由 **≥24 字**（`C_THIN_WHY` 拦一个词）、不能有拖延词（`C_STALLED` 拦「以后/暂时/先这样」）、
  日期不能过期（`C_RECHECK_DUE`）、不能超过 180 天（`C_RECHECK_TOO_FAR` 拦「2099 年再见」）。
  挂例外的条目会出一条 WARN，并进周账——它是有意识的例外，不是一键静音。


## 样例里的日期是示例

`examples/corrections.jsonl` 的 `recheck_by` 写的是 `2027-01-31`。检查器要求它离「今天」不超过 180 天，
所以照抄样例到别的月份会报 `C_RECHECK_TOO_FAR` 或 `C_RECHECK_DUE`——**这不是 bug，是让你换成自己的复查日**。
想验证日期分支，用 `--today 2027-02-01` 看它怎么判。
