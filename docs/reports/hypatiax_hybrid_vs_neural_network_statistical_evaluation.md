# HypatiaX Hybrid vs Neural Network: Performance and Statistical Evaluation

**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**PCA evaluation:** `exp1_pca_seeds`, five seeds (42, 99, 123, 777, 2024)  
**Ablation evaluation:** `exp1_ablation_seeds`, five seeds (42, 99, 123, 777, 2024)  
**Ablation run:** [GitHub Actions run 46172874606](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606)

## 1. Executive summary

**Latest conclusion (2026-12-04): the DeFi matched ablation does not demonstrate a statistically reliable predictive benefit from enabling LLM proposals in HypatiaX.** The primary paired Hypatia-minus-Hypatia-noLLM point estimates are positive in both split protocols (+0.1282 for 40/60 and +1.8759 for 80/20), but both equation-family-clustered 95% confidence intervals include zero, both median paired differences are zero, and both family-level sign-flip tests are non-significant (p=0.9262 and p=0.4971). The LLM-enabled arm has somewhat higher completion rates (+6.0 percentage points in 40/60 and +3.8 points in 80/20), but its absolute completion remains low (58.6–64.9%).

This DeFi ablation compares the full HypatiaX pipeline with LLM proposal generation enabled against the same HypatiaX pipeline with LLM proposal generation disabled. **The no-LLM arm is not a standalone NN-only model, and the full arm is not an LLM-only model.** The experiment therefore estimates the incremental LLM-proposal contribution conditional on the rest of the HypatiaX pipeline; it does not independently establish an LLM-versus-NN comparison or a Gate 1 effect unless Gate 1 is exactly this toggle.

The earlier PCA hybrid-versus-NN benchmark and Core-15 ablation remain separate experiments and are not pooled with the new 74-equation DeFi results. The PCA experiment's equation-family analyses did not establish broad superiority. The Core-15 ablation likewise showed uneven full-Hypatia outcomes and no established incremental LLM benefit. Taken together, the evidence supports a cautious conclusion: infrastructure and aggregate integrity are reproducible, but predictive superiority and the causal contribution of the LLM or individual gates remain unproven.

**Recommended direction:** proceed with a focused, matched Gate 1 / LLM-NN contribution study now, then evaluate the remaining gates one at a time. Fix only defects that threaten the validity or reliability of those comparisons; do not allow open-ended minor repairs to delay the scientific evaluation. Full details and the staged plan are in Section 6.

## 2. PCA 40/60 benchmark

| Metric | Hybrid | Neural network |
|---|---:|---:|
| Mean test R² | 0.96044 | 0.95876 |
| Difference | +0.00168 | — |

Reported significance tests:

| Test | p-value | Interpretation |
|---|---:|---|
| Paired t-test, 355 individual cases | 0.0247 | Significant under an independence assumption |
| Paired t-test, 71 equation-family means | 0.2532 | Not significant |
| Wilcoxon signed-rank, 71 equation-family means | 0.1797 | Not significant |

The individual-case test should not be interpreted as definitive if observations from the same equation family across seeds are correlated. The equation-family analysis is more conservative for a claim about general performance across equations.

The earlier case-level summary also reported improvements concentrated in LP fee earnings (hybrid 0.9988, NN 0.8964; difference +0.1024) and Constant Product Price Impact (0.9965 versus 0.9796; +0.0169). These figures should be checked against the underlying paired records before publication, particularly the claim that all other equation-family differences are zero.

## 3. Existing Core-15 ablation experiment

### 3.1 Run integrity and scope

Run 46172874606 completed successfully. The dispatcher launched five child runs for seeds 42, 99, 123, 777 and 2024; all five completed successfully. The gather/aggregation step validated 15 equation families × 5 seeds = 75 equation-seed units and wrote:

- `hypatiax/data/results/ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json`
- `hypatiax/data/results/ablation/exp1_ablation_multiseed/exp1_ablation_multiseed_summary.json`
- `hypatiax/data/results/ablation/exp1_ablation_multiseed/exp1_ablation_multiseed_case_seed_records.csv`
- `hypatiax/data/results/ablation/exp1_ablation_multiseed/exp1_ablation_multiseed_report.md`

The aggregate records 225 arm results. The three arms are:

- `pysr_only`: PySR-only baseline.
- `hypatia`: full Hypatia arm.
- `hypatia_nollm`: Hypatia with the LLM contribution disabled.

