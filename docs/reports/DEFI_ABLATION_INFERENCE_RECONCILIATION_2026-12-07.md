# DeFi matched-ablation inference reconciliation

**Date:** 2026-12-07  
**Status:** source-level reconciliation with archived-manifest and per-seed protocol verification; documentation only  
**Scope:** DeFi matched Hypatia vs Hypatia-noLLM comparisons at PCA-directed PC1 40/60 and PCA-directed PC1 80/20  
**No benchmark was run. No archived result or numeric manuscript table was modified. The manuscript protocol labels and provenance description were corrected.**

## Executive decision

The manuscript's equation-family-clustered analysis and the 74-equation evidence matrix are **different inferential analyses, not conflicting calculations of one p-value**. They should be reported as distinct layers:

1. **Primary overall effect:** retain the family-level analysis implemented by `scripts/ci/aggregate_exp1_hypatiax_stats_defi.py`. It estimates an average paired difference across equation IDs, treating each equation ID as one cluster after averaging its available matched seed differences. It is the relevant analysis for the overall incremental LLM-proposal effect across the represented equation population.
2. **Secondary equation-specific exploration:** retain the 74-equation matrix as descriptive/sensitivity material. It asks whether an individual equation has a detectable paired effect across its available seeds. With only five seeds, its exact two-sided sign-flip test cannot reach the conventional 0.05 threshold, even with five non-zero differences all in the same direction. It therefore cannot establish equation-level significance or equivalence.
3. **Do not combine the two p-value families or their denominators.** The 48/43 equation clusters and 211/193 matched seed pairs in the primary analysis are not the same inferential unit as the matrix's 74 separate equation-level tests.

The present evidence does **not** establish a statistically reliable predictive-quality benefit from enabling LLM proposals. Completion/reliability is a separate outcome and must remain separately reported.

## Source inspection

The reconciliation inspected these committed sources:

- `scripts/ci/aggregate_exp1_hypatiax_stats_defi.py`: primary aggregate and inference implementation.
- `docs/experiments/exp1_hypatiax_stats_defi_ablation.md`: pre-specified estimand, matching rules, and analysis plan.
- `docs/reports/hypatiax_hybrid_vs_neural_network_statistical_evaluation.md`: summary of the matched-ablation result.
- `docs/reports/hypatiax_74_equation_evidence_matrix.md`: exploratory equation-by-equation re-analysis.
- `paper/exp1/03_ablation_evidence.tex`: current manuscript table and interpretation.
- `docs/reports/DEFI_HYBRID_D0_ARTIFACT_PROVENANCE_CLOSEOUT_2026-12-04.md`: artifact-level matching and arm-semantics audit.

The artifact close-out records 370 equation-seed units per split and confirms identical dataset, feature, target, and ordered split-index hashes across the three arms for every unit. It also establishes that `hypatia` vs `hypatia_nollm` toggles LLM proposal generation inside the symbolic-discovery pipeline; it is not an LLM-only vs NN-only comparison.

## What the primary aggregator actually computes

For each equation ID, the aggregator collects finite completed-pair differences:

`d(e,s) = R2_hypatia(e,s) - R2_hypatia_nollm(e,s)`.

It then computes the mean of the available seed-pair differences within each equation:

`m(e) = mean_s d(e,s)`.

The overall point estimate is the unweighted mean of the equation means:

`estimate = mean_e m(e)`.

This gives each represented equation ID equal weight, regardless of whether it contributes three, four, or five matched seed pairs. The bootstrap resamples equation means with replacement, so its 95% interval is an equation-cluster bootstrap interval. The sign-flip procedure randomly flips the signs of the equation means and compares the resulting mean with the observed mean. The implementation uses a Monte Carlo approximation (default 20,000 permutations with an add-one p-value correction), not exhaustive enumeration of every sign pattern.

**Median convention:** the same function reports the median of the concatenated individual matched seed-pair differences, not the median of equation means. Thus the table's mean/CI and median summarize different weighting units. This is not necessarily wrong, but it must be stated explicitly; ideally a future manuscript revision should label the median as the pooled matched-pair median or additionally report the median of equation means.

The current manuscript reports:

| Split | Equation clusters | Matched seed pairs | Equal-equation mean ΔR² | Pooled-pair median ΔR² | 95% equation-cluster bootstrap CI | Equation-mean sign-flip p |
|---|---:|---:|---:|---:|---:|---:|
| PCA-directed PC1 40/60 | 48 | 211 | +0.1282 | 0.0000 | [-0.0125, +0.4013] | 0.9262 |
| PCA-directed PC1 80/20 | 43 | 193 | +1.8759 | 0.0000 | [-0.0647, +5.6924] | 0.4971 |

Both intervals include zero, both pooled-pair medians are zero, and neither family-level sign-flip test is significant. These are complete-pair quality estimates: they are conditional on both Hypatia arms completing with finite test R². They must be interpreted alongside all-attempt completion rates, not as an unbiased score comparison over all attempted runs.

## Split-protocol naming discrepancy in the manuscript

The current manuscript table in `paper/exp1/03_ablation_evidence.tex` labels the two DeFi statistical-ablation rows **Random 40/60** and **Random 80/20**. The canonical experiment specification and the aggregator do not identify these as random splits:

- `docs/experiments/exp1_hypatiax_stats_defi_ablation.md` defines the protocols as PCA-directed raw-feature PC1 splits.
- `scripts/ci/aggregate_exp1_hypatiax_stats_defi.py` rejects seed payloads unless `split_protocol` equals `pca_4060_pc1` or `pca_8020_pc1` for the respective run.

