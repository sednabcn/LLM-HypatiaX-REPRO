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
- Cross-seed evidence is diagnostic only: it cannot promote candidates,
  change selection, or relax the existing recurrence threshold.

This PR adds a reusable helper, focused tests, and documentation only. CI does
not dispatch PySR, generate data, run a benchmark, or call a provider.
