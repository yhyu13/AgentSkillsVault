#!/usr/bin/env python3
"""Download the pinned UI UX Pro Max upstream snapshot into a local cache.

Downloads the GitHub tarball for the pinned commit (no git binary needed),
extracts it safely, verifies skill.json version and the normalized data table
counts, and prints the upstream repo path for further inspection.

Cache: ~/.cache/uiux-design-contract/ui-ux-pro-max-skill-<commit12>
       (override with --dest or UIUX_UPSTREAM_CACHE)
Exit codes: 0 ok, 2 network/cache/verification error.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import urllib.error
from pathlib import Path

REPO = "nextlevelbuilder/ui-ux-pro-max-skill"
COMMIT = "4c3e245ba35b05be63768977a7e185acb95d77d4"
VERSION = "2.15.0"
TARBALL_URL = "https://codeload.github.com/%s/tar.gz/%s" % (REPO, COMMIT)
USER_AGENT = "cindy-skill-fetch/1.0"
MIN_CSV = 33


def _reconfigure():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def default_dest():
    env = os.environ.get("UIUX_UPSTREAM_CACHE")
    if env:
        return Path(env)
    return Path.home() / ".cache" / "uiux-design-contract" / ("ui-ux-pro-max-skill-" + COMMIT[:12])


def count_csv(root):
    total = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in ("__pycache__", ".git")]
        for name in filenames:
            if name.lower().endswith(".csv"):
                total += 1
    return total


def data_dir(root):
    return root / ".claude" / "skills" / "ui-ux-pro-max" / "data"


def inspect(root):
    info = {"version": None, "data_csv": 0, "skills": []}
    skill_json = root / "skill.json"
    if skill_json.is_file():
        try:
            info["version"] = json.loads(skill_json.read_text(encoding="utf-8")).get("version")
        except Exception:
            info["version"] = None
    skills_root = root / ".claude" / "skills"
    if skills_root.is_dir():
        info["skills"] = sorted(p.name for p in skills_root.iterdir() if p.is_dir())
    info["data_csv"] = count_csv(data_dir(root)) if data_dir(root).is_dir() else 0
    return info


def cache_valid(dest):
    marker = dest / ".uiux-fetch.json"
    if not marker.is_file():
        return False
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except Exception:
        return False
    if data.get("commit") != COMMIT or data.get("repo") != REPO:
        return False
    info = inspect(dest)
    if info["version"] != VERSION:
        return False
    if not (dest / ".claude" / "skills" / "ui-ux-pro-max" / "SKILL.md").is_file():
        return False
    return info["data_csv"] >= MIN_CSV


def _download_tarball(url, target, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    size = 0
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(target, "wb") as out:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _extract_tar_safe(tar_path, dest):
    count = 0
    with tarfile.open(tar_path, "r:gz") as archive:
        for member in archive.getmembers():
            raw_name = member.name.replace("\\", "/")
            parts = [part for part in raw_name.split("/") if part not in ("", ".")]
            if not parts:
                continue
            if any(part == ".." for part in parts) or raw_name.startswith("/") or ":" in parts[0]:
                raise RuntimeError("unsafe tar member path: %s" % raw_name)
            rel = parts[1:] if len(parts) > 1 else parts
            if not rel:
                continue
            target = dest.joinpath(*rel)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                count += 1
                if count > 20000:
                    raise RuntimeError("tar archive contains too many files")
                target.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                with open(target, "wb") as handle:
                    shutil.copyfileobj(source, handle)
    return count


def _emit(payload, as_json, path_only):
    if path_only:
        print(payload["repo_dir"])
        return
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    print("repo_dir: %s" % payload["repo_dir"])
    print("commit: %s  version: %s  csv: %s  cached: %s" % (
        payload["commit"], payload["version"], payload["data_csv"], payload["cached"]))


def main(argv=None):
    _reconfigure()
    parser = argparse.ArgumentParser(description="Fetch the pinned UI UX Pro Max upstream repo into a local cache.")
    parser.add_argument("--dest", default=None, help="cache directory (default: ~/.cache/uiux-design-contract/ui-ux-pro-max-skill-<commit12>)")
    parser.add_argument("--force", action="store_true", help="re-download even if a valid cache exists")
    parser.add_argument("--offline", action="store_true", help="use only the existing cache; never touch the network")
    parser.add_argument("--timeout", type=int, default=180, help="download timeout in seconds (default 180)")
    parser.add_argument("--json", action="store_true", help="print JSON result")
    parser.add_argument("--path", action="store_true", help="print the repo directory only")
    args = parser.parse_args(argv)
    dest = Path(args.dest) if args.dest else default_dest()

    if args.offline:
        if cache_valid(dest):
            info = inspect(dest)
            _emit({"repo_dir": str(dest), "cached": True, "commit": COMMIT, "version": info["version"],
                   "data_csv": info["data_csv"], "skills": info["skills"]}, args.json, args.path)
            return 0
        print("FETCH ERROR: --offline but no valid cache at %s; run without --offline once while online" % dest, file=sys.stderr)
        return 2

    if not args.force and cache_valid(dest):
        info = inspect(dest)
        _emit({"repo_dir": str(dest), "cached": True, "commit": COMMIT, "version": info["version"],
               "data_csv": info["data_csv"], "skills": info["skills"]}, args.json, args.path)
        return 0

    temp_root = None
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        temp_root = Path(tempfile.mkdtemp(prefix=".uiux-fetch-", dir=str(dest.parent)))
        tar_path = temp_root / "uiux.tar.gz"
        extract_dir = temp_root / "extract"
        extract_dir.mkdir()
        sha256, size = _download_tarball(TARBALL_URL, tar_path, args.timeout)
        files = _extract_tar_safe(tar_path, extract_dir)
        info = inspect(extract_dir)
        if info["version"] != VERSION:
            raise RuntimeError("unexpected skill.json version: %r (expected %s)" % (info["version"], VERSION))
        if not (extract_dir / ".claude" / "skills" / "ui-ux-pro-max" / "SKILL.md").is_file():
            raise RuntimeError("upstream snapshot lacks .claude/skills/ui-ux-pro-max/SKILL.md")
        if info["data_csv"] < MIN_CSV:
            raise RuntimeError("unexpected CSV count in ui-ux-pro-max/data: %d (expected >= %d)" % (info["data_csv"], MIN_CSV))
        marker = {"schema": 1, "repo": REPO, "commit": COMMIT, "version": info["version"],
                  "data_csv": info["data_csv"], "skills": info["skills"],
                  "tarball_sha256": sha256, "tarball_bytes": size, "extracted_files": files,
                  "source_url": TARBALL_URL}
        (extract_dir / ".uiux-fetch.json").write_text(json.dumps(marker, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        backup = None
        if dest.exists():
            backup = dest.parent / (dest.name + ".old-" + os.urandom(4).hex())
            os.replace(str(dest), str(backup))
        try:
            os.replace(str(extract_dir), str(dest))
        except BaseException:
            if backup is not None and backup.exists() and not dest.exists():
                os.replace(str(backup), str(dest))
                backup = None
            raise
        if backup is not None:
            shutil.rmtree(str(backup), ignore_errors=True)
        payload = {"repo_dir": str(dest), "cached": False, "commit": COMMIT, "version": info["version"],
                   "data_csv": info["data_csv"], "skills": info["skills"],
                   "tarball_sha256": sha256, "tarball_bytes": size}
        _emit(payload, args.json, args.path)
        return 0
    except (urllib.error.URLError, OSError, RuntimeError, ValueError, tarfile.TarError) as exc:
        print("FETCH ERROR: %s" % exc, file=sys.stderr)
        return 2
    finally:
        if temp_root is not None and temp_root.exists():
            shutil.rmtree(temp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
