# Handoff — Skill Context Consolidation (2026-12-18)

## Current state

| Field | Value |
|---|---|
| Spec | .scratch/skill-consolidation/spec.md |
| Plan / tasks | .scratch/skill-consolidation/plan.md, tasks.md |
| Previous handoff manual found | none in this repo (searched handoff/交接 files; existing analysis dates to 2026-11-13) |
| Previous progress | 0% for this spec (no spec existed; baseline audit only) |
| Current progress | **10/14 tasks done (71%)**; 0 in review after final verification (A/B/C PASS); 4 pending (cutover, Go leaf, live eval, telemetry) |
| Vault | 320 leaves, 11 categories |
| Manifest | 120 active (86 A / 34 B) |
| Primary store | 332 top-level dirs / 362 files / 361 unique names; 121,740 chars (all) / 120,993 unique |
| Target hub surface | 22 hubs, 320/320 leaves, 5,752 chars ≈ 1.44k–1.64k tokens |
| Tests | python -m unittest tests.test_skill_consolidation -v: **13/13 OK** |
| Routing smoke | **53/56 = 94.6%** lexical baseline (50 positive incl. 6 Chinese + 6 negative) |
| Council | 3 models x 2 rounds + adversarial critic; see docs/skill-consolidation/council-review.md |

## Done
- Audit script + JSON/Markdown evidence (121,740 chars all / 120,993 unique; 16.9x Claude budget).
- 22-hub catalog and generated hub SKILL.md files; tricky-leaf misroutes fixed; prototype disambiguated.
- Clean preview store (docs/skill-consolidation/preview-store, 22 hubs only); verify-skill-hubs.py --strict passes.
- Manifest hub mode in build-manifest.ps1 (mode=hubs -> 22 entries + holdback) and hub rows in skill-tiers.txt.
- Installer / cutover planner / hub verifier scripts.
- 13 unit tests incl. reproducible generator, mapping assertions, manifest probe, installer pointer.
- Product manual, technical manual, rollout plan, roles folder, Mermaid graph, session plan, prompt refactor.
- HTML workbench + desktop/mobile Playwright screenshots.
- Council review log (two rounds + adversarial).

## Todo / next sessions
1. **T11 cutover (approval required)**: choose strict 22 (archive 204 vault-owned + 128 external) vs partial 150 (archive vault-owned only); update install-scope mode, build manifest, sync, verify. See rollout.md.
2. **T12 Go leaf**: add reviewed game-server-go skill; remove hub-game-server-go gap.
3. **T13 live model eval**: run 56 prompts (plus more Chinese prompts) through real model selection; compare to 94.6% lexical baseline.
4. **T14 usage telemetry**: record selected hub + opened leaf per turn; use to prune/merge hubs with evidence.
5. Merge/rename duplicate prototype; import or externalize mg-code-to-video decision.

- Pre-existing check_manifest failure: duplicate curated leaf name prototype (SKILL/software-development/tier0/pstack/prototype and SKILL/software-development/tier3/prototype). Not introduced by this work; route table disambiguates, merge/rename is a follow-up.

## Blocking questions
- Strict 22-hub target needs archiving the 128 external dirs too (including mg-code-to-video unless imported). Approve strict or partial?
- Approve moving 204 vault-owned dirs out of ~/.agents/skills into an archive (rollback available)?
- Who owns the Go game-server skill content (needs domain review)?

## Key commands
    python scripts/audit-skill-context.py --out-json docs/skill-consolidation/evidence/context-audit-2026-12-18.json --out-md docs/skill-consolidation/evidence/context-audit-2026-12-18.md
    python scripts/build-skill-hubs.py
    python scripts/eval-hub-routing.py --out docs/skill-consolidation/evidence/routing-eval-2026-12-18.json
    python scripts/verify-skill-hubs.py --preview-store docs/skill-consolidation/preview-store --strict
    python -m unittest tests.test_skill_consolidation -v
    python scripts/plan-skill-store-cutover.py --out-json docs/skill-consolidation/evidence/cutover-plan-2026-12-18.json --out-md docs/skill-consolidation/evidence/cutover-plan-2026-12-18.md
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-manifest.ps1 -Mode hubs -OutFile tmp/hub-manifest.txt -HoldbackOut tmp/hub-holdback.txt -Quiet
