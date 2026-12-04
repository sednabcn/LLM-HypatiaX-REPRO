# HypatiaX 74-Equation Evidence Matrix

**Status:** exploratory, descriptive re-analysis of the existing DeFi benchmark records.

**Inputs:** aggregate artifacts for `exp1_hypatiax_stats_4060_seeds` and `exp1_hypatiax_stats_8020_seeds`; 74 equation cases; five seeds (42, 99, 123, 777, 2024); three arms.

## Purpose and estimands

A/B/C/D are workflow partitions only. They are not treated as scientific equation families. Each of the 74 equation cases is analysed independently.

Two comparisons are kept separate:

1. `hypatia` minus `pysr_only`: complete HypatiaX arm relative to PySR.
2. `hypatia` minus `hypatia_nollm`: incremental contribution associated with enabling LLM proposal generation within the HypatiaX pipeline. This is not an LLM-only versus NN-only comparison.

For each equation, split and comparison, the matrix reports matched-seed differences in test R², mean and median difference, seed wins/losses/ties, matched pair count, a paired t-based 95% confidence interval (descriptive and unadjusted), a two-sided exact sign-flip p-value, and Holm-adjusted p-value across the 74 equations.

`ΔR² = R²(Hypatia) − R²(comparator)`. Positive values favour Hypatia. Pairing is by equation ID and seed; only seeds where both compared arms completed with finite test R² contribute to the paired quality comparison. Completion counts are shown separately to expose this conditioning.

## Overall completion

| Split | PySR | Hypatia | Hypatia-noLLM |
|---|---:|---:|---:|
| 40/60 | 370/370 (100%) | 240/370 (64.9%) | 218/370 (58.9%) |
| 80/20 | 370/370 (100%) | 217/370 (58.6%) | 203/370 (54.9%) |

Quality comparisons are conditional on matched successful runs. They must not be interpreted without the completion rates above.

## Main statistical finding

No equation has a statistically significant paired exact sign-flip result, even before multiple-comparison correction, in either split or either comparison. No equation survives Holm correction across the 74 equation-level tests (all adjusted p-values are 1.0).

This is not evidence that the methods are equivalent. It reflects the low resolution of inference with only five seeds: the smallest attainable two-sided exact sign-flip p-value with five non-zero paired differences is 0.0625. These data therefore cannot establish equation-specific significance at the conventional 0.05 threshold using this test, even in the most consistently positive five-seed case.

Coverage is incomplete: the number of equations with at least one matched pair is 52/74 for Hypatia vs PySR and 48/74 for Hypatia vs noLLM in 40/60; in 80/20 it is 47/74 and 43/74, respectively. A zero-pair equation is untested for predictive difference, not a tie or a win.

Across equation-level mean differences, after treating absolute differences below 1e-10 as numerical zero:

- Hypatia vs PySR: positive means for 12/74 equations in 40/60 and 9/74 in 80/20; negative means for 11 and 12, respectively. The remaining equations have zero or undefined means.
- Hypatia vs noLLM: positive means for 4/74 equations in 40/60 and 3/74 in 80/20; negative means for 5 and 1, respectively. The remaining equations have zero or undefined means.

These counts are descriptive, not evidence of a population-wide advantage.

## Examples requiring follow-up, not winner labels

- **Effective Leverage, Hypatia vs PySR:** mean ΔR² is +18.78 in 40/60 and +43.15 in 80/20. However, in 80/20 the median ΔR² is only about +0.00056 and the 95% paired t interval spans approximately −46.40 to +132.71. The mean is dominated by an extreme result. Exact sign-flip p-values are 0.125 in both splits; Holm-adjusted p-values are 1.0. This is not a robust win.
- **Convexity Adjustment, Hypatia vs noLLM:** mean ΔR² is +6.43 in 40/60 (3 wins, 2 losses; interval includes zero) and +81.59 in 80/20 (4 wins, 1 loss; t interval is positive). Yet exact sign-flip p-values are 0.25 and 0.125, and Holm-adjusted p-values are 1.0. This is a replication candidate, not an established LLM benefit.
- **Call option intrinsic, Hypatia vs PySR:** 40/60 has four positive matched differences, but its paired t interval includes zero and exact p is 0.125. There are no matched pairs in 80/20, so cross-split replication is absent.

## Interpretation and limitations

1. **Five seeds are insufficient for confirmatory equation-by-equation claims.** With five pairs, exact sign-flip tests have coarse p-value resolution. More seeds are needed.
2. **74 parallel equation tests create multiplicity.** Holm correction is applied separately to each split/comparison family of 74 tests. No result survives.
3. **Successful-run conditioning creates selection risk.** Failed attempts are not assigned an artificial R²; their impact is represented through completion counts. A method that fails more often can look better among its survivors.
4. **R² outliers can dominate means.** Inspect paired differences, medians, distributions and per-seed values. Effective Leverage is a concrete example.
5. **Split protocols are not conventional independent replications.** They use different train/test proportions but the same underlying benchmark cases and seed set. Consistency across them is sensitivity evidence, not two independent studies.
6. **The PCA protocol is transductive.** Benchmark metadata says PCA was fitted on raw, unstandardized features before splitting. Results should not be described as strict inductive generalization.
7. **A positive ΔR² is not automatically practically meaningful.** The scale and distribution of differences vary substantially by equation; define a practically meaningful effect threshold before confirmatory replication.
8. **Tiny floating-point differences should not be interpreted as wins.** Some raw values differ only at machine precision; these are numerical ties for practical interpretation.

## Recommended next experiment

Do not declare equation winners from this matrix. Pre-register a small replication set based on scientific interest and observed directional consistency, not solely the largest mean ΔR². Include promising and unfavourable/control equations. Increase the number of independent seeds (for example, 20–30 if computationally feasible), freeze the evaluation protocol and budgets, retain all failures, and report completion and predictive quality jointly. Keep a confirmatory seed set separate from exploratory seeds. Correct for the number of pre-specified equation-level hypotheses.

The repository CSV `hypatiax_74_equation_evidence_matrix.csv` is a compact 74-row summary containing matched-pair counts, mean/median ΔR², wins/losses/ties, exact p-values and Holm-adjusted p-values for both comparisons and both splits. The full 58-column analysis export, including completion counts, confidence intervals and descriptive labels, is supplied separately as a downloadable companion file. A/B/C/D are not used as scientific groupings.
