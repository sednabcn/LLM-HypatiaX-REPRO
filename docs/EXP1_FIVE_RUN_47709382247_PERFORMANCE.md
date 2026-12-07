# exp1_five run 47709382247 — performance and goal assessment

## Executive finding

The five-seed output bundle is structurally valid and suitable for analysis. The historical GitHub Actions run remains failed because its original provenance check treated generated worker checkpoints as dirty source; that false positive is fixed on `master` by PR #566. The run outputs themselves were not rerun or rewritten.

The performance result is **mixed**. Hybrid v50_2 has the best descriptive median far-extrapolation error in this run, which is directionally consistent with its extrapolation-focused design. It does not establish a decisive overall win: it has the lowest completion rate of the five methods, takes about 2.2 times as long as System 2, and its paired equation-level advantage over System 2 is not conclusive after accounting for repeated seeds.

## Run and protocol

- Workflow run: [47709382247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47709382247)
- Source revision used by the run: `87d62ee8baa5381fc0feb840edd17f5e4f3f823d`
- Seeds: 42, 99, 123, 777, 2024
- Suite: Core-15 (15 equations)
- Per equation: 200 generated samples, 5% noise, 80/20 train/test split
- Per method: 75 equation-seed cases; 375 method records overall
- Integrity: all five seed bundles contain 15 equations and five method records per equation; all 20 output SHA-256 checks in provenance pass.

The original provenance false positive was one root-level CI resume file per worker: `checkpoint_worker_shard0.json` through `checkpoint_worker_shard4.json`. PR #566 excludes only that exact untracked filename pattern; tracked changes and all other unexpected untracked files remain dirty.

## Comparative results

### Reliability, interpolation and runtime

Test metrics below are conditional on successful method evaluations. The success count is reported separately so failed cases are not silently discarded.

| Method | Successful / 75 | Success rate | Test R² median | Test RMSE median | Median runtime |
|---|---:|---:|---:|---:|---:|
| Neural Network | 75 | 100.0% | 0.9961 | 0.0934 | 0.50 s |
| System 2 Symbolic | 65 | 86.7% | 0.9973 | 0.0995 | 188.27 s |
| Hybrid v50_2 | 61 | 81.3% | 0.9972 | 0.0925 | 409.10 s |
| System 3 LLM+Fallback | 68 | 90.7% | 0.9945 | 2.8358 | 11.11 s |
| Pure LLM | 68 | 90.7% | 0.8424 | 2.8358 | 9.86 s |

R² is dimensionless and more comparable across the different equation scales. Absolute RMSE is shown for completeness, but should not be treated as a fully scale-fair aggregate across equations with different physical units and target magnitudes. Medians are used because the distributions contain extreme outliers.

### Far extrapolation

The paper's five-system table defines per-equation far extrapolation error as:

`100 × extrap_rmse_far / train_rmse`.

The median below uses every finite per-equation value. The clipped mean excludes values above the upper Tukey fence `Q3 + 1.5 × IQR`; the 95% t interval is computed on that same clipped subset. These are descriptive summaries, not cluster-adjusted inferential intervals.

| Method | Finite far-error cases | Median far error (% of train RMSE) | Tukey-clipped mean | 95% t interval |
|---|---:|---:|---:|---:|
| Hybrid v50_2 | 59 | **19.9%** | 171.2% | [75.9%, 266.4%] |
| Pure LLM | 75 | 100.0% | 210.5% | [93.1%, 327.8%] |
| System 2 Symbolic | 70 | 190.4% | 781.0% | [284.3%, 1,277.8%] |
| System 3 LLM+Fallback | 75 | 513.1% | 986.0% | [592.2%, 1,379.8%] |
| Neural Network | 75 | 16,139.7% | 36,162.1% | [21,113.3%, 51,211.0%] |

Lower is better. This supports a strong descriptive result for Hybrid v50_2 at the median, particularly against the Neural Network. It is not a universal win: the clipped means remain high and heavy-tailed, and the finite-case counts differ by method.

The seed-wise median normalized far errors (same definition, finite values within each seed) were:

