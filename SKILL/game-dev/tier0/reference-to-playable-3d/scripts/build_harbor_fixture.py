"""Build an original modular test kit and verify Blender FBX round-trip dimensions and origins.

Run with Blender's embedded Python in a scratch output directory:
  blender --background --factory-startup --python-exit-code 1 --python build_fixture.py -- OUTPUT_DIR
"""
from pathlib import Path
import json
import math
import sys

import bpy


def make_mesh(name, vertices, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def cuboid(x0, x1, y0, y1, z0, z1):
    vertices = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
             (2, 3, 7, 6), (3, 0, 4, 7)]
    return vertices, faces


def blocks(name, parts):
    vertices, faces = [], []
    for params in parts:
        v, f = cuboid(*params)
        faces.extend(tuple(i + len(vertices) for i in face) for face in f)
        vertices.extend(v)
    return make_mesh(name, vertices, faces)


def wall(window=False):
    left = [(0, 1.4, 0, .25, 0, 3)]
    if window:
        left = [(0, 1.4, 0, .25, 0, 1.2), (0, 1.4, 0, .25, 1.92, 3),
                (0, .36, 0, .25, 1.2, 1.92), (.96, 1.4, 0, .25, 1.2, 1.92)]
    parts = left + [(2.6, 4, 0, .25, 0, 3), (1.4, 2.6, 0, .25, 2.3, 3)]
    return blocks("wall_window_v1" if window else "wall_stone_v1", parts)


def probe():
    return blocks("probe_1m", [(0, 1, 0, .6, 0, .45), (.78, 1, 0, .21, .45, .8)])


def roof():
    vertices = [(0, 0, 0), (0, 4.4, 0), (0, 2.2, 1.35),
                (4.4, 0, 0), (4.4, 4.4, 0), (4.4, 2.2, 1.35)]
    faces = [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    return make_mesh("roof_clay_v1", vertices, faces)


def assert_close(got, expected, label, tol=.001):
    values = [float(x) for x in got]
    if any(not math.isclose(a, b, rel_tol=0, abs_tol=tol) for a, b in zip(values, expected)):
        raise RuntimeError(f"{label}: expected {expected}, got {values}")
    return [round(x, 6) for x in values]


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(args) != 1:
        raise SystemExit("provide one scratch output directory after --")
    out = Path(args[0]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    exports = out / "exports"
    exports.mkdir(exist_ok=True)
    outputs = [out / "harbor-fixture.blend", out / "roundtrip.json",
               exports / "wall_stone_v1.fbx", exports / "wall_window_v1.fbx",
               exports / "roof_clay_v1.fbx", exports / "probe_1m.fbx"]
    if any(f.exists() for f in outputs):
        raise SystemExit("choose an output directory without existing fixture files")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    parts = [(wall(), [4, .25, 3]), (wall(window=True), [4, .25, 3]),
             (roof(), [4.4, 4.4, 1.35]), (probe(), [1, .6, .8])]
    names = [obj.name for obj, _ in parts]
    for obj, _ in parts:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(filepath=str(exports / (obj.name + ".fbx")), use_selection=True, object_types={"MESH"})
    parts[1][0].location = (5, 0, 0)
    parts[2][0].location = (-.2, -2.075, 3.0)
    parts[3][0].location = (0, -3.5, 0)
    bpy.ops.wm.save_as_mainfile(filepath=str(outputs[0]))

    verified = []
    for name, (_, expected) in zip(names, parts):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = "METRIC"
        filename = f"exports/{name}.fbx"
        bpy.ops.import_scene.fbx(filepath=str(out / filename))
        meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
        if len(meshes) != 1:
            raise RuntimeError(f"{name}: expected exactly one imported mesh")
        obj = meshes[0]
        bpy.context.view_layer.update()
        if name == "probe_1m":
            high = [obj.matrix_world @ v.co for v in obj.data.vertices]
            high = [v for v in high if v.z > .7]
            if len(high) != 4 or min(v.x for v in high) < .779 or max(v.y for v in high) > .211:
                raise RuntimeError("probe lost the positive X direction marker")
        verified.append({
            "id": name, "path": filename,
            "dimensions_m": assert_close(obj.dimensions, expected, name),
            "pivot_m": assert_close(obj.matrix_world.translation, [0, 0, 0], name + " pivot"),
        })

    result = {"scope":"Blender FBX export + Blender reimport", "blender":bpy.app.version_string,
              "modules":verified, "tolerance_m":.001}
    outputs[1].write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


main()
