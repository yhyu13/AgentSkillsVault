# -*- coding: utf-8 -*-
"""Small Blockbench MCP client (Streamable HTTP, JSON-RPC 2.0).

The desktop plugin listens on http://localhost:3000/bb-mcp while Blockbench is
open. Use it to prove the bridge is alive, to run the same calls a chat client
would, and to get frames you can actually look at.

  python bb_client.py doctor
  python bb_client.py tools
  python bb_client.py call get_project_info
  python bb_client.py call place_cube --json-file payload.json
  Get-Content payload.json -Raw | python bb_client.py call place_cube --stdin
  python bb_client.py shot out/greybox.png          # active viewport
  python bb_client.py shot out/app.png --app        # whole app window

On Windows PowerShell a JSON argument loses its inner double quotes before
Python sees it, so prefer --json-file or --stdin there. Both paths are tested.
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "http://localhost:3000/bb-mcp"


class BBError(RuntimeError):
    pass


class BBClient:
    def __init__(self, url=DEFAULT_URL, timeout=60):
        self.url = url
        self.timeout = timeout
        self.session = None
        self._id = 0

    def _post(self, payload, expect_reply=True):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json, text/event-stream")
        if self.session:
            req.add_header("Mcp-Session-Id", self.session)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                headers = dict(r.headers)
                body = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            raise BBError("HTTP %d from %s: %s" % (e.code, self.url, e.read().decode("utf-8", "replace")[:400]))
        except urllib.error.URLError as e:
            raise BBError("cannot reach %s (%s). Is Blockbench open with the MCP plugin loaded?" % (self.url, e.reason))
        session = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
        if session:
            self.session = session
        if not expect_reply or not body.strip():
            return None
        text = body.strip()
        if text.startswith("event:") or text.startswith("data:"):
            chunks = [ln[5:].strip() for ln in text.splitlines() if ln.startswith("data:")]
            text = chunks[-1] if chunks else ""
        try:
            return json.loads(text)
        except ValueError:
            raise BBError("non-JSON reply: %s" % text[:300])

    def connect(self):
        self._id += 1
        msg = self._post({"jsonrpc": "2.0", "id": self._id, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "bb-client", "version": "1.0"}}})
        info = (msg or {}).get("result", {}).get("serverInfo", {})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, expect_reply=False)
        return info

    def tools(self):
        msg = self._post({"jsonrpc": "2.0", "id": 900, "method": "tools/list", "params": {}})
        return (msg or {}).get("result", {}).get("tools", [])

    def call(self, name, arguments=None):
        self._id += 1
        msg = self._post({"jsonrpc": "2.0", "id": self._id, "method": "tools/call",
                          "params": {"name": name, "arguments": arguments or {}}})
        if msg and msg.get("error"):
            raise BBError("%s failed: %s" % (name, json.dumps(msg["error"], ensure_ascii=False)[:600]))
        return (msg or {}).get("result", {})

    def call_json(self, name, arguments=None):
        result = self.call(name, arguments)
        if result.get("isError"):
            raise BBError("%s returned isError: %s" % (name, json.dumps(result, ensure_ascii=False)[:600]))
        out = []
        for block in result.get("content", []):
            if block.get("type") == "text":
                try:
                    out.append(json.loads(block["text"]))
                except ValueError:
                    out.append(block["text"])
        return out[0] if len(out) == 1 else out

    def call_image(self, name, arguments=None):
        result = self.call(name, arguments)
        for block in result.get("content", []):
            if block.get("type") == "image":
                return base64.b64decode(block["data"])
        raise BBError("%s returned no image: %s" % (name, json.dumps(result, ensure_ascii=False)[:300]))

    def shot(self, path, app=False, max_size=1400):
        """Save a frame and say whether it looks blank.

        capture_screenshot reads the viewport, which comes back black while
        another window covers Blockbench; capture_app_screenshot grabs the
        whole window instead. The uniform-pixel check catches the first case
        so a black PNG is never reported as a good one.
        """
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        if app:
            png = self.call_image("capture_app_screenshot", {})
        else:
            png = self.call_image("capture_screenshot", {"view": "active", "max_size": max_size})
        with open(path, "wb") as f:
            f.write(png)
        blank = None
        try:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(png)).convert("RGB")
            small = im.resize((64, 36))
            px = list(small.getdata())
            top = max(set(px), key=px.count)
            blank = (px.count(top) / float(len(px))) > 0.90
        except ImportError:
            print("blank check skipped: Pillow not installed (pip install pillow) - look at the PNG yourself")
        except Exception as e:
            print("blank check skipped: %s" % e)
        return len(png), blank


def read_payload(args):
    if args.json_file:
        with open(args.json_file, encoding="utf-8") as f:
            return json.load(f)
    if args.stdin:
        text = sys.stdin.read()
        return json.loads(text) if text.strip() else {}
    if args.payload:
        try:
            return json.loads(args.payload)
        except ValueError as e:
            raise SystemExit("payload is not valid JSON (%s). On PowerShell use --json-file or --stdin: "
                             "quotes get stripped from command-line JSON." % e)
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["doctor", "tools", "call", "shot"])
    ap.add_argument("name", nargs="?")
    ap.add_argument("payload", nargs="?")
    ap.add_argument("--json-file", default="")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--app", action="store_true", help="capture the whole app window instead of the viewport")
    ap.add_argument("--url", default=os.environ.get("BB_MCP_URL", DEFAULT_URL))
    a = ap.parse_args()
    c = BBClient(a.url)
    info = c.connect()
    print("server:", json.dumps(info, ensure_ascii=False))
    if a.cmd == "doctor":
        caps = c.call_json("get_capabilities")
        print(json.dumps(caps, ensure_ascii=False)[:800])
        tools = c.tools()
        print("tools:", len(tools), [t["name"] for t in tools][:15])
    elif a.cmd == "tools":
        for t in c.tools():
            print("%-32s %s" % (t.get("name"), (t.get("description") or "")[:100]))
    elif a.cmd == "call":
        print(json.dumps(c.call_json(a.name, read_payload(a)), ensure_ascii=False)[:4000])
    elif a.cmd == "shot":
        if not a.name:
            raise SystemExit("shot needs an output path")
        size, blank = c.shot(a.name, app=a.app)
        print("wrote %s (%d bytes)%s" % (a.name, size, "" if blank is None else
                                        ("  WARNING: looks blank/uniform — retry with --app" if blank else "  ok")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