The source revision recorded by the aggregate is `a0a437d7708bbcb61cfbafb8bc772bebc72b74c9`; benchmark script SHA-256 is `2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e`.

### 3.2 Per-seed descriptive test R²

| Seed | PySR only | Hypatia | Hypatia no-LLM |
|---:|---:|---:|---:|
| 42 | 0.9825 | 0.9912 | 0.9950 |
| 99 | 0.9653 | 0.9721 | 0.9967 |
| 123 | 0.9884 | 0.9932 | 0.9973 |
| 777 | 0.9891 | 0.6096 | 0.9974 |
| 2024 | 0.9882 | 0.9962 | 0.9962 |

These are means over successful test evaluations within each seed and arm, not fully paired means over a fixed common set of equations. The number of successful test rows differs by arm:

| Arm | Successful test rows across five seeds |
|---|---:|
| PySR only | 75/75 |
| Hypatia | 57/75 |
| Hypatia no-LLM | 61/75 |

Failures must remain visible. Comparing the means without accounting for the different success populations risks selection bias. In particular, the Hypatia result for seed 777 (mean 0.6096) is a substantial warning signal; its median for that seed is 0.9973, indicating that a small number of very poor/negative outcomes materially depress the mean.

### 3.3 Far-OOD findings

The existing aggregate's mean far-OOD R², averaged at seed level, is:

| Contrast | Mean of seed-level mean Δ far-OOD R² | Sample SD |
|---|---:|---:|
| Hypatia − PySR | -0.6327 | 2.6207 |
| Hypatia − Hypatia no-LLM | -1.2804 | 2.8677 |
| Hypatia no-LLM − PySR | +0.3290 | 0.5228 |

These are descriptive contrasts, not pooled inferential tests. The large standard deviations and negative outlier behaviour make the means sensitive to extreme extrapolation failures. The aggregate report deliberately does not claim statistical significance.

The far-OOD paired equation-level counts also vary by seed and arm. Therefore, these contrasts are not based on an identical complete set of equation-seed observations in every arm.

### 3.4 Interpretation of the ablation

The Core-15 ablation does **not** currently show that adding the LLM improves the no-LLM Hypatia system on average. In the available descriptive far-OOD contrasts, Hypatia is below Hypatia no-LLM by a mean of 1.2804 R² points at the seed-mean level, with high variability. Test-R² means are also generally higher for the no-LLM arm in four of five seeds; seed 777 is particularly poor for full Hypatia.

This is not proof that LLM use is harmful: the arm success counts differ, paired populations are incomplete, and extreme outcomes dominate means. It is, however, evidence that the LLM contribution cannot be assumed to explain the positive PCA hybrid-vs-NN difference. The Core-15 ablation has different tasks and comparators from the PCA DeFi experiment, so it is not a direct decomposition of the PCA result.

The ablation's `hypatia_nollm` arm is the relevant comparison for estimating the incremental LLM contribution within that pipeline. The contrast `hypatia` versus `hypatia_nollm` is not a pure architecture comparison unless all other settings and selection/evaluation conditions are matched.

## 4. Statistical limitations and required follow-up

1. **Use complete paired populations.** For each equation and seed, compare arms only on matched cases, while separately reporting failures and coverage. Do not silently drop failures or compare arm means computed on different successful subsets.
2. **Cluster by equation family.** Resample equation families and retain all seed/arm observations within each selected family. Report cluster-bootstrap confidence intervals for paired differences.
3. **Report robust metrics.** Include median paired differences, MAE, RMSE, and tail/failure rates alongside R². R² can be highly sensitive to extreme extrapolation outcomes.
4. **Separate interpolation and extrapolation.** Report ordinary test and far-OOD results independently.
5. **Keep experiments distinct.** The 15-family Core-15 ablation cannot be pooled with the 71-family PCA DeFi benchmark. A direct causal decomposition requires running all relevant arms on the same DeFi equation set, same splits, seeds, and scoring procedure.
6. **Investigate seed 777 and failures.** Trace the Hypatia failures and the very low seed-level mean before making aggregate claims.

## 5. Conclusions

