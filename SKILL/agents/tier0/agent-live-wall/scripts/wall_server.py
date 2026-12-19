#!/usr/bin/env python3
"""Local read-only live wall server for supervising parallel agents."""
from __future__ import annotations

import argparse
import json
import math
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wall_core import (  # noqa: E402
    is_loopback_host,
    load_state,
    media_path,
    state_to_markdown,
    validate_stale_after,
)

MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Live wall</title>
<style>
  :root { color-scheme: dark; --bg:#0b1020; --panel:#141b2e; --panel2:#1a233a; --line:#2a3554;
    --text:#e8edf7; --muted:#8d9ab8; --ok:#37d67a; --warn:#f5b942; --bad:#ff5d6c; --blue:#5b9dff; --violet:#9b7bff; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--text);
    font-family: "Segoe UI", "Microsoft YaHei", system-ui, sans-serif; }
  header { padding:18px 24px 10px; border-bottom:1px solid var(--line);
    display:flex; flex-wrap:wrap; align-items:center; gap:14px 22px; }
  h1 { margin:0; font-size:22px; letter-spacing:.4px; }
  .clock { font-variant-numeric: tabular-nums; color:var(--muted); font-size:14px; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; margin-left:auto; }
  .chip { padding:6px 11px; border-radius:999px; background:var(--panel2); border:1px solid var(--line);
    font-size:13px; white-space:nowrap; }
  .chip strong { font-size:15px; margin-right:4px; }
  .chip.working strong { color:var(--ok); }
  .chip.finished strong { color:var(--blue); }
  .chip.stale strong { color:var(--warn); }
  .chip.blocked strong { color:var(--bad); }
  .statusline { width:100%; font-size:12px; color:var(--muted); }
  .statusline.offline { color:var(--bad); }
  .issues { margin:10px 24px 0; padding:10px 12px; border:1px solid #5c4a1f; border-radius:8px;
    background:#231d0e; color:#f2d98c; font-size:12px; }
  .issues:empty { display:none; }
  main { display:grid; grid-template-columns:repeat(auto-fit, minmax(280px, 1fr)); gap:16px; padding:16px 24px 32px; }
  .lane { background:var(--panel); border:1px solid var(--line); border-radius:12px; min-height:180px;
    display:flex; flex-direction:column; }
  .lane h2 { margin:0; padding:11px 13px; font-size:13px; text-transform:uppercase; letter-spacing:1px;
    color:var(--muted); border-bottom:1px solid var(--line); display:flex; justify-content:space-between; }
  .lane .count { color:var(--text); }
  .lane-body { padding:11px; display:flex; flex-direction:column; gap:11px; }
  .empty { color:var(--muted); font-size:12px; padding:8px 2px; }
  .tile { background:var(--panel2); border:1px solid var(--line); border-radius:10px; padding:11px;
    display:flex; flex-direction:column; gap:8px; }
  .tile.stale { border-color:#8a6d1d; }
  .tile-top { display:flex; justify-content:space-between; gap:8px; align-items:flex-start; }
  .tile-name { font-weight:700; font-size:14px; overflow-wrap:anywhere; }
  .pill { font-size:11px; padding:2px 8px; border-radius:999px; background:#22304d; color:#cfe0ff;
    white-space:nowrap; }
  .pill.working { color:#bdf5d2; background:#163a28; }
  .pill.blocked { color:#ffd0d5; background:#421c22; }
  .pill.done { color:#c8d3ea; background:#27324a; }
  .pill.stale { color:#ffe2a1; background:#423314; }
  .meta { font-size:12px; color:var(--muted); overflow-wrap:anywhere; }
  .activity { font-size:13px; line-height:1.45; white-space:pre-wrap; overflow-wrap:anywhere; }
  .shot { width:100%; max-height:180px; object-fit:cover; border-radius:6px; border:1px solid var(--line);
    background:#0e1426; }
  .foot { display:flex; justify-content:space-between; gap:8px; font-size:11px; color:var(--muted); }
  @media (max-width: 600px) { header { padding:14px 14px 8px; } main { padding:12px; grid-template-columns:1fr; } }
</style>
</head>
<body>
<header>
  <h1>Live wall</h1>
  <span class="clock" id="clock">--:--:--</span>
  <div class="chips">
    <span class="chip working"><strong id="s-working">0</strong>working right now</span>
    <span class="chip finished"><strong id="s-finished">0</strong>jobs finished</span>
    <span class="chip"><strong id="s-started">0</strong>jobs started in all</span>
    <span class="chip stale"><strong id="s-stale">0</strong>stale</span>
    <span class="chip blocked"><strong id="s-blocked">0</strong>blocked</span>
  </div>
  <div class="statusline" id="statusline">connecting…</div>
</header>
<div class="issues" id="issues"></div>
<main id="lanes"></main>
<script>
(function () {
  var REFRESH_MS = 2000;
  var LANES = [
    ["working", "Working right now"],
    ["blocked", "Blocked"],
    ["queued", "Queued"],
    ["done", "Done"],
    ["stale", "Stale"]
  ];
  var lastState = null;
  var offline = false;

  function byId(id) { return document.getElementById(id); }
  function setText(id, value) { byId(id).textContent = String(value); }

  function tickClock() {
    var now = new Date();
    var hh = String(now.getHours()).padStart(2, "0");
    var mm = String(now.getMinutes()).padStart(2, "0");
    var ss = String(now.getSeconds()).padStart(2, "0");
    setText("clock", hh + ":" + mm + ":" + ss);
  }

  function fmtAge(seconds) {
    if (seconds === null || seconds === undefined) { return "unknown age"; }
    if (seconds < 60) { return Math.round(seconds) + "s ago"; }
    if (seconds < 3600) { return Math.round(seconds / 60) + "m ago"; }
    return Math.round(seconds / 3600) + "h ago";
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined && text !== null) { node.textContent = String(text); }
    return node;
  }

  function buildTile(agent) {
    var tile = el("article", "tile" + (agent.stale ? " stale" : ""));
    var top = el("div", "tile-top");
    top.appendChild(el("div", "tile-name", agent.name || agent.id));
    top.appendChild(el("span", "pill " + agent.effective_status, agent.effective_status));
    tile.appendChild(top);

    var metaParts = [];
    if (agent.model) { metaParts.push(agent.model); }
    if (agent.role) { metaParts.push(agent.role); }
    if (metaParts.length) { tile.appendChild(el("div", "meta", metaParts.join(" · "))); }

    if (agent.activity) { tile.appendChild(el("div", "activity", agent.activity)); }
    if (agent.job) { tile.appendChild(el("div", "meta", "job: " + agent.job)); }

    if (agent.image) {
      var img = document.createElement("img");
      img.className = "shot";
      img.loading = "lazy";
      img.alt = "Latest snapshot from " + (agent.name || agent.id);
      img.src = "/media/" + encodeURIComponent(agent.image);
      tile.appendChild(img);
    }

    var foot = el("div", "foot");
    foot.appendChild(el("span", "", fmtAge(agent.age_seconds)));
    foot.appendChild(el("span", "", "started " + agent.jobs_started + " · finished " + agent.jobs_finished));
    tile.appendChild(foot);
    return tile;
  }

  function render(state) {
    lastState = state;
    var s = state.summary || {};
    setText("s-working", s.working_now || 0);
    setText("s-finished", s.jobs_finished || 0);
    setText("s-started", s.jobs_started || 0);
    setText("s-stale", s.stale || 0);
    setText("s-blocked", s.blocked || 0);

    var lanesRoot = byId("lanes");
    var groups = {};
    LANES.forEach(function (pair) { groups[pair[0]] = []; });
    (state.agents || []).forEach(function (agent) {
      var key = agent.effective_status;
      if (!groups[key]) { groups[key] = []; }
      groups[key].push(agent);
    });

    var fragment = document.createDocumentFragment();
    LANES.forEach(function (pair) {
      var key = pair[0];
      var list = groups[key] || [];
      var lane = el("section", "lane");
      var heading = el("h2");
      heading.appendChild(el("span", "", pair[1]));
      heading.appendChild(el("span", "count", list.length));
      lane.appendChild(heading);
      var body = el("div", "lane-body");
      if (!list.length) {
        body.appendChild(el("div", "empty", "No agents"));
      } else {
        list.forEach(function (agent) { body.appendChild(buildTile(agent)); });
      }
      lane.appendChild(body);
      fragment.appendChild(lane);
    });
    if (lanesRoot.replaceChildren) {
      lanesRoot.replaceChildren(fragment);
    } else {
      while (lanesRoot.firstChild) { lanesRoot.removeChild(lanesRoot.firstChild); }
      lanesRoot.appendChild(fragment);
    }

    var issues = [];
    (state.errors || []).forEach(function (e) {
      issues.push("error " + e.file + ": " + e.error);
    });
    (state.warnings || []).forEach(function (w) {
      issues.push("warning " + w.file + ": " + w.warning);
    });
    byId("issues").textContent = issues.join("  |  ");
  }

  function updateStatus() {
    var line = byId("statusline");
    if (offline) {
      line.className = "statusline offline";
      line.textContent = "offline — keeping last state, retrying…";
      return;
    }
    line.className = "statusline";
    if (lastState) {
      line.textContent = "live · refreshed " + new Date().toLocaleTimeString() +
        " · stale after " + lastState.stale_after_seconds + "s · " +
        (lastState.agents || []).length + " agents";
    } else {
      line.textContent = "connecting…";
    }
  }

  function poll() {
    fetch("/api/state", { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) { throw new Error("HTTP " + res.status); }
        return res.json();
      })
      .then(function (state) {
        offline = false;
        render(state);
        updateStatus();
      })
      .catch(function () {
        offline = true;
        updateStatus();
      });
  }

  tickClock();
  setInterval(tickClock, 1000);
  poll();
  setInterval(poll, REFRESH_MS);
})();
</script>
</body>
</html>
"""


class WallServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, handler_class, state_dir: Path, stale_after: float, quiet: bool, allow_non_loopback: bool = False):
        self.state_dir = Path(state_dir)
        self.stale_after = float(stale_after)
        self.quiet = bool(quiet)
        self.allow_non_loopback = bool(allow_non_loopback)
        super().__init__(server_address, handler_class)


class WallHandler(BaseHTTPRequestHandler):
    server_version = "AgentLiveWall/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # noqa: A003
        if not getattr(self.server, "quiet", True):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass

    def do_GET(self):  # noqa: N802
        self._handle(send_body=True)

    def do_HEAD(self):  # noqa: N802
        self._handle(send_body=False)

    def _send(self, status: int, body: bytes, content_type: str, extra=None, send_body=True):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.end_headers()
        if send_body and body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _host_allowed(self, host_header):
        if not host_header:
            return False
        host = host_header.strip().lower()
        if host.startswith("["):
            hostname = host[1:].split("]", 1)[0]
        else:
            hostname = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
        hostname = hostname.rstrip(".")
        if is_loopback_host(hostname):
            return True
        bound = str(self.server.server_address[0]).strip("[]").lower()
        if hostname == bound:
            return True
        if getattr(self.server, "allow_non_loopback", False) and bound in ("0.0.0.0", "::", ""):
            return True
        return False

    def _send_file(self, target: Path, content_type: str, send_body: bool):
        try:
            size = target.stat().st_size
            handle = target.open("rb")
        except OSError:
            self._send(404, b"not found\n", "text/plain; charset=utf-8", send_body=send_body)
            return
        with handle:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            if send_body:
                try:
                    while True:
                        chunk = handle.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    pass

    def _handle(self, send_body: bool):
        if not self._host_allowed(self.headers.get("Host")):
            self._send(403, b"forbidden host\n", "text/plain; charset=utf-8", send_body=send_body)
            return
        raw_path = urlsplit(self.path).path
        try:
            path = unquote(raw_path)
        except Exception:
            self._send(400, b"bad request\n", "text/plain; charset=utf-8", send_body=send_body)
            return
        if "\x00" in path:
            self._send(400, b"bad request\n", "text/plain; charset=utf-8", send_body=send_body)
            return

        if path in ("/", "/index.html"):
            body = HTML.encode("utf-8")
            self._send(
                200,
                body,
                "text/html; charset=utf-8",
                {
                    "Cache-Control": "no-store",
                    "Content-Security-Policy": (
                        "default-src 'self'; img-src 'self' data:; "
                        "style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                        "connect-src 'self'; base-uri 'none'; form-action 'none'"
                    ),
                    "Referrer-Policy": "no-referrer",
                },
                send_body,
            )
            return

        if path == "/api/state":
            state = load_state(self.server.state_dir, stale_after=self.server.stale_after)
            body = json.dumps(state, ensure_ascii=False).encode("utf-8")
            self._send(
                200,
                body,
                "application/json; charset=utf-8",
                {"Cache-Control": "no-store"},
                send_body,
            )
            return

        if path == "/api/digest":
            state = load_state(self.server.state_dir, stale_after=self.server.stale_after)
            body = state_to_markdown(state).encode("utf-8")
            self._send(
                200,
                body,
                "text/markdown; charset=utf-8",
                {"Cache-Control": "no-store"},
                send_body,
            )
            return

        if path == "/api/health":
            state = load_state(self.server.state_dir, stale_after=self.server.stale_after)
            payload = {
                "ok": True,
                "degraded": state["summary"]["errors"] > 0,
                "agents": state["summary"]["agents_total"],
                "errors": state["summary"]["errors"],
            }
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send(
                200,
                body,
                "application/json; charset=utf-8",
                {"Cache-Control": "no-store"},
                send_body,
            )
            return

        if path.startswith("/media/"):
            name = path[len("/media/") :]
            if not name or "/" in name or "\\" in name or name in (".", ".."):
                self._send(404, b"not found\n", "text/plain; charset=utf-8", send_body=send_body)
                return
            target = media_path(self.server.state_dir, name)
            if target is None:
                self._send(404, b"not found\n", "text/plain; charset=utf-8", send_body=send_body)
                return
            mime = MIME.get(target.suffix.lower(), "application/octet-stream")
            self._send_file(target, mime, send_body)
            return

        self._send(404, b"not found\n", "text/plain; charset=utf-8", send_body=send_body)


def create_server(
    state_dir: Path,
    host: str = "127.0.0.1",
    port: int = 8777,
    stale_after: float = 120.0,
    quiet: bool = True,
    allow_non_loopback: bool = False,
) -> WallServer:
    stale_after = validate_stale_after(stale_after)
    if not is_loopback_host(host) and not allow_non_loopback:
        raise ValueError("refusing non-loopback host %r without allow_non_loopback" % host)
    if isinstance(port, bool) or not isinstance(port, int) or port < 0 or port > 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    return WallServer((host, port), WallHandler, state_dir, stale_after, quiet, allow_non_loopback)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Serve a local read-only agent live wall.")
    parser.add_argument("--state-dir", default="wall-state", help="directory containing agents/ and media/")
    parser.add_argument("--host", default="127.0.0.1", help="bind host (loopback by default)")
    parser.add_argument("--port", type=int, default=8777, help="bind port (0 picks a free port)")
    parser.add_argument("--stale-after", type=float, default=120.0, help="seconds before an active agent is stale")
    parser.add_argument(
        "--allow-non-loopback",
        action="store_true",
        help="explicitly allow binding to a non-loopback address (not recommended)",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress per-request logs")
    args = parser.parse_args(argv)

    try:
        validate_stale_after(args.stale_after)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.port < 0 or args.port > 65535:
        print("error: --port must be between 0 and 65535", file=sys.stderr)
        return 2
    if not is_loopback_host(args.host) and not args.allow_non_loopback:
        print(
            "error: refusing non-loopback host %r without --allow-non-loopback; "
            "the wall is a local supervision surface" % args.host,
            file=sys.stderr,
        )
        return 2
    if not is_loopback_host(args.host):
        print(
            "warning: binding to non-loopback host %r; anyone who can reach this port "
            "can read agent names, activity text and snapshots" % args.host,
            file=sys.stderr,
        )

    try:
        server = create_server(
            Path(args.state_dir),
            host=args.host,
            port=args.port,
            stale_after=args.stale_after,
            quiet=args.quiet,
            allow_non_loopback=args.allow_non_loopback,
        )
    except OSError as exc:
        print("error: cannot bind %s:%s (%s)" % (args.host, args.port, exc), file=sys.stderr)
        return 2

    host, port = server.server_address[:2]
    print("Agent Live Wall: http://%s:%s/  (state: %s)" % (host, port, Path(args.state_dir).resolve()), flush=True)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
