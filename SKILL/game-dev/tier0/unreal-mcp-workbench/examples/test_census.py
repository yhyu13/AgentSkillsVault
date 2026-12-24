import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


module_spec = importlib.util.spec_from_file_location(
    "census", Path(__file__).resolve().parents[1] / "scripts" / "census.py")
census = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(census)


def tool(name, schema=None):
    return {"name": name, "inputSchema": schema or {"type": "object"}}


class CensusTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.meta = {"engine": "5.8.0", "build": "fixture-cl", "environment": "editor",
                     "profile": "same-test-profile", "protocol": "2025-03-26",
                     "captured_at": "2026-12-04T10:00:00+08:00", "instance_ref": "sample-editor",
                     "provenance": "fixture", "mode": "flat"}

    def save(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def manifest(self, *pages, **overrides):
        return self.save("manifest.json", {**self.meta, **overrides, "pages": list(pages)})

    def test_two_pages_and_qualified_cut(self):
        self.save("one.json", {"jsonrpc": "2.0", "result": {
            "tools": [tool("Demo.Scene.Read")], "nextCursor": "cursor"}})
        self.save("two.json", {"tools": [tool("local_status")]})
        report = census.capture(self.manifest({"file": "one.json", "cursor": None},
                                              {"file": "two.json", "cursor": "cursor"}))
        self.assertEqual((report["transport_total"], report["qualified_total"], len(report["pages"])),
                         (2, 1, 2))
        first, second = report["pages"]
        self.assertEqual(first["file"], "one.json")
        self.assertEqual(first["next_cursor_sha256"], second["request_cursor_sha256"])
        self.assertIsNone(second["next_cursor_sha256"])

    def test_truncation_is_not_total(self):
        self.save("one.json", {"tools": [tool("Demo.Read")], "nextCursor": "more"})
        with self.assertRaisesRegex(ValueError, "incomplete pagination"):
            census.capture(self.manifest({"file": "one.json", "cursor": None}))

    def test_duplicate_names_are_rejected(self):
        self.save("one.json", {"tools": [tool("Demo.Read"), tool("Demo.Read")]})
        with self.assertRaisesRegex(ValueError, "duplicate tool"):
            census.capture(self.manifest({"file": "one.json", "cursor": None}))

    def test_search_wrappers_cannot_pose_as_flat(self):
        self.save("one.json", {"tools": [tool("list_toolsets"), tool("describe_toolset"), tool("call_tool")]})
        with self.assertRaisesRegex(ValueError, "declared mode"):
            census.capture(self.manifest({"file": "one.json", "cursor": None}))
        report = census.capture(self.manifest({"file": "one.json", "cursor": None}, mode="search"))
        self.assertEqual(report["wrapper_total"], 3)
        self.assertIsNone(report["qualified_total"])
        self.assertTrue(report["observed_search_signature"])

    def test_mode_remains_explicit_for_filtered_or_unfamiliar_surface(self):
        self.save("one.json", {"tools": [tool("Demo.Read")]})
        report = census.capture(self.manifest({"file": "one.json", "cursor": None}, mode="search"))
        self.assertFalse(report["observed_search_signature"])
        self.assertIsNone(report["qualified_total"])

    def test_diff_compares_schema_even_when_count_does_not_change(self):
        self.save("one.json", {"tools": [tool("Demo.Read"), tool("Demo.Old")]})
        before = self.save("before.json", census.capture(self.manifest({"file": "one.json", "cursor": None})))
        self.save("one.json", {"tools": [tool("Demo.Read", {"type": "object", "required": ["id"]}),
                                        tool("Demo.New")]})
        after_report = census.capture(self.manifest({"file": "one.json", "cursor": None}, engine="5.9.0"))
        after = self.save("after.json", after_report)
        delta = census.compare(before, after, receipt_only=True)
        self.assertEqual(delta["transport_delta"], 0)
        self.assertEqual(delta["evidence_check"], "receipt-only-not-verified-against-source")
        self.assertEqual(delta["added"], ["Demo.New"])
        self.assertEqual(delta["removed"], ["Demo.Old"])
        self.assertEqual(delta["schema_changed"], [{"name": "Demo.Read", "changed": ["input"]}])
        after_report["profile"] = "different"
        self.save("after.json", after_report)
        with self.assertRaisesRegex(ValueError, "unlike profile"):
            census.compare(before, after)

    def test_page_may_not_escape(self):
        with self.assertRaisesRegex(ValueError, "escapes"):
            census.capture(self.manifest({"file": "../outside.json", "cursor": None}))

    def test_live_label_needs_sanitized_session_receipt(self):
        self.save("one.json", {"tools": [tool("Demo.Read")]})
        page = {"file": "one.json", "cursor": None}
        with self.assertRaisesRegex(ValueError, "needs sanitized initialize"):
            census.capture(self.manifest(page, provenance="live"))
        self.save("init.json", {"result": {"protocolVersion": "wrong",
                  "serverInfo": {"name": "unreal-mcp"}}, "jsonrpc": "2.0", "id": 1})
        with self.assertRaisesRegex(ValueError, "recorded negotiated protocol"):
            census.capture(self.manifest(page, provenance="live", initialize_file="init.json"))
        self.save("init.json", {"protocolVersion": "2025-03-26", "serverInfo": {"name": "unreal-mcp"}})
        report = census.capture(self.manifest(page, provenance="live", initialize_file="init.json"))
        self.assertEqual(report["initialize_evidence"]["file"], "init.json")
        self.assertTrue(census.valid_hash(report["initialize_evidence"]["sha256"]))
        self.assertEqual(report["instance_ref"], "sample-editor")

    def test_bad_saved_census_cannot_be_used_for_comparison(self):
        self.save("one.json", {"tools": [tool("Demo.Read")]})
        report = census.capture(self.manifest({"file": "one.json", "cursor": None}))
        valid = self.save("valid.json", report)
        report["tools"][0]["input_sha256"] = "not-a-hash"
        bad = self.save("invalid.json", report)
        with self.assertRaisesRegex(ValueError, "invalid census tool"):
            census.compare(valid, bad)
        report["tools"][0]["input_sha256"] = "a" * 64
        report["tools"][0]["name"] = "call_tool"
        self.save("invalid.json", report)
        with self.assertRaisesRegex(ValueError, "invalid census tool"):
            census.compare(valid, bad)
        report["tools"][0]["name"] = "Demo.Read"
        report["pages"][0]["next_cursor_sha256"] = "a" * 64
        self.save("invalid.json", report)
        with self.assertRaisesRegex(ValueError, "terminal page"):
            census.compare(valid, bad)

    def test_cli_leaves_existing_output_alone(self):
        from subprocess import run
        from sys import executable

        self.save("one.json", {"tools": [tool("Demo.Read")]})
        manifest = self.manifest({"file": "one.json", "cursor": None})
        out = self.save("output.json", {"sentinel": True})
        result = run([executable, census.__file__, "capture", manifest, out], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(census.read_object(out.read_bytes()), {"sentinel": True})

    def test_verified_compare_rejects_a_well_formed_forged_hash(self):
        self.save("one.json", {"tools": [tool("Demo.Read")]})
        manifest = self.manifest({"file": "one.json", "cursor": None})
        report = census.capture(manifest)
        valid = self.save("valid.json", report)
        self.assertEqual(census.compare(valid, valid, manifest, manifest)["evidence_check"],
                         "recomputed-from-capture-files")
        with self.assertRaisesRegex(ValueError, "needs both capture manifests"):
            census.compare(valid, valid)
        report["tools"][0]["input_sha256"] = "e" * 64
        report["pages"][0]["sha256"] = "f" * 64
        bad = self.save("bad.json", report)
        with self.assertRaisesRegex(ValueError, "does not match"):
            census.compare(valid, bad, manifest, manifest)
        self.assertEqual(census.compare(valid, bad, receipt_only=True)["evidence_check"],
                         "receipt-only-not-verified-against-source")

    def test_verified_compare_detects_changed_capture_file(self):
        self.save("one.json", {"tools": [tool("Demo.Read")]})
        manifest = self.manifest({"file": "one.json", "cursor": None})
        valid = self.save("valid.json", census.capture(manifest))
        self.save("one.json", {"tools": [tool("Demo.Other")]})
        with self.assertRaisesRegex(ValueError, "does not match"):
            census.compare(valid, valid, manifest, manifest)

    def test_59_rejects_58_initialization_or_wrong_identity(self):
        self.save("one.json", {"tools": [tool("Demo.Read")]})
        fixture = {"protocolVersion": self.meta["protocol"], "serverInfo": {"name": "unreal-mcp"}}
        self.save("init.json", fixture)
        manifest = self.manifest({"file": "one.json", "cursor": None}, provenance="live",
                                 engine="5.9.0", build="60738873", initialize_file="init.json",
                                 instance_fields={"id": "exampleId", "engine": "exampleEngine",
                                                  "build": "exampleCL"})
        with self.assertRaisesRegex(ValueError, "missing documented Epic instance"):
            census.capture(manifest)
        instance = {"exampleId": "sample-editor", "exampleEngine": "5.8.0", "exampleCL": 60738873}
        fixture["_meta"] = {census.EPIC_INSTANCE_KEY: instance}
        self.save("init.json", fixture)
        with self.assertRaisesRegex(ValueError, "disagrees"):
            census.capture(manifest)
        instance["exampleEngine"] = "5.9.0-60738873+++UE5+Release-5.9"
        instance["exampleCL"] = 60738872
        self.save("init.json", fixture)
        with self.assertRaisesRegex(ValueError, "disagrees"):
            census.capture(manifest)
        instance["exampleCL"] = 60738873
        self.save("init.json", fixture)
        report = census.capture(manifest)
        self.assertEqual(report["initialize_evidence"]["epic_instance"],
                         {"id": "sample-editor", "engine": "5.9.0", "build": "60738873"})


if __name__ == "__main__":
    unittest.main()
