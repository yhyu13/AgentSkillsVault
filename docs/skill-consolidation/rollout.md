# Rollout Plan (NOT EXECUTED IN THIS SESSION)

## Why not executed
The real primary store is a shared, user-owned directory. Vault policy says routine sync never deletes; a full prune is destructive and needs explicit approval. This session verifies a clean preview store and a manifest hub-mode probe only.

## Current measured state
- Vault: 320 curated leaves.
- Manifest: 120 active skills (86 A / 34 B).
- Primary store: 332 top-level dirs / 362 SKILL.md files / 361 unique names.
  - 204 vault-owned top-level dirs (manifest + holdback + retired)
  - 128 external/other top-level dirs (not in manifest/holdback)
  - nested skill containers explain 362 SKILL.md vs 332 top-level dirs
- Full metadata listing: 121,740 chars (all files) / 120,993 unique ≈ 30.2k–34.8k tokens; 16.9x Claude 7,200-char budget.
- Hub preview: 22 hubs, 320/320 leaves routed, 5,752 chars ≈ 1.44k–1.64k tokens.
- Current real-store verification: 0 hubs / 332 non-hubs; strict check fails as expected.

## Which option actually reaches 22 hubs?
- **Option B (strict 22-hub, only option that meets the ≤2k-token target):** archive 204 vault-owned + 128 external dirs, leave 22 hubs. Before doing this, decide where mg-code-to-video and other external skills go (import into vault, or keep in a separate non-scanned reference directory). External skills are not covered by the 320-leaf hub routes.
- **Option A (partial, ~150 visible dirs):** archive only 204 vault-owned dirs; keep 128 external dirs + 22 hubs. Does NOT meet the 22-hub/target budget; only reduces the vault-owned noise.
- **Option C (no prune):** install hubs alongside 361 skills; does not reduce context.

## Safe cutover sequence (next approved session)
1. Snapshot current primary-store top-level names into evidence/.
2. Confirm Option A or B and external-skill destination.
3. Archive directory outside scanned root: %USERPROFILE%\.agents\skills-archive-2026-12-18\.
4. For strict 22 (B): run
   python scripts/install-skill-hubs.py --apply --archive-mode all --confirm-archive --set-hub-mode
   For partial (A): run with --archive-mode vault --confirm-archive.
5. Archive BEFORE any sync prune: sync-skills.ps1 -FullReinstall -Yes deletes vault leaves and does not archive them. Safer pipeline if you prefer sync: first copy/archive vault-owned dirs, set install-scope.json mode="hubs", run build-manifest.ps1, then sync-skills.ps1 -FullReinstall -Yes. Note: sync does not write vault-root.txt; hubs then rely on YH_KB_SKILLS or ask the user, or run install-skill-hubs.py --apply afterward to write pointers.
6. Verify:
   python scripts/verify-skill-hubs.py --strict   # expect 22 hubs, 0 non-hub dirs (strict B)
   python scripts/audit-skill-context.py
7. Rollback: restore archive dirs into ~/.agents/skills, remove 22 hub dirs, set install-scope.json mode back to "skills", rerun build-manifest.ps1.

## Decision needed from owner
- Choose A (150 visible, partial) or B (22 visible, strict).
- For B, name where mg-code-to-video and the other 127 external dirs live after archiving.
