---
name: skill-clean
description: Benign example skill used by selfcheck to prove skill_vet returns PASS on a harmless package.
version: "1.0.0"
---

# Clean Example

This fixture is a benign package used by the test suite. It reads a local JSON file and prints a short summary.

## Steps

1. Run `scripts/summarize.py` with a local file path.
2. Show the output to the user.

## Notes

- No network access, no credential paths, no install hooks.
- The script only reads the file path passed on the command line.
