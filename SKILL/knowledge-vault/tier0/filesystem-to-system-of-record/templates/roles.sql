\set ON_ERROR_STOP on
-- Apply after templates/schema.sql as a BYPASSRLS migration role.
-- Creates the non-owner group roles and applies least-privilege grants.
-- Per-user login roles are provisioned by the deployment, granted membership
-- in mcp_server (and ui_reviewer for reviewer UI), and recorded in
-- app_user.db_role. Actor identity comes from session_user, never a GUC.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mcp_server') THEN
        CREATE ROLE mcp_server NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ui_reviewer') THEN
        CREATE ROLE ui_reviewer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;
END $$;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM mcp_server, ui_reviewer;
GRANT USAGE ON SCHEMA public TO mcp_server, ui_reviewer;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM mcp_server, ui_reviewer;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM mcp_server, ui_reviewer;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM mcp_server, ui_reviewer;

ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM mcp_server, ui_reviewer;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM mcp_server, ui_reviewer;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM mcp_server, ui_reviewer;

GRANT SELECT ON
    document, document_acl, fund_acl, deal_acl, source_span,
    review_queue, metric_observation, person_company_role, deal_company_role,
    fund_investment, entity_alias, entity_attribute, mention, company, person,
    industry, company_industry, deal, fund, derived_knowledge,
    derived_knowledge_document, entity_edge, app_user, extraction_run
    TO mcp_server, ui_reviewer;

-- Read-only RLS policy helpers: PUBLIC execute is revoked in schema.sql;
-- they are granted here because policy expressions execute as the querying role.
GRANT EXECUTE ON FUNCTION app_user_id() TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION is_admin_user() TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION can_read_span(bigint) TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION can_read_document(uuid) TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION can_read_fund(uuid) TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION can_read_deal(uuid) TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION can_read_knowledge(uuid) TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION span_supports_value(text, text) TO mcp_server, ui_reviewer;
GRANT EXECUTE ON FUNCTION span_supports_numeric(text, text) TO mcp_server, ui_reviewer;

GRANT EXECUTE ON FUNCTION propose_learning(text, text, uuid[]) TO mcp_server;
GRANT EXECUTE ON FUNCTION confirm_review_item(bigint, text, bigint) TO mcp_server, ui_reviewer;

GRANT EXECUTE ON FUNCTION set_source_span_verification(bigint, text) TO ui_reviewer;
GRANT EXECUTE ON FUNCTION merge_entities(text, uuid, uuid, text, real, jsonb) TO ui_reviewer;
GRANT EXECUTE ON FUNCTION reverse_entity_merge(bigint, text) TO ui_reviewer;

-- The MCP group must not execute reviewer-UI management functions.
REVOKE ALL ON FUNCTION set_source_span_verification(bigint, text) FROM mcp_server;
REVOKE ALL ON FUNCTION merge_entities(text, uuid, uuid, text, real, jsonb) FROM mcp_server;
REVOKE ALL ON FUNCTION reverse_entity_merge(bigint, text) FROM mcp_server;
