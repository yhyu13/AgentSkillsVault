# 改动卡

一条改动一张卡。**卡上的 `band` / `review` / `score` 不要手算**：

```bash
python "$S/scripts/blast_radius.py" my-cards/change.json --json | \
  python -c "import json,sys; d=json.load(sys.stdin); print(d['band'], d['review'], d['score'])"
python "$S/scripts/blast_radius.py" --check-card my-cards/change.json   # 卡与重算是否一致
```

`$S` 是技能安装目录（见 SKILL.md 的「安装位置」）。`--check-card` 返回 0 说明卡一致且不是 RED；差一张 RED 卡返回 1 是正常的。

下面这张卡是**跑过脚本**的 GREEN 样例，可以照着改：

```json
{
  "id": "PR-2041",
  "title": "购物车空状态：改写提示语并补测试",
  "loop": {
    "signal": "Slack #growth 里有人问「空购物车为什么像报错」",
    "ticket": "LIN-4821",
    "reproduce": "cloud agent 在副本环境截了空购物车的图",
    "change": "src/ui/empty-state.tsx",
    "prove": "playwright tests/empty-state.spec.ts 先红后绿；fuzz 3 分钟 0 失败",
    "report": "Slack 线程回帖 + 工单状态改为 review"
  },
  "files": [
    {"path": "src/ui/empty-state.tsx", "added": 34, "removed": 11},
    {"path": "tests/empty-state.spec.ts", "added": 62, "removed": 0}
  ],
  "tests_changed": true,
  "flags": {
    "payment": false,
    "auth": false,
    "data_delete": false,
    "migration": false,
    "public_api": false,
    "dependency": false
  },
  "proof": "playwright tests/empty-state.spec.ts -> 改前 3 failed / 改后 9 passed；fuzz 180s / 0 fail",
  "rollback": "revert src/ui/empty-state.tsx 与 tests/empty-state.spec.ts；无迁移，无数据变更",
  "band": "GREEN",
  "review": "AI-L3",
  "score": 8,
  "auto_merge": true
}
```

## 填写规则

- 示例刻意挑了**展示层文案**的改动：涉及计价、结算、优惠券的改动必须 `payment:true`（哪怕只改前端），
  那条会直接 RED。先拿一个真·安全的例子把流程跑通，再去做红区的活。
- `id` / `title` / `files`（每项含 `added` / `removed`）/ `proof` / `rollback` 必填。
  `files` 漏行数会直接报错；`proof` 与 `rollback` 缺了会短路成 `RED`——缺信息就是风险。
- `flags` 可以整块省略（等于全 false），但**只认六个名字**：`payment` / `auth` / `data_delete`
  （命中即 RED）、`migration` / `public_api` / `dependency`（加分）。
  **拼错的名字会让脚本直接报错**——静默忽略一个拼错的 flag，就是静默降档。
- `tests_changed` 声称改了测试时，`files` 里必须真有测试文件；对不上按未改测试算，并在理由里写明。
- `proof` 至少 12 个字符且写成「命令 + 结果」。缺 proof 的改动**一律按 RED**，这是短路，不参与算分。
- `rollback` 写具体动作（revert 哪个文件、回滚哪个迁移），不写「回滚即可」。
- 明显被误伤的敏感路径，用 `allow_red` 逐条豁免：**只接受精确路径、最多 3 条**，
  用了豁免的卡不自动合并、至少 `AI-L2`。理由写进卡里，评审时能看到：

```json
"allow_red": [
  {"glob": "src/styles/tokens.css", "reason": "design token 表，不含任何凭据"}
]
```