| Seed | Hybrid v50_2 | System 2 Symbolic |
|---|---:|---:|
| 42 | 180.6% | 503.9% |
| 99 | 2.1% | 260.0% |
| 123 | 14.2% | 528.1% |
| 777 | 107.4% | 158.4% |
| 2024 | 25.2% | 124.7% |

Hybrid has the lower seed-level median in all five seeds. This is useful consistency evidence, but it does not remove the paired equation-level uncertainty below.

For a paired comparison with System 2, 55 seed-equation cases had finite far-error values and successful test evaluations for both methods. Hybrid had lower far error in 31 cases, System 2 in 18, and 6 were ties. After aggregating the repeated seeds within each equation, Hybrid's median far error was lower on 8 of 13 comparable equations, higher on 3, and tied on 2. An equation-cluster bootstrap interval for the paired median difference included zero. Therefore, the current evidence does **not** establish a statistically robust Hybrid-over-System-2 advantage.

## Failure analysis

Failures are experimental outcomes and remain in the denominator.

- **Neural Network:** 0 failed evaluations.
- **Pure LLM:** 7 failures. All are cases where the canonical R² scorer returned an unavailable/catastrophic score; the wrapper then called `np.isfinite(None)`, producing a misleading TypeError.
- **System 3 LLM+Fallback:** the exact same 7 failed equation-seed cases as Pure LLM. Its median test R² is higher, but it did not improve completion on those cases; the claimed robustness benefit is not demonstrated by this run.
- **System 2 Symbolic:** 10 failures: 5 unavailable/catastrophic R² cases exposed by the same None-unsafe wrapper check, and 5 missing, non-finite, or wrong-length prediction outputs.
- **Hybrid v50_2:** 14 failures: 10 selected candidates failed the training-only R² acceptance threshold of 0.97, 2 had no credible candidate, 1 had duplicate candidate IDs, and 1 returned invalid test predictions.

A follow-up source change on this branch makes the metric guard None-safe and records unavailable/non-finite canonical metrics explicitly instead of misreporting them as a NumPy TypeError. It does not change any existing result, convert a failed case to a pass, or justify rerunning the completed benchmark.

## Assessment against the research goal

The stated role of Hybrid v50_2 is extrapolation-focused: compare its out-of-range predictive error with the pure-symbolic System 2, while retaining strong in-range fit.

**What this run supports**
- Hybrid's median normalized far-extrapolation error is the lowest of the five methods (19.9%).
- Its median held-out test R² remains high (0.9972), close to System 2 (0.9973).
- It substantially outperforms the neural baseline on far extrapolation, while the neural network is the fastest and most reliable interpolation baseline.

**What this run does not establish**
- Hybrid does not win on reliability: 61/75 successes versus System 2's 65/75 and Neural Network's 75/75.
- Hybrid is expensive: 409 s median versus 188 s for System 2 and 0.5 s for the neural baseline.
- The paired Hybrid-versus-System-2 extrapolation comparison is inconclusive after accounting for repeated seeds by equation.
- System 3 did not rescue the same seven failures seen in Pure LLM, so robustness is not established.
- This benchmark's `Hybrid v50_2` adapter calls the v50_2 engine without an LLM proposal step (as documented in `exp1_five_system.py`). It must not be presented as a direct validation of the full LLM-proposal-plus-routing HypatiaX architecture.

**Conclusion:** the extrapolation objective is promisingly supported at the level of median point estimates, but not yet conclusively demonstrated as a statistically reliable overall advantage over System 2. The defensible claim is that Hybrid v50_2 offers a strong median far-extrapolation result at a substantial runtime and completion-rate cost. The five-seed run is valid evidence for that qualified conclusion, not evidence of universal superiority.

## Follow-up and manuscript handling

1. Preserve this run and its original artifacts; no rerun is required to repair the provenance false positive.
2. Use the new None-safe metric diagnostic in future runs; it improves failure attribution but does not alter the outcomes reported here.
3. Before changing the manuscript's five-system table, regenerate it from this run using the exact stated normalization and outlier policy, report finite denominators and failures, and reconcile the result with the older canonical table. The current run reverses the older table's descriptive median ordering between Hybrid and System 2, so the manuscript must identify which run and protocol revision it reports.
4. Do not claim the full integrated HypatiaX architecture was validated by this five-method adapter experiment.
