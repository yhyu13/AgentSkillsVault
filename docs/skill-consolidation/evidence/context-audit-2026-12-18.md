# Skill context audit — 2026-12-18

- Vault leaves: **320** across 11 categories
- Manifest active: **120** ({'B': 34, 'A': 86})
- Primary store: **361 unique names / 362 SKILL.md files**
- Store metadata (name+description, all 362 files): **121,740 chars ≈ 30,435–34,783 tokens**
- Store metadata (unique names only): **120,993 chars ≈ 30,248–34,569 tokens**
- Cindy host listing (name+path): **388 entries, 26,284 chars ≈ 6,571–7,510 tokens**
- Hub listing: **5,752 chars ≈ 1,438–1,643 tokens**
- Ratio to Claude 1% budget (7,200 chars): **16.91×**

## Store buckets

| bucket | files | chars | tokens (3.5 c/t) | tokens (4 c/t) |
|---|---:|---:|---:|---:|
| manifest_A | 87 | 35,998 | 10,285 | 9,000 |
| manifest_B | 34 | 16,317 | 4,662 | 4,079 |
| holdback | 84 | 28,195 | 8,056 | 7,049 |
| other | 157 | 41,230 | 11,780 | 10,308 |

## Categories

| category | vault leaves | in manifest | bands |
|---|---:|---:|---|
| agents | 13 | 7 | {'tier0': 6, 'tier2': 1, 'tier3': 5, 'tier4': 1} |
| content | 29 | 17 | {'tier0': 7, 'tier1': 10, 'tier2': 7, 'tier3': 5} |
| design | 31 | 22 | {'tier0': 14, 'tier1': 8, 'tier2': 2, 'tier3': 5, 'tier4': 2} |
| devops | 17 | 3 | {'tier0': 1, 'tier1': 2, 'tier2': 12, 'tier3': 2} |
| game-dev | 66 | 11 | {'tier0': 8, 'tier1': 3, 'tier2': 35, 'tier3': 13, 'tier4': 7} |
| knowledge-vault | 6 | 6 | {'tier0': 5, 'tier2': 1} |
| management | 57 | 13 | {'tier0': 3, 'tier2': 10, 'tier3': 41, 'tier4': 3} |
| math | 2 | 2 | {'tier0': 1, 'tier2': 1} |
| software-development | 49 | 12 | {'tier0': 8, 'tier1': 3, 'tier2': 16, 'tier3': 17, 'tier4': 5} |
| video | 49 | 17 | {'tier0': 8, 'tier1': 9, 'tier2': 19, 'tier3': 13} |
| writing | 1 | 1 | {'tier1': 1} |

## 10-turn arithmetic

| listing regime | per turn (3.5 c/t) | uncached 10 turns | cached 10 turns (illustrative) |
|---|---:|---:|---:|
| 20k example | 20,000 | 200,000 | 43,000 equiv |
| Measured full store | 34,783 | 347,829 | 74,783 equiv |
| Hub listing | 1,643 | 16,434 | 3,533 equiv |

> Token counts are heuristic. The exact number depends on provider tokenizer and harness caching.
