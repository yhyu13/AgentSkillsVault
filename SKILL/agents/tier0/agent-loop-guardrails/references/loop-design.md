# Loop design: from Duolingo's iOS unit-test pipeline

Source: Kush Agrawal (Staff Software Engineer, Platform, Duolingo), "How AI Agents Shipped over 200k Lines of Tests on a 1.8M Line codebase", AI Engineer Code Summit 2026. Cross-checked against Duolingo's engineering blog post "How we built an automated unit test generation pipeline for iOS" (June 24, 2026).

## 1. Why unit tests, why now

- Duolingo ships iOS and Android weekly, runs more than 600 A/B experiments at any time, and both apps are more than 10 years old.
- Executable iOS app code grew from about 200K lines in 2019 to about 1.86M lines by late 2026, with the curve bending upward as AI-assisted coding picked up.
- Contributors grew from about 200 last year to more than 250 this year; many are backend engineers, Android engineers, PMs, and designers using tools such as Cursor and Claude Code.
- About 50% of the iOS codebase follows MVVM; the other half is legacy code being migrated. The MVVM half is the easiest to test, so the project focused there.
- The bottleneck shifted from writing code to verifying it. Unit tests sit at the base of the testing pyramid: cheap to write, fast to run, immediate CI feedback for agents, and living documentation of intended behaviour.

Starting coverage (March 2026):

| Slice | Coverage |
|---|---:|
| Overall unit test coverage | 11% |
| Repository | 11% |
| ViewModel | 9% |
| DataSource | 5% |
| Combined MVVM slice | 9% |

## 2. The five-step loop

Identify -> Write -> Verify -> Resolve -> Iterate. Each run should make the next batch better than the last.

1. **Identify** the files that most need tests.
2. **Write** tests with a coding agent.
3. **Verify** that tests are good quality and pass CI.
4. **Resolve** the PR: review, reviewer assignment, merge.
5. **Iterate** on CI and review feedback so the next batch improves.

`scripts/loop_audit.py audit` checks that a loop specification declares all five stages and the controls below. Missing stages are a critical failure.

## 3. Architecture in production

The system is a few Temporal workflows that coordinate through shared state stored in S3. Every box maps back to one of the five steps.

| Building block | Role |
|---|---|
| Temporal | Durable workflow orchestration and execution |
| Claude Code | Coding agent sessions |
| S3 | Shared state that keeps workflows in sync |
| GitHub | Actions, labels, PRs |
| Datadog | Observability over pipeline health |

Temporal is a durable workflow execution engine: workflows are normal Python code, a crashed worker resumes where it left off, and sessions can run from seconds to hours while calling GitHub, CI, S3, and cloud tools. The team relies on schedules (cron-like), composable child workflows for parallel fan-out, first-class retries and timeouts, and idempotency so the same file never gets two concurrent runs.

## 4. Four milestones

1. **Local validation** - prove an agent can do the job at all, with minimum automation.
2. **Scheduled backfill workflow** - generate tests for code already merged to main.
3. **PR lifecycle workflow** - get generated PRs merged instead of piling up.
4. **Label trigger** - let engineers request tests for new code in a PR.

## 5. Milestone 1: local validation

One local Claude Code command acted as orchestrator: it ran an Xcode build script to generate a coverage report, fed the report through a file-selection script, then handed each selected file to two sub-agents - one wrote tests, the other opened the PR. They ran the loop in two batches:

| Batch | PRs generated | Merged | Merge rate |
|---|---:|---:|---:|
| 1 | 17 | 8 | 47% |
| 2 | 40 | 19 | 48% |

The point was not the merge count; it was learning how agents fail and fixing those paper cuts before productionizing. Observed failure modes and fixes:

| Failure mode | Fix |
|---|---|
| Mixed Swift Testing and XCTest in one file | Clear agent rules on when to pick each framework |
| Concrete UserClient singleton passed around instead of a protocol | Migrated codebase to UserClientProtocol and added a lint rule |
| Swift 6 Sendable / concurrency errors | Prompt guidance: mock annotations such as @Sendable |
| Timing-based tests causing CI flakiness | Better rules and examples in the testing skills |
| Missing access control / try-throws issues | Clearer testing rules and examples (blog: access control, missing try/throws, publisher timing, Sendable) |

Fixing these improved CI pass rates for humans as well as agents, and the file-selection heuristics became the backfill scoring system.

## 6. Milestone 2: scheduled backfill workflow

The workflow does two jobs: Identify (left half) and Write (right half). It runs every few hours.

### Identify: fetch and score files

Every merge to main uploads an Xcode coverage report from GitHub Actions to S3. The selector script parses coverage for every Swift file and scores four signals:

| Signal | Weight | Meaning |
|---|---:|---|
| File type | 2.5x | Clean MVVM patterns (ViewModel, Repository, DataSource) upweighted; ambiguous types downweighted |
| Coverage gap | 0.5x | More uncovered lines = higher score |
| Size | -0.3x | Smaller files preferred |
| Module priority | 0.5x | Feature and Legacy libraries score highest; Core lower |

Then three filters from the talk run before generation:

- Skip a file that already has an open PR.
- Skip a file that already has a `*Tests.swift` file in the repo.
- Skip a file under a 30-day cooldown set after the lifecycle workflow gave up on it.
- In addition, skip UI code for now (the talk notes snapshot tests are a better fit there); the example spec encodes this as filters.exclude_file_types: ["View"] (not counted among the three published filters).

After filtering, the workflow takes the top 5 files per run.

### Write: fan out to child workflows

For each selected file, the backfill workflow starts a child workflow; each child calls a coding-agent workflow that launches a remote Claude Code session. Each agent reads the testing rule files (a 12-step testing process plus patterns for mock and fake generation), analyzes the source file, and generates the test file plus any needed mocks and fakes. The cloud coding agent runs on a low EC2 box with a code sandbox and MCP servers, and opens the PR on GitHub. Every generated PR carries the `generated-test` label and follows the same description template. The Temporal workers are Linux machines, so the agent cannot build or compile the Swift it writes there; this constraint later showed up as SwiftLint failures (see `references/pr-lifecycle.md`).

## 7. Results reported in the talk (November 2026)

| Metric | March 2026 | November 2026 |
|---|---:|---:|
| Overall unit test coverage | 11% | 24% |
| Repository | 11% | 72% |
| ViewModel | 9% | 58% |
| DataSource | 5% | 41% |
| MVVM slice | 9% | 59% |

Pipeline totals: **701 PRs merged**, **225K lines of test code**, **657 classes tested**. Since March the pipeline wrote **34% of new test files** and **44% of new test cases**.

The earlier blog post (June 2026) reported 250 merged PRs and about 85K lines of test code over 17 weeks, with 4,460 test functions across 233 classes and overall MVVM coverage from 9% to 30%. The talk figures are later snapshots of the same running pipeline; do not mix the two baselines in one claim.

## 8. The pattern generalizes

The same loop is being applied beyond unit tests: modernizing screens to MVVM and SwiftUI, migrating Android code to coroutines, and generating snapshot tests (the slide also lists modularization, Codable migration, and unit test generation). The reusable core is the loop plus its guardrails, not the Swift-specific prompt text.

## 9. Turn it into a spec

`examples/duolingo-ios-tests/loop.json` encodes this design; `examples/duolingo-ios-tests/README.md` maps each field back to the talk. Use `templates/loop-spec.template.json` as a starting point for another repository and `scripts/loop_audit.py` to check for missing controls.