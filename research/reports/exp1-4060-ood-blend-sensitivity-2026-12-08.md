# Exp1 random 40/60: OOD blend sensitivity audit

**Date:** 2026-12-08  
**Collection:** random 40/60, five seeds (42, 99, 123, 777, 2024), 74 equations per seed  
**Scope:** read-only reconstruction of the 60 already-selected ensemble records; no model fits, LLM calls, benchmark reruns, or route changes.

## Why this audit was run

The benchmark assigns per-query LLM weight

\[
w_{\mathrm{LLM}}(x)=0.3+0.7\,p_{\mathrm{OOD}}(x),
\qquad
w_{\mathrm{NN}}(x)=1-w_{\mathrm{LLM}}(x).
\]

Thus a query with a larger low-density tail probability receives more LLM weight. The OOD score is fitted from training covariates only, which avoids target leakage, but that fact alone does not make it a calibrated estimate of LLM reliability.

The full random-40/60 component reconstruction already showed that standalone LLM predictions have a severe catastrophic tail. This audit asks a narrower question: within the 60 records for which the benchmark actually selected the ensemble route, how sensitive are the reconstructed predictions to the weight rule?

## Method

For each of the 60 ensemble-routed records:

1. Load the exact saved train/test arrays, saved NN test predictions, saved formula, per-query OOD values, and executed blend weights.
2. Re-execute the saved formula on the exact saved test covariates using the repository's restricted formula parser.
3. Verify that the reconstructed LLM test \(R^2\) matches the saved value to \(10^{-8}\).
4. Reconstruct the executed blend and verify that its test \(R^2\) matches the saved ensemble score to \(10^{-8}\).
5. Without changing route membership, calculate counterfactual predictions using fixed LLM weights 0.3, 0.5, and 0.7, plus the pure-LLM endpoint (weight 1.0).
6. Compare paired case scores and use an equation-family cluster bootstrap, keeping repeated seed records within each family together.

These are retrospective counterfactual predictions on the same selected records. The test labels are used only to score the already-frozen predictions; they do not select routes or weights.

## Results

All 60 reconstructed LLM formulas have test \(R^2=1.0\) on this selected subset. They span 18 equation families. The mean query-level OOD score is 0.4708 and the mean executed LLM weight is approximately 0.6296.

| Predictor on the selected 60 cases | Mean test \(R^2\) | Median test \(R^2\) | Minimum |
|---|---:|---:|---:|
| NN component | 0.8760 | 0.9350 | -0.0103 |
| Executed OOD-dependent blend | 0.9870 | 0.9977 | 0.7441 |
| Fixed LLM weight 0.3 | 0.9392 | 0.9681 | 0.5049 |
| Fixed LLM weight 0.5 | 0.9690 | 0.9837 | 0.7474 |
| Fixed LLM weight 0.7 | 0.9888 | 0.9941 | 0.9091 |
| Pure LLM (weight 1.0) | 1.0000 | 1.0000 | 1.0000 |

The executed blend beats the NN component in all 60 selected cases. Relative to fixed weights, the executed OOD blend has higher case-level \(R^2\) in 60/60 cases versus fixed 0.3, 60/60 versus fixed 0.5, and 32/60 versus fixed 0.7.

Equation-family cluster bootstrap for the mean paired difference (20,000 resamples) gives:

| Paired contrast | Mean family-level \(\Delta R^2\) | 95% percentile interval |
|---|---:|---:|
| OOD blend minus fixed 0.3 | +0.0810 | [+0.0346, +0.1356] |
| OOD blend minus fixed 0.5 | +0.0321 | [+0.0125, +0.0567] |
| OOD blend minus fixed 0.7 | -0.00046 | [-0.0127, +0.0111] |
| Pure LLM minus OOD blend | +0.0188 | [+0.0065, +0.0384] |

The OOD-dependent blend is better than the lower fixed weights in this selected subset, but it is not distinguishable from fixed 0.7 by this family-clustered comparison. Pure LLM scores perfectly on these 60 records, but that is a post-selection result on the ensemble subset, not evidence that pure LLM routing is safe across the benchmark. The current route gate correctly remains fail-closed while an LLM-specific degradation calibration is unavailable.

## Interpretation and decision

1. **The blend's observed gain is conditional on route selection.** The 60 ensemble cases are not a random sample of the 370 attempts. The table cannot be generalized to all tasks or used as a causal estimate of the OOD weighting policy.
2. **The result does not validate OOD as an LLM reliability score.** The current rule is better than fixed 0.3 and 0.5 on these selected cases, but it is not better than fixed 0.7 under the clustered uncertainty interval. No policy-selection claim follows.
3. **Do not change production weights from this audit.** The evidence is too conditional to justify replacing the current rule with fixed 0.7 or pure LLM, and it does not justify increasing the LLM weight further.
4. **Next scientific test:** pre-register a training-only calibration cohort and independent evaluation cohort, define an LLM-specific edge-degradation estimand, and compare the current OOD rule against fixed-weight and NN-only baselines. Route membership and thresholds must be frozen before test labels are inspected.

The current routing code's use of \(p_{\mathrm{OOD}}\) is therefore a research hypothesis, not an established reliability calibration. Keep the fail-closed route gate and report this sensitivity as exploratory evidence only.

## Reproduction

~~~bash
python scripts/analysis/audit_exp1_4060_ood_blend_sensitivity.py
~~~

The script reads the five committed random-40/60 result files and writes a JSON summary and case-level CSV under analysis_outputs/exp1_4060_ood_blend_sensitivity/. It validates formula and ensemble score reconstruction before calculating counterfactuals. It performs no model training, LLM requests, or benchmark execution.

Input artifacts are the five files listed in research/reports/exp1-4060-component-reconstruction-2026-12-04.md; that report records their SHA-256 hashes.
