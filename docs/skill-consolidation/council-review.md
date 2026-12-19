# Council Review Log — Skill Context Consolidation

Date: 2026-12-18
Process: 3 independent reviewers on different models, at least two rounds each + adversarial critique.

| Reviewer | Model | Round 1 | Round 2 | Later verification |
|---|---|---|---|---|
| A | inherited default (gpt-6.3-astra family) | FAIL | **PASS** (follow-ups fixed) | not needed |
| B | openai/gpt-6-luna | FAIL | FAIL (findings fixed) | **PASS** (council-r3-B.md) |
| C | gpt-5.6-luna | FAIL | FAIL (4 findings fixed) | **PASS** (council-r3-C.md) |

Raw reports (scratch, local evidence):
- .scratch/skill-consolidation/council-r1-A.md / council-r1-B.md / council-r1-C.md
- .scratch/skill-consolidation/council-r2-A.md / council-r2-B.md / council-r2-C.md
- .scratch/skill-consolidation/council-r3-C.md (and council-r3-B.md if produced)

## Round 1 -> fixes

| Finding | Resolution |
|---|---|
| Cutover bypassed manifest/sync pipeline | install-scope.json mode=hubs recognised by build-manifest.ps1 -Mode hubs; probe test yields 22 hub rows + 350 holdback rows; hub rows added to skill-tiers.txt |
| Option A did not reach 22 hubs | rollout.md now states only strict Option B (archive 204 vault + 128 external) reaches 22; Option A is explicitly partial (150) |
| Hub misassignments | Fixed make-interfaces, aura/unsplash, ai-3d, okr, industry-analysis, video-production, family-edu, plus ai-video-production/anidoodle/guizang/motion-showreel -> hub-video-code and game-debug -> hub-game-h5; prototype rows disambiguated; tests assert tricky mappings |
| YAML parser leaked hyphenated keys | PyYAML with regex fallback; regenerated all artifacts |
| Stale metrics/deliverables | Audit regenerated: 121,740 all-file chars / 120,993 unique; 5,752 hub listing chars; 16.9x budget; roles folder created; task ledger aligned (14 tasks) |
| Weak tests | 13 unittest cases: fresh generation, path existence, tricky mappings, frontmatter, byte equality, manifest probe, installer pointer, set-hub-mode, archive+rollback, missing-payload/collision preflight, leaf resolution, broken-payload verifier, routing with 56 prompts (6 negatives, 53/56=94.6%, 0 false positives) |
| Non-portable leaf access | Hubs resolve vault root via YH_KB_SKILLS -> vault-root.txt -> ask user; installer writes vault-root.txt; test verifies every routed leaf resolves |
| Duplicate prototype | Route table shows prototype [pstack/prototype] and prototype [tier3/prototype]; merge/rename remains follow-up (pre-existing check_manifest issue) |
| 10-turn math under-specified | Added measured 10-turn figures: full store 347,830 uncached / 74,783 cached equiv; 22 hubs 16,430 / 3,533 |
| Uncited ~50-candidate assumption | Marked as inherited from 2026-10-25 pressure report and its unrefereed arXiv citation; treated as assumption |

## Round 2 -> fixes (A/B/C findings)

| Finding | Resolution |
|---|---|
| A: strict installer bypassed mode=hubs | install-skill-hubs.py --set-hub-mode writes install-scope mode=hubs and invokes build-manifest -Mode hubs; test uses temp scope file |
| A: sync pipeline vs vault-root.txt | documented installer as canonical cutover; sync alternative noted as relying on YH_KB_SKILLS or a follow-up pointer write |
| A: 4 code video skills in video-edit | moved ai-video-production, anidoodle, guizang-product-video-skill, motion-showreel to hub-video-code + assertions |
| A: verifier weak / hidden count | verify-skill-hubs.py validates SKILL.md, frontmatter, canonical bytes, vault-root.txt; hidden dirs reported and excluded from visible chars |
| A: test gaps | false_positives==0 asserted; preview test builds in temp; set-hub-mode test added; sync itself not run against real store (intentional) |
| A: planner --apply footgun | plan-skill-store-cutover.py is now dry-run only; --apply removed; installer owns destructive cutover |
| B: prune before archive | plan.md and rollout.md require archive before any -FullReinstall; installer performs transactional archive |
| B: rollback missing payload lost hubs | rollback preflights missing payloads and collisions, returns exit 2 with no changes; missing-payload test added |
| B: game-debug misroute | routed to hub-game-h5 + test |
| C: rollback partial on collision | preflight collision check + compensating rollback on move failure + multi-item test |
| C: council-review missing / stale | this file created and updated to final counts/verdicts |
| C: HANDOFF stale test count | updated to 13 unit tests / 13/13 |
| C: verifier payload | checks SKILL.md/frontmatter/canonical bytes/vault-root.txt + broken-payload test |
| B Round 3: build failure ignored | install-skill-hubs.py propagates build-manifest failure, restores previous scope mode, fails when build script missing; test added |

## Verified final checks
- python -m unittest tests.test_skill_consolidation -v: **13/13 OK**
- python scripts/eval-hub-routing.py: **53/56 = 94.6%**, 6 negatives, **0 false positives** (lexical baseline only; live model eval = T13)
- python scripts/verify-skill-hubs.py --preview-store docs/skill-consolidation/preview-store --strict: **22 hubs, 0 invalid, 0 non-hub dirs**
- python scripts/build-skill-hubs.py: 22 hubs, 320/320 leaves, 5,752 listing chars
- manifest hub-mode probe: 22 hub rows + 350 holdback rows
- Reviewer final verdicts: A PASS, B PASS, C PASS
- python scripts/check_manifest.py: only remaining failure is pre-existing duplicate leaf name prototype (not introduced by this work; tracked as follow-up)

## Final position
All three reviewers completed at least two rounds. The functional implementation and evidence are green; the remaining items are explicitly pending and not claimed as done: T11 real-store cutover (owner approval), T12 game-server-go leaf, T13 live model routing eval, T14 usage telemetry. Real-world precision and usage improvements remain unproven until T13/T14.
