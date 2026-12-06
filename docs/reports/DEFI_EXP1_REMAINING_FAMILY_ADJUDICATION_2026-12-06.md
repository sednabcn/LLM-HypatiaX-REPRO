# DeFi Exp1 remaining source-backed equation-family adjudication

**Date:** 2026-12-06  
**Scope:** 18 equation families outside the previously adjudicated liquidation and impermanent-loss families in Random 40/60, PCA 40/60, and PCA 80/20. Five seeds per collection; 270 saved records total.

## Executive result

The committed four-runner sensitivity artifact reports 267 non-equivalent statuses among these 270 records. The remaining three are exact Vega matches (two Random 40/60 seeds and one PCA 40/60 seed). This is post-hoc analysis of saved formulas, not a rerun.

Representative seed-42 saved formulas were inspected in all three collections and compared with their recorded targets and the repository protocol source. The sensitivity JSON supplies the full per-seed counts.

## Family-level findings

| Equation family | Sensitivity result | Adjudication |
|---|---:|---|
| Capital efficiency | 15 non-equivalent | Uses a different square-root/current-price concentrated-liquidity construction from the protocol's simplified target, price_upper / (price_upper - price_lower). This is a target mismatch, but the protocol target is itself a simplified benchmark definition, not a universal Uniswap v3 identity. |
| Component ES | 15 non-equivalent | Uses covariance/dot-product aggregation rather than the simplified target weight * individual_es * (1 + correlation). |
| Compounding Staking Returns | 15 non-equivalent | Subtracts principal, returning interest earned rather than the target's compounded account value. |
| Concentrated liquidity position width | 15 non-equivalent | Returns sqrt(price_upper) - sqrt(price_lower) rather than price_upper / price_lower; this is a different width measure. |
| Convexity Adjustment | 15 non-equivalent | Adds a squared trade-size term absent from the protocol target. |
| Effective Leverage | 15 non-equivalent | Divides price_change_pct by 100 although the protocol supplies it as a decimal fraction. |
| LP share percentage | 15 non-equivalent | Omits the percentage multiplier in the protocol target lp_deposit / pool_total * 100. |
| Maximum safe leverage | 15 non-equivalent | Uses 1 - maintenance_margin (0.2) rather than the source-defined factor 0.8. |
| Optimal LP Position (Kelly) | 15 non-equivalent | Applies an extra factor of two in the denominator relative to min(mu / (2 * sigma**2), 1.0). |
| Options Delta | 15 non-equivalent | Implements a Black-Scholes-style CDF expression rather than the protocol's clipped linear approximation. This is a different task definition, not an algebraic rewrite. |
| Portfolio Expected Shortfall for correlated | 15 non-equivalent | Uses covariance-norm aggregation rather than ES1 + ES2 + rho * sqrt(ES1 * ES2). |
| Position margin ratio | 15 non-equivalent | Uses abs(notional) rather than notional. The saved protocol generates positive notionals, so this does not change values on the declared domain; treat as domain-equivalent, not an observed in-domain failure. |
| Price slippage percentage | 15 non-equivalent | Uses reserve_x + trade_dx instead of 2 * reserve_x + trade_dx in the denominator. |
| Slashing penalty | 15 non-equivalent | Divides slash_pct by 100 although the protocol supplies it as a fraction in [0.005, 0.10]. |
| Theta of option | 15 non-equivalent | Uses an ATM approximation per day and omits the full source-defined Black-Scholes rate/discount term. The generator's K=100 and r=0.04 are source-defined but absent from historical saved constants; this is a provenance caveat, not evidence of equivalence. |
| Uniswap V3 virtual | 15 non-equivalent | Adds sqrt(price_lower) * sqrt(price_upper) in the numerator; this is not the saved target token_amount / (sqrt(P_upper) - sqrt(P_lower)). |
| Utilization rate of DeFi | 15 non-equivalent | Adds a zero-supply guard. The generator always supplies positive total supply, so the guard is inactive on the declared benchmark domain; classify as domain-equivalent on saved inputs. |
| Vega of option | 12 non-equivalent, 3 exact | The representative formula uses the standard normal density and source-defined d1, consistent with the target. The mixed status across seeds is not explained by the family-level target alone; retain as unresolved pending per-seed formula comparison. Do not label all 12 as scientific errors yet. |

## Interpretation

- Clear formula/target deviations: Component ES, Compounding Staking Returns, Concentrated liquidity position width, Convexity Adjustment, Effective Leverage, LP share percentage, Maximum safe leverage, Optimal LP Position (Kelly), Options Delta, Portfolio Expected Shortfall for correlated, Price slippage percentage, Slashing penalty, Theta of option, and Uniswap V3 virtual.
- Domain-equivalent differences: Position margin ratio (notional is positive in the saved generator) and Utilization rate (total_supplied is positive in the saved generator). Preserve their strict symbolic statuses, but do not call them observed errors on the generated domain.
- Needs further record-level review: Capital efficiency uses a distinct concentrated-liquidity construction while the benchmark target is simplified; Vega has mixed status across seeds.

A sensitivity status is not itself proof of semantic error. Alias mappings establish name correspondence, not mathematical correctness. Predictive R² is not evidence of formula identity.

## Provenance and safeguards

- 270 records: 18 families across three collections and five seeds each.
- 267 non-equivalent statuses and three exact Vega statuses are from the committed four-runner sensitivity artifact, Actions run [47663064247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47663064247).
- Representative seed-42 saved formulas were inspected in Random 40/60, PCA 40/60, and PCA 80/20.
- Canonical targets were cross-checked against hypatiax/protocols/experiment_protocol_defi.py and the earlier report research/reports/defi-4060-source-backed-alias-adjudication-2026-11-28.md.
- No historical formula, prompt, target, or result JSON was changed. No benchmark rerun, model training, or LLM call was performed.
- Historical strict and sensitivity counts remain unchanged; this report adds interpretation only.
