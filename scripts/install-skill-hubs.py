#!/usr/bin/env python3
"""Install the 22 hub SKILL.md files, archive old store dirs, or roll back.

Dry-run by default. --apply installs hubs and writes vault-root.txt beside each
hub. Archiving runs only with --archive-mode + --confirm-archive and records a
transaction manifest in the archive for deterministic rollback.
"""
from __future__ import annotations
import argparse, json, shutil, subprocess, sys
from pathlib import Path

def load_hubs(vault: Path):
    catalog = json.loads((vault / "docs" / "skill-consolidation" / "hub-catalog.json").read_text(encoding="utf-8"))
    return [h["id"] for h in catalog["hubs"]]

def rollback(store: Path, archive: Path, scope_file: str | None = None) -> int:
    manifest_path = archive / "cutover-manifest.json"
    if not manifest_path.exists():
        print(f"ERROR rollback manifest missing: {manifest_path}", file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    archived_items = manifest.get("archived", [])
    missing = [item["name"] for item in archived_items if not (archive / item["name"]).exists() and not (store / item["name"]).exists()]
    collisions = [item["name"] for item in archived_items if (archive / item["name"]).exists() and (store / item["name"]).exists()]
    if missing or collisions:
        print(f"ERROR rollback preflight failure (no changes made): missing={missing} collisions={collisions}", file=sys.stderr)
        return 2
    items = [item for item in archived_items if (archive / item["name"]).exists()]
    restored = []
    try:
        for item in items:
            src = archive / item["name"]
            dst = store / item["name"]
            shutil.move(str(src), str(dst))
            restored.append(item["name"])
    except Exception as exc:
        for name in reversed(restored):
            if (store / name).exists() and not (archive / name).exists():
                shutil.move(str(store / name), str(archive / name))
        print(f"ERROR rollback failed and was compensated: {exc}", file=sys.stderr)
        return 1
    removed_hubs = 0
    for hub in manifest.get("hubs_installed", []):
        dst = store / hub
        if dst.exists():
            shutil.rmtree(dst)
            removed_hubs += 1
    scope_restored = None
    scope_info = manifest.get("scope")
    if scope_info:
        sp = Path(scope_info["path"])
        previous = scope_info.get("previous")
        if previous is None:
            if sp.exists():
                sp.unlink()
        else:
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(previous, encoding="utf-8")
        scope_restored = str(sp)
    elif scope_file:
        sp = Path(scope_file).expanduser()
        if sp.exists():
            try:
                sc = json.loads(sp.read_text(encoding="utf-8"))
            except Exception:
                sc = {}
            sc["mode"] = "skills"
            sp.write_text(json.dumps(sc, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
            scope_restored = str(sp)
    print(json.dumps({"restored": len(restored), "removed_hubs": removed_hubs,
                      "scope_restored": scope_restored, "archive": str(archive)}, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--store", default=str(Path.home() / ".agents" / "skills"))
    ap.add_argument("--archive", default=None)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--rollback", action="store_true")
    ap.add_argument("--archive-mode", choices=["none","vault","all"], default="none")
    ap.add_argument("--confirm-archive", action="store_true")
    ap.add_argument("--set-hub-mode", action="store_true")
    ap.add_argument("--scope-file", default=None)
    ap.add_argument("--build-script", default=None)
    args = ap.parse_args()
    vault = Path(args.vault).resolve()
    store = Path(args.store).expanduser()
    archive = Path(args.archive).expanduser() if args.archive else store.parent / "skills-archive-2026-12-18"
    if args.rollback:
        return rollback(store, archive, args.scope_file)
    hubs = load_hubs(vault)
    hub_src = vault / "docs" / "skill-consolidation" / "hubs"
    vault_names = set()
    for rel in ["scripts/install-manifest.txt", "scripts/install-holdback.txt", ".kilo/removed-skills.txt"]:
        p = vault / rel
        if p.exists():
            for line in p.read_text(encoding="utf-8-sig").splitlines():
                if line.strip() and not line.lstrip().startswith("#"):
                    vault_names.add(line.split("|")[0].strip())
    present = sorted(p.name for p in store.iterdir() if p.is_dir() and not p.name.startswith(".")) if store.exists() else []
    if args.archive_mode == "vault":
        to_archive = [n for n in present if n in vault_names and n not in hubs]
    elif args.archive_mode == "all":
        to_archive = [n for n in present if n not in hubs]
    else:
        to_archive = []
    remaining_non_hub = len([n for n in present if n not in hubs and n not in to_archive])
    plan = {"store": str(store), "archive": str(archive), "hubs_to_install": len(hubs),
            "archive_mode": args.archive_mode, "archive_candidates": len(to_archive),
            "remaining_non_hub_after_archive": remaining_non_hub,
            "strict_22_after": remaining_non_hub == 0,
            "archive_candidates_sample": to_archive[:20]}
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if not args.apply:
        print("dry-run: add --apply to install hubs")
        return 0
    if args.archive_mode != "none":
        if not args.confirm_archive:
            print("REFUSED: --archive-mode requires --confirm-archive", file=sys.stderr)
            return 2
        if archive.exists() and any(archive.iterdir()):
            print(f"REFUSED: archive target is not empty: {archive}", file=sys.stderr)
            return 2
        archive.mkdir(parents=True, exist_ok=True)
        manifest = {"store": str(store), "vault": str(vault), "archive": str(archive),
                    "archived": [{"name": n, "original": str(store / n), "archived": str(archive / n)} for n in to_archive],
                    "hubs_installed": hubs}
        (archive / "cutover-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        moved = []
        try:
            for name in to_archive:
                shutil.move(str(store / name), str(archive / name))
                moved.append(name)
        except Exception as exc:
            for name in reversed(moved):
                if (archive / name).exists() and not (store / name).exists():
                    shutil.move(str(archive / name), str(store / name))
            print(f"ERROR archive failed and was rolled back: {exc}", file=sys.stderr)
            return 1
        print(f"archived={len(moved)} -> {archive}")
    store.mkdir(parents=True, exist_ok=True)
    for hub in hubs:
        dst = store / hub
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(hub_src / hub / "SKILL.md", dst / "SKILL.md")
        (dst / "vault-root.txt").write_text(str(vault) + "\n", encoding="utf-8")
    print(f"installed={len(hubs)} hubs into {store}")
    if args.set_hub_mode:
        scope_path = Path(args.scope_file).expanduser() if args.scope_file else vault / "scripts" / "install-scope.json"
        scope = {}
        if scope_path.exists():
            try:
                scope = json.loads(scope_path.read_text(encoding="utf-8"))
            except Exception:
                scope = {}
        original_scope = scope_path.read_text(encoding="utf-8") if scope_path.exists() else None
        scope["mode"] = "hubs"
        scope_path.parent.mkdir(parents=True, exist_ok=True)
        scope_path.write_text(json.dumps(scope, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
        print(f"scope_mode=hubs -> {scope_path}")
        if args.scope_file is None or args.build_script is not None:
            build_script = Path(args.build_script).expanduser() if args.build_script else vault / "scripts" / "build-manifest.ps1"
            if not build_script.exists():
                if original_scope is not None:
                    scope_path.write_text(original_scope, encoding="utf-8")
                else:
                    scope_path.unlink(missing_ok=True)
                print(f"ERROR build script missing; scope restored: {build_script}", file=sys.stderr)
                return 1
            proc = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(build_script), "-Mode", "hubs"], capture_output=True, text=True)
            if proc.returncode != 0:
                if original_scope is not None:
                    scope_path.write_text(original_scope, encoding="utf-8")
                else:
                    scope_path.unlink(missing_ok=True)
                print(f"ERROR build-manifest failed (rc={proc.returncode}); scope restored", file=sys.stderr)
                print(proc.stdout + proc.stderr, file=sys.stderr)
                return proc.returncode or 1
        manifest_path = archive / "cutover-manifest.json"
        if manifest_path.exists():
            mdata = json.loads(manifest_path.read_text(encoding="utf-8"))
            mdata["scope"] = {"path": str(scope_path), "previous": original_scope}
            manifest_path.write_text(json.dumps(mdata, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    return 0

if __name__ == "__main__":
    sys.exit(main())
