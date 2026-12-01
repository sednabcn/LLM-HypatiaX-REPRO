# HypatiaX Hybrid vs Neural Network: Performance and Statistical Evaluation

**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**PCA evaluation:** `exp1_pca_seeds`, five seeds (42, 99, 123, 777, 2024)  
**Ablation evaluation:** `exp1_ablation_seeds`, five seeds (42, 99, 123, 777, 2024)  
**Ablation run:** [GitHub Actions run 46172874606](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606)

## 1. Executive summary

The PCA 40/60 benchmark reports a small aggregate hybrid advantage over its neural-network comparator: mean test R² 0.96044 versus 0.95876 (difference +0.00168). A paired t-test across 355 individual case observations gave p=0.0247. Because five seed repetitions of an equation are clustered, this case-level result may overstate independent evidence. Analyses that first aggregate the five seeds within each of 71 equation families gave p=0.2532 (paired t-test) and p=0.1797 (Wilcoxon). Those equation-level tests do not establish broad superiority.

The previously existing `exp1_ablation_seeds` experiment has now been examined. It is a distinct Core-15 experiment with three arms—`pysr_only`, `hypatia`, and `hypatia_nollm`—across 15 equation families and five seeds (225 arm records; 75 equation-seed units). It is not the same experiment or the same equation population as the 71-family PCA DeFi benchmark. Its results are informative about the contribution of LLM-enabled Hypatia versus its no-LLM variant, but they cannot be pooled directly with the PCA 40/60 statistics.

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
