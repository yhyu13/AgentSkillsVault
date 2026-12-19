# Source Map and Claim Boundaries

## Video

- Title: 会生长知识库，论文、截图、录音随手喂，自动织成知识网。
- Bilibili: `BV1DoLR62Eqh` (`https://b23.tv/GmzyGay`)
- Author: AI百晓生
- Published: 2026-06-17
- Duration: 526 seconds (08:46)
- Companion notes: `https://my.feishu.cn/wiki/BmXBwczYEi4NQDkrLzccHmHynqh`

## Verified Primary Sources

- Andrej Karpathy, LLM Wiki gist: `https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f`
- Hermes Agent quickstart: `https://hermes-agent.nousresearch.com/docs/getting-started/quickstart`
- Hermes Agent Windows native guide: `https://hermes-agent.nousresearch.com/docs/user-guide/windows-native`
- Hermes official `llm-wiki` skill: `https://github.com/NousResearch/hermes-agent/tree/main/optional-skills/research/llm-wiki`
- Third-party `multimodal-wiki`: `https://github.com/kigner/multimodal-wiki`
- Release used in the video: `https://github.com/kigner/multimodal-wiki/releases/tag/v1.0.0`

## Timestamp Map

Timestamps below are actual video positions in `mm:ss`, computed from the transcript's second values, not copied from the transcript labels.

| Time | Claim in the video | Handling in this skill |
|---|---|---|
| 00:00–00:27 | A paper becomes a new graph node; answers cite source papers. | Treat graph and citations as design goals, not proof of correctness. Verify links and raw evidence. |
| 00:30–00:44 | Three layers: raw sources, AI-built knowledge network, rules; no database; Obsidian shows the graph. | Adopted as the file contract in `architecture.md`. |
| 00:50–01:09 | Screenshots, web text, and PDFs can be ingested and connected to existing nodes. | Separate playbooks with explicit extraction confidence. |
| 01:09–01:37 | PDF ingestion creates a same-stem Markdown extract; the answer reports created and updated pages. | Batch boundary, inventory, and resumable failure policy required. |
| 01:37–01:54 | Voice memo ingestion; original audio and transcript both enter `raw/`. | Audio branch with model, language, and confidence recorded. |
| 01:54–02:13 | Mobile use is demonstrated with Telegram and WeChat. | Gateway is optional, allowlisted, and tested after local ingestion. |
| 02:13–02:35 | Cross-source synthesis returns three routes with citations and trade-offs. | Query rules require claim-level provenance and inference labels. |
| 02:46–02:55 | A comparison answer is filed as a new comparison page. | Filing is allowed only for durable, reusable output. |
| 03:28–03:52 | A hidden connection emerges from the whole wiki; it is not a paper conclusion. | Explicit inference chain required; never present as a source conclusion. |
| 04:01–04:19 | Traditional RAG retrieves per query; LLM Wiki compiles knowledge once. | Adopted as the architectural contrast, with scale and maintenance caveats. |
| 04:29–06:15 | Hermes, Obsidian, skill installation, and first wiki creation. | Host setup is version-sensitive and kept in `host-setup.md`. |
| 05:31–06:00 | Bulk ingest and first wiki creation; dozens of papers in about ten minutes for a few yuan. | Anecdotal; not a benchmark or general cost guarantee. |
| 06:18–07:06 | DeepSeek text model plus a separate vision model; local faster-whisper Large-V3 and troubleshooting. | Model capability is separated from the wiki contract; audio model choice is a trade-off. |
| 07:11–07:59 | Telegram BotFather and WeChat QR gateway setup. | Gateway commands and UI labels are time-sensitive; verify installed version. |
| 08:03–08:36 | Regular audits; this pattern suits one person tracking a vertical research field. | Audit is mandatory; scope guidance is retained. |
| 08:36–08:46 | Closing and pointer to the companion notes. | No additional technical claim. |

## Claims That Need Qualification

- “A few yuan” and “ten minutes for dozens of papers” are the author's anecdote, not measured here.
- “6 GB VRAM” and “about 3 GB download” depend on model, runtime, quantization, and device.
- “DeepSeek cannot understand images” applies to the text endpoint used in the video, not every provider or model.
- “StepFun is free” is a time-sensitive subscription claim and should be rechecked.
- “Turn on a global proxy” is one workaround for a DNS error, not a universal fix.
- WeChat/Telegram gateway screens and commands can change; use the installed host's current documentation.
- The video says the official skill “only handles PDF papers.” The current official `llm-wiki` lineage also documents web/text ingestion; treat the video statement as a description of the author's starting point, not a platform limit.
- The “hidden connection” is an agent synthesis over the author's wiki. It is not a peer-reviewed finding.

## Scale Boundary

Karpathy's note describes the pattern as working well at roughly 100 sources and hundreds of Markdown pages. Beyond that, index-first navigation needs a search layer such as a hybrid BM25/vector markdown index; otherwise recall and token cost degrade. This is a design boundary, not a measured benchmark in this package.

## What This Skill Changes

The video demonstrates a setup. This skill turns the reusable part into a host-agnostic operating contract with:

- immutable raw sources and same-stem sidecars;
- SHA-256 drift detection, including a canonical body hash for Markdown sources;
- read-only inventory and audit commands;
- provenance and inference labels;
- explicit security boundaries for multimodal processing and gateways;
- a self-test with deliberate failure cases.

## Attribution

The three-layer LLM Wiki pattern comes from Andrej Karpathy's public gist. The official Hermes `llm-wiki` skill and the third-party `multimodal-wiki` package are reference implementations. This skill is an independent host-neutral operating contract and does not copy their text verbatim.
