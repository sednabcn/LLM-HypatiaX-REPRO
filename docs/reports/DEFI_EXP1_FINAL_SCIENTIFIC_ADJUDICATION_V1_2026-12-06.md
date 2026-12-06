# DeFi Exp1 final scientific adjudication — version 1

**Date:** 2026-12-06  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Evidence basis:** committed saved-result audit and source-backed sensitivity artifact from Actions run [47663064247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47663064247).  
**Purpose:** consolidate the strict baseline and subsequent source/domain reviews without rewriting historical classifications.

## 1. Executive summary

The four-runner audit examined 1,480 saved records across Random 40/60, Random 80/20, PCA 40/60, and PCA 80/20. All 1,480 formula metadata records were valid. Random 80/20 has no saved ground-truth expression for its 370 records; these remain missing, not inferred.

The strict symbolic audit and source-backed sensitivity audit are distinct measurements and must not be added together or compared as if they had the same assessable population. The sensitivity pass makes many records assessable through equation-specific aliases and source constants, but alias-target existence is not proof of semantic validity.

## 2. Historical audit counts — preserved unchanged

### Strict symbolic baseline

| Collection | Cases | Exact | Not equivalent | Not assessable | Ground truth missing |
|---|---:|---:|---:|---:|---:|
| Random 40/60 | 370 | 80 | 25 | 265 | 0 |
| Random 80/20 | 370 | 0 | 0 | 0 | 370 |
| PCA 40/60 | 370 | 85 | 20 | 265 | 0 |
| PCA 80/20 | 370 | 85 | 20 | 265 | 0 |
| **Total** | **1,480** | **250** | **65** | **795** | **370** |

### Source-backed alias sensitivity

| Collection | Cases | Exact | Not equivalent | Not assessable | Ground truth missing |
|---|---:|---:|---:|---:|---:|
| Random 40/60 | 370 | 251 | 114 | 5 | 0 |
| Random 80/20 | 370 | 0 | 0 | 0 | 370 |
| PCA 40/60 | 370 | 248 | 114 | 8 | 0 |
| PCA 80/20 | 370 | 252 | 115 | 3 | 0 |
| **Total** | **1,480** | **751** | **343** | **16** | **370** |

These are audit statuses, not final counts of scientifically incorrect formulas.

## 3. Adjudication of the 343 sensitivity non-equivalences

The reviewed family-level breakdown is 343 statuses across the three collections with saved ground truth. It is a classification of the sensitivity result, not a new evaluator run.

| Adjudication category | Cases | Meaning |
|---|---:|---|
| Confirmed formula/target deviations | 281 | Generated expression differs materially from the repository's declared target on the documented input domain |
| Domain-equivalent differences | 35 | Symbolic difference is inactive on the declared generated domain, subject to the noted numerical stabilizer caveat |
| Task-definition ambiguity / competing definition | 15 | Saved target and generated expression represent different definitions; scientific task wording/source contract needs clarification |
| Evaluator false positives (Vega) | 12 | All 12 formulas are source-backed equivalent after variable/constant substitution and normal-density expansion; the symbolic evaluator failed to normalize the aliases |
| **Total** | **343** | |

The 281 confirmed deviations comprise:
- **60 liquidation-price records** across four equation families. The long/short formulas omit or misapply the canonical 0.8 maintenance-margin factor; the leveraged-short variant also has the wrong direction relative to entry price.
- **11 impermanent-loss percentage records** omit the `* 100` percentage conversion, producing a factor-of-100 scale error.
- **210 records across 14 remaining equation families** with material differences from the repository's explicit benchmark targets: Component ES; Compounding Staking Returns; Concentrated Liquidity Position Width; Convexity Adjustment; Effective Leverage; LP Share Percentage; Maximum Safe Leverage; Optimal LP Position (Kelly); Options Delta; Portfolio Expected Shortfall for Correlated; Price Slippage Percentage; Slashing Penalty; Theta of Option; and Uniswap V3 Virtual.

