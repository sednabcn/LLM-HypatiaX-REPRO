# D0 artifact-level provenance close-out: DeFi statistical ablation

**Date:** 2026-12-04  
**Source revision used by both runs:** `3903fbd92e861a80018aacd3b163e2fdbb94d962`  
**Runner:** `hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py`  
**Status:** both archived artifacts downloaded, manifests and per-seed records inspected; no new model predictions were run.

## Executive conclusion

The artifact-level audit resolves the main attribution question:

**The 40/60 and 80/20 statistical-ablation experiments are not LLM-versus-NN or LLM+NN blend experiments.** Their `hypatia` and `hypatia_nollm` arms both call `HybridDiscoverySystem.discover()` and evaluate a discovered symbolic expression. The `hypatia` arm enables LLM proposal generation; the `hypatia_nollm` arm disables it. The runner does not train or score an independent neural-network predictor. It selects between the discovered expression and a training-mean predictor using an inner validation set. `pysr_only` is a separate PySR baseline.

These runs therefore estimate the effect of enabling LLM proposals inside this symbolic-discovery pipeline, subject to unequal completion. They cannot estimate the contribution of an NN, the complementarity of independent LLM and NN errors, or the value of a learned LLM–NN blend.

This distinction is now established from the exact runner source at the runs' source commit and from the archived per-seed JSON records—not inferred from the arm labels.

## 1. Archived artifacts and integrity

| Split | Workflow run | Artifact ID | Records | Manifest |
|---|---:|---:|---:|---|
| 40/60 | [47379608877](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379608877) | `15863576639` | 1,110 | validated; no errors |
| 80/20 | [47379653394](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379653394) | `15863446774` | 1,110 | validated; no errors |

Each ZIP contains:
- a strict manifest;
- one JSON file per seed (42, 99, 123, 777, 2024);
- a multiseed summary JSON and Markdown report;
- a `case_seed_records.csv`.

Each split has 74 equations × 5 seeds × 3 arms = 1,110 arm records. Each seed JSON contains 222 records. All five expected seeds and all 74 equation IDs are represented.

For every equation-seed unit, the three arms have identical values for all seven checked hashes: dataset, features, target, training indices, validation-fit indices, validation indices and test indices. No cross-arm hash mismatch was found in either split (370 matched equation-seed units per split).

Both runs use the same recorded configuration: 100 PySR iterations, 20 populations, 300-second PySR timeout, Claude Sonnet 4.6, temperature 0.25, up to three Hypatia retries, three LLM candidates, and the exact-formula shortcut disabled. The environment metadata records Python 3.12.16, NumPy 2.5.5, scikit-learn 1.9.1 and PySR 2.0.0a1. The engine SHA-256 recorded in both artifacts is `4bffb72d6d0133b4df88288086b60e14749413aca789208c86597eb214892722`.

## 2. What each arm actually runs

The source at the exact run revision calls:

- `pysr_only`: a `PySRRegressor` fit on the inner-fit data, with predictions on validation and test rows.
- `hypatia`: `HybridDiscoverySystem(..., use_llm=True, llm_mode="hybrid")`, followed by expression evaluation.
- `hypatia_nollm`: the same `HybridDiscoverySystem.discover()` call path with `use_llm=False, llm_mode="none"`, followed by expression evaluation.

The two Hypatia arms use the same symbolic-discovery engine and the same fit/validation/test arrays; the intended intervention is the LLM proposal path. Neither arm calls an MLP, trains a neural network, or saves independent NN predictions. The engine source used by the runner is `hybrid_system_v50_2.py`; the runner interacts with its symbolic `discover()` result as a formula/expression, not as a neural predictor.

### Final predictor selection

For each Hypatia arm, the runner:
1. obtains the discovered expression;
2. evaluates that expression on the inner validation rows and outer test rows;
3. calculates validation R² and a training-mean baseline validation R²;
4. selects the discovered expression when its validation R² is at least the mean-baseline validation R²;
5. otherwise selects a constant training-mean predictor.

This is a symbolic-expression-versus-training-mean selection rule. It is not a Ridge/Lasso/ElasticNet blend, and it is not an LLM–NN ensemble.

