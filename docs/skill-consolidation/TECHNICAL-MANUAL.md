# 技术手册：Skill Context Consolidation

日期：2026-12-18
范围：scripts/audit-skill-context.py、build-skill-hubs.py、eval-hub-routing.py、verify-skill-hubs.py、install-skill-hubs.py、plan-skill-store-cutover.py、build-manifest.ps1、docs/skill-consolidation/、tests/test_skill_consolidation.py

## 1. 架构

    SKILL/<category>/tierN/<leaf>/SKILL.md      (320 leaves, source of truth)
                |
                | scripts/build-skill-hubs.py  (regex includes + category defaults)
                v
    docs/skill-consolidation/hubs/<hub>/SKILL.md (22 installable front doors)
                |
                +--> hub-catalog.json     (exact leaf + external routes)
                +--> hub-listing.txt      (simulated always-on listing, 5,752 chars)
                +--> docs/skill-consolidation/preview-store (clean 22-hub preview root)
                |
                v
    cutover: install-scope.json mode=hubs
             -> build-manifest.ps1 -> 22 hub entries + holdback
             -> sync-skills.ps1 -FullReinstall -Yes -> 22 hubs in primary store
             -> verify-skill-hubs.py --strict

Design:
- Only hub descriptions enter the always-visible listing.
- Hub body is loaded only after selection; body contains one routing table.
- Each leaf is assigned to exactly one primary hub by path (duplicate leaf names disambiguated in the table).
- No leaf SKILL.md is modified.
- Vault root resolution: env YH_KB_SKILLS -> vault-root.txt next to installed SKILL.md -> ask user.

## 2. Current measurements (2026-12-18)

| Metric | Value | Source |
|---|---:|---|
| Vault leaves | 320 | SKILL/**/SKILL.md |
| Categories | 11 | SKILL/<category> |
| Manifest active | 120 (86 A, 34 B) | scripts/install-manifest.txt |
| Primary store | 332 top-level dirs / 362 SKILL.md / 361 unique names | ~/.agents/skills |
| Store metadata all files | 121,740 chars ≈ 30,435–34,783 tokens | audit JSON |
| Store metadata unique names | 120,993 chars ≈ 30,248–34,569 tokens | audit JSON |
| Manifest A bucket | 87 files, 35,998 chars | audit JSON |
| Manifest B bucket | 34 files, 16,317 chars | audit JSON |
| Holdback bucket | 84 files, 28,195 chars | audit JSON |
| Other/external bucket | 157 files, 41,230 chars | audit JSON |
| Cindy host listing | 388 entries, 26,284 chars ≈ 6,571–7,510 tokens | name+path only |
| Hub listing | 22 entries, 5,752 chars ≈ 1,438–1,643 tokens | hub-listing.txt |
| Hub coverage | 320/320 leaves, 0 orphan, 0 duplicate path | hub-catalog.json |
| Lexical routing smoke | 53/56 = 94.6% | eval-hub-routing.py |
| Unit tests | 13/13 OK | python -m unittest |

Token estimates are heuristics (chars/3.5 and chars/4), not provider tokenizer counts. Provider tokenizers differ, especially for Chinese text.

## 3. Commands

    python scripts/audit-skill-context.py --out-json docs/skill-consolidation/evidence/context-audit-2026-12-18.json --out-md docs/skill-consolidation/evidence/context-audit-2026-12-18.md
    python scripts/build-skill-hubs.py
    python scripts/eval-hub-routing.py --out docs/skill-consolidation/evidence/routing-eval-2026-12-18.json
    python scripts/verify-skill-hubs.py --preview-store docs/skill-consolidation/preview-store --strict
    python -m unittest tests.test_skill_consolidation -v
    python scripts/plan-skill-store-cutover.py --out-json docs/skill-consolidation/evidence/cutover-plan-2026-12-18.json --out-md docs/skill-consolidation/evidence/cutover-plan-2026-12-18.md
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-manifest.ps1 -Mode hubs -OutFile tmp/hub-manifest.txt -HoldbackOut tmp/hub-holdback.txt -Quiet

