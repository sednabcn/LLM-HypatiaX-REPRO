# EXP1 DeFi matched HypatiaX statistical ablation

Status: **runner, strict aggregator, regression tests, and jobs integrated into `ci_runner_repro.yml`; smoke/full execution still pending**

## Canonical experiment IDs

| ID | Protocol | Canonical catalogue | Split implementation |
|---|---|---|---|
| `exp1_hypatiax_stats_4060_seeds` | PCA-directed 40/60 | `hypatiax_defi_benchmark_v3c.py` | Matched runner `_split_indices(..., test_size=0.6, seed)` |
| `exp1_hypatiax_stats_8020_seeds` | PCA-directed 80/20 | `hypatiax_defi_benchmark_v3c.py` | Matched runner `_split_indices(..., test_size=0.2, seed)` |

The canonical 74-case catalogue and protocol-case matcher for both EXP1 stats splits come from `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py`. The matched runner owns the PCA-directed split construction; it does not import either PCA benchmark runner for its catalogue. The five-seed set and order are fixed: `42,99,123,777,2024`.

These experiments are the DeFi-protocol counterpart of `exp1_ablation_seeds`. They must remain separate from the historical Core-15 ablation and from the ordinary two-arm PCA benchmark outputs.

## Scientific question

Estimate the incremental effect of enabling LLM proposals inside HypatiaX on held-out DeFi generalization, while holding the equation, generated dataset, seed, outer split, training data, evaluation rows, and non-LLM search configuration constant.

The primary estimand is the paired held-out score difference:

`delta_R2(e,s) = R2_hypatia(e,s) - R2_hypatia_nollm(e,s)`

where `e` is a DeFi equation and `s` is one of the five fixed seeds.

## Arms

Each equation-seed-split unit must contain exactly these arms:

1. `pysr_only`: PySR-only symbolic-regression baseline.
2. `hypatia`: full HypatiaX pipeline with LLM proposal generation enabled.
3. `hypatia_nollm`: the same HypatiaX pipeline with LLM proposal generation disabled.

The primary contrast is `hypatia - hypatia_nollm`. Secondary contrasts are `hypatia - pysr_only` and `hypatia_nollm - pysr_only`.

The no-LLM arm must not be implemented as a different model family or a different fallback policy. It must use the same HypatiaX stages, gates, budgets, and non-LLM candidate sources as the full arm; only the LLM proposal path is disabled. The PySR-only arm is a separate baseline.

## Matching and leakage controls

For each equation and seed, generate the data once and persist a content hash. Construct the outer PCA split once and share its exact row indices across all arms.

- 40/60: the matched runner fits one-component PCA on raw, unstandardized feature rows; uses stable oriented-PC1 ordering; and trains on the lowest 40% and tests on the highest 60%.
- 80/20: the same matched-runner split implementation uses raw-feature PC1 ordering; trains on the lowest 80% and tests on the highest 20%. Only `test_size` changes between these protocols.
- PCA may inspect all feature rows only for transductive split construction. Targets must not influence split construction.
- Model fitting, candidate selection, early stopping, hyperparameter selection, and trust gates must use training data and training-only validation partitions. The outer test labels must remain inaccessible until final scoring.
- All arms receive identical train, validation, and test row IDs. Persist hashes of each ordered index array.
- Disable the equation-specific exact-formula candidate shortcut used in the existing PCA benchmark. It would otherwise inject known ground-truth structure and invalidate an LLM contribution comparison. The shortcut must be disabled for all three arms, with an explicit recorded flag.
- Do not change DeFi target equations, clipping, numerical stabilizers, or generated constants as part of this experiment.
- Record prompt/model identifier, temperature, proposal counts, cache policy, engine version, PySR version and budgets, and all feature/target/data hashes. Use a fresh isolated output/checkpoint directory for every experiment-seed run.

## Expected size

The DeFi registry currently contains 74 cases. With five seeds and three arms, each split protocol has 370 equation-seed units and 1,110 arm evaluations. The aggregate must validate the actual registry IDs rather than trusting this expected count alone.

## Record contract

One terminal record per (experiment ID, split protocol, equation ID, seed, arm) is required, including failed attempts. At minimum each record stores:

- experiment ID, split protocol, equation ID/name, seed, arm;
- dataset, target, train-index, validation-index, and test-index hashes;
- split sizes and PCA split metadata;
- model/config/provenance fields and LLM-enabled state;
- status/failure category and elapsed time;
- held-out R2, MAE, RMSE, and prediction artifact reference when scoring completed.

