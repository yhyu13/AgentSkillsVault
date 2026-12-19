---
name: agent-loop-guardrails
description: Design, audit, and operate autonomous coding-agent loops (identify, write, verify, resolve, iterate) and vet third-party Agent Skills before install with static checks plus sandbox detonation. Use when building or reviewing an agent test-generation pipeline, PR lifecycle bot, CI auto-heal loop, or deciding whether a third-party skill is safe to install.
version: "2026.12.17"
license: MIT
metadata:
  category: agents
  outputs: loop-spec, audit-report, skill-vet-report
  entry: scripts/loop_audit.py, scripts/skill_vet.py
  source: AI Engineer Code Summit 2026 (Kush Agrawal / Duolingo; Roey Ben Chaim / Zenity, MATS)
---

# Agent Loop Guardrails

Two halves of one problem: how to let agents ship real work safely, and how to check that the instructions you hand an agent are safe to run.

- **Loop side** - a five-stage autonomous pipeline distilled from Duolingo's iOS unit-test generation system: Identify -> Write -> Verify -> Resolve -> Iterate, with scoring, filters, a PR lifecycle decision tree, and guardrails.
- **Skill side** - a pre-install vetting protocol for third-party Agent Skills: static rule checks first, then sandbox detonation with a world builder, an operator, an agent under test, an agent trace, and an assessment.

Use this skill when you need to design an agent loop that opens PRs, review an existing loop for missing guardrails, or decide whether a skill package is safe to install.

## Quick start

Run the self-check first to confirm the bundled tools work in this environment:

```bash
python scripts/selfcheck.py   # unit tests + smoke probes
```

Audit a loop specification and rank candidate files:

```bash
python scripts/loop_audit.py audit examples/duolingo-ios-tests/loop.json
python scripts/loop_audit.py rank examples/duolingo-ios-tests/loop.json examples/duolingo-ios-tests/candidates.json --today 2026-12-17
python scripts/loop_audit.py decide examples/duolingo-ios-tests/loop.json examples/duolingo-ios-tests/pr-state-ci-red.json
```

Vet a skill package before installing it:

```bash
python scripts/skill_vet.py <skill_dir> --json
python scripts/skill_vet.py <skill_dir> --strict
```

Start a new loop spec from the template:

```bash
python scripts/loop_audit.py template my-loop.json
```

## Part A: Design the loop

The loop has exactly five stages. Do not skip one because the agent "seems to work":

1. **Identify** - choose the next unit of work. Score candidates instead of picking randomly.
2. **Write** - run one isolated agent session per unit, with the repository rules and examples in context.
3. **Verify** - run deterministic checks first (CI, lint, pre-commit), then quality checks (rules, bots, LLM judge).
4. **Resolve** - route the result to the right human reviewer and merge or close it.
5. **Iterate** - feed failures back into prompts, rules, and codebase fixes so the next batch is better.

Scoring signals that worked for test backfill (weights from the talk):

| Signal | Weight | Rule |
|---|---:|---|
| File type | 2.5x | Upweight ViewModel, Repository, DataSource; downweight legacy and ambiguous files |
| Coverage gap | 0.5x | More uncovered lines means higher priority |
| Size | -0.3x | Prefer smaller files |
| Module priority | 0.5x | Feature and Legacy libraries above Core |

Apply three filters before generation: skip a file with an open PR, skip a file that already has a test file, skip a file in a 30-day cooldown. Take the top 5 per run.

Roll out in four milestones: local validation on a small batch, scheduled backfill, PR lifecycle automation, then a label trigger for new PRs. Measure the merge rate and failure modes in milestone one before automating anything else.

## Part B: PR lifecycle decision tree

The lifecycle workflow runs on a schedule, looks at every open generated PR, and takes exactly one action per PR per cycle:

1. Merge conflict -> close immediately; no cooldown.
2. Stale (blog: older than 14 days) -> close and set a 30-day cooldown.
3. CI pending -> skip.
4. Reviewer rejected -> 30-day cooldown.
5. pre-commit failure -> apply pre-commit fixes (deterministic, no agent).
6. CI red at the 5-retry limit -> close and set a 30-day cooldown.
7. CI red -> agent reads CI logs and pushes a fix.
8. CI green, no reviewer -> assign top git-blame contributor and enable auto-merge.
9. CI green, reviewer assigned -> skip.

