# Independent Review A2 — growing-research-wiki (Revision 3 — Final)

**Reviewer:** fresh independent review; did not read `review-a.md` or `review-b.md`.
**Date:** 2026-12-12 (revision 3)
**Target:** `C:\Git-repo-my\个人成长\growing-knowledge-base-BV1DoLR62Eqh\skill\growing-research-wiki`
**Version:** 1.0.0 (MIT)
**Environment:** Windows 10 10.0.19045, Python 3.13.12 (Anaconda, 64-bit), PowerShell.
**Revision note:** Re-ran after the directory-citation fix. `raw_reference` now requires `is_file()` and returns `not-file`; citations emit `not-file-source`; URL citations are preserved as valid evidence. The P1 class is closed. No P0/P1 remains.

---

## 1. Final baseline

| Command | Exit | Result |
|---|---:|---|
| `python scripts\validate_package.py` | 0 | `{"problems": [], "ok": true}` |
| `python scripts\selftest.py` | 0 | 21 PASS checks, then `ALL PASS` |
| `python scripts\example.py` | 0 | init, inventory, audit succeed |

The self-test now includes `directory-citation`, `url-citation`, `placeholder-citation`, `anchored-citation`, and `duplicate-stem` alongside structure, drift, BOM, HTML, index-substring, space-path, containment, summary, and malformed-init checks.

---

## 2. P1 closure (verified)

All cases use two linked, indexed pages, so `orphan-page` cannot mask the result.

| Case | Exit | Finding |
|---|---:|---|
| `^[raw/papers]`, `sources: []` | 1 | `not-file-source` + `missing-provenance` |
| `^[raw/]`, `sources: []` | 1 | `not-file-source` + `missing-provenance` |
| `^[raw/papers/.]`, `sources: []` | 1 | `not-file-source` + `missing-provenance` |
| `^[raw/papers/fake.pdf]` where `fake.pdf` is a directory | 1 | `not-file-source` + `missing-provenance` |
| `sources: [raw/papers]`, no citation | 1 | `missing-provenance` |
| `^[todo]`, `sources: []` | 1 | `placeholder-provenance` + `missing-provenance` |
| `^[see above]` | 1 | `invalid-provenance` |
| `^[raw\papers\nope.pdf]` | 1 | `invalid-provenance` |
| `^[raw/papers/nope.pdf]` | 1 | `missing-raw-source` + `missing-provenance` |
| `^[https://example.org/a]`, `sources: []` | 0 | zero findings |
| `^[https://example.org/a#sec]` | 0 | zero findings |
| `sources: [https://example.org/a]`, no citation | 0 | zero findings |
| `^[raw/papers/b.pdf]` (real file) | 0 | zero findings |
| `^[raw/papers/b.pdf#p3]` | 0 | zero findings |
| `^[raw/papers/b.pdf p.3]` | 0 | zero findings |

The directory false green is closed: a directory, a directory with a file-like name, and a directory source all exit 1. URL evidence is accepted again, including a URL with a fragment, while non-URL prose remains blocked. The previous placeholder/nonexistent/backslash vectors remain closed.

---

## 3. Required probes (final)

| # | Required probe | Evidence | Verdict |
|---:|---|---|---|
| 1 | Markdown source hash drift | C1b exit 1 + `source-hash-mismatch`; D2b BOM + CRLF exit 1 | defended |
| 2 | UTF-8 BOM sidecar drift | C3a exit 0; C3b exit 1 + `source-hash-mismatch` | defended |
| 3 | HTML token scanning | C4a/C4b exit 1 + `secret-pattern`; token not printed; uppercase `.HTML` caught | defended |
| 4 | Index substring false pass | probe7: substring exit 1 + `missing-index-entry`; exact exit 0 | defended |
| 5 | Paths with spaces | C6 exit 0 for ASCII-space and Chinese filenames | defended |
| 6 | `raw/../` escape | C7a/C7b exit 1; junction escape C21 exit 1 + `outside-raw-source` | defended |
| 7 | Duplicate page stems | probe7 exit 1 + `duplicate-page-stem` | defended |
| 8 | Malformed init | C9a–C9g match 2/2/2/2/0/1/0; `SCHEMA.md` as directory exit 1 | defended |

