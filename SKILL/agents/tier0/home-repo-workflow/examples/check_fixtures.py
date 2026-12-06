#!/usr/bin/env python3
"""Exercise the caller-facing checker with disposable fake repositories."""

import json
import os
from pathlib import Path
import subprocess
import sys
import shutil
from tempfile import TemporaryDirectory


SKILL = Path(__file__).resolve().parents[1]
ENV = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
ENV.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)


def git(path, *args):
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True, env=ENV)


with TemporaryDirectory(prefix="home-repo-route-fixtures-") as temporary:
    root = Path(temporary)
    home = root / "home"
    home.mkdir()
    data = json.loads((SKILL / "examples/routes.json").read_text(encoding="utf-8"))
    registry = home / "routes.json"
    for row in data.values():
        checkout = root / row["path"]
        checkout.mkdir(parents=True)
        git(checkout, "init", "--quiet")
        git(checkout, "remote", "add", "origin", row["origin"])
        (checkout / row["guide"]).write_text("# Example rules\n", encoding="utf-8")

    def run(label, code, states=(), names=()):
        registry.write_text(json.dumps(data), encoding="utf-8")
        response = subprocess.run([
            sys.executable, str(SKILL / "scripts/check_routes.py"), "--root", str(root),
            "--home", str(home), "--routes", str(registry), *names,
        ], capture_output=True, text=True, check=False, env=ENV)
        result = json.loads(response.stdout)
        actual = [row["status"] for row in result.get("routes", [])]
        assert (response.returncode, actual) == (code, list(states)), (label, response, result)
        print(f"PASS {label}: exit={code} {', '.join(states)}")

    run("two annotated checkout roots", 0, ("ready", "ready"))
    run("one selected route", 0, ("ready",), ("payments",))
    original = root / data["storefront"]["path"]
    git(original, "add", "AGENTS.md")
    git(original, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--quiet", "-m", "Fixture guide")
    worktree_relative = "commerce/worktree \u6837\u4f8b"
    git(original, "worktree", "add", "--quiet", "--detach",
        str(root / worktree_relative), "HEAD")
    main_relative = data["storefront"]["path"]
    data["storefront"]["path"] = worktree_relative
    run("linked worktree with spaces and Unicode", 0, ("ready", "ready"))
    data["storefront"]["path"] = main_relative
    run("unknown route", 2, names=("wrong",))
    path = root / data["payments"]["path"]
    git(path, "remote", "set-url", "origin", "https://example.invalid/demo/payments.git")
    run("HTTPS and default Git SSH agree", 0, ("ready", "ready"))
    git(path, "config", "url.https://example.invalid/wrong/.insteadOf", "https://example.invalid/demo/")
    run("Git rewrites origin", 1, ("ready", "wrong-origin"))
    git(path, "config", "--unset", "url.https://example.invalid/wrong/.insteadOf")
    git(path, "remote", "set-url", "origin", "https://example.invalid/wrong/payments.git")
    run("same name, wrong remote", 1, ("ready", "wrong-origin"))
    git(path, "remote", "set-url", "origin", data["payments"]["origin"])
    (path / data["payments"]["guide"]).unlink()
    run("missing local guide", 1, ("ready", "missing-guide"))
    original_path = data["payments"]["path"]
    (path / "docs").mkdir()
    data["payments"]["path"] = f"{original_path}/docs"
    run("folder inherits repo but is not its root", 1, ("ready", "wrong-git-root"))
    data["payments"]["path"] = "commerce/unknown"
    run("missing checkout", 1, ("ready", "missing-checkout"))
    data["payments"]["path"] = "home"
    run("route points into Home", 1, ("ready", "overlaps-home"))
    data["payments"]["path"] = "../outside"
    run("path escape", 2)
    data["payments"]["path"] = original_path

    def reject_registry(payload):
        registry.write_text(payload, encoding="utf-8")
        response = subprocess.run([
            sys.executable, str(SKILL / "scripts/check_routes.py"), "--root", str(root),
            "--home", str(home), "--routes", str(registry),
        ], capture_output=True, text=True, check=False, env=ENV)
        assert response.returncode == 2 and json.loads(response.stdout)["error"] == "duplicate JSON key"
        print("PASS duplicate JSON route key: exit=2")

    reject_registry('{"payments": {}, "payments": {}}')
    elsewhere = root.parent / (root.name + "-other")
    elsewhere.mkdir()
    boundary_link = root / "outside-link"
    outside_guide = original / "external-guide.md"

    def link_directory(link, target):
        if os.name == "nt":
            # Directory junction creation allows ordinary Windows sessions to exercise containment.
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
                           check=True, capture_output=True)
        else:
            link.symlink_to(target, target_is_directory=True)

    try:
        link_directory(boundary_link, elsewhere)
        data["payments"]["path"] = "outside-link"
        run("checkout link leaves the approved root", 1, ("ready", "outside-root"))
        link_directory(outside_guide, elsewhere)
        (elsewhere / "AGENTS.md").write_text("External fixture\n", encoding="utf-8")
        data["storefront"]["guide"] = "external-guide.md/AGENTS.md"
        run("guide link leaves checkout", 1, ("guide-outside-checkout", "outside-root"))
    finally:
        for link in (outside_guide, boundary_link):
            if link.exists():
                link.rmdir() if os.name == "nt" else link.unlink()
        shutil.rmtree(elsewhere)