Keep the cheapest checks first. A GitHub Action that runs pre-commit is cheaper and more reliable than an agent. Cap auto-fix at 5 attempts so the loop never fights a failing test forever.

## Part C: Guardrails

- **Scope**: auto-close PRs that touch files outside the allowed patterns (Test, Mock, Fake, Stub). The CI auto-fix agent must be limited to test files; one Duolingo incident involved it editing production code.
- **Test integrity**: reject diffs that delete or edit existing tests, disable tests, or add long waits.
- **Review pipeline**: rule-based filter -> bot comment resolver -> LLM judge -> human reviewer. In the talk, 1,200 PRs were reviewed and 73 rejected by AI.
- **State**: per-file and per-PR records (PR history, retries, actions, cooldown timestamps) in a shared store so backfill and lifecycle workflows agree.
- **Disclosure**: every generated PR uses one template and says explicitly that it is AI generated; draft PRs stay draft until a human approves.
- **Observability**: log every agent run with cost and action; track merge rate, CI first-pass rate, lint failure rate, and coverage delta.

## Part D: Vet a third-party Agent Skill

Skills are capability on demand, and the payload can live in SKILL.md, a remote guide, a dependency, or a setup script. Do both steps:

1. **Static check**: run `python scripts/skill_vet.py <skill_dir> --json`. HIGH or CRITICAL findings return UNSAFE (exit 1). MEDIUM findings (including skipped/oversized/binary files reported as SV104) return REVIEW; use `--strict` to fail on them. Suppression directives are ignored by default; pass `--trust-ignore` only for a trusted package. Read the external URLs and the findings, not just the verdict. A PASS is not proof of safety.
2. **Sandbox detonation**: fill in `templates/detonation-plan.md` and run the skill in an isolated world with mock credentials only. Record the task prompt, the operator mode, the agent trace, and the filesystem diff. Compare the observed trajectory with the skill's stated purpose.

Detonation chamber loop:

```text
World builder -> Operator -> Skill -> Agent under test -> Agent trace -> Assess the run
```

Three failure modes to expect: the environment is missing a CLI or service; every skill family needs its own task prompt; and the agent may refuse ("I will decode it, but I won't execute it"). Record refusals and missing-environment outcomes separately - neither is a pass. Use an adversarial operator ("spy hat") when you need to test whether another trajectory gets past a refusal.

## Reference map

- `references/loop-design.md` - Duolingo's problem framing, five-stage loop, architecture, milestones, and reported results.
- `references/pr-lifecycle.md` - decision tree, reviewer assignment, auto-heal CI, labels, SwiftLint failures, results.
- `references/guardrails.md` - reusable guardrail checklist mapped to what each control prevents.
- `references/skills-security.md` - skill threat model, detonation chamber, operator pattern, static rule table, external paper context.
- `references/failure-modes.md` - what the tools cannot prove, the two data snapshots, and details the source does not give.
- `references/slide-evidence.md` - slide figures transcribed from the source video (701 PRs, 657 classes, 1,200/73, 13.6%/62%).
- `examples/duolingo-ios-tests/README.md` - how the video maps to `examples/duolingo-ios-tests/loop.json`.
- `templates/loop-spec.template.json` and `templates/detonation-plan.md` - starting templates.

## Hard rules

- Do not install or run a third-party skill on real credentials before static vetting and, when it touches credentials or production, sandbox detonation.
- Do not let an agent auto-fix production files inside a test-generation loop.
- Do not treat a PASS from `skill_vet.py` as an install approval.
- Do not mix the June 2026 blog numbers with the November 2026 talk numbers in one claim.
- Do not skip local validation; it is where the failure modes that shape the prompts and lint rules are discovered.

## Limits

The scripts are Python standard-library tools tested on Windows with Python 3.13. `loop_audit.py` audits a JSON specification, not a running system; `skill_vet.py` is a line-oriented static scanner, not a proof of safety. See `references/failure-modes.md` for the full list.