#!/usr/bin/env python3
"""Rebuild data/catalog.json + data/manifest.json from a Nutlope/hallmark checkout.

Usage: python scripts/build_catalog.py --repo <path-to-hallmark-checkout>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.dont_write_bytecode = True
COMMIT = "04977e15f3dfd6ee4b74c887dac3eb52665d6c92"
REPO_URL = "https://github.com/Nutlope/hallmark"
SNAPSHOT_DATE = "2026-12-16"
STARS = 70752
SKILL_FILES = 187
SKILL_BYTES = 7079805
PINNED_UPSTREAM_LF_SHA256 = {
    "SKILL.md": "25a1ff92d925b2389e8409f42fb8ad7e033fceca8b5d1f07ed4ca4c28da53dc3",
    "references/gates.md": "63ad234a1acab5e081dfe8ecf2331518a43cbf42760dc5c6ababfb24d7b3e50c",
    "references/anatomy.md": "70f570279d42ac0bef4af809c80b522e550c6dacaaa0a93349a0fff0d5b93500",
    "references/themes/index.json": "df8299332a805b9c8504c10574258a98057fb9e63e87e85a7e8bbb76333fb403",
    "scripts/photos.json": "1ee6836583e8048400876351c0605bc3f08515fecfe68aca3712b9e75498bc65",
    "scripts/sloplint.mjs": "23fb94903ae0e3b709019380443163bdc50390a246911e3423b83695e4bc8037",
    "scripts/theme.mjs": "7c5cd6ea080e47b663967f2cce5c806e38acbc33eb77b6dce7585a9f2ea1a1a6",
}


def clean(text):
    return (text or "").strip().replace("**", "")


def md_section(text, heading):
    match = re.search(r"^## " + re.escape(heading) + r"\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1).strip() if match else ""


def build(repo: Path):
    skill = repo / "skills" / "hallmark"
    gtext = (skill / "references" / "gates.md").read_text(encoding="utf-8")
    section = None
    gates = []
    for line in gtext.splitlines():
        if line.startswith("### "):
            section = line[4:].strip()
        if line.startswith("| ") and not line.startswith("| ---"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) >= 5 and cells[0] not in ("Gate", "Axis"):
                gates.append({"id": clean(cells[0]), "section": section, "tier": clean(cells[1]),
                              "class": clean(cells[2]), "tell": clean(cells[3]), "fix": clean(cells[4])})

    finish_part = gtext.split("### Finish (F-checks, never block)", 1)[1].split("### Judged clauses", 1)[0].strip()
    finish = []
    for match in re.finditer(r"F(\d+)\s+(.*?)(?=\s·\sF\d+\s|$)", finish_part, re.S):
        finish.append({"id": "F" + match.group(1), "text": re.sub(r"\s+", " ", match.group(2)).strip()})

    ax_part = gtext.split("## 3. Pre-emit critique", 1)[1].split("## 4. The gates", 1)[0]
    axes = []
    for line in ax_part.splitlines():
        if line.startswith("| ") and not line.startswith("| ---") and not line.startswith("| Axis"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) >= 3:
                name = re.sub(r"\*", "", cells[0]).strip()
                match = re.match(r"([A-Z])([A-Za-z]+)$", name)
                if match:
                    axes.append({"id": match.group(1), "name": name, "score3": clean(cells[1]), "score5": clean(cells[2])})

    theme_dir = skill / "references" / "themes"
    index = json.loads((theme_dir / "index.json").read_text(encoding="utf-8"))["themes"]
    themes = []
    for item in index:
        md = (theme_dir / (item["slug"] + ".md")).read_text(encoding="utf-8")
        tokens_part = md_section(md, "Tokens")
        match = re.search(r"\x60\x60\x60css\s*\n(.*?)\x60\x60\x60", tokens_part, re.S)
        tokens_css = match.group(1).strip() if match else ""
        themes.append({
            "name": item["name"], "slug": item["slug"], "genre": item["genre"], "posture": item["posture"],
            "paper": item["paper"], "display": item["display"], "accent": item["accent"],
            "keywords": item["keywords"], "material": item["material"],
            "photo": item.get("photo", ""), "pictured": item.get("pictured", ""),
            "tokens_css": tokens_css, "do_nots": md_section(md, "Do-nots"),
            "build_hint": md_section(md, "Build hint"),
        })

    anat = (skill / "references" / "anatomy.md").read_text(encoding="utf-8")
    overview = anat.split("## ", 1)[0].replace("# Anatomy", "").strip()
    jobs = []
    for chunk in anat.split("\n## ")[1:]:
        head, *rest = chunk.splitlines()
        if head.startswith("How pages end"):
            continue
        slug = re.sub(r"\s+", "-", head.split("(")[0].strip())
        body = "\n".join(rest).strip()

        def bullet(label):
            match = re.search(r"- \*\*" + label + r":\*\*\s*(.*)", body)
            return clean(match.group(1)) if match else ""

        jobs.append({"slug": slug, "title": head, "action": bullet("Action"),
                     "sections": bullet("Sections"), "ends": bullet("Ends"), "text": clean(body)})

    genres = [{"slug": f.stem, "text": f.read_text(encoding="utf-8").strip()}
              for f in sorted((skill / "references" / "genres").glob("*.md"))]

    macros = []
    for f in sorted((skill / "references" / "macrostructures").glob("*.md")):
        txt = f.read_text(encoding="utf-8").strip()
        lines = [line.strip() for line in txt.splitlines() if line.strip()]
        title = lines[0].lstrip("# ").strip() if lines else f.stem
        body = " ".join(line for line in lines[1:] if not line.startswith("#") and not line.startswith("- "))
        macros.append({"slug": f.stem, "title": title, "summary": clean(body[:260]), "text": txt})

    photos = json.loads((skill / "scripts" / "photos.json").read_text(encoding="utf-8"))
    licenses = Counter(photo.get("license", "") for photo in photos["photos"])
    return {
        "schema": 1,
        "source": {
            "repository": REPO_URL, "skill_path": "skills/hallmark", "upstream_version": "2.0.0",
            "commit": COMMIT, "snapshot_date": SNAPSHOT_DATE, "license": "MIT",
            "stars_at_snapshot": STARS, "video_stars_claim": "60K",
            "skill_files": SKILL_FILES, "skill_bytes": SKILL_BYTES,
        },
        "gates": gates,
        "finish_checks": finish,
        "critique_axes": axes,
        "themes": themes,
        "jobs": jobs,
        "anatomy_overview": clean(overview),
        "genres": genres,
        "macrostructures": macros,
        "photos": {
            "total": photos.get("count"), "actual": len(photos.get("photos", [])),
            "source": photos.get("source", ""), "built": photos.get("built", ""),
            "licenses": dict(sorted(licenses.items())),
            "requires_attribution": ["CC BY", "CC BY-SA"],
        },
    }


def lf_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


class CatalogBuildError(ValueError):
    """Raised when the upstream checkout cannot prove the pinned snapshot."""


def resolve_checkout_commit(repo: Path) -> str:
    git_marker = repo / ".git"
    if git_marker.is_file():
        marker_text = git_marker.read_text(encoding="utf-8").strip()
        if not marker_text.startswith("gitdir:"):
            raise CatalogBuildError("invalid .git file in %s" % repo)
        git_dir = Path(marker_text.split(":", 1)[1].strip())
        if not git_dir.is_absolute():
            git_dir = (repo / git_dir).resolve()
    elif git_marker.is_dir():
        git_dir = git_marker
    else:
        raise CatalogBuildError("not a git checkout (no .git): %s" % repo)
    head_file = git_dir / "HEAD"
    if not head_file.is_file():
        raise CatalogBuildError("cannot read .git/HEAD in %s" % repo)
    head = head_file.read_text(encoding="utf-8").strip()
    if re.fullmatch(r"[0-9a-f]{40}", head):
        return head
    if not head.startswith("ref:"):
        raise CatalogBuildError("unsupported HEAD contents in %s" % repo)
    ref = head.split(":", 1)[1].strip()
    search_dirs = [git_dir]
    commondir_file = git_dir / "commondir"
    if commondir_file.is_file():
        common_text = commondir_file.read_text(encoding="utf-8").strip()
        if common_text:
            common_dir = Path(common_text)
            if not common_dir.is_absolute():
                common_dir = (git_dir / common_dir).resolve()
            search_dirs.append(common_dir)
    commit = ""
    for directory in search_dirs:
        ref_file = directory / ref
        if ref_file.is_file():
            commit = ref_file.read_text(encoding="utf-8").strip()
            break
    if not commit:
        for directory in search_dirs:
            packed = directory / "packed-refs"
            if not packed.is_file():
                continue
            for line in packed.read_text(encoding="utf-8").splitlines():
                if not line or line.startswith(("#", "^")):
                    continue
                parts = line.split()
                if len(parts) == 2 and parts[1] == ref:
                    commit = parts[0]
                    break
            if commit:
                break
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise CatalogBuildError("cannot resolve git ref %s in %s" % (ref, repo))
    return commit


def validate_checkout(repo: Path):
    commit = resolve_checkout_commit(repo)
    if commit != COMMIT:
        raise CatalogBuildError("checkout HEAD is %s, expected pinned commit %s" % (commit, COMMIT))
    git = shutil.which("git")
    if git:
        try:
            proc = subprocess.run(
                [git, "-C", str(repo), "status", "--porcelain", "--untracked-files=no"],
                capture_output=True, text=True, encoding="utf-8", timeout=60,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise CatalogBuildError("cannot verify checkout cleanliness with git: %s" % exc) from exc
        if proc.returncode != 0:
            raise CatalogBuildError("git status failed for %s: %s" % (repo, proc.stderr.strip()))
        if proc.stdout.strip():
            raise CatalogBuildError("checkout has uncommitted tracked changes; rebuild from a clean checkout")
    skill = repo / "skills" / "hallmark"
    required = [
        "SKILL.md",
        "references/gates.md",
        "references/anatomy.md",
        "references/themes/index.json",
        "scripts/photos.json",
        "scripts/sloplint.mjs",
        "scripts/theme.mjs",
    ]
    missing = [rel for rel in required if not (skill / rel).is_file()]
    if missing:
        raise CatalogBuildError("missing upstream files: %s" % ", ".join(missing))
    if git:
        try:
            ls_files = subprocess.run(
                [git, "-C", str(repo), "ls-files", "-z", "--", "skills/hallmark"],
                capture_output=True, timeout=60,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise CatalogBuildError("cannot list tracked upstream files with git: %s" % exc) from exc
        if ls_files.returncode != 0:
            raise CatalogBuildError("git ls-files failed for %s: %s" % (repo, ls_files.stderr.decode("utf-8", "replace").strip()))
        tracked = [item for item in ls_files.stdout.decode("utf-8", "replace").split("\0") if item]
        total_bytes = 0
        missing_tracked = []
        for rel in tracked:
            file_path = repo / rel
            if not file_path.is_file():
                missing_tracked.append(rel)
            else:
                total_bytes += file_path.stat().st_size
        if missing_tracked:
            raise CatalogBuildError("tracked upstream files missing from checkout: %s" % ", ".join(missing_tracked[:5]))
        if len(tracked) != SKILL_FILES or total_bytes != SKILL_BYTES:
            raise CatalogBuildError("upstream skill tree is %d files / %d bytes, expected %d / %d" % (
                len(tracked), total_bytes, SKILL_FILES, SKILL_BYTES))
    mismatched = []
    for rel, digest in PINNED_UPSTREAM_LF_SHA256.items():
        file_path = skill / rel
        if not file_path.is_file() or lf_sha(file_path) != digest:
            mismatched.append(rel)
    if mismatched:
        raise CatalogBuildError("pinned upstream file hash mismatch for %s (commit %s)" % (", ".join(mismatched), COMMIT))


def _write_atomic(out: Path, contents: dict):
    if out.exists() and not out.is_dir():
        raise CatalogBuildError("output path is not a directory: %s" % out)
    try:
        out.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CatalogBuildError("cannot create output directory %s: %s" % (out, exc)) from exc
    targets = [(out / name, text.encode("utf-8")) for name, text in contents.items()]
    staged = []
    backups = {}
    replaced = []
    try:
        for index, (target, data) in enumerate(targets):
            fd, tmp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=str(target.parent))
            os.close(fd)
            tmp = Path(tmp_name)
            staged.append((tmp, target))
            with open(tmp, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
        for target, _ in targets:
            if target.exists():
                backups[target] = target.read_bytes()
        for tmp, target in staged:
            os.replace(tmp, target)
            replaced.append(target)
    except OSError as exc:
        rollback_errors = []
        for target in reversed(replaced):
            restore = None
            try:
                if target in backups:
                    fd, restore_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".restore", dir=str(target.parent))
                    os.close(fd)
                    restore = Path(restore_name)
                    with open(restore, "wb") as handle:
                        handle.write(backups[target])
                    os.replace(restore, target)
                elif target.exists():
                    target.unlink()
            except OSError as rollback_exc:
                rollback_errors.append("%s (%s)" % (target, rollback_exc))
                if restore is not None:
                    try:
                        if restore.exists():
                            restore.unlink()
                    except OSError:
                        pass
        for tmp, _ in staged:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
        message = "failed to write catalog outputs: %s" % exc
        if rollback_errors:
            message += "; rollback incomplete, manual recovery needed for: " + "; ".join(rollback_errors)
        raise CatalogBuildError(message) from exc


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Rebuild the anti-slop-design-gates catalog from an upstream checkout.")
    parser.add_argument("--repo", required=True, help="path to a clean Nutlope/hallmark checkout at commit %s" % COMMIT)
    parser.add_argument("--out-dir", default=str(ROOT / "data"), help="directory to write catalog.json and manifest.json")
    args = parser.parse_args(argv)
    try:
        repo = Path(args.repo)
        if not repo.is_dir():
            raise CatalogBuildError("repo path is not a directory: %s" % repo)
        validate_checkout(repo)
        skill = repo / "skills" / "hallmark"
        try:
            catalog = build(repo)
        except (OSError, ValueError, KeyError, IndexError) as exc:
            raise CatalogBuildError("cannot parse upstream checkout: %s" % exc) from exc
        catalog_text = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
        catalog_bytes = catalog_text.encode("utf-8")
        upstream_files = {
            "skills/hallmark/SKILL.md": skill / "SKILL.md",
            "skills/hallmark/references/gates.md": skill / "references" / "gates.md",
            "skills/hallmark/references/anatomy.md": skill / "references" / "anatomy.md",
            "skills/hallmark/references/themes/index.json": skill / "references" / "themes" / "index.json",
            "skills/hallmark/scripts/photos.json": skill / "scripts" / "photos.json",
            "skills/hallmark/scripts/sloplint.mjs": skill / "scripts" / "sloplint.mjs",
            "skills/hallmark/scripts/theme.mjs": skill / "scripts" / "theme.mjs",
        }
        gates = catalog["gates"]
        manifest = {
            "schema": 1, "snapshot_date": SNAPSHOT_DATE, "upstream_commit": COMMIT,
            "catalog_sha256": hashlib.sha256(catalog_bytes).hexdigest(),
            "catalog_bytes": len(catalog_bytes),
            "upstream_hash_mode": "lf-normalized (CRLF -> LF)",
            "counts": {
                "gates": len(gates), "floor": sum(g["tier"] == "Floor" for g in gates),
                "reflex": sum(g["tier"] == "Reflex" for g in gates),
                "ledger": sum(g["tier"] == "Ledger" for g in gates),
                "finish_checks": len(catalog["finish_checks"]), "critique_axes": len(catalog["critique_axes"]),
                "themes": len(catalog["themes"]), "jobs": len(catalog["jobs"]),
                "genres": len(catalog["genres"]), "macrostructures": len(catalog["macrostructures"]),
                "photos": catalog["photos"]["total"],
            },
            "upstream_file_sha256": {name: lf_sha(path) for name, path in upstream_files.items()},
        }
        manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
        _write_atomic(Path(args.out_dir), {"catalog.json": catalog_text, "manifest.json": manifest_text})
    except CatalogBuildError as exc:
        print("CATALOG BUILD ERROR: %s" % exc, file=sys.stderr)
        return 2
    print("CATALOG BUILT: bytes=%d sha256=%s counts=%s" % (
        manifest["catalog_bytes"], manifest["catalog_sha256"], json.dumps(manifest["counts"], ensure_ascii=False)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
