# The upstream checklist (20 bullets)

Vendored from `xikhar/papercraft` `skills/papercraft/SKILL.md` section 8, MIT, commit `30e9aaf`
(2026-11-28). This is the canonical list this skill means by "the checklist".

Do not equate it with the video's "22 checks": the video reports that the author's own run had 22
self-checks; this section 8 has 20 bullets. The two numbers come from different lists. Call this one
"the 20-bullet checklist" and quote the video's 22 only as the uploader's statement.

- [ ] Ground past every edge; no sky, horizon, table or book edge; the camera 40-55 degrees down.
- [ ] Every deliverable format captured at its own size: the same world, the subject in frame (in a 9:16 frame
      inside the platform's safe area: `?safe=all`), the far rows of a tall frame filled.
- [ ] A full model world: groups of different chunky pieces, the sharp band packed (barePct <= ~55), open ground
      mostly outside it, a leading line, the subject off-centre, big blurred pieces at the bottom edge.
- [ ] Upright round things are slotted crosses, both planes printed, none edge-on; low things are single cards facing
      the camera.
- [ ] No stamped repeats: 4-6 seeded variants per kind (outline, size +-15 %, print), twins 3+ piece-widths apart,
      no open patch over ~1/6 of the frame without a group.
- [ ] Palette, ground and leading lines are this brief's (and its references'): no colour from the example or the
      gallery, no river or wash formula unless the subject has them (a renamed river is the same leak), one leading
      line unless it has two routes; muted paper greens, cream whites, dark inks, no colour fog.
- [ ] No straight ground edge over ~15 % of the frame width: leading lines bend twice in frame, region borders are
      torn with a pale fibrous fringe; the middle gets volume from nested landforms (3-5 cards stepped in value).
- [ ] If there is a hero: a 3D paper model that reads from every side and turns to face the way it walks (striding
      limbs, a readable face, costume detail, toy proportions, colours that contrast with the ground), and no card of
      him cuts into another, standing or walking.
- [ ] No card cuts into another in any moving construction, at a few poses; no flicker where two cards overlap.
- [ ] Nothing glossy; under ~1 % clipped pixels; the darkest 20 % take the world's shadow colour, never neutral grey.
- [ ] A contact shadow under every standing piece; cast shadows where the camera sees them; camera-facing cards not
      grey.
- [ ] Cut edges: a thin dark line and a pale highlight on the lit side only; no halo, no edge-on slivers, no
      stair-stepped edges, nothing along folds.
- [ ] Every print a layered collage (3+ values, lip + short shadow, an ornament, a contrasting accent) designed for
      this subject; never a flat fill, a thin ink drawing or a fill with noise, never a countryside example.
- [ ] Everything walked on, under or into is built open; if there is a hero, he walks it: feet on the surface,
      never inside a rail or floating; water and walls stop him.
- [ ] One sharp band across the subject, top and bottom blurred; nothing important blurred, the hero (if any) always
      inside it.
- [ ] Motion: hinge rotation only; one overshoot, settled by ~1 s; nothing pops in; a scripted camera or actor passes
      `checkContinuity()` (no teleports). Sound (if any): never constant; with music, the music leads (paper peak
      16-20 dB below it) and the paper is warm (>= ~80 % of its energy under 1.5 kHz).
- [ ] A user's logo or mark keeps its exact proportions, with nothing added round it, and passes `validateOutline()`.
- [ ] The world is alive with its own life: 3-5 kinds from this environment (weather, flyers, smoke, creatures with
      a behaviour), small and slow, never filling the air; a still frame shows a few of them.
- [ ] With a target or reference frame: each review frame beside it and `measure.py frame --target target` run; the
      subject's size in the frame, the brightness, the saturation and the sharp band within reach of the target's.
      Passing gates do not show this.
- [ ] A film: a still of every shot (`time=`) checked as above; a camera move in every shot unless the brief asks
      for a locked frame; holds of 2-3 s at most; on a 2 fps contact sheet no two neighbours alike.

Count: 20. The list is a defect list, not a taste model; a green checklist has to be followed by a look at the
frames.
