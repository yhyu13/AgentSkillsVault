---

name: ds-blast-radius
description: "Find what a change could break outside its own diff, then prove the key safety fact by running real code. Use before shipping a risky or untrusted change, for 'what could this break', 'blast radius of X', or /ds-blast-radius. Use when the user names this skill."
version: "2026.11.15"
license: MIT
---

# ds-blast-radius

Listing callers is easy. The job is finding the breakage that a text search will not show, and proving the change is safe with a run instead of an argument.

## Steps

1. Read the change: the diff, the symbols it adds, changes or removes, and the behavior it now has that the diff does not spell out.
2. Find the one or two facts the change is safe because of, for example "this only removes cache entries that are already expired". Most risk clears if that fact holds. Spend your effort here.
3. Look where search stops. Read the source of libraries you call at their pinned version. Check timing: async ordering, teardown, retries. Follow data that leaves the code: API responses, database columns, file formats, config, other languages reading the same data.
4. Grade each key fact by how far you proved it:
   1. you said so (worthless alone),
   2. you pointed at a real file and line,
   3. you traced the failure path and showed it cannot be reached,
   4. you ran a script or test against the real code that fails loudly if you are wrong,
   5. you reproduced it in the running app.
5. Push each key fact to level 4 when it is cheap. Usually that is one small script calling the exact function in question.
6. Report: the key facts, their proof level with the command and output, any real breakage found, and what stayed unproven.

## Stop when

- Every key fact is at level 4 or higher, or you have said why it could not be, and the report is written.
- Or you found a real break. Report it with the repro and stop.

## Rules

- A convincing write-up is not proof. Show output.
- Do not fix anything here. Hand fixes to the normal flow.

## Boundary

Do not use for a comment or a typo.
Misuse delivers a "safe" claim about code you did not run.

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
