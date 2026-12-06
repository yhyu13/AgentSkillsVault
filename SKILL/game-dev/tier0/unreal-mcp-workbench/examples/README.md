# Reproducible offline examples

Copy the capture template and `sample-page.json` into the same scratch folder. Leave `provenance` as `fixture`. Capture should report two transport names: one qualified, one unclassified. These are invented names, not live engine functions. For a non-fixture capture add `initialize_file`, update the recorded time and instance ref, and retain that sanitized result alongside your pages. Filename and digest fields support audit; they do not authenticate the capture or its source.

| Situation | Expected action |
|---|---|
| Four 5.9 search wrappers | Report visible surface only, not editor tool total |
| First export has `nextCursor` but no page 2 | Reject incomplete census |
| Port responds for the wrong editor | Stop all writes and correct routing |
| Both agents want `BP_Player.uasset` | Give it one owner; parallelize design and independent checks |
| Generic Unreal tutorial, no MCP | Do not select this skill |

`python -B -m unittest discover -s examples -p test_census.py -v` from the skill root runs fixture tests without launching Unreal (Python 3.9+). The default compare requires both capture manifests and rejects receipts that differ from the recount. A receipt whose raw evidence is unavailable can be structurally compared with `--receipt-only`, never called verified. No mode authenticates arbitrary supplied input. Export reports to new filenames; output files are never overwritten.
