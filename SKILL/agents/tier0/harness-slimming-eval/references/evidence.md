# Evidence from AI Engineer CODE

Philipp Schmid, Google DeepMind, presented “I deleted 90% of my harness (And It Got Better)” at AI Engineer CODE on 2026-11-11. Timestamps below use the Bilibili excerpt’s clock. [Official talk page](https://ai.engineer/code/2026/talks/philipp-schmid) · [Official clip](https://www.youtube.com/watch?v=AnUH-wLTizU) · [Bilibili](https://www.bilibili.com/video/BV1nVkfzoEvY/)

| Time | Evidence | Scope |
| --- | --- | --- |
| 03:11 and 05:27 | The prototype used one Bash tool, a clean subshell, and an asynchronous handle. Files can hold logs, a plan, or memory. | Implementation example. Host enforcement and observability still matter. [Clip at 05:27](https://www.bilibili.com/video/BV1nVkfzoEvY/?t=327) |
| 06:15 | Slide contrasts approximately 12.4k tokens with 574 before the user prompt across example harnesses. | Counts include system prompt and tool definitions. The 574 row is labeled Bash + image viewer. The slide calls these counts approximate. [Slide at 06:15](https://www.bilibili.com/video/BV1nVkfzoEvY/?t=375) |
| 06:38 | Same DeepSWE task and Gemini 4 Carbon, 47 model calls and 4.2M tokens with eight structured tools versus 18 calls and 1.7M tokens with Bash only. | Both setups completed the example task. Use new task traces to test whether the effect generalizes. [Slide at 06:38](https://www.bilibili.com/video/BV1nVkfzoEvY/?t=398) |
| 07:40 | Gemini 4 Argon, roughly 350+ coding, terminal and office tasks, four harnesses, one run per task per harness. | Scores averaged over three benchmarks. Bash + media cost about 50.2% less than Structured A. The 5.5-point score span is descriptive. [Slide at 07:40](https://www.bilibili.com/video/BV1nVkfzoEvY/?t=460) |
| 11:41 | Pi demos show stronger model composition. The slide shows 2.2–3.7 commands per Bash call for Carbon and 1.3–1.8 for Flash. | Keep the model and shown workload in the claim. [Slide at 11:41](https://www.bilibili.com/video/BV1nVkfzoEvY/?t=701) |
| 14:17 | Typed tools, Code Mode, and credential and policy controls outside the execution sandbox. | Proposed design direction. [Slide at 14:17](https://www.bilibili.com/video/BV1nVkfzoEvY/?t=857) · [Author’s Code Mode description](https://www.philschmid.de/code-mode) |

## Four harnesses on the Argon evaluation

| Harness | Tools | Score | Tokens/task | Reported cache hit | USD/task |
| --- | --- | ---: | ---: | ---: | ---: |
| Bash + media | Bash, view_media | 72.7% | 3.82M | 89% | 2.33 |
| Bash only | Bash | 74.9% | 5.30M | 72% | 5.33 |
| Structured A | 8 file tools | 69.4% | 5.19M | 76% | 4.68 |
| Structured B | 7 file tools | 72.7% | 5.01M | 84% | 3.01 |

The slide reports a cache-hit column and does not specify its exact denominator. The Skill’s normalized cached-input fraction is a separately defined measure for future experiments. [Original table](https://www.bilibili.com/video/BV1nVkfzoEvY/?t=460)

The talk title supplies the 90% harness framing. The measured dollars, tokens, calls, and scores in the slides come from different comparisons. The experiment template applies the lesson to new data using matched tasks and explicit controls.
