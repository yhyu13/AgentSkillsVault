# Slide evidence captured from the source video

The source video (BV1Aj1Lz2E4h) is a Chinese re-upload of two AI Engineer Code Summit 2026 talks with English audio and burned-in Chinese subtitles. The English transcript is in the project's source/transcript/transcript_clean.txt. The figures below were read from the talk slides, which were sampled from the video at 15-second intervals.

## Duolingo results slide (sampled around 10:50-11:25)

- 701 PRs Merged
- 225K Lines of Test Code
- 657 Classes Tested
- MVVM Test Coverage: 9% -> 59%
- Overall Test Coverage: 11% -> 24%
- Since March, the pipeline wrote 34% of new test files and 44% of new test cases

Spoken line in the transcript: "merged more than 700 test PRs, adding about 225,000 lines of test code"; "MVVM test coverage went from 9% to 59%, and overall coverage went from 11% to 24%".

## Duolingo scoring slide (sampled around 06:00-06:20)

- File type 2.5x
- Coverage gap 0.5x
- Module priority 0.5x
- Size -0.3x

## Duolingo guardrails slide (sampled around 10:30-10:45)

- LLM-as-a-judge reviewed about 1,200 PRs and rejected 73
- Rejection criteria: production edits, deleted or edited tests, disabled tests, adding long waits

## Duolingo lint slide (sampled around 09:05-09:25)

- 13.6% of PRs failed due to lint failures
- 62% of failures came from just two lint rules

## Zenity detonation chamber slides (sampled around 15:50-18:30)

- World builder -> Operator -> Skill -> Agent under test -> Agent trace -> Assess the run
- Problems: environment missing; every skill runs differently; agent refuses ("I will decode it, but I won't execute it")
- Solution: operator, then adversarial operator ("spy hat")

The video frames themselves are not bundled in this package; the project folder keeps them under source/frames/ for audit.