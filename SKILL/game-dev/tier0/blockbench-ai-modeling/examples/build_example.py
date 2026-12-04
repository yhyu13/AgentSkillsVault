# -*- coding: utf-8 -*-
"""Build the lantern fixture used by the package gate.

The preview is drawn with Pillow from the same cube coordinates as the model.
It is a diagram, not a Blockbench render: it proves the packaging gate sees a
real image, not that the model looks good.
"""
import base64
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "lantern")

PNG_16 = ("iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAJUlEQVR42u3NMQEAAAgDoK1"
          "hYN8fDJgKpQAAAAAAAAAAAAAAAAAAAAB4G1IOAAGvGZJmAAAAAElFTkSuQmCC")

CUBES = [
    ("cap", [-4, 12, -4], [4, 16, 4]),
    ("glass_upper", [-3, 6, -3], [3, 12, 3]),
    ("glass_lower", [-3, 3, -3], [3, 6, 3]),
    ("base", [-4, 0, -4], [4, 2, 4]),
    ("handle_left", [-6, 16, -1], [-4, 24, 1]),
    ("handle_right", [4, 16, -1], [6, 24, 1]),
]


def faces(frm, to, uv=(0, 0, 4, 4)):
    return {f: {"uv": list(uv), "texture": 0}
            for f in ("north", "south", "east", "west", "up", "down")}


def draw_preview(path):
    from PIL import Image, ImageDraw
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (16, 19, 22))
    d = ImageDraw.Draw(img)
    for i in range(0, W, 80):
        d.line([(i, 0), (i, H)], fill=(26, 31, 36))
    for j in range(0, H, 80):
        d.line([(0, j), (W, j)], fill=(26, 31, 36))

    ox, oy, sx, sy, sz = 640, 520, 26, 13, 22

    def proj(x, y, z):
        return (ox + (x - y) * sx, oy + (x + y) * sy - z * sz)

    palette = {"cap": (224, 162, 60), "glass_upper": (79, 179, 166),
               "glass_lower": (59, 140, 129), "base": (154, 164, 174),
               "handle_left": (96, 106, 118), "handle_right": (96, 106, 118)}
    for name, frm, to in CUBES:
        base = palette[name]
        top = tuple(min(255, c + 30) for c in base)
        left = tuple(int(c * 0.55) for c in base)
        right = tuple(int(c * 0.72) for c in base)
        a, b, c, e = proj(frm[0], frm[1], frm[2]), proj(to[0], frm[1], frm[2]), proj(to[0], to[1], frm[2]), proj(frm[0], to[1], frm[2])
        a2, b2, c2, e2 = proj(frm[0], frm[1], to[2]), proj(to[0], frm[1], to[2]), proj(to[0], to[1], to[2]), proj(frm[0], to[1], to[2])
        d.polygon([a2, b2, c2, e2], fill=top, outline=(0, 0, 0))
        d.polygon([e2, c2, c, e], fill=right, outline=(0, 0, 0))
        d.polygon([b2, c2, c, b], fill=left, outline=(0, 0, 0))

    d.text((64, 56), "iron_lantern · fixture preview (drawn, not rendered)", fill=(236, 238, 240))
    d.text((64, 88), "6 cubes / 3 groups / 16x16 texture", fill=(150, 160, 170))
    img.save(path)


def main():
    os.makedirs(os.path.join(OUT, "export"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "shots"), exist_ok=True)

    elements = [{"name": n, "uuid": "c%d" % (i + 1), "from": f, "to": t,
                 "faces": faces(f, t), "origin": [0, 0, 0]}
                for i, (n, f, t) in enumerate(CUBES)]
    outliner = [
        {"name": "body", "uuid": "g1", "origin": [0, 0, 0], "children": ["c1", "c2", "c3", "c4"]},
        {"name": "handle_left", "uuid": "g2", "origin": [-5, 16, 0], "children": ["c5"]},
        {"name": "handle_right", "uuid": "g3", "origin": [5, 16, 0], "children": ["c6"]},
    ]
    anim = {
        "name": "idle", "loop": "loop", "length": 2,
        "animators": {
            "g2": {"name": "handle_left", "keyframes": [
                {"channel": "rotation", "time": 0, "data_points": [{"x": 0, "y": 0, "z": 0}]},
                {"channel": "rotation", "time": 2, "data_points": [{"x": 0, "y": 0, "z": 0}]}]},
            "g3": {"name": "handle_right", "keyframes": [
                {"channel": "rotation", "time": 0, "data_points": [{"x": 0, "y": 0, "z": 0}]},
                {"channel": "rotation", "time": 2, "data_points": [{"x": 0, "y": 0, "z": 0}]}]},
        },
    }
    model = {
        "meta": {"format_version": "4.10", "model_format": "bedrock_entity"},
        "name": "iron_lantern",
        "resolution": {"width": 16, "height": 16},
        "elements": elements,
        "outliner": outliner,
        "textures": [{"name": "lantern.png", "source": "data:image/png;base64," + PNG_16}],
        "animations": [anim],
    }
    with open(os.path.join(OUT, "iron_lantern.bbmodel"), "w", encoding="utf-8") as fh:
        json.dump(model, fh, ensure_ascii=False, indent=2)

    bones = [
        {"name": "body", "pivot": [0, 0, 0], "cubes": [
            {"origin": [-4, 12, -4], "size": [8, 4, 8], "uv": [0, 0]},
            {"origin": [-3, 6, -3], "size": [6, 6, 6], "uv": [0, 4]},
            {"origin": [-3, 3, -3], "size": [6, 3, 6], "uv": [0, 7]},
            {"origin": [-4, 0, -4], "size": [8, 2, 8], "uv": [0, 10]},
        ]},
        {"name": "handle_left", "pivot": [-5, 16, 0], "cubes": [{"origin": [-6, 16, -1], "size": [2, 8, 2], "uv": [0, 12]}]},
        {"name": "handle_right", "pivot": [5, 16, 0], "cubes": [{"origin": [4, 16, -1], "size": [2, 8, 2], "uv": [0, 12]}]},
    ]
    geo = {"format_version": "1.12.0", "minecraft:geometry": [{
        "description": {"identifier": "geometry.iron_lantern", "texture_width": 16, "texture_height": 16,
                        "visible_bounds_width": 2, "visible_bounds_height": 3, "visible_bounds_offset": [0, 1, 0]},
        "bones": bones}]}
    with open(os.path.join(OUT, "export", "iron_lantern.geo.json"), "w", encoding="utf-8") as fh:
        json.dump(geo, fh, ensure_ascii=False, indent=2)

    spec = {
        "name": "iron_lantern", "format": "bedrock_entity", "cube_budget": 40,
        "texture_max": 64, "grid": 16,
        "palette": ["#26221f", "#8a8f98", "#ffd166"],
        "animation": {"clips": ["idle"], "loop": True, "length_sec": 2},
    }
    with open(os.path.join(OUT, "spec.json"), "w", encoding="utf-8") as fh:
        json.dump(spec, fh, ensure_ascii=False, indent=2)

    try:
        draw_preview(os.path.join(OUT, "shots", "preview.png"))
    except ImportError:
        print("FAIL: Pillow is required to draw a preview that passes the 480x270 gate")
        return 1
    print("example written to %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