Tests use unittest because pytest is not installed on this host. Workbench screenshots: docs/skill-consolidation/evidence/workbench-desktop.png and workbench-mobile.png.

## 4. Hub generation rules

- Scan every SKILL.md under SKILL/; find a path component starting with tier; category is the preceding component.
- Parse frontmatter with PyYAML when available (fallback regex allows hyphenated keys), collapse whitespace, strip block scalar markers.
- Assign in HUBS order: first hub whose include regex matches "<category>/<name>"; otherwise first hub with that category in default_for.
- Error if orphan, duplicate path, empty hub, description >280 chars, listing >7,200 chars.
- Emit frontmatter name, description, version 1.0.0; body has Use when / Do not use for / How to route / External routes / Escalate / Gaps.
- Duplicate leaf names are labelled with path tail (e.g. prototype [pstack/prototype]).
- Generated mapping is recorded in hub-catalog.json, including external_routes (mg-code-to-video).

## 5. Listing budget

- Claude Code / Codex budget claims are inherited from docs/skill-capacity-audit/2026-10-25-skill-library-pressure.md (vendor docs + unrefereed arXiv preprint; treat the ~50-candidate threshold as an assumption). At 200k tokens, 2,000 tokens × 3.6 c/t = 7,200 chars.
- Codex documented budget: ~2% of window (14,400 chars at 200k tokens), or 8,000 chars when window unknown.
- Current 22-hub listing: 5,752 chars ≈ 1,438–1,643 tokens, within the 7,200 char budget.
- Full store: 121,740 chars ≈ 16.9× the 7,200 char budget.

## 6. 10-turn arithmetic

For a 20,000-token stable skill listing:
- Uncached: 10 * 20,000 = 200,000 input tokens.
- Cached (illustrative 1.25x write + 0.1x read): 20,000*1.25 + 9*20,000*0.1 = 43,000 equivalent input tokens.
For the measured full store (34,783 tokens at 3.5 c/t):
- Uncached: 347,830 input tokens; cached illustrative ≈ 74,783 equivalent.
For the 22-hub listing (1,643 tokens at 3.5 c/t):
- Uncached: 16,430 input tokens; cached illustrative ≈ 3,533 equivalent.
- Caveat: caching is provider/harness-specific and does not free context window; if the skill list changes each turn, cache hits drop.
- Local Cindy telemetry sample (1,033 assistant messages that exposed a usage object) has median total ~295,179 tokens and median cacheRead ~310,528 across mixed models; fields are provider-defined and cacheRead can exceed a message's reported total, so this is illustrative, not a controlled benchmark.

## 7. Hub mode integration and cutover

- scripts/install-scope.json has mode "skills" (default) or "hubs" (approved cutover).
- In hubs mode, build-manifest.ps1 reads hub-catalog.json, writes 22 entries:
  <hub-id>|docs/skill-consolidation/hubs/<hub-id>|A
  and writes install-holdback.txt with curated + vendor leaves.
- sync-skills.ps1 -FullReinstall -Yes installs the 22 hubs and prunes vault-owned holdback names from the primary store.
- scripts/skill-tiers.txt contains the 22 hub rows (A) so verify-capacity accepts the manifest.
- 204 vault-owned top-level dirs vs 128 external dirs: hub mode only prunes vault-owned holdback names; strict 22-hub requires archiving external dirs too (install-skill-hubs.py --archive-mode all --confirm-archive after owner approval).
- verify-skill-hubs.py --strict enforces 22 hubs present and 0 non-hub dirs; preview store passes, current real store intentionally fails until cutover.

## 8. Known limitations / next tasks

- No skill invocation telemetry exists; real usage rate is unknown (T14).
- Lexical routing test is a smoke test, not a live model evaluation; 3 positive misses (T01, T04, T38), 6 negatives with 0 false positives, 94.6% baseline (T13).
- No Go game-server leaf exists; gap recorded in hubs and handoff (T12).
- Duplicate leaf name prototype remains in two paths; hub table disambiguates; merge/rename is a follow-up.
- External mg-code-to-video is not in vault; hub-video-code lists it as optional external route.
- Preview store lives in tmp/ and is regenerated by build-skill-hubs.py.
