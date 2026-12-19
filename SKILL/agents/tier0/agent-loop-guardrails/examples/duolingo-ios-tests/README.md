# Example: Duolingo iOS unit-test pipeline

This folder turns the first half of the source talk into an auditable loop specification.

Source: Kush Agrawal (Duolingo), "How AI Agents Shipped over 200k Lines of Tests on a 1.8M Line codebase", AI Engineer Code Summit 2026.

| Video / slide fact | Field in loop.json |
|---|---|
| Five-step loop: Identify, Write, Verify, Resolve, Iterate | stages |
| Dev label trigger:write-tests; generated-test label on draft PRs | trigger |
| Scoring: file type 2.5x, coverage gap 0.5x, size -0.3x, module priority 0.5x | scoring |
| Skip open PR, existing test file, 30-day cooldown, UI code (View); top 5 files per run | filters |
| Decision tree: conflict, stale, CI pending, green, red, pre-commit, rejected | lifecycle.rules |
| Rule-based filter, bot comment resolver, LLM judge, test-only auto-fix scope | guardrails |
| Per-file and per-PR JSON state in S3 with retry counts and cooldown timestamps | state_store |

## Run it

    python scripts/loop_audit.py audit examples/duolingo-ios-tests/loop.json
    python scripts/loop_audit.py rank examples/duolingo-ios-tests/loop.json examples/duolingo-ios-tests/candidates.json --today 2026-12-17
    python scripts/loop_audit.py decide examples/duolingo-ios-tests/loop.json examples/duolingo-ios-tests/pr-state-ci-red.json

The ranking is a demonstration of the published weights on synthetic candidates; it is not a reconstruction of Duolingo's real scoring output.