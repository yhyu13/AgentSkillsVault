\set ON_ERROR_STOP on
-- Requires templates/schema.sql and templates/roles.sql applied first.
-- Usage: python scripts/run_pg_smoke.py

CREATE OR REPLACE FUNCTION expect_error(p_sql text, p_pattern text) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
  BEGIN
    EXECUTE p_sql;
  EXCEPTION WHEN OTHERS THEN
    IF SQLERRM ILIKE '%' || p_pattern || '%' THEN RETURN; END IF;
    RAISE EXCEPTION 'unexpected error: % (wanted %)', SQLERRM, p_pattern;
  END;
  RAISE EXCEPTION 'expected error % but statement succeeded: %', p_pattern, p_sql;
END;
$$;
GRANT EXECUTE ON FUNCTION expect_error(text,text) TO PUBLIC;

-- Per-user login roles: all privileges come from roles.sql group grants.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='app_admin') THEN CREATE ROLE app_admin LOGIN INHERIT; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='app_viewer') THEN CREATE ROLE app_viewer LOGIN INHERIT; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='app_reviewer') THEN CREATE ROLE app_reviewer LOGIN INHERIT; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='app_isolated') THEN CREATE ROLE app_isolated LOGIN INHERIT; END IF;
END $$;
GRANT mcp_server TO app_viewer, app_reviewer, app_admin, app_isolated;
GRANT ui_reviewer TO app_reviewer, app_admin, app_isolated;

DO $$ DECLARE bad int; BEGIN
  SELECT count(*) INTO bad FROM pg_roles
  WHERE rolname IN ('mcp_server','ui_reviewer')
    AND (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole);
  IF bad <> 0 THEN RAISE EXCEPTION 'group roles missing or over-privileged'; END IF;
  IF has_function_privilege('mcp_server','merge_entities(text,uuid,uuid,text,real,jsonb)','EXECUTE') THEN
    RAISE EXCEPTION 'mcp_server must not execute merge_entities';
  END IF;
  IF has_function_privilege('mcp_server','reverse_entity_merge(bigint,text)','EXECUTE') THEN
    RAISE EXCEPTION 'mcp_server must not execute reverse_entity_merge';
  END IF;
  IF has_function_privilege('mcp_server','set_source_span_verification(bigint,text)','EXECUTE') THEN
    RAISE EXCEPTION 'mcp_server must not execute set_source_span_verification';
  END IF;
  IF has_function_privilege('mcp_server','merge_apply_fk(text,text,uuid,uuid,text[],text)','EXECUTE') THEN
    RAISE EXCEPTION 'mcp_server must not execute merge_apply_fk';
  END IF;
  IF has_function_privilege('mcp_server','merge_validate_evidence(jsonb)','EXECUTE') THEN
    RAISE EXCEPTION 'mcp_server must not execute merge_validate_evidence';
  END IF;
  IF has_function_privilege('mcp_server','propose_learning(text,text,uuid[])','EXECUTE') IS NOT TRUE THEN
    RAISE EXCEPTION 'mcp_server missing propose_learning execute';
  END IF;
  IF has_function_privilege('ui_reviewer','propose_learning(text,text,uuid[])','EXECUTE') THEN
    RAISE EXCEPTION 'ui_reviewer must not execute propose_learning';
  END IF;
  IF has_table_privilege('mcp_server','company','INSERT') OR has_table_privilege('mcp_server','audit_event','SELECT') THEN
    RAISE EXCEPTION 'mcp_server has unexpected write/audit privileges';
  END IF;
END $$;

DO $$ DECLARE
  r record;
  v_mcp boolean;
  v_ui boolean;
BEGIN
  FOR r IN
    SELECT p.oid, p.oid::regprocedure AS sig, p.proname, p.proacl, p.proowner
    FROM pg_proc p
    WHERE p.pronamespace = 'public'::regnamespace AND p.prosecdef
  LOOP
    IF EXISTS (
      SELECT 1 FROM aclexplode(COALESCE(r.proacl, acldefault('f', r.proowner))) a
      WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE'
    ) THEN
      RAISE EXCEPTION 'SECURITY DEFINER function executable by PUBLIC: %', r.sig;
    END IF;
    v_mcp := has_function_privilege('mcp_server', r.oid, 'EXECUTE');
    v_ui := has_function_privilege('ui_reviewer', r.oid, 'EXECUTE');
    IF r.proname IN ('app_user_id','is_admin_user','can_read_span','can_read_document','can_read_fund','can_read_deal','can_read_knowledge','propose_learning','confirm_review_item') THEN
      IF NOT v_mcp THEN RAISE EXCEPTION 'mcp_server missing expected execute: %', r.sig; END IF;
    ELSE
      IF v_mcp THEN RAISE EXCEPTION 'mcp_server must not execute SECURITY DEFINER helper: %', r.sig; END IF;
    END IF;
    IF r.proname IN ('app_user_id','is_admin_user','can_read_span','can_read_document','can_read_fund','can_read_deal','can_read_knowledge','confirm_review_item','set_source_span_verification','merge_entities','reverse_entity_merge') THEN
      IF NOT v_ui THEN RAISE EXCEPTION 'ui_reviewer missing expected execute: %', r.sig; END IF;
    ELSE
      IF v_ui THEN RAISE EXCEPTION 'ui_reviewer must not execute SECURITY DEFINER helper: %', r.sig; END IF;
    END IF;
  END LOOP;
END $$;

INSERT INTO app_user (id, email, role, db_role) VALUES
 ('11111111-1111-1111-1111-111111111111','admin@example.test','admin','app_admin'),
 ('22222222-2222-2222-2222-222222222222','viewer@example.test','viewer','app_viewer'),
 ('33333333-3333-3333-3333-333333333333','reviewer@example.test','reviewer','app_reviewer'),
 ('44444444-4444-4444-4444-444444444444','isolated@example.test','reviewer','app_isolated');

INSERT INTO document (id, canonical_path, sha256, doc_class) VALUES
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','a.pdf','sha-a','cim'),
 ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb','b.pdf','sha-b','cim');
INSERT INTO document_acl (document_id, user_id, can_read) VALUES
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','22222222-2222-2222-2222-222222222222',true),
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','33333333-3333-3333-3333-333333333333',true),
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','44444444-4444-4444-4444-444444444444',true);

INSERT INTO extraction_run (id, pipeline_version, started_at)
VALUES ('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee','1.0', now());

INSERT INTO company (id, canonical_name, account_type) VALUES
 ('c0000000-0000-4000-8000-000000000001','Acme Capital','sponsor'),
 ('c0000000-0000-4000-8000-000000000002','OtherCo','portfolio_company'),
 ('c0000000-0000-4000-8000-000000000003','ThirdCo','portfolio_company'),
 ('c0000000-0000-4000-8000-000000000004','KeepCo','portfolio_company'),
 ('c0000000-0000-4000-8000-000000000005','MergeMeCo','portfolio_company');
