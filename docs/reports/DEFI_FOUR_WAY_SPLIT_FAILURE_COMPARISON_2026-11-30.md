# DeFi four-way split failure comparison (2026-11-30)

**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Scope:** the same eight previously identified difficult DeFi equations, across five seeds (42, 99, 123, 777, 2024) and four split protocols.  
**Outcome examined:** hybrid held-out test R² and the selected route shown in the saved workflow logs.  
**Catastrophic threshold:** hybrid test R² < -10. This is a descriptive flag, not a separate benchmark pass criterion.

## Executive finding

The catastrophic failures are **not reproduced at the same scale under the random 80/20 and random 40/60 splits**. The random protocols still expose frequent NN-abstention/fallback behaviour, especially for Incremental VaR, Impermanent Loss in Constant Product, and Liquidation Price for Leveraged Short. But in the eight-case audit, their logged hybrid R² values stay above -0.5 and none crosses the catastrophic < -10 threshold.

The PCA-directed protocols do show severe negative-tail failures, but the affected equations differ by split fraction:

- **PCA 40/60:** Portfolio Sharpe Ratio and Information Ratio are catastrophic in all five seeds in the run log; Position Margin Ratio is catastrophic in one seed; Required Collateral in two.
- **PCA 80/20:** Liquidation Price for Leveraged Short and Required Collateral are catastrophic in all five seeds; Portfolio Sharpe Ratio and Impermanent Loss Percentage in three seeds each; Position Margin Ratio and Impermanent Loss in Constant Product in one each.

So this is not simply “PCA always fails on the same equations.” The stronger evidence is that **PCA-directed splits expose high-severity extrapolation failures in particular equation/split combinations**, while random splits more often expose fallback/abstention that produces modestly negative or near-zero R².

## 1. Provenance and protocol identity

