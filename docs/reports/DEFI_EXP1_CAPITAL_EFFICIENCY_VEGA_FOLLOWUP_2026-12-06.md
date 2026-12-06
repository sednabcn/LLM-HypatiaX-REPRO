# DeFi Exp1 final follow-up: Capital efficiency and Vega

**Date:** 2026-12-06  
**Scope:** record-level review of the two previously unresolved equation families, using the committed Random 40/60 seed-42 record and the protocol source definitions. This is a source/formula review only; no historical artifacts or experiments were changed.

## Capital efficiency

The saved task metadata defines the target as P_upper / (P_upper - P_lower), with inputs price_lower, price_upper, and price_current. The generated expression instead computes:

(sqrt(P_upper)/(sqrt(P_upper)-sqrt(P_lower))) * (sqrt(P_current)/(sqrt(P_current)-sqrt(P_lower)))

This is not an algebraic rewrite of the saved target. It is a different, current-price-dependent concentrated-liquidity construction. The generated expression is therefore a genuine mismatch against the benchmark's explicit stored target, but it is not necessarily nonsensical DeFi mathematics: the prompt/task may be underspecified or the benchmark target may be an oversimplification relative to a Uniswap-v3-style capital-efficiency concept.

**Disposition:** retain the strict source-target mismatch; classify its scientific interpretation as **task-definition ambiguity / competing definition**, not simply a model arithmetic error. The price_current input is absent from the target, making this a clear sign that the generated formula solved a richer/different task.

Prior family sensitivity results report 15 non-equivalent records. No target or alias should be changed post hoc.

## Vega of option

The saved task metadata specifies S * norm_pdf(d1), multiplied by sqrt(T), and records constants strike=100 and risk_free_rate=0.04. The saved generated formula computes:

 d1 = (ln(S/K) + (r + 0.5*sigma^2)*T) / (sigma*sqrt(T))

then returns:

 S * sqrt(T) * (1/sqrt(2*pi)) * exp(-0.5*d1^2)

This is exactly the standard normal density norm_pdf(d1) expanded inline. With the source-backed constants K=100 and r=0.04, it is mathematically identical to the stored Vega target, subject to the positive-volatility and positive-time domain used by the generator.

The symbolic sensitivity pass marked many Vega records non-equivalent because the parser/evaluator did not fully normalize this inline normal-density expansion and/or source-defined constants in all records. This is an evaluator coverage limitation, not evidence that the formula is scientifically wrong. Mixed per-seed status is consistent with differences in how generated expressions were written or parsed.

**Disposition:** classify the inspected Vega formula as **source-backed equivalent**. Do not count these cases as confirmed scientific formula errors solely on the existing symbolic status. A future evaluator improvement can add a narrowly scoped normal-density identity and source-constant substitution, with tests, without changing historical classifications.

## Overall disposition

- Capital efficiency: benchmark-target mismatch confirmed; scientific interpretation qualified as competing task definition / prompt ambiguity.
- Vega: inspected expression is mathematically equivalent after source-backed constant substitution and normal-density expansion; symbolic non-equivalence is a false positive for this representative record.
- Neither finding authorizes rewriting historical ground truth, saved formulas, alias mappings, or previous audit totals. Any revised aggregate must be produced as a separately versioned adjudication layer.

## Provenance

- Saved record: hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/hypatiax_defi_benchmark_v3c_4060_results.json, equation IDs Capital efficiency and Vega of option, seed 42.
- Saved task definitions are in each record's formula_context, including ground_truth_expression, ground_truth_source, and constants.
- Source generator: hypatiax/protocols/experiment_protocol_defi.py.
- Four-runner sensitivity artifact: https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47663064247.
- No benchmark reruns, LLM calls, model training, or edits to historical result files were performed.