A critical implementation detail: expression parsing/evaluation happens before the validation-based mean-fallback decision. If parsing or prediction evaluation raises an exception, the attempt is marked failed; the mean fallback does not rescue that failure. Thus the mean fallback handles a valid expression that loses on validation, not an invalid expression or non-finite expression output.

## 3. Completion and fallback accounting

### 3.1 Overall arm coverage

| Split | Arm | Attempts | Completed | Failed | Completion |
|---|---|---:|---:|---:|---:|
| 40/60 | PySR-only | 370 | 370 | 0 | 100.0% |
| 40/60 | Hypatia (LLM enabled) | 370 | 240 | 130 | 64.9% |
| 40/60 | Hypatia-noLLM | 370 | 218 | 152 | 58.9% |
| 80/20 | PySR-only | 370 | 370 | 0 | 100.0% |
| 80/20 | Hypatia (LLM enabled) | 370 | 217 | 153 | 58.6% |
| 80/20 | Hypatia-noLLM | 370 | 203 | 167 | 54.9% |

The LLM-enabled arm completes 22 more attempts than noLLM in 40/60 (+5.9 percentage points) and 14 more in 80/20 (+3.8 percentage points). This is a completion/reliability difference, not evidence of higher predictive accuracy. Accuracy comparisons remain conditional on both arms completing and therefore must be read alongside coverage.

### 3.2 Selected predictor among completed records

| Split | Arm | Discovered expression selected | Training-mean fallback selected |
|---|---|---:|---:|
| 40/60 | Hypatia | 229 | 11 |
| 40/60 | Hypatia-noLLM | 209 | 9 |
| 80/20 | Hypatia | 209 | 8 |
| 80/20 | Hypatia-noLLM | 191 | 12 |
| 40/60 | PySR-only | 365 | 5 |
| 80/20 | PySR-only | 367 | 3 |

The selected predictor counts sum to completed records in each arm. Failed attempts have no selected predictor.

### 3.3 Completion by seed

| Split | Seed | Hypatia | Hypatia-noLLM | PySR-only |
|---|---:|---:|---:|---:|
| 40/60 | 42 | 49/74 | 43/74 | 74/74 |
| 40/60 | 99 | 48/74 | 44/74 | 74/74 |
| 40/60 | 123 | 48/74 | 46/74 | 74/74 |
| 40/60 | 777 | 47/74 | 41/74 | 74/74 |
| 40/60 | 2024 | 48/74 | 44/74 | 74/74 |
| 80/20 | 42 | 43/74 | 41/74 | 74/74 |
| 80/20 | 99 | 43/74 | 40/74 | 74/74 |
| 80/20 | 123 | 44/74 | 42/74 | 74/74 |
| 80/20 | 777 | 43/74 | 39/74 | 74/74 |
| 80/20 | 2024 | 44/74 | 41/74 | 74/74 |

## 4. Failure taxonomy from the archived records

The failure strings in the per-seed JSONs classify into three observed classes. Counts below sum exactly to the failed attempts.

| Split | Arm | Unsupported AST `BinOp` | Non-finite predictions | Unknown expression names | Total failures |
|---|---|---:|---:|---:|---:|
| 40/60 | Hypatia | 74 | 45 | 11 | 130 |
| 40/60 | Hypatia-noLLM | 126 | 0 | 26 | 152 |
| 80/20 | Hypatia | 87 | 53 | 13 | 153 |
| 80/20 | Hypatia-noLLM | 140 | 3 | 24 | 167 |

The unknown-name errors include generated names such as `ratio_reserve_x_reserve_y`, `ratio_reserve_b_reserve_a`, `ratio_price_upper_token_amount`, and other `ratio_*` combinations not present in the supplied expression namespace.

All 370 Hypatia records per split report `llm_called=true` and `llm_attempted=true`; all noLLM and PySR records report no LLM call. The LLM-enabled arm therefore did call the LLM for every attempt, including attempts that later failed expression evaluation.

### Interpretation

- Unsupported `BinOp` is the largest recorded failure class in both Hypatia arms and both splits. This is direct evidence of a formula-parser/execution compatibility bottleneck.
- Unknown expression names are a separate variable-namespace/feature-schema compatibility problem.
- Non-finite predictions are a numerical validity problem after expression evaluation.
- The validation mean fallback cannot fix these failures because evaluation fails before the validation comparison is reached.
- The failure profile differs by arm and split; the LLM arm has more non-finite failures, while the noLLM arm has more unsupported-`BinOp` failures. This does not by itself establish why the difference occurs.

