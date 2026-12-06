# DeFi Exp1 parser/schema and liquidation remediation findings

**Date:** 2026-12-06  
**Base revision:** `bdb5e8b2d6a02efc172095fc2e8c1be45b817895`  
**Scope:** Offline source and saved-artifact inspection for the four-runner symbolic audit. No historical result JSON was edited; no benchmark, model, or provider calls were made.

## 1. The 60 liquidation mismatches are four repeated generation errors

The 60 records are four equation families repeated across five seeds and three collections (Random 40/60, PCA 40/60, PCA 80/20). They reduce to four unique generated expressions (the leveraged-short expression has a whitespace-only variant):

| Saved equation family | Canonical protocol expression | Saved generated expression | Finding |
|---|---|---|---|
| Liquidation Price Long | `entry_price * (1 - 1/(leverage * 0.8))` | `entry_price * (1 - 1 / leverage)` | Omits the 0.8 maintenance-margin factor |
| Liquidation Price Short | `entry_price * (1 + 1/(leverage * 0.8))` | `entry_price * (1 + 1 / leverage)` | Omits the 0.8 maintenance-margin factor |
| Liquidation price for leveraged long | `entry_price * (1 - 1/(leverage * 0.8))` | `entry_price * (1 - 1 / leverage + 0.8 / leverage)` | Uses a different coefficient |
| Liquidation price for leveraged short | `entry_price * (1 + 1/(leverage * 0.8))` | `entry_price * (1 - 1 / leverage + 0.8 / leverage)` | Wrong sign and coefficient |

The canonical definitions are independently implemented in `DeFiExperimentProtocol._generate_trading_tests` and `_generate_liquidation_tests`. The latter includes `maintenance_margin = 0.8` in metadata for its leveraged long/short cases. The trading-family records' metadata does not include that constant, and their descriptions do not state the 80% maintenance-margin assumption. The LLM prompt only receives the description, domain, ordered variable names, and declared constants; it deliberately excludes the answer key. This leaves the trading-family coefficient under-specified in the prompt. For the liquidation-family cases, the 0.8 constant is supplied, but the model still applies it incorrectly: that part is a generation/reasoning error, not an evaluator failure.

**Remediation direction:** for future runs, improve the source-backed natural-language task definition and include the missing `maintenance_margin=0.8` constant in the trading-family metadata. Do not expose `ground_truth` or copy the answer-key expression into the prompt. Treat this as a benchmark prompt/protocol version change; do not rewrite historical formulas or retroactively count them as corrected.

## 2. Parser/schema gap: most unresolved cases need explicit source aliases

The four-runner audit has 795 `not_assessable` records among the three collections with saved answer keys (265 in each collection). All 1,110 answer-key-bearing records have a variable schema, but no saved record contains a non-empty `ground_truth_aliases` mapping.

A lexical inventory of identifiers in the 1,110 saved ground-truth expressions, compared with each record's declared variables/constants and the evaluator's built-in mathematical names, found these recurring unmapped identifiers:

| Identifier | Occurrences | Equation families in which it appears |
|---|---:|---|
| `S` | 120 | Black-Scholes, option Greeks, intrinsic value, put-call parity, moneyness |
| `T` | 90 | Option Greeks, forward price, put-call parity |
| `x` | 75 | Constant-product AMM, price impact, output amount, slippage |
| `d1` | 75 | Black-Scholes and option Greeks |
| `volatility` | 60 | VaR and expected shortfall |
| `rho` | 60 | Incremental/correlated portfolio risk |
| `P_upper`, `P_lower` | 60 each | Capital efficiency and concentrated-liquidity equations |
| `r` | 60 | Impermanent loss, forward price, option theta |
| `K` | 60 | Option pricing and intrinsic value |
| `sigma` | 45 | Kelly position sizing and option Greeks |
| `rT`, `d2` | 45 each | Black-Scholes and option Greeks |
| `k`, `staked`, `days`, `dx`, `y`, `borrowed`, `collateral`, `portfolio`, `var1`, `var2` | 30 each | AMM, staking, lending, and correlated-risk families |
| `fee`, `loan`, `deposit`, `commission`, `liq_provided`, `pool_liq`, `daily_te`, `v1`, `v2`, `L`, `delta_p`, `rate`, `t`, `n`, `supplied`, `utilization`, `util`, `m`, `vol`, `mark`, `index`, `mu`, `upnl`, `ES`, `collat_a`, `collat_b`, `spot`, `loss_pct`, `q`, `ES1`, `ES2`, `amount` | 15 each | Multiple protocol-specific equation families |

This is a triage inventory, **not** an instruction to map every identifier automatically. For example, `S`, `K`, `T`, `d1`, and `d2` are meaningful option notation whose mapping must be checked against each equation's actual ordered feature schema. Likewise, `x` and `y` can refer to different reserves in different AMM cases. A global alias dictionary would be unsafe.

**Remediation direction:** add explicit per-case aliases at the protocol metadata source only after verifying the generator's feature order and equation definition. Keep unknown symbols `not_assessable`. Do not infer aliases from generated formula parameter names or from high R².

## 3. Safe parser improvement implemented on this branch

The existing AST evaluator rejected a formula if a simple sequential assignment rebound a positional parameter or a previously assigned local. Such assignments have well-defined Python expression semantics and can be represented safely without executing generated code.

The branch changes the symbolic environment to evaluate the right-hand side against the current bindings and then update the target binding. Declared numeric constants remain immutable and a conflicting reassignment still fails closed. Regression tests cover parameter rebinding, local reassignment, and constant protection.

This change is intentionally narrow: it does not add attribute access, arbitrary calls, imports beyond the existing `numpy as np` allowance, loops, comprehensions, or code execution. It does not claim that all 795 not-assessable cases are resolved. The saved-results audit must be rerun offline against the same immutable input files to measure the exact recovery before any new counts are reported.

## 4. Guardrails and next steps

1. Run the symbolic-equivalence unit tests and the full four-runner offline saved-results audit on this branch.
2. Review the updated per-case reason counts to confirm how many historical records are recovered by sequential assignment semantics.
3. Build a source-verified, per-equation alias mapping table in the protocol generator; test every alias against the declared feature schema.
4. Version any future prompt/metadata change for liquidation semantics. Keep the answer key excluded from prompts.
5. Preserve historical result files and the original audit counts; publish any revised audit as a separate, reproducible report.

No historical JSON, answer key, benchmark score, or generated formula was modified in this remediation work.
