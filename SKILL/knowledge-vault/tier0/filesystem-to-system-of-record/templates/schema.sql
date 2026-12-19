-- System-of-record schema with provenance, RLS, append-only audit, and reversible merges.
-- PostgreSQL 14+; pgcrypto + pg_trgm. Apply as a migration role with BYPASSRLS.
-- The application connects through per-user login roles that are members of
-- the non-owner least-privilege group roles created by templates/roles.sql.
-- Actor identity is derived from session_user mapped to app_user.db_role, never
-- from a caller-settable setting or a tool argument.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE app_user (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email       text NOT NULL UNIQUE,
    role        text NOT NULL CHECK (role IN ('viewer','analyst','reviewer','admin')),
    db_role     text NOT NULL UNIQUE,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Duplicate files each get a catalog row; sha256 is intentionally non-unique.
CREATE TABLE document (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_path  text NOT NULL UNIQUE,
    sha256          text NOT NULL,
    doc_class       text NOT NULL,
    effective_date  date,
    version_of      uuid REFERENCES document(id),
    duplicate_of    uuid REFERENCES document(id),
    source_system   text NOT NULL DEFAULT 'archive',
    mime_type       text,
    detected_type   text,
    page_count      integer,
    is_canonical    boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX document_sha256_idx ON document (sha256);
CREATE INDEX document_version_idx ON document (version_of);
CREATE INDEX document_duplicate_idx ON document (duplicate_of);

CREATE TABLE document_acl (
    document_id uuid NOT NULL REFERENCES document(id) ON DELETE CASCADE,
    user_id     uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    can_read    boolean NOT NULL DEFAULT false,
    PRIMARY KEY (document_id, user_id)
);

CREATE TABLE extraction_run (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    pipeline_version text NOT NULL,
    model_stack     jsonb NOT NULL DEFAULT '{}'::jsonb,
    started_at      timestamptz NOT NULL,
    finished_at     timestamptz,
    notes           text
);

-- Immutable passage. page_no is for paginated media; locator holds sheet/cell,
-- email message id, line numbers, or other structured coordinates.
CREATE TABLE source_span (
    id              bigserial PRIMARY KEY,
    document_id     uuid NOT NULL REFERENCES document(id) ON DELETE RESTRICT,
    page_no         integer CHECK (page_no IS NULL OR page_no > 0),
    locator         jsonb NOT NULL DEFAULT '{}'::jsonb,
    char_start      integer CHECK (char_start >= 0),
    char_end        integer CHECK (char_end > char_start),
    quote           text NOT NULL,
    quote_hash      text NOT NULL DEFAULT '',
    verification_status text NOT NULL DEFAULT 'unverified'
                    CHECK (verification_status IN ('unverified','verified','mismatch')),
    bbox            jsonb,
    CHECK ((char_start IS NULL) = (char_end IS NULL)),
    CHECK (page_no IS NOT NULL OR locator <> '{}'::jsonb)
);
CREATE OR REPLACE FUNCTION set_quote_hash() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.quote_hash := encode(digest(NEW.quote, 'sha256'), 'hex');
    RETURN NEW;
END;
$$;
CREATE TRIGGER source_span_quote_hash
BEFORE INSERT OR UPDATE OF quote ON source_span
FOR EACH ROW EXECUTE FUNCTION set_quote_hash();
CREATE UNIQUE INDEX source_span_unique_passage ON source_span (
    document_id, quote_hash, COALESCE(page_no, 0),
    COALESCE(char_start, -1), COALESCE(char_end, -1),
    md5(locator::text)
);

CREATE OR REPLACE FUNCTION protect_source_span() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'source_span is append-only; delete is not allowed';
    END IF;
    IF NEW.document_id <> OLD.document_id
       OR NEW.page_no IS DISTINCT FROM OLD.page_no
       OR NEW.locator IS DISTINCT FROM OLD.locator
       OR NEW.char_start IS DISTINCT FROM OLD.char_start
       OR NEW.char_end IS DISTINCT FROM OLD.char_end
       OR NEW.quote <> OLD.quote
       OR NEW.bbox IS DISTINCT FROM OLD.bbox THEN
        RAISE EXCEPTION 'source_span content is immutable; append a new span';
    END IF;
    IF NEW.verification_status IS DISTINCT FROM OLD.verification_status
       AND current_setting('app.span_verify', true) IS DISTINCT FROM 'on' THEN
        RAISE EXCEPTION 'verification_status changes must go through set_source_span_verification';
    END IF;
    NEW.quote_hash := OLD.quote_hash;
    RETURN NEW;
END;
$$;
CREATE TRIGGER source_span_immutable
BEFORE UPDATE OR DELETE ON source_span
FOR EACH ROW EXECUTE FUNCTION protect_source_span();

-- Public reference entity: authenticated users may read; sensitive attributes
-- belong in entity_attribute guarded by source-span ACL.
CREATE TABLE person (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_name  text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- Public reference entity: authenticated users may read; sensitive attributes
-- belong in entity_attribute guarded by source-span ACL.
CREATE TABLE company (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_name  text NOT NULL,
    account_type    text NOT NULL DEFAULT 'other'
                    CHECK (account_type IN ('sponsor','lender','advisor','target','portfolio_company','other')),
    domain          text,
    lei             text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE fund (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_name  text NOT NULL,
    vintage         integer,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE deal (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code_name       text NOT NULL,
    sector          text,
    stage           text,
    status          text,
    effective_date  date,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- Public taxonomy: authenticated users may read; writes are admin-only.
CREATE TABLE industry (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code            text NOT NULL UNIQUE,
    name            text NOT NULL,
    parent_id       uuid REFERENCES industry(id)
);

CREATE TABLE company_industry (
    id              bigserial PRIMARY KEY,
    company_id      uuid NOT NULL REFERENCES company(id),
    industry_id     uuid NOT NULL REFERENCES industry(id),
    is_primary      boolean NOT NULL DEFAULT false,
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    UNIQUE (company_id, industry_id, source_span_id)
);

CREATE TABLE fund_acl (
    fund_id     uuid NOT NULL REFERENCES fund(id) ON DELETE CASCADE,
    user_id     uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    access_role text NOT NULL CHECK (access_role IN ('viewer','analyst','reviewer','admin')),
    PRIMARY KEY (fund_id, user_id)
);

CREATE TABLE deal_acl (
    deal_id     uuid NOT NULL REFERENCES deal(id) ON DELETE CASCADE,
    user_id     uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    can_read    boolean NOT NULL DEFAULT false,
    PRIMARY KEY (deal_id, user_id)
);

CREATE INDEX company_name_trgm ON company USING gin (canonical_name gin_trgm_ops);
CREATE INDEX person_name_trgm ON person USING gin (canonical_name gin_trgm_ops);
CREATE INDEX company_industry_lookup ON company_industry (industry_id, review_state);

CREATE TABLE entity_attribute (
    id              bigserial PRIMARY KEY,
    person_id       uuid REFERENCES person(id),
    company_id      uuid REFERENCES company(id),
    fund_id         uuid REFERENCES fund(id),
    deal_id         uuid REFERENCES deal(id),
    field_name      text NOT NULL,
    value_text      text,
    value_json      jsonb,
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    verified        boolean NOT NULL DEFAULT false,
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    CHECK (value_text IS NOT NULL OR value_json IS NOT NULL),
    CHECK (
        (person_id IS NOT NULL)::int + (company_id IS NOT NULL)::int +
        (fund_id IS NOT NULL)::int + (deal_id IS NOT NULL)::int = 1
    )
);

CREATE TABLE entity_alias (
    id              bigserial PRIMARY KEY,
    person_id       uuid REFERENCES person(id),
    company_id      uuid REFERENCES company(id),
    fund_id         uuid REFERENCES fund(id),
    deal_id         uuid REFERENCES deal(id),
    alias           text NOT NULL,
    normalized_alias text NOT NULL,
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    verified        boolean NOT NULL DEFAULT false,
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    CHECK (
        (person_id IS NOT NULL)::int + (company_id IS NOT NULL)::int +
        (fund_id IS NOT NULL)::int + (deal_id IS NOT NULL)::int = 1
    )
);
CREATE UNIQUE INDEX entity_alias_person_uq ON entity_alias (person_id, normalized_alias) WHERE person_id IS NOT NULL;
CREATE UNIQUE INDEX entity_alias_company_uq ON entity_alias (company_id, normalized_alias) WHERE company_id IS NOT NULL;
CREATE UNIQUE INDEX entity_alias_fund_uq ON entity_alias (fund_id, normalized_alias) WHERE fund_id IS NOT NULL;
CREATE UNIQUE INDEX entity_alias_deal_uq ON entity_alias (deal_id, normalized_alias) WHERE deal_id IS NOT NULL;
CREATE INDEX entity_alias_trgm ON entity_alias USING gin (normalized_alias gin_trgm_ops);

CREATE TABLE mention (
    id              bigserial PRIMARY KEY,
    document_id     uuid NOT NULL REFERENCES document(id),
    person_id       uuid REFERENCES person(id),
    company_id      uuid REFERENCES company(id),
    fund_id         uuid REFERENCES fund(id),
    deal_id         uuid REFERENCES deal(id),
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    CHECK (
        (person_id IS NOT NULL)::int + (company_id IS NOT NULL)::int +
        (fund_id IS NOT NULL)::int + (deal_id IS NOT NULL)::int = 1
    )
);
CREATE INDEX mention_document_idx ON mention (document_id, review_state);
CREATE INDEX mention_entity_idx ON mention (company_id, person_id, deal_id);

CREATE TABLE person_company_role (
    id              bigserial PRIMARY KEY,
    person_id       uuid NOT NULL REFERENCES person(id),
    company_id      uuid NOT NULL REFERENCES company(id),
    role            text NOT NULL,
    started_on      date,
    ended_on        date,
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    UNIQUE (person_id, company_id, role, source_span_id),
    CHECK (ended_on IS NULL OR started_on IS NULL OR ended_on >= started_on)
);

CREATE TABLE deal_company_role (
    id              bigserial PRIMARY KEY,
    deal_id         uuid NOT NULL REFERENCES deal(id),
    company_id      uuid NOT NULL REFERENCES company(id),
    role            text NOT NULL,
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    UNIQUE (deal_id, company_id, role, source_span_id)
);

CREATE TABLE fund_investment (
    id              bigserial PRIMARY KEY,
    fund_id         uuid NOT NULL REFERENCES fund(id),
    company_id      uuid REFERENCES company(id),
    deal_id         uuid REFERENCES deal(id),
    amount_usd      numeric(18,2),
    ownership_pct   numeric(7,4) CHECK (ownership_pct IS NULL OR (ownership_pct >= 0 AND ownership_pct <= 100)),
    as_of_date      date,
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    CHECK (company_id IS NOT NULL OR deal_id IS NOT NULL)
);
CREATE INDEX fund_investment_deal_idx ON fund_investment (deal_id, review_state, as_of_date DESC);

CREATE TABLE metric_observation (
    id              bigserial PRIMARY KEY,
    person_id       uuid REFERENCES person(id),
    company_id      uuid REFERENCES company(id),
    fund_id         uuid REFERENCES fund(id),
    deal_id         uuid REFERENCES deal(id),
    metric_name     text NOT NULL,
    value_numeric   numeric,
    value_text      text,
    unit            text,
    as_of_date      date,
    source_span_id  bigint NOT NULL REFERENCES source_span(id),
    extraction_run_id uuid NOT NULL REFERENCES extraction_run(id),
    confidence      real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    verified        boolean NOT NULL DEFAULT false,
    review_state    text NOT NULL DEFAULT 'proposed'
                    CHECK (review_state IN ('proposed','confirmed','rejected')),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    CHECK (value_numeric IS NOT NULL OR value_text IS NOT NULL),
    CHECK (
        (person_id IS NOT NULL)::int + (company_id IS NOT NULL)::int +
        (fund_id IS NOT NULL)::int + (deal_id IS NOT NULL)::int = 1
    )
);
CREATE INDEX metric_deal_idx ON metric_observation (deal_id, metric_name, review_state, as_of_date DESC);
CREATE INDEX metric_company_idx ON metric_observation (company_id, metric_name, review_state, as_of_date DESC);

CREATE TABLE entity_edge (
    id              bigserial PRIMARY KEY,
    src_type        text NOT NULL CHECK (src_type IN ('person','company','fund','deal')),
    src_id          uuid NOT NULL,
    dst_type        text NOT NULL CHECK (dst_type IN ('person','company','fund','deal')),
    dst_id          uuid NOT NULL,
    edge_kind       text NOT NULL,
    weight          real,
    algorithm       text NOT NULL,
    parameters      jsonb NOT NULL DEFAULT '{}'::jsonb,
    input_query     text NOT NULL,
    evidence        jsonb NOT NULL,
    extraction_run_id uuid REFERENCES extraction_run(id),
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (src_type, src_id, dst_type, dst_id, edge_kind, algorithm)
);

CREATE OR REPLACE FUNCTION entity_exists(p_type text, p_id uuid) RETURNS boolean
LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF p_type = 'person' THEN RETURN EXISTS (SELECT 1 FROM person WHERE id = p_id);
    ELSIF p_type = 'company' THEN RETURN EXISTS (SELECT 1 FROM company WHERE id = p_id);
    ELSIF p_type = 'fund' THEN RETURN EXISTS (SELECT 1 FROM fund WHERE id = p_id);
    ELSIF p_type = 'deal' THEN RETURN EXISTS (SELECT 1 FROM deal WHERE id = p_id);
    ELSE RETURN false;
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION validate_entity_edge_refs() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT entity_exists(NEW.src_type, NEW.src_id) THEN
        RAISE EXCEPTION 'entity_edge src does not exist';
    END IF;
    IF NOT entity_exists(NEW.dst_type, NEW.dst_id) THEN
        RAISE EXCEPTION 'entity_edge dst does not exist';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER entity_edge_validate
BEFORE INSERT OR UPDATE ON entity_edge
FOR EACH ROW EXECUTE FUNCTION validate_entity_edge_refs();

CREATE TABLE entity_merge_log (
    id              bigserial PRIMARY KEY,
    entity_type     text NOT NULL CHECK (entity_type IN ('person','company','fund','deal')),
    kept_id         uuid NOT NULL,
    merged_id       uuid NOT NULL,
    kept_snapshot   jsonb NOT NULL DEFAULT '{}'::jsonb,
    merged_snapshot jsonb NOT NULL DEFAULT '{}'::jsonb,
    fk_updates      jsonb NOT NULL DEFAULT '[]'::jsonb,
    edge_updates    jsonb NOT NULL DEFAULT '[]'::jsonb,
    method          text NOT NULL,
    score           real NOT NULL CHECK (score >= 0 AND score <= 1),
    evidence        jsonb NOT NULL,
    reviewed_by     uuid REFERENCES app_user(id),
    reviewed_at     timestamptz,
    reversed_at     timestamptz,
    reverse_reason  text,
    CHECK (kept_id <> merged_id)
);

CREATE OR REPLACE FUNCTION validate_entity_merge_refs() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.reversed_at IS NOT NULL THEN
        RETURN NEW;
    END IF;
    IF NOT entity_exists(NEW.entity_type, NEW.kept_id) THEN
        RAISE EXCEPTION 'entity_merge_log kept_id does not exist';
    END IF;
    IF NOT entity_exists(NEW.entity_type, NEW.merged_id) THEN
        RAISE EXCEPTION 'entity_merge_log merged_id does not exist';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER entity_merge_log_validate
BEFORE INSERT OR UPDATE ON entity_merge_log
FOR EACH ROW EXECUTE FUNCTION validate_entity_merge_refs();

CREATE TABLE review_queue (
    id              bigserial PRIMARY KEY,
    queue_kind      text NOT NULL,
    subject_table   text NOT NULL,
    subject_id      text NOT NULL,
    deal_id         uuid REFERENCES deal(id),
    stage           text,
    source_span_id  bigint REFERENCES source_span(id),
    reason          text NOT NULL,
    payload         jsonb NOT NULL,
    confidence      real CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open','confirmed','rejected','superseded')),
    created_by      uuid REFERENCES app_user(id),
    assigned_to     uuid REFERENCES app_user(id),
    created_at      timestamptz NOT NULL DEFAULT now(),
    resolved_at     timestamptz
);
CREATE INDEX review_queue_open ON review_queue (queue_kind, status, created_at);
CREATE INDEX review_queue_deal_idx ON review_queue (deal_id, stage, status);
CREATE INDEX review_queue_span_idx ON review_queue (source_span_id);

CREATE TABLE derived_knowledge (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scope           text NOT NULL,
    claim           text NOT NULL,
    status          text NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','active','rejected')),
    created_by      uuid REFERENCES app_user(id),
    confirmed_by    uuid REFERENCES app_user(id),
    confirmed_at    timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE derived_knowledge_document (
    knowledge_id uuid NOT NULL REFERENCES derived_knowledge(id) ON DELETE CASCADE,
    document_id  uuid NOT NULL REFERENCES document(id) ON DELETE CASCADE,
    PRIMARY KEY (knowledge_id, document_id)
);

CREATE TABLE audit_event (
    id              bigserial PRIMARY KEY,
    occurred_at     timestamptz NOT NULL DEFAULT now(),
    request_id      uuid,
    actor_id        uuid NOT NULL REFERENCES app_user(id),
    action          text NOT NULL,
    subject_table   text NOT NULL,
    subject_id      text NOT NULL,
    before_state    jsonb NOT NULL DEFAULT '{}'::jsonb,
    after_state     jsonb NOT NULL DEFAULT '{}'::jsonb,
    evidence_ids    jsonb NOT NULL DEFAULT '[]'::jsonb
);
CREATE INDEX audit_event_subject_idx ON audit_event (subject_table, subject_id, occurred_at);

CREATE OR REPLACE FUNCTION deny_audit_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_event is append-only';
END;
$$;
CREATE TRIGGER audit_event_no_update
BEFORE UPDATE OR DELETE ON audit_event
FOR EACH ROW EXECUTE FUNCTION deny_audit_mutation();

CREATE OR REPLACE FUNCTION app_user_id() RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT id FROM app_user WHERE db_role = session_user LIMIT 1
$$;

CREATE OR REPLACE FUNCTION is_admin_user() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT EXISTS (SELECT 1 FROM app_user WHERE id = app_user_id() AND role = 'admin')
$$;

CREATE OR REPLACE FUNCTION can_read_span(p_span_id bigint) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT is_admin_user() OR EXISTS (
        SELECT 1 FROM source_span s
        JOIN document_acl a ON a.document_id = s.document_id
        WHERE s.id = p_span_id AND a.user_id = app_user_id() AND a.can_read
    )
$$;

CREATE OR REPLACE FUNCTION can_read_document(p_document_id uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT is_admin_user() OR EXISTS (
        SELECT 1 FROM document_acl a
        WHERE a.document_id = p_document_id AND a.user_id = app_user_id() AND a.can_read
    )
$$;

CREATE OR REPLACE FUNCTION can_read_fund(p_fund_id uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT is_admin_user() OR EXISTS (
        SELECT 1 FROM fund_acl a
        WHERE a.fund_id = p_fund_id AND a.user_id = app_user_id()
    )
$$;

CREATE OR REPLACE FUNCTION can_read_deal(p_deal_id uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT is_admin_user()
        OR EXISTS (
            SELECT 1 FROM deal_acl a
            WHERE a.deal_id = p_deal_id AND a.user_id = app_user_id() AND a.can_read
        )
        OR EXISTS (
            SELECT 1 FROM fund_investment fi
            JOIN fund_acl fa ON fa.fund_id = fi.fund_id
            WHERE fi.deal_id = p_deal_id AND fi.review_state = 'confirmed'
              AND fa.user_id = app_user_id()
        )
$$;

CREATE OR REPLACE FUNCTION can_read_knowledge(p_knowledge_id uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT is_admin_user()
        OR EXISTS (
            SELECT 1 FROM derived_knowledge k
            WHERE k.id = p_knowledge_id
              AND (k.status = 'active' OR k.created_by = app_user_id())
              AND EXISTS (
                  SELECT 1 FROM derived_knowledge_document kd WHERE kd.knowledge_id = k.id
              )
              AND NOT EXISTS (
                  SELECT 1 FROM derived_knowledge_document kd
                  WHERE kd.knowledge_id = k.id AND NOT can_read_document(kd.document_id)
              )
        )
$$;

CREATE OR REPLACE FUNCTION span_supports_value(p_quote text, p_value text) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    v_quote text := lower(coalesce(p_quote, ''));
    v_value text := lower(trim(coalesce(p_value, '')));
    v_norm_value text;
    v_norm_quote text;
BEGIN
    IF v_value = '' THEN RETURN false; END IF;
    v_norm_value := trim(regexp_replace(v_value, '[^[:alnum:]]+', ' ', 'g'));
    IF v_norm_value = '' THEN RETURN false; END IF;
    v_norm_quote := trim(regexp_replace(v_quote, '[^[:alnum:]]+', ' ', 'g'));
    RETURN position(' ' || v_norm_value || ' ' IN ' ' || v_norm_quote || ' ') > 0;
END;
$$;

CREATE OR REPLACE FUNCTION span_supports_numeric(p_quote text, p_value text) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    v_quote text := lower(coalesce(p_quote, ''));
    v_target numeric;
    v_num numeric;
    v_scale numeric;
    m text[];
    v_negative boolean;
    v_has_scaled_or_money boolean;
BEGIN
    IF p_value IS NULL OR trim(p_value) = '' THEN RETURN false; END IF;
    BEGIN
        v_target := trim(p_value)::numeric;
    EXCEPTION WHEN others THEN
        RETURN false;
    END;
    v_has_scaled_or_money := v_quote ~ '(thousand|million|billion|trillion|[0-9][kmbt]([^a-z]|$)|[$£€¥])';
    FOR m IN SELECT regexp_matches(
        v_quote,
        '(?<![a-z0-9.,])(\(?)[[:space:]]*([+-])?[[:space:]]*(?:[$£€¥])?[[:space:]]*([0-9][0-9,]*(?:[.][0-9]+)?)[[:space:]]*(\))?[[:space:]]*(thousand|million|billion|trillion|[kmbt])?[[:space:]]*(\))?(?![a-z])',
        'gi'
    ) LOOP
        v_num := replace(m[3], ',', '')::numeric;
        v_scale := CASE lower(coalesce(m[5], ''))
            WHEN 'thousand' THEN 1000 WHEN 'k' THEN 1000
            WHEN 'million' THEN 1000000 WHEN 'm' THEN 1000000
            WHEN 'billion' THEN 1000000000 WHEN 'b' THEN 1000000000
            WHEN 'trillion' THEN 1000000000000 WHEN 't' THEN 1000000000000
            ELSE 1 END;
        IF m[5] IS NULL AND v_has_scaled_or_money
           AND v_num BETWEEN 1900 AND 2100 AND v_num = trunc(v_num) THEN
            CONTINUE;
        END IF;
        v_negative := (m[2] = '-') OR (m[1] = '(' AND (m[4] = ')' OR m[6] = ')'));
        IF v_negative THEN v_num := -v_num; END IF;
        IF v_num * v_scale = v_target THEN RETURN true; END IF;
    END LOOP;
    RETURN false;
END;
$$;

ALTER TABLE document ENABLE ROW LEVEL SECURITY;
ALTER TABLE document FORCE ROW LEVEL SECURITY;
CREATE POLICY document_read ON document FOR SELECT USING (
    is_admin_user() OR EXISTS (
        SELECT 1 FROM document_acl a
        WHERE a.document_id = document.id AND a.user_id = app_user_id() AND a.can_read
    )
);
CREATE POLICY document_write ON document FOR INSERT WITH CHECK (is_admin_user());

ALTER TABLE document_acl ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_acl FORCE ROW LEVEL SECURITY;
CREATE POLICY document_acl_read ON document_acl FOR SELECT USING (is_admin_user() OR user_id = app_user_id());
CREATE POLICY document_acl_write ON document_acl FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE source_span ENABLE ROW LEVEL SECURITY;
ALTER TABLE source_span FORCE ROW LEVEL SECURITY;
CREATE POLICY source_span_read ON source_span FOR SELECT USING (can_read_span(id));
CREATE POLICY source_span_write ON source_span FOR INSERT WITH CHECK (is_admin_user());

ALTER TABLE person ENABLE ROW LEVEL SECURITY;
ALTER TABLE person FORCE ROW LEVEL SECURITY;
CREATE POLICY person_read ON person FOR SELECT USING (app_user_id() IS NOT NULL);
CREATE POLICY person_write ON person FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE company ENABLE ROW LEVEL SECURITY;
ALTER TABLE company FORCE ROW LEVEL SECURITY;
CREATE POLICY company_read ON company FOR SELECT USING (app_user_id() IS NOT NULL);
CREATE POLICY company_write ON company FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE industry ENABLE ROW LEVEL SECURITY;
ALTER TABLE industry FORCE ROW LEVEL SECURITY;
CREATE POLICY industry_read ON industry FOR SELECT USING (app_user_id() IS NOT NULL);
CREATE POLICY industry_write ON industry FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE company_industry ENABLE ROW LEVEL SECURITY;
ALTER TABLE company_industry FORCE ROW LEVEL SECURITY;
CREATE POLICY company_industry_read ON company_industry FOR SELECT USING (is_admin_user() OR can_read_span(source_span_id));

ALTER TABLE fund ENABLE ROW LEVEL SECURITY;
ALTER TABLE fund FORCE ROW LEVEL SECURITY;
CREATE POLICY fund_read ON fund FOR SELECT USING (
    is_admin_user() OR EXISTS (SELECT 1 FROM fund_acl a WHERE a.fund_id = fund.id AND a.user_id = app_user_id())
);
CREATE POLICY fund_write ON fund FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE fund_acl ENABLE ROW LEVEL SECURITY;
ALTER TABLE fund_acl FORCE ROW LEVEL SECURITY;
CREATE POLICY fund_acl_read ON fund_acl FOR SELECT USING (is_admin_user() OR user_id = app_user_id());
CREATE POLICY fund_acl_write ON fund_acl FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE deal ENABLE ROW LEVEL SECURITY;
ALTER TABLE deal FORCE ROW LEVEL SECURITY;
CREATE POLICY deal_read ON deal FOR SELECT USING (
    is_admin_user()
    OR EXISTS (SELECT 1 FROM deal_acl a WHERE a.deal_id = deal.id AND a.user_id = app_user_id() AND a.can_read)
    OR EXISTS (SELECT 1 FROM fund_investment fi JOIN fund_acl fa ON fa.fund_id = fi.fund_id
               WHERE fi.deal_id = deal.id AND fi.review_state = 'confirmed' AND fa.user_id = app_user_id())
);
CREATE POLICY deal_write ON deal FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE deal_acl ENABLE ROW LEVEL SECURITY;
ALTER TABLE deal_acl FORCE ROW LEVEL SECURITY;
CREATE POLICY deal_acl_read ON deal_acl FOR SELECT USING (is_admin_user() OR user_id = app_user_id());
CREATE POLICY deal_acl_write ON deal_acl FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE entity_attribute ENABLE ROW LEVEL SECURITY;
ALTER TABLE entity_attribute FORCE ROW LEVEL SECURITY;
CREATE POLICY entity_attribute_read ON entity_attribute FOR SELECT USING (
    is_admin_user() OR (
        can_read_span(source_span_id)
        AND (fund_id IS NULL OR can_read_fund(fund_id))
        AND (deal_id IS NULL OR can_read_deal(deal_id))
    )
);

ALTER TABLE entity_alias ENABLE ROW LEVEL SECURITY;
ALTER TABLE entity_alias FORCE ROW LEVEL SECURITY;
CREATE POLICY alias_read ON entity_alias FOR SELECT USING (
    is_admin_user() OR (
        can_read_span(source_span_id)
        AND (fund_id IS NULL OR can_read_fund(fund_id))
        AND (deal_id IS NULL OR can_read_deal(deal_id))
    )
);

ALTER TABLE fund_investment ENABLE ROW LEVEL SECURITY;
ALTER TABLE fund_investment FORCE ROW LEVEL SECURITY;
CREATE POLICY fund_investment_read ON fund_investment FOR SELECT USING (
    is_admin_user() OR (
        EXISTS (SELECT 1 FROM fund_acl a WHERE a.fund_id = fund_investment.fund_id AND a.user_id = app_user_id())
        AND can_read_span(fund_investment.source_span_id)
        AND (deal_id IS NULL OR can_read_deal(deal_id))
    )
);

ALTER TABLE person_company_role ENABLE ROW LEVEL SECURITY;
ALTER TABLE person_company_role FORCE ROW LEVEL SECURITY;
CREATE POLICY pcr_read ON person_company_role FOR SELECT USING (is_admin_user() OR can_read_span(source_span_id));

ALTER TABLE deal_company_role ENABLE ROW LEVEL SECURITY;
ALTER TABLE deal_company_role FORCE ROW LEVEL SECURITY;
CREATE POLICY dcr_read ON deal_company_role FOR SELECT USING (
    is_admin_user() OR (can_read_span(source_span_id) AND can_read_deal(deal_id))
);

ALTER TABLE metric_observation ENABLE ROW LEVEL SECURITY;
ALTER TABLE metric_observation FORCE ROW LEVEL SECURITY;
CREATE POLICY metric_read ON metric_observation FOR SELECT USING (
    is_admin_user() OR (
        can_read_span(source_span_id)
        AND (fund_id IS NULL OR can_read_fund(fund_id))
        AND (deal_id IS NULL OR can_read_deal(deal_id))
    )
);

ALTER TABLE app_user ENABLE ROW LEVEL SECURITY;
ALTER TABLE app_user FORCE ROW LEVEL SECURITY;
CREATE POLICY app_user_self_read ON app_user FOR SELECT USING (is_admin_user() OR id = app_user_id());
CREATE POLICY app_user_admin_write ON app_user FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE extraction_run ENABLE ROW LEVEL SECURITY;
ALTER TABLE extraction_run FORCE ROW LEVEL SECURITY;
CREATE POLICY extraction_run_read ON extraction_run FOR SELECT USING (app_user_id() IS NOT NULL);
CREATE POLICY extraction_run_admin_write ON extraction_run FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE audit_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_event FORCE ROW LEVEL SECURITY;
CREATE POLICY audit_event_admin_read ON audit_event FOR SELECT USING (is_admin_user());

ALTER TABLE mention ENABLE ROW LEVEL SECURITY;
ALTER TABLE mention FORCE ROW LEVEL SECURITY;
CREATE POLICY mention_read ON mention FOR SELECT USING (
    is_admin_user() OR (
        can_read_span(source_span_id)
        AND (fund_id IS NULL OR can_read_fund(fund_id))
        AND (deal_id IS NULL OR can_read_deal(deal_id))
    )
);

ALTER TABLE entity_edge ENABLE ROW LEVEL SECURITY;
ALTER TABLE entity_edge FORCE ROW LEVEL SECURITY;
CREATE POLICY entity_edge_read ON entity_edge FOR SELECT USING (app_user_id() IS NOT NULL);
CREATE POLICY entity_edge_write ON entity_edge FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE entity_merge_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE entity_merge_log FORCE ROW LEVEL SECURITY;
CREATE POLICY merge_log_read ON entity_merge_log FOR SELECT USING (is_admin_user());
CREATE POLICY merge_log_write ON entity_merge_log FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE review_queue ENABLE ROW LEVEL SECURITY;
ALTER TABLE review_queue FORCE ROW LEVEL SECURITY;
CREATE POLICY review_queue_read ON review_queue FOR SELECT USING (
    is_admin_user() OR (
        (deal_id IS NULL OR can_read_deal(deal_id))
        AND (
            created_by = app_user_id()
            OR assigned_to = app_user_id()
            OR (status = 'open' AND EXISTS (
                SELECT 1 FROM app_user u WHERE u.id = app_user_id() AND u.role = 'reviewer'
            ))
        )
    )
);
CREATE POLICY review_queue_admin_write ON review_queue FOR ALL USING (is_admin_user()) WITH CHECK (is_admin_user());

ALTER TABLE derived_knowledge ENABLE ROW LEVEL SECURITY;
ALTER TABLE derived_knowledge FORCE ROW LEVEL SECURITY;
CREATE POLICY derived_knowledge_read ON derived_knowledge FOR SELECT USING (can_read_knowledge(id));

ALTER TABLE derived_knowledge_document ENABLE ROW LEVEL SECURITY;
ALTER TABLE derived_knowledge_document FORCE ROW LEVEL SECURITY;
CREATE POLICY derived_knowledge_document_read ON derived_knowledge_document FOR SELECT USING (
    is_admin_user() OR (can_read_document(document_id) AND can_read_knowledge(knowledge_id))
);

CREATE OR REPLACE FUNCTION propose_learning(
    p_scope text,
    p_text text,
    p_document_ids uuid[]
) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_actor uuid := app_user_id();
    v_knowledge uuid;
    v_queue bigint;
    v_doc uuid;
BEGIN
    IF v_actor IS NULL OR NOT EXISTS (SELECT 1 FROM app_user WHERE id = v_actor) THEN
        RAISE EXCEPTION 'authenticated app_user is required';
    END IF;
    IF p_scope IS NULL OR length(trim(p_scope)) = 0 OR p_text IS NULL OR length(trim(p_text)) = 0 THEN
        RAISE EXCEPTION 'scope and text are required';
    END IF;
    IF p_document_ids IS NULL OR array_length(p_document_ids, 1) IS NULL THEN
        RAISE EXCEPTION 'at least one evidence document id is required';
    END IF;
    FOREACH v_doc IN ARRAY p_document_ids LOOP
        IF NOT EXISTS (
            SELECT 1 FROM document d WHERE d.id = v_doc
              AND (is_admin_user() OR EXISTS (
                  SELECT 1 FROM document_acl a WHERE a.document_id = d.id AND a.user_id = v_actor AND a.can_read
              ))
        ) THEN
            RAISE EXCEPTION 'evidence document % is missing or unreadable', v_doc;
        END IF;
    END LOOP;

    INSERT INTO derived_knowledge (scope, claim, status, created_by)
    VALUES (p_scope, p_text, 'proposed', v_actor)
    RETURNING id INTO v_knowledge;

    INSERT INTO derived_knowledge_document (knowledge_id, document_id)
    SELECT v_knowledge, unnest(p_document_ids);

    INSERT INTO review_queue (
        queue_kind, subject_table, subject_id, reason, payload, status, created_by
    ) VALUES (
        'learning_proposal', 'derived_knowledge', v_knowledge::text,
        p_scope,
        jsonb_build_object('scope', p_scope, 'text', p_text, 'document_ids', to_jsonb(p_document_ids)),
        'open', v_actor
    ) RETURNING id INTO v_queue;

    INSERT INTO audit_event (actor_id, action, subject_table, subject_id, after_state, evidence_ids)
    VALUES (v_actor, 'proposed_learning', 'derived_knowledge', v_knowledge::text,
            jsonb_build_object('scope', p_scope, 'text', p_text), to_jsonb(p_document_ids));
    RETURN v_queue;
END;
$$;

CREATE OR REPLACE FUNCTION confirm_review_item(
    p_queue_id       bigint,
    p_decision       text,
    p_source_span_id bigint DEFAULT NULL
) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    q review_queue%ROWTYPE;
    v_actor uuid := app_user_id();
    v_role text;
    v_field text;
    v_value text;
    v_quote text;
    v_verification text;
    v_doc uuid;
    v_before jsonb := '{}'::jsonb;
    v_existing_span bigint;
    v_existing_deal uuid;
    v_existing_fund uuid;
    v_audit_id bigint;
BEGIN
    IF v_actor IS NULL THEN RAISE EXCEPTION 'authenticated app_user is required'; END IF;
    SELECT role INTO v_role FROM app_user WHERE id = v_actor;
    IF v_role NOT IN ('reviewer','admin') THEN RAISE EXCEPTION 'reviewer or admin role required'; END IF;
    IF p_decision NOT IN ('confirmed','rejected') THEN RAISE EXCEPTION 'decision must be confirmed or rejected'; END IF;

    SELECT * INTO q FROM review_queue WHERE id = p_queue_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'review_queue item not found'; END IF;
    IF q.status <> 'open' THEN RAISE EXCEPTION 'review_queue item is not open'; END IF;
    IF q.assigned_to IS NOT NULL AND q.assigned_to <> v_actor AND v_role <> 'admin' THEN
        RAISE EXCEPTION 'queue item is assigned to another reviewer';
    END IF;
    IF q.deal_id IS NOT NULL AND NOT can_read_deal(q.deal_id) THEN
        RAISE EXCEPTION 'review_queue deal is not readable';
    END IF;

    IF q.subject_table = 'derived_knowledge' THEN
        SELECT to_jsonb(k) INTO v_before FROM derived_knowledge k WHERE id = q.subject_id::uuid FOR UPDATE;
        IF v_before IS NULL THEN RAISE EXCEPTION 'knowledge item not found'; END IF;
        IF p_decision = 'confirmed' THEN
            IF EXISTS (
                SELECT 1 FROM jsonb_array_elements_text(q.payload->'document_ids') AS d(id_text)
                WHERE NOT EXISTS (
                    SELECT 1 FROM document doc
                    WHERE doc.id = d.id_text::uuid
                      AND (is_admin_user() OR EXISTS (
                          SELECT 1 FROM document_acl a WHERE a.document_id = doc.id AND a.user_id = v_actor AND a.can_read
                      ))
                )
            ) THEN
                RAISE EXCEPTION 'learning evidence document missing or unreadable';
            END IF;
            UPDATE derived_knowledge SET status = 'active', confirmed_by = v_actor, confirmed_at = now()
            WHERE id = q.subject_id::uuid;
            UPDATE review_queue SET status = 'confirmed', resolved_at = now() WHERE id = p_queue_id;
        ELSE
            UPDATE derived_knowledge SET status = 'rejected', confirmed_by = v_actor, confirmed_at = now()
            WHERE id = q.subject_id::uuid;
            UPDATE review_queue SET status = 'rejected', resolved_at = now() WHERE id = p_queue_id;
        END IF;
        INSERT INTO audit_event (actor_id, action, subject_table, subject_id, before_state, after_state, evidence_ids)
        VALUES (v_actor, p_decision, 'derived_knowledge', q.subject_id, v_before,
                jsonb_build_object('status', CASE WHEN p_decision='confirmed' THEN 'active' ELSE 'rejected' END),
                COALESCE(q.payload->'document_ids', '[]'::jsonb))
        RETURNING id INTO v_audit_id;
        RETURN v_audit_id;
    END IF;

    v_field := q.payload->>'field';
    v_value := q.payload->>'proposed_value';

    IF p_decision = 'confirmed' THEN
        IF q.source_span_id IS NOT NULL AND p_source_span_id IS DISTINCT FROM q.source_span_id THEN
            RAISE EXCEPTION 'source_span_id must match the queued evidence';
        END IF;
        IF p_source_span_id IS NULL OR NOT can_read_span(p_source_span_id) THEN
            RAISE EXCEPTION 'confirmed fact requires a readable existing source_span_id';
        END IF;
        SELECT quote, document_id, verification_status INTO v_quote, v_doc, v_verification
        FROM source_span WHERE id = p_source_span_id;
        IF v_verification <> 'verified' THEN
            RAISE EXCEPTION 'source span is not verified';
        END IF;
        IF q.payload ? 'document_id' THEN
            IF coalesce(q.payload->>'document_id', '') = '' OR v_doc::text <> q.payload->>'document_id' THEN
                RAISE EXCEPTION 'source span document does not match queue evidence';
            END IF;
        END IF;
        IF q.source_span_id IS NULL AND NOT (q.payload ? 'document_id') THEN
            RAISE EXCEPTION 'confirmed fact requires queued evidence binding (source_span_id or document_id)';
        END IF;
        IF v_field = 'review_state' THEN
            v_value := 'confirmed';
        END IF;
        IF q.subject_table = 'person_company_role' AND v_field IN ('role','review_state') THEN
            SELECT to_jsonb(r), r.source_span_id INTO v_before, v_existing_span
            FROM person_company_role r WHERE id = q.subject_id::bigint FOR UPDATE;
            IF v_before IS NULL OR NOT can_read_span(v_existing_span) THEN RAISE EXCEPTION 'subject not found or unreadable'; END IF;
            IF v_field = 'role' AND NOT span_supports_value(v_quote, v_value) THEN
                RAISE EXCEPTION 'source quote does not contain proposed role';
            END IF;
            IF v_field = 'role' THEN
                UPDATE person_company_role SET role = v_value, review_state = 'confirmed', confirmed_by = v_actor, confirmed_at = now(), source_span_id = p_source_span_id WHERE id = q.subject_id::bigint;
            ELSE
                UPDATE person_company_role SET review_state = 'confirmed', confirmed_by = v_actor, confirmed_at = now(), source_span_id = p_source_span_id WHERE id = q.subject_id::bigint;
            END IF;
        ELSIF q.subject_table = 'deal_company_role' AND v_field IN ('role','review_state') THEN
            SELECT to_jsonb(r), r.source_span_id, r.deal_id INTO v_before, v_existing_span, v_existing_deal
            FROM deal_company_role r WHERE id = q.subject_id::bigint FOR UPDATE;
            IF v_before IS NULL OR NOT can_read_span(v_existing_span) OR NOT can_read_deal(v_existing_deal) THEN
                RAISE EXCEPTION 'subject not found or unreadable';
            END IF;
            IF v_field = 'role' AND NOT span_supports_value(v_quote, v_value) THEN
                RAISE EXCEPTION 'source quote does not contain proposed role';
            END IF;
            IF v_field = 'role' THEN
                UPDATE deal_company_role SET role = v_value, review_state = 'confirmed', confirmed_by = v_actor, confirmed_at = now(), source_span_id = p_source_span_id WHERE id = q.subject_id::bigint;
            ELSE
                UPDATE deal_company_role SET review_state = 'confirmed', confirmed_by = v_actor, confirmed_at = now(), source_span_id = p_source_span_id WHERE id = q.subject_id::bigint;
            END IF;
        ELSIF q.subject_table = 'metric_observation' AND v_field IN ('value_numeric','unit','review_state') THEN
            SELECT to_jsonb(r), r.source_span_id, r.deal_id, r.fund_id INTO v_before, v_existing_span, v_existing_deal, v_existing_fund
            FROM metric_observation r WHERE id = q.subject_id::bigint FOR UPDATE;
            IF v_before IS NULL OR NOT can_read_span(v_existing_span)
               OR (v_existing_deal IS NOT NULL AND NOT can_read_deal(v_existing_deal))
               OR (v_existing_fund IS NOT NULL AND NOT can_read_fund(v_existing_fund)) THEN
                RAISE EXCEPTION 'subject not found or unreadable';
            END IF;
            IF v_field = 'unit' AND NOT span_supports_value(v_quote, v_value) THEN
                RAISE EXCEPTION 'source quote does not contain proposed unit';
            END IF;
            IF v_field = 'value_numeric' AND NOT span_supports_numeric(v_quote, v_value) THEN
                RAISE EXCEPTION 'source quote does not support proposed numeric value';
            END IF;
            IF v_field = 'value_numeric' THEN
                UPDATE metric_observation SET value_numeric = v_value::numeric, verified = true, review_state = 'confirmed', confirmed_by = v_actor, confirmed_at = now(), source_span_id = p_source_span_id WHERE id = q.subject_id::bigint;
            ELSIF v_field = 'unit' THEN
                UPDATE metric_observation SET unit = v_value, verified = true, review_state = 'confirmed', confirmed_by = v_actor, confirmed_at = now(), source_span_id = p_source_span_id WHERE id = q.subject_id::bigint;
            ELSE
                UPDATE metric_observation SET verified = true, review_state = 'confirmed', confirmed_by = v_actor, confirmed_at = now(), source_span_id = p_source_span_id WHERE id = q.subject_id::bigint;
            END IF;
        ELSIF q.subject_table = 'company' AND v_field = 'canonical_name' THEN
            SELECT to_jsonb(r) INTO v_before FROM company r WHERE id = q.subject_id::uuid FOR UPDATE;
            IF v_before IS NULL THEN RAISE EXCEPTION 'subject not found'; END IF;
            IF NOT span_supports_value(v_quote, v_value) THEN
                RAISE EXCEPTION 'source quote does not contain proposed company name';
            END IF;
            UPDATE company SET canonical_name = v_value WHERE id = q.subject_id::uuid;
        ELSE
            RAISE EXCEPTION 'unsupported subject_table/field: % / %', q.subject_table, v_field;
        END IF;
        UPDATE review_queue SET status = 'confirmed', resolved_at = now() WHERE id = p_queue_id;
    ELSE
        IF q.subject_table = 'person_company_role' THEN
            SELECT to_jsonb(r), r.source_span_id INTO v_before, v_existing_span FROM person_company_role r WHERE id = q.subject_id::bigint FOR UPDATE;
        ELSIF q.subject_table = 'deal_company_role' THEN
            SELECT to_jsonb(r), r.source_span_id, r.deal_id INTO v_before, v_existing_span, v_existing_deal FROM deal_company_role r WHERE id = q.subject_id::bigint FOR UPDATE;
        ELSIF q.subject_table = 'metric_observation' THEN
            SELECT to_jsonb(r), r.source_span_id, r.deal_id, r.fund_id INTO v_before, v_existing_span, v_existing_deal, v_existing_fund FROM metric_observation r WHERE id = q.subject_id::bigint FOR UPDATE;
        ELSIF q.subject_table = 'company' THEN
            SELECT to_jsonb(r), NULL::bigint INTO v_before, v_existing_span FROM company r WHERE id = q.subject_id::uuid FOR UPDATE;
        ELSE
            RAISE EXCEPTION 'unsupported subject_table for rejection: %', q.subject_table;
        END IF;
        IF v_before IS NULL OR (v_existing_span IS NOT NULL AND NOT can_read_span(v_existing_span))
           OR (v_existing_deal IS NOT NULL AND NOT can_read_deal(v_existing_deal))
           OR (v_existing_fund IS NOT NULL AND NOT can_read_fund(v_existing_fund)) THEN
            RAISE EXCEPTION 'subject not found or unreadable';
        END IF;
        IF q.subject_table = 'person_company_role' THEN
            UPDATE person_company_role SET review_state = 'rejected', confirmed_by = v_actor, confirmed_at = now() WHERE id = q.subject_id::bigint;
        ELSIF q.subject_table = 'deal_company_role' THEN
            UPDATE deal_company_role SET review_state = 'rejected', confirmed_by = v_actor, confirmed_at = now() WHERE id = q.subject_id::bigint;
        ELSIF q.subject_table = 'metric_observation' THEN
            UPDATE metric_observation SET review_state = 'rejected', confirmed_by = v_actor, confirmed_at = now() WHERE id = q.subject_id::bigint;
        END IF;
        UPDATE review_queue SET status = 'rejected', resolved_at = now() WHERE id = p_queue_id;
    END IF;

    INSERT INTO audit_event (actor_id, action, subject_table, subject_id, before_state, after_state, evidence_ids)
    VALUES (v_actor, p_decision, q.subject_table, q.subject_id, v_before,
            jsonb_build_object('queue_id', q.id, 'field', v_field, 'value', v_value, 'source_span_id', p_source_span_id),
            CASE WHEN p_source_span_id IS NULL THEN '[]'::jsonb ELSE to_jsonb(ARRAY[p_source_span_id]) END)
    RETURNING id INTO v_audit_id;
    RETURN v_audit_id;
END;
$$;

CREATE OR REPLACE FUNCTION set_source_span_verification(
    p_span_id bigint,
    p_status  text
) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_actor uuid := app_user_id();
    v_role text;
    v_before text;
    v_audit bigint;
BEGIN
    SELECT role INTO v_role FROM app_user WHERE id = v_actor;
    IF v_role NOT IN ('reviewer','admin') THEN RAISE EXCEPTION 'reviewer or admin role required'; END IF;
    IF p_status NOT IN ('verified','mismatch','unverified') THEN RAISE EXCEPTION 'invalid verification status'; END IF;
    IF NOT can_read_span(p_span_id) THEN RAISE EXCEPTION 'source span not found or unreadable'; END IF;
    SELECT verification_status INTO v_before FROM source_span WHERE id = p_span_id FOR UPDATE;
    PERFORM set_config('app.span_verify', 'on', true);
    UPDATE source_span SET verification_status = p_status WHERE id = p_span_id;
    INSERT INTO audit_event (actor_id, action, subject_table, subject_id, before_state, after_state)
    VALUES (v_actor, 'verify_source_span', 'source_span', p_span_id::text,
            jsonb_build_object('verification_status', v_before),
            jsonb_build_object('verification_status', p_status))
    RETURNING id INTO v_audit;
    RETURN v_audit;
END;
$$;

-- Merge two entities, record snapshots and FK updates, and allow exact reversal.
CREATE OR REPLACE FUNCTION merge_validate_evidence(p_evidence jsonb) RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_span_id bigint;
    v_raw text;
    v_ids bigint[] := ARRAY[]::bigint[];
BEGIN
    IF p_evidence IS NULL OR jsonb_typeof(p_evidence) <> 'object' OR p_evidence = '{}'::jsonb THEN
        RAISE EXCEPTION 'merge evidence must be a non-empty JSON object';
    END IF;
    IF p_evidence ? 'source_span_ids' AND jsonb_typeof(p_evidence->'source_span_ids') = 'array' THEN
        SELECT array_agg(value::bigint) INTO v_ids
        FROM jsonb_array_elements_text(p_evidence->'source_span_ids');
    END IF;
    IF p_evidence ? 'source_span_id' THEN
        v_raw := p_evidence->>'source_span_id';
        IF v_raw IS NULL OR v_raw !~ '^[0-9]+$' THEN
            RAISE EXCEPTION 'merge evidence source_span_id must be a positive integer';
        END IF;
        v_ids := v_ids || v_raw::bigint;
    END IF;
    IF coalesce(array_length(v_ids, 1), 0) = 0 THEN
        RAISE EXCEPTION 'merge evidence requires a real source_span_id';
    END IF;
    FOREACH v_span_id IN ARRAY v_ids LOOP
        IF NOT EXISTS (SELECT 1 FROM source_span s WHERE s.id = v_span_id) THEN
            RAISE EXCEPTION 'merge evidence source span % does not exist', v_span_id;
        END IF;
        IF NOT can_read_span(v_span_id) THEN
            RAISE EXCEPTION 'merge evidence source span % is not readable', v_span_id;
        END IF;
    END LOOP;
END;
$$;

CREATE OR REPLACE FUNCTION merge_apply_fk(
    p_table text,
    p_col text,
    p_kept_id uuid,
    p_merged_id uuid,
    p_conflict_cols text[],
    p_key_col text DEFAULT 'id'
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_deleted jsonb := '[]'::jsonb;
    v_moved jsonb := '[]'::jsonb;
    v_other text[];
    v_cond text;
BEGIN
    IF p_key_col NOT IN ('id', 'user_id') THEN
        RAISE EXCEPTION 'merge_apply_fk key column not allowlisted: %', p_key_col;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM (VALUES
            ('person_company_role','person_id'),
            ('person_company_role','company_id'),
            ('deal_company_role','deal_id'),
            ('deal_company_role','company_id'),
            ('fund_investment','company_id'),
            ('fund_investment','fund_id'),
            ('fund_investment','deal_id'),
            ('entity_attribute','person_id'),
            ('entity_attribute','company_id'),
            ('entity_attribute','fund_id'),
            ('entity_attribute','deal_id'),
            ('entity_alias','person_id'),
            ('entity_alias','company_id'),
            ('entity_alias','fund_id'),
            ('entity_alias','deal_id'),
            ('metric_observation','person_id'),
            ('metric_observation','company_id'),
            ('metric_observation','fund_id'),
            ('metric_observation','deal_id'),
            ('company_industry','company_id'),
            ('mention','person_id'),
            ('mention','company_id'),
            ('mention','fund_id'),
            ('mention','deal_id'),
            ('fund_acl','fund_id'),
            ('deal_acl','deal_id'),
            ('review_queue','deal_id')
        ) AS allowed(tbl, col)
        WHERE allowed.tbl = p_table AND allowed.col = p_col
    ) THEN
        RAISE EXCEPTION 'merge_apply_fk table/column not allowlisted: %.%', p_table, p_col;
    END IF;
    IF p_conflict_cols IS NOT NULL AND array_length(p_conflict_cols, 1) > 0 THEN
        SELECT array_agg(c) INTO v_other FROM unnest(p_conflict_cols) AS c WHERE c <> p_col;
        IF v_other IS NOT NULL AND array_length(v_other, 1) > 0 THEN
            SELECT string_agg(format('k.%I = m.%I', c, c), ' AND ') INTO v_cond FROM unnest(v_other) AS c;
            EXECUTE format(
                'WITH del AS (DELETE FROM %I m WHERE m.%I = $2 AND EXISTS (SELECT 1 FROM %I k WHERE k.%I = $1 AND %s) RETURNING to_jsonb(m) AS j) SELECT COALESCE(jsonb_agg(j), ''[]''::jsonb) FROM del',
                p_table, p_col, p_table, p_col, v_cond
            ) INTO v_deleted USING p_kept_id, p_merged_id;
        END IF;
    END IF;
    IF p_key_col = 'id' THEN
        EXECUTE format(
            'WITH mv AS (UPDATE %I SET %I = $1 WHERE %I = $2 RETURNING id) SELECT COALESCE(jsonb_agg(id), ''[]''::jsonb) FROM mv',
            p_table, p_col, p_col
        ) INTO v_moved USING p_kept_id, p_merged_id;
    ELSE
        EXECUTE format(
            'WITH mv AS (UPDATE %I SET %I = $1 WHERE %I = $2 RETURNING %I AS key_val) SELECT COALESCE(jsonb_agg(key_val), ''[]''::jsonb) FROM mv',
            p_table, p_col, p_col, p_key_col
        ) INTO v_moved USING p_kept_id, p_merged_id;
    END IF;
    IF jsonb_array_length(v_moved) = 0 AND jsonb_array_length(v_deleted) = 0 THEN
        RETURN NULL;
    END IF;
    RETURN jsonb_build_object(
        'table', p_table,
        'column', p_col,
        'key_column', p_key_col,
        'moved_keys', v_moved,
        'deleted_rows', v_deleted
    );
END;
$$;

CREATE OR REPLACE FUNCTION merge_entities(
    p_entity_type text,
    p_kept_id     uuid,
    p_merged_id   uuid,
    p_method      text,
    p_score       real,
    p_evidence    jsonb
) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_actor uuid := app_user_id();
    v_role text;
    v_table text;
    v_kept jsonb;
    v_merged jsonb;
    v_updates jsonb := '[]'::jsonb;
    v_edge_updates jsonb := '[]'::jsonb;
    v_plan jsonb;
    v_edge entity_edge%ROWTYPE;
    v_new_src_id uuid;
    v_new_dst_id uuid;
    v_dummy integer;
    v_merge_id bigint;
BEGIN
    SELECT role INTO v_role FROM app_user WHERE id = v_actor;
    IF v_role NOT IN ('reviewer','admin') THEN RAISE EXCEPTION 'reviewer or admin role required'; END IF;
    IF p_entity_type NOT IN ('person','company','fund','deal') THEN RAISE EXCEPTION 'invalid entity_type'; END IF;
    IF p_kept_id = p_merged_id THEN RAISE EXCEPTION 'kept_id and merged_id must differ'; END IF;
    IF p_method IS NULL OR length(trim(p_method)) = 0 THEN RAISE EXCEPTION 'merge method required'; END IF;
    IF p_score IS NULL OR p_score < 0 OR p_score > 1 THEN RAISE EXCEPTION 'merge score must be in [0,1]'; END IF;
    PERFORM merge_validate_evidence(p_evidence);
    IF p_entity_type = 'fund' THEN
        IF NOT can_read_fund(p_kept_id) OR NOT can_read_fund(p_merged_id) THEN
            RAISE EXCEPTION 'both funds must be readable';
        END IF;
    ELSIF p_entity_type = 'deal' THEN
        IF NOT can_read_deal(p_kept_id) OR NOT can_read_deal(p_merged_id) THEN
            RAISE EXCEPTION 'both deals must be readable';
        END IF;
    END IF;
    v_table := p_entity_type;
    IF p_kept_id < p_merged_id THEN
        EXECUTE format('SELECT 1 FROM %I WHERE id = $1 FOR UPDATE', v_table) INTO v_dummy USING p_kept_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'both entities must exist'; END IF;
        EXECUTE format('SELECT 1 FROM %I WHERE id = $1 FOR UPDATE', v_table) INTO v_dummy USING p_merged_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'both entities must exist'; END IF;
    ELSE
        EXECUTE format('SELECT 1 FROM %I WHERE id = $1 FOR UPDATE', v_table) INTO v_dummy USING p_merged_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'both entities must exist'; END IF;
        EXECUTE format('SELECT 1 FROM %I WHERE id = $1 FOR UPDATE', v_table) INTO v_dummy USING p_kept_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'both entities must exist'; END IF;
    END IF;
    EXECUTE format('SELECT to_jsonb(t) FROM %I t WHERE id = $1', v_table) INTO v_kept USING p_kept_id;
    EXECUTE format('SELECT to_jsonb(t) FROM %I t WHERE id = $1', v_table) INTO v_merged USING p_merged_id;

    IF p_entity_type = 'person' THEN
        v_plan := merge_apply_fk('person_company_role','person_id',p_kept_id,p_merged_id,ARRAY['person_id','company_id','role','source_span_id']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_attribute','person_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_alias','person_id',p_kept_id,p_merged_id,ARRAY['person_id','normalized_alias']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('mention','person_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('metric_observation','person_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
    ELSIF p_entity_type = 'company' THEN
        v_plan := merge_apply_fk('person_company_role','company_id',p_kept_id,p_merged_id,ARRAY['company_id','person_id','role','source_span_id']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('deal_company_role','company_id',p_kept_id,p_merged_id,ARRAY['company_id','deal_id','role','source_span_id']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('fund_investment','company_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_attribute','company_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_alias','company_id',p_kept_id,p_merged_id,ARRAY['company_id','normalized_alias']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('metric_observation','company_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('company_industry','company_id',p_kept_id,p_merged_id,ARRAY['company_id','industry_id','source_span_id']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('mention','company_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
    ELSIF p_entity_type = 'fund' THEN
        v_plan := merge_apply_fk('fund_investment','fund_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('metric_observation','fund_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_attribute','fund_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_alias','fund_id',p_kept_id,p_merged_id,ARRAY['fund_id','normalized_alias']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('fund_acl','fund_id',p_kept_id,p_merged_id,ARRAY['fund_id','user_id'],'user_id');
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('mention','fund_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
    ELSE
        v_plan := merge_apply_fk('deal_company_role','deal_id',p_kept_id,p_merged_id,ARRAY['deal_id','company_id','role','source_span_id']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('fund_investment','deal_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_attribute','deal_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('entity_alias','deal_id',p_kept_id,p_merged_id,ARRAY['deal_id','normalized_alias']);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('metric_observation','deal_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('deal_acl','deal_id',p_kept_id,p_merged_id,ARRAY['deal_id','user_id'],'user_id');
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('mention','deal_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
        v_plan := merge_apply_fk('review_queue','deal_id',p_kept_id,p_merged_id,NULL);
        IF v_plan IS NOT NULL THEN v_updates := v_updates || jsonb_build_array(v_plan); END IF;
    END IF;

    SELECT COALESCE(jsonb_agg(to_jsonb(e)), '[]'::jsonb) INTO v_edge_updates
    FROM entity_edge e
    WHERE (e.src_type = p_entity_type AND e.src_id = p_merged_id)
       OR (e.dst_type = p_entity_type AND e.dst_id = p_merged_id);
    FOR v_edge IN
        SELECT * FROM entity_edge e
        WHERE (e.src_type = p_entity_type AND e.src_id = p_merged_id)
           OR (e.dst_type = p_entity_type AND e.dst_id = p_merged_id)
    LOOP
        v_new_src_id := CASE WHEN v_edge.src_type = p_entity_type AND v_edge.src_id = p_merged_id THEN p_kept_id ELSE v_edge.src_id END;
        v_new_dst_id := CASE WHEN v_edge.dst_type = p_entity_type AND v_edge.dst_id = p_merged_id THEN p_kept_id ELSE v_edge.dst_id END;
        IF EXISTS (
            SELECT 1 FROM entity_edge k
            WHERE k.id <> v_edge.id
              AND k.src_type = v_edge.src_type AND k.src_id = v_new_src_id
              AND k.dst_type = v_edge.dst_type AND k.dst_id = v_new_dst_id
              AND k.edge_kind = v_edge.edge_kind AND k.algorithm = v_edge.algorithm
        ) THEN
            DELETE FROM entity_edge WHERE id = v_edge.id;
        ELSE
            UPDATE entity_edge SET src_id = v_new_src_id, dst_id = v_new_dst_id WHERE id = v_edge.id;
        END IF;
    END LOOP;

    INSERT INTO entity_merge_log (
        entity_type, kept_id, merged_id, kept_snapshot, merged_snapshot,
        fk_updates, edge_updates, method, score, evidence, reviewed_by, reviewed_at
    ) VALUES (
        p_entity_type, p_kept_id, p_merged_id, v_kept, v_merged,
        v_updates, v_edge_updates, p_method, p_score, p_evidence, v_actor, now()
    ) RETURNING id INTO v_merge_id;
    EXECUTE format('DELETE FROM %I WHERE id = $1', v_table) USING p_merged_id;
    INSERT INTO audit_event (actor_id, action, subject_table, subject_id, before_state, after_state, evidence_ids)
    VALUES (v_actor, 'merged_entities', 'entity_merge_log', v_merge_id::text,
            jsonb_build_object('kept', v_kept, 'merged', v_merged),
            jsonb_build_object('kept_id', p_kept_id, 'merged_id', p_merged_id, 'fk_updates', v_updates, 'edge_updates', v_edge_updates),
            p_evidence);
    RETURN v_merge_id;
END;
$$;

CREATE OR REPLACE FUNCTION reverse_entity_merge(
    p_merge_id bigint,
    p_reason text
) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    m entity_merge_log%ROWTYPE;
    v_actor uuid := app_user_id();
    v_role text;
    v_table text;
    v_update jsonb;
    v_audit bigint;
BEGIN
    SELECT role INTO v_role FROM app_user WHERE id = v_actor;
    IF v_role NOT IN ('reviewer','admin') THEN RAISE EXCEPTION 'reviewer or admin role required'; END IF;
    SELECT * INTO m FROM entity_merge_log WHERE id = p_merge_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'merge not found'; END IF;
    IF m.reversed_at IS NOT NULL THEN RAISE EXCEPTION 'merge already reversed'; END IF;
    IF p_reason IS NULL OR length(trim(p_reason)) = 0 THEN RAISE EXCEPTION 'reverse reason required'; END IF;
    PERFORM merge_validate_evidence(m.evidence);
    IF m.entity_type = 'fund' AND NOT can_read_fund(m.kept_id) THEN
        RAISE EXCEPTION 'fund is not readable';
    ELSIF m.entity_type = 'deal' AND NOT can_read_deal(m.kept_id) THEN
        RAISE EXCEPTION 'deal is not readable';
    END IF;
    v_table := m.entity_type;
    IF entity_exists(m.entity_type, m.merged_id) THEN
        RAISE EXCEPTION 'merged entity already exists';
    END IF;
    EXECUTE format('INSERT INTO %I SELECT * FROM jsonb_populate_record(NULL::%I, $1)', v_table, v_table)
    USING m.merged_snapshot;
    FOR v_update IN SELECT value FROM jsonb_array_elements(m.fk_updates) LOOP
        IF jsonb_array_length(COALESCE(v_update->'moved_keys', '[]'::jsonb)) > 0 THEN
            IF v_update->>'key_column' = 'id' THEN
                EXECUTE format(
                    'UPDATE %I SET %I = $1 WHERE %I = $3 AND id IN (SELECT jsonb_array_elements_text($2)::bigint)',
                    v_update->>'table', v_update->>'column', v_update->>'column'
                ) USING m.merged_id, v_update->'moved_keys', m.kept_id;
            ELSE
                EXECUTE format(
                    'UPDATE %I SET %I = $1 WHERE %I = $3 AND %I IN (SELECT jsonb_array_elements_text($2)::uuid)',
                    v_update->>'table', v_update->>'column', v_update->>'column', v_update->>'key_column'
                ) USING m.merged_id, v_update->'moved_keys', m.kept_id;
            END IF;
        END IF;
        IF jsonb_array_length(COALESCE(v_update->'deleted_rows', '[]'::jsonb)) > 0 THEN
            EXECUTE format(
                'INSERT INTO %I SELECT * FROM jsonb_populate_recordset(NULL::%I, $1)',
                v_update->>'table', v_update->>'table'
            ) USING v_update->'deleted_rows';
        END IF;
    END LOOP;
    IF jsonb_array_length(m.edge_updates) > 0 THEN
        DELETE FROM entity_edge
        WHERE id IN (SELECT (e->>'id')::bigint FROM jsonb_array_elements(m.edge_updates) e);
        INSERT INTO entity_edge
        SELECT * FROM jsonb_populate_recordset(NULL::entity_edge, m.edge_updates);
    END IF;
    UPDATE entity_merge_log
    SET reversed_at = now(), reverse_reason = p_reason, reviewed_by = v_actor, reviewed_at = now()
    WHERE id = p_merge_id;
    INSERT INTO audit_event (actor_id, action, subject_table, subject_id, before_state, after_state)
    VALUES (v_actor, 'reversed_merge', 'entity_merge_log', p_merge_id::text, to_jsonb(m),
            jsonb_build_object('reversed_at', now(), 'reason', p_reason))
    RETURNING id INTO v_audit;
    RETURN v_audit;
END;
$$;

-- Management functions are not executable by PUBLIC.
REVOKE ALL ON FUNCTION propose_learning(text, text, uuid[]) FROM PUBLIC;
REVOKE ALL ON FUNCTION confirm_review_item(bigint, text, bigint) FROM PUBLIC;
REVOKE ALL ON FUNCTION merge_entities(text, uuid, uuid, text, real, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION reverse_entity_merge(bigint, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION set_source_span_verification(bigint, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION merge_validate_evidence(jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION merge_apply_fk(text, text, uuid, uuid, text[], text) FROM PUBLIC;
REVOKE ALL ON FUNCTION app_user_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION is_admin_user() FROM PUBLIC;
REVOKE ALL ON FUNCTION can_read_span(bigint) FROM PUBLIC;
REVOKE ALL ON FUNCTION can_read_document(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION can_read_fund(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION can_read_deal(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION can_read_knowledge(uuid) FROM PUBLIC;

-- Non-owner application roles and least-privilege grants live in templates/roles.sql.
-- Apply this schema first, then templates/roles.sql as a BYPASSRLS migration role.
