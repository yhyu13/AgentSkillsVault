# Bundled CLI Contracts

All scripts are standard-library Python and are read-only unless the command is explicitly the initializer. Run commands from the skill directory, or replace `scripts/...` with the absolute skill path.

## Initialize

```powershell
python scripts/init_wiki.py --root <wiki-root> --domain "AI research" --dry-run
python scripts/init_wiki.py --root <wiki-root> --domain "AI research"
```

Behavior:

- resolves the root exactly as supplied;
- creates only missing directories and files;
- refuses to overwrite existing policy or navigation files;
- writes UTC capture date into the initial log;
- exits `0` on success, `1` on conflict, `2` on invalid input.

## Package Validation

```powershell
python scripts/validate_package.py
```

Checks frontmatter, referenced relative paths, and Python syntax. Exit `0` means the package shape is valid; it does not prove behavioral quality.

## Inventory

```powershell
python scripts/inventory_sources.py --root <wiki-root>
python scripts/inventory_sources.py --root <wiki-root> --json
```

Behavior:

- scans `raw/` recursively;
- classifies source, sidecar, and status;
- computes SHA-256 without modifying files;
- reports unsupported extensions and missing sidecars;
- exits `0` when the scan completes, even if items need work;
- exits `2` when the root is invalid.

## Audit

```powershell
python scripts/audit_wiki.py --root <wiki-root>
python scripts/audit_wiki.py --root <wiki-root> --json
```

Behavior:

- performs no writes;
- checks structure, index, links, provenance, hashes, duplicates, log format, and secrets;
- prints findings with severity and path;
- exits `0` for no blocking findings, `1` for blocking findings, `2` for command errors or unreadable inputs;
- warnings do not fail by default; pass `--fail-on-warning` to make them fail.

## Self-Test

```powershell
python scripts/selftest.py
```

The self-test creates an isolated temporary wiki, runs initialization, inventory, a clean audit, and deliberate failure cases. It must exit `0` only when every expected result matches.

## JSON Output

Use `--json` when another tool will consume the result. The JSON contains:

- `root`;
- `generated_at`;
- `summary`;
- `items` or `findings`;
- `exit_code`.

Paths are relative to the wiki root when possible. The scripts do not print secret values.

## Operational Sequence

```powershell
python scripts/init_wiki.py --root <root> --domain "<domain>"
python scripts/inventory_sources.py --root <root> --json
# perform approved ingestion
python scripts/audit_wiki.py --root <root> --json
```

Do not run repair from inside the audit. Review findings, preserve a manifest, apply one repair class, and rerun the audit.

