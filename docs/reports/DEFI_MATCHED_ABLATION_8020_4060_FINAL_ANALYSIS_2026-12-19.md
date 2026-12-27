# DeFi matched-ablation analysis: PCA 40/60 versus PCA 80/20

**Analysis date:** 2026-12-19  
**Scope:** independent record-level audit of the 1,110-record PCA 80/20 campaign and comparison with the 1,110-record PCA 40/60 campaign.  
**Execution:** analysis and documentation only. No experiment workers were launched and no benchmark was rerun.

## Executive findings

1. The PCA 80/20 campaign contains 1,110 terminal records (74 equations × five seeds × three arms), and its aggregate manifest reports `validated: true` with no validation errors. All 1,110 records carry verified source provenance.
2. The 80/20 primary LLM-toggle comparison does **not** establish a predictive benefit from enabling LLM proposals: Hypatia minus Hypatia-noLLM has mean ΔR² = +1.1545, 95% equation-family-cluster bootstrap interval [−0.0294, +3.3555], and equation-mean sign-flip p = 0.3531. The median of the pooled matched seed-pair differences is zero.
3. The LLM-enabled arm has lower completion than no-LLM at 80/20: 290/370 (78.4%) versus 330/370 (89.2%). PySR-only completes 370/370.
4. The newer PCA 40/60 campaign has 0/370 completed no-LLM records. All 370 fail with the same `AttributeError: 'SymbolicEngine' object has no attribute '_predict_from_equation'`. A 40/60 LLM-toggle predictive contrast is therefore not estimable from this campaign.
5. The 80/20 complete-case comparisons against PySR-only favour PySR-only: Hypatia − PySR mean ΔR² = −14.8099 (Holm-adjusted p = 0.0091); Hypatia-noLLM − PySR mean ΔR² = −15.5921 (Holm-adjusted p = 0.0017). These are completed-pair predictive-quality contrasts, not all-attempt performance or a direct LLM-only comparison.
6. The 40/60 and 80/20 records are not a fully paired split-ratio experiment. Test/train indices differ for all 370 equation–seed groups, and 13 groups also have different dataset and target hashes. Five of those 13 also have different feature hashes. Cross-split differences must remain descriptive.
7. The existing manuscript table cites earlier archived runs (47379608877 and 47379653394). Those earlier numbers are a separate artifact generation and must not be pooled with or silently replaced by the newer campaign checkpoints.

## Data sources and run identity

### PCA 80/20

