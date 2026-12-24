# Handoff — Coarse Vault / Fine Vault (2026-12-18)

## Done this session
- Coarse vault scaffold at sibling AgentSkillsCoarseVault (not git-initialized).
- Discover (live + seeds + offline), ingest (commit tarball), evaluate (security/structure/fit/credential gate), export, cycle.
- C8 static verifier: scripts/verify_candidate.py -> receipts/*.json; does not execute third-party code.
- C7 small live sweep: 3 repos discovered; 1 repo ingested (9 skills) -> 0 recommend / 7 review / 2 quarantine.
- F4 hub recommender: scripts/recommend-hub-for-import.py (fixtures -> hub-video-code / hub-game-h5; stream-moderation -> hub-software-core low confidence).
- F5 approval-gated promotion: scripts/promote-from-staging.py; first real sample stream-moderation promoted to SKILL/software-development/tier2, receipt + INSTRUCTION.md + promotion record written.
- Fine vault leaves 319 -> 320; 22 hubs still; manifest remains 120 (stream-moderation in tier2 holdback); tests fine 15/15, coarse 3/3.

## Pending
- C8 runtime sandbox (currently static-only; runtime_verified=false).
- C9 semantic dedupe/clustering.
- C10 scheduler (Cindy scheduler) once user approves daily cadence.
- C11 user git init / remote / push for coarse vault.
- F6 force runtime receipt at promotion entry (currently static allowed with explicit flag).
- F7 usage telemetry feedback.
- F8 curate 3–5 real skills; decide whether stream-moderation stays as reference.

## Blocking questions
- Keep stream-moderation as a permanent fine-vault reference skill, or remove it after pipeline validation?
- Which domains to schedule first? Suggested: video-code, game-dev, agents.
- Allow runtime local verification in a sandbox? If yes, what commands/dirs are allowed?
