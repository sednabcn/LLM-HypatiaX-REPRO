# Exp1 artifact index (2026-11-29)

Repository: `sednabcn/LLM-HypatiaX-REPRO`

This index points to canonical candidate artifacts and labels their current role. It is not a claim that every artifact has complete provenance. See [master experiment manifest](./EXP1_MASTER_EXPERIMENT_MANIFEST_2026-11-29.json), [provenance matrix](./EXP1_PROVENANCE_MATRIX_2026-11-29.md), and [paper-section map](./EXP1_PAPER_SECTION_MAP_2026-11-29.md).

## New 80/20 runner characterization

### `exp1_8020_seeds` — random DeFi 80/20
- Summary: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_8020/exp1_8020_seeds_summary.json`
- Split disclosure: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_8020/split_protocol_disclosure.json`
- Raw JSONs: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_8020/hypatiax_defi_benchmark_v3c_8020_results{,_seed99,_seed123,_seed777,_seed2024}.json`
- Runner: `scripts/ci/run_exp1_8020_seeds.sh`; `run_all.sh --step exp1_8020_seeds` and dedicated CI matrix path.
- Status: 5 seeds × 74 cases; 370 validated records, 369 finite hybrid held-out R² values, 0/369 at threshold 0.999999. Predictive threshold only, not symbolic equivalence.

### `exp1_pca_8020_seeds` — PCA-directed DeFi 80/20 (reported alias unresolved)
- Benchmark: `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py`
- Workflow ID: `exp1_pca_8020_seeds`; maps to `exp1_pca_seeds` worker path; output directory configured as `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_pca_8020/`.
- Committed raw outputs: `hypatiax_defi_benchmark_pca_8020_results_seed{42,99,123,777,2024}.json` under `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_pca_8020/`.
- Workflow: run #387 / `46292067701`, attempt 1; source revision `19cc7e24d4f0eef17927a8a9ee17dba20b8f321e`; five worker artifacts retained as `results-exp1_pca_8020_seeds-shard{0..4}`.
- Protocol: raw, unstandardized, transductive PC1; stable oriented ordering; lowest 80% train and highest 20% test; targets do not construct the split.
- `run_all.sh` has no corresponding step; the workflow uses `NEEDS_JULIA=true` and per-seed workers. The five result files are committed and each worker's commit-verification step succeeded.
- Aggregate status: the aggregate job was skipped because the existing condition only matches `experiment == 'exp1_pca'`. A separate aggregate-only recovery validator/workflow path is being added; it will verify archived artifact bytes against committed per-seed files and write run-versioned manifest, summary and disclosure files (suffix `_run46292067701`) without overwriting historical metadata. Do not call the collection aggregate-validated until that recovery passes.
- Metadata caveat: each case has `name=pca_80_20_pc1`, `test_fraction=0.2`, and explicit train/test sizes, but the shared PCA utility leaves a stale nested `split_protocol=pca_40_60_pc1` label. Aggregation must flag this mismatch.
- The label `exp_pca_8929_seeds` is not confirmed as an alias.

## Primary collection artifacts

### `exp1` — historical feature-directed reference
- **Workflow:** [run 44981019065](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/44981019065); successful `Plan - exp1` and `Worker - exp1 shard 0`.
- **Source commit:** `4db10014cdacb3d7d74d7669d04586b6cfb23cf2`.
- **Runner:** `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py`; Git blob `70c29759341f0becffc085b2cca260c09945e27f`.
- **Canonical raw JSON:** `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi/hypatiax_defi_benchmark_v3_results.json`.
- **Result commit:** `3250e495f60e9f4aca4fd512b68624e7649dfbd7`; result Git blob `e71a3b252ccaecf775d33b87b78383a8b0798896`.
- **Raw file SHA-256:** `74abc319e4e4a9fc78be1ab046c6f162293c0ab6e2f4204a803976d183e3d9c1`.
- **Retained artifact:** ID `14738106391` (`results-exp1-shard0`); archive SHA-256 `2589b928e78b45d47f3e8c43c8ea9de0932d4b5d4943dd7dbe1e9f0c5cf72460`.
- **Protocol check:** 74/74 seed-42 records report primary-feature percentile 40/60, 80 train / 120 test, and no row-index fallback.
- **Status:** run, source revision, runner Git blob, canonical raw file, and feature-directed split are linked. Run-time runner SHA-256, protocol/config hash, and dataset hash remain unknown.
- The adjacent `exp1-provenance_case_seed_records.csv` and scientific summaries contain 370 five-seed records and are not the historical single-seed raw artifact; do not use them as identity evidence.

### `exp1_4060_seeds` — random DeFi 40/60
- Summary: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/exp1_4060_seeds_summary.json`
- Split disclosure: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/split_protocol_disclosure.json`
- Raw JSONs: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/hypatiax_defi_benchmark_v3c_4060_results{,_seed99,_seed123,_seed777,_seed2024}.json`
- Per-seed logs: `exp1_4060_seed{42,99,123,777,2024}_run.log` in the same directory.
- Original benchmark workflow: [run #354 / `46021448210`](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46021448210); all five seed workers and the aggregate job succeeded.
- Source revision: `0aff07d03c7332b2451cdc3eb51718bc91d8d27f`; runner Git blob `6299705f855686d295f27c09a3186936d67a478a`.
- Per-seed result commits: seed 42 `c141788e1ee2f17ab5efa6a25a3676404e3effe8`; 99 `248dd95dd4bf14a2f900923713cb7e32b54f0f1c`; 123 `d71dd73fbe73c6c90998c6dd951ea0d43184a5ea`; 777 `9c9374cd7057eb818392f84adc600003e8f63460`; 2024 `27833f1eb6962cda70b0464524834b9b38382a40`. Aggregate commit: `fd199f4a81a4b53ec9dedac2bfc37d843ca487fd`.
- Runtime captured in worker logs: Ubuntu 26.04.1, Python 3.12.16, Julia 1.11.9; requirements/workflow/helper/validator Git blobs are recorded in the master manifest.
- Retrospective component reconstruction completed separately in workflow [#33](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47418635008): 322/322 comparable LLM formula scores and 60/60 ensemble scores reconstructed within 1e-8. Report: `research/reports/exp1-4060-component-reconstruction-2026-12-04.md`.
- Artifact lineage is now traced across three committed generations. Original run #354 outputs are the first-generation blobs pinned above; a second set of five result commits landed 2026-11-27 19:11–19:13 UTC; a third set landed 2026-11-29 04:13–04:15 UTC and its five JSON Git blobs exactly match the current canonical files. All 74 records for every seed differ between adjacent generations, so these are distinct result sets, not metadata-only rewrites. The producing workflow run IDs for generations 2 and 3 are not established by retained commit evidence.
- Do not conflate the current canonical files (generation 3), the original run #354 outputs (generation 1), or retrospective audit input hashes. The master manifest and closure report pin all three blob sets.
- Remaining gaps: runner SHA-256, contemporaneous config hash, dataset/input hash, complete installed package lock, and lineage of later canonical result-file changes.

### `exp1_pca` — historical single-artifact PCA reference
- Summary: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_pca/exp1_pca_summary.json`
- Status: dated 2026-09-19, 51/74; stale and not the later five-seed PCA collection.

### `exp1b_pca` — five-seed PCA DeFi
- Summary: `hypatiax/data/results/comparison_results/noise-noiseless/15_pca/exp1b_pca_summary.json`
- Split disclosure: `hypatiax/data/results/comparison_results/noise-noiseless/15_pca/split_protocol_disclosure.json`
- Pooled report: `hypatiax/data/results/comparison_results/noise-noiseless/15_pca/hypatiax_defi_benchmark_pca_pooled_seed_report.json`
- Raw JSONs: `hypatiax/data/results/comparison_results/noise-noiseless/15_pca/hypatiax_defi_benchmark_pca_results{,_seed42,_seed99,_seed123,_seed777,_seed2024}.json`
- Status: 370 validated records, 365 finite hybrid R²; undefined constant-target outcomes remain explicit.

### `exp1b` — portfolio variance pilot
- Sweep: `hypatiax/data/results/comparison_results/noise-noiseless/15/portfolio_variance_seed_sweep.json`
- Status: five seeds, one equation family; exploratory only.

### `exp1_seeds` — retired/removed label
- User reports this collection was removed. Retain the historical label for traceability; it is not an active collection.

### `exp1_ablation_seeds` — Core-15 matched ablation
- Gather manifest: `hypatiax/data/results/ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json`
- Raw results:
  - `hypatiax/data/results/ablation/exp1_ablation/exp1_ablation_results.json` (seed 42)
  - `hypatiax/data/results/ablation/exp1_ablation_seed99/exp1_ablation_results.json`
  - `hypatiax/data/results/ablation/exp1_ablation_seed123/exp1_ablation_results.json`
  - `hypatiax/data/results/ablation/exp1_ablation_seed777/exp1_ablation_results.json`
  - `hypatiax/data/results/ablation/exp1_ablation_seed2024/exp1_ablation_results.json`
- Parent gather: [workflow 46172874606](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606)
- Status: complete manifest, 5 seeds x 15 equation families x 3 arms.

## Supporting provenance artifacts

- Five seed manifests for `exp1-provenance`: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/provenance_shards/extracted/exp1-provenance_seed{42,99,123,777,2024}_manifest.json`
- These tie to workflow `45696410523`, commit `270bc69cccabf01f173ff314bde15ae7aa0ad198`, and script SHA-256 `245f0f5647f9e725d8a5372b49a4dd0ca50d826dabe6dd49b02f4717c73fbdc3`.
- Do not assign these provenance records to another collection until result-file hashes and protocol identity match.
