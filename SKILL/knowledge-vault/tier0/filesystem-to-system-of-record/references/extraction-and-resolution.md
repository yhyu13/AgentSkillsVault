# Extraction and Entity Resolution Field Guide

This file turns the talk's engineering choices into implementable checks. Keep
the specific thresholds visible and measurable; do not copy them blindly to a
different archive without a canary set.

## 1. Deduplication

### Exact duplicates

Hash bytes with SHA-256. Group equal hashes, keep one canonical file, and record
every duplicate path in a quarantine list for owner approval.

```python
import hashlib
from pathlib import Path

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
```

### Near duplicates and superseded versions

The talk pairs hashing with Datasketch MinHash over overlapping five-word
snippets and an LSH index so similar documents become candidates without
all-pairs comparison. Timestamps and names order each cluster into a version
chain. Candidates still need a reviewable score and effective-version decision.

Security and cost rule: drop duplicate content from downstream extraction, but
keep its catalog/audit row. In the source archive, exact duplicates were 25–35%
and superseded versions 25–40%; this is a case report, not a universal rate.

## 2. Classification and routing

Classification decides which files never reach a model and which schema applies.

```python
SKIP_EXTS = {".py", ".js", ".exe", ".bin", ".lock", ".log", ".tmp"}

def route(path: Path, size_bytes: int) -> str:
    if path.suffix.lower() in SKIP_EXTS or size_bytes < 2000:
        return "skip"
    if path.suffix.lower() in {".xlsx", ".xls", ".csv"}:
        return "route_by_sheet_names"
    if "cim" in path.name.lower():
        return "cim_schema"
    return "page_level_triage"
```

Rules from the talk:

- Exclude code, binaries, lock files, logos, empty templates, and large VDR noise.
- Give teasers a light pass; send IC memos, CIMs, models, and decks through a deep schema.
- Choose the schema from class + origin: an internal IC memo carries judgment; a
  CIM carries company and financial facts.
- Rules do most of the work (extension, folder path, filename, sheet names);
  only leftovers go to a cheap model.
- At page level, a small VLM only tags the page (text, scan, table/chart,
  boilerplate) and chooses the parser. Resolve a page into one of a small number
  of classes, not a free-form summary.
- Co-design classes with the fund team; prefer a compact set over fifty to a
  hundred overlapping classes.

## 3. Parse by page — cheap first

```python
import fitz

for page in fitz.open(pdf_path):
    text = page.get_text("text")
    images = page.get_images()
    if len(text) > 500 and not images:
        kind = "text"                 # no model call
    else:
        kind = triage_thumbnail(page.get_pixmap(dpi=72))
        # triage returns: scan | table_chart | boilerplate | text
```

Parser routing:

| Page signal | Route | Typical tool | Cost |
|---|---|---|---|
| Text layer, no images | Text parser | PyMuPDF, pdfplumber | No model |
| Scanned page | OCR | Tesseract, PaddleOCR | CPU |
| Table or chart | VLM on page crop/thumbnail | stronger VLM writes markdown | Tokens |
| Boilerplate, blank, disclaimers | Skip | rule | Free |
| Excel workbook | Cell-by-cell parse | openpyxl (reads formulas + sheet names) | Free |

Do not run a VLM just because a PDF exists. The talk uses page-level triage to
reserve vision tokens for pages where text extraction cannot work.

## 4. Extraction cascade

Route each field, not each document, to the cheapest method that can fill it.

```text
Field need                         Cheapest acceptable source
─────────────────────────────────  ─────────────────────────────────
Structured IDs, amounts, contacts  CRM / iLevel / DealCloud APIs
People, orgs, dates, money         spaCy NER on CPU
Sponsor, lender, covenant          small zero-shot model (GLiNER-style)
Remaining typed fields             schema-constrained LLM
```

Long documents are chunked to roughly 4,000 characters (about 1,000 tokens) with
10% overlap, breaking at paragraphs, then lines, then words. spaCy runs on CPU
and returns the same answer every time; GLiNER finds custom zero-shot labels
such as sponsor, lender, and covenant. Example residual-field pattern from the
slide:

```python
chunks = RecursiveCharacterTextSplitter(
    chunk_size=4000, chunk_overlap=400
).split_text(text)

spacy_tags = spacy_pipeline(chunk, ["PERSON", "ORG", "GPE", "DATE", "MONEY"])
gliner_tags = gliner.predict_entities(
    chunk, ["sponsor", "lender", "covenant"], threshold=0.5
)

todo = unset_fields(schema, spacy_tags, gliner_tags, structured_rows)
reply = client.messages.create(
    model="small-or-strong-as-needed",
    max_tokens=2048,
    messages=[{"role": "user", "content": chunk}],
    tools=[{"name": "record", "input_schema": todo.model_json_schema()}],
    tool_choice={"type": "tool", "name": "record"},
)
```

Every field carries source_page, quote or character span, confidence, and
extraction_run. Low-confidence fields go to human review. Open-ended discovery
can use a relation-extraction model such as REBEL to propose candidates, but
candidates still land in the same join tables.

Use templates/pydantic_models.py at the skill root as the starting contract.

## 5. Entity resolution

### Six steps

1. **Coreference** inside each document: "he" or a shortened name becomes the
   full name. Tools mentioned in the talk include coreferee and fastcoref.
