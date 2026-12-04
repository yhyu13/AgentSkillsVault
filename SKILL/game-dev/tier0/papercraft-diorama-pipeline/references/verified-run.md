# The verified run: one video, two agents, one repo

Source video: BV1jS1UzAEYU, "一句话让AI搭纸艺小镇，开源项目papercraft 实测" (牧羊人AILab),
317 s, published 2026-11-30. Transcript: 202 segments, 316.3 s, whisper large-v3, p=0.997.

The video tests the same repo twice. The two runs differ in model, tool, prompt, process, installed
environment, and who stopped them. That is why the author's own conclusion is narrow: *with the author's
prompt, Claude Code + Opus 5.5, and the manual's full step list, half an hour gets close to the author's
showcase; DeepSeek Harness + Flash, an ad-hoc prompt, and no checks also produces the style, but was not
finished when they stopped.* The video explicitly says it cannot separate how much of the difference is
process, model, or tool. Do not repeat it as a model benchmark.

## Run A: author's path (Claude Code + Opus 5.5)

| Time | Event | Evidence |
|---|---|---|
| 0:00 | The hook: "say one sentence, get a pop-up paper town" | transcript 0:00-0:05 |
| 0:11 | Run A takes 32 minutes | 0:11-0:12 |
| 0:17 | Project named `papercraft`, author "Sikar", created 21 Nov, 1,700+ stars by 29 Nov | 0:17-0:24 |
| 0:24 | It is a Skill: a manual for the AI plus ready-made code parts | 0:24-0:30 |
| 0:32 | three.js, the web 3D library | 0:32-0:36 |
| 0:37 | Description: printed cardstock, thin cut edges, folds up from the ground, scenes/games/animations/web pages, MP4 export | 0:37-0:47 |
| 0:52 | "If you do not ask, it does not use an image generator; code alone is enough" | 0:52-0:55 |
| 0:55 | Five gallery worlds from the author's game; 16 more frames made with an image tool, explicitly idealised, not code output | 0:55-1:23 |
| 1:25 | Install: copy the folder into the skills directory | 1:25-1:29 |
| 1:31 | Claude Code, Opus 5.5, thinking High; the author's spring-garden prompt reused verbatim | 1:31-1:43 |
| 1:44 | Extra instructions: follow the manual's steps, test card first, screenshot the scene, run the built-in scorer, revise at most three rounds, tell it where the screenshot/video tools are | 1:44-1:58 |
| 18 min | Test card out; the agent found its own defects: colour too brown, wisteria like grapes, tulips too sparse | 1:58-2:05 |
| 21 min | Whole scene first built, 1,000+ paper cards | 2:05-2:09 |
| 26 min | The author's 22 self-checks pass, as the video reports; the video notes this only means no listed hard errors, not that it looks good | 2:09-2:15 |
| 26-30 min | One AI-review round judged the new version slightly worse than the previous one; the agent kept revising | 2:15-2:22 |
| 32 min | Done | 2:20-2:22 |
| Delivery | One panorama still + one 12 s video with music, three shots: the scene pops up, the path passes through the wisteria tunnel, the camera rises to the panorama | 2:36-2:47 |
| Content | Pink-white blossom trees, wisteria arch, tulip planters, two glass greenhouses, stone lanterns, sheep on the grass | 2:47-2:54 |

Process facts the video states about Run A:

- It measured the author's showcase image for colour and density before building (2:54-2:59).
- The result has similar paper texture; the author's reference is busier and has autumn trees and mushrooms;
  theirs is tidier (3:03-3:09).
- The screenshot tool was installed during the DeepSeek run; ffmpeg was installed by the testers; in Run A
  both were already present (2:23-2:29).
- The skill was in the DeepSeek directory; Claude Code found it itself; the subscription was used and the
  consumption was not measured (2:29-2:36).

## Run B: ad-hoc path (DeepSeek Harness + Flash)

| Time | Event | Evidence |
|---|---|---|
| 3:11 | Run B was actually done first, with no manual reading | 3:11-3:17 |
| 3:19 | Model: DeepSeek Harness, Flash | 3:19-3:20 |
| 3:22 | Prompt: "清晨江南小镇的早市，有石拱桥、乌篷船、茶馆和蒸笼摊" | 3:22-3:29 |
| 3:29 | Only the skill was given; the manual's steps were not | 3:29-3:32 |
| 3:30 | Ran over an hour, cost about ¥5 | 3:30-3:33 |
| 20 min | Page blank; the agent was still working, just installing the browser kernel and trying to screenshot | 3:36-3:43 |
| 3:44 | Advice: a blank page is not a reason to stop it | 3:43-3:46 |
| 3:46 | It wrote a script to screenshot and check errors; found Chinese text written to files as mojibake; wrote another script to fix it | 3:46-3:56 |
| 45 min | Its own screenshot showed a picture | 3:56-3:57 |
| 64 min | Balance down to ¥5; the testers stopped it | 4:01-4:04 |
| Result | Tea house with a 茶 sign, stone arch bridge, awning boat, steamer stall with 早市 sign, white-wall black-tile houses | 4:06-4:13 |
| Defects | Bridge deck doubled; left willow is a pink blob; some parts float in mid-air; empty ground | 4:13-4:24 |
| Missing | No test card first; the later check rounds were not done when stopped | 4:29-4:34 |

## What this run proves, and what it does not

Proven by direct observation (video + repo):

- A one-sentence brief can produce a papercraft scene that reads as paper at close range.
- The author's kit runs in a browser; the repo ships the harness, pieces kit, capture and measure scripts.
- Skipping the test card and the checks leaves exactly the defects the checklist names: empty ground,
  floating parts, doubled construction, a blob where a tree should be.
- Environment setup is part of the run: Playwright/Chromium and ffmpeg are not optional; a blank page at
  20 minutes is usually an install still in progress, not a failed build.

Not proven:

- That Opus 5.5 is better than Flash for this style. The two runs changed almost every variable.
- That 1,700+ stars means the output is good; the video itself distinguishes the code gallery from the
  16 AI-made direction frames.
- That a green checklist means a frame looks good. The video says the opposite.

## Our own runs on this machine (2026-11-30)

| Run | Command | Result |
|---|---|---|
| Vendored upstream template | `capture.py assets/kit --page templates/popup-3d/index.html overview --out ../../examples/upstream-template` | build 3,188 ms, 425 pieces, 1,005 prints 2,406 ms, 363 standing cards, no page error, hero clipping check passed |
| Demo `examples/spring-garden` | `capture.py . --page examples/spring-garden/index.html overview` | build 1,359-1,416 ms (run-to-run), 215 pieces, 425 prints 865 ms, 148 standing cards |
| Demo film | `... timeline=12,30` | 360 frames, 12.0 s, H.264 1600x900, 19.6 MB (18.7 MiB) |
| Demo measure | `measure.py examples/spring-garden/frames/overview.png` | 15 PASS, 5 WARN; `barePct 69.9` (>58), `printDetail 0.044` (<0.06), `localContrast 0.056` (<0.072), `lumaP5 0.338` (>0.3), `cornerCentre 1.24` (>1.2) |

The demo is deliberately a smoke test, not a showcase: it proves the pipeline, and it fails the density and
print-detail gates in exactly the way a quick first build does. The skill tells you to fix those before
calling a build finished.