The two rows should therefore be labelled **PCA-directed PC1 40/60** and **PCA-directed PC1 80/20**, confirmed by inspection of the archived manifests and all five per-seed payloads for each workflow run. This is a manuscript-facing protocol-label correction and must not be silently conflated with the separate random-split DeFi collections.

The archived manifests and all five per-seed payloads for each workflow run were inspected. Run 47379608877 (artifact 15863576639) records `pca_4060_pc1`; run 47379653394 (artifact 15863446774) records `pca_8020_pc1`. Both manifests are validated and identify all 74 equations and seeds 42, 99, 123, 777, and 2024. Across the five seed payloads per run, all 1,110 terminal arm records carry the corresponding PCA split metadata. The observed train/test row counts are 80/120 for 40/60 and 160/40 for 80/20. The payload metadata identifies PCA on raw, unstandardized features and marks the split as transductive.

The PCA construction is transductive with respect to raw feature rows: PC1 ordering uses the feature matrix to define the split, while targets do not construct the split. The manuscript therefore labels the protocol as PCA-directed PC1, not random, and retains the transductive-protocol disclosure. These results must not be conflated with the separate random-split DeFi collections.

## What the 74-equation matrix actually computes

The matrix analyses each equation separately. For a given equation and split, it forms the available matched seed-pair differences and performs an exact two-sided sign-flip test for that equation. It also reports equation-specific mean/median differences, wins/losses/ties, pair coverage, and multiplicity-adjusted p-values across 74 equation tests.

With five non-zero paired differences, there are (2^5=32) sign configurations. The smallest attainable two-sided exact p-value is (2/32=0.0625). Fewer than five pairs, or ties/zero differences, make the resolution coarser. Therefore an equation with five non-zero differences all pointing in the same direction still cannot cross (p<0.05). The matrix's statement that no equation is significant is consequently constrained by the design's p-value resolution; it is not evidence that the methods are equivalent or that every equation has zero effect.

The matrix reports at least one matched pair for:

| Comparison | PCA-directed PC1 40/60 | PCA-directed PC1 80/20 |
|---|---:|---:|
| Hypatia vs PySR | 52/74 equations | 47/74 equations |
| Hypatia vs noLLM | 48/74 equations | 43/74 equations |

For the primary Hypatia-vs-noLLM contrast, these 48/43 equation counts correspond to the equation-cluster counts in the overall analysis, while 211/193 counts the underlying matched seed pairs. The matrix's per-equation p-values and the primary analysis's overall family-level p-value answer different questions. Holm adjustment across the 74 equation-specific tests does not turn those per-equation tests into a global test of the average effect.

## Recommended manuscript treatment

Keep the overall family-level analysis as the primary inferential result, with the following clarifications in the next manuscript edit:

1. Define the cluster as the equation ID. Explicitly state that the estimate is the unweighted mean of equation-specific means of available matched seed differences.
2. Label the 95% interval as a bootstrap over equation IDs and the p-value as a Monte Carlo equation-mean sign-flip test. Record the number of bootstrap draws, permutations, and random seeds in the analysis provenance.
3. Label the reported median as the pooled matched seed-pair median. Consider adding the median equation mean as a complementary cluster-level summary.
4. Report the 48/74 and 43/74 primary-contrast equation coverage and the 211/193 matched-pair counts next to the estimate. Keep completion rates and failure categories visible as a separate outcome family.
5. Present the equation-by-equation matrix as exploratory/sensitivity analysis. State that five seeds do not provide sufficient exact-test resolution for a 0.05 equation-level claim and that non-significance is not equivalence.
6. Do not splice the equation-specific exact p-values into the overall family-level table, and do not call the family-level Monte Carlo sign-flip p-value an exact test.
7. Correct the manuscript's former 'Random 40/60' and 'Random 80/20' labels to PCA-directed PC1 labels; do not substitute random-split results from a different collection.
8. Preserve the scientific interpretation: the intervention is enabling LLM proposal generation within the same symbolic-discovery pipeline, conditional on completion for predictive-quality comparisons. It is not an LLM-vs-NN experiment.

## Archived-run protocol verification

The archived workflow manifests and all per-seed payloads were checked directly:

| Evidence | PCA-directed PC1 40/60 | PCA-directed PC1 80/20 |
|---|---:|---:|
| Workflow run | [47379608877](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379608877) | [47379653394](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379653394) |
| Artifact ID | `15863576639` | `15863446774` |
| Manifest protocol | `pca_4060_pc1` | `pca_8020_pc1` |
| Seed payloads | 5 | 5 |
| Terminal arm records | 1,110 | 1,110 |
| Records carrying PCA metadata | 1,110 | 1,110 |
| Train/test rows per record | 80 / 120 | 160 / 40 |

Both manifests declare `validated: true`, cover all 74 equations and seeds 42, 99, 123, 777, and 2024, and identify PCA on raw, unstandardized features. The payloads mark the split as transductive. The manuscript's previous random-split labels were therefore incorrect; the corrected labels now match the archived protocol identifiers.

## Remaining verification limits

This is a source-level reconciliation of the committed implementation and report definitions. It is not an independent numerical rerun from the archived per-seed JSON/CSV artifacts. The reported table values above were read from the current manuscript/report; this PR does not claim to have regenerated them. Before publication, a separate reproducibility check should rerun the pinned aggregator against the exact archived artifact payloads, confirm its output byte-for-byte or numerically against the reported values, and archive the command, artifact IDs/digests, aggregator commit, and resulting summary.

## Files and outputs left unchanged

- `docs/reports/hypatiax_74_equation_evidence_matrix.md`
- archived per-seed records and aggregate outputs
- all numeric estimates, confidence intervals, p-values, and completion-rate values

The manuscript protocol labels and provenance description were corrected; no numerical result was recalculated or changed. No benchmark was launched.
