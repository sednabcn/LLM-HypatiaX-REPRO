# Catastrophic DeFi extrapolation failures: root-cause review and remediation plan

**Review date:** 2026-11-30  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Primary diagnostic run:** [PCA 80/20 run 46377006258](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46377006258)  
**Primary source report:** [PCA 80/20 catastrophic-case diagnostics](./PCA_8020_CATASTROPHIC_CASE_DIAGNOSTIC_RUN_46377006258.md)  
**Post-diagnostic model change:** [PR #474](https://github.com/sednabcn/LLM-HypatiaX-REPRO/pull/474), merged at `68994dbf01502f6207d6109874d325aa7d864c8e`.

## Executive conclusion

The catastrophic tail is not one bug and should not be addressed by changing the test split or clipping scores. The evidence identifies three interacting failure mechanisms:

1. **True upper-tail extrapolation.** PCA 80/20 deliberately trains on the lowest 80% of oriented PC1 and tests on the highest 20%. In the repeatedly failing cases, each test feature's minimum exceeded its training maximum. A generic learner is therefore asked to extrapolate outside the observed coordinate-wise training range.
2. **Fallback collapse.** Saved test predictions for several cases have zero or near-zero spread. A constant training-mean-like prediction cannot track a test target that continues to change. This is a genuine prediction failure, not merely an R² numerical issue.
3. **Small target spread.** Some ratio/impermanent-loss targets vary very little in the held-out tail. R² divides squared residual error by the small held-out target sum of squares, so an absolute error that looks modest can create an extreme negative R².

The strongest remedy is to add **equation-informed, dimensionally valid candidate families**, select them only on the existing training-only directional validation edge, and keep a constant predictor only as an explicit abstention baseline—not as a successful predictive fallback. The outer test remains untouched.

## Evidence from the saved five-seed run

The diagnostic run contains 365 standard case records (73 per seed), with 360 finite test R² values per model track. It reported:

| Signal | Hybrid | Neural network |
|---|---:|---:|
| Negative finite test R² | 39 | 59 |
| Test R² below -10 | 18 | 26 |
| Raw mean test R² | -23.9256 | -24.3987 |
| Minimum test R² | -4442.86 | -4442.86 |

The median clipped R² is not an adequate headline metric here: clipping at -10 masks the magnitude of the tail. Keep raw R², minimum, negative/catastrophic counts, MAE, RMSE, target SD and prediction SD together.

### Failure signatures and equation-specific remedies

| Case | Observed failure signature | Recommended candidate family |
|---|---|---|
| Position margin ratio: `(collateral + unrealised_pnl) / notional` | Test target SD about 0.0037; NN median MAE about 0.0151. Hybrid is near-perfect in four seeds but catastrophic in one. | Direct ratio features: `collateral/notional` and `unrealised_pnl/notional`; optionally a linear model on those ratios. Require denominator positivity checks and preserve sign of PnL. |
| Portfolio Sharpe Ratio: `(portfolio_return - risk_free_rate) / volatility` | NN test prediction SD is zero in the median seed; median MAE about 0.2044 vs target SD about 0.0082. NN fails all five seeds; hybrid fails three. | Explicit excess-return and reciprocal-volatility feature: `(return - rf) * (1/volatility)`. Enforce `volatility > 0`; fit scale/regularization on training data only. Do not approximate the denominator with a generic polynomial alone. |
| Required collateral: `position_size / leverage` | Both tracks fail in all five seeds; NN prediction SD is zero; median MAE about 27,578 vs target SD about 1,305. | Exact ratio candidate `position_size * (1/leverage)`, plus log-log linear candidate for positive inputs. Enforce leverage > 0 and compare against the exact physical baseline. |
| Liquidation price for leveraged short: `entry_price * (1 + 1/(0.8*leverage))` | Both tracks fail all five seeds; NN prediction SD is zero; median MAE about 6,422 vs target SD about 989. | Structured interaction: `entry_price + entry_price * (1/leverage) / 0.8`. Include `entry_price/leverage` explicitly; constrain positive price/leverage domain. |
| Incremental VaR: `sqrt(v1² + v2² + 2*rho*v1*v2) - v1` | Both tracks fail in four seeds; NN prediction SD is zero; median MAE about 40,600 vs target SD about 7,127. | Construct radicand `q = v1² + v2² + 2*rho*v1*v2`, then use `sqrt(q) - v1`. Validate q >= 0 (within numerical tolerance); include interaction `rho*v1*v2`; avoid unconstrained polynomial predictions that can violate the domain. |
| Impermanent loss (constant product): `2*sqrt(price_ratio)/(1+price_ratio) - 1` | NN fails in four seeds; hybrid is near-perfect in four. Test target SD about 0.0082. | Transform `u = sqrt(price_ratio)`, then model `2*u/(1+u)-1`; include exact formula candidate and monotonic/domain checks. Preserve ratio positivity. |
| Impermanent loss percentage | Same nonlinear ratio structure scaled by 100; both tracks have repeated failures. | Reuse the same dimensionless candidate family as impermanent loss, then scale by 100. Do not fit a separate unrelated polynomial if the target is exactly a scaled version. |
| Information ratio: `active_return / tracking_error` | NN fails, but hybrid is essentially perfect in all five seeds. | Treat as a positive control. Preserve the successful route and add regression tests preventing a new candidate family from degrading it. |

These formula forms are domain-informed hypotheses based on the documented ground-truth equations. They must be implemented as candidate features/models and selected by validation; they must not be hard-coded as privileged test-time answers or selected using test labels.

## Remediation plan

### P0 — Make fallback behaviour observable and safe

For every case/seed/model route, persist:
- selected candidate family and exact candidate identifier;
- validation metric and validation prediction SD;
- whether the constant baseline was selected, and why;
- train/test target SD and prediction SD;
- residual mean (bias), MAE, RMSE and raw R²;
- train-mean baseline MAE/RMSE/R²;
- feature/target domain violations and non-finite counts.

Add a guard: if a non-constant target is present and a constant candidate is selected, mark the result as `abstained_constant_baseline`, not as a successful model fallback. Keep its score in the benchmark denominator and report it separately. Never silently substitute the training mean while presenting it as a predictive solution.

### P1 — Add domain-shaped feature maps to the fallback candidate registry

Implement the equation-informed feature families above as opt-in candidates keyed by equation/domain metadata. Candidate transforms must:
- be fitted or parameterized using outer-training rows only;
- use the same inner directional validation edge for selection;
- reject invalid denominators, negative square-root radicands and non-finite outputs;
- use scale-aware epsilon/tolerance handling;
- retain the existing untouched outer test boundary;
- record candidate identity, parameters and validation score in result provenance.

Do not create one universal feature map that adds every ratio, reciprocal and interaction to every equation. Use a small, interpretable, equation-appropriate family to avoid dimensionality explosion and spurious fits.

### P2 — Improve validation coverage of the extrapolation edge

The current inner directional validation edge is leakage-safe, but it may not represent the full outer tail. Compare the selected candidate's performance across at least two nested, ordered validation cutoffs entirely inside the outer training partition. Use a predeclared aggregation rule (for example, worst-edge MAE normalized by training-target scale, with a complexity penalty) to select robust candidates. The outer test must never participate.

If no candidate beats the training-mean baseline by a predeclared margin across validation edges, abstain and report that the equation is unsupported by the training region. This is scientifically preferable to a confident constant prediction.

### P3 — Add metric-aware interpretation, not metric gaming

For every score, report raw R² alongside MAE, RMSE, target SD/range, prediction SD and residual bias. Flag low-variance test targets. Do not clip the raw metric in stored records; clipped values may remain a secondary visualization only.

Use per-equation summaries and seed-level distributions. Do not pool the five seeds as though all 365 rows were independent observations without also showing per-seed variability.

### P4 — Keep split protocols separate

Do not standardize PCA, shuffle the PCA tail, or replace the PCA split in the primary historical series. Those changes alter the estimand. If desired, register standardized-PCA, random holdout, and domain-stratified holdout as separate protocols with new IDs and identical case/seed coverage.

## Required acceptance tests

A remediation is not accepted because pooled median R² increases. For each of the eight cases above:

1. The candidate selection is reproducible and uses only outer-training/inner-validation data.
2. The selected candidate beats the train-mean baseline on the predeclared validation objective.
3. Prediction SD is nonzero when the validation target varies materially, unless the model explicitly abstains.
4. No invalid denominator, square-root domain error, overflow or non-finite prediction is silently converted into a plausible constant output.
5. The five-seed report includes raw test R², MAE, RMSE, target SD, prediction SD, bias and candidate provenance.
6. The positive-control Information Ratio result does not regress.
7. All 74 case records remain present per seed, including the separately labelled intractable case.

## Implementation status (updated 2026-11-30)

- **Implemented earlier:** sign-safe Ridge fallback and undefined-R² diagnostics (PR #473); Lasso/ElasticNet candidates with validation-only selection (PR #474).
- **Newly implemented in the PCA 80/20 runner:** a sign-safe physics feature candidate with raw, signed-log, signed-square-root, reciprocal, pairwise-product and ratio features. It is fitted on the inner fit rows, scored on the existing directional validation edge, and refitted on the full outer training partition only after selection. The outer PCA split and test labels are unchanged.
- **Newly persisted diagnostics:** physics-candidate eligibility/edge R², selected model ID, abstention reason, test MAE/RMSE, target and prediction spread, residual bias, and prediction range. The saved-record model allowlist now includes physics, Lasso and ElasticNet candidate IDs.
- **Regression tests added:** mixed-sign/zero-denominator feature behavior, selected-model compatibility, and test-label independence for candidate selection.
- **Still incomplete:** the current feature map is generic, not the eight separate exact equation candidates proposed above; multi-cutoff robust validation, explicit domain rejection for each equation, and train-mean baseline comparison are not yet implemented.
- **Empirical status:** the push triggered the repository runner-smoke and R2-policy/full-test workflows. They were still running at the time of this update. No post-change five-seed DeFi benchmark has completed, so no reduction in catastrophic test failures is claimed.
- **Recovery limitation:** the available GitHub Actions connection has no workflow-dispatch action; the existing recovery script requires archived worker artifacts in its runner workspace. Do not infer that aggregate recovery or a fresh benchmark passed.

## Immediate next execution sequence

1. Confirm the runner-smoke and full-test workflow results for the implementation commit.
2. Run the five-seed PCA 80/20 benchmark from the updated source and compare per-case outcomes against run `46377006258`.
3. If the generic physics candidate helps without regressions, add the eight equation-specific candidates with explicit denominator/radicand checks and nested ordered validation cutoffs.
4. Preserve the original PCA split, test-label isolation, all 74 case records per seed, and raw metrics.
5. Only publish claims about reductions in catastrophic failures after the fresh five-seed run is complete.

## Source evidence

- [PCA 80/20 catastrophic diagnostic](./PCA_8020_CATASTROPHIC_CASE_DIAGNOSTIC_RUN_46377006258.md)
- [PCA 80/20 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py)
- [Random 80/20 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py)
- [PCA 80/20 aggregate recovery validator](../../scripts/ci/aggregate_exp1_pca_8020_seeds.py)
- [Master experiment manifest](../exp1/EXP1_MASTER_EXPERIMENT_MANIFEST_2026-11-29.json)
