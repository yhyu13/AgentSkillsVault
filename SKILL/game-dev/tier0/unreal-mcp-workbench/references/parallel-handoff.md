# Parallel lanes and merge evidence

| Lane | Owns | Receipt |
|---|---|---|
| A — code | Specific source/tests in own checkout | Baseline, proposed diff, build and test logs |
| B — content | Specific packages/actors in own editor and workspace | Package list, binary-aware diff, screenshot, reopen proof |
| C — QA | Evidence artifacts only | Independent replay, regressions and go/no-go |
| Lead | Shared interfaces, map/config, promotion decision | Merged package list, full smoke, approvals and rollback |

Provide each lane with base revision, engine/CL, `.uproject` and matched workspace, allowed paths, exclusions, identity canary and time budget. Use separate editor processes/ports and copies when edits occur in parallel. Even in independent editors, two writers on one `.uasset` are a conflict: protect shared Blueprints, master materials, redirectors, world settings and data layers. OFPA reduces certain actor-file conflicts; it does not remove ownership needs. Use your configured binary locking policy where available.

Integration order: code/API first, then content and redirectors, then tests. Reopen target map and assets at the combined revision; compile, validate, run targeted replay; package via the project's known UAT/CI recipe when required, then run the package on target hardware. Compare test executed counts and return codes. Distinguish local verification, CI test, and release approval.

If both lanes already saved changes to one package, stop both writers and preserve both versions separately. Record the known base package revision, the two diffs (Editor/system appropriate) and impacted dependencies. The package owner and integrator choose one approved base and replay the intended changes one at a time; inspect redirects/references and rerun acceptance. If intent or dependencies are unresolved, freeze the package and escalate. Don't discard work through an automatic binary merge.

Handoff fields: goal, engine and plugin profile, baseline/result revisions, project/map identity, owners and paths, redacted actions/results, changed packages/dependencies, exact replay commands and expected outputs, approvals, unresolved gaps, revert route and artifact checksums. Never ship a screenshot as the only evidence for a written change.

Pilot for efficiency: four comparable tasks manually, four agent-assisted; record briefing, waiting, review and rework minutes, first-pass success and out-of-scope changes. Increase agent count only if independently verified throughput and review load improve. Start with read-only and one narrow write; parallelism isn't the first experiment.
