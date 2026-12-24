# Independent Review B2 — growing-research-wiki (re-run)

- Reviewer: independent B2 (fresh review; did not read review-a.md or review-b.md)
- Date: 2026-12-12 (Asia/Shanghai)
- Target: `C:\Git-repo-my\个人成长\growing-knowledge-base-BV1DoLR62Eqh\skill\growing-research-wiki`
- Re-run reason: timestamp-map P1, host-setup web qualification, scale wording, and audit provenance disclosure were revised.
- Snapshot hashes:
  - SKILL.md `3C11CD1DF7426171AF55303AEDD2E2F333916CC0AC4C4FD36FB11E941EBAAF3B`
  - source-map.md `B42E0A012C80022059ECD915B3325375884D125CFC85D5F10958687B7C929156`
  - host-setup.md `DE511A9EC58B3A62B6C7667773AB312CD543AA1A16594EE7D1AB4F38A64F241B`
  - audit.md `4666882DAA9BCEDE5D74B06ED53540669E1DA34EA9C4DA865CCD91E3C09C0D3F`
  - selftest.py `B0549FB6EC8B105ADD7D8A64270A902058F859C74290A49E955166CC6E6149EC`
  - audit_wiki.py `5259F2546B259D70ED47F5BD388FFA6EB5484D3D6CD24F0CEADFC3AC5142BE9D`

## Verdict

**HIGH — 9.1/10.** Zero remaining P0 and zero remaining P1. The previously blocking timestamp-map mismatch is resolved in substance: 04:29–06:15 now covers Hermes install/config, Obsidian, skill installation, and first-wiki creation; vision/whisper moved to 06:18–07:06 and gateways to 07:11–07:59. PDF, voice, mobile, and closing rows were split.

| Dimension | Score | Basis |
|---|---:|---|
| Contract | 9.5 | Six explicit non-negotiables, ordered state machine, completion report, no-silent-overwrite rule. |
| Executability | 9.5 | `validate_package.py` passes; `selftest.py` passes 19/19 checks; scripts are standard-library Python. No live multimodal ingest was run in this review. |
| Resistance | 9.0 | Source-as-data rule, no source execution, secret scanning, citation containment, allowlist guidance. Enforcement remains procedural rather than sandboxed. |
| Recoverability | 9.0 | Hash drift detection, preserve-old-evidence rule, read-only audit, repair order, before/after manifest. No automated restore. |
| Boundaries | 9.0 | Scope, host, model, and gateway caveats are clear; scale wording now matches the gist’s “working well” framing. |
| Honesty | 9.0 | Cost/VRAM/model limits remain qualified; third-party web claim is now time-qualified; audit docs disclose page-level provenance. |
| Cost of misuse | 9.0 | Strong privacy/security posture; third-party package treated as untrusted; no public-write default. Residual supply-chain and model-transfer risk remains. |

## Re-verification of Claimed Fixes

- **Timestamp map:** The large 04:29–06:15 mismatch is gone. The row no longer claims vision, whisper, Telegram, or WeChat. Those are now in 06:18–07:06 and 07:11–07:59.
- **PDF/voice/mobile split:** PDF is 01:09–01:37; voice is 01:37–01:54; mobile is 01:54–02:13. The technical claims are now in the right neighborhood.
- **Host setup:** The third-party package paragraph now says the video’s v1.0.0 presents itself as adding screenshot, web, and audio ingestion, and that current official Hermes versions may already handle text and web. This resolves the earlier “adds web” overclaim.
- **Scale wording:** The source map now says Karpathy’s note describes the pattern as “working well” at roughly 100 sources/hundreds of pages, rather than “work best.” The design-boundary caveat remains.
- **Audit provenance:** `references/audit.md` now states explicitly that the audit checks page-level presence; paragraph-level correctness requires reading the page against raw evidence. This matches the code.
- **Executability:** `validate_package.py` returns `ok: true`; `selftest.py` returns 19/19 PASS, including placeholder-citation, anchored-citation, and duplicate-stem checks.

## Timestamp Recheck

Computed from `source/transcript.json` segment values, not from transcript labels.

| Range | Evidence | Status |
|---|---|---|
| 00:00–00:27 | 0.00–27.08 | OK |
| 00:30–00:44 | 30.64–44.36; Obsidian ends 41.96 | OK; includes a short transition |
| 00:50–01:09 | 49.96–69.26; PDF starts 69.78 | OK; PDF detail is in the next row |
| 01:09–01:37 | PDF 69.78–97.04 | OK |
| 01:37–01:54 | Voice 97.58–113.66 | OK |
| 01:54–02:13 | Mobile/Telegram/WeChat 114.96–118.60; range extends to 133.04 | OK; row is broader than the mobile demo |
| 02:13–02:35 | 133.04–155.42 | OK |
| 02:46–02:55 | Filing 166.82–175.50 | OK |
| 03:28–03:52 | 208.02–232.08 | OK |
| 04:01–04:19 | 241.58–259.78 | OK |
| 04:29–06:15 | Hermes/Obsidian/skill install/first wiki 269.46–375.50 | OK for the main claim; see non-blocking note |
| 05:31–06:00 | Bulk ingest 331.38–360.18 | OK |
| 06:18–07:06 | 377.52–426.04 | OK |
| 07:11–07:59 | 431.60–479.58 | OK |
| 08:03–08:36 | Audit/scope 482.92–510.88; closing follows | OK; slight overlap with closing |
| 08:36–08:46 | Closing 515.46–516.88; pointer is 510.88–514.02 | Minor boundary note |

## Remaining P0/P1

**None.**

## Non-blocking P2 Notes (not part of the requested P0/P1 report)

- The 04:29–06:15 row still names “DeepSeek text model,” but the first explicit DeepSeek discussion is at 06:18.76. The row’s other four topics are in range; the dedicated 06:18–07:06 row covers DeepSeek. This is a labeling overlap, not a P1.
- The 08:36–08:46 closing row starts after the companion-notes pointer (510.88–514.02) and covers mostly the final “下期见” plus trailing silence. This is boundary polish, not a P1.
- The 00:30–00:44, 00:50–01:09, 01:54–02:13, and 08:03–08:36 rows retain small one-to-several-second overlaps; none removes a technical claim from the map.

## External Sources Rechecked

| Source | Status |
|---|---|
| Karpathy LLM Wiki gist | 200 |
| Hermes quickstart | 200 |
| Hermes Windows native guide | 200 |
| Official Hermes llm-wiki directory | 200 |
| multimodal-wiki release v1.0.0 | 200 |

The official `llm-wiki` v2.2.0 still handles URL, PDF, and pasted text, with images only as `raw/assets` references and no audio branch. The source map’s qualification of the video’s “only PDF” statement remains correct. The host-setup paragraph now correctly treats the third-party web claim as version-sensitive.

## Residual Risk

- The package was edited after the previous review; the hashes above define the re-reviewed snapshot. Any later edit requires a fresh hash check.
- No live PDF/screenshot/audio ingest was performed; executability is evidenced by package validation, the 19-check self-test, and code inspection.
- The audit cannot verify semantic citation correctness or OCR/vision accuracy; the updated audit docs now say so.
- Official skill and host documentation are mutable; the source map still points at `main`, so a future reviewer should pin a version or commit.

## Conclusion

The previously blocking source-fidelity issue is fixed in substance. The skill now scores **HIGH (9.1/10)** with **no remaining P0/P1**. The remaining timestamp imprecisions are P2-level polish and do not justify withholding release.

