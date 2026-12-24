#!/usr/bin/env python3
"""Fetch pinned Hallmark visual assets into a local cache (no git needed).

Fetches the 50 theme reference JPEGs and the photos.json metadata for the
pinned commit, verifies photos.json against data/manifest.json, and can
optionally download one Wikimedia Commons photo by name for page building.

Cache: ~/.cache/anti-slop-design-gates/hallmark-<commit12>
       (override with --dest or HALLMARK_ASSETS_CACHE)
Exit codes: 0 ok, 2 network/cache/verification error.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "Nutlope/hallmark"
RAW_BASE = "https://raw.githubusercontent.com/%s/%s/" % (REPO, "04977e15f3dfd6ee4b74c887dac3eb52665d6c92")
USER_AGENT = "cindy-skill-fetch/1.0"
WIKIMEDIA_PREFIX = "https://upload.wikimedia.org/"


def _reconfigure():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def lf_sha256(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def is_jpeg(data):
    return len(data) > 1024 and data[:3] == b"\xff\xd8\xff"


def is_image(data):
    return (data[:3] == b"\xff\xd8\xff"
            or data[:8] == b"\x89PNG\r\n\x1a\n"
            or (data[:4] == b"RIFF" and data[8:12] == b"WEBP"))


def default_dest(commit):
    env = os.environ.get("HALLMARK_ASSETS_CACHE")
    if env:
        return Path(env)
    return Path.home() / ".cache" / "anti-slop-design-gates" / ("hallmark-" + commit[:12])


def _download(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_bundle():
    manifest = _load_json(ROOT / "data" / "manifest.json")
    catalog = _load_json(ROOT / "data" / "catalog.json")
    commit = manifest["upstream_commit"]
    photos_key = "skills/hallmark/scripts/photos.json"
    photos_sha = manifest["upstream_file_sha256"][photos_key]
    slugs = sorted(theme["slug"] for theme in catalog["themes"])
    return manifest, catalog, commit, photos_sha, slugs


def cache_valid(dest, commit, photos_sha, slugs):
    marker_path = dest / ".hallmark-assets.json"
    if not marker_path.is_file():
        return False
    try:
        marker = _load_json(marker_path)
    except Exception:
        return False
    if marker.get("commit") != commit or marker.get("photos_sha256") != photos_sha:
        return False
    if marker.get("themes") != slugs:
        return False
    photos = dest / "photos.json"
    if not photos.is_file() or lf_sha256(photos.read_bytes()) != photos_sha:
        return False
    for slug in slugs:
        image = dest / "themes" / (slug + ".jpg")
        if not image.is_file() or not is_jpeg(image.read_bytes()):
            return False
    return True


def fetch_photos_json(dest, commit, photos_sha, force, timeout):
    target = dest / "photos.json"
    if not force and target.is_file() and lf_sha256(target.read_bytes()) == photos_sha:
        return target
    url = RAW_BASE + "skills/hallmark/scripts/photos.json"
    data = _download(url, timeout)
    if lf_sha256(data) != photos_sha:
        raise RuntimeError("photos.json LF sha256 mismatch: expected %s got %s" % (photos_sha, lf_sha256(data)))
    _write_atomic(target, data)
    return target


def fetch_themes(dest, commit, slugs, force, timeout):
    base = RAW_BASE + "skills/hallmark/references/themes/"
    downloaded = 0
    for slug in slugs:
        target = dest / "themes" / (slug + ".jpg")
        if not force and target.is_file() and is_jpeg(target.read_bytes()):
            continue
        data = _download(base + slug + ".jpg", timeout)
        if not is_jpeg(data):
            raise RuntimeError("theme image for %s is not a JPEG (%d bytes)" % (slug, len(data)))
        _write_atomic(target, data)
        downloaded += 1
    return downloaded


def find_photo(dest, query):
    photos_path = dest / "photos.json"
    data = _load_json(photos_path)
    needle = (query or "").strip().lower()
    if not needle:
        raise RuntimeError("--photo requires a non-empty name fragment")
    for entry in data.get("photos", []):
        haystack = (entry.get("id", "") + " " + " ".join(entry.get("tags") or [])).lower()
        if needle in haystack:
            return entry
    raise RuntimeError("no photo matched: %s (see photos.json for ids/tags)" % query)


def fetch_photo(dest, entry, timeout):
    url = entry.get("file", "")
    if not url.startswith(WIKIMEDIA_PREFIX):
        raise RuntimeError("refusing non-Wikimedia photo URL: %s" % url)
    name = entry.get("id", "photo.jpg")
    stem = name.rsplit(".", 1)[0] if "." in name else name
    lower = name.lower()
    ext = ".png" if lower.endswith(".png") else ".webp" if lower.endswith(".webp") else ".jpg"
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "photo"
    if len(safe) > 80:
        digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:10]
        safe = safe[:80].rstrip("._") + "-" + digest
    safe = safe + ext
    target = dest / "photos" / safe
    if target.is_file() and target.stat().st_size > 1024:
        return target, True
    data = _download(url, timeout)
    if not is_image(data):
        raise RuntimeError("photo payload is not a JPEG/PNG/WEBP image (%d bytes)" % len(data))
    _write_atomic(target, data)
    return target, False


def _emit(payload, as_json, path_only, path_value):
    if path_only:
        print(path_value)
        return
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    print("cache: %s" % payload.get("dest"))
    print("commit: %s  themes: %s  photos: %s  cached: %s" % (
        payload.get("commit"), payload.get("themes"), payload.get("photos_count"), payload.get("cached")))
    if payload.get("photo"):
        photo = payload["photo"]
        print("photo: %s (%s, %s) -> %s" % (photo.get("id"), photo.get("author"), photo.get("license"), photo.get("path")))


def main(argv=None):
    _reconfigure()
    parser = argparse.ArgumentParser(description="Fetch pinned Hallmark theme images and photo metadata into a local cache.")
    parser.add_argument("--dest", default=None, help="cache directory (default: ~/.cache/anti-slop-design-gates/hallmark-<commit12>)")
    parser.add_argument("--force", action="store_true", help="re-download files even if cached")
    parser.add_argument("--offline", action="store_true", help="use only the existing cache; never touch the network")
    parser.add_argument("--timeout", type=int, default=60, help="per-request timeout in seconds (default 60)")
    parser.add_argument("--photo", default=None, help="download one Wikimedia photo whose id/tags contain this text")
    parser.add_argument("--json", action="store_true", help="print JSON result")
    parser.add_argument("--path", action="store_true", help="print the cache root only")
    args = parser.parse_args(argv)

    try:
        manifest, catalog, commit, photos_sha, slugs = load_bundle()
    except Exception as exc:
        print("FETCH ERROR: cannot read bundled catalog/manifest: %s" % exc, file=sys.stderr)
        return 2
    dest = Path(args.dest) if args.dest else default_dest(commit)

    if args.path and cache_valid(dest, commit, photos_sha, slugs):
        print(str(dest))
        return 0

    if args.offline:
        if cache_valid(dest, commit, photos_sha, slugs):
            payload = {"dest": str(dest), "cached": True, "commit": commit, "themes": len(slugs),
                       "themes_dir": str(dest / "themes"), "photos_json": str(dest / "photos.json"),
                       "photos_count": _load_json(dest / "photos.json").get("count")}
            _emit(payload, args.json, args.path, str(dest))
            return 0
        print("FETCH ERROR: --offline but no valid cache at %s; run without --offline once while online" % dest, file=sys.stderr)
        return 2

    try:
        if args.photo:
            fetch_photos_json(dest, commit, photos_sha, args.force, args.timeout)
            entry = find_photo(dest, args.photo)
            path, cached = fetch_photo(dest, entry, args.timeout)
            payload = {"dest": str(dest), "cached": cached, "commit": commit, "themes": len(slugs),
                       "photos_json": str(dest / "photos.json"), "photos_count": _load_json(dest / "photos.json").get("count"),
                       "photo": {"path": str(path), "id": entry.get("id"), "author": entry.get("author"),
                                 "license": entry.get("license"), "page": entry.get("page"), "file_url": entry.get("file")}}
            _emit(payload, args.json, args.path, str(path))
            return 0

        if not args.force and cache_valid(dest, commit, photos_sha, slugs):
            payload = {"dest": str(dest), "cached": True, "commit": commit, "themes": len(slugs),
                       "themes_dir": str(dest / "themes"), "photos_json": str(dest / "photos.json"),
                       "photos_count": _load_json(dest / "photos.json").get("count")}
            _emit(payload, args.json, args.path, str(dest / "themes"))
            return 0

        dest.mkdir(parents=True, exist_ok=True)
        fetch_photos_json(dest, commit, photos_sha, args.force, args.timeout)
        downloaded = fetch_themes(dest, commit, slugs, args.force, args.timeout)
        marker = {"schema": 1, "commit": commit, "repo": REPO, "photos_sha256": photos_sha,
                  "themes": slugs, "raw_base": RAW_BASE}
        _write_atomic(dest / ".hallmark-assets.json",
                      (json.dumps(marker, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        if not cache_valid(dest, commit, photos_sha, slugs):
            print("FETCH ERROR: cache verification failed after download", file=sys.stderr)
            return 2
        payload = {"dest": str(dest), "cached": False, "commit": commit, "themes": len(slugs),
                   "themes_dir": str(dest / "themes"), "photos_json": str(dest / "photos.json"),
                   "photos_count": _load_json(dest / "photos.json").get("count"), "downloaded_theme_images": downloaded}
        _emit(payload, args.json, args.path, str(dest / "themes"))
        return 0
    except (urllib.error.URLError, OSError, RuntimeError, ValueError, KeyError) as exc:
        print("FETCH ERROR: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
