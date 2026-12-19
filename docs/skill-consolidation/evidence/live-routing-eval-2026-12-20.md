# Live hub routing eval — 2026-12-20

- Model: DeepSeek Flash (deepseek-chat), temperature 0, 56 trigger prompts, one single-turn request per prompt.
- Dedicated SKILL_EVAL key was quota-exhausted (429 budget_exceeded until 2026-12-31); used the local DeepSeek Flash endpoint.
- 50 positive prompts + 6 unrelated negatives. Labels are expected hub, not expected leaf.

## First-hop accuracy and prompt size

| Regime | Accuracy | Positive hits | Negatives | Avg prompt tokens / turn |
|---|---:|---:|---:|---:|
| 22 hubs | 56/56 = 100% | 50/50 | 6/6 abstained | ~1,488 |
| 388 leaves, name+path (Cindy style) | 53/56 = 94.6% | 47/50 (miss T02, T04, T21) | 6/6 | ~10,601 |
| 388 leaves, full name+description | 52/56 = 92.9% | 46/50 (miss T02, T04, T21, T27) | 6/6 | ~39,713 |

## Second hop (actual hub SKILL.md table, 50 positive prompts)

- 48/50 returned a real leaf path inside the selected hub; 0 hallucinated, missing, or outside-hub paths.
- 2 returned NONE:
  - T04 "procedural 3D forest flythrough in Three.js": hub-video-3d table lacked three-procedural-scenes (it was assigned to hub-game-cg).
  - T21 "DOCX to PDF + clean Excel sheet": needs two leaves while the hub said open at most one leaf.
- 43 unique leaves selected across the 48 valid picks; flat baselines selected 44-45 unique leaves across 50 prompts. No evidence of dramatically increased skill usage; real usage telemetry is still absent.

## Caveats

- Benchmark labels are expected hub, not expected leaf; semantic leaf correctness is not fully validated.
- Batch-all-prompts runs inflated flat-list scores (55/56 and 54/56); per-prompt single-turn results are the headline.
- Hub mode is not enabled; this measures routing quality only.

## Follow-up applied

- hub-video-3d now lists three-procedural-scenes and three-clay-scenes as related leaves (cross-hub pointers, still owned by hub-game-cg).
- Hub routing rule now allows sequential multi-leaf routing for tasks that genuinely span two domains.
- Re-run this eval on the regenerated hubs to confirm T04 and T21 are closed.
