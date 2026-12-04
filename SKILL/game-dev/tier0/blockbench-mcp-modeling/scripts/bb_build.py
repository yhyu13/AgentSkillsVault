# -*- coding: utf-8 -*-
"""Build a greybox from a JSON spec, through Blockbench MCP.

  python bb_build.py spec.json --dry-run          # print what would happen
  python bb_build.py spec.json                   # new project + cubes
  python bb_build.py spec.json --project mcp-dagger --force   # replace open project
  python bb_build.py spec.json --into dagger-greybox          # add to that project
  python bb_build.py spec.json --shot out/greybox.png

Spec:

  {
    "name": "dagger",
    "format": "java_block",
    "group": "body",
    "cubes": [
      {"name": "blade", "from": [7,5,7.5], "to": [9,15,8.5], "origin": [8,10,8],
       "rotation": [0,0,0], "inflate": 0}
    ]
  }

Element objects are closed in the plugin schema: group and texture are
call-level, not per-cube, so they are taken from the spec top level here.
Cubes are sent in batches of 12 so one bad element does not throw away a
whole model.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bb_client import BBClient, BBError  # noqa: E402

BATCH = 12
ELEMENT_KEYS = {"name", "from", "to", "origin", "rotation", "inflate", "uv_offset",
                "mirror_uv", "shade", "shade_direction_override", "light_emission"}


def load_spec(path):
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    cubes = spec.get("cubes") or []
    if not cubes:
        raise SystemExit("spec has no cubes")
    for i, cube in enumerate(cubes):
        for key in ("from", "to"):
            if not isinstance(cube.get(key), list) or len(cube[key]) != 3:
                raise SystemExit("cube #%d missing %s [x,y,z]" % (i, key))
        bad = set(cube) - ELEMENT_KEYS
        if bad:
            raise SystemExit("cube #%d has fields the schema rejects: %s (group/texture belong at the spec top level)"
                             % (i, ", ".join(sorted(bad))))
    return spec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--url", default=os.environ.get("BB_MCP_URL", "http://localhost:3000/bb-mcp"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--into", default="", help="place into this open project (name or uuid) instead of creating one")
    ap.add_argument("--project", default="", help="name for the new project")
    ap.add_argument("--force", action="store_true", help="create a project even if one is already open")
    ap.add_argument("--shot", default="")
    a = ap.parse_args()
    spec = load_spec(a.spec)
    cubes = spec["cubes"]
    group = spec.get("group")

    if a.dry_run:
        print("spec:", spec.get("name"), "format:", spec.get("format", "(current project)"),
              "cubes:", len(cubes), "group:", group or "-")
        for c in cubes:
            print("  %-12s %s -> %s" % (c.get("name", "-"), c["from"], c["to"]))
        return 0

    try:
        c = BBClient(a.url)
        print("server:", c.connect())
        caps = c.call_json("get_capabilities")
        opened = caps.get("project") or {}
        if not opened:
            opened = (c.call_json("get_project_info") or {}).get("project") or {}

        if a.into:
            if not opened or (a.into not in (opened.get("name"), opened.get("uuid"))):
                raise SystemExit("--into %s does not match the open project (%s). Open it first, or drop --into."
                                 % (a.into, opened.get("name") or "none"))
            print("target project:", opened.get("name"))
        else:
            if opened and not a.force:
                raise SystemExit("a project is already open (%s). create_project replaces it and can drop unsaved "
                                 "work; pass --project <name> --force, or use --into <name>."
                                 % opened.get("name"))
            name = a.project or spec.get("name", "untitled")
            r = c.call_json("create_project", {"name": name, "format": spec.get("format", "java_block")})
            print("project:", r)

        made = 0
        for start in range(0, len(cubes), BATCH):
            batch = cubes[start:start + BATCH]
            args = {"elements": batch}
            if group:
                args["group"] = group
            try:
                out = c.call_json("place_cube", args)
            except BBError as e:
                if group and "not found" in str(e):
                    print("group %r missing, creating it" % group)
                    c.call_json("add_group", {"name": group})
                    out = c.call_json("place_cube", args)
                else:
                    raise
            made += len(batch)
            print("batch %d-%d:" % (start + 1, start + len(batch)), out)
        info = c.call_json("get_project_info")
        print("counts:", json.dumps(info.get("counts"), ensure_ascii=False))
    except BBError as e:
        raise SystemExit("bridge error: %s" % e)

    if a.shot:
        size, blank = c.shot(a.shot)
        print("shot:", a.shot, size, "bytes", "" if blank is None else ("BLANK — retry with --app" if blank else "ok"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

