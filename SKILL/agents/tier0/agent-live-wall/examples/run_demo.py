#!/usr/bin/env python3
"""Copy the demo state to a temp directory, refresh timestamps, and serve it."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from wall_core import atomic_write_json, load_state, state_to_markdown, utc_now, validate_stale_after  # noqa: E402
from wall_server import create_server  # noqa: E402

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run a refreshed demo of agent-live-wall.")
    parser.add_argument("--port", type=int, default=8777)
    parser.add_argument("--stale-after", type=float, default=120.0)
    parser.add_argument("--no-serve", action="store_true")
    args = parser.parse_args(argv)

    try:
        validate_stale_after(args.stale_after)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.port < 0 or args.port > 65535:
        print("error: --port must be between 0 and 65535", file=sys.stderr)
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="agent-live-wall-demo-"))
    try:
        shutil.copytree(ROOT / "examples" / "demo_state", tmp / "state")
        state_dir = tmp / "state"
        (state_dir / "media").mkdir(parents=True, exist_ok=True)

        now = utc_now()
        for path in sorted((state_dir / "agents").glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8-sig"))
            record["updated_at"] = now
            if record.get("id") == "astra-ui":
                record["image"] = "demo-thumb.png"
            atomic_write_json(path, record)

        state = load_state(state_dir, stale_after=args.stale_after)
        print(state_to_markdown(state))
        print("demo state: %s" % state_dir)
        if args.no_serve:
            return 0

        try:
            server = create_server(state_dir, host="127.0.0.1", port=args.port, stale_after=args.stale_after)
        except (OSError, ValueError) as exc:
            print("error: cannot bind 127.0.0.1:%s (%s)" % (args.port, exc), file=sys.stderr)
            return 2
        host, port = server.server_address[:2]
        print("Agent Live Wall demo: http://%s:%s/" % (host, port), flush=True)
        try:
            server.serve_forever(poll_interval=0.25)
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
