# General experiment namespace (`expg`)

## Purpose

The `expg` namespace provides a stable home for general experiment variants without
renaming, moving, or rewriting the historical `exp1` implementations and artifacts.
This is an ID/output-routing migration only; it does not define a new scientific
protocol or claim that the underlying experiment implementations are identical.

## IDs and implementation mapping

| New ID | Existing implementation | Output root |
|---|---|---|
| `expg_five` | `hypatiax/experiments/benchmarks/exp1_five_system.py` | `hypatiax/data/results/comparison_results/five/expg_five/` |
| `expg_stats_4060_seeds` | `exp1_hypatiax_stats_4060_seeds` workflow / matched DeFi runner | `hypatiax/data/results/comparison_results/stats/expg_stats_4060_seeds/` |
| `expg_stats_8020_seeds` | `exp1_hypatiax_stats_8020_seeds` workflow / matched DeFi runner | `hypatiax/data/results/comparison_results/stats/expg_stats_8020_seeds/` |

The old IDs remain available and retain their existing paths and default filenames:

- `exp1_five` continues to write under `five_systems/exp1_five/`.
- `exp1_hypatiax_stats_4060_seeds` and `exp1_hypatiax_stats_8020_seeds`
  continue to write under `ablation/<legacy-id>/`.

The five-system Python entry point accepts `EXPERIMENT_LABEL`; its default remains
`exp1_five`, so old runs keep their filenames. The `expg_five` route supplies
`EXPERIMENT_LABEL=expg_five` and verifies its own result, checkpoint, performance,
extrapolation, and provenance files.

The stats workflow aliases reuse the same three-arm runner, seed matrix, split
protocols, family checkpoint mechanism, and strict aggregator. Their raw outputs
are isolated under `comparison_results/stats/<expg-id>/`; aggregate manifests
record the new experiment ID. Existing legacy output directories are not copied,
renamed, or overwritten.

## Artifact layout

```text
hypatiax/data/results/comparison_results/
├── five/
│   └── expg_five/
└── stats/
    ├── expg_stats_4060_seeds/
    │   ├── seed42/
    │   ├── seed99/
    │   ├── seed123/
    │   ├── seed777/
    │   ├── seed2024/
    │   └── <namespace-specific aggregate manifest and report>
    └── expg_stats_8020_seeds/
        └── <same five-seed structure>
```

Campaign checkpoints remain in the separate `hypatiax/data/results/ablation/exp1_hypatiax_stats_defi/<campaign>/<split>/`
tree and on their existing `benchmark/defi-stats/<campaign>-<split>` branches.
This keeps resumability mechanics independent from the canonical result directory.
The existing pinned archived-artifact-only recovery validator remains scoped to the
historical `exp1_hypatiax_stats_*` campaigns; new `expg_stats_*` campaigns use the
normal worker retry and A-D checkpoint flow, not that legacy archive-recovery path.
For direct local `run_all.sh --step expg_stats_*` use, set `DEFI_STATS_SEED` to one
explicit seed; the workflow-dispatch route owns the complete five-seed matrix.

## Scientific and execution boundaries

- No historical result, seed payload, checkpoint, or benchmark source is rewritten
  by this namespace migration.
- No benchmark, LLM, PySR, NN, or training job is launched by this change.
- The `expg_stats_*` IDs are routing aliases for the existing matched DeFi
  three-arm experiment; they do not turn `expg_five`, `exp1_five`,
  `exp1b_pca`, or the other experiment collections into a pooled comparison.
- All EXP1 matched DeFi stats catalogue lookups use
  `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py` as the
  canonical 74-case registry and protocol-case matcher. This applies to the
  runner, strict aggregate, and sequential family-checkpoint merger.
- The matched stats runner retains its own PCA-directed split construction:
  `test_size=0.6` for 40/60 and `test_size=0.2` for 80/20. It does not delegate
  split construction to the random-split v3c benchmark or either separate PCA
  benchmark runner. This source/split separation is deliberate and tested.
- `expg_five` is a separate five-system Core-15 collection and remains
  scientifically distinct from the DeFi PCA stats collections.

## Validation

The workflow contract tests cover ID registration, legacy compatibility,
stats output-root routing, and aggregate identity. Run the focused tests and
workflow YAML validation before merging. A green contract-test workflow does
not constitute a benchmark smoke run or full-suite CI.
