# The paper spec: fill this before writing content

Copy this block into the project (or the top of `scene.js`) and replace every line with numbers. If the same
block would fit any similar prompt, it is not specific enough: change the palette, motifs, silhouettes,
structure types, light, life and sound to this subject's own world.

```text
BRIEF      place, culture, season, weather, time, scale, mood; must-haves and must-nots;
           each reference, its kind (papercraft or concept), and what it gives
SUBJECT    the world and its twist; what the viewer looks at first
STOCK      paper per layer (cardstock / kraft / watercolour / construction / tissue / corrugated), fibre amount
PALETTE    8-12 hex DERIVED from this brief, with roles: ground light/dark, lead family,
           2 contrasting accents, ink, shadow tint, haze
LIGHT      key colour + azimuth/elevation, frontal fill ratio, shadow tint, night/practical lights
LENS       fov, pitch (40-55), sharp band % of frame, max blur px @1080, what overlaps the bottom edge
FORMAT     every deliverable: aspect and size, fps, length, platform safe area
GROUND     this world's floor and its own features (deck plates, sand ripples, snow drifts, moss, tiles)
LAYOUT     the subject's leading line, landmarks, subject position, groups and clearings, 15-25 kinds
MOTION     mechanisms, rise/fall timing, stagger, idle sway, camera behaviour
LIFE       3-5 kinds from this environment (weather, flyers, smoke, creatures with behaviour)
TYPES      the structure type for each kind of piece, and any extension or new type
SOUND      none | flaps + steps (+ music); levels
BANNED     the fake-paper tells + anything this piece must not become
QA         the frames/sizes to capture and what each must show
```

## Starting numbers that held up

These come from the shipped source game and are recorded in the upstream `references/look.md`,
`worlds.md` and `formats.md` (in the upstream repo; not all are vendored here). They are starting points;
the brief wins.

| Property | Starting value | Why |
|---|---|---|
| Card thickness | 1.5-3 % of the hero's height | A zero-thickness plane reads as a sticker; a thick one as foam board |
| Print layers | 3-5 inks, 3+ value steps, one ornament | A flat fill reads as vector art; a layered collage reads as cut paper |
| Leaf/motif size | ~1/7 of the crown width; 15-25 leaves | Small thin motifs read as noise or spikes |
| Ground vs pieces | Ground ~0.16-0.22 brighter and 0.16-0.25 less saturated than the cards | Lets the pieces carry the colour |
| Key light | 45-65° off the camera axis, 45-55° up (20-35° at golden hour/dusk) | Shadows fall sideways and behind, where the camera sees them |
| Fill | ~1/4-1/3 of the key, from the camera side | Camera-facing cards otherwise go grey |
| Shadow tint | World-derived: warm amber by day, lilac-blue on snow, teal under water, navy at night | Grey/black shadows read as CG |
| Lens | 24-32° vertical FOV, camera 40-55° down | A long macro lens looking into a model |
| Sharp band | 36-45 % of the frame; 12-18 px blur at 1080p outside it | Tilt-shift miniature read |
| Pieces in frame | 100-250 pieces of ~20 kinds; groups of 4-8 different pieces | A full model world, not props on a plain |
| Identical props | At most ~3 in view | More reads as a demo |
| Hero | 3.6 units in 3D, 6-10 % of a 16:9 frame's height | Scale figure; a diorama or film may have none |
| Rise | 8-15 % overshoot, 2-3 cycle quiver, settled by ~1 s; stagger 0.05-0.1 s | Paper moves by rotating about creases |
| Paper sound | One flap per gesture, >=0.5 s apart; music leads, paper peak 16-20 dB below it | Sparse and warm, never constant |
| Paper energy | >=80 % below 1.5 kHz | Bright noise reads as plastic |

## Palette derivation (not a palette to copy)

1. Write the subject's own material words: rust oxide, black sand, wet moss, cream card, glass. Each word
   implies two or three hexes.
2. Pick one lead family the pieces carry, one pale muted ground, one dark ink, two accents that contrast
   with the lead (cream on rust, red on orange).
3. Check the ground is not the same value as the pieces; check the darkest 20 % is the world's shadow hue,
   not neutral grey.
4. Measure a reference if you have one: `python scripts/vendor/measure.py ref.png` prints its palette;
   then adjust your hexes, do not paste the reference's. `--palette` takes a hex list or a text/JSON file,
   not an image path.

Never start from the demo's or the gallery's hexes. Blind tests copied the example's roofs and greens into
a space station; the upstream notes this as the most common leak.

## Composition rules that decide whether it reads

- The printed ground runs past every edge of the frame: no horizon, sky, table, book edge, or page border.
- One leading line (a lane, a corridor, a current, a ski run), bending twice in frame; a straight road reads
  as a ruler.
- Subject off-centre; big blurred pieces overlap the bottom edge to sell the miniature scale.
- The sharp band is packed; open ground stays mostly outside it.
- Height comes from nested parallel cards (3-5 curved sails stepped 10-15 % in value), never a raised block
  of terrain.
- Anything walked on, under or into is built open (a deck on posts, ramps, stairs on stringers), never a
  solid block.

## Formats

Author the view for 16:9. Every other frame keeps the lens on its short side and re-frames:

| Format | Size | Note |
|---|---|---|
| 1080p | 1920x1080 | default film/review |
| 4K | 3840x2160 | prints and blur follow resolution |
| Reel / Shorts / TikTok | 1080x1920 | vertical comes closer; keep the subject inside the platform safe area (`?safe=all`) |
| Square | 1080x1080 | feed post |
| 4:5 | 1080x1350 | portrait feed |

`capture.py --size` accepts `1080p`, `4k`, `reel`, `square`, `feed`, `ultrawide`, `flat`, `scope`, or `WxH`.