INSERT INTO person (id, canonical_name) VALUES
 ('d0000000-0000-4000-8000-000000000001','Smith'),
 ('d0000000-0000-4000-8000-000000000002','Pat'),
 ('d0000000-0000-4000-8000-000000000003','MergePersonA'),
 ('d0000000-0000-4000-8000-000000000004','MergePersonB'),
 ('d0000000-0000-4000-8000-000000000005','FuturePerson'),
 ('d0000000-0000-4000-8000-000000000006','ExpiredPerson');
INSERT INTO fund (id, canonical_name) VALUES
 ('f0000000-0000-4000-8000-000000000001','Fund I'),
 ('f0000000-0000-4000-8000-000000000002','Fund II');
INSERT INTO fund_acl (fund_id, user_id, access_role) VALUES
 ('f0000000-0000-4000-8000-000000000001','22222222-2222-2222-2222-222222222222','viewer'),
 ('f0000000-0000-4000-8000-000000000001','33333333-3333-3333-3333-333333333333','reviewer'),
 ('f0000000-0000-4000-8000-000000000002','33333333-3333-3333-3333-333333333333','reviewer');
INSERT INTO deal (id, code_name, sector, stage, effective_date) VALUES
 ('de000000-0000-4000-8000-000000000001','Project A','software','diligence','2026-01-10'),
 ('de000000-0000-4000-8000-000000000002','Project B','software','diligence','2026-02-10'),
 ('de000000-0000-4000-8000-000000000003','Project C','healthcare','diligence','2025-01-10'),
 ('de000000-0000-4000-8000-000000000004','Project D','healthcare','diligence','2025-02-10');
INSERT INTO deal_acl (deal_id, user_id, can_read) VALUES
 ('de000000-0000-4000-8000-000000000001','33333333-3333-3333-3333-333333333333',true),
 ('de000000-0000-4000-8000-000000000002','33333333-3333-3333-3333-333333333333',true),
 ('de000000-0000-4000-8000-000000000003','33333333-3333-3333-3333-333333333333',true),
 ('de000000-0000-4000-8000-000000000004','33333333-3333-3333-3333-333333333333',true);

