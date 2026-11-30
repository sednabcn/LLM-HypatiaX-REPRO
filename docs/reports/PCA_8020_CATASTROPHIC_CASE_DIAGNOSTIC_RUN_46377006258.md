# PCA 80/20 catastrophic-case diagnostic report

**Analysis run:** GitHub Actions run [46377006258](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46377006258)  
**Source commit:** `289abd70b503f7b06788ff2c6f536aae8a142f2d`  
**Protocol:** `pca_80_20_pc1`, five seeds `42, 99, 123, 777, 2024`  
**Dataset:** 74 cases per seed; 73 standard cases and one separately labelled intractable case  
**Scope:** retrospective diagnosis of the pre-Lasso/ElasticNet run. This report does not claim that the Lasso/ElasticNet change (PR #474, merged at `68994dbf01502f6207d6109874d325aa7d864c8e`) has improved results. A fresh five-seed run on that merge is still required.

## Executive findings

The evidence supports a combination of **deliberate upper-tail extrapolation** and **fallback predictions that collapse to a constant training-mean estimate**. In several equations, the held-out target varies very little, so even a modest absolute error produces an extremely negative test R². The failures are not explained by a single model family: multiple cases fail in both NN and hybrid tracks, and some failures recur in all five seeds.

The PCA split is behaving as specified; it is not a random 80/20 holdout. For these synthetic cases, the 40 test rows occupy the upper end of the ordered feature range: for each examined input, the test minimum is above the training maximum. The test feature means are approximately 2.0–2.17 training standard deviations above their training means. This is a genuine extrapolation test and should be interpreted as such.

The clearest actionable failure signature is a flat predictor: the stored NN test predictions have zero (or near-zero) standard deviation in several catastrophic cases, while the test target changes materially. The resulting systematic bias dominates squared error.

## Run integrity and pooled metrics

The aggregate manifest reports `status=passed`, all five expected seeds, 370 validated records, 365 standard records, and five intractable records. The aggregate job and all five worker jobs succeeded. This validates execution and protocol coverage, not predictive quality.

| Pooled standard-case metric | Hybrid | Neural network |
|---|---:|---:|
| Finite test R² | 360 / 365 | 360 / 365 |
| Undefined R² | 5 (constant target) | 5 (degenerate target) |
| Negative finite R² | 39 | 59 |
| Raw mean test R² | -23.9256 | -24.3987 |
| Minimum raw test R² | -4442.8600 | -4442.8600 |
| Median clipped test R² | 0.9989 | 0.9949 |
| Mean clipped test R² | 0.1541 | -0.2452 |
| Test R² above 0.90 | 276 (75.62%) | 259 (70.96%) |
| Test R² below -10 | 18 | 26 |

The large difference between clipped and raw means is material. Clipping at -10 makes the median readable but conceals the severity of the tail; use raw means, minima, negative counts, and absolute-error metrics alongside clipped summaries. Five undefined values are constant/degenerate-target cases, not missing or intractable benchmark cases.

## Split geometry

Each standard case contains 160 training rows and 40 test rows. The protocol fits one-component PCA on raw, unstandardized features, then sorts by oriented PC1 and assigns the lowest 80% to training and highest 20% to testing. Targets are not used to construct the split.

For the repeatedly failing cases examined below:
- Every listed feature's held-out minimum is greater than its training maximum.
- The held-out feature mean is about 2.0–2.17 training standard deviations above the training mean.
- Several multi-feature cases have PC1 almost entirely aligned with one large-scale input (for example, position size or entry price). Since PCA is fit on raw features, feature units and scale dominate the split direction.

This means the holdout is a contiguous upper-tail extrapolation region, not an interpolation sample. It also means raw-feature PCA can be dominated by a high-magnitude variable. That is a property of the declared protocol, not evidence of a software defect. Do not silently standardize PCA or replace the split: either change would alter the experiment.

## Recurring catastrophic cases

The table gives the minimum test R² across five seeds for each track, and the number of seeds below -10. NN MAE/RMSE and target standard deviation are medians across seeds, calculated from the saved test predictions and audit labels. They are shown to distinguish metric instability from large absolute prediction errors.

| Equation | NN / hybrid seeds with R² < -10 | Worst R² (either track) | Median test-target SD | NN median MAE | NN median RMSE |
|---|---:|---:|---:|---:|---:|
| Position margin ratio | 3 / 1 | -4442.86 | 0.00370 | 0.01513 | 0.01574 |
| Portfolio Sharpe Ratio | 5 / 3 | -615.79 | 0.00824 | 0.20439 | 0.20455 |
| Required collateral | 5 / 5 | -446.68 | 1304.88 | 27578.35 | 27609.20 |
| Impermanent loss in constant product | 4 / 1 | -48.50 | 0.00824 | 0.02622 | 0.02752 |
| Liquidation price for leveraged short | 5 / 5 | -42.19 | 988.65 | 6421.52 | 6497.18 |
| Incremental VaR | 4 / 4 | -32.45 | 7127.03 | 40600.03 | 41220.83 |
| Impermanent loss percentage | 3 / 3 | -21.86 | 0.66844 | 3.12557 | 3.19625 |
| Information ratio | 1 / 0 | -15.97 | 0.02284 | 0.07233 | 0.07409 |

Counts in the first column refer to the number of seeds with finite R² below -10, not the number of unique cases. The hybrid track sometimes recovers a case that fails in NN (for example, Position margin ratio in four seeds, Impermanent loss in constant product in four seeds, and Information ratio in all five seeds). This shows the hybrid route can help some equations, but it does not solve the shared extrapolation failures.

### Case-level interpretation

1. **Position margin ratio** — `(collateral + unrealised_pnl) / notional`. Test target SD is only about 0.0037; the median NN MAE is about 0.0151, roughly four times that SD. One seed reaches R² -4442.86. Hybrid returns R² 1.0 in four seeds but shares the catastrophic seed-99 failure. This is a small-target-spread case where modest absolute error can explode R².
2. **Portfolio Sharpe Ratio** — `(portfolio_return - 0.04) / volatility`. Test target SD is about 0.0082, while NN MAE is about 0.2044. Median NN prediction SD is zero: the model predicts a constant across the test tail. The raw error is therefore a systematic level/bias failure, amplified by a low-variance target.
3. **Required collateral** — `position_size / leverage`. This fails in all five seeds in both tracks at R² -446.68. NN test predictions have zero spread, with median MAE about 27,578 against target SD about 1,305. This is a clear constant-predictor failure on a non-constant target; it is not merely an R² denominator artefact.
4. **Impermanent loss in constant product** — `2*sqrt(price_ratio)/(1+price_ratio) - 1`. The target varies little in the upper tail (SD about 0.0082). NN fails in four seeds, while hybrid achieves approximately 0.99998 in four seeds. The route/model choice is consequential; the NN's small absolute error is still several target standard deviations.
5. **Liquidation price for leveraged short** — `entry_price * (1 + 1/(leverage * 0.8))`. Both tracks fail identically in all five seeds at R² -42.19. NN predictions have zero test spread; median MAE is about 6,422 against target SD about 989. The shared failure and identical score indicate the selected path is not learning the held-out variation.
6. **Incremental VaR** — `sqrt(v1**2+v2**2+2*rho*v1*v2) - v1`. Both tracks fail in four seeds at R² -32.45. NN predictions have zero test spread; median MAE is about 40,600 against target SD about 7,127. The square-root interaction and correlated inputs make this a poor fit for a constant fallback.
7. **Impermanent loss percentage** — same nonlinear price-ratio structure scaled by 100. NN fails in all five seeds (three below -10); hybrid is successful in two seeds but also has three catastrophic seeds. Median NN MAE is about 3.13 against target SD about 0.67.
8. **Information ratio** — `active_return / tracking_error`. NN fails in all five seeds, but hybrid is essentially perfect in all five. This is a useful positive control: a fallback can generalize when its selected candidate is appropriate, so failures should not be attributed to PCA geometry alone.

## Probable causes, ranked by evidence

### 1. Upper-tail extrapolation is the common stressor — high confidence

The split explicitly reserves the highest oriented-PC1 20%. For the cases above, every test feature lies above the training feature range. The model is asked to extrapolate beyond observed values, often in a direction where ratios or nonlinear transformations change sensitivity. This explains why models that perform well in-distribution can fail here.

### 2. Constant/near-constant fallback predictions — high confidence for several named cases

Saved NN predictions have zero test standard deviation for Portfolio Sharpe Ratio, Required collateral, Liquidation price for leveraged short, and Incremental VaR (median across seeds). Their errors are strongly biased rather than merely noisy. This can happen when a fallback/abstention path chooses a training-mean predictor or another effectively constant candidate. The diagnostic establishes the output behaviour; it does not by itself prove which internal branch produced it.

### 3. Low held-out target variance amplifies R² — high confidence for ratio/impermanent-loss cases

R² divides residual sum of squares by the held-out target sum of squares. When the upper-tail target barely changes, even small MAE can yield a very negative score. This is especially visible for Position margin ratio, Portfolio Sharpe Ratio, and Impermanent loss in constant product. R² must be reported with target SD/range and MAE/RMSE.

### 4. Equation structure is not represented by generic linear/quadratic candidates — medium-to-high confidence

Several targets contain division, reciprocal terms, square roots, or coupled nonlinear interactions. A polynomial of degree two may approximate some local regions but is not guaranteed to preserve ratio asymptotes, positivity, or monotonicity. Sparse penalties do not create the missing domain structure.

### 5. Raw-scale PCA may over-weight one feature — medium confidence as a contributor

For Required collateral, PC1 loading on position_size is approximately 1.0 and leverage contributes almost nothing; for Liquidation price, PC1 is similarly dominated by entry_price. This follows directly from fitting PCA on raw, unstandardized features. It determines which tail is held out, but the protocol is intentional and should not be changed without a separate experiment.

### 6. Validation selection may not represent the outer test tail — plausible, not yet isolated

Candidates are selected using the existing training-only directional edge validation. That is leakage-safe, but a finite validation edge need not capture the entire outer upper-tail region. The fresh Lasso/ElasticNet run should record validation-vs-test performance by case and whether selected candidates are sparse, Ridge, NN, or constant fallback.

## What this report does not establish

- It does not establish that Lasso or ElasticNet fixes these failures. PR #474 has merged, but the analyzed artifacts predate that change.
- It does not prove a defect in the PCA split; the split follows the documented protocol.
- It does not justify changing the split, selecting models on test labels, relaxing trust/quality gates, or clipping raw R² for scientific interpretation.
- It does not prove the precise internal cause of each constant prediction. It establishes the observed prediction shape, errors, and repeatability from saved artifacts.

## Recommended next experiments

1. **Run the unchanged five-seed protocol after PR #474.** Compare each named equation and seed, not only pooled means. Record selected fallback family, feature map, alpha/l1 ratio, validation R², test R², MAE, RMSE, prediction SD, and target SD.
2. **Add a per-case diagnostic artifact** with train/test feature min/max/mean/SD, target min/max/mean/SD, prediction min/max/mean/SD, residual bias, MAE/RMSE, train-mean baseline R², PCA loadings, and standardized nearest-train distance. Preserve the raw feature values and seed identifiers.
3. **Add domain-shaped candidates as a separate, validation-selected family**: reciprocal/ratio features for division targets, square-root/product interaction features for Incremental VaR, and positivity/monotonicity-aware candidates where justified by the formula. Fit all transforms on training partitions only.
4. **Separate model failure from metric sensitivity.** Report R² together with MAE/RMSE and target spread; flag low-variance test targets without suppressing their scores.
5. **Keep the scientific protocol fixed for the primary comparison.** If a standardized-PCA or random-split experiment is desired, register it as a distinct protocol and report it separately rather than replacing the PCA 80/20 result.

## Reproduction and provenance

- Workflow run: [46377006258](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46377006258)
- Source commit: `289abd70b503f7b06788ff2c6f536aae8a142f2d`
- Aggregate artifact: `results-exp1_pca_8020_seeds-aggregate-run46377006258`
- Worker artifacts: `results-exp1_pca_8020_seeds-shard0` through `shard4`
- Seeds: `42, 99, 123, 777, 2024`
- Each saved record includes `audit_data.X_train`, `audit_data.X_test`, `audit_data.y_train`, and `audit_data.y_test`; NN records include `y_pred_test`. The calculations in this report use those saved arrays and the reported per-track test R².
- Lasso/ElasticNet change: [PR #474](https://github.com/sednabcn/LLM-HypatiaX-REPRO/pull/474), merged at `68994dbf01502f6207d6109874d325aa7d864c8e`.

