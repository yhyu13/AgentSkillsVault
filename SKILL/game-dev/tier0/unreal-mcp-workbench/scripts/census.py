import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re


WRAPPERS = {"list_toolsets", "describe_toolset", "describe_toolsets", "describe_tools", "call_tool"}
SEARCH_SIGNATURES = ({"list_toolsets", "describe_toolset", "call_tool"},
                     {"list_toolsets", "describe_toolsets", "describe_tools", "call_tool"})
REQUIRED = ("engine", "build", "environment", "profile", "protocol", "captured_at",
            "instance_ref", "provenance", "mode")
KINDS = ("wrapper", "qualified", "unclassified")
FORMAT = "unreal-mcp-census/v1"
SHA256 = re.compile(r"[0-9a-f]{64}")
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")
INSTANCE_REF = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
ENGINE = re.compile(r"5\.(?:8|9)\.[0-9]+")
EPIC_INSTANCE_KEY = "com.epicgames.unrealengine/instance"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


def unique_keys(pairs):
    document = {}
    for key, value in pairs:
        if key in document:
            raise ValueError(f"duplicate JSON key: {key}")
        document[key] = value
    return document


def read_object(raw):
    value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def metadata(source):
    for field in REQUIRED:
        if not isinstance(source.get(field), str) or not source[field].strip():
            raise ValueError(f"missing metadata: {field}")
    if source["mode"] not in {"flat", "search"}:
        raise ValueError("mode must be flat or search")
    if source["provenance"] not in {"live", "external", "fixture"}:
        raise ValueError("provenance must be live, external, or fixture")
    if source["provenance"] != "fixture" and any(source[field].startswith("replace-")
                                                  for field in REQUIRED):
        raise ValueError("replace template metadata before claiming non-fixture evidence")
    if not TIMESTAMP.fullmatch(source["captured_at"]):
        raise ValueError("captured_at must be a timestamp with a timezone")
    datetime.fromisoformat(source["captured_at"].replace("Z", "+00:00"))
    if not INSTANCE_REF.fullmatch(source["instance_ref"]):
        raise ValueError("instance_ref must be a short sanitized identifier, not a path")
    if not ENGINE.fullmatch(source["engine"]):
        raise ValueError("engine must be the exact 5.8.x or 5.9.x number; record the CL in build")
    if needs_epic_metadata(source) and not re.fullmatch(r"[0-9]+", source["build"]):
        raise ValueError("5.9 build must be the reported decimal changelist")
    return {field: source[field] for field in REQUIRED}


def needs_epic_metadata(info):
    return info["engine"].startswith("5.9.") and info["provenance"] != "fixture"


def page_result(raw):
    document = read_object(raw)
    if "error" in document:
        raise ValueError("a tools/list page contains an RPC error")
    result = document.get("result") if "jsonrpc" in document else document
    if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
        raise ValueError("expected a tools/list result or JSON-RPC response envelope")
    cursor = result.get("nextCursor")
    if cursor is not None and (not isinstance(cursor, str) or not cursor):
        raise ValueError("invalid nextCursor")
    return result["tools"], cursor


def name_kind(name, mode):
    if not isinstance(name, str) or not name or name.strip() != name:
        raise ValueError("invalid tool name")
    if name in WRAPPERS:
        return "wrapper"
    if mode == "flat" and "." in name and all(name.split(".")):
        return "qualified"
    return "unclassified"


def tool_record(tool, mode):
    if not isinstance(tool, dict) or not isinstance(tool.get("inputSchema"), dict):
        raise ValueError("missing or invalid inputSchema")
    name = tool.get("name")
    if "outputSchema" in tool and not isinstance(tool["outputSchema"], dict):
        raise ValueError(f"invalid outputSchema: {name}")
    return {"name": name, "kind": name_kind(name, mode), "input_sha256": digest(tool["inputSchema"]),
            "output_sha256": digest(tool["outputSchema"]) if "outputSchema" in tool else None}


def totals(records, mode):
    counts = {kind: sum(row["kind"] == kind for row in records) for kind in KINDS}
    return {"transport_total": len(records), "wrapper_total": counts["wrapper"],
            "qualified_total": counts["qualified"] if mode == "flat" else None,
            "unclassified_total": counts["unclassified"]}


def evidence_file(folder, name):
    if not isinstance(name, str) or not name or Path(name).anchor:
        raise ValueError("evidence must be a relative file under the capture folder")
    path = (folder / name).resolve()
    if not path.is_relative_to(folder):
        raise ValueError("evidence file escapes the capture folder")
    raw = path.read_bytes()
    return raw, {"file": path.relative_to(folder).as_posix(), "sha256": hashlib.sha256(raw).hexdigest()}


