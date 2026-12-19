#!/usr/bin/env python3
"""Download the pinned Uiverse Galaxy component library into a local cache.

Downloads the GitHub tarball for the pinned commit (no git binary needed),
extracts it safely, verifies the expected 3802 HTML components and the 11
category folders, and prints the repo path for galaxy.py --repo.

Cache: ~/.cache/uiverse-galaxy-ui/galaxy-<commit12>
       (override with --dest or GALAXY_CACHE)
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

REPO = "uiverse-io/galaxy"
COMMIT = "adbd2adde0a299a3956ea288fb444ec01891ca41"
TARBALL_URL = "https://codeload.github.com/%s/tar.gz/%s" % (REPO, COMMIT)
USER_AGENT = "cindy-skill-fetch/1.0"
EXPECTED_HTML = 3802
CATEGORIES = ["Buttons", "Cards", "Checkboxes", "Forms", "Inputs", "loaders",
              "Notifications", "Patterns", "Radio-buttons", "Toggle-switches", "Tooltips"]


def _reconfigure():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def default_dest():
    env = os.environ.get("GALAXY_CACHE")
    if env:
        return Path(env)
    return Path.home() / ".cache" / "uiverse-galaxy-ui" / ("galaxy-" + COMMIT[:12])


def count_html(root):
    total = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if not name.startswith(".")]
        for name in filenames:
            if name.lower().endswith(".html"):
                total += 1
    return total


def cache_valid(dest):
    marker = dest / ".galaxy-fetch.json"
    if not marker.is_file():
        return False
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except Exception:
        return False
    if data.get("commit") != COMMIT or data.get("repo") != REPO:
        return False
    if not (dest / "LICENSE").is_file():
        return False
    for cat in CATEGORIES:
        if not (dest / cat).is_dir():
            return False
    return count_html(dest) == EXPECTED_HTML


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
                if count > 12000:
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
    print("commit: %s  html: %s  cached: %s" % (payload["commit"], payload["html_files"], payload["cached"]))


def main(argv=None):
    _reconfigure()
    parser = argparse.ArgumentParser(description="Fetch the pinned Uiverse Galaxy component library into a local cache.")
    parser.add_argument("--dest", default=None, help="cache directory (default: ~/.cache/uiverse-galaxy-ui/galaxy-<commit12>)")
    parser.add_argument("--force", action="store_true", help="re-download even if a valid cache exists")
    parser.add_argument("--offline", action="store_true", help="use only the existing cache; never touch the network")
    parser.add_argument("--timeout", type=int, default=180, help="download timeout in seconds (default 180)")
    parser.add_argument("--json", action="store_true", help="print JSON result")
    parser.add_argument("--path", action="store_true", help="print the repo directory only")
    args = parser.parse_args(argv)
    dest = Path(args.dest) if args.dest else default_dest()

    if args.offline:
        if cache_valid(dest):
            payload = {"repo_dir": str(dest), "cached": True, "commit": COMMIT, "html_files": count_html(dest)}
            _emit(payload, args.json, args.path)
            return 0
        print("FETCH ERROR: --offline but no valid cache at %s; run without --offline once while online" % dest, file=sys.stderr)
        return 2

    if not args.force and cache_valid(dest):
        payload = {"repo_dir": str(dest), "cached": True, "commit": COMMIT, "html_files": count_html(dest)}
        _emit(payload, args.json, args.path)
        return 0

    temp_root = None
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        temp_root = Path(tempfile.mkdtemp(prefix=".galaxy-fetch-", dir=str(dest.parent)))
        tar_path = temp_root / "galaxy.tar.gz"
        extract_dir = temp_root / "extract"
        extract_dir.mkdir()
        sha256, size = _download_tarball(TARBALL_URL, tar_path, args.timeout)
        files = _extract_tar_safe(tar_path, extract_dir)
        html = count_html(extract_dir)
        missing = [cat for cat in CATEGORIES if not (extract_dir / cat).is_dir()]
        if html != EXPECTED_HTML or missing:
            raise RuntimeError("unexpected galaxy snapshot: html=%d (expected %d), missing=%s" % (html, EXPECTED_HTML, missing))
        license_text = (extract_dir / "LICENSE").read_text(encoding="utf-8", errors="replace") if (extract_dir / "LICENSE").is_file() else ""
        if "MIT" not in license_text:
            raise RuntimeError("LICENSE missing or not MIT")
        marker = {"schema": 1, "repo": REPO, "commit": COMMIT, "html_files": html,
                  "categories": CATEGORIES, "tarball_sha256": sha256, "tarball_bytes": size,
                  "extracted_files": files, "source_url": TARBALL_URL}
        (extract_dir / ".galaxy-fetch.json").write_text(json.dumps(marker, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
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
        payload = {"repo_dir": str(dest), "cached": False, "commit": COMMIT, "html_files": html,
                   "categories": len(CATEGORIES), "tarball_sha256": sha256, "tarball_bytes": size}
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