| Protocol | Five-seed source | Train/test rows per case in logs | Coverage / metric source |
|---|---|---:|---|
| Random 80/20 | [workflow #388 / run 46293255276](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46293255276) | 160 / 40 | Five committed per-seed logs; 370 validated records |
| Random 40/60 | [workflow #382 / run 46223466282](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46223466282); original five worker run [46054191107](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46054191107) | 80 / 120 | Five committed per-seed logs; 370 validated records |
| PCA 40/60 | [workflow #380 / run 46054046731](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46054046731) | 80 / 120 | Five-seed `exp1b_pca` log and committed 370-record summary |
| PCA 80/20 | [fresh workflow #392 / run 46377006258](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46377006258) | 160 / 40 | Five worker logs plus run-pinned aggregate summary; 370 records, 365 standard cases |

The four protocols use the same five seed labels and 74-case DeFi benchmark family, but they do **not** use identical outer train/test rows. These are descriptive cross-protocol comparisons, not paired tests on the same observations.

## 2. Per-equation failure and route comparison

Each cell is **catastrophic seeds / NN-abstention-fallback seeds**, out of five. The catastrophic count is calculated from the logged hybrid test R² (< -10); the fallback count is the route label in the same log. A fallback is not automatically a catastrophic prediction.

| Equation | Random 80/20 | Random 40/60 | PCA 40/60 | PCA 80/20 |
|---|---:|---:|---:|---:|
| Incremental VaR | 0 / 5 | 0 / 5 | 0 / 5 | 0 / 5 |
| Portfolio Sharpe Ratio | 0 / 3 | 0 / 3 | **5 / 5** | **3 / 3** |
| Information Ratio | 0 / 1 | 0 / 2 | **5 / 5** | 0 / 0 |
| Impermanent Loss Percentage | 0 / 0 | 0 / 2 | 0 / 4 | **3 / 3** |
| Position Margin Ratio | 0 / 3 | 0 / 4 | **1 / 1** | **1 / 1** |
| Impermanent Loss in Constant Product | 0 / 5 | 0 / 5 | 0 / 4 | **1 / 1** |
| Liquidation Price for Leveraged Short | 0 / 5 | 0 / 5 | 0 / 4 | **5 / 5** |
| Required Collateral | 0 / 4 | 0 / 4 | **2 / 2** | **5 / 5** |

### Interpretation by equation

- **Incremental VaR:** fallback in all five random seeds and all five PCA 40/60 seeds, but not catastrophic. The PCA 80/20 worker log reports a high R² for this case; treat the log value as a per-case observation, not proof that the model route was robust (it is still labelled fallback).
- **Portfolio Sharpe Ratio:** random splits alternate between a strong ensemble result and fallback scores close to zero. PCA 40/60 is catastrophic in all five logged seeds; PCA 80/20 is catastrophic in three.
- **Information Ratio:** the random protocols are mostly successful ensemble routes, with one/two fallback seeds. PCA 40/60 is catastrophic in all five logged seeds, while PCA 80/20 selects an ensemble in all five and reports high held-out scores. This is an important counterexample to a blanket claim that every ratio equation fails under PCA.
- **Impermanent Loss Percentage:** random 80/20 is strong in all five seeds; random 40/60 has two fallback seeds. PCA 40/60 has four fallback seeds but no < -10 score in these logs. PCA 80/20 has three catastrophic fallback seeds.
- **Position Margin Ratio:** random splits have frequent fallback, but no catastrophic score in these logs. PCA 40/60 and PCA 80/20 each have one catastrophic seed; the other PCA seeds are ensemble-selected and high-scoring.
- **Impermanent Loss in Constant Product:** fallback occurs in all random seeds and most PCA 40/60 seeds, but the random scores remain close to zero. PCA 80/20 has one catastrophic seed and four ensemble-selected high scores.
- **Liquidation Price for Leveraged Short:** fallback occurs in all random seeds, with only modestly negative R². PCA 40/60 is also mostly fallback but remains above -10 in the logs. PCA 80/20 is catastrophic in all five seeds (logged R² approximately -42.19).
- **Required Collateral:** random splits have four fallback seeds but no catastrophic scores in these logs. PCA 40/60 has two catastrophic seeds; PCA 80/20 is catastrophic in all five (logged R² approximately -446.68).

## 3. Aggregate context (do not conflate endpoints)

The aggregate files expose different metric summaries; they should not be forced into one cross-protocol mean-R² table.

| Protocol | Validated records | Finite hybrid R² | Additional aggregate evidence |
|---|---:|---:|---|
| Random 80/20 | 370 | 369 | 0/369 at the near-perfect threshold R² ≥ 0.999999 |
| Random 40/60 | 370 | 370 | 0/370 at R² ≥ 0.999999 |
| PCA 40/60 | 370 | 365 | 35/365 at R² ≥ 0.999999; pooled mean of seed means 0.0832 (SD 0.0162) |
| PCA 80/20 | 370 | 360 of 365 standard cases | Raw hybrid mean R² -23.9256; minimum -4442.86; 18/365 standard cases below -10; clipped median 0.9989 |

The threshold R² ≥ 0.999999 is a **near-perfect predictive score**, not symbolic equivalence. The PCA 80/20 aggregate distinguishes 365 standard cases from five intractable cases; its five undefined standard hybrid metrics are constant-target outcomes. Do not interpret clipped median R² as evidence that the raw negative tail has disappeared.

Sources:
- [Random 80/20 five-seed summary](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_8020/exp1_8020_seeds_summary.json)
- [Random 40/60 five-seed summary](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/exp1_4060_seeds_summary.json)
- [PCA 40/60 five-seed summary](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/comparison_results/noise-noiseless/15_pca/exp1b_pca_summary.json)
- [PCA 40/60 pooled report](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/comparison_results/noise-noiseless/15_pca/hypatiax_defi_benchmark_pca_pooled_seed_report.json)
- [PCA 80/20 run-pinned summary](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_pca_8020/exp1_pca_8020_seeds_summary_run46377006258.json)
- [Earlier PCA 80/20 catastrophic-case diagnostic](./PCA_8020_CATASTROPHIC_CASE_DIAGNOSTIC_RUN_46377006258.md)

## 4. What this says about the cause

The random-vs-PCA pattern supports the hypothesis that **split geometry / extrapolation is a major contributor to the extreme negative tail**:

1. Random 80/20 and 40/60 retain the same benchmark equations and seed labels, yet none of these eight named cases crosses R² < -10 in the random logs.
2. PCA 40/60 and PCA 80/20 expose multiple < -10 failures, including repeat failures in Sharpe, Information Ratio, Position Margin Ratio, and Required Collateral.
3. The random protocols still select abstention/fallback frequently for several cases. This means there is a second, protocol-independent weakness: the fallback path may return a poor constant/low-information predictor even when the test split is not an extreme extrapolation tail.
4. PCA 80/20 and PCA 40/60 do not fail identically. Information Ratio is a severe PCA 40/60 failure but is rescued by ensemble routing in PCA 80/20; Liquidation Price and Required Collateral are much more severe in PCA 80/20.

This is evidence consistent with extrapolation and fallback limitations, not a causal proof. The PCA protocols use different split fractions and implementation revisions from the random v3c runner; the four protocols are not a controlled intervention changing only one variable.

## 5. Precision and reproducibility limitations

- Per-equation values above come from Actions console logs, which print R² to four decimal places. They support the < -10 threshold counts and route counts, but not fine-grained error ranking.
- The random 80/20 and random 40/60 committed summary JSONs contain record counts and the near-perfect threshold count, not full raw-score distributions.
- The PCA 40/60 pooled report supplies aggregate seed means; the detailed equation/seed rows above were read from the five-seed workflow log.
- The raw result JSON files are present in the repository and were verified by the CI workers, but are too large for the repository-file reader used for this retrospective extraction. No missing per-case values were imputed from aggregate means.
- This report covers eight preselected difficult equations, not all 74. It is a targeted follow-up to the earlier PCA catastrophic-case report, not a complete all-case ranking.
- The PCA 80/20 aggregate summary is run-pinned to run 46377006258 and source commit `289abd70b503f7b06788ff2c6f536aae8a142f2d`. Its manifest reports 370 validated records across all five seeds.

## 6. Conclusion and next experiment

**Answer to the original question:** no—the same catastrophic situation is not observed under random 80/20 or random 40/60 for these eight equations. The random protocols still show fallback/abstention and mild negative R², but the extreme < -10 failures are concentrated in PCA-directed splits. The equation-specific pattern differs between PCA 40/60 and PCA 80/20.

Keep the split protocol fixed in each benchmark and report both route outcomes and raw test errors. The next decisive experiment is a paired, row-index-pinned comparison where the same generated dataset rows are evaluated under random and PC1-directed splits for every equation and seed, with the chosen predictor, fallback reason, MAE/RMSE, target spread, and raw R² retained per case. Do not tune the PCA split or route thresholds using the outer test results.
