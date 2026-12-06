#!/usr/bin/env python3
"""Verify local Home Repo routes without fetching, changing repos, or printing URLs."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess


ROUTE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
HOST = r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*"
REPO_PATH = r"[a-zA-Z0-9._-]+(?:/[a-zA-Z0-9._-]+)+"
ORIGIN = re.compile(rf"(?:https://({HOST})/|ssh://git@({HOST})/|git@({HOST}):)({REPO_PATH})")
GIT_ENV = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
GIT_ENV.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")


def unpack_unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def local_path(value):
    if not isinstance(value, str) or any(char in value for char in ("\\", ":", "\0")):
        raise ValueError("path must be a relative slash-separated string")
    parts = value.split("/")
    if any(not part or part in {".", ".."} or part.endswith((".", " ")) for part in parts):
        raise ValueError("invalid local path")
    return Path(*parts)


def origin_key(value):
    match = ORIGIN.fullmatch(value) if isinstance(value, str) else None
    if match:
        https, ssh, scp, path = match.groups()
        parts = path.removesuffix(".git").split("/")
        if all(part not in {"", ".", ".."} for part in parts):
            return ((https or ssh or scp).lower(), "/".join(parts))
    raise ValueError("origin must identify a credential-free HTTPS or Git SSH repository")


def read_routes(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unpack_unique)
    if not isinstance(data, dict) or not data:
        raise ValueError("expected an object of named routes")
    routes = {}
    declared_paths = set()
    declared_origins = set()
    for name, row in data.items():
        if not ROUTE_ID.fullmatch(name) or not isinstance(row, dict):
            raise ValueError("expected lower kebab-case route IDs and route objects")
        if set(row) != {"purpose", "path", "origin", "guide"}:
            raise ValueError(f"{name}: expected purpose, path, origin and guide")
        if not isinstance(row["purpose"], str) or not row["purpose"].strip():
            raise ValueError(f"{name}: purpose is required")
        path = local_path(row["path"])
        guide = local_path(row["guide"])
        origin = origin_key(row["origin"])
        comparable = path.as_posix().casefold()
        if comparable in declared_paths or origin in declared_origins:
            raise ValueError(f"{name}: duplicate checkout path or origin")
        declared_paths.add(comparable)
        declared_origins.add(origin)
        routes[name] = (path, origin, guide)
    return routes


def git(path, *args):
    process = subprocess.run(
        ["git", "-C", str(path), *args], env=GIT_ENV, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", timeout=12,
    )
    return process.stdout.rstrip("\r\n") if process.returncode == 0 else None


def matches_origin(checkout, expected):
    for args in (("config", "--local", "--no-includes", "--get-all", "remote.origin.url"),
                 ("remote", "get-url", "--all", "origin")):
        output = git(checkout, *args)
        try:
            if not output or origin_key(output) != expected:
                return False
        except ValueError:
            return False
    return True


def inspect(checkout, root, home, origin, guide):
    if checkout == root or not checkout.is_relative_to(root):
        return "outside-root"
    if checkout.is_relative_to(home) or home.is_relative_to(checkout):
        return "overlaps-home"
    if not checkout.exists():
        return "missing-checkout"
    if not checkout.is_dir():
        return "not-directory"
    top = git(checkout, "rev-parse", "--show-toplevel")
    if not top or Path(top).resolve() != checkout:
        return "wrong-git-root"
    if not matches_origin(checkout, origin):
        return "wrong-origin"
    instruction = (checkout / guide).resolve()
    if not instruction.is_relative_to(checkout):
        return "guide-outside-checkout"
    return "ready" if instruction.is_file() else "missing-guide"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", required=True, type=Path)
    cli.add_argument("--home", required=True, type=Path)
    cli.add_argument("--routes", required=True, type=Path)
    cli.add_argument("names", nargs="*")
    args = cli.parse_args()
    try:
        root = args.root.resolve(strict=True)
        home = args.home.resolve(strict=True)
        route_file = args.routes.resolve(strict=True)
        if not root.is_dir() or not home.is_dir() or not route_file.is_relative_to(home):
            raise ValueError("expected checkout root and Home directories and a route file inside Home")
        routes = read_routes(route_file)
        selected = args.names or list(routes)
        if len(set(selected)) != len(selected) or any(name not in routes for name in selected):
            raise ValueError("select distinct route IDs present in the selected file")
        checkouts = {name: (root / routes[name][0]).resolve() for name in selected}
        if len(set(checkouts.values())) != len(checkouts):
            raise ValueError("selected routes resolve to the same checkout")
        rows = [
            {"repo": name, "status": inspect(checkouts[name], root, home, *routes[name][1:])}
            for name in selected
        ]
    except ValueError as error:
        print(json.dumps({"error": str(error)}))
        return 2
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        print(json.dumps({"error": "could not read route input or query local Git"}))
        return 2
    print(json.dumps({"routes": rows}, ensure_ascii=False))
    return int(any(row["status"] != "ready" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())

