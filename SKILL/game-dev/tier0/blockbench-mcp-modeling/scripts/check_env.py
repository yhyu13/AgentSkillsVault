# -*- coding: utf-8 -*-
"""Check the Blockbench MCP bridge end to end.

  python check_env.py
  python check_env.py --json

Prints one line per check. Exit code 1 if the bridge is not usable, so a
skill (or a scheduler) can branch on it instead of guessing.
"""
import argparse
import json
import os
import shutil
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bb_client import BBClient, BBError  # noqa: E402

DEFAULT_URL = os.environ.get("BB_MCP_URL", "http://localhost:3000/bb-mcp")


def port_open(host, port, timeout=1.5):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def find_blockbench():
    exe = shutil.which("Blockbench") or shutil.which("blockbench")
    if exe:
        return exe
    local = os.environ.get("LOCALAPPDATA", "")
    cand = os.path.join(local, "Programs", "Blockbench", "Blockbench.exe")
    return cand if os.path.exists(cand) else ""


def plugin_file():
    appdata = os.environ.get("APPDATA", "")
    return os.path.join(appdata, "Blockbench", "plugins", "mcp.js")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = []

    exe = find_blockbench()
    rows.append(("blockbench.exe", bool(exe), exe or "not found"))

    pf = plugin_file()
    rows.append(("plugin file", os.path.exists(pf), pf if os.path.exists(pf) else "not found"))

    host_port = a.url.split("//", 1)[-1].split("/")[0]
    host, _, port = host_port.partition(":")
    port = int(port or 80)
    rows.append(("port %d" % port, port_open(host, port), a.url))

    server = {}
    tools = 0
    caps = {}
    try:
        c = BBClient(a.url, timeout=15)
        server = c.connect()
        tools = len(c.tools())
        caps = c.call_json("get_capabilities")
        rows.append(("mcp initialize", True, server.get("name", "?") + " " + server.get("version", "?")))
        rows.append(("tools available", tools > 0, "%d (no project: 17, java_block: 60, +8 after a texture)" % tools))
        bb = caps.get("blockbench", {})
        rows.append(("blockbench version", bool(bb.get("version")), bb.get("version", "?")))
        rows.append(("environment", bb.get("environment") == "desktop", bb.get("environment", "?")))
        rows.append(("project open", bool(caps.get("project")), json.dumps(caps.get("project"), ensure_ascii=False)[:80] if caps.get("project") else "none (informational)"))
    except BBError as e:
        rows.append(("mcp initialize", False, str(e)[:160]))

    ok = all(r[1] for r in rows if r[0] not in ("project open",))
    if a.json:
        print(json.dumps({"ok": ok, "rows": [{"check": r[0], "ok": r[1], "detail": r[2]} for r in rows],
                          "server": server, "capabilities": caps}, ensure_ascii=False, indent=2))
    else:
        for name, good, detail in rows:
            print("%-18s %s  %s" % (name, "PASS" if good else "FAIL", detail))
        print()
        print("bridge usable:", "yes" if ok else "no")
        if not ok:
            print("next: references/install.md (插件权限框 / 端口 / 客户端注册)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