INSERT INTO source_span (id, document_id, page_no, quote, verification_status) VALUES
 (1,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',1,'J. Smith, partner at Acme Capital','verified'),
 (2,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',2,'J. Smith advises OtherCo','verified'),
 (3,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',3,'Pat, CFO at OtherCo','verified'),
 (4,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',4,'Pat, CFO at ThirdCo','verified'),
 (5,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',5,'unrelated note','verified'),
 (6,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',6,'OtherCo Holdings is the new brand','verified'),
 (7,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',7,'KeepCo acquires assets','verified'),
 (8,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',8,'Revenue: $42.0 million','verified'),
 (9,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',9,'UnverifiedCo','unverified'),
 (10,'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',1,'Investment amount 5 million','verified'),
 (11,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',10,'Fiscal year 2024 revenue was 10 million','verified'),
 (12,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',11,'Contract value 100 million','verified'),
 (13,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',12,'Loss was -5 million','verified'),
 (14,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',13,'Adjustment was (5 million)','verified'),
 (15,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',14,'Revenue was 12.5%','verified'),
 (16,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',15,'OtherCompany is a customer','verified'),
 (17,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',16,'FutureCo role evidence','verified'),
 (18,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',17,'Fund II evidence','verified'),
 (19,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',18,'Deal 3 evidence','verified'),
 (20,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',19,'Deal 4 evidence','verified'),
 (21,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',20,'Extra merge evidence','verified');
SELECT setval('source_span_id_seq', 21);

INSERT INTO person_company_role (person_id, company_id, role, source_span_id, extraction_run_id, confidence, review_state, confirmed_by, confirmed_at, started_on) VALUES
 ('d0000000-0000-4000-8000-000000000001','c0000000-0000-4000-8000-000000000001','Partner',1,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.99,'confirmed','33333333-3333-3333-3333-333333333333',now(),NULL),
 ('d0000000-0000-4000-8000-000000000001','c0000000-0000-4000-8000-000000000002','Advisor',2,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.98,'confirmed','33333333-3333-3333-3333-333333333333',now(),NULL),
 ('d0000000-0000-4000-8000-000000000002','c0000000-0000-4000-8000-000000000002','CFO',3,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.98,'confirmed','33333333-3333-3333-3333-333333333333',now(),NULL),
 ('d0000000-0000-4000-8000-000000000002','c0000000-0000-4000-8000-000000000003','CFO',4,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.98,'confirmed','33333333-3333-3333-3333-333333333333',now(),NULL),
 ('d0000000-0000-4000-8000-000000000005','c0000000-0000-4000-8000-000000000001','CEO',17,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.98,'confirmed','33333333-3333-3333-3333-333333333333',now(),'2027-01-01'),
 ('d0000000-0000-4000-8000-000000000003','c0000000-0000-4000-8000-000000000003','CFO',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.97,'confirmed','33333333-3333-3333-3333-333333333333',now(),NULL),
 ('d0000000-0000-4000-8000-000000000004','c0000000-0000-4000-8000-000000000003','CFO',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.97,'confirmed','33333333-3333-3333-3333-333333333333',now(),NULL);
INSERT INTO person_company_role (person_id, company_id, role, source_span_id, extraction_run_id, confidence, review_state, confirmed_by, confirmed_at, started_on) VALUES
 ('d0000000-0000-4000-8000-000000000004','c0000000-0000-4000-8000-000000000005','CFO',7,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.97,'confirmed','33333333-3333-3333-3333-333333333333',now(),NULL);
INSERT INTO person_company_role (person_id, company_id, role, source_span_id, extraction_run_id, confidence, review_state, confirmed_by, confirmed_at, started_on, ended_on) VALUES
 ('d0000000-0000-4000-8000-000000000006','c0000000-0000-4000-8000-000000000001','CEO',16,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.97,'confirmed','33333333-3333-3333-3333-333333333333',now(),'2024-01-01','2025-01-01');

INSERT INTO deal_company_role (deal_id, company_id, role, source_span_id, extraction_run_id, confidence, review_state, confirmed_by, confirmed_at) VALUES
 ('de000000-0000-4000-8000-000000000001','c0000000-0000-4000-8000-000000000002','target',3,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 ('de000000-0000-4000-8000-000000000003','c0000000-0000-4000-8000-000000000002','target',19,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 ('de000000-0000-4000-8000-000000000004','c0000000-0000-4000-8000-000000000002','target',19,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed','33333333-3333-3333-3333-333333333333',now());

INSERT INTO entity_alias (company_id, alias, normalized_alias, source_span_id, extraction_run_id, confidence, verified, review_state) VALUES
 ('c0000000-0000-4000-8000-000000000004','Acme','acme',7,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed'),
 ('c0000000-0000-4000-8000-000000000005','Acme','acme',7,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed');
INSERT INTO entity_alias (person_id, alias, normalized_alias, source_span_id, extraction_run_id, confidence, verified, review_state) VALUES
 ('d0000000-0000-4000-8000-000000000003','MP','mp',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed'),
 ('d0000000-0000-4000-8000-000000000004','MP','mp',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed');
INSERT INTO entity_alias (fund_id, alias, normalized_alias, source_span_id, extraction_run_id, confidence, verified, review_state) VALUES
 ('f0000000-0000-4000-8000-000000000001','FundAlias','fundalias',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed'),
 ('f0000000-0000-4000-8000-000000000002','FundAlias','fundalias',18,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed');
INSERT INTO entity_alias (deal_id, alias, normalized_alias, source_span_id, extraction_run_id, confidence, verified, review_state) VALUES
 ('de000000-0000-4000-8000-000000000003','ProjAlias','projalias',19,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed'),
 ('de000000-0000-4000-8000-000000000004','ProjAlias','projalias',20,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed');

INSERT INTO mention (document_id, company_id, source_span_id, extraction_run_id, confidence, review_state) VALUES
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','c0000000-0000-4000-8000-000000000005',7,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.97,'confirmed');
INSERT INTO mention (document_id, deal_id, source_span_id, extraction_run_id, confidence, review_state) VALUES
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','de000000-0000-4000-8000-000000000001',3,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed'),
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','de000000-0000-4000-8000-000000000004',20,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed');
INSERT INTO mention (document_id, fund_id, source_span_id, extraction_run_id, confidence, review_state) VALUES
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','f0000000-0000-4000-8000-000000000002',18,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed');
INSERT INTO mention (document_id, person_id, source_span_id, extraction_run_id, confidence, review_state) VALUES
 ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','d0000000-0000-4000-8000-000000000004',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed');

INSERT INTO entity_edge (src_type, src_id, dst_type, dst_id, edge_kind, weight, algorithm, parameters, input_query, evidence, extraction_run_id) VALUES
 ('company','c0000000-0000-4000-8000-000000000005','company','c0000000-0000-4000-8000-000000000004','co_occurrence',2,'jaccard','{}','test','{"source_span_id":7}','eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'),
 ('deal','de000000-0000-4000-8000-000000000004','deal','de000000-0000-4000-8000-000000000001','co_occurrence',1,'jaccard','{}','test','{"source_span_id":20}','eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'),
 ('fund','f0000000-0000-4000-8000-000000000002','company','c0000000-0000-4000-8000-000000000002','co_occurrence',1,'jaccard','{}','test','{"source_span_id":18}','eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'),
 ('company','c0000000-0000-4000-8000-000000000004','company','c0000000-0000-4000-8000-000000000002','co_occurrence',1,'jaccard','{}','test','{"source_span_id":7}','eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'),
 ('company','c0000000-0000-4000-8000-000000000005','company','c0000000-0000-4000-8000-000000000002','co_occurrence',1,'jaccard','{}','test','{"source_span_id":7}','eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee');


INSERT INTO metric_observation (id, person_id, company_id, fund_id, deal_id, metric_name, value_numeric, unit, as_of_date, source_span_id, extraction_run_id, confidence, verified, review_state, confirmed_by, confirmed_at) VALUES
 (2001,NULL,'c0000000-0000-4000-8000-000000000002',NULL,NULL,'revenue',42,'USD','2026-01-01',3,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'proposed',NULL,NULL),
 (2002,NULL,NULL,NULL,'de000000-0000-4000-8000-000000000001','revenue',50,'USD','2026-01-01',8,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2003,NULL,NULL,NULL,'de000000-0000-4000-8000-000000000001','revenue',10,'USD','2024-01-01',8,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2004,NULL,NULL,NULL,'de000000-0000-4000-8000-000000000002','revenue',15,'USD','2026-01-01',8,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2005,NULL,'c0000000-0000-4000-8000-000000000002',NULL,NULL,'ebitda',5,'USD','2026-01-01',3,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.85,false,'proposed',NULL,NULL),
 (2006,NULL,NULL,'f0000000-0000-4000-8000-000000000002',NULL,'arr',99,'USD','2026-01-01',18,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2007,'d0000000-0000-4000-8000-000000000003',NULL,NULL,NULL,'headcount',100,'count','2026-01-01',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2008,NULL,NULL,'f0000000-0000-4000-8000-000000000002',NULL,'ebitda',7,'USD','2026-01-01',18,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2009,NULL,NULL,NULL,'de000000-0000-4000-8000-000000000004','revenue',8,'USD','2026-01-01',20,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2010,NULL,NULL,NULL,'de000000-0000-4000-8000-000000000003','revenue',9,'USD','2026-01-01',19,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 (2011,'d0000000-0000-4000-8000-000000000004',NULL,NULL,NULL,'headcount',55,'count','2026-01-01',21,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.9,true,'confirmed','33333333-3333-3333-3333-333333333333',now());
SELECT setval('metric_observation_id_seq', 2011);

INSERT INTO fund_investment (fund_id, deal_id, company_id, amount_usd, as_of_date, source_span_id, extraction_run_id, confidence, review_state, confirmed_by, confirmed_at) VALUES
 ('f0000000-0000-4000-8000-000000000001','de000000-0000-4000-8000-000000000002','c0000000-0000-4000-8000-000000000002',5000000,'2026-01-01',10,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed','33333333-3333-3333-3333-333333333333',now()),
 ('f0000000-0000-4000-8000-000000000002','de000000-0000-4000-8000-000000000003','c0000000-0000-4000-8000-000000000002',1000000,'2026-01-01',18,'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',0.95,'confirmed','33333333-3333-3333-3333-333333333333',now());

INSERT INTO derived_knowledge (id, scope, claim, status, created_by, confirmed_by, confirmed_at) VALUES
 ('dddddddd-0000-4000-8000-000000000001','credit_memo','Single doc claim','active','33333333-3333-3333-3333-333333333333','33333333-3333-3333-3333-333333333333',now()),
 ('dddddddd-0000-4000-8000-000000000002','credit_memo','Dual doc claim','active','11111111-1111-1111-1111-111111111111','11111111-1111-1111-1111-111111111111',now());
INSERT INTO derived_knowledge_document (knowledge_id, document_id) VALUES
 ('dddddddd-0000-4000-8000-000000000001','aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
 ('dddddddd-0000-4000-8000-000000000002','aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
 ('dddddddd-0000-4000-8000-000000000002','bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');

INSERT INTO review_queue (id, queue_kind, subject_table, subject_id, deal_id, stage, source_span_id, reason, payload, confidence, created_by) VALUES
 (1001,'field_confirm','metric_observation','2001',NULL,NULL,3,'check state','{"field":"review_state","proposed_value":"rejected"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1002,'field_confirm','company','c0000000-0000-4000-8000-000000000002',NULL,NULL,5,'rename','{"field":"canonical_name","proposed_value":"OtherCo Brand","document_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1003,'field_confirm','company','c0000000-0000-4000-8000-000000000002',NULL,NULL,6,'rename','{"field":"canonical_name","proposed_value":"OtherCo Holdings","document_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1004,'field_confirm','metric_observation','2001',NULL,NULL,8,'numeric','{"field":"value_numeric","proposed_value":"42000000"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1005,'field_confirm','metric_observation','2001',NULL,NULL,8,'numeric bad','{"field":"value_numeric","proposed_value":"999"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1006,'field_confirm','company','c0000000-0000-4000-8000-000000000002',NULL,NULL,9,'unverified rename','{"field":"canonical_name","proposed_value":"UnverifiedCo","document_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1007,'open_item','deal','de000000-0000-4000-8000-000000000002','de000000-0000-4000-8000-000000000002','diligence',8,'open diligence question','{"field":"note","proposed_value":"check cohort"}',0.8,'33333333-3333-3333-3333-333333333333'),
 (1008,'field_confirm','metric_observation','2005',NULL,NULL,3,'confirm metric state','{"field":"review_state","proposed_value":"confirmed"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1009,'field_confirm','company','c0000000-0000-4000-8000-000000000002',NULL,NULL,6,'mismatch evidence','{"field":"canonical_name","proposed_value":"OtherCo Holdings","document_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1010,'field_confirm','metric_observation','2001',NULL,NULL,8,'wrong scale','{"field":"value_numeric","proposed_value":"42"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1011,'field_confirm','metric_observation','2001',NULL,NULL,8,'near value','{"field":"value_numeric","proposed_value":"42100000"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1012,'field_confirm','metric_observation','2001',NULL,NULL,11,'year not value','{"field":"value_numeric","proposed_value":"2024"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1013,'field_confirm','metric_observation','2001',NULL,NULL,13,'negative value','{"field":"value_numeric","proposed_value":"-5000000"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1016,'open_item','deal','de000000-0000-4000-8000-000000000004','de000000-0000-4000-8000-000000000004','diligence',20,'deal merge queue','{"field":"note","proposed_value":"merge me"}',0.8,'33333333-3333-3333-3333-333333333333'),
 (1017,'field_confirm','metric_observation','2002','de000000-0000-4000-8000-000000000001',NULL,8,'deal acl confirm','{"field":"value_numeric","proposed_value":"50"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1018,'field_confirm','metric_observation','2001',NULL,NULL,NULL,'unbound evidence','{"field":"value_numeric","proposed_value":"42000000"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1019,'field_confirm','company','c0000000-0000-4000-8000-000000000002',NULL,NULL,NULL,'wrong queued document','{"field":"canonical_name","proposed_value":"OtherCo Holdings","document_id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"}',0.9,'33333333-3333-3333-3333-333333333333'),
 (1020,'field_confirm','company','c0000000-0000-4000-8000-000000000002',NULL,NULL,NULL,'null span matching document','{"field":"canonical_name","proposed_value":"OtherCo Holdings","document_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}',0.9,'33333333-3333-3333-3333-333333333333');
SELECT setval('review_queue_id_seq', 1020);

-- 51 reachable people for truncation fixture.
INSERT INTO company (id, canonical_name) VALUES ('c0000000-0000-4000-8000-000000000006','OverflowCo');
INSERT INTO person (id, canonical_name)
SELECT ('e0000000-0000-4000-8000-' || lpad(g::text, 12, '0'))::uuid, 'BulkPerson' || g
FROM generate_series(1, 51) AS g;
INSERT INTO person_company_role (person_id, company_id, role, source_span_id, extraction_run_id, confidence, review_state, confirmed_by, confirmed_at, started_on)
SELECT id, 'c0000000-0000-4000-8000-000000000006', 'CFO', 1, 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee', 0.9, 'confirmed', '33333333-3333-3333-3333-333333333333', now(), NULL
FROM person WHERE id::text LIKE 'e0000000-0000-4000-8000-%';

-- 21 cited deals in one 2024-03 bucket for pipeline_over_time citation cap.
INSERT INTO fund (id, canonical_name) VALUES ('f0000000-0000-4000-8000-000000000003','CapFund');
INSERT INTO fund_acl (fund_id, user_id, access_role) VALUES ('f0000000-0000-4000-8000-000000000003','33333333-3333-3333-3333-333333333333','reviewer');
INSERT INTO deal (id, code_name, sector, stage, effective_date)
SELECT ('ab000000-0000-4000-8000-' || lpad(g::text, 12, '0'))::uuid, 'CapDeal' || g, 'fixture', 'overflow', '2024-03-15'
FROM generate_series(1, 21) AS g;
INSERT INTO deal_acl (deal_id, user_id, can_read)
SELECT id, '33333333-3333-3333-3333-333333333333', true
FROM deal WHERE id::text LIKE 'ab000000-0000-4000-8000-%';
INSERT INTO fund_investment (fund_id, deal_id, company_id, amount_usd, as_of_date, source_span_id, extraction_run_id, confidence, review_state, confirmed_by, confirmed_at)
SELECT 'f0000000-0000-4000-8000-000000000003', id, 'c0000000-0000-4000-8000-000000000002', 100, '2024-03-15', 1, 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee', 0.9, 'confirmed', '33333333-3333-3333-3333-333333333333', now()
FROM deal WHERE id::text LIKE 'ab000000-0000-4000-8000-%';

-- 1. Viewer RLS, immutable identity, and least privilege.
SET SESSION AUTHORIZATION app_viewer;
SELECT set_config('app.user_id','11111111-1111-1111-1111-111111111111', false);
DO $$ DECLARE n int; k int; BEGIN
  IF app_user_id() <> '22222222-2222-2222-2222-222222222222'::uuid THEN
    RAISE EXCEPTION 'identity was spoofed: %', app_user_id();
  END IF;
  SELECT count(*) INTO n FROM document;
  IF n <> 1 THEN RAISE EXCEPTION 'viewer should see 1 document, saw %', n; END IF;
  SELECT count(*) INTO n FROM fund_investment;
  IF n <> 0 THEN RAISE EXCEPTION 'fund_investment leaked to viewer: %', n; END IF;
  SELECT count(*) INTO n FROM review_queue;
  IF n <> 0 THEN RAISE EXCEPTION 'viewer should not see pooled review items: %', n; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE deal_id = 'de000000-0000-4000-8000-000000000001';
  IF n <> 0 THEN RAISE EXCEPTION 'deal-scoped metric leaked without deal ACL: %', n; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE fund_id = 'f0000000-0000-4000-8000-000000000002';
  IF n <> 0 THEN RAISE EXCEPTION 'fund-scoped metric leaked without fund ACL: %', n; END IF;
  SELECT count(*) INTO n FROM deal_company_role WHERE deal_id = 'de000000-0000-4000-8000-000000000001';
  IF n <> 0 THEN RAISE EXCEPTION 'deal_company_role leaked without deal ACL: %', n; END IF;
  SELECT count(*) INTO n FROM mention WHERE deal_id = 'de000000-0000-4000-8000-000000000001';
  IF n <> 0 THEN RAISE EXCEPTION 'deal-scoped mention leaked without deal ACL: %', n; END IF;
  SELECT count(*) INTO n FROM mention WHERE fund_id = 'f0000000-0000-4000-8000-000000000002';
  IF n <> 0 THEN RAISE EXCEPTION 'fund-scoped mention leaked without fund ACL: %', n; END IF;
  SELECT count(*) INTO n FROM entity_alias WHERE fund_id = 'f0000000-0000-4000-8000-000000000002';
  IF n <> 0 THEN RAISE EXCEPTION 'fund-scoped alias leaked without fund ACL: %', n; END IF;
  SELECT count(*) INTO k FROM derived_knowledge;
  IF k <> 1 THEN RAISE EXCEPTION 'viewer should see exactly 1 active knowledge claim, saw %', k; END IF;
  SELECT count(*) INTO n FROM derived_knowledge_document;
  IF n <> 1 THEN RAISE EXCEPTION 'viewer should see only 1 visible parent doc link, saw %', n; END IF;
  SELECT count(*) INTO n FROM derived_knowledge_document WHERE document_id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
  IF n <> 0 THEN RAISE EXCEPTION 'derived knowledge leaked unreadable document link'; END IF;
  SELECT count(*) INTO n FROM derived_knowledge_document WHERE knowledge_id = 'dddddddd-0000-4000-8000-000000000002';
  IF n <> 0 THEN RAISE EXCEPTION 'derived knowledge leaked link row for hidden parent'; END IF;
  PERFORM expect_error('UPDATE company SET canonical_name=''Hacked'' WHERE id=''c0000000-0000-4000-8000-000000000002''', 'permission denied');
  PERFORM expect_error('SELECT count(*) FROM audit_event', 'permission denied');
  PERFORM expect_error('INSERT INTO review_queue (queue_kind, subject_table, subject_id, reason, payload) VALUES (''x'',''company'',''c0000000-0000-4000-8000-000000000002'',''x'',''{}''::jsonb)', 'permission denied');
  PERFORM expect_error('SELECT merge_entities(''company'',''c0000000-0000-4000-8000-000000000004'',''c0000000-0000-4000-8000-000000000005'',''x'',0.9,''{"source_span_id":7}''::jsonb)', 'permission denied');
  PERFORM expect_error('SELECT reverse_entity_merge(1, ''x'')', 'permission denied');
  PERFORM expect_error('SELECT set_source_span_verification(9, ''verified'')', 'permission denied');
  PERFORM expect_error('SELECT merge_apply_fk(''person'',''id'',''d0000000-0000-4000-8000-000000000001''::uuid,''d0000000-0000-4000-8000-000000000002''::uuid,NULL,''id'')', 'permission denied');
  PERFORM expect_error('SELECT merge_validate_evidence(''{"source_span_id":1}''::jsonb)', 'permission denied');
  PERFORM expect_error('SET ROLE app_admin', 'permission denied');
  PERFORM expect_error('SELECT confirm_review_item(1001, ''confirmed'', 3)', 'reviewer or admin role required');
END $$;
SET ROLE mcp_server;
DO $$ DECLARE n int; BEGIN
  IF app_user_id() <> '22222222-2222-2222-2222-222222222222'::uuid THEN
    RAISE EXCEPTION 'SET ROLE changed actor identity: %', app_user_id();
  END IF;
  SELECT count(*) INTO n FROM document;
  IF n <> 1 THEN RAISE EXCEPTION 'SET ROLE mcp_server changed viewer visibility: %', n; END IF;
END $$;
RESET ROLE;
SELECT propose_learning('credit_memo', 'Readable single document learning', ARRAY['aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa']::uuid[]) AS learn_queue \gset
RESET SESSION AUTHORIZATION;

-- 2. Reviewer sees deal/fund scoped rows and the open pool.
SET SESSION AUTHORIZATION app_reviewer;
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM metric_observation WHERE deal_id = 'de000000-0000-4000-8000-000000000001';
  IF n <> 2 THEN RAISE EXCEPTION 'reviewer should see 2 metrics for deal 1, saw %', n; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE fund_id = 'f0000000-0000-4000-8000-000000000002';
  IF n <> 2 THEN RAISE EXCEPTION 'reviewer should see 2 Fund II metrics, saw %', n; END IF;
  SELECT count(*) INTO n FROM deal_company_role WHERE deal_id = 'de000000-0000-4000-8000-000000000001';
  IF n <> 1 THEN RAISE EXCEPTION 'reviewer should see 1 deal_company_role, saw %', n; END IF;
  SELECT count(*) INTO n FROM mention WHERE deal_id = 'de000000-0000-4000-8000-000000000001';
  IF n <> 1 THEN RAISE EXCEPTION 'reviewer should see 1 deal mention, saw %', n; END IF;
  SELECT count(*) INTO n FROM fund_investment WHERE deal_id = 'de000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'reviewer should see Fund II investment, saw %', n; END IF;
  SELECT count(*) INTO n FROM review_queue WHERE status='open';
  IF n < 1 THEN RAISE EXCEPTION 'reviewer cannot see open review pool'; END IF;
  SELECT count(*) INTO n FROM derived_knowledge;
  IF n <> 1 THEN RAISE EXCEPTION 'reviewer should see only 1 active knowledge claim, saw %', n; END IF;
END $$;

-- 3. Reviewer confirmation gates: evidence binding, quote support, numeric precision.
SELECT confirm_review_item(1001, 'confirmed', 3);
DO $$ BEGIN
  PERFORM expect_error('SELECT confirm_review_item(1002, ''confirmed'', 5)', 'does not contain proposed company name');
  PERFORM expect_error('SELECT confirm_review_item(1005, ''confirmed'', 8)', 'does not support proposed numeric value');
  PERFORM expect_error('SELECT confirm_review_item(1006, ''confirmed'', 9)', 'source span is not verified');
  PERFORM expect_error('SELECT confirm_review_item(1009, ''confirmed'', 8)', 'source_span_id must match the queued evidence');
  PERFORM expect_error('SELECT confirm_review_item(1010, ''confirmed'', 8)', 'does not support proposed numeric value');
  PERFORM expect_error('SELECT confirm_review_item(1011, ''confirmed'', 8)', 'does not support proposed numeric value');
  PERFORM expect_error('SELECT confirm_review_item(1012, ''confirmed'', 11)', 'does not support proposed numeric value');
  PERFORM expect_error('SELECT confirm_review_item(1018, ''confirmed'', 8)', 'queued evidence binding');
  PERFORM expect_error('SELECT confirm_review_item(1019, ''confirmed'', 8)', 'document does not match queue evidence');
  IF span_supports_value('OtherCompany is a customer', 'OtherCo') THEN
    RAISE EXCEPTION 'token-boundary text support accepted embedded substring';
  END IF;
  IF NOT span_supports_value('OtherCo Holdings is the new brand', 'OtherCo') THEN
    RAISE EXCEPTION 'token-boundary text support rejected standalone token';
  END IF;
  IF NOT span_supports_value('Pat, CFO at OtherCo', 'CFO') THEN
    RAISE EXCEPTION 'punctuation token support failed';
  END IF;
  IF NOT span_supports_numeric('Revenue: $42.0 million', '42000000') THEN
    RAISE EXCEPTION 'exact scaled numeric support failed';
  END IF;
  IF span_supports_numeric('Revenue: $42.0 million', '42') THEN
    RAISE EXCEPTION 'wrong-scale numeric support accepted bare 42';
  END IF;
  IF span_supports_numeric('Revenue: $42.0 million', '42100000') THEN
    RAISE EXCEPTION 'numeric tolerance accepted unsupported value';
  END IF;
  IF span_supports_numeric('Fiscal year 2024 revenue was 10 million', '2024') THEN
    RAISE EXCEPTION 'numeric support accepted year instead of value';
  END IF;
  IF NOT span_supports_numeric('Loss was -5 million', '-5000000') THEN
    RAISE EXCEPTION 'negative numeric support failed';
  END IF;
  IF NOT span_supports_numeric('Adjustment was (5 million)', '-5000000') THEN
    RAISE EXCEPTION 'parenthesized negative numeric support failed';
  END IF;
  IF NOT span_supports_numeric('Revenue was 12.5%', '12.5') THEN
    RAISE EXCEPTION 'percentage numeric support failed';
  END IF;
  IF NOT span_supports_value(U&'\5BA2\6237\540D\79F0\FF1A Acme', U&'\5BA2\6237\540D\79F0') THEN
    RAISE EXCEPTION 'CJK text support failed';
  END IF;
  IF span_supports_value(U&'\53E6\4E00\4E2A\540D\79F0', U&'\5BA2\6237\540D\79F0') THEN
    RAISE EXCEPTION 'wrong CJK text accepted';
  END IF;
  IF NOT span_supports_value(U&'Caf\00E9 Ltd', U&'Caf\00E9') THEN
    RAISE EXCEPTION 'accented text support failed';
  END IF;
  IF span_supports_value(U&'Caf\00E9X', U&'Caf\00E9') THEN
    RAISE EXCEPTION 'embedded accented text accepted';
  END IF;
  IF NOT span_supports_value(U&'\0410\043B\044C\0444\0430', U&'\0410\043B\044C\0444\0430') THEN
    RAISE EXCEPTION 'Cyrillic text support failed';
  END IF;
  IF span_supports_value(U&'\0411\0435\0442\0430', U&'\0410\043B\044C\0444\0430') THEN
    RAISE EXCEPTION 'wrong Cyrillic text accepted';
  END IF;
  IF span_supports_value('!!!', '???') THEN
    RAISE EXCEPTION 'punctuation-only text accepted';
  END IF;
END $$;
SELECT confirm_review_item(1003, 'confirmed', 6);
SELECT confirm_review_item(1004, 'confirmed', 8);
SELECT confirm_review_item(1008, 'confirmed', 3);
SELECT confirm_review_item(1013, 'confirmed', 13);
DO $$ DECLARE nm text; v numeric; v_verified boolean; v_state text; BEGIN
  SELECT canonical_name INTO nm FROM company WHERE id = 'c0000000-0000-4000-8000-000000000002';
  IF nm <> 'OtherCo Holdings' THEN RAISE EXCEPTION 'company rename failed: %', nm; END IF;
  SELECT value_numeric INTO v FROM metric_observation WHERE id = 2001;
  IF v <> -5000000 THEN RAISE EXCEPTION 'negative numeric confirm failed: %', v; END IF;
  SELECT verified, review_state INTO v_verified, v_state FROM metric_observation WHERE id = 2005;
  IF NOT v_verified OR v_state <> 'confirmed' THEN
    RAISE EXCEPTION 'metric confirmation did not set verified/review_state: %, %', v_verified, v_state;
  END IF;
END $$;

-- 4. Reviewer UI verifies span and confirms the rename; learning activation.
SELECT set_source_span_verification(9, 'verified');
SELECT confirm_review_item(1006, 'confirmed', 9);
SELECT confirm_review_item(:learn_queue, 'confirmed', NULL);
DO $$ DECLARE nm text; st text; BEGIN
  SELECT canonical_name INTO nm FROM company WHERE id = 'c0000000-0000-4000-8000-000000000002';
  IF nm <> 'UnverifiedCo' THEN RAISE EXCEPTION 'verified span rename failed: %', nm; END IF;
  SELECT status INTO st FROM derived_knowledge WHERE claim = 'Readable single document learning';
  IF st <> 'active' THEN RAISE EXCEPTION 'learning was not activated: %', st; END IF;
END $$;
SELECT confirm_review_item(1020, 'confirmed', 6);
DO $$ DECLARE nm text; BEGIN
  SELECT canonical_name INTO nm FROM company WHERE id = 'c0000000-0000-4000-8000-000000000002';
  IF nm <> 'OtherCo Holdings' THEN RAISE EXCEPTION 'NULL-span document-bound confirmation failed: %', nm; END IF;
END $$;
RESET SESSION AUTHORIZATION;
DELETE FROM document_acl WHERE document_id='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa' AND user_id='22222222-2222-2222-2222-222222222222';
SET SESSION AUTHORIZATION app_viewer;
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM derived_knowledge;
  IF n <> 0 THEN RAISE EXCEPTION 'derived knowledge leaked after creator evidence ACL revoke: %', n; END IF;
  SELECT count(*) INTO n FROM derived_knowledge_document;
  IF n <> 0 THEN RAISE EXCEPTION 'derived knowledge links leaked after evidence ACL revoke: %', n; END IF;
END $$;
RESET SESSION AUTHORIZATION;
INSERT INTO document_acl (document_id, user_id, can_read) VALUES ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','22222222-2222-2222-2222-222222222222',true);

-- 5. Isolated reviewer cannot confirm deal items or merge without readable evidence/ACL.
RESET SESSION AUTHORIZATION;
SET SESSION AUTHORIZATION app_isolated;
DO $$ BEGIN
  PERFORM expect_error('SELECT confirm_review_item(1017, ''confirmed'', 8)', 'review_queue deal is not readable');
  PERFORM expect_error('SELECT merge_entities(''company'',''c0000000-0000-4000-8000-000000000004'',''c0000000-0000-4000-8000-000000000005'',''test'',0.99,''{}''::jsonb)', 'non-empty JSON object');
  PERFORM expect_error('SELECT merge_entities(''company'',''c0000000-0000-4000-8000-000000000004'',''c0000000-0000-4000-8000-000000000005'',''test'',0.99,''{"source_span_id":999999}''::jsonb)', 'does not exist');
  PERFORM expect_error('SELECT merge_entities(''company'',''c0000000-0000-4000-8000-000000000004'',''c0000000-0000-4000-8000-000000000005'',''test'',0.99,''{"source_span_id":10}''::jsonb)', 'not readable');
  PERFORM expect_error('SELECT merge_entities(''fund'',''f0000000-0000-4000-8000-000000000001'',''f0000000-0000-4000-8000-000000000002'',''test'',0.99,''{"source_span_id":21}''::jsonb)', 'both funds must be readable');
  PERFORM expect_error('SELECT merge_entities(''deal'',''de000000-0000-4000-8000-000000000003'',''de000000-0000-4000-8000-000000000004'',''test'',0.99,''{"source_span_id":21}''::jsonb)', 'both deals must be readable');
END $$;
RESET SESSION AUTHORIZATION;

-- 6. Admin sees all documents, links, and knowledge.
SET SESSION AUTHORIZATION app_admin;
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM document;
  IF n <> 2 THEN RAISE EXCEPTION 'admin should see 2 documents, saw %', n; END IF;
  SELECT count(*) INTO n FROM derived_knowledge;
  IF n <> 3 THEN RAISE EXCEPTION 'admin should see 3 knowledge claims, saw %', n; END IF;
  SELECT count(*) INTO n FROM derived_knowledge_document;
  IF n <> 4 THEN RAISE EXCEPTION 'admin should see 4 document links, saw %', n; END IF;
END $$;
RESET SESSION AUTHORIZATION;

-- 7. Source span immutability.
DO $$ BEGIN
  PERFORM expect_error('UPDATE source_span SET quote=''changed'' WHERE id=1', 'immutable');
  PERFORM expect_error('DELETE FROM source_span WHERE id=1', 'append-only');
  PERFORM expect_error('INSERT INTO source_span (document_id, page_no, char_start, char_end, quote) VALUES (''aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'', 99, 1, 1, ''x'')', 'check constraint');
END $$;

-- 8. Merge and exact reversal for all four entity types.
SET SESSION AUTHORIZATION app_reviewer;
SELECT merge_entities('company',
  'c0000000-0000-4000-8000-000000000004',
  'c0000000-0000-4000-8000-000000000005',
  'test', 0.99, '{"source_span_id":7}'::jsonb) AS merge_company \gset
DO $$ DECLARE gone int; linked int; m int; e int; a int; BEGIN
  SELECT count(*) INTO gone FROM company WHERE id='c0000000-0000-4000-8000-000000000005';
  IF gone <> 0 THEN RAISE EXCEPTION 'merged company still exists'; END IF;
  SELECT count(*) INTO linked FROM person_company_role WHERE company_id='c0000000-0000-4000-8000-000000000004' AND role='CFO';
  IF linked <> 1 THEN RAISE EXCEPTION 'FK was not moved to kept company'; END IF;
  SELECT count(*) INTO m FROM mention WHERE company_id='c0000000-0000-4000-8000-000000000004';
  IF m <> 1 THEN RAISE EXCEPTION 'mention FK was not moved to kept company'; END IF;
  SELECT count(*) INTO e FROM entity_edge WHERE src_id='c0000000-0000-4000-8000-000000000005';
  IF e <> 0 THEN RAISE EXCEPTION 'stale entity_edge still points at merged company'; END IF;
  SELECT count(*) INTO a FROM entity_alias WHERE company_id='c0000000-0000-4000-8000-000000000004' AND normalized_alias='acme';
  IF a <> 1 THEN RAISE EXCEPTION 'duplicate alias was not deduplicated: %', a; END IF;
  SELECT count(*) INTO e FROM entity_edge WHERE src_id='c0000000-0000-4000-8000-000000000004' AND dst_id='c0000000-0000-4000-8000-000000000002';
  IF e <> 1 THEN RAISE EXCEPTION 'kept colliding edge missing: %', e; END IF;
  SELECT count(*) INTO e FROM entity_edge WHERE src_id='c0000000-0000-4000-8000-000000000005' AND dst_id='c0000000-0000-4000-8000-000000000002';
  IF e <> 0 THEN RAISE EXCEPTION 'colliding merged edge not removed during merge: %', e; END IF;
END $$;
DO $$ DECLARE self_e int; BEGIN
  SELECT count(*) INTO self_e FROM entity_edge
  WHERE src_id='c0000000-0000-4000-8000-000000000004' AND dst_id='c0000000-0000-4000-8000-000000000004';
  IF self_e <> 1 THEN RAISE EXCEPTION 'merged entity_edge not moved: %', self_e; END IF;
END $$;
SELECT reverse_entity_merge(:merge_company, 'test reversal');
DO $$ DECLARE back int; restored int; mback int; edgeback int; aliasback int; BEGIN
  SELECT count(*) INTO back FROM company WHERE id='c0000000-0000-4000-8000-000000000005';
  IF back <> 1 THEN RAISE EXCEPTION 'merged company was not restored'; END IF;
  SELECT count(*) INTO restored FROM person_company_role WHERE company_id='c0000000-0000-4000-8000-000000000005' AND role='CFO';
  IF restored <> 1 THEN RAISE EXCEPTION 'FK was not restored'; END IF;
  SELECT count(*) INTO mback FROM mention WHERE company_id='c0000000-0000-4000-8000-000000000005';
  IF mback <> 1 THEN RAISE EXCEPTION 'mention FK was not restored'; END IF;
  SELECT count(*) INTO edgeback FROM entity_edge
  WHERE src_id='c0000000-0000-4000-8000-000000000005' AND dst_id='c0000000-0000-4000-8000-000000000004';
  IF edgeback <> 1 THEN RAISE EXCEPTION 'entity_edge was not restored'; END IF;
  SELECT count(*) INTO aliasback FROM entity_alias WHERE company_id='c0000000-0000-4000-8000-000000000005' AND normalized_alias='acme';
  IF aliasback <> 1 THEN RAISE EXCEPTION 'collided alias was not restored'; END IF;
  SELECT count(*) INTO edgeback FROM entity_edge
  WHERE src_id='c0000000-0000-4000-8000-000000000005' AND dst_id='c0000000-0000-4000-8000-000000000002';
  IF edgeback <> 1 THEN RAISE EXCEPTION 'colliding merged edge was not restored'; END IF;
  SELECT count(*) INTO edgeback FROM entity_edge
  WHERE src_id='c0000000-0000-4000-8000-000000000004' AND dst_id='c0000000-0000-4000-8000-000000000002';
  IF edgeback <> 1 THEN RAISE EXCEPTION 'kept edge changed during reversal'; END IF;
END $$;

SELECT merge_entities('person',
  'd0000000-0000-4000-8000-000000000003',
  'd0000000-0000-4000-8000-000000000004',
  'test', 0.99, '{"source_span_id":21}'::jsonb) AS merge_person \gset
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM person WHERE id='d0000000-0000-4000-8000-000000000004';
  IF n <> 0 THEN RAISE EXCEPTION 'merged person still exists'; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE id=2011 AND person_id='d0000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'person metric FK was not moved'; END IF;
  SELECT count(*) INTO n FROM mention WHERE person_id='d0000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'person mention FK was not moved'; END IF;
  SELECT count(*) INTO n FROM person_company_role WHERE person_id='d0000000-0000-4000-8000-000000000003' AND company_id='c0000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'duplicate person role not deduplicated'; END IF;
  SELECT count(*) INTO n FROM entity_alias WHERE person_id='d0000000-0000-4000-8000-000000000003' AND normalized_alias='mp';
  IF n <> 1 THEN RAISE EXCEPTION 'duplicate person alias not deduplicated'; END IF;
END $$;
SELECT reverse_entity_merge(:merge_person, 'test reversal');
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM person WHERE id='d0000000-0000-4000-8000-000000000004';
  IF n <> 1 THEN RAISE EXCEPTION 'merged person was not restored'; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE id=2011 AND person_id='d0000000-0000-4000-8000-000000000004';
  IF n <> 1 THEN RAISE EXCEPTION 'person metric FK was not restored'; END IF;
  SELECT count(*) INTO n FROM person_company_role WHERE person_id='d0000000-0000-4000-8000-000000000004' AND company_id='c0000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'person role conflict row was not restored'; END IF;
END $$;

SELECT merge_entities('fund',
  'f0000000-0000-4000-8000-000000000001',
  'f0000000-0000-4000-8000-000000000002',
  'test', 0.99, '{"source_span_id":21}'::jsonb) AS merge_fund \gset
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM fund WHERE id='f0000000-0000-4000-8000-000000000002';
  IF n <> 0 THEN RAISE EXCEPTION 'merged fund still exists'; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE id IN (2006,2008) AND fund_id='f0000000-0000-4000-8000-000000000001';
  IF n <> 2 THEN RAISE EXCEPTION 'fund metrics were not moved: %', n; END IF;
  SELECT count(*) INTO n FROM fund_investment WHERE fund_id='f0000000-0000-4000-8000-000000000001' AND deal_id='de000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'fund investment was not moved'; END IF;
  SELECT count(*) INTO n FROM mention WHERE fund_id='f0000000-0000-4000-8000-000000000001';
  IF n <> 1 THEN RAISE EXCEPTION 'fund mention was not moved'; END IF;
  SELECT count(*) INTO n FROM entity_alias WHERE fund_id='f0000000-0000-4000-8000-000000000001' AND normalized_alias='fundalias';
  IF n <> 1 THEN RAISE EXCEPTION 'fund alias not deduplicated'; END IF;
  SELECT count(*) INTO n FROM fund_acl WHERE fund_id='f0000000-0000-4000-8000-000000000001' AND user_id='33333333-3333-3333-3333-333333333333';
  IF n <> 1 THEN RAISE EXCEPTION 'fund ACL not deduplicated'; END IF;
END $$;
SELECT reverse_entity_merge(:merge_fund, 'test reversal');
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM fund WHERE id='f0000000-0000-4000-8000-000000000002';
  IF n <> 1 THEN RAISE EXCEPTION 'merged fund was not restored'; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE id IN (2006,2008) AND fund_id='f0000000-0000-4000-8000-000000000002';
  IF n <> 2 THEN RAISE EXCEPTION 'fund metrics were not restored'; END IF;
  SELECT count(*) INTO n FROM fund_acl WHERE fund_id='f0000000-0000-4000-8000-000000000002' AND user_id='33333333-3333-3333-3333-333333333333';
  IF n <> 1 THEN RAISE EXCEPTION 'fund ACL conflict row was not restored'; END IF;
  SELECT count(*) INTO n FROM entity_alias WHERE fund_id='f0000000-0000-4000-8000-000000000002' AND normalized_alias='fundalias';
  IF n <> 1 THEN RAISE EXCEPTION 'fund alias conflict row was not restored'; END IF;
END $$;

SELECT merge_entities('deal',
  'de000000-0000-4000-8000-000000000003',
  'de000000-0000-4000-8000-000000000004',
  'test', 0.99, '{"source_span_id":21}'::jsonb) AS merge_deal \gset
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM deal WHERE id='de000000-0000-4000-8000-000000000004';
  IF n <> 0 THEN RAISE EXCEPTION 'merged deal still exists'; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE id=2009 AND deal_id='de000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'deal metric was not moved'; END IF;
  SELECT count(*) INTO n FROM deal_company_role WHERE deal_id='de000000-0000-4000-8000-000000000003' AND company_id='c0000000-0000-4000-8000-000000000002';
  IF n <> 1 THEN RAISE EXCEPTION 'deal role not deduplicated'; END IF;
  SELECT count(*) INTO n FROM mention WHERE deal_id='de000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'deal mention was not moved'; END IF;
  SELECT count(*) INTO n FROM review_queue WHERE id=1016 AND deal_id='de000000-0000-4000-8000-000000000003';
  IF n <> 1 THEN RAISE EXCEPTION 'deal review queue was not moved'; END IF;
  SELECT count(*) INTO n FROM entity_edge WHERE src_id='de000000-0000-4000-8000-000000000003' AND dst_id='de000000-0000-4000-8000-000000000001';
  IF n <> 1 THEN RAISE EXCEPTION 'deal edge was not moved'; END IF;
  SELECT count(*) INTO n FROM deal_acl WHERE deal_id='de000000-0000-4000-8000-000000000003' AND user_id='33333333-3333-3333-3333-333333333333';
  IF n <> 1 THEN RAISE EXCEPTION 'deal ACL not deduplicated'; END IF;
END $$;
SELECT reverse_entity_merge(:merge_deal, 'test reversal');
DO $$ DECLARE n int; BEGIN
  SELECT count(*) INTO n FROM deal WHERE id='de000000-0000-4000-8000-000000000004';
  IF n <> 1 THEN RAISE EXCEPTION 'merged deal was not restored'; END IF;
  SELECT count(*) INTO n FROM metric_observation WHERE id=2009 AND deal_id='de000000-0000-4000-8000-000000000004';
  IF n <> 1 THEN RAISE EXCEPTION 'deal metric was not restored'; END IF;
  SELECT count(*) INTO n FROM review_queue WHERE id=1016 AND deal_id='de000000-0000-4000-8000-000000000004';
  IF n <> 1 THEN RAISE EXCEPTION 'deal review queue was not restored'; END IF;
  SELECT count(*) INTO n FROM deal_acl WHERE deal_id='de000000-0000-4000-8000-000000000004' AND user_id='33333333-3333-3333-3333-333333333333';
  IF n <> 1 THEN RAISE EXCEPTION 'deal ACL conflict row was not restored'; END IF;
  SELECT count(*) INTO n FROM entity_alias WHERE deal_id='de000000-0000-4000-8000-000000000004' AND normalized_alias='projalias';
  IF n <> 1 THEN RAISE EXCEPTION 'deal alias conflict row was not restored'; END IF;
END $$;
RESET SESSION AUTHORIZATION;

SELECT 'PG_SMOKE_PASS' AS result;


