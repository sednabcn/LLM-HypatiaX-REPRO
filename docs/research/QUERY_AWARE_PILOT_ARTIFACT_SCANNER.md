# Offline pilot novelty artifact scanner

This utility makes the next repository-side novelty screen reproducible on a full
local checkout. It scans every Git-tracked file in the current checkout, records
SHA-256 hashes and sizes, searches candidate-family aliases/formula fragments,
and inspects readable text members inside ZIP, TAR, and GZIP archives.

## Run

From the repository root:

```bash
python scripts/ci/scan_pilot_novelty_artifacts.py \
  --root . \
  --output artifacts/query_aware_pilot_artifact_scan.json
```

Run its unit tests:

```bash
python -m pytest -q tests/test_pilot_novelty_artifact_scan.py
```

The JSON report records the exact scanned paths and hashes, matches with line
numbers and snippets, and explicit skip reasons. It is suitable for attaching
to a review so another person can reproduce the screen against the same commit.

## Scope and limits

- Current checkout and Git-tracked files only. It does not enumerate deleted
  blobs, other branches, unreachable commits, external workflow artifacts, or
  untracked local files.
- ZIP/TAR/GZIP text members are inspected; members over 64 MiB are skipped.
  Binary and undecodable files are reported as skipped, not silently treated
  as clean.
- The patterns are lexical candidate finders. They do not normalize units,
  solve equations, prove equivalence, or establish novelty.
- A zero-hit result is not a novelty certificate. Reviewers must inspect hits
  and candidate formulae, then separately run a formula canonicalization
  protocol with explicit assumptions and domains.

This is a no-provider utility. It does not generate datasets, call models,
run PySR, freeze the pilot manifest, or authorize experiment execution.
