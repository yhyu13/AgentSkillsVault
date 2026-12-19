# System of Record, Harness, and Operating Loop

## 1. Postgres is the record; graphs are projections

The record stays in Postgres: transactions make an update land completely or
not at all; row-level security lets the deal team and the platform team see
different rows in the same table; and Postgres sits next to dbt, the warehouse,
and BI tools. Models write SQL far more fluently than Cypher.

```text
Postgres
  ├─ entities: person, company, fund, deal
  ├─ relationship join tables with source spans and review state
  ├─ evidence: document, source_span, extraction_run
  └─ governance: review_queue, entity_merge_log, audit log
        │
        ├─ project subgraph in memory → co-occurrence, clustering, communities
        │        └─ write clusters, communities, paths back as rows + evidence
        │
        └─ bounded two-hop traversal stays in SQL with recursive CTEs
```

Use SQL recursive CTEs when the question is "who do we know within two hops?" or
another bounded graph query that Postgres expresses clearly. A graph database
would become a second system of record to keep in sync for questions SQL can
already answer, adding latency and token cost. Use NetworkX or igraph when the
algorithm itself is graph-native: co-occurrence scoring, connected components,
Leiden community splitting, or path analytics.

Every graph result must carry: algorithm, parameters, run id, input edge query,
and source spans. A community without provenance is not a fact.

### Visibility model

| Data | Read policy |
|---|---|
| person, company, industry, entity_edge metadata | Firm-wide directory to authenticated users; no tax IDs. entity_edge evidence JSON must contain only non-sensitive identifiers/derived scores, never raw quotes or restricted deal terms; sensitive evidence stays in ACL-guarded tables. |
| entity_attribute, entity_alias, roles, metrics, company_industry | Source-document ACL (and fund/deal ACL where scoped); aliases are never public arrays |
| fund_investment, fund, deal | Fund/deal ACL plus source-document ACL for evidence rows |
| review_queue | Admin, creator, assignee, or any reviewer for open pooled items |
| derived_knowledge / linked documents | Creator/admin, or active knowledge linked to a readable document |
| audit_event | Admin read only; append-only trigger; written by SECURITY DEFINER functions |

Management functions revoke PUBLIC execute; the MCP group executes only
`propose_learning` and `confirm_review_item`, while merge/reversal and span
verification are granted to a separate reviewer-UI group. Read-only RLS policy helpers have PUBLIC execute revoked in `templates/schema.sql`
and are granted only to the two application groups because policy expressions run
as the querying role. Run `templates/roles.sql` after the schema to create both
non-owner groups and their
least-privilege grants. Each authenticated user connects through a per-user
login role mapped to `app_user.db_role`; identity is derived from `session_user`,
never from a tool argument or caller-settable setting.

```sql
-- Provision one per-user login role (repeat for each app_user):
CREATE ROLE app_user_example LOGIN INHERIT PASSWORD '<secret>';
GRANT mcp_server TO app_user_example;
GRANT ui_reviewer TO app_user_example; -- reviewers only
INSERT INTO app_user (email, role, db_role)
VALUES ('reviewer@example.com', 'reviewer', 'app_user_example');
```

## 2. Schema rules that prevent silent corruption

- Relationships are rows in join tables: dated, sourced, scored, and confirmed.
- Never store a fact without source_span_id (or an explicit structured-system
  source with a system record id).
- confidence is bounded to [0, 1]; review_state distinguishes proposed,
  confirmed, and rejected.
- Confirmed values are not overwritten by a later extraction. Write a proposal
  and a review item instead.
- Merges go to entity_merge_log with method, score, evidence, reviewer, and
  reversed_at. Reversal must be possible without restoring a backup.
- Row-level security restricts which funds, deals, or documents a role can see.
- Audit writes are append-only.

The schema enables and forces row-level security on all protected tables,
includes an append-only audit_event trigger, and ships propose_learning,
confirm_review_item, and reverse_entity_merge functions. The MCP server sets
`session_user` via `app_user.db_role`; reviewer identity is never a tool
argument. The MCP group must be non-owner and must not have UPDATE/DELETE on
audit_event or direct writes on protected fact tables. See templates/schema.sql
and templates/roles.sql at the skill root; apply schema, roles, and smoke tests
on PostgreSQL before production use.

