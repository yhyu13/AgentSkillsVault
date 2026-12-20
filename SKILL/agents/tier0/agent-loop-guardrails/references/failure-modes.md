# Failure modes and honest limits

This file lists what the bundled tools cannot prove, which numbers are snapshots, and which details the source talks did not specify. Read it before quoting a verdict as certainty.

## 1. What skill_vet.py cannot see

- It is a line-oriented static scanner. It does not execute code and does not follow remote guides or install packages.
- It detects the listed regex signals only. A skill can be malicious without matching any rule: encoded payloads split across lines, runtime-generated strings, a benign-looking dependency, or a remote instruction fetched after installation.
- SV004 (secret exfiltration) scans the whole file with a 300-character window and attributes the finding to the start line of the match; it covers network-first, environment-first, and secret-first pipe/base64/semicolon forms, but a secret read and a network call farther apart than that window (or split across unrelated commands) can still be missed. SV001 merges backslash line continuations everywhere and PowerShell backtick continuations in .ps1/.psm1 files, and covers multi-stage pipelines for both curl/wget and iwr/irm/Invoke-WebRequest/Invoke-RestMethod.
- SV005 (secret-shaped token) matches known prefixes and private-key headers; it cannot tell a real key from a test fixture, and other formats are missed.
- SV007 (invisible Unicode) flags zero-width and bidi characters; a leading UTF-8 BOM is stripped before scanning and is not flagged.
- Suppression directives (`skill-vet: ignore`) are ignored by default so an untrusted package cannot suppress its own findings. Pass `--trust-ignore` only for a trusted package whose documentation needs to mention an anti-pattern.
- A PASS means "no known static red flags". It is not an install approval. Use the detonation plan for anything that touches credentials or production data.
- Every regular file is examined regardless of extension (including dotfiles such as `.env`). Files that cannot be scanned (larger than 2 MB, binary, unreadable) are reported as SV104 MEDIUM and force at least REVIEW; non-UTF-8 text is decoded with replacement so content rules still run, plus an SV104 notice. Directory and file symlinks, and Windows junctions (Path.is_junction; a FILE_ATTRIBUTE_REPARSE_POINT fallback is used only when Path.is_junction is unavailable, i.e. Python < 3.12), are checked explicitly for escapes (SV101). os.walk errors (for example an unreadable directory) are reported as SV104 rather than silently skipped. Directories in the skip list (__pycache__, .git, node_modules) are not recursed into but are reported as SV104 MEDIUM so a package cannot hide content there and still pass.
- Running the scanner on this package itself will flag its own detector regexes, tests, and deliberately risky example; it is meant to scan a target skill directory.

## 2. What loop_audit.py cannot prove

- `audit` checks a JSON specification, not a running system. A spec can declare every guardrail and the implementation can still ignore them.
- `rank` implements the four published weights and three filters. Duolingo's real selector also skipped UI code (snapshot tests fit better) and used internal module priorities; treat the ranking as a worked demonstration, not a reconstruction of their production scorer.
- `decide` implements the decision tree as data-driven rules. The real pipeline runs on Temporal with GitHub webhooks and S3 state; this tool does not call GitHub, CI, or S3.
- The weights (2.5x, 0.5x, -0.3x, 0.5x), retry limit (5), and cooldown (30 days) come from one iOS codebase; the example adds a UI exclusion (filters.exclude_file_types) on top of the three published filters. lifecycle.stale_days and lifecycle.max_retries are checked for consistency with the matching age_days_gt / retries_gte rules; mismatches fail the audit. Another language, test framework, or team size may need different values.
- The default rule order puts reviewer rejection and pre-commit failure ahead of the "CI green with reviewer" skip, so those branches are reachable in a single decision pass. The talk's slide version collapses the tree into five rows; the blog gives finer ordering.
- The stale threshold differs by source: the June 2026 blog says "stale (>14 days)"; the talk audio is transcribed as "open for about three weeks". The example spec and templates/loop-spec.template.json both use the strict >14 boundary (condition age_days_gt: 14, so integer age 15+ closes). lifecycle.stale_days and lifecycle.max_retries are consistency-checked against the matching age_days_gt / retries_gte rules and fail the audit on mismatch; confirm which value your team intends.

## 3. Detonation is not a proof either

- A sandbox only shows what happened in that world. Missing CLIs, absent services, or an empty project can make a skill look harmless or broken.
- Every skill family needs its own world and operator prompt; a generic task prompt is not enough.
- An agent refusal ("I will decode it, but I won't execute it") is an outcome to record, not a pass. An adversarial operator exists to test whether a different trajectory changes the outcome.
- Never plant real credentials. Mock values only, in an isolated environment with a recorded network policy.
- The talk does not publish a per-skill result table for the detonation run; it explains the chamber design, the three problems, and the operator/adversarial-operator fixes.

## 4. Two snapshots of the same pipeline

| Source | Date | PRs merged | Test code | Classes | Overall coverage | MVVM coverage |
|---|---|---:|---:|---:|---:|---:|
| Duolingo blog | 2026-06-24 | 250 (17 weeks) | ~85K lines, 4,460 test functions | 233 | not reported | 9% -> 30% |
| Talk slides | 2026-11 | 701 | 225K lines | 657 | 11% -> 24% | 9% -> 59% |

Do not mix the June and November numbers in one claim. The talk is the later snapshot.

## 5. Details the source does not give

- Full prompt text for test generation, the LLM judge, or the CI fix agent.
- Exact S3 JSON schema beyond per-file and per-PR records with PR history, retry counts, actions, and cooldown timestamps.
- The full list of the 12 testing rules and the two SwiftLint rules behind 62% of lint failures.
- Exact per-skill counts for the second half of the video (detonation results); the talk describes the chamber design and problems rather than publishing a per-skill dataset in the slides shown.

If a downstream task needs one of these, label it as an inference and test it rather than presenting it as the speaker's words.

## 6. Portability

- Both scripts use the Python standard library only and are tested on Windows with Python 3.13. They target Python 3.9+ syntax; macOS and Linux were not executed in this delivery.
- The tests build their fixtures in temporary directories; no real tokens are stored in the package. guardrails.max_retries must match lifecycle.max_retries when both are present, and stages must be exactly the five names in order.
- rank() defaults --today to the system date; pin --today in CI for reproducible cooldown decisions.
- CLI output is reconfigured to UTF-8 (errors=backslashreplace) so findings containing invisible characters do not crash on a GBK console.
- A fractional cooldown_days is rejected everywhere; rank and decide reject an explicit cooldown_days of 0 with InputError, while audit marks a zero cooldown as a failed filters check (FAIL score). A missing cooldown_days defaults to 30. filters.cooldown_days and guardrails.cooldown_days must agree. filters.exclude_file_types defaults to ["View"] when omitted; pass an explicit empty list to disable UI exclusion.