# Gates: what to run, what each one catches, what it cannot catch

The kit ships two gates and a fixed harness. Use them after every visual change. A green run is permission
to look at the image, not proof that it looks good.

## 0. One command that measures what it just wrote

```bash
python scripts/check_build.py . --page examples/spring-garden/index.html \
  --out examples/spring-garden/frames --measure
```

`check_build.py` runs `capture.py` with `--out examples/spring-garden/frames`, checks the PNG in that same
folder, and (with `--measure`) runs `measure.py` on that same file. Do not capture into one folder and
measure a checked-in image in another: that is how a stale frame keeps printing a green table.

It writes a timestamped verdict to `qa/check_build.json` by default and prints the absolute PNG path it
measured. Exit 0 means capture/PNG/density passed; `measure` WARNs do not fail it, by design, so read them.

## 1. Capture (page errors, build cost, cards, clipping)

```bash
python scripts/vendor/capture.py . --page examples/spring-garden/index.html overview --out examples/spring-garden/frames
python scripts/vendor/capture.py . --page examples/spring-garden/index.html test midrise --out examples/spring-garden/frames
python scripts/vendor/capture.py . --page examples/spring-garden/index.html timeline=12,30 --out examples/spring-garden/frames
```

What it prints: build ms, pieces, print count/ms, frame size, fov, magnification, the slowest prints, the
standing cards in frame, the hero card-clipping check, every page error. It exits non-zero on a page error,
a clipping hero, a walk that does not arrive, or a video whose frames do not add up.

Record the numbers. Our runs (2026-11-30):

| Run | Build | Pieces | Standing cards in frame | Page errors |
|---|---|---|---|---|
| Vendored upstream template, 1600x900 | 3,188 ms | 425 | 363 | 0 |
| Demo `spring-garden`, 1600x900 | 1,359-1,416 ms (run-to-run) | 215 | 148 | 0 |

A build over ~10 s at 1600x900 means the prints are too large or too many: lower `res` on far/repeated
pieces, share one print with `H.printed()`, or cut pieces outside the sharp band.

## 2. Measure (a gate, not proof)

```bash
python scripts/vendor/measure.py examples/spring-garden/frames/overview.png
python scripts/vendor/measure.py frame.png --target author-showcase.png
python scripts/vendor/measure.py ref.png          # prints the reference's palette
```

`--palette` is not the way to read an image's palette: it expects a hex list or a text/JSON file. Pass the
image path itself to print its palette.

Profiles: `storybook` (day), `dusk`, `night`, `flat`. The ones that most often fail on a first build:

| Metric | Gate | What a failure means | Fix |
|---|---|---|---|
| `barePct` | <= ~55-58 | The sharp band is empty lawn | Groups of 4-8 different pieces; low fillers between them; a near cluster in open foreground |
| `printDetail` | >= ~0.06 | Prints are too flat | More, smaller motifs per print; a dark third value; a contrasting accent |
| `localContrast` | >= ~0.072 | Prints and shadows are flat | Darker third value; deeper contact shadow; a shadow tint from the world |
| `focusHeight` | >= ~0.35 (the tool's gate; frames vary, e.g. demo overview 0.67, midrise 0.48) | The sharp band sits wrong | Move the camera target or the focus; the subject must sit in the band |
| `peakBlur` / `dofSpread` | <=1.5 / >=1.8 | The tilt-shift is too weak or too strong | Adjust the lens blur budget, not the scene |
| `shadowWarmth` | >= ~0.06 | Shadows went grey | Tint the shadow from the world's palette |
| `cornerCentre` | 0.5-1.2 | Corners are much brighter/darker than the centre | Add haze; check a colour fog or a filter |
| `lumaP5` | 0.03-0.3 | No darks, or crushed darks | Deepen contact shadows; add dark accents |

Our demo measures **15 PASS, 5 WARN**: `barePct 69.9` (>58), `printDetail 0.044` (<0.06),
`localContrast 0.056` (<0.072), `lumaP5 0.338` (>0.3), `cornerCentre 1.24` (>1.2). It is a smoke test; those
five warnings are the first-build backlog. Do not ship a showcase with the first three red.

## 3. The checklist (20 bullets, not 22)

The canonical list is `references/upstream-checks.md`: 20 bullets vendored verbatim from the upstream
`SKILL.md` section 8 (MIT). The video's "22 checks" is the author's own run count; it is not this list and
not a count this package can reproduce. Do not silently equate them.

The bullets that most often change the verdict:

- [ ] Ground past every edge; no sky, horizon, table, or book edge; camera 40-55° down.
- [ ] Every deliverable format captured at its own size; vertical subject inside the platform safe area.
- [ ] Full world: groups of different chunky pieces, sharp band packed (`barePct` <= ~55), open ground outside it,
      a leading line, subject off-centre, big blurred pieces at the bottom edge.
- [ ] Upright round things are slotted crosses, both planes printed, none edge-on; low things are single cards.
- [ ] No stamped repeats; 4-6 seeded variants per kind, twins 3+ piece-widths apart.
- [ ] Palette, ground, leading lines are this brief's; no colour from the example or gallery.
- [ ] If there is a hero: reads from every side, turns to face the way it walks, and no card cuts into another.
- [ ] No card cuts into another in any moving construction; no flicker where two cards overlap.
- [ ] Cut edges: thin dark line + pale highlight on the lit side only; no halo, no edge-on slivers.
- [ ] Every print a layered collage (3+ values, lip + short shadow, an ornament, a contrasting accent).
- [ ] One sharp band across the subject; nothing important blurred; hero always inside it.
- [ ] Motion: hinge rotation only; one overshoot, settled by ~1 s; nothing pops in; camera passes
      `checkContinuity()`.
- [ ] The world is alive with 3-5 kinds from this environment, small and slow.
- [ ] A film: a still of every shot; a camera move in every shot unless locked is the brief; holds 2-3 s max.

Run the remaining bullets in `references/upstream-checks.md` too; among them are the straight ground edge,
nothing glossy, the contact shadow, the built walk surface, the logo, sound levels, target comparison, and the
far rows of a tall frame.

## What the gates cannot catch

- `measure.py` is a set of photographic metrics. A frame can pass every gate and still have a bad silhouette,
  a silly prop, or a palette that does not suit the subject.
- `capture.py` checks page errors and clipping, not whether the world is interesting.
- The checklist is a defect list, not a taste model. The video's Run A passed the author's checks at minute 26
  and still spent six more minutes revising because an AI reviewer said the new version was worse.
- A green run with `barePct 69.9` is still a green run for the other 15 metrics. Read the WARN lines.

## Known console quirk

On this machine, `capture.py` printed `[h264 ... 0.00 s (silent), 0.00 MB]` for a 12 s, 19.6 MB film
(19,625,188 bytes; 18.7 MiB). `ffprobe` reported `duration=12.0`. Trust `ffprobe` (or play the file), and
treat the console summary as a stale read, not a failed encode. Do not re-render on that line alone.
