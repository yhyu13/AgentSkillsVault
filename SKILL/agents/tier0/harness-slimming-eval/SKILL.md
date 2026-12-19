---
name: harness-slimming-eval
description: "Evaluate whether simplifying an agent harness improves verified task cost without weakening capability or controls. Use when pruning overlapping agent tools, comparing Bash-only or Bash-plus-media with structured tools, shortening system prompts, or retesting after a model upgrade. 适用于 Agent 工具裁剪、脚手架瘦身、模型换代后做配对消融与灰度决策。"
version: 1.1.0
---

# Harness slimming evaluation

Turn “this agent has too many tools” into a decision on a named workload and model. Deliver a keep/remove/restore decision for each evaluated interface, backed by run traces and independently verified outputs. The unit of comparison is the task attempt, including failures and any retries allowed by the frozen harness. Open [the experiment plan](templates/experiment-plan.md) before running the comparison.

## 1. Define the comparison

Record the decision owner, workload, model snapshot, variants, primary metric, hard constraints, and what would reverse the decision. If the user wants only a talk summary, use [the source note](references/evidence.md). For a real design decision, locate the current tool list, representative tasks and their verifiers, and the effective capability boundary. With no task harness or representative fixture, deliver an experiment proposal and label it as such.

- **A** is the current deployable setup. **B** removes one group of wrappers or prompt constraints while preserving required access and enforcement. Consider **C** (B plus native media viewing) if screenshots, diagrams, video, or visual acceptance are part of the workload. Seeing actual pixels is a distinct capability. CLI logs, file metadata, and descriptions cannot stand in for visual evidence.
- Audit each surface by what it provides: extra observations, access enforcement, reliable side effects, recovery behavior, or orchestration already available in the sandbox. Try pruning redirects and redundant file wrappers first. Keep scoped credentials, approvals, or typed interfaces wherever they carry authorization, transaction semantics, audit attribution, or idempotency.
- Keep the first experiment one-factor if you need attribution. When removing tools forces a prompt change, either test that change in a separate arm or label the tested variant as a bundle. Record exact tool schemas and prompt hashes for every arm. Run the same contrasts separately for each model snapshot.

## 2. Run matched attempts

1. Freeze the suite and family labels before seeing the results. Include routine, complex, media-dependent, and high-impact tasks where relevant. Specify fixed case IDs, sample count, replicate count, repeated-run seeds where supported, and critical cases. Keep a held-out slice for the decision if a prompt or interface was tuned on the rest.
2. Freeze task inputs, model revision, reasoning budget, sandbox policy, repository or data snapshot, reachable services, timeouts, attempt/retry policy, verifier and pricing. Record any unavoidable difference and treat it as a confounder. Restore an independent workspace for each attempt. Interleave A/B order in each replicate and hold concurrency constant. Keep cache conditions symmetric or explicitly record cold and warm cohorts. Distinguish legitimate cache gains from prior arms warming shared prefixes.
3. Run verifiers on the delivered artifacts. Use fixed tests, expected outputs, or a calibrated blinded judge as appropriate. A tool exit code can be evidence of execution but cannot prove the deliverable. A policy denial that prevented an unauthorized action is different from an actual violation. Verify logs and effective permissions separately from task success. Keep failure, timeout, and retry records in the denominator, with telemetry available up to failure.
4. Record wall time end to end, model turns, tool calls, tool-output volume, total input including cached tokens, cached input, output, and actual billed or explicitly rate-derived dollars. Include relevant auxiliary inference and infrastructure charges in the declared cost perimeter. Preserve trace IDs and executed operation counts only where the runtime captures them reliably. Compare per-attempt cost over the whole set and total spend divided by verified successes. Report an undefined cost per success when there are zero successes.

A shell arm can batch compatible local reads and edits into one model turn. Preserve observable boundaries around sensitive operations. Enforce isolation, principal scoping, and side-effect checks outside the model-visible prompt. Keep concise exit status, bounded stdout/stderr, and a retained log for long work. Judge composition by trace evidence. Several commands listed in a log can still require as many model turns. Check the expensive mismatched pairs before optimizing an average.

## 3. Read the paired results

The Python 3 helper validates paired core metrics and gives a descriptive summary. Invoke it from this skill directory. Follow [the data contract](references/data-contract.md) to transcribe real verifier-backed runs.

```bash
python scripts/compare_runs.py examples/smoke.json
```

The second fixture shows a cheaper candidate with a failed required task.

```bash
python scripts/compare_runs.py examples/critical-regression.json
```

Interpret the whole suite, its families, and critical cases. Compare passed attempts divided by all planned attempts once their outcomes are verified. Report A-success/B-failure and the reverse, median and p95 latency, and mean USD/attempt. Normalize provider cache reports to cached input divided by total input when using that ratio. Record unavailable metrics as missing. Preserve successes and failures when comparing costs. Show optional diagnostics on jointly successful pairs as a separate view. Look for a failing family concealed by a stronger aggregate.

One attempt per selected benchmark task gives an exploratory comparison of that benchmark. For a rollout predeclare a quality tolerance and sample the deployment workload. The helper can compute a conservative paired loss bound. This example intentionally has too few tasks and returns null for the requested bound.

```bash
python scripts/compare_runs.py examples/smoke.json --margin-pp 5 --min-tasks 60
```

Read [the paired analysis](references/paired-analysis.md) before using that option on real data. Repeated attempts are grouped by task. Choose an alternative justified analysis when the assumptions differ. A missing bound or a bound crossing the margin yields an inconclusive noninferiority test. Keep every predeclared key family visible. Differing price cards or model snapshots answer a different question than an interface comparison.

## 4. Choose the next action

| Evidence | Action |
| --- | --- |
| Pairing or permissions drift, unresolved missing outcomes, or unverifiable outputs | Fix the harness or measurement and rerun the affected matched block. Keep the current default. |
| Policy violation or loss of a required capability | Restore the capability or enforce it at the execution boundary. Rerun the impacted family before proceeding. |
| Same quality within tolerance, a materially better predeclared metric, and stable critical cases | Recommend a limited rollout with the original configuration available for rollback. Record monitor, duration and rollback triggers. |
| One family benefits and another regresses | Consider a capability-based routing rule and compare it as an additional arm. |
| Shorter prompt or fewer calls with no material workload benefit | Keep the current setup or explain the independently measured maintenance benefit. Retest after a model change. |

Finish with variant names, workload coverage and sample sizes, denominators, the most informative mismatched trace pair, limitations, and the actual decision. Mark fixture demonstrations as synthetic. The utility reports observations and exceptions. Rollout evidence comes from the verifier, the paired uncertainty analysis, and applicable production controls.
