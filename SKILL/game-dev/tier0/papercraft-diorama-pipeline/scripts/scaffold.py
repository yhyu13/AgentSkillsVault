#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Scaffold a papercraft project from the vendored kit and the spring-garden demo.

Usage:
    python scripts/scaffold.py <target-dir> [--title "My Garden"] [--force]

Writes:
    <target>/index.html          import map -> ./papercraft/
    <target>/scene.js            the demo scene, ready to edit
    <target>/papercraft/lib/     the kit (paperkit-2d/3d, motion, sound, music, life)
    <target>/papercraft/harness.js
    <target>/README.md           how to serve, test and capture

The target must not exist unless --force is passed. The script never edits the skill's own examples.
"""
import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "assets" / "kit"
DEMO = ROOT / "examples" / "spring-garden"

BLANK_SCENE = """// Your scene. One printed card on a printed ground; replace it with your own pieces.
import * as P2 from 'papercraft/lib/paperkit-2d.js';
import { createHarness } from 'papercraft/harness.js';

const C = { ground: '#e7e1cf', card: '#d98c6a', wash: '#d8cfb6' };
const H = createHarness({
  ground: C.ground,
  view: { pitch: 46, dist: 40, target: [0, 1.2, 0] },
  bounds: { x0: -30, x1: 30, z0: -30, z1: 30 },
  play: false, autoOpen: false, subject: [0, 0],
});

H.printGround(({ washes, torn }) => {
  washes([C.wash, C.ground]);
  torn([[-9, -9], [9, -9], [9, 9], [-9, 9]], P2.rgba(C.wash, 0.65));
});

const card = P2.fromDrawing((g) => {
  g.fillStyle = '#000';
  g.beginPath(); g.roundRect(-2, 0, 4, 5, 0.25); g.fill();
}, { w: 4.5, h: 5.5, name: 'test-card' });

H.popup(card, (P) => {
  P.gradient(P2.shade(C.card, 0.12), P2.shade(C.card, -0.12), 0.45);
  P.layer(P2.shape.rect(2.4, 2.2).map(([x, y]) => [x, y + 1.2]), P2.shade(C.card, 0.2), { lip: 0.7 });
  P.innerShade(P2.shade(C.card, -0.6), { alpha: 0.3, blurPx: 8 });
}, { x: 0, z: 0, yaw: 0 });

H.cue(0.4, () => H.setOpen(true));
H.start();
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--title", default="Papercraft Diorama")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--blank", action="store_true", help="write a minimal scene stub instead of the demo")
    a = ap.parse_args()
    target = Path(a.target).expanduser().resolve()
    if target.is_file():
        sys.exit(f"scaffold: {target} is a file, not a directory")
    if target.exists() and any(target.iterdir()) and not a.force:
        sys.exit(f"scaffold: {target} is not empty; pass --force to overwrite index.html and scene.js only (the papercraft/ kit is left untouched; delete it yourself to refresh it)")
    target.mkdir(parents=True, exist_ok=True)

    dst_kit = target / "papercraft"
    if dst_kit.exists():
        print(f"! {dst_kit} exists: kit left untouched (delete it yourself to refresh); writing page/scene only")
    else:
        shutil.copytree(KIT, dst_kit)
    lic = ROOT / "assets" / "LICENSE-papercraft.txt"
    if lic.exists() and not (dst_kit / "LICENSE-papercraft.txt").exists():
        shutil.copyfile(lic, dst_kit / "LICENSE-papercraft.txt")

    html = (DEMO / "index.html").read_text(encoding="utf-8")
    html = html.replace("Spring Garden - papercraft diorama", a.title)
    html = html.replace('"papercraft/": "../../assets/kit/"', '"papercraft/": "./papercraft/"')
    (target / "index.html").write_text(html, encoding="utf-8")

    if a.blank:
        (target / "scene.js").write_text(BLANK_SCENE, encoding="utf-8")
    else:
        scene = (DEMO / "scene.js").read_text(encoding="utf-8")
        (target / "scene.js").write_text(scene, encoding="utf-8")

    readme = f"""# {a.title}

Scaffolded by papercraft-diorama-pipeline. The kit is vendored in `papercraft/` (MIT, xikhar/papercraft).

```bash
python -m http.server -d . --bind 127.0.0.1 8000
# http://127.0.0.1:8000/
```

Material test: open `/?test`. Other frame: `/?size=1080x1920`.

Capture:

```bash
python <skill>/scripts/vendor/capture.py . overview test midrise
python <skill>/scripts/vendor/capture.py . timeline=12,30
python <skill>/scripts/vendor/measure.py frames/overview.png
```

Edit `scene.js`: palette, ground print, pieces, placement, film camera. Do not edit `papercraft/harness.js`.
"""
    if not (target / "README.md").exists():
        (target / "README.md").write_text(readme, encoding="utf-8")
    else:
        print("! README.md exists: left untouched")

    print(f"OK {target}")
    print("next: python -m http.server -d %s --bind 127.0.0.1 8000" % target)
    print("capture: python %s %s overview test" % (ROOT / "scripts" / "vendor" / "capture.py", target))


if __name__ == "__main__":
    main()
