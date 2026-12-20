# Host Setup and Optional Integrations

## Scope

The wiki is plain Markdown. Hermes, Obsidian, a model provider, local speech recognition, and a messaging gateway are optional layers. Verify the installed host version before running commands because UI names and installers change.

## Hermes Agent on Windows

The official Windows native guide documents a PowerShell installer and a separate desktop package. Do not execute a remote installer merely because this reference lists it. Ask the user to approve the source and inspect the current official page first.

Official installation entry points:

- `https://hermes-agent.nousresearch.com/docs/user-guide/windows-native`
- `https://hermes-agent.nousresearch.com/docs/getting-started/quickstart`

The quickstart rule is: complete one normal local chat before adding skills, voice, routing, or a gateway.

## Model Provider

The source video used DeepSeek through an API key. That is an example, not a requirement. A text model is enough for text and PDF ingestion. Image ingestion requires a vision-capable model or a separate vision route. Audio ingestion requires speech recognition.

Never place an API key in the wiki. Keep it in the host's protected configuration and report only whether a provider is configured.

## Wiki Path Variables

Different skills use different names:

- this skill and the reviewed `multimodal-wiki` package use `WIKI_PATH`;
- some historical `llm-wiki` versions used `LLM_WIKI_PATH`; the current path can differ. Verify the installed host before relying on it. This skill uses `WIKI_PATH` as its contract.

If both are present, they must resolve to the same root or the user must choose one. Do not create a second wiki silently.

## Upstream Multimodal Package

The video installed `kigner/multimodal-wiki` v1.0.0, a third-party extension of Hermes' `llm-wiki`. The video's v1.0.0 package presents itself as adding screenshot, web, and audio ingestion; current official Hermes versions may already handle text and web. Verify the installed version before assuming a capability gap. Treat any third-party package as untrusted code:

1. download the whole package;
2. inspect `SKILL.md`, scripts, references, and install instructions;
3. run a static security review;
4. do not execute bundled scripts during review;
5. copy the whole directory only after approval;
6. verify the installed copy.

If both the upstream package and built-in `wiki-ingestion` or `llm-wiki` are enabled, their triggers can collide. Disable or narrow one family only after confirming the user wants the multimodal superset.

## Obsidian

Open the wiki root as a local vault. Obsidian is a viewer and editor; the Markdown tree remains the source of truth. Do not enable plugins that rewrite files, sync private content publicly, or move raw evidence without approval.

Useful views include the graph, backlinks, and search. A visually dense graph is not proof that provenance or links are correct; run the audit.

## Audio

The video selected a local `faster-whisper` Large-V3 model and recommended Medium on memory-constrained machines. Model choice is a trade-off between accuracy, memory, download size, and latency. Record the actual model and language in every transcript sidecar.

Pre-downloading a model is optional. Obtain approval before downloading several gigabytes, and verify available disk and memory first.

## Telegram and Other Gateways

A gateway is optional. The official Hermes flow is:

```text
hermes gateway setup
hermes gateway
hermes gateway install
hermes gateway status
```

Use `setup` to configure the platform, run in the foreground to test, then install as a managed service only after the test passes. Restrict direct messages and group access with allowlists. Keep bot tokens outside the wiki.

For mobile ingestion:

1. send a small text source;
2. verify it lands under `raw/` with a hash;
3. send an image or audio attachment;
4. verify the sidecar and confidence;
5. query the wiki and inspect citations;
6. only then enable broader access.

## Version Boundary

The source video was published on 2026-06-17. This reference was verified against official Hermes documentation available on 2026-12-11. UI labels, paths, and commands may change after that date. Prefer `hermes --help`, the installed version, and current official docs over the video when they disagree.