Additional verified behavior: `^[raw/papers/b.pdf#p3]` and `^[raw/papers/b.pdf p.3]` exit 0; `^[todo]`, `^[see above]`, and nonexistent paths exit 1; URL citations exit 0.

---

## 4. Remaining P0/P1

- **P0:** none.
- **P1:** none.
- The previous P1 class is closed: placeholders, prose, backslashes, nonexistent paths, and directories no longer satisfy provenance; URL citations are valid evidence.

No remaining P0 or P1 was found in the current package.

---

## 5. Scores

| Dimension | Score | Rationale |
|---|---:|---|
| Contract | 9.0 | Placeholder, directory, and URL provenance now match the documented contract; index documentation matches exact-slug behavior; audit.md states page-level rather than paragraph-level verification. |
| Executability | 9.5 | Validator 0; self-test 0 with 21 checks; example 0. Required probes all defended; spaces, Chinese paths, anchors, directory rejection, URL evidence, inventory statuses, and read-only behavior verified on Windows/Python 3.13. |
| Resistance | 9.0 | All eight required adversarial classes are defended, plus directory citations, directory-shaped filenames, URL citations, anchors, and junction escape. No false-green provenance vector remains. |
| Recoverability | 9.0 | Init is non-destructive with dry-run and conflict codes; audit and inventory are read-only; repair order and approval gates are documented. |
| Boundaries | 9.0 | Raw-as-evidence, human-owned schema, untrusted sources, local-first, and version-sensitive host guidance are clear. Raw immutability remains advisory, as expected for an agent skill. |
| Honesty | 9.0 | Source-map qualifications are candid; index and provenance documentation now match behavior; completion reports require the audit exit code. |
| Cost of misuse | 8.5 | Local Markdown and read-only scripts keep the blast radius low. Minor P2-level polish remains outside this P0/P1 update, so not a perfect score. |

**Mean:** 9.00 / 10.

---

## 6. Verdict

**HIGH.**

Score 9.00 meets the `>= 8.5` threshold, and there are zero P0/P1 findings. The previous P1 class is verified closed. The package is ready for the stated delivery bar.

---

## 7. Limits

- No real PDF extraction, OCR, vision, audio transcription, Obsidian, Hermes, gateway, or external model was exercised; those remain documentation/host layers.
- Probes ran on Windows only; POSIX permission failures were not reproduced.
- `review-a.md` and `review-b.md` were not read; this review is independent.
- No package file was modified. This report is the only file changed.
- Only remaining P0/P1 are reported here, per the request; P2-level polish is out of scope for this revision.

---

## Appendix A — Commands run

```powershell
cd C:\Git-repo-my\个人成长\growing-knowledge-base-BV1DoLR62Eqh\skill\growing-research-wiki
python scripts\validate_package.py        # exit 0
python scripts\selftest.py                # exit 0, 21 PASS, ALL PASS
python scripts\example.py                 # exit 0
```

Independent probe drivers in `%TEMP%\growing-review-a2-probes`:

- `probe.py` — required matrix.
- `probe2.py` — BOM/CRLF, frontmatter-only, inventory statuses, anchors, uppercase HTML.
- `probe6.py` — directory, URL, anchor, and placeholder vectors.
- `probe7.py` — clean index-substring and duplicate-stem controls.
- `probe8.py` — directory-path isolation with empty `sources`.
- `probe9.py` — final directory/URL matrix.

## Appendix B — Final P1 matrix

| Vector | Exit | Result |
|---|---:|---|
| Directory citation `raw/papers` | 1 | blocked (`not-file-source`) |
| Directory root `raw/` | 1 | blocked |
| Directory with dot `raw/papers/.` | 1 | blocked |
| Directory named `fake.pdf` | 1 | blocked |
| Directory in `sources` | 1 | blocked (`missing-provenance`) |
| Placeholder `todo` | 1 | blocked (`placeholder-provenance`) |
| Prose `see above` | 1 | blocked (`invalid-provenance`) |
| Nonexistent backslash path | 1 | blocked (`invalid-provenance`) |
| URL citation | 0 | accepted |
| URL with fragment | 0 | accepted |
| URL in `sources` only | 0 | accepted |
| Real raw file | 0 | accepted |
| Anchored real file | 0 | accepted |
