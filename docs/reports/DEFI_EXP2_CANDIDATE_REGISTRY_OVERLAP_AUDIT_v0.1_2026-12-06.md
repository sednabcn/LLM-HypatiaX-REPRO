# DeFi Exp2 candidate registry and overlap audit — v0.1

**Date:** 2026-12-06  
**Protocol:** `defi_exp2_scientific_v0.1`  
**Scope:** offline inventory and cross-catalogue overlap triage; no benchmark execution.

## Decision

The repository's current DeFi catalogues do **not** support freezing a new 30-family DeFi Exp2 cohort.

The audit produced 30 candidate task records. Grouping obvious parameter, output, and algebraic variants by `family_id` yields **22 provisional clusters**. These are not 22 newly eligible families: the candidate set was extracted from existing DeFi Exp1 and LLM-sensitive catalogues, so the families are historical/previously used candidates. **Accepted independent families for a new unused cohort: 0.**

This is a completed inventory/overlap pass, not a scientific validation of every equation. A task's appearance in a protocol generator establishes repository provenance, not canonical correctness or protocol-wide validity.

## Files

- Protocol: `hypatiax/protocols/defi_exp2_scientific_protocol_v0_1.md`
- Machine-readable candidate registry: `hypatiax/protocols/defi_exp2_equation_registry_v0_1.json`
- 30-row cross-catalogue matrix: `hypatiax/protocols/defi_exp2_overlap_matrix_v0_1.csv`
- Design-level specification: `docs/reports/DEFI_EXP2_SCIENTIFIC_PROTOCOL_SPEC_v0.1_2026-12-06.md`

## Inventory method

Inspected the current repository sources and prior audits:

- `hypatiax/protocols/experiment_protocol_defi.py` — broad DeFi generator and task definitions.
- `hypatiax/protocols/experiment_protocol_defi_llm_sensitive.py` — 21 LLM-sensitive financial/DeFi tasks and 6 synthetic controls.
- `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py` — broad 74-task benchmark catalogue.
- `hypatiax/experiments/benchmarks/exp1_ablation.py` — Core-15 ablation implementation.
- `docs/EXP1_SCIENTIFIC_VALUE_AND_REDESIGN.md` — explicit warning that 21+6 is not the independent 30-family cohort.
- `docs/reports/DEFI_EXP1_FINAL_SCIENTIFIC_ADJUDICATION_V1_2026-12-06.md` — source-backed Exp1 adjudications.
- `docs/reports/DEFI_EXP1_CAPITAL_EFFICIENCY_PROTOCOL_SOURCE_RESOLUTION_2026-12-06.md` — Capital Efficiency ambiguity decision.

The overlap matrix has 30 task rows and explicit columns for broad Exp1, the 21-case LLM-sensitive stratum, the separate 6 synthetic controls, Core-15, other registries, and disposition. `unknown` and `unverified` mean exactly that: a complete formula-level comparison has not yet been established. They are not evidence of no overlap.

## Examples of clusters that must not be counted as separate families

| Provisional family | Candidate records grouped | Why they collapse |
|---|---|---|
| `amm.constant_product` | Swap output and reserve recovery | Same constant-product invariant; fee/no-fee and solved-variable variants |
| `amm.impermanent_loss` | Fraction and percentage output | Same relationship with a factor-of-100 output conversion |
| `amm.reserve_price` | Spot price and pending-trade adjusted spot price | Same reserve-price family with a state transition/adjustment |
| `uniswap_v3.position_amounts` | Token0 amount, token1 amount, inverse liquidity from token0 | Same concentrated-position accounting model and algebraic inversions |
| `uniswap_v3.range_score` | Price-bound ratio and square-root-price span | Related range descriptors, neither a complete efficiency multiplier by itself |
| `lending.health_factor` | Single- and multi-collateral forms | Same weighted collateral-threshold/debt relation |
| `lending.ltv` | LTV and collateral-ratio conventions | Reciprocal ratio conventions |
| `lending.liquidation_price` | Long and short liquidation prices | Directional variants of the same margin/liquidation model |
| `risk.var` | Confidence/horizon variants | Parameter variants of one risk measure |
| `risk.expected_shortfall` | Normal-tail and confidence variants | Same tail-risk functional under parameter changes |
| `derivatives.black_scholes_price` | Call and put prices | Paired outputs of the same pricing model |
| `derivatives.black_scholes_greeks` | Delta/Gamma/Vega/Theta | Derivatives of the same pricing model, not four independent families |

## Source and validity caveats

1. Existing generator metadata and target strings are not automatically authoritative financial definitions. Each accepted record still needs a primary source, version/section or contract revision, units, assumptions, domain, and evaluator tests.
2. The LLM-sensitive cohort is 21 domain-informed cases plus 6 synthetic controls. The controls must remain separate and cannot count toward DeFi family size.
3. The Core-15 comparison is explicitly marked unknown/unverified where a formula-level overlap decision has not been made. Do not infer disjointness from different benchmark names.
4. The Capital Efficiency task remains ambiguous: its stored boundary-only target is not a complete Uniswap v3 efficiency measure. The new registry keeps it proposed and non-accepted.
5. A protocol-specific equation requires a named protocol/version and state regime. A generic task label such as “health factor” or “kinked borrow rate” is not enough.
6. Some candidate records are canonical financial mathematics (for example, VaR, Expected Shortfall, and Black-Scholes) rather than DeFi protocol mechanics. Their inclusion in a future DeFi cohort needs a documented scope rationale.

## What is needed to reach 30

A genuinely new 30-family cohort requires a source-expansion phase, not another rearrangement of current task rows:

1. Identify additional primary-source families from named DeFi protocols and verified contract/source revisions.
2. Build source-backed candidate definitions with exact variable schemas, units, assumptions, and valid regimes.
3. Compare every new family against all 22 provisional clusters and the full Core-15, 74-task, and 21-case inventories.
4. Have an independent domain reviewer sign off on family independence and evaluator validity.
5. Continue until 30 **new eligible family IDs** are accepted, or preregister a smaller defensible cohort.

No new cohort has been frozen. No model/API calls, training, benchmark reruns, workflow dispatches, or changes to historical Exp1 records were made.
