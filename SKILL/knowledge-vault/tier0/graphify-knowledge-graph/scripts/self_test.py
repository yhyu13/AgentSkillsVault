import json
import os
import subprocess
from unittest import mock
from pathlib import Path
import tempfile

from graphify_gate import scope_audit, verify_outputs
import build_graph
from build_graph import main as build_main, tree_hash


def write_graph(root, nodes=None, edges=None, schema=1):
    root.mkdir(parents=True, exist_ok=True)
    (root / "graph.html").write_text("<!doctype html><html><body>graph</body></html>", encoding="utf-8")
    (root / "GRAPH_REPORT.md").write_text("# Graph report", encoding="utf-8")
    (root / "main.py").write_text("def main(): pass", encoding="utf-8")
    (root / "lib.py").write_text("def lib(): pass", encoding="utf-8")
    if nodes is None:
        nodes = [{"id": "a", "source_file": "main.py", "source_location": "L1"}, {"id": "b", "source_file": "lib.py", "source_location": "L1"}]
    if edges is None:
        edges = [{"source": "a", "target": "b", "confidence": "EXTRACTED", "source_file": "main.py", "source_location": "L1"}]
    (root / "graph.json").write_text(json.dumps({"graph": {"schema_version": schema}, "nodes": nodes, "links": edges}), encoding="utf-8")


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    passed = []
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        good = root / "good"
        write_graph(good)
        problems, stats = verify_outputs(good, source_root=good)
        expect(not problems and stats["nodes"] == 2 and stats["edges"] == 1, "valid graph rejected: " + str(problems))
        passed.append("valid graph")

        duplicate = root / "duplicate"
        write_graph(duplicate, nodes=[{"id": "a", "source": "x"}, {"id": "a", "source": "y"}])
        problems, _ = verify_outputs(duplicate)
        expect(any("duplicate node id" in item for item in problems), "duplicate id accepted")
        passed.append("duplicate id rejected")

        mixed = root / "mixed_duplicate"
        write_graph(mixed, nodes=[{"id": 1, "source_file": "main.py", "source_location": "L1"}, {"id": "1", "source_file": "lib.py", "source_location": "L1"}], edges=[{"source": "1", "target": 1, "confidence": "EXTRACTED", "source_file": "main.py", "source_location": "L1"}])
        problems, _ = verify_outputs(mixed, source_root=mixed)
        expect(any("duplicate node id" in item for item in problems), "mixed id duplicate accepted")
        passed.append("mixed id duplicate rejected")

        endpoint = root / "endpoint"
        write_graph(endpoint, edges=[{"source": "a", "target": "missing", "confidence": "EXTRACTED", "source_file": "main.py", "source_location": "L1"}])
        problems, _ = verify_outputs(endpoint)
        expect(any("unknown endpoint" in item for item in problems), "unknown endpoint accepted")
        passed.append("unknown endpoint rejected")

        confidence = root / "confidence"
        write_graph(confidence, edges=[{"source": "a", "target": "b"}])
        problems, _ = verify_outputs(confidence)
        expect(any("no confidence tag" in item for item in problems), "missing confidence accepted")
        passed.append("missing confidence rejected")

        schema = root / "schema"
        write_graph(schema, schema="")
        problems, _ = verify_outputs(schema)
        expect(any("schema_version" in item for item in problems), "missing schema accepted")
        passed.append("missing schema rejected")

        schema_type = root / "schema_type"
        write_graph(schema_type, schema=["x"])
        problems, _ = verify_outputs(schema_type)
        expect(any("positive integer" in item for item in problems), "invalid schema type accepted")
        passed.append("invalid schema type rejected")

        missing = root / "missing"
        write_graph(missing)
        (missing / "graph.html").unlink()
        problems, _ = verify_outputs(missing)
        expect(any("graph.html" in item for item in problems), "missing html accepted")
        passed.append("missing output rejected")

        missing_report = root / "missing_report"
        write_graph(missing_report)
        (missing_report / "GRAPH_REPORT.md").unlink()
        problems, _ = verify_outputs(missing_report)
        expect(any("GRAPH_REPORT.md" in item for item in problems), "missing report accepted")
        passed.append("missing report rejected")

        fake_source = root / "fake_source"
        write_graph(fake_source, nodes=[{"id": "a", "source_file": "missing.py", "source_location": "L1"}, {"id": "b", "source_file": "lib.py", "source_location": "L1"}])
        problems, _ = verify_outputs(fake_source, source_root=fake_source)
        expect(any("source file does not exist" in item for item in problems), "fake source accepted")
        passed.append("fake source rejected")

        fake_edge = root / "fake_edge"
        write_graph(fake_edge, edges=[{"source": "a", "target": "b", "confidence": "EXTRACTED", "source_file": "missing.py", "source_location": "L1"}])
        problems, _ = verify_outputs(fake_edge, source_root=fake_edge)
        expect(any("edge 0" in item and "source file does not exist" in item for item in problems), "fake edge source accepted")
        passed.append("fake edge source rejected")

        edge_no_location = root / "edge_no_location"
        write_graph(edge_no_location, edges=[{"source": "a", "target": "b", "confidence": "EXTRACTED", "source_file": "main.py"}])
        problems, _ = verify_outputs(edge_no_location, source_root=edge_no_location)
        expect(any("edge 0" in item and "source_location is required" in item for item in problems), "edge without location accepted")
        passed.append("EXTRACTED edge location required")

        malformed_node = root / "malformed_node"
        write_graph(malformed_node, nodes=[{"id": []}, {"id": {}}])
        problems, _ = verify_outputs(malformed_node)
        expect(any("no usable id" in item for item in problems), "malformed node id accepted")
        passed.append("malformed node id rejected")

        malformed_edge = root / "malformed_edge"
        write_graph(malformed_edge, edges=[{"source": [], "target": {}, "confidence": "EXTRACTED", "source_file": "main.py", "source_location": "L1"}])
        problems, _ = verify_outputs(malformed_edge)
        expect(any("unknown endpoint" in item for item in problems), "malformed endpoint accepted")
        passed.append("malformed endpoint rejected")

        out_of_range = root / "out_of_range"
        write_graph(out_of_range, nodes=[{"id": "a", "source_file": "main.py", "source_location": "L999"}, {"id": "b", "source_file": "lib.py", "source_location": "L1"}])
        problems, _ = verify_outputs(out_of_range, source_root=out_of_range)
        expect(any("outside file" in item for item in problems), "out-of-range source accepted")
        passed.append("out-of-range source rejected")

        wrong_callable = root / "wrong_callable"
        write_graph(wrong_callable, nodes=[{"id": "a", "label": "wrong()", "source_file": "main.py", "source_location": "L1", "_callable": True, "_origin": "ast"}], edges=[{"source": "a", "target": "a", "confidence": "EXTRACTED"}])
        problems, _ = verify_outputs(wrong_callable, source_root=wrong_callable)
        expect(any("not near source_location" in item for item in problems), "wrong callable source accepted")
        passed.append("wrong callable source rejected")

        ambiguous = root / "ambiguous"
        write_graph(ambiguous, edges=[{"source": "a", "target": "b", "confidence": "AMBIGUOUS"}])
        problems, stats = verify_outputs(ambiguous, source_root=ambiguous)
        expect(not problems and stats.get("review_required"), "ambiguous edge not flagged")
        passed.append("ambiguous edge review flagged")

        expect(build_main(["--root", str(root), "--graphify", "missing-cli"]) == 2, "implicit full build accepted")
        passed.append("implicit full build rejected")
        expect(build_main(["--root", str(root), "--graphify", "missing-cli", "--allow-semantic"]) == 2, "semantic without backend accepted")
        passed.append("semantic without backend rejected")

        secret_build = root / "secret_build"
        secret_build.mkdir()
        (secret_build / ".env").write_text("not-read-by-test", encoding="utf-8")
        called = [False]
        original_hash = build_graph.tree_hash
        build_graph.tree_hash = lambda _: called.__setitem__(0, True)
        code = build_main(["--root", str(secret_build), "--graphify", "missing-cli", "--code-only"])
        build_graph.tree_hash = original_hash
        expect(code == 1 and not called[0], "hash ran before scope audit")
        passed.append("hash deferred until after scope")

        hash_scope = root / "hash_scope"
        hash_scope.mkdir()
        (hash_scope / "main.py").write_text("print('one')", encoding="utf-8")
        (hash_scope / ".env").write_text("secret-one", encoding="utf-8")
        (hash_scope / ".git").mkdir()
        (hash_scope / ".git" / "config").write_text("git-one", encoding="utf-8")
        (hash_scope / ".graphifyignore").write_text(chr(10).join([".env", ".git/", ""]), encoding="utf-8")
        audited = []
        problems, _ = scope_audit(hash_scope, files_out=audited)
        first = tree_hash(hash_scope, audited)
        (hash_scope / ".env").write_text("secret-two", encoding="utf-8")
        (hash_scope / ".git" / "config").write_text("git-two", encoding="utf-8")
        second = tree_hash(hash_scope, audited)
        (hash_scope / "main.py").write_text("print('two')", encoding="utf-8")
        third = tree_hash(hash_scope, audited)
        expect(not problems and first == second and second != third, "tree hash reads excluded files")
        passed.append("tree hash only audited files")

        framing = root / "hash_framing"
        framing.mkdir()
        (framing / "a").write_text("xb", encoding="utf-8")
        (framing / "b").write_text("y", encoding="utf-8")
        first_hash = tree_hash(framing, ["a", "b"])
        (framing / "a").write_text("x", encoding="utf-8")
        (framing / "b").write_text("by", encoding="utf-8")
        second_hash = tree_hash(framing, ["a", "b"])
        expect(first_hash != second_hash, "tree hash boundary collision")
        passed.append("tree hash framed by length")

        snapshot = root / "snapshot"
        build_graph.freeze_snapshot(hash_scope, audited, snapshot)
        expect((snapshot / "main.py").is_file() and not (snapshot / ".env").exists() and not (snapshot / ".git").exists(), "snapshot copied excluded files")
        passed.append("snapshot contains only audited files")

        publish_root = root / "publish_scope"
        publish_root.mkdir()
        publish_out = publish_root / "graphify-out"
        publish_out.mkdir()
        for name in ("graph.html", "GRAPH_REPORT.md", "graph.json", "AUDIT_RECEIPT.json"):
            (publish_out / name).write_text("OLD", encoding="utf-8")
        (publish_out / "memory").mkdir()
        (publish_out / "memory" / "keep.json").write_text("PERSIST", encoding="utf-8")
        publish_source = root / "publish_source"
        publish_source.mkdir()
        for name in ("graph.html", "GRAPH_REPORT.md", "graph.json"):
            (publish_source / name).write_text("NEW", encoding="utf-8")
        real_replace = build_graph.os.replace
        def fail_staging(src, dst):
            if Path(src).name.startswith(".graphify-publish-") and Path(dst) == publish_out:
                raise OSError("injected publish failure")
            return real_replace(src, dst)
        try:
            with mock.patch.object(build_graph.os, "replace", side_effect=fail_staging):
                try:
                    build_graph.publish_atomic(publish_source, publish_out, publish_root, {"ok": True})
                except OSError:
                    pass
        finally:
            build_graph.os.replace = real_replace
        expect(all((publish_out / name).read_text(encoding="utf-8") == "OLD" for name in ("graph.html", "GRAPH_REPORT.md", "graph.json", "AUDIT_RECEIPT.json")) and (publish_out / "memory" / "keep.json").is_file(), "publish failure left mixed output or lost extras")
        passed.append("publish failure rolls back whole directory")

        build_graph.publish_atomic(publish_source, publish_out, publish_root, {"ok": True})
        expect((publish_out / "graph.html").read_text(encoding="utf-8") == "NEW" and (publish_out / "memory" / "keep.json").read_text(encoding="utf-8") == "PERSIST", "successful publish lost extras")
        passed.append("successful publish preserves extras")

        restore_root = root / "restore_scope"
        restore_root.mkdir()
        restore_out = restore_root / "graphify-out"
        restore_out.mkdir()
        (restore_out / "graph.json").write_text("OLD", encoding="utf-8")
        restore_source = root / "restore_source"
        restore_source.mkdir()
        for name in ("graph.html", "GRAPH_REPORT.md", "graph.json"):
            (restore_source / name).write_text("NEW", encoding="utf-8")
        real_replace = build_graph.os.replace
        def fail_swap_and_restore(src, dst):
            src_path, dst_path = Path(src), Path(dst)
            if src_path.name.startswith(".graphify-publish-") and dst_path == restore_out:
                raise OSError("swap failed")
            if src_path.name.startswith(".graphify-backup-") and dst_path == restore_out:
                raise OSError("restore failed")
            return real_replace(src, dst)
        try:
            with mock.patch.object(build_graph.os, "replace", side_effect=fail_swap_and_restore):
                try:
                    build_graph.publish_atomic(restore_source, restore_out, restore_root, {"ok": True})
                except OSError:
                    pass
        finally:
            build_graph.os.replace = real_replace
        expect(bool(list(root.glob(".graphify-backup-*"))), "failed restore deleted only backup")
        passed.append("failed restore keeps backup")

        failure_scope = root / "failure_scope"
        failure_scope.mkdir()
        (failure_scope / "main.py").write_text("print(1)", encoding="utf-8")
        (failure_scope / "graphify-build-failure.json").write_text("{}", encoding="utf-8")
        failure_files = []
        problems, stats = scope_audit(failure_scope, files_out=failure_files)
        expect(not problems and "graphify-build-failure.json" not in failure_files, "failure status entered scope")
        passed.append("failure status excluded from scope")

        scope = root / "scope"
        (scope / "src").mkdir(parents=True)
        (scope / "src" / "main.py").write_text("print('ok')", encoding="utf-8")
        (scope / ".env").write_text("not-read-by-test", encoding="utf-8")
        (scope / "graphify-out").mkdir()
        (scope / "graphify-out" / "old.json").write_text("{}", encoding="utf-8")
        (scope / ".graphifyignore").write_text(chr(10).join([".env", "graphify-out/", ""]), encoding="utf-8")
        problems, stats = scope_audit(scope)
        expect(not problems and stats["files"] == 2, "safe scope rejected: " + str(problems) + " " + str(stats))
        passed.append("ignored secret and output excluded")

        (scope / ".graphifyignore").write_text("graphify-out/" + chr(10), encoding="utf-8")
        problems, _ = scope_audit(scope)
        expect(any("secret-like" in item for item in problems), "unignored secret accepted")
        passed.append("unignored secret rejected")

        (scope / ".env.staging").write_text("not-read-by-test", encoding="utf-8")
        (scope / ".graphifyignore").write_text(chr(10).join([".env", "graphify-out/", ""]), encoding="utf-8")
        problems, _ = scope_audit(scope)
        expect(any(".env.staging" in item for item in problems), "env variant accepted")
        passed.append("env variant rejected")

        secrets = root / "secret_variants"
        secrets.mkdir()
        for name in (".env.staging", "id_ecdsa", ".npmrc", ".netrc", "terraform.tfstate", "prod.tfvars", "vpn.ovpn"):
            (secrets / name).write_text("not-read-by-test", encoding="utf-8")
        problems, _ = scope_audit(secrets)
        expect(sum("secret-like" in item for item in problems) == 7, "secret variants accepted: " + str(problems))
        passed.append("secret variants rejected")

        secrets2 = root / "secret_variants_2"
        secrets2.mkdir()
        for name in (".envrc", "auth.json", "backup.gpg", "certificate.asc", "application_default_credentials.json", ".git-credentials", "id_dsa"):
            (secrets2 / name).write_text("not-read-by-test", encoding="utf-8")
        problems, _ = scope_audit(secrets2)
        expect(sum("secret-like" in item for item in problems) == 7, "additional secret variants accepted: " + str(problems))
        passed.append("additional secret variants rejected")

        (scope / ".graphifyignore").write_text(chr(10).join([".env", "graphify-out/", ""]), encoding="utf-8")
        problems, _ = scope_audit(scope, max_files=1)
        expect(any("file budget" in item for item in problems), "file budget not enforced")
        passed.append("file budget rejected")

        custom = root / "custom_scope"
        custom.mkdir()
        (custom / "main.py").write_text("print('ok')", encoding="utf-8")
        (custom / "custom-out").mkdir()
        (custom / "custom-out" / "old.json").write_text("{}", encoding="utf-8")
        (custom / ".graphifyignore").write_text("/custom-out/", encoding="utf-8")
        problems, stats = scope_audit(custom, output_value="custom-out")
        expect(not problems and stats["files"] == 2, "custom output not excluded: " + str(problems) + " " + str(stats))
        passed.append("leading slash ignore and custom output")

        problems, _ = scope_audit(Path.home())
        expect(any("broad root" in item for item in problems), "home directory accepted")
        passed.append("broad root rejected")

        expected = 35
        junction_skipped = None
        junction_ready = False
        if os.name != "nt":
            junction_skipped = "junction checks require Windows"
        else:
            junction_root = root / "junction_scope"
            junction_root.mkdir()
            junction_outside = root / "junction_outside"
            junction_outside.mkdir()
            (junction_root / "main.py").write_text("print(1)", encoding="utf-8")
            (junction_outside / "secret.md").write_text("secret", encoding="utf-8")
            junction_path = junction_root / "linked"
            try:
                proc = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction_path), str(junction_outside)], capture_output=True, text=True)
            except OSError:
                proc = None
            junction_ready = proc is not None and proc.returncode == 0
            if not junction_ready:
                junction_skipped = "mklink /J unavailable"
        if junction_ready:
            expected = 37
            junction_files = []
            problems, _ = scope_audit(junction_root, files_out=junction_files)
            expect(any("symlink was not audited" in item for item in problems) and "linked/secret.md" not in junction_files, "input junction escaped scope")
            passed.append("input junction rejected")

            import graphify_gate
            original_flag = graphify_gate.HAS_PATH_JUNCTION
            graphify_gate.HAS_PATH_JUNCTION = False
            try:
                fallback_files = []
                problems, _ = scope_audit(junction_root, files_out=fallback_files)
            finally:
                graphify_gate.HAS_PATH_JUNCTION = original_flag
            expect(any("symlink was not audited" in item for item in problems) and "linked/secret.md" not in fallback_files, "junction fallback escaped scope")
            passed.append("junction fallback without is_junction")

    if len(passed) != expected:
        raise AssertionError("expected " + str(expected) + " checks, got " + str(len(passed)))
    print("ALL PASS " + str(len(passed)) + "/" + str(expected))
    if junction_skipped:
        print("SKIP junction checks: " + junction_skipped)
    for item in passed:
        print("PASS " + item)


if __name__ == "__main__":
    main()