2. **Normalize**: strip suffixes, parse names and addresses, normalize domains,
   LEIs, and tickers. Tools mentioned: cleanco, nameparser, libpostal.
3. **Block**: compare only plausible pairs. Exact keys first: domain, CRM ID,
   and the 20-character LEI. Then pg_trgm matches strings sharing three-letter
   fragments and pgvector handles meaning-based similarity. Blocking is a
   recall/cost trade-off.
4. **Score**: estimate the probability that two records are the same entity.
   Splink can learn field agreement probabilities from your data with expectation
   maximization without a hand-labeled training set, but this is a statistical
   model: validate specification, blocking bias, convergence, and calibration on
   a labelled canary before trusting scores. It compares names with Jaro-Winkler;
   RapidFuzz handles other string comparisons; it runs on DuckDB or Spark.
5. **Cluster**: connected components turn scored pairs into entities, but one weak
   link can chain unrelated records; split oversized clusters with Leiden.
6. **Review**: ambiguous merges go to a person in a HITL UI. Every merge writes
   method, score, evidence, reviewer, and a reversible log entry.

Hard cases to keep in the canary set:

- GS / Goldman Sachs / The Goldman Sachs Group, Inc.
- Two unrelated companies named Vertex
- Fund III vs its co-invest vehicle (Fund II-A, Fund III Co-Invest)
- Same company renamed after an acquisition; parent vs child company

### Co-occurrence graph

Names are ambiguous; neighborhoods are not. Build co-occurrence edges from the
mention table (same document), score overlaps in memory, and use a denominator
that handles rare shared neighbors. The spoken example names three shared
neighbors — Acme Health, Project Falcon, and R. Patel — as 3 of 5 neighbors
(Jaccard 0.6). The slide shows two person nodes sharing them; those extra node
labels are illustrative, not part of the spoken claim.

```python
import networkx as nx

# SQL: SELECT a.company_id AS src, b.company_id AS dst, COUNT(DISTINCT a.document_id) AS weight
#      FROM mention a JOIN mention b ON b.document_id = a.document_id AND a.company_id > b.company_id
#      GROUP BY 1, 2;
G = nx.Graph()
G.add_weighted_edges_from(edges)  # edges from mention co-occurrence
score = next(nx.jaccard_coefficient(G, [(a, b)]))[2]
```

Adamic-Adar is a useful alternative to Jaccard because it gives rare shared
neighbors more weight: sharing an obscure portfolio company means more than
sharing Goldman Sachs. Co-occurrence is evidence, not proof. Store the graph
window, edge source, and denominator with the score so a reviewer can reproduce
it. The score becomes one input to the matcher, and the result goes back to
Postgres as a row.

### Splink-style calibration (illustrative)

The snippet below is illustrative, not a complete production calibration. It
shows multiple blocking rules, two EM passes, persistence of gray-band pairs,
and a separate Leiden refinement step. Tune on a labelled canary; EM alone does
not prove the model is well specified.

```python
settings = SettingsCreator(
    link_type="dedupe_only",
    blocking_rules_to_generate_predictions=[
        block_on("domain"),
        block_on("name_clean", "hq_city"),  # catch records without a domain
    ],
    comparisons=[
        cl.JaroWinklerAtThresholds("name_clean", [0.95, 0.88]),
        cl.ExactMatch("domain"),
        cl.ExactMatch("context_bucket"),  # co-occurrence score, bucketed
    ],
)
linker = Linker(companies, settings, db_api=DuckDBAPI())
linker.training.estimate_u_using_random_sampling(max_pairs=1e6)
linker.training.estimate_parameters_using_expectation_maximisation(block_on("hq_city"))
linker.training.estimate_parameters_using_expectation_maximisation(block_on("name_clean"))
pairs = linker.inference.predict(threshold_match_probability=0.5)

# Persist gray-band candidates for human review; do not discard them.
review_pairs = pairs.filter("match_probability <= 0.95")
# Auto-merge only low-risk, verified fields after canary approval.
clusters = linker.clustering.cluster_pairwise_predictions_at_threshold(
    pairs, threshold_match_probability=0.95
)
# Refine oversized clusters with Leiden/community detection before survivorship.
# Sample auto-merged clusters for QA and log every merge to entity_merge_log.
```

Illustrative routing bands from the slide:

| Probability | Default action |
|---|---|
| > 0.95 | Auto-merge only low-risk, verified fields after canary approval; sample QA |
| 0.50–0.95 | HITL review queue; persist pair + evidence |
| < 0.50 | Keep apart |

High-stakes identity, ownership, or control merges require human confirmation
even above 0.95 unless the owner explicitly authorizes a bounded exception with
canary evidence, sampled QA, and a tested reversal path. After clustering,
survivorship builds the golden record in this order: CRM, then internal
documents, then received CIMs; the newest value wins ties. Every merge is
logged and reversible via reverse_entity_merge.

## 6. Common failure modes

- **All-pairs matching**: explodes at archive scale; block first.
- **Name-only matching**: fails on initials, renames, and shared generic names.
- **Silent auto-merge**: unrecoverable and destroys trust; log and make reversible.
- **Dropping duplicates without a trace**: loses auditability; keep catalog rows.
- **Using a VLM for every page**: pays tokens for clean text.
- **Asking an LLM to produce free text**: impossible to validate; use a typed schema.
- **Treating co-occurrence as truth**: correlated mentions can be wrong; keep evidence.
