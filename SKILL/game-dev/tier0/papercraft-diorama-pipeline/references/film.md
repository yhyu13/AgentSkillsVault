# Film: a 12-second papercraft shot list that works

The video's Run A delivered a 12 s film with music and three shots: the scene pops up, the path passes
through the wisteria tunnel, the camera rises to the panorama. That is a good default for a one-sentence
demo. It needs no hero, no walking, and no image generation.

## Wiring (the shape used in `examples/spring-garden/scene.js`)

```js
import { polarCameraPos, glideSchedule } from 'papercraft/lib/paper-motion.js';
import { createHarness } from 'papercraft/harness.js';

const C = { ground: '#e4e7c8' };   // your palette; this one is the demo's ground
const H = createHarness({
  ground: C.ground,
  view: { pitch: 46, dist: 58, target: [0.5, 1.4, -2] },
  bounds: { x0: -38, x1: 38, z0: -38, z1: 26 },
  play: false,          // no walking hero
  autoOpen: false,      // nothing rises by itself: the film controls it
  subject: [0.5, -2],   // a tall frame swings toward this
});

// ... ground and pieces ...

const glide = glideSchedule({
  duration: 12, fps: 30,
  holdStart: 1.5, easeIn: 2.2, easeOut: 2.6, holdEnd: 2.2,
  dips: [{ at: 0.52, amount: 0.22, width: 0.12 }],   // slow at the arch
});

let moodK = -1;   // declared before the controller runs
H.setCameraController((t, dt, ctx) => {
  const k = glide(t), e = k * k * (3 - 2 * k);        // extra ease for a hand-held feel
  const azim = -0.34 + 0.26 * e;
  const dist = 46 + 20 * e;
  const pitch = 41 + 10 * e;
  const target = [0.5, 1.4 + 0.1 * e, -6 + 1.0 * e];
  const p = polarCameraPos({ target, azim, pitchDeg: pitch, dist, time: t, drift: 0.055 });
  ctx.camera.position.set(p[0], p[1], p[2]);
  ctx.target.set(target[0], target[1], target[2]);
  const mk = Math.max(0, Math.min(1, (t - 6.5) / 3.5));
  if (Math.abs(mk - moodK) > 0.01) { H.mixMood('day', 'golden', mk); moodK = mk; }
});

H.cue(0.45, () => H.setOpen(true));   // the whole world rises in flat-stack order
H.start();
```

Rules that matter:

- `H.setCameraController` replaces the harness camera every step. Set `ctx.target` as well as the camera,
  or the lens focuses on the old target.
- `H.mixMood(a, b, k)` must be called after `start()`, from a cue, a step hook, or the controller. Calling it
  once at `k=0.75` is a light jump; drive `k` across 2-4 s.
- `H.setOpen(true)` raises everything in flat-stack order. For a staged film, `H.cue(t, () => H.fold(handle))`
  raises one piece at a time; `H.fold` only works after `start()`.
- A camera controller is used by every capture, including `overview`. If you want an independent overview,
  make a separate page or a `?still` mode, or accept that `overview` is the film at `t=3.2`.

## Shot list (12 s)

| Time | Shot | Camera | What must be true |
|---|---|---|---|
| 0.0-1.5 | Flat page, then the world pops up | close, 41° pitch, target at the arch | Pieces rise by hinges, overshoot once, settled by ~3 s |
| 1.5-6.5 | Glide through the garden toward the arch | dolly out, azimuth drifts ~15° | Arch stays in frame; tulips and lanterns pass; no card cuts through another |
| 6.5-10 | Rise to the panorama | pitch 41→51°, dist 46→66 | Whole world in frame; ground past every edge; bottom edge has a blurred near piece |
| 10-12 | Hold, light warms | locked, slight drift | No two seconds identical; the light change is visible but not a jump |

## Capture

```bash
# 12 s at 30 fps; 360 frames; H.264 High, yuv420p, BT.709, +faststart
python scripts/vendor/capture.py . --page examples/spring-garden/index.html timeline=12,30

# stills at film times, for the review sheet
python scripts/vendor/capture.py . --page examples/spring-garden/index.html time=0.8 time=4 time=8 time=11.5
```

Our run: 360 frames, 12.0 s, 1600x900, 19.6 MB (18.7 MiB), encoded at ~85-92 fps through WebCodecs. The console
printed `0.00 s`; `ffprobe` said `duration=12.0`. Trust `ffprobe`.

## Audio

- The kit has procedural paper foley (`paper-sound.js`) and felt piano (`paper-music.js`).
- `capture.py --audio` renders the paper stem; `H.setMusicRenderer` adds a score. `--paper-ratio 18`
  sets the paper peak 18 dB under the music; `--lufs -16` sets the mix level; nothing is compressed.
- If the user supplies music or a voice track, pass `--music-wav` / `--paper-wav`; ffmpeg reads any format.
- The video's Run A had music; the film is not required to have it. If there is narration, the narration is
  the timing master, not the camera.

## Film checks

- [ ] A still of every shot (`time=`), each read at 100 % and 3x.
- [ ] A camera move in every shot unless the brief asks for a locked frame.
- [ ] Holds 2-3 s at most; on a 2 fps contact sheet no two neighbours alike.
- [ ] `checkContinuity()` on the camera evaluator if the path has cuts or loops.
- [ ] No page error, no hero clipping (if a hero exists), frame count matches.
- [ ] Audio: paper never constant; with music, paper peak 16-20 dB below it; >=80 % paper energy under 1.5 kHz.
