# Historical Exp1 seed-42 provenance disambiguation

**Audit date:** 2026-12-05  
**Scope:** read-only provenance investigation. No experiment was executed and no historical result was changed.

## Question

Can the five-seed `exp1-provenance` workflow be used to close the missing run/source linkage for the historical feature-directed `exp1` seed-42 reference?

## Finding: no — the candidate run is positively identified as a different protocol

The repository's provenance inventory defines historical `exp1` as a single-seed (42), feature-directed 40/60 reference and explicitly leaves its workflow ID, source revision, runner, and hashes unresolved.

The candidate provenance workflow is fully identifiable, but it does not match that protocol:

| Field | Historical `exp1` target | Candidate `exp1-provenance` run |
|---|---|---|
| Seed scope | Seed 42 only | Seeds 42, 99, 123, 777, 2024 |
| Split | Feature-directed 40/60 | Random permutation 80/20 |
| Workflow | Unknown | Run `45696410523`, attempt 1 |
| Source commit | Unknown | `270bc69cccabf01f173ff314bde15ae7aa0ad198` |
| Runner | Unknown | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py` |
| Runner SHA-256 | Unknown | `245f0f5647f9e725d8a5372b49a4dd0ca50d826dabe6dd49b02f4717c73fbdc3` |
| Protocol config SHA-256 | Unknown | `f69d2a8f3b31a64ec3ffa702a35c91599fe5a4eb52d1e4355398a0aaa56edb0d` |
| Repro config SHA-256 | Unknown | `79a855260e7b7a4452cb0f6c3022de5cc45d01b92d2048b738ede3ba79153a2e` |

The candidate run's own per-seed manifests identify experiment ID `exp1-provenance`, all five seeds, 74 cases per seed, and result-file SHA-256 values. The workflow's seed-42 manifest reports result SHA-256 `0ebacc4218505bd1dc4e45837ad9e57931628f2d8722d52896f2f2810c422765`.

The source file at the candidate commit was inspected directly. Its outer splitter is `_random_split_80_20`: it uses a seeded NumPy permutation and holds out `ceil(0.2*n)` rows. It is not the feature-directed 40/60 implementation required by the historical target.

The workflow configuration also describes `exp1-provenance` as an independent five-seed experiment. The fact that seed 42 is included, that all 74 case names recur, or that the run is described in comments as related to Exp1 does not establish raw-result identity. This candidate must not be assigned to historical `exp1`.

## Workflow evidence

Run [45696410523](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/45696410523) has:
- five successful worker jobs (one per seed);
- a successful five-seed aggregation job;
- five retained worker artifacts and one aggregate artifact;
- head commit `270bc69cccabf01f173ff314bde15ae7aa0ad198`.

The artifact ZIP digests are archive-level SHA-256 values and are not interchangeable with the per-result-file SHA-256 recorded inside each seed manifest.

## What remains necessary to close historical `exp1`

The exact historical artifact must be located independently. Closure requires all of the following:

1. Locate the original seed-42 raw result file (not a reconstructed CSV row or a later five-seed aggregate).
2. Recover its producing workflow run ID and attempt from workflow metadata or the original artifact record.
3. Match the raw file's byte-level SHA-256 to a manifest or downloadable workflow artifact entry.
4. Identify the exact source commit and runner file for that run.
5. Verify that the source at that commit implements the feature-directed 40/60 split used by the historical collection.
6. Match the 74 case IDs and relevant result fields against the pinned historical reference; case-name overlap alone is insufficient.
7. Record protocol/config and dataset hashes, or explicitly preserve them as unknown if the original run did not capture them.

Potential search targets include historical workflow-dispatch records for experiment ID `exp1`, older raw-result filenames in repository history, and workflow artifacts whose inner result SHA-256 matches the pinned seed-42 artifact. Do not substitute the unrelated `exp1-provenance` run.

## Closure: exact historical seed-42 source identified

The historical seed-42 Exp1 source is **workflow run `44981019065`**, not the unrelated five-seed `exp1-provenance` run above.

### Source and execution linkage

- Workflow: [run 44981019065](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/44981019065); the run contains successful `Plan - exp1` and `Worker - exp1 shard 0` jobs.
- Run head/source commit: `4db10014cdacb3d7d74d7669d04586b6cfb23cf2`.
- Runner: `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py`.
- Runner Git blob at the source commit: `70c29759341f0becffc085b2cca260c09945e27f`.
- Pinned baseline record: [`docs/EXP1_BASELINE_44981019065.md`](../EXP1_BASELINE_44981019065.md), which independently identifies this as the seed-42 Exp1 run and pins the source and result snapshots.
- Result-only commit: `3250e495f60e9f4aca4fd512b68624e7649dfbd7`; its commit message identifies run `44981019065` and its only changed file is the canonical result JSON.
- Canonical raw result path: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi/hypatiax_defi_benchmark_v3_results.json`.
- Canonical result Git blob: `e71a3b252ccaecf775d33b87b78383a8b0798896`.
- Raw result SHA-256, computed from the file in the retained workflow artifact: `74abc319e4e4a9fc78be1ab046c6f162293c0ab6e2f4204a803976d183e3d9c1`.
- Workflow artifact: ID `14738106391`, name `results-exp1-shard0`; archive SHA-256 `2589b928e78b45d47f3e8c43c8ea9de0932d4b5d4943dd7dbe1e9f0c5cf72460`.

The byte-level linkage is independently checked: the raw JSON extracted from artifact `14738106391` hashes to the SHA-256 above, and its Git blob calculation equals the result commit's recorded blob `e71a3b252ccaecf775d33b87b78383a8b0798896`. The artifact also contains a separate seed-42 convenience JSON; it is not substituted for the canonical raw JSON.

### Protocol verification

The source runner's `_aggressive_split` uses the configured primary feature and the 40th percentile for `split_type="high"`: rows at or below the threshold train, rows above it test. It records an explicit row-index fallback if either partition has fewer than 20 rows.

The canonical raw JSON contains 74 cases, all stamped seed 42. Across all 74 case records, nested split metadata reports:
- `name=aggressive_extrapolation_40_60`;
- `requested_method=primary_feature_percentile`;
- `realized_method=primary_feature_percentile`;
- `quantile_percent=40`;
- `train_size=80`, `test_size=120`;
- `fallback_used=false`.

Thus the archived result is directly consistent with the feature-directed 40/60 target, not a random split or row-index fallback.

### Remaining provenance limits

The run/source/raw-result identity and split protocol are closed. The historical run did not provide a verified run-time SHA-256 for the runner, protocol/configuration files, or dataset inputs in the evidence inspected here. The runner Git blob SHA is recorded instead; protocol/config/data hashes remain explicitly unknown and must not be reconstructed from current files.

The 370-row `exp1-provenance_case_seed_records.csv` and its scientific summaries are five-seed derived records, not the single-seed raw JSON identified above. They remain separate and must not be treated as byte-level identity evidence for historical `exp1`. Workflow `45696410523` remains positively ruled out as the historical source.

## Disposition

**Historical Exp1 seed-42 provenance is closed for workflow, source revision, runner identity (Git blob), canonical raw result identity, and feature-directed 40/60 split protocol.** Run-time protocol/configuration and dataset hashes remain unknown.

No code, benchmark outputs, metrics, or archived files were modified. No training, LLM calls, workflow dispatches, or reruns were performed.
