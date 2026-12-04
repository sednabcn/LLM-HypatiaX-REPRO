# Exp1 random 40/60 component reconstruction — 2026-12-04

## Scope and execution

This is a read-only reconstruction of the five committed random 40/60 DeFi result files for seeds 42, 99, 123, 777, and 2024 (74 cases per seed; 370 records total). It does not rerun a benchmark, fit a model, or call an LLM.

The audit re-executes saved LLM formulas with HypatiaX's restricted formula interpreter against the persisted test covariates. For the ensemble-routed cases, it rebuilds the saved weighted prediction from the saved NN test predictions and per-query blend weights. Scores use the repository's canonical `r2_checked` implementation. Confidence intervals resample equation families, keeping seed records within each family together.

Workflow run: [Retrospective DeFi 40/60 symbolic audit #33](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47418635008)

## Reconstruction checks

| Check | Reconstructed | Comparable stored scores | Match within 1e-8 |
|---|---:|---:|---:|
| LLM formula test R² | 322 | 322 | 322 |
| Executed ensemble test R² | 60 | 60 | 60 |

All 60 ensemble-routed cases were reconstructed. All comparable reconstructed scores matched the stored values within 1e-8. The remaining 48 LLM test scores were not finite/comparable and are not silently treated as successful predictions.

## Predictive performance

| Predictor / comparison | n | Mean test R² / mean paired ΔR² | Median |
|---|---:|---:|---:|
| Standalone NN | 370 | 0.79712 | 0.99580 |
| Saved LLM formula (finite scores only) | 322 | -180,898.93813 | 1.00000 |
| Selected Hybrid predictor | 370 | 0.81513 | 0.99723 |
| LLM minus NN, paired | 322 | -180,899.73097 | +0.001751 |
| Selected Hybrid minus NN, paired | 370 | +0.018012 | 0.00000 |

The LLM formula outscored the NN in 247/322 paired cases and underperformed in 75/322, with no ties under the 1e-12 tolerance. The positive paired median alongside the extremely negative raw mean shows a highly skewed distribution: the average is dominated by catastrophic LLM extrapolation failures. A clipped sensitivity mean of the paired differences (clipped to [-10, 1]) is -0.97521; it remains negative.

Equation-family cluster bootstrap (10,000 replicates):
- **LLM minus NN:** mean family-level difference -179,229.918; 95% percentile interval [-490,364.140, -0.84344] across 65 families.
- **Selected Hybrid minus NN:** mean family-level difference +0.018012; 95% percentile interval [+0.007710, +0.031184] across 74 families.

## Route-specific result

| Hybrid route | Cases | Finite LLM scores | Mean selected-Hybrid ΔR² vs NN |
|---|---:|---:|---:|
| Ensemble | 60 | 60 | +0.111053 |
| NN | 62 | 30 | +0.0000189 |
| NN abstention fallback | 248 | 232 | 0.000000 |

The 60 ensemble cases span 18 equation families. In these cases, the saved LLM formula test R² is 1.0 for every case; the reconstructed ensemble mean is 0.987025 (median 0.997723), compared with a mean NN score of approximately 0.87597. Thus, the LLM carries strong predictive signal in this selected subset, and the implemented blend improves on the NN there, although blending reduces the LLM's perfect score.

The fallback route is also consequential: 248 cases retain the NN-side predictor rather than trusting a potentially unreliable LLM component. This is consistent with the severe negative tail in the standalone LLM results.

## Interpretation for Exp1

1. **Complementary predictive information exists in a selected subset, not uniformly.** The ensemble route's 60 cases show a large improvement over the NN baseline. This is subset-specific evidence, not proof that the LLM is broadly reliable.
2. **The unfiltered standalone LLM is not a safe general predictor.** Despite winning more paired cases than it loses, its catastrophic tail overwhelms its raw mean and the family-clustered mean comparison is negative.
3. **The current Hybrid routing/blending improves the aggregate selected predictor modestly.** The family-cluster interval for selected Hybrid minus NN is positive, while most cases are ties because the system selects an NN-side fallback.
4. **Do not claim a general LLM uplift or symbolic recovery from these predictive metrics.** Predictive fit and symbolic equivalence are separate. In the ensemble subset, prior symbolic adjudication found 26 exact equivalents and 34 not assessable; not-assessable is not evidence of non-equivalence.

These results support the narrow claim that the LLM can add substantial predictive value for a selected subset and that fail-closed routing can preserve that value while avoiding many unreliable LLM outputs. They do not support a claim that the LLM component improves average performance across all 370 cases.

## Input artifact SHA-256

| Seed | Input file | SHA-256 |
|---:|---|---|
| 42 | `hypatiax_defi_benchmark_v3c_4060_results.json` | `dd68b0e9e3d583fb69d8715272c840f645990c5abefc827da65791f62b9acc4c` |
| 99 | `hypatiax_defi_benchmark_v3c_4060_results_seed99.json` | `628e59d8752b57b03c5387f7928b2dd9fc07b8d3a3e45bc8d0eaeded341842c3` |
| 123 | `hypatiax_defi_benchmark_v3c_4060_results_seed123.json` | `fce986a87365a146c09eb46ae771b0cf9c9c67c1dd4450628008b09bb084b135` |
| 777 | `hypatiax_defi_benchmark_v3c_4060_results_seed777.json` | `7ed57a1b24a322c1bd2aeea666cead26b4da866f0634fcd8599e160aec7aea0d` |
| 2024 | `hypatiax_defi_benchmark_v3c_4060_results_seed2024.json` | `2d8c826eb551924fd119218c3523d8d47730f31bddff4c985762f91736c990a1` |

## Reproducible outputs

The workflow uploaded the summary JSON and per-case CSV as the `exp1-4060-component-reconstruction` artifact (30-day retention). The workflow also ran the existing retrospective symbolic audit and symbolic-gap diagnostics. The separate `exp1-provenance` collection is not pooled with these random-40/60 records.
