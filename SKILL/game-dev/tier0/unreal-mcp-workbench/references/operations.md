# Bounded editor operations

| Domain | First read | Small change | Acceptance |
|---|---|---|---|
| Scene/lighting | Map, actor identity and transform | One named point light in a saved sandbox level | Transform/intensity after reopen; same-camera screenshot |
| Blueprint/UI | Asset, parent, references and current graph | Change one owned Blueprint | Blueprint diff, compile, PIE assertion |
| Sequencer/audio | Binding, timebase, one track | Change one shot/track in a copy | Binding and values after reopen; render/audio evidence |
| PCG/Niagara/materials | Inputs, bounds, seed and parameter types | One approved parameter on a copy | Deterministic regeneration or matched before/after |
| QA/performance | Baseline scene, platform and logs | Replay one test or capture | Raw logs, pass/fail/skip counts or repeated perf samples |

These are jobs, not tool names. Resolve the current schema in the running editor. In a sandbox, use one operation such as: “Read the selected actor and record its path and transform; place one named warm light above it at the approved offset; do not touch the source object. Before saving, show the expected package list. Reopen, compare values and object count, and run the smoke test. Stop on mismatch or unexpected dirty packages.”

## Troubleshoot in order

1. Unable to connect: check editor instance, active plugin, Output Log bind, port/path and Streamable HTTP. Do not open a LAN port. Reconnect if the registry or editor restarted.
2. Discovery-only tools: compare `list_toolsets` against enabled toolset plugins and registry access settings. Refresh (`ModelContextProtocol.RefreshTools`) and reconnect or restart when the target build requires it.
3. Tool reports success but editor not changed: inspect actual schema, inner result, correct map, dirty packages and expected ownership. Don't respond with arbitrary Python or console execution. If you can't confirm the save, deliver a failure reproduction, not a success receipt.
4. Read-only annotations are advisory. Scope writes in the actual handler/approval policy. Prefer a typed project tool (C++ `UToolsetDefinition` or Python `unreal.ToolsetDefinition` in the registry). Never enable the unauthenticated server in shipped builds by default. In 5.8 the built-in registry adapter is editor-only; a cooked host has to register tools explicitly (e.g., `IModelContextProtocolModule::AddTool()`). In 5.9 the registry can also advertise a baked manifest of `AIRuntimeCallable` tools. Either explicit path may expose writes/executes, not just reads. An AgentSkillsVault entry is a host skill, not a UE `AgentSkill` registration or project plug-in.