Never omit failed/non-finite arm records. Coverage and failure rates are outcomes and must be reported alongside successful-case metrics.

## Aggregate validation

The five-seed aggregator must fail closed unless:

- the exact ordered seed set is present once;
- every registered equation is represented for every seed and all three arms;
- each equation-seed unit has one shared dataset hash and identical ordered split hashes across arms;
- all three arms have matching split protocol, row counts, and target hash;
- arm labels and LLM-enabled flags agree (`hypatia` enabled; the other two disabled for proposal generation);
- the exact-formula candidate shortcut is disabled for all arms;
- provenance/configuration is consistent across seeds, apart from the seed itself;
- duplicate terminal records are absent.

A partial manifest should still be written on failure, but no incomplete collection may be promoted as a completed aggregate.

## Statistical analysis plan

Analyze 40/60 and 80/20 independently.

Primary analysis:
- Compute paired `hypatia - hypatia_nollm` differences within equation and seed.
- Use an equation-family-clustered bootstrap: resample equation IDs, retaining all five seed pairs for each sampled equation.
- Report the mean paired difference, median, two-sided 95% cluster-bootstrap confidence interval, and a paired cluster-level sign-flip/permutation p-value.
- Report the number of complete equation families and the number of matched equation-seed pairs used.

Secondary analysis:
- Repeat for `hypatia - pysr_only` and `hypatia_nollm - pysr_only`.
- Apply Holm correction across the two secondary contrasts.
- Report test MAE/RMSE, runtime, arm coverage, failure categories, and negative-R2 frequency.
- Provide both complete-pair estimates and all-attempt coverage tables. Do not silently drop failed arms or treat missing scores as zero.
- Treat seeds as repeated measurements nested within equation families, not as 5 independent equation populations.
- Do not pool the two split protocols or compare their raw R2 means as if they were paired observations.

## Workflow and artifact layout

Dispatch either experiment ID through the existing `.github/workflows/ci_runner_repro.yml`. Its `defi_stats_mode` input selects one-equation `smoke` or full-registry `full`; five seed workers run in parallel and the aggregate job runs only in full mode. The Core-15 gather/aggregate implementation is a design reference for three-arm provenance, not a benchmark script to reuse unchanged.

Proposed output roots:

```text
hypatiax/data/results/ablation/
├── exp1_hypatiax_stats_4060_seeds/
│   ├── exp1_hypatiax_stats_4060_seeds_manifest.json
│   └── exp1_hypatiax_stats_4060_multiseed/
│       ├── summary.json
│       ├── case_seed_records.csv
│       └── report.md
└── exp1_hypatiax_stats_8020_seeds/
    ├── exp1_hypatiax_stats_8020_seeds_manifest.json
    └── exp1_hypatiax_stats_8020_multiseed/
        ├── summary.json
        ├── case_seed_records.csv
        └── report.md
```

Per-seed raw outputs, prediction files, logs, and provenance must remain in separate seed-specific directories under the corresponding experiment root.

## Implementation gates

Do not launch the full benchmark merely because the workflow dispatch IDs exist. Before full runs:

1. Implement a DeFi runner that exposes the three arms over a shared generated dataset and shared PCA split. Do not retrofit the existing two-arm result file by relabeling its records.
2. Add the two experiment IDs and their five isolated seed workers, artifact uploads, and aggregate validation to the existing `ci_runner_repro.yml` workflow; do not create a separate workflow file.
3. Add tests proving the shared row indices/data hashes, LLM toggle semantics, no exact-formula shortcut, failure retention, and strict aggregate rejection of mismatched arms.
4. Run a one-equation smoke test for each split and inspect all three arms' provenance and predictions.
5. Run the full five-seed 40/60 and 80/20 experiments only after those gates pass.

The runner is implemented in `hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py`. It uses the canonical 74-case DeFi catalogue and protocol matcher, creates a single raw-feature PC1 split per equation/seed, then shares the same fit/validation/test row IDs and hashes across PySR-only, Hypatia, and Hypatia-no-LLM. A common validation rule chooses the discovered expression only when its validation R² is at least the training-mean fallback; outer test labels are used only for final scoring. The exact-formula shortcut is not imported or invoked. The strict five-seed validator and equation-family clustered bootstrap/sign-flip analysis are in `scripts/ci/aggregate_exp1_hypatiax_stats_defi.py`. Both experiment IDs, five-seed workers, smoke/full mode, and the aggregate job are integrated into `.github/workflows/ci_runner_repro.yml`; there is no separate workflow file. To stay within GitHub's 25-input `workflow_dispatch` limit, DeFi settings are passed through the single `defi_stats_config` input: `smoke:Value at Risk at 95%:100:20:300` for smoke or `full:::100:20:300` for the 74-case run (fields are mode, case, PySR iterations, populations, timeout seconds). Implementation and CI checks do not substitute for running and inspecting the smoke experiment before launching full runs.


