#!/usr/bin/env python3
"""Static contract checks for MCP SQL binds, citations, RLS, and audit governance.

This does not replace a live PostgreSQL migration test. It catches drift between
input schemas, SQL bind names, citation outputs, schema references, and the
security objects the documentation promises.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "templates" / "schema.sql"
MCP = ROOT / "templates" / "mcp-tools.yaml"
PYDANTIC = ROOT / "templates" / "pydantic_models.py"
ROLES = ROOT / "templates" / "roles.sql"

PROTECTED_TABLES = [
    "document", "document_acl", "source_span", "person", "company", "fund", "deal",
    "deal_acl", "fund_acl", "industry", "company_industry", "entity_attribute",
    "entity_alias", "mention", "entity_edge", "entity_merge_log", "fund_investment",
    "person_company_role", "deal_company_role", "metric_observation", "review_queue",
    "derived_knowledge", "derived_knowledge_document", "app_user",
    "extraction_run", "audit_event",
]
CITATION_COLUMNS = [
    "record_id", "source_span_id", "document_id", "page_no", "locator",
    "quote", "confidence", "review_state", "confirmed_by", "confirmed_at",
]


def check_mcp():
    errors = []
    data = yaml.safe_load(MCP.read_text(encoding="utf-8"))
    tools = data.get("tools") or []
    if len(tools) < 6:
        errors.append(f"expected >=6 tools, got {len(tools)}")
    if not data.get("server_contract"):
        errors.append("server_contract missing (envelope/timeout/read-only wrapper)")
    for tool in tools:
        name = tool.get("name", "?")
        schema = tool.get("input_schema") or {}
        props = schema.get("properties") or {}
        inputs = set(props.keys())
        if schema.get("type") != "object" or not isinstance(props, dict):
            errors.append(f"{name}: input_schema is not a JSON Schema object")
        required = set(schema.get("required") or [])
        if required - inputs:
            errors.append(f"{name}: required fields not in properties: {sorted(required - inputs)}")
        sql = tool.get("backing_sql") or ""
        binds = set(re.findall(r"(?<![:\w]):([A-Za-z_][A-Za-z0-9_]*)", sql))
        undeclared = sorted(binds - inputs)
        if undeclared:
            errors.append(f"{name}: SQL binds not declared in input_schema: {undeclared}")
        if tool.get("mode") == "read":
            if tool.get("result_kind") == "aggregate_with_citations":
                for key in CITATION_COLUMNS:
                    if key not in sql:
                        errors.append(f"{name}: aggregate citations missing key {key}")
                if "jsonb_agg" not in sql:
                    errors.append(f"{name}: aggregate result must include jsonb_agg citations")
            else:
                for col in CITATION_COLUMNS:
                    if not re.search(rf"\b{re.escape(col)}\b", sql):
                        errors.append(f"{name}: read SQL missing citation column {col}")
        else:
            if not tool.get("requires_confirmation"):
                errors.append(f"{name}: write tool lacks requires_confirmation")
            if not tool.get("transaction_requirements"):
                errors.append(f"{name}: write tool lacks transaction_requirements")
    confirm = next((t for t in tools if t.get("name") == "confirm_field"), None)
    if not confirm:
        errors.append("confirm_field tool missing")
    else:
        props = set(((confirm.get("input_schema") or {}).get("properties") or {}).keys())
        if "reviewer_id" in props:
            errors.append("confirm_field must not accept caller-supplied reviewer_id")
        for required in ("review_queue_id", "decision"):
            if required not in props:
                errors.append(f"confirm_field missing input {required}")
        if "confirm_review_item" not in (confirm.get("backing_sql") or ""):
            errors.append("confirm_field must call confirm_review_item")
    if "app.user_id" in (MCP.read_text(encoding="utf-8")):
        errors.append("MCP contract still relies on caller-settable app.user_id")
    who = next((t for t in tools if t.get("name") == "who_do_we_know"), None)
    if who:
        wsql = who.get("backing_sql") or ""
        if wsql.count("started_on") < 4:
            errors.append("who_do_we_know must bound started_on at each hop and result join")
        if "limit_reached" not in wsql:
            errors.append("who_do_we_know must return limit_reached")
    sim = next((t for t in tools if t.get("name") == "find_similar_deals"), None)
    if sim and "COUNT(*) OVER () > :k" not in (sim.get("backing_sql") or ""):
        errors.append("find_similar_deals must use > :k for limit_reached")
    op = next((t for t in tools if t.get("name") == "open_items"), None)
    if op and "limit_reached" not in (op.get("backing_sql") or ""):
        errors.append("open_items must return limit_reached")
    pipe = next((t for t in tools if t.get("name") == "pipeline_over_time"), None)
    if pipe:
        psql = pipe.get("backing_sql") or ""
        if "COALESCE(jsonb_agg" not in psql:
            errors.append("pipeline_over_time must COALESCE citations to an array")
        if "citations_truncated" not in psql or "citations_omitted" not in psql:
            errors.append("pipeline_over_time must cap and report truncated citations")
    propose = next((t for t in tools if t.get("name") == "propose_learning"), None)
    if not propose:
        errors.append("propose_learning tool missing")
    else:
        if "propose_learning(" not in (propose.get("backing_sql") or ""):
            errors.append("propose_learning must call propose_learning() SQL function")
    return errors


def check_schema():
    errors = []
    sql = SCHEMA.read_text(encoding="utf-8")
    tables = set(re.findall(r"CREATE TABLE\s+([a-zA-Z_][a-zA-Z0-9_]*)", sql))
    refs = set(re.findall(r"REFERENCES\s+([a-zA-Z_][a-zA-Z0-9_]*)", sql))
    missing_refs = sorted(refs - tables)
    if missing_refs:
        errors.append(f"schema REFERENCES unknown tables: {missing_refs}")
    for table in PROTECTED_TABLES:
        if table not in tables:
            errors.append(f"missing protected table {table}")
            continue
        if not re.search(rf"ALTER TABLE\s+{table}\s+ENABLE ROW LEVEL SECURITY", sql):
            errors.append(f"{table}: ENABLE ROW LEVEL SECURITY missing")
        if not re.search(rf"ALTER TABLE\s+{table}\s+FORCE ROW LEVEL SECURITY", sql):
            errors.append(f"{table}: FORCE ROW LEVEL SECURITY missing")
        if not re.search(rf"CREATE POLICY\s+\w+\s+ON\s+{table}\b", sql):
            errors.append(f"{table}: no CREATE POLICY")
    for needle, label in [
        ("CREATE TABLE audit_event", "audit_event table"),
        ("deny_audit_mutation", "append-only audit trigger function"),
        ("CREATE TRIGGER audit_event_no_update", "audit_event_no_update trigger"),
        ("CREATE OR REPLACE FUNCTION confirm_review_item", "confirm_review_item function"),
        ("CREATE OR REPLACE FUNCTION propose_learning", "propose_learning function"),
        ("CREATE OR REPLACE FUNCTION reverse_entity_merge", "reverse_entity_merge function"),
        ("edge_updates    jsonb", "merge edge snapshots"),
        ("CREATE OR REPLACE FUNCTION can_read_document", "document ACL helper"),
        ("CREATE OR REPLACE FUNCTION can_read_fund", "fund ACL helper"),
        ("CREATE OR REPLACE FUNCTION span_supports_value", "text span support check"),
        ("[^[:alnum:]]+", "unicode-aware text normalization"),
        ("queued evidence binding", "mandatory queued evidence binding"),
        ("CREATE OR REPLACE FUNCTION span_supports_numeric", "numeric span support check"),
        ("CREATE OR REPLACE FUNCTION merge_validate_evidence", "merge evidence validator"),
        ("CREATE OR REPLACE FUNCTION merge_apply_fk", "merge FK migration helper"),
        ("db_role     text NOT NULL UNIQUE", "session_user identity mapping"),
        ("CREATE TABLE mention", "mention table"),
        ("CREATE TRIGGER source_span_immutable", "source span immutability"),
        ("REVOKE ALL ON FUNCTION merge_entities", "merge function not public"),
        ("REVOKE ALL ON FUNCTION confirm_review_item", "confirm function not public"),
        ("REVOKE ALL ON FUNCTION merge_apply_fk(text, text, uuid, uuid, text[], text) FROM PUBLIC;", "merge helper not public"),
        ("merge_apply_fk table/column not allowlisted", "merge helper allowlist"),
        ("REVOKE ALL ON FUNCTION app_user_id() FROM PUBLIC;", "identity helper not public"),
        ("REVOKE ALL ON FUNCTION is_admin_user() FROM PUBLIC;", "admin helper not public"),
        ("REVOKE ALL ON FUNCTION can_read_span(bigint) FROM PUBLIC;", "span helper not public"),
        ("REVOKE ALL ON FUNCTION can_read_document(uuid) FROM PUBLIC;", "document helper not public"),
        ("REVOKE ALL ON FUNCTION can_read_fund(uuid) FROM PUBLIC;", "fund helper not public"),
        ("REVOKE ALL ON FUNCTION can_read_deal(uuid) FROM PUBLIC;", "deal helper not public"),
        ("REVOKE ALL ON FUNCTION can_read_knowledge(uuid) FROM PUBLIC;", "knowledge helper not public"),
        ("CREATE OR REPLACE FUNCTION set_source_span_verification", "audited verification transition"),
        ("merge_apply_fk('mention','company_id'", "mention FK migration in merge"),
        ("merge_apply_fk('metric_observation','person_id'", "person metric FK migration"),
        ("merge_apply_fk('metric_observation','fund_id'", "fund metric FK migration"),
        ("merge_apply_fk('fund_acl'", "fund ACL composite merge"),
        ("merge_apply_fk('deal_acl'", "deal ACL composite merge"),
        ("CREATE OR REPLACE FUNCTION validate_entity_edge_refs", "entity_edge validator"),
        ("CREATE TRIGGER entity_edge_validate", "entity_edge trigger"),
        ("CREATE OR REPLACE FUNCTION validate_entity_merge_refs", "merge log validator"),
        ("CREATE TRIGGER entity_merge_log_validate", "merge log trigger"),
        ("CREATE INDEX document_sha256_idx", "non-unique sha256 index"),
        ("quote_hash      text NOT NULL", "source_span quote_hash"),
        ("CREATE TABLE industry", "industry table"),
        ("CREATE TABLE company_industry", "company_industry table"),
        ("CREATE TABLE entity_attribute", "entity_attribute table"),
        ("CREATE TABLE deal_acl", "deal_acl table"),
    ]:
        if needle not in sql:
            errors.append(f"schema missing {label}")
    if re.search(r"sha256\s+text\s+NOT NULL\s+UNIQUE", sql):
        errors.append("document.sha256 must not be UNIQUE")
    if "is_app_admin" in sql:
        errors.append("schema still trusts app.is_admin custom setting")
    if "current_setting('app.user_id'" in sql:
        errors.append("schema still trusts caller-settable app.user_id")
    if re.search(r"\baliases\s+text\[\]", sql):
        errors.append("public entity tables must not carry unprovenanced alias arrays")
    if "p_reviewer" in sql:
        errors.append("confirm_review_item must derive actor from app_user_id, not p_reviewer")
    for needle in ("can_read_span", "v_role NOT IN ('reviewer','admin')", "app_user_id()"):
        if needle not in sql:
            errors.append(f"confirm governance missing {needle}")
    m = re.search(r"CREATE TABLE metric_observation\s*\((.*?)\);", sql, re.S)
    if not m:
        errors.append("metric_observation table missing")
    else:
        block = m.group(1)
        if "entity_type" in block or "entity_id" in block:
            errors.append("metric_observation still has untyped entity_type/entity_id")
        for fk in ("person_id", "company_id", "fund_id", "deal_id"):
            if fk not in block:
                errors.append(f"metric_observation missing typed FK {fk}")
        if "confirmed_by" not in block or "confirmed_at" not in block:
            errors.append("metric_observation missing confirmation columns")
    for table in ("app_user", "document", "person", "company", "fund", "deal"):
        m = re.search(rf"CREATE TABLE {table}\s*\((.*?)\);", sql, re.S)
        if not m or "DEFAULT gen_random_uuid()" not in m.group(1):
            errors.append(f"{table}.id missing DEFAULT gen_random_uuid()")
    return errors


def check_roles():
    errors = []
    if not ROLES.exists():
        return ["templates/roles.sql missing"]
    sql = ROLES.read_text(encoding="utf-8")
    for needle, label in [
        ("CREATE ROLE mcp_server NOLOGIN", "non-login mcp_server group"),
        ("CREATE ROLE ui_reviewer NOLOGIN", "non-login ui_reviewer group"),
        ("NOSUPERUSER", "no superuser"),
        ("ALTER DEFAULT PRIVILEGES", "default privilege hardening"),
        ("GRANT SELECT ON", "read grants"),
        ("GRANT EXECUTE ON FUNCTION propose_learning", "propose grant"),
        ("GRANT EXECUTE ON FUNCTION confirm_review_item", "confirm grant"),
        ("GRANT EXECUTE ON FUNCTION set_source_span_verification", "verify grant"),
        ("GRANT EXECUTE ON FUNCTION merge_entities", "merge grant"),
        ("GRANT EXECUTE ON FUNCTION reverse_entity_merge", "reverse grant"),
        ("REVOKE CREATE ON SCHEMA public FROM PUBLIC", "schema hardening"),
    ]:
        if needle not in sql:
            errors.append(f"roles.sql missing {label}")
    if re.search(r"GRANT\s+EXECUTE\s+ON\s+FUNCTION\s+(merge_entities|reverse_entity_merge|set_source_span_verification)[^;]*TO[^;]*mcp_server", sql, re.I):
        errors.append("roles.sql grants reviewer-UI management functions to mcp_server")
    if re.search(r"GRANT\s+(INSERT|UPDATE|DELETE|TRUNCATE)[^;]*TO[^;]*\b(mcp_server|ui_reviewer)\b", sql, re.I):
        errors.append("roles.sql grants direct table writes to application groups")
    return errors


def check_pydantic():
    errors = []
    text = PYDANTIC.read_text(encoding="utf-8")
    if "extraction_run: UUID" not in text:
        errors.append("Provenanced.extraction_run must be required")
    if "default_factory=uuid4" in text:
        errors.append("extraction_run must not default per field")
    if "single_run_validator" not in text:
        errors.append("missing single-run validator")
    if "verification" not in text:
        errors.append("Provenanced missing verification status")
    if "Decimal" not in text:
        errors.append("FinancialMetric should use Decimal")
    if "reject_model_verification" not in text or "SkipJsonSchema" not in text:
        errors.append("verification must be excluded from model schema and rejected as input")
    if "char_end <= self.char_start" not in text:
        errors.append("SourceRef must reject zero-length offsets")
    return errors


def main():
    errors = check_mcp() + check_schema() + check_pydantic() + check_roles()
    if errors:
        print("CONTRACT FAIL:")
        for item in errors:
            print(" -", item)
        return 1
    print("CONTRACT PASS: binds, citations, RLS, audit, roles.sql, active identity, numeric/text support, merge/reverse contract")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