def session_evidence(folder, source, info):
    path = source.get("initialize_file")
    if path is None:
        if info["provenance"] != "fixture":
            raise ValueError("non-fixture capture needs sanitized initialize_file")
        return None
    raw, receipt = evidence_file(folder, path)
    document = read_object(raw)
    result = document.get("result") if "jsonrpc" in document else document
    server = result.get("serverInfo") if isinstance(result, dict) else None
    if ("error" in document or not isinstance(server, dict) or server.get("name") != "unreal-mcp"
            or result.get("protocolVersion") != info["protocol"]):
        raise ValueError("initialize_file must show unreal-mcp and the recorded negotiated protocol")
    receipt["server_name"] = server["name"]
    if needs_epic_metadata(info):
        meta = result.get("_meta")
        instance = meta.get(EPIC_INSTANCE_KEY) if isinstance(meta, dict) else None
        if not isinstance(instance, dict):
            raise ValueError("5.9 initialize_file missing documented Epic instance metadata")
        fields = source.get("instance_fields")
        keys = ("id", "engine", "build")
        if (not isinstance(fields, dict) or set(fields) != set(keys)
                or any(not isinstance(fields[field], str) or fields[field] not in instance for field in keys)
                or len(set(fields.values())) != len(keys)):
            raise ValueError("5.9 needs instance_fields selecting the observed ID, version and CL keys")
        engine = instance[fields["engine"]]
        build = instance[fields["build"]]
        version = re.match(r"(5\.[0-9]+\.[0-9]+)(?:$|[-+ ])", engine) if isinstance(engine, str) else None
        if (instance[fields["id"]] != info["instance_ref"] or not version or version[1] != info["engine"]
                or isinstance(build, bool) or str(build) != info["build"]):
            raise ValueError("5.9 reported instance ID, engine or changelist disagrees with the capture manifest")
        receipt["epic_instance"] = {"id": info["instance_ref"], "engine": version[1], "build": str(build)}
    return receipt


def observed_search_signature(names):
    return any(signature <= names for signature in SEARCH_SIGNATURES)


def capture(manifest):
    folder = manifest.resolve().parent
    manifest_raw = manifest.read_bytes()
    source = read_object(manifest_raw)
    info = metadata(source)
    session = session_evidence(folder, source, info)
    pages = source.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ValueError("provide at least one tools/list page")
    records = {}
    receipts = []
    seen_cursors = set()
    expected = None
    for index, page in enumerate(pages):
        if index and expected is None:
            raise ValueError("pages after the terminal page")
        if not isinstance(page, dict) or "cursor" not in page or page["cursor"] != expected:
            raise ValueError(f"wrong or missing request cursor at page {index + 1}")
        raw, receipt = evidence_file(folder, page.get("file"))
        request_cursor = expected
        tools, expected = page_result(raw)
        receipts.append({**receipt, "request_cursor_sha256": digest(request_cursor) if request_cursor else None,
                         "next_cursor_sha256": digest(expected) if expected else None})
        if expected in seen_cursors:
            raise ValueError("repeated nextCursor")
        if expected is not None:
            seen_cursors.add(expected)
        for tool in tools:
            row = tool_record(tool, info["mode"])
            name = row["name"]
            if name in records:
                raise ValueError(f"duplicate tool: {name}")
            records[name] = row
    if expected is not None:
        raise ValueError("incomplete pagination: missing terminal page")
    ordered = [records[name] for name in sorted(records)]
    counts = totals(ordered, info["mode"])
    signature = observed_search_signature(records.keys())
    if info["mode"] == "flat" and signature:
        raise ValueError("declared mode conflicts with a full Epic search signature")
    return {"format": FORMAT, **info, **counts, "observed_search_signature": signature,
            "capture_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
            "initialize_evidence": session, "pages": receipts, "tools": ordered}


def valid_hash(value):
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def receipt_ok(row):
    return (isinstance(row, dict) and isinstance(row.get("file"), str) and
            bool(row["file"]) and not Path(row["file"]).anchor and ".." not in Path(row["file"]).parts
            and valid_hash(row.get("sha256")))


