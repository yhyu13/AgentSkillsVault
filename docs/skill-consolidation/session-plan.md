# Session Plan (S0–S5)

| Session | Role | Runs | Depends on | Output |
|---|---|---|---|---|
| S0 | Surface audit + token math | step 1 (parallel) | — | T1, T2 evidence |
| S1 | Hub taxonomy + generator | step 1 (parallel) | — | T3, T4 |
| S2 | Test + routing baseline | step 1 (parallel, after T4) | S1 | T5, T6 |
| S3 | Docs + workbench + Mermaid | step 2 | S0, S2 | T7, T8 |
| S4 | Council review (3 models × 2 rounds + adversarial) | step 3 | S3 | T8 review log, fixes |
| S5 | Approved cutover + live routing telemetry | step 4 (next session) | S4 + user approval | T11–T14 |

```mermaid
gantt
  title Skill consolidation sessions
  dateFormat  YYYY-MM-DD
  section This session
  S0 Audit / token math          :done, s0, 2026-12-18, 1d
  S1 Hub taxonomy / generator    :done, s1, 2026-12-18, 1d
  S2 Tests / routing smoke       :done, s2, 2026-12-18, 1d
  S3 Docs / workbench / graph    :done, s3, 2026-12-18, 1d
  S4 Council reviews             :done, s4, after s3, 1d
  section Next session
  S5 Cutover + telemetry         :active, s5, after s4, 1d
```

Parallel start: **S0 + S1** first; S2 starts once S1's catalog exists. S3 starts after S0 + S2. S4 runs after S3 and must agree for two rounds.
