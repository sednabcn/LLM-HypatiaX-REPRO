# HDS nested-search seed-stability diagnostic

This is an audit utility inside the existing HybridDiscoverySystem v50.2
training-fold search path. It does not create a parallel discovery engine or
change the candidate-selection policy.

## Method

For each requested seed, the helper reruns the existing fresh pure-PySR search
inside the same precomputed training-only folds. The existing within-seed
structure recurrence threshold is passed through unchanged (Exp2: at least 2
of 3 folds and at least 50%). It then measures whether structures that passed
that gate recur across independent seed runs.

The helper accepts only training-region arrays and folds. It never receives
far-target labels. It uses the existing `HybridFoldPySRSearcher`, which
constructs the base `SymbolicEngine` in each fold; it does not instantiate
`SymbolicEngineWithLLM` or call an LLM provider. A shared `budget_runtime`
can bound all seed runs together.

## Fold-level diagnostics

Each seed run now includes `fold_diagnostics`, joining each fresh search with
its held-out internal-fold metric and the corresponding data ranges. It records:

- fitting and validation row-index bounds and row counts;
- per-feature min/max/median/std for fitting and validation rows;
- target min/max/median/std for fitting and validation rows;
- outer signed-log flags, inner X scales, target scale, and engineered-feature
  count from the actual fold-fitted transform state;
- the selected fold expression, its descriptive SymPy operation/node counts,
  RMSE, and normalized RMSE.

These fields make it possible to compare whether a structure change coincides
with a larger fitting range, a validation block beyond the fit range, a
different transform, or expression complexity. Complexity is descriptive
only: it is not a new ranking signal, selection gate, or candidate promotion
rule. The ranges and scores refer only to partitions of the supplied training
region; no far-target values are accepted by this API.

## API

```python
from hypatiax.tools.symbolic.nested_seed_stability import (
    evaluate_nested_structure_seed_stability,
)

report = evaluate_nested_structure_seed_stability(
    X_train, y_train, folds,
    seeds=(42, 43, 44),
    variable_names=["f"],
    equation_name="I.34.27",
    domain="feynman_quantum",
    base_config=discovery_config,
    fold_iterations=30,
    fold_timeout_seconds=30,
    minimum_valid_folds=3,
    minimum_structure_recurrence=2,
    minimum_structure_recurrence_fraction=0.5,
)
```

## Interpretation

- `stable_structure_observed`: at least one structure passed the unchanged
  within-seed gate in enough independent seed runs.
- `NO_STABLE_STRUCTURE_ACROSS_SEEDS`: no structure met that cross-seed
  diagnostic threshold. This indicates search instability, not absence of the
  underlying law.
- `cross_seed_structures` reports seed recurrence separately from fold
  recurrence. A cross-seed match is counted only if the structure passed the
  within-seed gate for that seed.
- `fold_diagnostics` is intended to explain the source of instability, not
  to tune against held-out far targets or promote a candidate.
- Cross-seed evidence is diagnostic only: it cannot promote candidates,
  change selection, or relax the existing recurrence threshold.

The focused tests use synthetic arrays and mocked fold-search outputs. CI does
not dispatch PySR, generate the Photon data, run a benchmark, or call a
provider.
