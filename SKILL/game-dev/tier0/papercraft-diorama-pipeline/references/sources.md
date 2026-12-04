# Sources, versions, and what is not verified

Fetched 2026-11-30. Re-fetch before quoting numbers; stars and commits move.

## Video

- URL: https://b23.tv/Sszhbpp -> https://www.bilibili.com/video/BV1jS1UzAEYU/
- Title: 一句话让AI搭纸艺小镇，开源项目papercraft 实测
- Uploader: 牧羊人AILab; published 2026-11-30; duration 317 s; views 283 at fetch; likes 11.
- Transcript: `faster-whisper large-v3`, 202 segments, 316.3 s, language zh, p=0.997.
- The video is a two-run test, not a benchmark. Its own conclusion is limited to the exact setup it used.

## Repo

- https://github.com/xikhar/papercraft
- Commit: `30e9aaff8aa244e2237f3ea8921952dcd2e8cda8` (2026-11-28), version 0.7.0.
- License: MIT, Copyright (c) 2026 Shikhar.
- Created 2026-11-21; 2,035 stars, 184 forks at the 2026-11-30 fetch. The video reports 1,700+ on 29 Nov;
  both are dated statements, not a contradiction.
- Contents: `skills/papercraft/` (SKILL.md, 16 references, 66 files, 6.4 MB), `tests/`.
- Source game: https://github.com/xikhar/papertrails (MIT; 286 stars at fetch).

## What is verified here, and how

| Claim | Evidence |
|---|---|
| The kit runs on this machine | `capture.py` built the vendored upstream template: 3,188 ms, 425 pieces, 363 standing cards, no page error |
| The demo pipeline runs | `examples/spring-garden` built 215 pieces, 148 cards, 1,359-1,416 ms (run-to-run); 12 s film, 360 frames, 19.6 MB |
| The demo is below the density gate | `measure.py`: `barePct 69.9` (>58), `printDetail 0.044` (<0.06), `localContrast 0.056` (<0.072), plus `lumaP5` and `cornerCentre` |
| The video's timeline and two-run facts | transcript with time codes in `references/verified-run.md` |
| The repo's version, commit, license, stars | GitHub API + `git log` at fetch |

## What is not verified

- The video's cost figures (¥5, 32 min, 64 min) are the uploader's statements, not measured here.
- The claim that Opus 5.5 is better than Flash for this style is not tested; the video ran different
  prompts, tools, processes, and environments.
- The video's "22 checks" is the author's own run count. The vendored checklist (`references/upstream-checks.md`) has 20 bullets from upstream SKILL.md section 8; the two counts are not the same list.
- The demo's visual quality is a smoke test, not the author's gallery bar. The gallery images in the
  upstream repo are the quality bar and are MIT-licensed; use them with attribution, never as a claim that
  our demo matches them.
- The upstream kit's browser tests (`tests/browser.py`, about three minutes) were not run here; only
  `capture.py` and `measure.py` on the template and the demo.

## Attribution

The kit (`assets/kit/`, `scripts/vendor/capture.py`, `scripts/vendor/measure.py`) is vendored from
`xikhar/papercraft` under the MIT license. The license text is in `assets/LICENSE-papercraft.txt`. If you
redistribute this skill, keep that file and this page.
