#!/usr/bin/env python3
"""Publish or update one agent tile on the local live wall."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wall_core import (  # noqa: E402
    MAX_AGENT_JSON_BYTES,
    MEDIA_GRACE_SECONDS,
    atomic_write_json,
    file_lock,
    normalize_agent,
    parse_ts,
    prune_media,
    publish_media_info,
    referenced_media,
    safe_subdir,
    utc_now,
    validate_agent_id,
)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Publish one agent record into the live wall state directory.")
    p.add_argument("--state-dir", default="wall-state")
    p.add_argument("--agent-id", required=True)
    p.add_argument("--name", default=None)
    p.add_argument("--status", default=None, help="working | blocked | queued | done")
    p.add_argument("--activity", default=None)
    p.add_argument("--model", default=None)
    p.add_argument("--role", default=None)
    p.add_argument("--job", default=None)
    p.add_argument("--image", default=None, help="local image path to publish into state/media/")
    p.add_argument("--clear-image", action="store_true")
    p.add_argument("--started", type=int, default=None, help="absolute jobs_started value")
    p.add_argument("--finished", type=int, default=None, help="absolute jobs_finished value")
    p.add_argument("--add-started", type=int, default=None, help="increment jobs_started")
    p.add_argument("--add-finished", type=int, default=None, help="increment jobs_finished")
    p.add_argument("--now", default=None, help="ISO-8601 timestamp override (testing)")
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        agent_id = validate_agent_id(args.agent_id)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    if args.started is not None and args.add_started is not None:
        print("error: use either --started or --add-started, not both", file=sys.stderr)
        return 2
    if args.finished is not None and args.add_finished is not None:
        print("error: use either --finished or --add-finished, not both", file=sys.stderr)
        return 2
    if args.image and args.clear_image:
        print("error: use either --image or --clear-image, not both", file=sys.stderr)
        return 2
    for flag, value in (
        ("--add-started", args.add_started),
        ("--add-finished", args.add_finished),
    ):
        if value is not None and value < 0:
            print("error: %s must be non-negative" % flag, file=sys.stderr)
            return 2

    state_dir = Path(args.state_dir)
    try:
        agents_dir = safe_subdir(state_dir, "agents", create=True)
        locks_dir = safe_subdir(state_dir, ".locks", create=True)
    except (ValueError, OSError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    target = agents_dir / (agent_id + ".json")

    if args.now is None:
        updated_at = utc_now()
    elif args.now.strip().lower() == "now":
        updated_at = utc_now()
    elif parse_ts(args.now) is None:
        print("error: --now must be an ISO-8601 timestamp or 'now'", file=sys.stderr)
        return 2
    else:
        updated_at = args.now.strip()

    lock_path = locks_dir / (agent_id + ".agent.lock")
    try:
        with file_lock(lock_path):
            existing = {}
            if target.is_symlink():
                print("error: symlinked agent record rejected", file=sys.stderr)
                return 2
            if target.is_file():
                try:
                    with target.open("rb") as handle:
                        raw_bytes = handle.read(MAX_AGENT_JSON_BYTES + 1)
                    if len(raw_bytes) > MAX_AGENT_JSON_BYTES:
                        raise ValueError("agent JSON exceeds size limit")
                    raw = json.loads(raw_bytes.decode("utf-8-sig"))
                    if not isinstance(raw, dict):
                        raise ValueError("not an object")
                    existing, _ = normalize_agent(raw, strict=True, expected_id=agent_id)
                except Exception as exc:  # noqa: BLE001
                    print(
                        "warning: replacing unreadable existing record %s (%s)" % (target.name, exc),
                        file=sys.stderr,
                    )
                    existing = {}

            record = dict(existing)
            record["id"] = agent_id
            record["updated_at"] = updated_at

            if args.name is not None:
                record["name"] = args.name
            elif "name" not in record:
                record["name"] = agent_id

            if args.status is not None:
                record["status"] = args.status
            elif "status" not in record:
                record["status"] = "working"

            for field in ("activity", "model", "role", "job"):
                value = getattr(args, field)
                if value is not None:
                    record[field] = value
                elif field not in record:
                    record[field] = ""

            base_started = int(existing.get("jobs_started", 0)) if existing else 0
            base_finished = int(existing.get("jobs_finished", 0)) if existing else 0
            if args.started is not None:
                record["jobs_started"] = args.started
            elif args.add_started is not None:
                record["jobs_started"] = base_started + args.add_started
            else:
                record["jobs_started"] = base_started

            if args.finished is not None:
                record["jobs_finished"] = args.finished
            elif args.add_finished is not None:
                record["jobs_finished"] = base_finished + args.add_finished
            else:
                record["jobs_finished"] = base_finished

            if args.clear_image:
                record["image"] = None
            elif args.image is not None:
                record["image"] = None
            else:
                record["image"] = existing.get("image")

            media_lock_path = locks_dir / "media.lock"
            with file_lock(media_lock_path):
                new_image = False
                try:
                    # Validate every non-image field before copying any media into state/media/.
                    normalize_agent(record, strict=True, expected_id=agent_id)
                    if args.image is not None:
                        image_name, image_created = publish_media_info(state_dir, Path(args.image))
                        record["image"] = image_name
                        new_image = image_created
                    clean, warnings = normalize_agent(record, strict=True, expected_id=agent_id)
                    atomic_write_json(target, clean)
                except ValueError as exc:
                    if new_image and record.get("image"):
                        try:
                            if record["image"] not in referenced_media(state_dir):
                                media_file = state_dir / "media" / record["image"]
                                if media_file.is_file():
                                    media_file.unlink()
                        except OSError:
                            pass
                    print("error: %s" % exc, file=sys.stderr)
                    return 2
                except OSError as exc:
                    if new_image and record.get("image"):
                        try:
                            if record["image"] not in referenced_media(state_dir):
                                media_file = state_dir / "media" / record["image"]
                                if media_file.is_file():
                                    media_file.unlink()
                        except OSError:
                            pass
                    print("error: cannot write state (%s)" % exc, file=sys.stderr)
                    return 1

                pruned = prune_media(
                    state_dir,
                    keep=[clean.get("image")] if clean.get("image") else None,
                    min_age_seconds=MEDIA_GRACE_SECONDS,
                )
    except TimeoutError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("error: cannot lock state (%s)" % exc, file=sys.stderr)
        return 1

    receipt = {
        "ok": True,
        "path": str(target),
        "redactions": clean.get("redactions", 0),
        "warnings": warnings,
        "pruned_media": pruned,
        "agent": clean,
    }
    print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
