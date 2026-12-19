# Guardrail checklist for autonomous agent loops

Use this checklist when designing or reviewing any loop that lets an agent open PRs, push commits, or run CI. Each control maps to something that went wrong (or was measured) in Duolingo's pipeline.

## 1. Scope controls

| Control | What it stops | Evidence / origin |
|---|---|---|
| Allowed-path filter on every diff: only Test, Mock, Fake, Stub files | Production edits sneaking into a test PR | Rule-based filtering; one CI auto-fix agent did edit production files |
| Test-only scope for CI auto-fix commits | Auto-heal widening into production code | Duolingo incident + blog lesson |
| Deterministic decision tree, one action per PR per cycle | Loops that flip-flop or take multiple conflicting actions | Lifecycle state machine |

## 2. Test integrity controls

| Control | What it stops |
|---|---|
| Reject deleted or edited existing tests | Test tampering to make CI pass |
| Reject disabled/skipped tests | Silent coverage loss |
| Reject long waits / sleeps | Flaky-workaround tests |
| Require the test file plus generated mocks/fakes in the same PR | Incomplete, non-compiling output |
| Explicit framework rules (for example Swift Testing vs XCTest) | Mixed-framework files from early batches |
| Prompt rules for concurrency annotations and timing | Sendable errors and flaky timing tests |

## 3. Review pipeline (cheapest first)

1. **Rule-based filter** - deterministic path and pattern checks; auto-close violations.
2. **Bot comment resolver** - automatically resolve comments from Claude and Codex review bots before a human sees the PR.
3. **LLM-as-judge reviewer** - reads the diff against explicit rejection criteria (production edits, deleted/edited tests, disabled tests, long waits).
4. **Human reviewer** - assigned by git blame to the top contributor of the source file; approves (auto-merge), pushes changes, reassigns, or closes with feedback.

In the talk: 1,200 PRs reviewed, 73 rejected by AI.

## 4. Retry, cooldown, and state

| Control | Recommended default | Why |
|---|---|---|
| Max CI retries | 5 | Stop burning CI on a file that keeps failing |
| Cooldown after give-up or rejection | 30 days | Let the codebase and prompts change before retrying |
| Cooldown after stale close | 30 days | Avoid immediate regeneration of an ignored file |
| No cooldown after merge conflict close | n/a | Regenerating from clean main is likely to succeed |
| Per-file and per-PR state record | S3 JSON or equivalent | Tracks PR history, retry counts, actions, cooldown timestamps |
| Idempotency key per file | workflow run ID | Prevents two concurrent runs on the same file |
| Stale threshold | 14 days | Close PRs nobody is acting on |

## 5. Trigger and disclosure

- Label trigger (for example `trigger:write-tests`) on a developer PR creates a draft test PR branched off the feature branch, with a comment linking back.
- Generated PRs carry a `generated-test` label for filtering and lifecycle handling.
- Every PR description uses the same template and states explicitly that the PR is AI generated.
- Generated PRs are draft PRs until a human approves.

## 6. Observability

- Datadog (or equivalent) dashboard for pipeline health.
- Per-agent-run event logs for what each run is doing and what it costs.
- Metrics worth tracking from day one: merge rate, CI first-pass rate, lint failure rate, reviewer rejection count, coverage delta, PRs merged, lines of test code, classes tested.

## 7. Rollout order (do not skip)

1. **Local validation** - run the agent locally on a small batch; measure merge rate and failure modes. Duolingo's first two batches merged 8/17 and 19/40 (~50%).
2. **Scheduled backfill** - only after the failure modes from step 1 are fixed in prompts, lint rules, or codebase structure.
3. **PR lifecycle** - only once open PRs exceed what humans can manage by hand.
4. **Label trigger** - let developers request tests for new code.

## 8. Audit with the bundled tool

`scripts/loop_audit.py audit` scores a loop spec out of 10 and fails on missing critical controls:

- five stages present (identify, write, verify, resolve, iterate)
- trigger labels defined
- four scoring signals with correct direction (size weight negative)
- open-PR, existing-test, and cooldown filters
- lifecycle rules covering all nine decision probes
- guardrails: rule-based filter, bot comment resolver, LLM judge, scope limit, test-only auto-fix, retry limit, cooldown
- state store with per-file and per-PR records and cooldown tracking

Missing any critical item returns exit code 1.