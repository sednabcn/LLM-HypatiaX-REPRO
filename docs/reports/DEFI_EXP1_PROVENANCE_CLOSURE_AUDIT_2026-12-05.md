# DeFi Exp1 provenance closure audit

**Audit date:** 2026-12-05  
**Scope:** read-only examination of committed experiment indexes, runner source, split utilities, and provenance references. The accompanying code change only corrects newly emitted PCA split metadata and adds an offline contract test.

## Findings

### 1. Historical `exp1` (feature-directed reference): unresolved

The artifact index identifies the historical collection's scientific summary and case/seed CSV, but explicitly records that the exact seed-42 raw result and workflow linkage remain unconfirmed. No runner commit, raw-result hash, or complete configuration identity can safely be assigned to this collection from the inspected evidence.

A separate provenance-shard set points to workflow `45696410523`, commit `270bc69cccabf01f173ff314bde15ae7aa0ad198`, and script SHA-256 `245f0f5647f9e725d8a5372b49a4dd0ca50d826dabe6dd49b02f4717c73fbdc3`. The artifact index warns not to assign those records to another collection until result-file hashes and protocol identity match. They are therefore **not** treated as provenance for historical `exp1`.

**Disposition:** retain the historical collection as provenance-incomplete. Do not infer a source revision from nearby runs or reuse unrelated provenance shards.

### 2. PCA-directed 80/20 collection: run identity partly established

The artifact index identifies:
- Workflow run `46292067701` (workflow run #387, attempt 1).
- Source revision `19cc7e24d4f0eef17927a8a9ee17dba20b8f321e`.
- Runner `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py`.
- Five per-seed worker artifacts for seeds 42, 99, 123, 777, and 2024.

The protocol is PCA on raw, unstandardized feature rows, stable oriented-PC1 ordering, lowest 80% train/highest 20% test. This is transductive split construction; targets do not define the split.

The artifact index also records that the aggregate job was skipped in the original workflow. Do not represent that original workflow as having completed aggregate validation. The separate aggregate-only recovery path is responsible for validating the committed seed files.

### 3. Archived PCA 80/20 metadata: stale nested label

The archived per-case records were documented as having:
- outer record name `pca_80_20_pc1`;
- `test_fraction=0.2`;
- explicit train/test sizes encoding 80/20;
- a stale nested `split_protocol=pca_40_60_pc1` label inherited from an earlier utility path.

The current `pca_directed_split` utility computes a fraction-specific label, but the shared benchmark adapter did not independently enforce the label at its boundary. The code change in this PR now writes the canonical `pca_{train}_{test}_pc1` label into newly generated records based on the requested fraction. It does **not** rewrite archived result files or change historical metrics.

An offline regression assertion now checks both 40/60 and 80/20 labels from the shared adapter.

### 4. Other DeFi collections

The artifact index distinguishes:
- random 40/60 five-seed collection;
- random 80/20 five-seed collection;
- PCA 40/60 five-seed collection;
- PCA 80/20 five-seed collection;
- historical single-artifact PCA reference;
- historical feature-directed `exp1`.

These labels are not interchangeable. In particular, the historical `exp1` raw-run linkage remains unresolved, and provenance for the five-seed random collections is still described as incomplete in the index.

## Required provenance before a collection is called fully reproducible

For each collection and each seed, persist or verify:
1. Workflow run ID and attempt, worker/shard identity, and exact source commit.
2. Runner path plus SHA-256 of the runner and all protocol-defining imported helpers.
3. Dataset identity and SHA-256 of the exact input rows/features/targets.
4. Complete effective configuration, seed, runtime/dependency lock, and relevant environment flags.
5. Per-seed result artifact path, byte-level SHA-256, schema/version, and validation outcome.
6. Split protocol name, requested fractions, realized row counts, row IDs or stable hashes, and split implementation revision.
7. Explicit status for worker completion, artifact validation, and aggregation; these are separate states.

Missing fields must remain null/unknown with a reason. Do not backfill them from a different experiment, infer from filenames, or treat a passing worker step as proof that aggregation passed.

## Scope and safety

- No model training, LLM calls, benchmark execution, workflow dispatch, or result regeneration was performed.
- Historical result files and metrics were not edited.
- The PCA adapter change affects metadata emitted by future runs only; it does not alter split indices or model inputs.
- This audit does not close the historical `exp1` provenance gap. That requires locating and matching the exact archived seed-42 raw result to its workflow artifact and source commit.
