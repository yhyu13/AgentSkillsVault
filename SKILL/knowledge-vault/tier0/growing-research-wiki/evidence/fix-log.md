# Review Fix Log

| Issue | Fix | Regression evidence |
|---|---|---|
| Markdown raw sources had no verifiable hash | Hash the canonical body after frontmatter; CRLF normalized; audit checks it | `markdown-source`, `markdown-hash-drift` |
| Index coverage used substring matching | Parse exact `[[slug]]` entries; require one non-empty summary | `exact-index-entry`, `index-summary` |
| BOM disabled sidecar hash parsing | Read frontmatter with `utf-8-sig`; missing cited hash is blocking | `bom-sidecar`, `bom-hash-drift` |
| HTML captures escaped secret scan | Scan HTML/XML/SVG/JSON/YAML/CSV text up to 5 MiB | `html-secret-scan` |
| Spaced filenames broke citation parsing | Parse the whole `^[...]` marker; resolve exact path | `space-citation` |
| `raw/../` escaped the raw root | Reject parent traversal and paths outside `raw/` | `raw-containment` |
| Unreadable source crashed audit | Catch `OSError`, return blocking `unreadable-source`, exit 2 | manual probe + code path |
| Placeholder citations satisfied provenance | Reject placeholders and non-raw values | `placeholder-citation` |
| Directories satisfied provenance | Require citation target `is_file()` | `directory-citation` |
| URL citations regressed | Preserve http(s) URLs as valid evidence | `url-citation` |
| Duplicate stems resolved ambiguously | Block duplicate page stems | `duplicate-stem` |
| Timestamp map used seconds as mm:ss | Recomputed every row from transcript seconds; split setup/vision/gateway rows | reviewer B2 recheck |
| Official llm-wiki URL was 404 | Updated to `optional-skills/research/llm-wiki` | link check |
| Scale caveat was claimed but absent | Added ~100-source boundary and search fallback | reviewer B2 recheck |

Final local checks: `validate_package.py` exit 0; `selftest.py` all PASS; capacity score 10.0.