- Campaign: `defi74-auto-8020-49876785523`
- Campaign-start workflow dispatch: [run 49876785523](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49876785523)
- Artifact-only finalization and validation: [run 50519812581](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50519812581)
- Campaign branch: [benchmark/defi-stats/defi74-auto-8020-49876785523-8020](https://github.com/sednabcn/LLM-HypatiaX-REPRO/tree/benchmark/defi-stats/defi74-auto-8020-49876785523-8020/defi_stats_checkpoints/defi74-auto-8020-49876785523)
- Raw records: [case_seed_records.csv](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/benchmark/defi-stats/defi74-auto-8020-49876785523-8020/defi_stats_checkpoints/defi74-auto-8020-49876785523/8020/exp1_hypatiax_stats_8020_multiseed/case_seed_records.csv)
- Summary: [summary.json](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/benchmark/defi-stats/defi74-auto-8020-49876785523-8020/defi_stats_checkpoints/defi74-auto-8020-49876785523/8020/exp1_hypatiax_stats_8020_multiseed/summary.json)
- Report: [report.md](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/benchmark/defi-stats/defi74-auto-8020-49876785523-8020/defi_stats_checkpoints/defi74-auto-8020-49876785523/8020/exp1_hypatiax_stats_8020_multiseed/report.md)
- Manifest: [exp1_hypatiax_stats_8020_manifest.json](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/benchmark/defi-stats/defi74-auto-8020-49876785523-8020/defi_stats_checkpoints/defi74-auto-8020-49876785523/8020/exp1_hypatiax_stats_8020_manifest.json)

The manifest records 74 equations, seeds 42, 99, 123, 777, and 2024, 1,110 expected and observed arm records, `validated: true`, and an empty validation-error list. All 1,110 CSV records have `provenance_status=verified_source_hashes` and share one source-identity fingerprint. The artifact-only finalization run validated and committed the existing results; its experiment-worker job was skipped. It must not be described as a new experiment execution.

### PCA 40/60

- Campaign: `defi74-auto-4060-49375238503`
- Campaign-start workflow dispatch: [run 49375238503](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49375238503)
- Raw records: [case_seed_records.csv](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/defi-4060-checkpoint/exp1_hypatiax_stats_4060_multiseed/case_seed_records.csv)
- Summary: [summary.json](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/defi-4060-checkpoint/exp1_hypatiax_stats_4060_multiseed/summary.json)
- Manifest: [checkpoint_manifest_4060.json](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/defi-4060-checkpoint/checkpoint_manifest_4060.json)

The manifest reports all four families, all five seeds, 74 equations, and `validated: true`. However, the 40/60 `case_seed_records.csv` has no `source_provenance` column. Its structural validation status is not equivalent to the strict per-record source-provenance validation applied to the 80/20 campaign. The campaign-start workflow's head SHA is `b167a435f71d6a5bafddeb26bc9372843fb1fb64`; that run-level SHA does not replace missing per-record provenance.

## Protocol and matching audit

Both campaigns are PCA-directed PC1 splits on raw, unstandardized features, with transductive feature-informed ordering:

| Property | PCA 40/60 | PCA 80/20 |
|---|---:|---:|
| Train rows per standard equation | 80 | 160 |
| Test rows per standard equation | 120 | 40 |
| Seeds | 42, 99, 123, 777, 2024 | same |
| Equations | 74 | 74 |
| Arm records | 1,110 | 1,110 |
| Protocol identifier | `pca_4060_pc1` | `pca_8020_pc1` |

Within each split, all three arms have identical dataset, feature, target, train-index, validation-fit-index, validation-index, and test-index hashes for all 370 equation–seed groups. This supports the within-split matched-arm comparisons. Across split protocols, train and test index hashes differ for all 370 groups, as expected from the different holdout fractions.

Across the 370 shared equation–seed keys between the two campaigns:

- Dataset hash matches: 357/370.
- Feature hash matches: 365/370.
- Target hash matches: 357/370.
- Test-index hash matches: 0/370.
- Train-index hash matches: 0/370.

The 13 dataset/target mismatches are:

| Seed | Equation | Feature hash also differs? |
|---:|---|---|
| 99 | Borrowing Interest | No |
| 99 | Spot price from AMM reserve | Yes |
| 99 | Gamma of option | No |
| 123 | Borrowing Interest | No |
| 123 | Spot price from AMM reserve | Yes |
| 123 | Gamma of option | No |
| 123 | Spot price from AMM | Yes |
| 123 | Reserve ratio | Yes |
| 123 | Black-Scholes Put Price | No |
| 123 | Put-call parity | No |
| 777 | Borrowing Interest | No |
| 777 | Spot price from AMM reserve | Yes |
| 777 | Gamma of option | No |

Therefore, the 40/60-versus-80/20 comparison is not a pure split-ratio intervention on identical generated data. It is suitable for protocol-specific descriptive comparison, not a paired causal claim about changing only the holdout fraction.

## Record-level completion and failure audit

### Completion

| Split | Arm | Attempts | Completed | Failed | Completion |
|---|---|---:|---:|---:|---:|
| PCA 40/60 | PySR-only | 370 | 369 | 1 | 99.7% |
| PCA 40/60 | Hypatia + LLM | 370 | 248 | 122 | 67.0% |
| PCA 40/60 | Hypatia no-LLM | 370 | 0 | 370 | 0.0% |
| PCA 80/20 | PySR-only | 370 | 370 | 0 | 100.0% |
| PCA 80/20 | Hypatia + LLM | 370 | 290 | 80 | 78.4% |
| PCA 80/20 | Hypatia no-LLM | 370 | 330 | 40 | 89.2% |

### Failure categories

**PCA 40/60**

- PySR-only: one invalid outer-test prediction.
- Hypatia: 45 candidate invalid/non-finite prediction failures and 77 unsupported-expression (`BinOp`) replay failures.
- Hypatia no-LLM: 370 identical missing-method `AttributeError` failures. This is a systematic implementation defect; it makes the arm's predictive quality unobserved, not zero.

**PCA 80/20**

- PySR-only: no failures.
- Hypatia: 55 invalid/non-finite prediction failures, 23 invalid selected fit-space prediction failures, and two exponent-limit failures.
- Hypatia no-LLM: 39 invalid selected fit-space prediction failures and one exponent-limit failure.

The 80/20 no-LLM arm is now executable, but it still has 40 failed attempts. Completion is a separate reliability outcome and should not be merged with conditional predictive accuracy.

### Completion by seed

| Seed | 40/60 PySR | 40/60 Hypatia | 40/60 no-LLM | 80/20 PySR | 80/20 Hypatia | 80/20 no-LLM |
|---:|---:|---:|---:|---:|---:|---:|
| 42 | 74 | 51 | 0 | 74 | 58 | 67 |
| 99 | 74 | 48 | 0 | 74 | 58 | 66 |
| 123 | 73 | 51 | 0 | 74 | 59 | 66 |
| 777 | 74 | 48 | 0 | 74 | 57 | 64 |
| 2024 | 74 | 50 | 0 | 74 | 58 | 67 |

## Predictive-score distribution

All values below are conditional on completed records. R² is bounded above by one but unbounded below; a median at one can coexist with a strongly negative mean when a small number of catastrophic errors occur.

| Split | Arm | Mean test R² | Median test R² | Negative R² | R² below −10 | Minimum test R² |
|---|---|---:|---:|---:|---:|---:|
| PCA 40/60 | PySR-only | +0.0149 | 1.0000 | 36/369 | 14/369 | −32.48 |
| PCA 40/60 | Hypatia + LLM | −0.9495 | 1.0000 | 18/248 | 8/248 | −303.00 |
| PCA 40/60 | Hypatia no-LLM | n/a | n/a | n/a | n/a | n/a |
| PCA 80/20 | PySR-only | −0.1743 | 1.0000 | 32/370 | 9/370 | −63.34 |
| PCA 80/20 | Hypatia + LLM | −15.5567 | 1.0000 | 58/290 | 27/290 | −3,116.19 |
| PCA 80/20 | Hypatia no-LLM | −15.6345 | 1.0000 | 90/330 | 34/330 | −3,116.19 |

The ceiling-saturated medians are not a sufficient performance summary. The large negative tails, failure denominators, and paired contrasts must be shown. The 80/20 Hypatia and no-LLM arms each have severe negative outliers; their conditional means are strongly negative despite medians near one.

The domain breakdown shows that the 80/20 completion burden is concentrated in lending (Hypatia 25/45 failures; no-LLM 13/45) and AMM (Hypatia 17/65; no-LLM 11/65). The negative-score tail is concentrated in derivatives (26/50 negative PySR scores and 27/50 for each Hypatia arm) and AMM (24/48 Hypatia and 31/54 no-LLM). These domain concentrations are hidden by a single pooled median and should be retained in any domain-level follow-up.

Median elapsed time (all attempted records) was 16.98 s, 209.14 s, and 293.66 s for 40/60 PySR, Hypatia, and no-LLM respectively; and 15.93 s, 245.32 s, and 358.01 s for the corresponding 80/20 arms. These are descriptive only: budgets, execution paths, retries, and failure endpoints are not established as a controlled runtime comparison. The 40/60 no-LLM runtime is especially not comparable because every attempt failed in the same replay method.

## Matched inferential results

*Correction (2026-12-27): the aggregator applied the Holm step-down in contrast-name order. The adjusted values here are corrected. The `summary.json` files on the campaign branch keep the original values; see `DEFI_8020_HOLM_CORRECTION_2026-12-27.json`.*

The repository aggregator first forms each equation's available completed seed-pair differences, averages those differences within equation, then gives each represented equation equal weight in the overall mean. The confidence interval resamples equation means; the sign-flip test flips equation means. The reported median is the median of pooled matched seed-pair differences, so it has a different weighting unit from the mean and confidence interval. Failed attempts are not imputed.

### PCA 40/60

The primary Hypatia-versus-no-LLM contrast is **not estimable**: no no-LLM attempt completed.

The available Hypatia-minus-PySR completed-pair contrast is:

- 57 equation families; 247 matched seed pairs.
- Mean ΔR² = −2.7668; pooled-pair median = 0.
- 95% equation-family-cluster bootstrap interval [−8.6501, +0.6439].
- Sign-flip p = 0.4297 (Holm-adjusted p = 0.4297).

This comparison is not statistically significant. It is secondary to the unavailable LLM-toggle contrast.

### PCA 80/20

| Contrast (first minus second) | Equation families | Matched seed pairs | Mean ΔR² | Pooled-pair median | 95% cluster CI | Sign-flip p | Holm p |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hypatia − no-LLM | 60 | 290 | +1.1545 | 0.0000 | [−0.0294, +3.3555] | 0.3531 | — |
| Hypatia − PySR | 60 | 290 | −14.8099 | 0.0000 | [−37.4774, −1.6780] | 0.0091 | 0.0091 |
| no-LLM − PySR | 70 | 330 | −15.5921 | approximately 0 | [−36.5464, −3.4280] | 0.00085 | 0.0017 |

The primary LLM-toggle interval crosses zero and its p-value is not significant. There is no demonstrated incremental predictive-quality benefit from enabling LLM proposals at PCA 80/20. The two secondary PySR comparisons are negative for Hypatia and no-LLM relative to PySR and remain significant under the reported Holm adjustment. These are completed-pair comparisons and should be interpreted with the completion and catastrophic-tail data above.

## Earlier archived matched-ablation generation

The current manuscript's previous table reports earlier archived runs:

- PCA 40/60: run 47379608877, 48 equation families, 211 pairs, mean ΔR² +0.1282, 95% CI [−0.0125, +0.4013], p = 0.9262; completion 240/370 Hypatia and 218/370 no-LLM.
- PCA 80/20: run 47379653394, 43 equation families, 193 pairs, mean ΔR² +1.8759, 95% CI [−0.0647, +5.6924], p = 0.4971; completion 217/370 Hypatia and 203/370 no-LLM.

These are earlier artifacts, not the current 49375238503 / 49876785523 campaign generation. The large changes in completion and the 40/60 no-LLM all-failure mode show that the generations are not interchangeable. Preserve their run identities and do not average, pool, or substitute their statistics without a separately justified lineage analysis.

## Research-goal assessment

### What the evidence supports

- The DeFi runner can produce a complete, provenance-validated five-seed, 74-equation, three-arm PCA 80/20 dataset.
- The within-80/20 arm comparisons are matched on the same dataset and ordered train/validation/test indices for each equation and seed.
- The 80/20 primary contrast does not show a statistically persuasive incremental predictive benefit from LLM proposals.
- At 80/20, PySR-only has the highest completion and is favoured in the reported completed-pair R² contrasts against both Hypatia arms.
- The 40/60 no-LLM replay defect is reproducible and precisely localized by its identical failure signature.

### What remains unconfirmed

- A valid current-generation 40/60 LLM-enabled versus no-LLM predictive comparison.
- A causal effect of changing the split ratio from 40/60 to 80/20.
- Generalization beyond this 74-equation DeFi catalogue and these five seeds.
- A benefit of an LLM–NN blend: this DeFi ablation is a symbolic-discovery LLM-proposal toggle, not an independent neural-network baseline or a blend experiment.
- A neural-network regularisation effect or the causal contribution of individual routing gates.

### Drawbacks and limitations

1. The 40/60 no-LLM arm is unusable for predictive inference because of a software replay failure.
2. The 40/60 CSV lacks per-record source provenance; the 80/20 campaign has substantially stronger provenance evidence.
3. The two split campaigns differ in all train/test indices and in dataset/target hashes for 13 equation–seed groups.
4. The 80/20 R² distributions are heavy-tailed and include catastrophic negative values; medians at one conceal this instability.
5. Complete-case paired estimates condition on successful evaluation. Completion must remain a co-primary reliability outcome, not a footnote.
6. Runtime values are not controlled speed comparisons.
7. Five seeds quantify within-equation stochasticity; they do not turn 74 equation families into 370 independent scientific units.
8. Non-significance is not evidence of equivalence. No equivalence margin was pre-registered or tested.

## Publication recommendations

- Use the current PCA 80/20 result as the primary matched LLM-toggle result, with the exact estimate, interval, p-value, completion rates, and failure-aware distribution.
- Report the current PCA 40/60 campaign as a failed/unevaluable LLM-toggle replication; do not report a no-LLM predictive score or infer zero performance.
- Keep the earlier 473796 runs in a clearly labelled historical-artifact note.
- Do not describe either PCA split as random.
- Do not combine these DeFi results with the Core-15 ablation, predictor-routing reconstruction, or random-split DeFi collections.
- Do not claim that LLM proposals improve predictive accuracy, extrapolation, reliability, runtime, or neural-network regularisation on the basis of these records.
- A future 40/60 confirmation would require a corrected no-LLM replay implementation, explicit run/source pinning, per-record provenance, and a new pre-specified run. No such rerun was performed for this report.

## Reproduction note

Record-level counts, failure categories, per-seed completion, R² distribution summaries, within-split test-index matching, and cross-split hash matching were independently recomputed from the committed CSV files. The inferential estimates and resampling p-values above are taken from the committed 80/20 and 40/60 aggregate summaries; the aggregator implementation was inspected to document its equation-cluster weighting and pooled-pair median convention, but the 10,000 bootstrap and 20,000 permutation draws were not independently regenerated with a second statistical implementation.
