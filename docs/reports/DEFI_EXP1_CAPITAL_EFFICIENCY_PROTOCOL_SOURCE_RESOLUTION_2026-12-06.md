# DeFi Exp1 Capital Efficiency protocol-source resolution — 2026-12-06

**Status:** source review complete; historical benchmark unchanged  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Scope:** resolve the Capital Efficiency task contract against the pinned protocol source and authoritative Uniswap v3 mathematical documentation. This is a protocol-definition adjudication, not a rerun or a retrospective change to saved answers.

## 1. Decision

**The historical Capital Efficiency task is under-specified.** The stored target is a dimensionless price-range score,

```text
P_upper / (P_upper - P_lower)
```

It is not, by itself, a complete definition of Uniswap v3 capital efficiency. Uniswap v3's concentrated-liquidity construction depends on the position's lower and upper price bounds and the current price; the token amounts represented by a given liquidity depend on where the current price lies in that interval.

The generated expression observed in the saved records,

```text
(sqrt(P_upper)/(sqrt(P_upper)-sqrt(P_lower)))
* (sqrt(P_current)/(sqrt(P_current)-sqrt(P_lower)))
```

is not algebraically equivalent to the stored target. It introduces current price and has the structure of a product of square-root-price factors. However, the source materials reviewed do not establish this product as a canonical Uniswap v3 capital-efficiency multiplier either.

**Adjudication:** retain the historical strict target mismatch for all 15 sensitivity records, but classify the scientific interpretation as **task-definition ambiguity / competing definition**. Do not call the generated expression scientifically correct, and do not call it a confirmed DeFi mathematics error based only on the present task wording.

## 2. What the pinned protocol actually specifies

The historical protocol source is pinned at commit `107fcd6da06fe15833ecdf37c6d2284da84256c8`, file `hypatiax/protocols/experiment_protocol_defi.py` (blob `231c3c43f1c27b35280f48366185f1ee442f099b`). The source-recovered target is:

```text
P_upper / (P_upper - P_lower)
```

The task's saved input context also includes `price_current`, even though the target does not use it. This is a contract inconsistency: the declared feature set suggests a current-price-dependent task, while the target is boundary-only.

The formula has the properties of a range-width score: it is dimensionless, grows as the range narrows, and is independent of current price. Those properties do not make it a complete measure of the capital required to support a position or the liquidity depth delivered at a particular price.

## 3. What Uniswap v3 source material establishes

The Uniswap v3 whitepaper describes a position bounded to a finite interval and models its real reserves using virtual reserves. In the in-range case, the standard token amounts associated with liquidity (L), current price (P_c), lower bound (P_a), and upper bound (P_b) are:

```text
amount0 = L * (1/sqrt(Pc) - 1/sqrt(Pb))
amount1 = L * (sqrt(Pc) - sqrt(Pa))
```

These relations are for (P_a < P_c < P_b). Outside the range, the position is one-sided and the amount formulas change by regime. The whitepaper's virtual-reserve relation is:

```text
(x + L/sqrt(Pb)) * (y + L*sqrt(Pa)) = L**2
```

This establishes why a position's token composition and capital requirement depend on current price as well as its bounds. It does **not** establish a unique scalar named “capital efficiency” without specifying a comparator and a measurement convention.

Primary references:
- Uniswap v3 Core whitepaper, Section 2 (concentrated liquidity and virtual reserves): https://app.uniswap.org/whitepaper-v3.pdf
- Uniswap v3 Core whitepaper, Section 6.2 (virtual reserves, liquidity and square-root price): https://app.uniswap.org/whitepaper-v3.pdf
- Uniswap Developers, “Concentrated Liquidity”: https://developers.uniswap.org/docs/get-started/concepts/liquidity-providers/concentrated-liquidity
- Uniswap Labs, “A Primer on Uniswap v3 Math, Part 2”: https://blog.uniswap.org/uniswap-v3-math-primer-2

## 4. Why the current task cannot choose between the formulas

“Capital efficiency” may refer to several related but distinct quantities:

1. **Range-width score:** a boundary-only proxy, such as the historical target. It measures a property of the selected interval, not capital efficiency in a fully specified economic comparison.
2. **Position token composition / capital requirement:** compute amount0 and amount1 for a specified liquidity, current price, and interval; optionally value the amounts in a stated numeraire. This is a well-defined Uniswap v3 calculation, but it is not itself a normalized efficiency multiplier.
3. **Efficiency multiplier against a baseline:** compare concentrated and baseline liquidity under a specified equal-capital or equal-price-impact condition. This requires the baseline (for example, full-range liquidity), current price, token orientation, valuation numeraire, and the quantity held fixed in the comparison.

The task does not state which of these it intends. It also does not state token orientation, current-price regime, valuation numeraire, baseline position, or whether “efficiency” means liquidity depth per unit capital, capital saved for a target depth, or a range-width proxy.

Therefore neither the historical target nor the generated expression can be promoted to a universal answer from the name alone.

## 5. Required future protocol contract

For a future protocol version, replace the ambiguous “Capital efficiency” task with one explicitly named task. Recommended route: test the underlying Uniswap v3 position math first, then derive any efficiency ratio from an explicit comparator.

A reproducible task should specify:

- protocol/version and price convention (token1 per token0);
- (P_a), (P_b), and (P_c), with the in-range or out-of-range regime stated;
- liquidity (L), or the deposited token amount(s);
- token0/token1 orientation and valuation numeraire;
- the exact baseline being compared (for a multiplier);
- what is held constant (capital, liquidity, or price impact);
- whether output is a token amount, value, range score, or dimensionless multiplier;
- the exact target equation and source citation.

Suggested replacement task A (well-defined core mechanics): **“Uniswap v3 token0 and token1 amounts for an in-range position”**, with the two amount equations in Section 3 and explicit assumptions (P_a < P_c < P_b).

Suggested replacement task B (if an efficiency multiplier is genuinely desired): define “capital efficiency multiplier relative to [named baseline] at [specified current price] for equal [capital or price impact]” and derive the ratio from the two positions' token amounts / liquidity. Do not publish a formula until those comparison conditions are fixed and independently checked.

The old boundary-only score may be retained as a separate synthetic task, but it should be renamed (for example, “inverse normalized price-range width score”) and should not be labelled the Uniswap v3 capital-efficiency formula.

## 6. Historical impact and safeguards

- The 15 historical Capital Efficiency records remain strict non-equivalences against their stored target.
- Their scientific classification remains **task-definition ambiguity / competing definition**, not confirmed model formula error.
- Do not alter historical prompts, formulas, ground truths, result JSONs, or audit statuses.
- Do not substitute a newly selected target into the old records.
- Any revised benchmark task belongs in a future protocol version and must be versioned with its own source citation and tests.
- No benchmark reruns, LLM calls, model training, or historical artifact edits were performed for this review.

## 7. Final disposition

The protocol-source question is resolved: the pinned benchmark target is a simplified boundary-only score, while authoritative Uniswap v3 materials define concentrated positions through virtual reserves and current-price-dependent token amounts. The available evidence supports **task-definition ambiguity**, not a definitive scientific verdict on the generated product expression.

This closes the requested source review. The only remaining action is prospective: choose and preregister the intended capital-efficiency metric before creating a future benchmark version.