- The five-seed PCA 40/60 benchmark has a small positive hybrid mean-R² difference (+0.00168). Its individual-case paired t-test is significant (p=0.0247), but equation-family-level tests are not (p=0.2532 and p=0.1797). Broad statistical superiority is therefore unproven.
- The existing Core-15 ablation is complete and should have been included in the initial investigation. It shows strong performance for the no-LLM Hypatia arm on successful test rows, but materially uneven full-Hypatia results and concerning far-OOD variability.
- The ablation does not validate the claim that the LLM component causes the PCA hybrid advantage. It also does not directly test the PCA DeFi hybrid against its NN comparator.
- The next step is a matched, complete-case and failure-aware paired analysis of the Core-15 records, followed by a DeFi-specific ablation if the goal is to identify the source of the PCA DeFi improvement.

**Overall research position:** promising in-distribution benchmark performance, but no established general statistical superiority of the hybrid or incremental benefit of the LLM component. Further matched and cluster-aware evaluation is required.


## 6. Updated DeFi matched ablation: 74 cases, five seeds, two split protocols (2026-12-04)

This section adds the completed DeFi matched ablation and updates the research decision. It does not replace or pool the earlier Core-15 or 71-family PCA experiments; they are distinct populations and protocols.

### 6.1 Scope and integrity

Two independently validated DeFi aggregates were evaluated:

- 40/60: [GitHub Actions run 47379608877](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379608877), artifact 15863576639.
- 80/20: [GitHub Actions run 47379653394](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47379653394), artifact 15863446774.

Each split contains 74 DeFi equations, five fixed seeds (42, 99, 123, 777, 2024), and three arms: 370 attempts per arm and 1,110 terminal arm records overall. Both manifests report `validated: true`, 1,110 observed records, and no validation errors. This establishes record coverage and aggregate integrity; it does not establish model quality.

The primary contrast is `hypatia - hypatia_nollm`. Under the experiment contract, these arms use the same HypatiaX stages, gates, budgets, and non-LLM candidate sources; only LLM proposal generation is enabled in `hypatia`. Thus this is the closest available estimate of the incremental contribution of LLM proposals within the HypatiaX pipeline. **`hypatia_nollm` is not a standalone neural-network-only arm, and `hypatia` is not a standalone LLM-only arm.** This experiment therefore does not independently estimate the value of an NN versus an LLM, nor does it isolate Gate 1 unless Gate 1 is exactly the LLM proposal toggle and all other stages remain unchanged.

### 6.2 Completion and reliability

| Split | Arm | Completed / attempts | Completion |
|---|---|---:|---:|
| 40/60 | PySR only | 370 / 370 | 100.0% |
| 40/60 | Hypatia (LLM proposals) | 240 / 370 | 64.9% |
| 40/60 | Hypatia no-LLM | 218 / 370 | 58.9% |
| 80/20 | PySR only | 370 / 370 | 100.0% |
| 80/20 | Hypatia (LLM proposals) | 217 / 370 | 58.6% |
| 80/20 | Hypatia no-LLM | 203 / 370 | 54.9% |

The LLM-enabled arm has a modestly higher completion rate than the no-LLM arm in both splits (+6.0 and +3.8 percentage points respectively). However, both Hypatia variants fail on a large fraction of attempts, while PySR completes all attempts. This is a reliability signal, not proof of better predictive performance. Failures are retained as outcomes and are not assigned fabricated R² values.

### 6.3 Primary LLM incremental-effect analysis

| Split | Matched equation families | Matched seed pairs | Mean paired ΔR² | Median ΔR² | 95% family-cluster CI | Sign-flip p |
|---|---:|---:|---:|---:|---:|---:|
| 40/60 | 48 | 211 | +0.1282 | 0.0000 | [-0.0125, +0.4013] | 0.9262 |
| 80/20 | 43 | 193 | +1.8759 | 0.0000 | [-0.0647, +5.6924] | 0.4971 |

The point estimates favour the LLM-enabled arm, but both confidence intervals include zero, both medians are zero, and neither sign-flip test provides evidence of a reliable positive effect. The large difference between the 40/60 and 80/20 point estimates, alongside wide intervals, also cautions against interpreting the mean alone. Pair counts are smaller than the full 370 because inference requires both Hypatia arms to complete for a given equation/seed; the separate completion table must therefore accompany every quality estimate.

### 6.4 Secondary comparisons and predictive-quality caveats

The secondary Hypatia-versus-PySR and Hypatia-noLLM-versus-PySR contrasts are also inconclusive: their cluster-bootstrap intervals include zero in both splits, and Holm-adjusted p-values are 1.000 (40/60) and 0.517 (80/20). PySR is useful as an external reference, but it is not the primary scientific comparator for the LLM contribution.

