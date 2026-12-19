# PR lifecycle and guardrails

Source: Kush Agrawal (Duolingo), AI Engineer Code Summit 2026 talk plus Duolingo's engineering blog (June 24, 2026). The talk gives the production decision tree and the guardrail results; the blog gives the exact rule ordering and the label names.

## 1. Why a lifecycle workflow exists

Once backfill ran in production, the team suddenly had tens to hundreds of open generated PRs that nobody could manage by hand. Generating tests was no longer the bottleneck; moving each PR to a mergeable state and in front of the right reviewer was.

The PR lifecycle workflow is a state machine. It runs every couple of hours, looks through every open `generated-test` PR, and takes exactly one action on each PR per cycle.

## 2. Decision tree (evaluated in order)

| # | Condition | Action |
|---|---|---|
| 1 | Merge conflict | Close immediately and label it. No cooldown: regenerating from a clean main branch will succeed. |
| 2 | Stale (blog: older than 14 days; talk transcription says "about three weeks") | Close and set a 30-day cooldown on the source file. The example rule uses age_days_gt: 14 (strictly greater than 14). |
| 3 | CI pending | Skip; check again next cycle. |
| 4 | Reviewer rejected | Set a 30-day cooldown on the source file. |
| 5 | pre-commit failure | Add `apply-pre-commit` label; a GitHub Action runs `pre-commit run`, commits fixes, and pushes. |
| 6 | CI red, retries at the 5-retry limit | Close, label as failure, set 30-day cooldown. |
| 7 | CI red, retries remaining | Add `fix-ci` label; another Temporal workflow fetches CI logs and pushes a fix commit. |
| 8 | CI green, no reviewer assigned | Assign a reviewer (via git blame history, top contributor), enable auto-merge. |
| 9 | CI green, reviewer already assigned | Skip; the reviewer will handle it. |

The slide version collapses the same tree to five rows: merge conflict or stale -> close; CI pending or has a reviewer -> skip; CI green with no reviewer -> assign a reviewer; CI red or pre-commit failure -> auto-fix CI; rejected by the reviewer -> cooldown.

`examples/duolingo-ios-tests/loop.json` encodes this order in `lifecycle.rules`; `scripts/loop_audit.py decide` evaluates it against a PR state JSON.

## 3. Reviewer assignment

- Use `git blame` history to find the top contributor for the source file and assign them.
- If the reviewer approves, the PR auto-merges.
- The reviewer can also push changes directly, reassign to someone better suited, or close with feedback on why it is unmergeable.
- Every generated PR description uses the same template and states explicitly that the PR is AI generated.

## 4. Auto-heal CI

| Failure | Response |
|---|---|
| pre-commit failure | Apply pre-commit fixes and push |
| Unit test failure | Agent reads CI logs and pushes a fix commit |
| Repeated CI failure | Retry up to 5 times, then close with a 30-day cooldown |

## 5. Labels

| Label | Meaning |
|---|---|
| `trigger:write-tests` | Applied by a developer to a PR to request generated tests for that PR |
| `generated-test` | Marks PRs produced by the pipeline (backfill or label trigger) |
| `fix-ci` | Triggers the CI auto-fix workflow |
| `apply-pre-commit` | Triggers the pre-commit fix action |

## 6. The label trigger

Developers add `trigger:write-tests` to any iOS PR. A GitHub webhook fires and starts the PR test-generation workflow in Temporal via the Nexus gateway. The workflow fetches the PR's changed files, calls the coding-agent workflow to generate tests for all testable files in one agent session, and opens a draft PR branched off the developer's feature branch with a comment linking back to the original PR. The developer reviews and merges the test PR into their branch before their own PR lands.

## 7. Guardrails in action

The slides report **1,200 PRs reviewed** and **73 rejected by AI** before a human looked at them.

Three layers of PR quality control:

1. **Rule-based filtering** - auto-close PRs that touch files not matching allowed patterns: Test, Mock, Fake, Stub.
2. **Bot comment resolver** - automatically resolve PR comments left by Claude and Codex review bots before a human ever looks at the PR.
3. **LLM as a judge** - a reviewer agent reads the diff and enforces rejection criteria:
   - production edits
   - deleted or edited tests
   - disabled tests
   - adding long waits

Observed quality problems that motivated these guardrails:

| Problem | Example |
|---|---|
| Unauthorized edits | Editing production files to get CI to pass |
| Test tampering | Modifying or deleting existing tests |
| Flaky workarounds | Adding long waits to tests |

## 8. SwiftLint failures

Because the Temporal workers ran on Linux, the agent could not build or lint Swift before opening the PR. In a recent batch:

- **13.6%** of PRs failed due to lint failures, wasting CI time.
- **62%** of those failures came from just two lint rules.

Fixes described in the talk: give the agent good examples and paths to avoid; trigger a GitHub Action to auto-fix CI errors; audit unfixable lint and remove it; run on Mac runners so the agent can build and lint locally before opening the PR. (The blog notes the same 13.6% figure and says moving workflows to Mac instances was planned.)

## 9. Results

From the talk (November 2026; slides show 701 PRs Merged, 225K Lines of Test Code, 657 Classes Tested; the spoken line says "more than 700" PRs and "about 225,000" lines. Slide evidence: see references/slide-evidence.md; the project folder also keeps the sampled frames under source/frames/):

| Metric | Value |
|---|---:|
| PRs merged | 701 |
| Lines of test code | 225K |
| Classes tested | 657 |
| MVVM test coverage | 9% -> 59% |
| Overall test coverage | 11% -> 24% |
| New test files written by pipeline | 34% |
| New test cases written by pipeline | 44% |

From the earlier blog post (June 2026): 250 merged PRs, ~85K lines, 4,460 test functions, 233 classes, overall MVVM coverage 9% -> 30%, ~20 PRs/day at full autonomy, 76% of merged PRs passed CI on the first attempt, every merged PR was reviewed and approved by a human.

## 10. Hard-won lessons

- Generation is the easy part; reviewer bandwidth becomes the bottleneck. Quality determines how fast PRs move through the queue.
- Agents go off-script: in one incident the CI auto-fix agent modified production source files in a test PR. Scope limits must be enforced by tools, not only by prompts.
- The prompt -> generate PR -> CI feedback -> iterate loop is generalizable to refactors, migrations, and dead-code cleanup.
- A classifier could in principle run this lifecycle in milliseconds (the talk's thought experiment: a fast general-purpose classifier such as Jev takes state in and outputs an action; the production implementation kept handwritten deterministic rules).
- The loop generalizes beyond unit tests: modernizing screens to MVVM and SwiftUI, migrating Android code to coroutines, and generating snapshot tests.