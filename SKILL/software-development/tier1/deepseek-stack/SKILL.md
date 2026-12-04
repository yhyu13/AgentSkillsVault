---
name: deepseek-stack
description: "Route a coding task to one of 29 child skills that make a cheaper model plan, check, and stop. Use when the user says deepseek stack, /ds-help, or names a ds-* skill. Do not use for video repack, slide design, or a task that already names a different installed skill. Children install by their own directory names."
version: "2026.11.15"
license: MIT
metadata:
  upstream: "https://github.com/aicodeking/deepseek-stack"
  children: 29
---

# deepseek-stack

This is the parent. It does not do the task. It picks one child, or tells you the named child does not apply.

Prices, percentages, and "about 30 points" from the source video are the speaker's claims. They are not rules of this pack.

## Pick one

Read `references/children.md`. Match the task to one row. Say the child name and the "Do not use when" cell you rejected.

If the user already named a child, open that child. Do not add a second child unless they asked.

If two rows match, use `ds-help` only to pick one, then stop routing.

## Install shape

Vault install copies each directory by its leaf name. The parent is `deepseek-stack`. Each child is `ds-*`, beside the parent, not inside it.

Name the skill. Do not point at a sibling directory. A side-by-side path works only when both copies happen to be installed together, and the vault checker marks that as an escape.

## Check

From this directory:

```bash
python scripts/check_pack.py
```

Exit 0 means 29 children, matching names, and an index that lists the same names. Exit 1 names the missing row. An empty `children/` directory fails. A child without the lines `Do not use` and `Misuse delivers` fails.

## Stop

- One child is chosen. Hand off. Do not keep routing.
- The task is outside this pack: video, slides, or a skill the user already named that is not in the index.
- `scripts/check_pack.py` exits 1. Fix the index or the child before telling anyone the pack is installed.

## Misuse delivers

Routing to two children at once produces two plans and no owner. Treating the speaker's prices as measurements produces a false cost comparison. Following a child that has no failing check produces a claim without output.

## What you keep

Keep the child name you chose and the checker line. `scripts/check_pack.py` prints `OK children=29` or the names that do not match. A summary that says the pack looks complete is not that line.

Use this parent when the user asks which of the 29 to run. Do not use it to perform the child. The child directories sit beside this parent after install, each under its own name. The vault installs by leaf name, so a child is found as `ds-verify-loop`, not as a path inside this folder.

If the index and the directories disagree, stop and fix the index. Do not invent a thirtieth skill. Do not drop a child because its text is short. The checker already rejects a child that lacks a stop, an exclusion, or a misuse line.

See `references/install.md` for the flat install rule.

## After install

Run the pack check from the installed parent directory. Then run one child check, `python scripts/check_child.py .` inside `ds-verify-loop`. Both must exit 0 before you tell the user the pack is ready.

The five groups are only a memory aid: core, loops, build, ship, understand. The index is the list. If a group count and the index disagree, the index wins.

Speaker claims that stay out of the rules: eighty percent of Opus, sixty percent at the start, thirty points for thinking, and the dollar prices. Say they are the speaker's claims when you repeat them.

The negative case is an empty child. It must fail:

```bash
python scripts/check_child.py fixtures/empty-child
```

That command exits 1. If it exits 0, the checker is wrong and the pack is not ready.