Completed-run mean test R² is highly sensitive to extreme negative outcomes, particularly in the 80/20 split. For example, completed-run mean R² is -29.03 for Hypatia and -33.08 for Hypatia-noLLM, despite medians being near 1 for many cases. These means are conditional on completion and use different successful subsets; they must not be read as unbiased all-attempt comparisons. Report completion, matched-pair metrics, medians, MAE/RMSE, negative-R² frequency, and tail outcomes together.

The failure audit identifies unsupported expression AST `BinOp` nodes as the dominant failure category, with additional invalid/non-finite predictions and feature-name/namespace mismatches. This is a material reliability limitation, not a cosmetic implementation detail. It should be addressed enough to make the next controlled comparison interpretable, but the project should avoid an open-ended parser-rewrite detour before testing the remaining gates.

The split protocol uses raw-feature PC1 to construct the ordering and is explicitly transductive: PCA can inspect the feature rows used to define the split, while target labels remain reserved for model fitting/validation and final scoring. This is not target-label leakage under the documented contract, but conclusions should be described as transductive split performance rather than strict inductive generalization to wholly unseen feature distributions.

### 6.5 Updated scientific conclusion

The completed DeFi experiment supports three conclusions:

1. **No demonstrated predictive benefit from enabling LLM proposals yet.** The primary paired point estimates are positive in both splits, but their medians are zero, confidence intervals include zero, and the family-level sign-flip tests are not significant. The evidence is compatible with no incremental effect and does not justify claiming that the LLM improves predictive accuracy.
2. **A possible reliability benefit is visible, but remains modest.** The LLM-enabled arm completes more attempts than the no-LLM arm in both splits. This is worth investigating as a separate outcome, but the absolute completion rates remain too low for a strong system-level claim.
3. **The experiment does not establish that HypatiaX beats an NN-only model or that Gate 1 is independently beneficial.** The current no-LLM arm is the same HypatiaX pipeline with LLM proposal generation disabled; it is not an NN-only comparator. A Gate-specific causal claim requires a gate-on/gate-off contrast with all other settings held fixed.

**Primary conclusion for the report:** the infrastructure and data validation are now reproducible, but the scientific evidence for an incremental LLM predictive advantage is inconclusive. HypatiaX's main current weakness is execution reliability. PySR is a useful external baseline, but the decisive next question is the contribution of the LLM and the individual HypatiaX gates, not simply whether the system beats PySR.

### 6.6 Recommended research path: investigate the LLM/NN contribution now, without over-investing in minor repairs

I recommend the second path: move to a focused LLM/NN and gate-contribution evaluation now, while making only the technical corrections necessary to preserve validity. Do not spend an open-ended period polishing every parser edge case before progressing to the remaining gates.

The next work should be staged:

1. **Freeze this DeFi result as the baseline.** Preserve both validated aggregates and their raw records; do not overwrite them with repaired reruns.
2. **Run a focused Gate 1 ablation.** Compare the same base pipeline with Gate 1 disabled and enabled, holding data, splits, seeds, budgets, candidate sources, and all other gates constant. If Gate 1 is the LLM proposal mechanism, explicitly verify that the only treatment difference is the LLM proposal path.
3. **Make the comparator semantics explicit.** If the research question is LLM versus NN, include a genuine NN-only arm and, if meaningful for the architecture, an LLM-only arm. Do not relabel `hypatia_nollm` as NN-only without confirming its implementation.
4. **Use two co-primary outcome families:** (a) completion/reliability, with failure categories and runtime; and (b) predictive quality on matched completed pairs, with R², MAE, RMSE, medians, tail metrics, and equation-family-clustered uncertainty. Never hide failed attempts or impute a numeric score for them.
5. **Fix only validity-blocking defects.** Prioritize the unsupported `BinOp` evaluator, non-finite prediction handling, and feature namespace mismatches where they prevent a fair Gate 1 comparison. Avoid unrelated refactoring or broad tuning during this stage.
6. **Then evaluate the remaining gates one at a time.** Keep a common benchmark protocol and add one controlled gate-on/gate-off contrast per stage. After the six-gate evaluation, run a final integrated-system comparison to test interactions and cumulative value.

This plan balances scientific rigor with project progress: it does not treat current inconclusive results as success, but it also avoids delaying the remaining gate evaluations for a potentially endless sequence of low-impact repairs.


### 6.7 Exploratory equation-by-equation results: do not assume A/B/C/D are homogeneous

