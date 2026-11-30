# PCA 80/20 remediation benchmark — run 46475442079

This is an immutable, run-specific archive. Do not overwrite its files with results from later runs.

## Provenance

- GitHub Actions: https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46475442079
- Workflow run: 46475442079 (run 393)
- Source commit: `01fc442f191cede17e11b77f99547b153be34c9b`
- Seeds: 42, 99, 123, 777, 2024
- 74 cases per seed; 370 records in aggregate
- All five workers and the fresh five-seed aggregate completed successfully.

## Archived metadata

- `exp1_pca_8020_seeds_summary.json`
- `aggregate_manifest.json`
- `split_protocol_disclosure.json`

## Raw per-seed results

The five full raw seed JSON files are preserved in the run's five immutable GitHub Actions shard artifacts, not copied into the generic shared filenames in the parent directory. Download them from the Actions run above. Artifact IDs and SHA-256 digests are recorded in `artifacts.json`.

The generic files named `hypatiax_defi_benchmark_pca_8020_results_seed*.json` in the parent directory are shared legacy paths and may be replaced by later runs. They are not the authoritative raw data for this run.

## Headline outcome

The aggregate reports zero finite standard cases with test R² below -10 for both models. Negative finite R² values remain (19 hybrid, 24 neural network), so the remediation substantially reduces catastrophic failures but does not eliminate all extrapolation failures.

Preserve this directory as-is. Future runs should receive a new `runs/run_<RUN_ID>/` directory.
