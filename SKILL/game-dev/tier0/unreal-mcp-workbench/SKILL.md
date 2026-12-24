---
name: unreal-mcp-workbench
description: Use when connecting, auditing, or safely operating Epic's Unreal MCP in Unreal Engine 5.8 or 5.9, counting discovered tools, proving editor changes, or coordinating parallel Unreal agents. Not for generic Unreal tutorials or third-party MCP servers.
metadata:
  version: "1.0.3"
---

# Unreal MCP Workbench

Treat the **server response as the interface, the saved project as the result, and independent replay as the outcome**. These can disagree. This skill covers Epic's `ModelContextProtocol` plugin. The shipped census analyzes exported JSON offline; it doesn't connect to or change an editor.

## Select the job

| User intent | Read first | Return |
|---|---|---|
| Connection, version comparison, count | [Discovery and census](references/discovery.md) | Exact build, mode, transport count, underlying inventory or gap |
| Make or review an editor change | [Bounded operations](references/operations.md) | Before/after values, persisted proof, tests, rollback |
| Parallel execution, integration, delivery | [Parallel handoff](references/parallel-handoff.md) | Owned worksets, integrator, package diff and replay |

Stay in the requested lane. Inventory does not authorize writes, installs, remote exposure or publication. Historical counts and settings in the references are snapshots: confirm current-status claims from dated first-party documentation and the actual build.

## Establish the connection contract

Record the target `.uproject`, saved map package, engine version/changelist, host, port, execution context, and plug-in profile. Confirm the endpoint in the Editor Output Log, check identity as described in [Connect and identify](references/discovery.md#connect-and-identify), then compare the loaded editor-world map in the UI and through a typed no-write canary. If either identity or map differs or cannot be established, stop before writing; do not implicitly switch maps, select assets, or enter PIE. A listening port proves only that something is listening.

If UE isn't reachable, use [the offline route](references/discovery.md#when-there-is-no-running-editor). Return what is missing, what can be prepared offline, and one evidence request for the operator. Mark the editor connection, live inventory, saves, and runtime behavior **not tested**. Do not represent a community snapshot or a fixture as a live result.

Start from `initialize` → `notifications/initialized` → `tools/list`. Keep the negotiated protocol and follow pagination. MCP carries the editor calls. ACP lets Unreal Assistant run a compatible agent in the 5.9 UI; it's a separate connection and not a new sandbox, concurrency policy, or grant. A code-only lane need not connect to Unreal at all.

## Use separate counts and never guess the interface

- Count all names surfaced by `tools/list`, separately from the underlying registry. With tool search on, Epic 5.8 describes `list_toolsets`, `describe_toolset`, `call_tool`; the 5.9 docs describe `list_toolsets`, `describe_toolsets`, `describe_tools`, `call_tool`. Trust the actual schemas over cached names; matching `tools/list` does not mean the host exposes or approves all tools.
- For a complete flat census, use a disposable editor with a pinned plugin profile and, if allowed, turn **Enable Tool Search** off and reconnect. Preserve all response pages, the requested cursor chain and sanitized initialization evidence. The offline script rejects missing terminal pages, invalid chains and duplicates. When policy forbids changing search mode, use the registry-description workflow; missing toolset responses or known filtering disqualify a full count. Never pass off a discovery count as the registry total.
- A public measurement is not live evidence for this machine and does not transfer between patches. Repeat a baseline under matched OS, project/config profile, editor mode and client filters. Count individual names and schema fingerprints, not just total deltas. Tool existence does not prove behavior or permission.

```text
python scripts/census.py capture run58/capture.json census-58.json
python scripts/census.py verify run58/capture.json census-58.json
python scripts/census.py compare census-58.json census-59.json diff.json --before-manifest run58/capture.json --after-manifest run59/capture.json
```

Use the [capture template](templates/capture.json) and [offline worked examples](examples/README.md). Verified compare rebuilds both receipts from the supplied manifests and pages; it does not authenticate the originating server. With receipts only, pass `--receipt-only` and mark the results unverified against the source. The qualified-name count is a flat-mode heuristic, not proof that every compiled registry/runtime tool was exposed. Export sanitized evidence, not credentials or session tokens.

## Make one change and prove it twice

Start with a saved, disposable map, an exact asset/object identity, an owned path, expected package set, and a measurable acceptance check. For additive operations read first so you can tell whether the desired state already exists. Prefer a narrow typed tool. Python, console, source control, Fab and external MCP actions are separate powers and are not automatic fallbacks. Keep the unauthenticated MCP endpoint local; annotation-based hints alone do not enforce access.

Serialize calls per editor. Check RPC errors, tool `isError` and domain-specific errors; a write timeout is an uncertain outcome. Reconcile state before considering another write; stop when the outcome or write boundary is unknown. Save only authorized packages. Reopen in a clean session and re-read expected fields and changed packages; then run the relevant behavior gate (Blueprint compile, PIE assertion, data validation, targeted tests or packaged launch). Record exit status alongside test counts, logs and visual evidence if appropriate. A screenshot doesn't prove a save.

```text
Read first: identify exact project, loaded level, and selected actors. Do not write.
Change: touch one approved object on a named sandbox map; check the package diff.
Acceptance: same identity and values after reopen; smoke test passes.
Stop: wrong instance/map/editor world, unexpected dirty package, compile error, or uncertain write.
```

## Integrate with one writer

Parallelize design, code, independent content packages and verification using separate workspaces and editor processes/ports where applicable. Different ports on the same checkout are not write isolation. Assign one owner per binary package or shared map. OFPA can split eligible external actor files, not logical ownership or shared world settings. If two lanes already wrote the same package, freeze both writes and hand the base and both changes to the owner and integrator; never silently choose one binary. Integrate in dependency order, inspect binary/reference changes, reopen and replay acceptance. Deliver exact versions, evidence, approvals, rollback, and what is not yet proven.