## 5. What is and is not recoverable from these artifacts

### Recoverable

For each equation, seed, split and arm, the JSON records preserve:
- attempt status and failure string;
- LLM-enabled, attempted and called flags;
- the selected predictor label for successful records;
- final expression text for successful records;
- final selected-predictor validation and test predictions for successful records;
- train/validation/test metrics;
- data, target and ordered split hashes;
- PCA split metadata and run configuration.

The companion CSV committed in this PR is a 74-equation matrix of completion, failure-class and mean-fallback counts for both splits and both Hypatia arms. It retains each equation as its own row; no A/B/C/D family pooling is used.

### Not recoverable

The records do **not** preserve:
- raw LLM candidate outputs or candidate lists;
- the formula text for failed attempts (the expression field is empty on all failed records);
- independent raw MLP/NN predictions (none were generated by this runner);
- independent LLM-only predictions separate from the selected symbolic expression;
- per-query LLM/NN blend weights;
- routing/trust-gate decisions or LLM degradation calibration;
- Ridge/Lasso/ElasticNet blend coefficients or candidate-selection traces;
- ground-truth test-target arrays, so alternative component metrics cannot be recomputed from the prediction arrays alone.

The saved `test_predictions` and `validation_predictions` are predictions from the final selected predictor, not separate component prediction arrays. Therefore the archived artifacts cannot support a retrospective decomposition of an LLM–NN blend.

## 6. Consequences for the scientific claims

1. The existing primary contrast `hypatia - hypatia_nollm` is a valid design target for the incremental effect of LLM proposals inside this particular symbolic-discovery pipeline, with the caveat that failure rates differ.
2. It is not a test of standalone LLM versus standalone NN, nor of the LLM contribution to an LLM–NN predictive blend.
3. The earlier non-significant paired R² result remains the correct conclusion for the LLM-proposal ablation. Modestly better completion in the LLM arm does not establish accuracy superiority.
4. The current DeFi hybrid architecture described separately—independent formula and NN predictions, OOD-dependent weights, and fallback regression—requires its own experiment and provenance contract. Do not transfer these statistical-ablation metrics to that architecture.
5. The A/B/C/D partitions remain execution partitions, not scientific categories. The new CSV keeps all 74 equations individually.

## 7. D0 close-out decision and D1 requirements

**D0 artifact-level close-out is complete for these two historical statistical-ablation artifacts.** It is not possible to recover missing component predictions or failed formula text retrospectively. The correct next action is not to infer them; it is to instrument the actual LLM–NN benchmark before another confirmatory run.

The next run of the actual LLM–NN system must persist, for each equation, seed and test row:
- raw LLM/formula predictions before routing;
- raw MLP/NN predictions before fallback or replacement;
- every fallback candidate prediction and validation score;
- selected predictor source and reason;
- exact per-query OOD weights;
- any Ridge/Lasso/ElasticNet model family, regularisation alpha and l1 ratio, with the validation rows used to select them;
- gate inputs, decisions, calibration version and thresholds;
- expression text and parser/execution failure reason even when the expression fails;
- row IDs/hashes for outer train, inner fit, validation and test;
- test metrics for every independently valid component, with failures retained in the denominator.

For a learned LLM–NN mixing coefficient, save the coefficient separately from Ridge/Lasso/ElasticNet regularisation parameters. Its fitting data and validation procedure must be explicit and must never include outer-test labels.

## 8. Reproducibility references

- [40/60 Actions run](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379608877)
- [80/20 Actions run](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379653394)
- [Runner source at exact run revision](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/3903fbd92e861a80018aacd3b163e2fdbb94d962/hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py)
- [Statistical ablation protocol](../experiments/exp1_hypatiax_stats_defi_ablation.md)
- [D0 source-level forensic audit](./DEFI_HYBRID_D0_FORENSIC_AUDIT_2026-12-04.md)

**Scope note:** this report analyses the archived artifacts and the exact source revision used to produce them. It does not rerun the models, estimate new performance effects, or claim that the current production LLM–NN architecture was evaluated by these runs.
