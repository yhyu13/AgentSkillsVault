# Source evidence

Video: Matt Pocock, AI Engineer Europe, uploaded by AI变局 on 2027-01-01.
Bilibili BV1CV1fzqE34, 1071 s, 854x462 (downloaded copy), English speech with burned-in bilingual subtitles.
Transcript: faster-whisper large-v3-turbo (246 segments, bundled as transcript-full.txt); Chinese wording cross-checked against the 1 fps OCR of the subtitle band (frame-ocr-excerpts.md).

## Claims this skill rests on (timestamps from the ASR transcript)

| # | Claim | Transcript | Notes |
| --- | --- | --- | --- |
| 1 | Specs-to-code (write a spec, let AI turn it into code, change the spec and rerun) produced worse code each run; "vibe coding by another name" | 00:46-01:52 | speaker's own experience; ASR writes "specs to code" |
| 2 | Complexity (Ousterhout, A Philosophy of Software Design): anything structural that makes a system hard to understand and modify; bad code base = hard to change | 02:11-02:41 | ASR mis-spells the author as "John Amsterhout"/"Osterhout"; subtitles: 约翰·奥斯特豪特 |
| 3 | Software entropy (The Pragmatic Programmer): each change made without the whole design in mind makes the base worse | 02:46-03:20 | |
| 4 | "Code is cheap" is wrong; bad code is the most expensive it has ever been; AI does really well in a good code base; software fundamentals matter more than ever (thesis) | 03:23-04:02 | |
| 5 | Failure mode 1: the AI did not do what I wanted. Pragmatic Programmer: nobody knows exactly what they want; Brooks, The Design of Design: the design concept is invisible, not an asset | 04:16-05:27 | |
| 6 | Grill Me skill: "Interview me relentlessly about every aspect of this plan until we reach a shared understanding. Walk down each branch of the design tree, […] resolving dependencies between decisions one by one." (the ASR has the aside "which is another thing from Frederick P. Brooks" where the ellipsis stands) | 05:27-06:07 | quoted from ASR with one elision marked; the repo star count (~13,000, at 05:50) and 40-100 questions (at 06:00-06:06) are the speaker's own numbers (self-report) |
| 7 | Output of grilling becomes a PRD or issues for an AFK agent; speaker prefers it to default Claude Code plan mode, which is "extremely eager to create an asset" | 06:16-06:58 | ASR writes "claw code"; the speaker frames it as his personal preference ("don't at me") |
| 8 | Failure mode 2: the AI is too verbose; DDD ubiquitous language = a markdown file of terms shared by people, code and the AI; the skill scans the code base and writes glossary tables | 07:01-08:56 | subtitles: 通用语言 |
| 9 | Reading the AI's thinking traces: planning improves, thinking is less verbose, implementation is more aligned with the plan | 09:00-09:15 | speaker's observation, not a measurement |
| 10 | Failure mode 3: built the right thing but it does not work. Feedback loops: static types (TypeScript), browser access for front-ends, automated tests; the LLM under-uses them and does too much at once; "outrunning your headlights", "the rate of feedback is your speed limit" (Pragmatic Programmer) | 09:21-10:48 | subtitles: 反馈循环, 开得比车灯还快 |
| 11 | Skill 3 is TDD: test first, make it pass, refactor; testing is hard because unit size, mocks and behaviours are interlinked decisions; good code bases are easy to test | 10:48-12:00 | |
| 12 | Deep modules (Ousterhout): relatively few, large, simple interfaces, hiding complexity; shallow modules: little functionality, complex interface; AI is very good at creating shallow-module code bases it then cannot navigate | 12:15-13:31 | subtitles: 深模块 / 浅模块 |
| 13 | "Improve code base architecture" skill: explore, find related code, wrap it in a deep module; test at the interface | 14:00-14:40 | speaker calls it complicated but repeatable |
| 14 | Failure mode 6: shipping more than ever but more tired than ever. Treat deep modules as grey boxes: design the interface, do not review the implementation too much, except for critical modules such as finance | 14:40-16:02 | subtitles: 灰盒 |
| 15 | Tip 5: design the interface, delegate the implementation. The module map must be part of the ubiquitous language and the planning skills (his PRD names module changes and interfaces). Kent Beck: invest in the design of the system every day; specs-to-code divests from design | 16:06-16:52 | |
| 16 | Closing: code is not cheap; AI is a great tactical programmer, a sergeant on the ground; someone must think at the strategic level, and that is you, with fundamentals we have used for 20+ years. Skills in the mattpocock/skills GitHub repo | 16:52-17:46 | ASR writes "Matt pokok skills" |

## Books and sayings named by the speaker (all via the talk; not independently checked here)

- A Philosophy of Software Design, John Ousterhout: complexity, deep modules.
- The Pragmatic Programmer: software entropy, "no one knows exactly what they want", outrunning your headlights / rate of feedback is your speed limit.
- The Design of Design, Frederick P. Brooks Jr.: design concept, design tree.
- Domain-Driven Design: ubiquitous language. (The speaker names DDD, not its author.)
- Kent Beck (a saying, not a book): invest in the design of the system every day.

## What is the author's operationalization (inference, not the speaker's numbers)

- The 20 capabilities, their grouping into 5 dimensions, 5 points each (max 100).
- Stage floors baseline 40 / structured 65 / adaptive 85 and which capabilities are critical per stage.
- Blocker thresholds: 300 lines per feedback event, 0.5 glossary coverage, 0.6 shallow-module share, 10 questions as a warning hint.
- The 10 warnings (two vacuity warnings for module_total = 0 and glossary_terms = 0, plus two claim-versus-count contradictions) and the exact metric definitions in SKILL.md.

Falsification: if a team reports a high score yet still cannot take AI's bounty (changes keep causing bugs, review load keeps climbing), the operationalization missed something; treat the score as a checklist, not a verdict.

## ASR spelling corrections used in this package

| ASR | Correct |
| --- | --- |
| John Amsterhout / John Osterhout | John Ousterhout |
| claw code plan mode | Claude Code plan mode |
| Matt pokok skills | mattpocock/skills |
| specs to code movement | spec-to-code movement (slide: "The myth of specs to code") |