## Immutable family result files and independent collection

Every completed A-D family worker writes one JSON payload per seed using the
repository filename contract:

`exp1_hypatiax_stats_8020-seed-42--family-A.json`

The split token is `4060` or `8020`; the family token is always A, B, C, or D.
The same convention is used for all five protocol seeds. Each seed worker commits its completed family payload immediately to its
campaign/seed Git branch, so a failure in another seed does not discard that
seed's result. After all five workers are available, the family finalizer also
copies the validated raw payloads into
`hypatiax/data/results/ablation/exp1_hypatiax_stats_defi/<campaign>/family_results/` on the campaign branch.
The independent collector can recover committed files from the per-seed
branches when the campaign-level family archive is not yet complete. Those raw
files are immutable: a different payload at an existing name is
rejected unless the selected family is explicitly force-rerun. A force-rerun
invalidates that family and downstream family files, while preserving earlier
families.

Collection is a separate, no-compute operation. Run `.github/workflows/ci_runner_repro.yml` with `campaign_action=collect`,
then supply the campaign ID and split and select either one seed across A-D,
one family across all five seeds, or the complete matrix. This collection mode
is part of the same experiment workflow, but gates every execution/planning
job so no experiment worker can run. The workflow checks each committed JSON payload's
filename identity, seed/family/split metadata, canonical family case list,
three-arm coverage, terminal statuses, configuration, and environment
provenance. It writes `collection_manifest.json` and
`collected_records.json` under the campaign's `collections/` directory.
Missing combinations are reported as partial results and are never dispatched
or recomputed. Set `require_complete=true` only when a complete selected
matrix is required. This collector does not import, invoke, or depend on the
experiment worker job.

## Four-family resumable full runs

The full 74-case run can be dispatched as four sequential families (A, B, C, D).
The canonical case registry is interleaved round-robin across the four families,
so the family sizes are 19, 19, 18, and 18 cases while preserving the original
registry order within each family. The runner retains each case's canonical
74-case ordinal when deriving its arm seed; family execution therefore does
not change the per-case seed schedule.

For each family dispatch:

- Select the existing DeFi experiment ID for the desired split:
  `exp1_hypatiax_stats_4060_seeds` or `exp1_hypatiax_stats_8020_seeds`.
- Set `defi_stats_full_run=true`.
- Append the family as the fifth `defi_stats_config` field:
  `Value at Risk at 95%:100:20:300:A`, then `...:B`, `...:C`, and `...:D`.
- Use the same safe `aggregate_run_id` for all four dispatches, for example
  `defi74-4060-001`. This identifier is the campaign key, not an Actions run
  number. The split is added to the checkpoint branch name automatically.
- Run A, wait for its five seed workers and checkpoint commit to succeed, then
  dispatch B, C, and D in order. Each stage rejects a missing predecessor.
- Family D validates the cumulative 74-case, five-seed, three-arm payloads and
  produces the normal statistical aggregate on the checkpoint branch.

Checkpoint JSON is committed under
`hypatiax/data/results/ablation/exp1_hypatiax_stats_defi/<run-id>/<split>/` on
`benchmark/defi-stats/<run-id>-<split>`. B, C, and D load the preceding
cumulative JSON from that branch; no artifact is required as the persistence
mechanism. Per-family worker artifacts remain available for run-local
diagnostics.

For a rerun, set `force_rerun=true` for the selected family. Rerunning A
restarts the campaign; rerunning B, C, or D preserves predecessor families and
invalidates the selected family and all later families. Rerunning an upstream
family also removes stale final aggregate outputs until D succeeds again.

Each seed worker now pushes a separate, uniquely named case JSON checkpoint to its
own campaign/seed Git branch immediately after each case reaches a terminal
result (including explicit failed-arm records). On restart, the runner validates
and restores completed cases and continues with the first missing case. This
means a six-hour worker timeout no longer discards the cases completed earlier
in that family. Once all five workers finish, the aggregate job validates and
commits the cumulative per-seed JSON to the shared campaign checkpoint branch.
The per-seed branches avoid concurrent push races between workers. A forced
rerun removes the selected family and downstream case checkpoints for that
seed while preserving predecessor families.

The original all-74 mode remains available by leaving the fifth
`defi_stats_config` field empty and leaving `aggregate_run_id` empty.
