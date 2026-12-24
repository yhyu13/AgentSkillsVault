# Graph Report - mini-repo  (2026-12-12)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 6 nodes · 9 edges · 2 communities (0 shown, 2 thin omitted)
- Extraction: 100% EXTRACTED · 0% INFERRED · 0% AMBIGUOUS
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Community 0
- Community 1

## God Nodes (most connected - your core abstractions)
1. `load_config()` - 3 edges
2. `main()` - 3 edges
3. `build_report()` - 3 edges

## Surprising Connections (you probably didn't know these)
- `main()` --calls--> `build_report()`  [EXTRACTED]
  main.py → report.py
- `main()` --calls--> `load_config()`  [EXTRACTED]
  main.py → config.py

## Import Cycles
- None detected.

## Communities (2 total, 2 thin omitted)

## Knowledge Gaps
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `main()` connect `Community 0` to `Community 1`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Why does `build_report()` connect `Community 1` to `Community 0`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._