def validate_receipts(snapshot):
    if not valid_hash(snapshot.get("capture_manifest_sha256")):
        raise ValueError("missing or invalid capture manifest hash")
    session = snapshot.get("initialize_evidence")
    if (session is not None or snapshot["provenance"] != "fixture") and (
            not receipt_ok(session) or session.get("server_name") != "unreal-mcp"):
        raise ValueError("invalid initialize evidence receipt")
    if needs_epic_metadata(snapshot) and session.get("epic_instance") != {
            "id": snapshot["instance_ref"], "engine": snapshot["engine"], "build": snapshot["build"]}:
        raise ValueError("5.9 receipt lacks matching versioned instance evidence")
    pages = snapshot.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ValueError("missing page receipts")
    seen_cursors = set()
    cursor = None
    for index, row in enumerate(pages):
        if (not receipt_ok(row) or "request_cursor_sha256" not in row or "next_cursor_sha256" not in row
                or row["request_cursor_sha256"] != cursor or (index and cursor is None)):
            raise ValueError("invalid page receipt chain")
        cursor = row["next_cursor_sha256"]
        if cursor is not None:
            if not valid_hash(cursor) or cursor in seen_cursors:
                raise ValueError("invalid or repeated cursor hash")
            seen_cursors.add(cursor)
    if cursor is not None:
        raise ValueError("page receipts lack a terminal page")


def read_census(path):
    snapshot = read_object(path.read_bytes())
    if snapshot.get("format") != FORMAT or not isinstance(snapshot.get("tools"), list):
        raise ValueError("expected a census generated by capture")
    metadata(snapshot)
    validate_receipts(snapshot)
    tools = snapshot["tools"]
    for row in tools:
        if (not isinstance(row, dict) or row.get("kind") != name_kind(row.get("name"), snapshot["mode"])
                or not valid_hash(row.get("input_sha256")) or "output_sha256" not in row
                or (row["output_sha256"] is not None and not valid_hash(row["output_sha256"]))):
            raise ValueError("invalid census tool classification or schema hash")
    indexed = {row["name"]: row for row in tools}
    signature = observed_search_signature(indexed.keys())
    if (snapshot.get("observed_search_signature") is not signature
            or (signature and snapshot["mode"] == "flat") or len(indexed) != len(tools) or
            any(type(snapshot.get(key)) is not type(value) or snapshot.get(key) != value for key, value in
                totals(tools, snapshot["mode"]).items())):
        raise ValueError("census inventory does not match its totals")
    return snapshot, indexed


def check_against_source(snapshot, manifest):
    if snapshot != capture(manifest):
        raise ValueError("census does not match the recount of its capture files")


def compare(left_path, right_path, before_manifest=None, after_manifest=None, receipt_only=False):
    left, before = read_census(left_path)
    right, after = read_census(right_path)
    for key in ("environment", "profile", "protocol", "mode"):
        if left[key] != right[key]:
            raise ValueError(f"cannot compare unlike {key}: {left[key]!r} vs {right[key]!r}")
    if (left["provenance"] == "fixture") != (right["provenance"] == "fixture"):
        raise ValueError("cannot compare fixture counts to non-fixture evidence")
    if receipt_only:
        if before_manifest or after_manifest:
            raise ValueError("receipt-only cannot be combined with source manifests")
        evidence = "receipt-only-not-verified-against-source"
    else:
        if not before_manifest or not after_manifest:
            raise ValueError("verified comparison needs both capture manifests; otherwise explicitly use --receipt-only")
        check_against_source(left, before_manifest)
        check_against_source(right, after_manifest)
        evidence = "recomputed-from-capture-files"
    relevant = ("input_sha256", "output_sha256")
    schema_changes = []
    for name in sorted(before.keys() & after.keys()):
        changes = [field.removesuffix("_sha256") for field in relevant
                   if before[name][field] != after[name][field]]
        if changes:
            schema_changes.append({"name": name, "changed": changes})
    return {"before": metadata(left), "after": metadata(right),
            "tier": "transport-only" if left["mode"] == "search" else "flat-surface",
            "evidence_check": evidence,
            "transport_delta": len(after) - len(before),
            "added": sorted(after.keys() - before.keys()), "removed": sorted(before.keys() - after.keys()),
            "schema_changed": schema_changes}


def main():
    parser = argparse.ArgumentParser(description="Census exported Epic Unreal MCP responses offline.")
    commands = parser.add_subparsers(dest="command", required=True)
    count = commands.add_parser("capture")
    count.add_argument("manifest", type=Path)
    diff = commands.add_parser("compare")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument("--before-manifest", type=Path)
    diff.add_argument("--after-manifest", type=Path)
    diff.add_argument("--receipt-only", action="store_true")
    verify = commands.add_parser("verify")
    verify.add_argument("manifest", type=Path)
    verify.add_argument("snapshot", type=Path)
    for command in (count, diff):
        command.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            snapshot, _ = read_census(args.snapshot)
            check_against_source(snapshot, args.manifest)
            print("MATCH: census independently recomputed from the supplied capture files")
            return
        if args.command == "capture":
            data = capture(args.manifest)
        else:
            data = compare(args.before, args.after, args.before_manifest, args.after_manifest, args.receipt_only)
        output = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(output)
    except (ValueError, OSError, UnicodeError) as error:
        parser.exit(2, f"census: {error}\n")


if __name__ == "__main__":
    main()
