#!/usr/bin/env python3
"""Install the 22 hub SKILL.md files, archive old store dirs, or roll back.

Dry-run by default. --apply installs hubs and writes vault-root.txt beside each
hub. Archiving runs only with --archive-mode + --confirm-archive and records a
transaction manifest in the archive for deterministic rollback.
"""
from __future__ import annotations
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

def is_readable_dir(p: Path) -> bool:
    try:
        _ = list(p.iterdir())
        return True
    except OSError:
        return False

def is_link_or_junction(entry: os.DirEntry) -> bool:
    try:
        return entry.is_symlink() or (hasattr(entry, "is_junction") and entry.is_junction())
    except OSError:
        return False

def remove_junction_only(path: Path) -> None:
    if os.name == "nt":
        os.rmdir(path)
    else:
        path.unlink()

def create_junction(link: Path, target: Path) -> None:
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)

def build_archive_index(archive: Path) -> int:
    rows = ["# name\tskill_md_path\tsummary"]
    count = 0
    for d in sorted(archive.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        for root_dir, _dirs, files in os.walk(d, onerror=lambda _e: None):
            if "SKILL.md" not in files:
                continue
            md = Path(root_dir) / "SKILL.md"
            try:
                txt = md.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            m = re.match(r"^---\s*\n(.*?)\n---", txt, re.S)
            fm = m.group(1) if m else ""
            nm = re.search(r'^name:\s*["\']?(.+?)["\']?\s*$', fm, re.M)
            ds = re.search(r"^description:\s*(.*?)(?=\n[A-Za-z_][A-Za-z0-9_-]*:|\Z)", fm, re.M | re.S)
            name = nm.group(1).strip() if nm else md.parent.name
            desc = re.sub(r"^[>|][-+]?\s*", "", ds.group(1).strip().strip('"').strip("'")) if ds else ""
            desc = re.sub(r"\s+", " ", desc).replace("\t", " ")[:140]
            rows.append(f"{name}\t{md}\t{desc}")
            count += 1
    (archive / "ARCHIVE-INDEX.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return count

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
    projected_info = manifest.get("projected_store")
    if projected_info:
        pstore = Path(projected_info["path"])
        if pstore.exists():
            for hub in projected_info.get("added_hub_links", []):
                hp = pstore / hub
                if hp.exists():
                    try:
                        remove_junction_only(hp)
                    except OSError:
                        pass
            for item in projected_info.get("removed_dangling_links", []):
                lp = pstore / item["name"]
                tp = Path(item["target"])
                if not lp.exists() and tp.exists():
                    try:
                        create_junction(lp, tp)
                    except Exception:
                        pass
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
    ap.add_argument("--vault-pointer", default=None, help="Stable vault path written into vault-root.txt (defaults to --vault)")
    ap.add_argument("--sync-projected-store", default=None, help="Optional host-projected junction dir (e.g. ~/.claude/skills) to prune dangling junctions and link hubs")
    args = ap.parse_args()
    vault = Path(args.vault).resolve()
    pointer_target = Path(args.vault_pointer).resolve() if args.vault_pointer else vault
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
    all_present = sorted(p.name for p in store.iterdir() if p.is_dir() and not p.name.startswith(".")) if store.exists() else []
    acl_locked_skipped = [n for n in all_present if not is_readable_dir(store / n)]
    present = [n for n in all_present if n not in set(acl_locked_skipped)]
    if args.archive_mode == "vault":
        to_archive = [n for n in present if n in vault_names and n not in hubs]
    elif args.archive_mode == "all":
        to_archive = [n for n in present if n not in hubs]
    else:
        to_archive = []
    remaining_non_hub = len([n for n in present if n not in hubs and n not in to_archive])
    plan = {"store": str(store), "archive": str(archive), "hubs_to_install": len(hubs),
            "archive_mode": args.archive_mode, "archive_candidates": len(to_archive),
            "acl_locked_skipped": acl_locked_skipped,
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
        indexed = build_archive_index(archive)
        print(f"archive_indexed={indexed} -> {archive / 'ARCHIVE-INDEX.tsv'}")
    store.mkdir(parents=True, exist_ok=True)
    for hub in hubs:
        dst = store / hub
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(hub_src / hub / "SKILL.md", dst / "SKILL.md")
        (dst / "vault-root.txt").write_text(str(pointer_target) + "\n", encoding="utf-8")
    print(f"installed={len(hubs)} hubs into {store}")
    if args.sync_projected_store:
        pstore = Path(args.sync_projected_store).expanduser()
        removed_links = []
        added_links = []
        if pstore.exists():
            store_resolved = str(store.resolve()).lower()
            for entry in list(os.scandir(pstore)):
                if not is_link_or_junction(entry):
                    continue
                try:
                    raw_t = os.readlink(entry.path).replace("\\\\?\\", "")
                except OSError:
                    continue
                if raw_t.lower().startswith(store_resolved) and not Path(raw_t).exists():
                    try:
                        remove_junction_only(Path(entry.path))
                        removed_links.append({"name": entry.name, "target": raw_t})
                    except OSError:
                        pass
            for hub in hubs:
                hp = pstore / hub
                if not hp.exists():
                    try:
                        create_junction(hp, store / hub)
                        added_links.append(hub)
                    except Exception:
                        pass
        print(f"projected_store={pstore} pruned_dangling={len(removed_links)} linked_hubs={len(added_links)}")
        manifest_path = archive / "cutover-manifest.json"
        if manifest_path.exists():
            mdata = json.loads(manifest_path.read_text(encoding="utf-8"))
            mdata["projected_store"] = {"path": str(pstore), "removed_dangling_links": removed_links, "added_hub_links": added_links}
            manifest_path.write_text(json.dumps(mdata, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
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