## 3. Scoped MCP tools

Do not expose "run any SQL" to an agent. Expose a few typed tools, each backed by
one bounded query or one reviewable write proposal.

```yaml
read_tools:
  - find_similar_deals(sector, revenue_min_usd, revenue_max_usd, k)
  - who_do_we_know(company_id, max_hops=2, as_of_date?)
  - pipeline_over_time(group_by, start_date, end_date)
  - open_items(deal_id, stage?)
write_proposals:
  - propose_learning(scope, text, document_ids)
  - confirm_field(review_queue_id, decision, source_span_id?)
```

Rules:

1. Default limits are small (for example 50 rows, two hops, five seconds).
2. Every read returns citations: record id, source span, document, page, quote,
   confidence, and review state.
3. Each tool is one SQL query behind a type signature; results are deterministic,
   small, and trace the person who confirmed each row (confirmed_by /
   confirmed_at) plus the source span. New use cases reuse the same tools
   without re-indexing. The server wraps SQL rows into the output envelope and
   enforces a read-only transaction with statement_timeout for reads.
4. Write tools create a proposal or a review-queue item. A person confirms.
5. Tool descriptions state what the tool does not return, so the agent does not
   infer missing coverage.

Agent outputs can take several forms, and each must cite records:

| Output | Example | Evidence requirement |
|---|---|---|
| FLAG | "Customer concentration above the mandate" | Metric rows + source pages |
| TASK | "Request cohort data before IC" | Open item + owner/deal |
| POINTER | "Comparable deal: IC memo, page/cell N" | Document id + page or locator |
| QUESTION | "Has founder dependency been tested?" | Missing-field query + context |
| DRAFT | "Screening memo" | Every claim linked to a record/span |

The read path goes straight to the system of record. The write path goes through
a human-in-the-loop UI. Every write is a proposal a person confirms.

## 4. The vertical harness

The loop is rented; the record is owned.

- **Rented**: the agent loop (Claude, Claude Code, or any MCP client).
- **Built, then**: thin skills such as deal screen, IC prep, LP update, covenant
  watch — each encodes a workflow over the same record.
- **Built, then**: domain MCP servers for deals, people, portfolio, and documents,
  split along permission boundaries so each tool menu stays small.
- **Owned**: the system of record in Postgres with RLS and audit.

Thin skills should compose tools and present cited answers, not copy data into
private prompt memory. If a skill needs a new query, add a typed tool instead of
embedding raw SQL in the prompt.

## 5. The operating loop

Four inputs keep the record current:

1. **Backfill** — the archive, run once (or in reviewed batches).
2. **Nightly batch** — new files and API changes (batch APIs trade a few hours of
   latency for price).
3. **Intake UI** — structure captured at document creation.
4. **Harness writes** — learnings and corrections proposed by agents through
   propose_learning; a person confirms through confirm_review_item.

Every input passes through a confidence router:

```text
High band   → auto-accept + sample QA
Medium band → HITL review (source + edited fields, one-click confirm)
Low band    → re-extract with a stronger parser/model or request missing source
```

Over time, the goal is to extract less from old documents and capture more
structure at creation time. That reduces re-parsing cost and improves freshness.
A tool that is right 70% of the time is effectively 0% usable, which is why
human review is part of the product rather than an afterthought.

## 6. Metrics that matter

Do not report only "documents processed". Track outcome and trust:

- Extraction precision/recall on a labelled canary set per document class.
- Auto-accept rate by field and confidence band.
- Human correction rate and time-to-review.
- Reopened or reversed merge rate.
- Percentage of answers with complete source-span citations.
- Coverage: entities, relationships, and fields populated vs expected.
- Cost per document and cost per confirmed field.
- Freshness: lag between source arrival and record update.

If a metric has no baseline, say so. A pipeline without a canary set cannot tell
whether it is improving.

## 7. Interview-ready questions

When adapting this architecture, answer these before writing extraction code:

1. What are the five entities and where does each live today?
2. Which documents are canonical vs duplicates vs superseded?
3. Which document classes need deep extraction, and which can be skipped?
4. Which fields must be exact, and which can tolerate probabilistic extraction?
5. What is the human review surface and who owns each queue?
6. Which queries must be deterministic SQL, and which need graph computation?
7. What is the rollback path for a bad merge or bad extraction run?