The 35 domain-equivalent cases comprise:
- **5 impermanent-loss breakeven fee-rate records:** zero guard is inactive because `volume_share` is generated from 0.001 to 0.10. The numerical target uses a `1e-10` denominator stabilizer while the saved symbolic expression omits it; this is a small numerical discrepancy, not exact target identity.
- **15 Position Margin Ratio records:** `abs(notional)` versus `notional`; generated notionals are positive.
- **15 Utilization Rate records:** the generated zero-supply guard is inactive because total supplied is positive on the declared domain.

The 15 Capital Efficiency records are a benchmark-target mismatch but are not confidently described as incorrect DeFi mathematics. The generated expression is a current-price-dependent concentrated-liquidity construction, while the saved target is the simplified ratio `price_upper / (price_upper - price_lower)`. This is classified as competing task definition / prompt ambiguity pending a better-specified benchmark contract.

For Vega, all 15 saved generated formulas across the three five-seed collections were inspected individually. Twelve use local aliases (`S`, `sigma`, `T`, `K`, `r`) and three use the descriptive input names directly. Every formula computes the same `d1` structure and expands the standard normal density as `(1/sqrt(2*pi))*exp(-0.5*d1**2)`, then multiplies by spot price and `sqrt(T)`. With source-backed `strike=100` and `risk_free_rate=0.04`, all 15 are mathematically equivalent to the saved target `S * norm_pdf(d1) * sqrt(T)`, up to the protocol generator's tiny `1e-10` denominator stabilizer in `d1`. The 12 alias-style records were marked non-equivalent by the sensitivity pass because the evaluator did not normalize the local symbols (the strict validation reason on records with diagnostics is `unmapped symbol: S`); the three descriptive-name formulas were marked exact. These 12 are evaluator false positives, not scientific formula errors. The full record-level comparison is documented in `DEFI_EXP1_VEGA_ALL_RECORDS_ADJUDICATION_2026-12-06.md`.

## 4. Separate control finding: constant-product impermanent loss

The 15 inspected constant-product fractional impermanent-loss formulas are equivalent to their saved target. This is a separate task from the percentage-output task and must not be conflated with the 11 percentage-scale errors. These 15 controls are not part of the 343 sensitivity non-equivalence denominator.

## 5. Scientific interpretation and reporting rules

1. Retain the historical strict and sensitivity totals exactly as recorded above.
2. Do not report 343 as 343 confirmed model errors. The adjudicated breakdown is 281 confirmed deviations, 35 domain-equivalent differences, 15 task-definition ambiguities, and 12 unresolved Vega cases.
3. Do not count Random 80/20's 370 missing-ground-truth records as exact, incorrect, or not assessable; they remain `ground_truth_missing` until original answer keys are recovered from an authoritative source.
4. Treat the 12 Vega cases as evaluator false positives based on direct inspection of all 15 saved formula strings, not on alias-target existence alone.
5. Do not infer semantic correctness from alias-target existence or predictive R-squared.
6. Do not retroactively alter historical formulas, prompts, answer keys, result JSONs, or prior audit statuses. Any future evaluator improvements or revised adjudication must be versioned separately.
7. For future benchmark versions, persist exact protocol revision, prompt/task definition, variable domains, constants, and source provenance with every saved record. Clarify Capital Efficiency and preserve the distinct Vega constants. Add evaluator regression tests for local-symbol aliases and inline normal-density expansion.

## 6. Reproducibility and safeguards

- Strict and sensitivity machine-readable reports are retained in the 90-day workflow artifact linked above; the committed audit summary is the durable record of run-level totals.
- Source adjudication reports: `docs/reports/DEFI_EXP1_FOUR_RUNNER_SOURCE_ADJUDICATION_2026-12-06.md`, `docs/reports/DEFI_EXP1_REMAINING_FAMILY_ADJUDICATION_2026-12-06.md`, and `docs/reports/DEFI_EXP1_CAPITAL_EFFICIENCY_VEGA_FOLLOWUP_2026-12-06.md`.
- All follow-up work described here was offline inspection of committed code and saved records. No benchmark reruns, LLM/provider calls, model training, or edits to historical result files were performed.

## 7. Recommended next work

The remaining scientific follow-up is to resolve the Capital Efficiency task contract with a source-backed definition before any future benchmark version. A separate evaluator-development change may add validated symbol aliases and normal-density identities with regression tests; it must not rewrite the historical audit.
