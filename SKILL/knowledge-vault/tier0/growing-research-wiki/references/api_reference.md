# JSON Output Reference

`inventory_sources.py` and `audit_wiki.py` support `--json` for machine-readable output.

## Inventory

Top-level fields:

- `root` — resolved wiki root;
- `generated_at` — UTC timestamp;
- `summary.sources` — number of source candidates;
- `summary.status_counts` — counts by status;
- `items` — per-source path, kind, bytes, sha256, sidecar, recorded hash, and status.

Status values: `new`, `extracted`, `ingested`, `drifted`, `missing_hash`, `unsupported`.

## Audit

Top-level fields:

- `root` — resolved wiki root;
- `generated_at` — UTC timestamp;
- `summary.pages` and `summary.raw_files`;
- `summary.findings` — counts by severity;
- `findings` — severity, code, path, message, and optional line;
- `exit_code` — `0` when no blocking findings, `1` when blocking findings exist, `2` for command errors.

The audit never writes to the wiki.