The A/B/C/D labels are workflow partitions used to dispatch or recover batches. They are **not validated scientific classes**, and this analysis makes no assumption that equations within any partition share behaviour. The unit of analysis here is the individual equation case (74 distinct `equation_id` values), not the A/B/C/D partition.

For each split, we pivoted the raw `case_seed_records.csv` by equation ID and seed, retained only seed pairs where both compared arms completed, and calculated `ΔR² = R²(Hypatia) - R²(comparator)`. The equation-level summaries below are exploratory: five seeds provide very limited precision per equation, completion differs by arm, and selecting apparent winners after examining 74 cases creates a multiple-comparisons problem. These results identify candidates for replication; they do not establish statistically significant equation-specific superiority.

**Coverage and direction across individual equation cases**

| Contrast | Split | Cases with ≥1 matched seed | Matched seed pairs | Cases with positive mean ΔR² | Negative | Exactly zero |
|---|---|---:|---:|---:|---:|---:|
| Hypatia − PySR | 40/60 | 52 | 240 | 17 | 19 | 16 |
| Hypatia − PySR | 80/20 | 47 | 217 | 15 | 16 | 16 |
| Hypatia − no-LLM | 40/60 | 48 | 211 | 12 | 5 | 31 |
| Hypatia − no-LLM | 80/20 | 43 | 193 | 10 | 1 | 32 |

The overall median paired difference is zero in all four contrasts. The Hypatia-versus-PySR 80/20 mean (−28.19) is dominated by extreme negative outcomes and is not a good description of a typical equation. This is why family-level means must be read alongside medians, seed-level directions, and completion.

**Most notable cross-split candidates**

| Equation case | Contrast | 40/60 matched seeds; mean ΔR² (median) | 80/20 matched seeds; mean ΔR² (median) | Exploratory reading |
|---|---|---:|---:|---|
| Effective Leverage | Hypatia − PySR | 5; +18.778 (+21.316), 4/5 positive | 5; +43.153 (+0.00056), 4/5 positive | Strongest recurring Hypatia-vs-PySR candidate; 80/20 mean is outlier-sensitive and median gain is very small. Replicate before claiming an advantage. |
| Convexity Adjustment | Hypatia − no-LLM | 5; +6.433 (+10.722), 3/5 positive | 5; +81.591 (+101.989), 4/5 positive | Strongest recurring candidate for an LLM-proposal contribution; direction is positive in both splits but seed variation and only five seeds preclude a firm conclusion. |
| Call option intrinsic | Hypatia − PySR | 4; +0.968 (+0.940), 4/4 positive | No matched result in 80/20 | Promising in 40/60 only; not cross-split replicated. |
| Black-Scholes Put Price | Hypatia − PySR | 3; −0.642 (−2.237), 1/3 positive | 5; +0.807 (−0.326), 2/5 positive | Split-sensitive; no consistent advantage. |

Several other equations show positive differences that are extremely close to numerical zero (for example, correlated portfolio VaR and portfolio VaR for two correlated positions). These should be treated as ties in practical terms unless a domain-relevant tolerance is defined in advance; a positive floating-point difference alone is not a meaningful win.

**What can and cannot be concluded.** There is an initial signal that performance is heterogeneous by equation: Effective Leverage is a candidate where Hypatia may outperform PySR, and Convexity Adjustment is a candidate where enabling LLM proposals may help relative to the no-LLM Hypatia pipeline. But these are post-hoc, small-sample findings, not confirmed family-specific wins. No equation should be labelled a proven winner from these five-seed results. Conversely, the aggregate non-superiority result does not imply that every equation behaves the same or that no equation can benefit.

**Next analysis to validate heterogeneity.** Pre-register the candidate equations above plus the full 74-case set; rerun with more independent seeds and, if feasible, additional data-generating instances per equation. Keep both split protocols, the same arm budgets, and exact pairing. Report for every equation: attempted/completed seeds by arm, paired ΔR² values (not only their mean), median and robust spread, MAE/RMSE, negative-R² and catastrophic-tail frequency, and uncertainty. Apply a family-wise or false-discovery-rate correction across the 74 equation-level contrasts. Classify outcomes only after this analysis as replicated Hypatia advantage, replicated LLM-proposal advantage, PySR/no-LLM advantage, or inconclusive. Keep A/B/C/D solely as operational batch labels unless an independent scientific taxonomy is defined and validated.

