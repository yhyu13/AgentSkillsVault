---

name: ds-swarm
description: "Fan out N parallel workers on slices of a job or on a race, collect every result, and return one evidence-backed report. Use for wide coverage, audits, races between approaches or exploration, or for /ds-swarm, 'swarm this', 'split this across workers'. Use when the user names this skill."
version: "2026.11.15"
license: MIT
---

# ds-swarm

Split work that is wide but shallow across parallel workers, then merge their proven results into one report.

## Steps

1. State the done condition and the report the swarm must return.
2. Pick the shape. Partition the job into non-overlapping slices, or race N workers on the same brief, or both. For a race, decide up front how you will choose: first pass, rank all, or best one.
3. Write one brief per worker that stands alone: goal, exact slice, how to verify, what to report. When workers test specific commits, name the exact commit hashes and the measurement method.
4. Give every worker that writes files its own output location.
5. Spawn all workers at once. If the harness cannot run subagents, run the briefs one by one in fresh contexts.
6. Each worker reports PASS, ISSUES or BLOCKED with evidence: commands run and their output. ISSUES lists every provable issue, not just the first.
7. Collect results. Reject any result with no evidence or the wrong commit and respawn that worker once. A second miss is a recorded gap, not a pass.
8. Merge into one report: the verdict, each slice or arm with its evidence, gaps, and duplicates merged by root cause.

## Stop when

- Every slice has a result or a recorded gap and the report is written.
- Or a race has a winner under the rule from step 2.
- Never respawn a worker more than once.

## Rules

- Workers do not share writable state.
- A missing slice is never counted as passing.
- Report what workers proved, not what they claimed.

## Boundary

Do not use when slices share one file.
Misuse delivers parallel edits that overwrite each other.

## Check

From this directory, run:

```bash
python scripts/check_child.py .
```

Exit 0 means this file names a stop and a misuse. Exit 1 prints the missing line. Exit 2 means the command itself was wrong. An empty directory fails. Do not treat a missing script as a pass.

失败样子写在 `references/failure.md`。按那里的失败样子核对，再按 `scripts/check_child.py` 核对文件本身。

负例是没有停止标题的文件。检查器必须退出 1：

```bash
python scripts/check_child.py fixtures-not-here
```

路径不存在时退出 1，打印 MISSING SKILL.md。这只证明检查器会响，不证明任务做完了。
