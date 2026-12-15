# Historical DeFi 40/60 scientific evaluation

## Source campaign

- GitHub Actions run: [49480509798](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49480509798)
- Campaign ID: `defi74-auto-4060-49375238503`
- Source artifact: `defi-stats-exp1_hypatiax_stats_4060_seeds-defi74-auto-4060-49375238503-family-checkpoint`
- Split: `pca_4060_pc1`
- Required seeds: `42, 99, 123, 777, 2024`
- Expected benchmark: 74 equations, three arms per equation and seed.

The historical campaign completed the A-D family checkpoint, but its workflow skipped the strict statistical aggregation because it was dispatched with an aggregate campaign ID. A completed checkpoint is not itself a scientific comparison.

## Run the evaluation

After this PR is available on the default branch, open **Actions → DeFi 40/60 historical scientific evaluation → Run workflow**. Keep the default source run ID and artifact name for the campaign above.

The workflow downloads the historical checkpoint, validates the cumulative A-D manifest and each of the five seed payloads, then invokes the repository's strict aggregator. It does not rerun experiments or change the source campaign.

Equivalent local commands:

```bash
gh run download 49480509798 \
  --repo sednabcn/LLM-HypatiaX-REPRO \
  --name defi-stats-exp1_hypatiax_stats_4060_seeds-defi74-auto-4060-49375238503-family-checkpoint \
  --dir defi-4060-checkpoint

MANIFEST="$(find defi-4060-checkpoint -name checkpoint_manifest_4060.json -type f -print -quit)"
RESULTS_ROOT="$(dirname "$MANIFEST")"

python scripts/ci/evaluate_defi_4060_checkpoint.py \
  --results-root "$RESULTS_ROOT" \
  --source-run-id 49480509798 \
  --expected-campaign-id defi74-auto-4060-49375238503
```

## Outputs

The workflow uploads `defi-4060-scientific-evaluation`, containing:

- `exp1_hypatiax_stats_4060_manifest.json`: strict validation result.
- `exp1_hypatiax_stats_4060_multiseed/summary.json`: coverage, paired contrasts, confidence intervals, permutation p-values, and Holm adjustment.
- `exp1_hypatiax_stats_4060_multiseed/report.md`: readable evaluation.
- `exp1_hypatiax_stats_4060_multiseed/case_seed_records.csv`: complete per-case/per-seed/per-arm observations.
- `evaluation_provenance.json`: source run and campaign lineage.

## Scientific interpretation

The primary contrast is Hypatia minus Hypatia-no-LLM. Secondary contrasts are Hypatia minus PySR-only and Hypatia-no-LLM minus PySR-only; the secondary p-values receive Holm adjustment.

Inference uses a bootstrap clustered by equation family and a two-sided equation-family sign-flip permutation test. Failed attempts remain in coverage and are not imputed as numeric R² values. Inspect the number of contributing equation families and seed pairs alongside effect sizes and intervals.

A passing validation means the expected data and provenance checks passed. It does not by itself establish that Hypatia is better. Any conclusion must be based on the observed effect sizes, confidence intervals, permutation p-values, coverage, and failure counts in the generated report and summary.

## Reproducibility note

The source artifact is retained by GitHub only until its expiration date. The evaluation artifact is retained for 90 days. Preserve the downloaded source checkpoint and evaluation outputs with the project’s archival materials if long-term reproducibility is required.
