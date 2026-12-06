# DeFi Exp1 Vega: all-record source-backed adjudication

**Date:** 2026-12-06  
**Scope:** all 15 saved Vega formulas across Random 40/60, PCA 40/60, and PCA 80/20 (five seeds each).  
**Method:** direct inspection of the committed results.hybrid.formula strings, formula metadata, sensitivity statuses, and the canonical protocol generator. No historical records were modified.

## Result

**All 15 generated formulas implement the same Vega equation.** The 12 source-backed sensitivity non-equivalences are evaluator false positives caused by local-symbol normalization gaps, not formula-generation errors. The other three records were already marked exact.

| Collection | Seeds reviewed | Alias-style formulas | Descriptive-name formulas | Sensitivity exact | Sensitivity non-equivalent |
|---|---|---:|---:|---:|---:|
| Random 40/60 | 42, 99, 123, 777, 2024 | 3 | 2 | 2 | 3 |
| PCA 40/60 | 42, 99, 123, 777, 2024 | 4 | 1 | 1 | 4 |
| PCA 80/20 | 42, 99, 123, 777, 2024 | 5 | 0 | 0 | 5 |
| **Total** | **15 records** | **12** | **3** | **3** | **12** |

## Canonical source definition

The protocol generator in hypatiax/protocols/experiment_protocol_defi.py defines:

~~~python
d1 = (log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * sqrt(T) + 1e-10)
vega = S * norm.pdf(d1) * sqrt(T)
~~~

The saved task metadata records:
- Target: S * norm_pdf(d1) * sqrt(T)
- Variables: spot_price, implied_volatility, time_to_expiry
- Source-defined constants: strike = 100, risk_free_rate = 0.04
- Generated input domain: spot price 80–120; implied volatility 0.10–0.50; time to expiry 0.15–1.05.

The generated formulas compute the same d1 numerator and denominator structure and expand the standard normal density:
\[
\operatorname{norm\_pdf}(d_1)
= \frac{1}{\sqrt{2\pi}}\exp\left(-\frac{d_1^2}{2}\right).
\]
They then multiply by spot price and sqrt(T). All generated formulas include the source constants 100 and 0.04.

## Two equivalent generated-code forms

### Form A — local aliases (12 records)

The generated function binds:
- S = spot_price
- sigma = implied_volatility
- T = time_to_expiry
- K = strike
- r = risk_free_rate

It then computes:

~~~python
d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
return S * np.sqrt(T) * (1.0 / np.sqrt(2.0 * np.pi)) * np.exp(-0.5 * d1 ** 2)
~~~

### Form B — descriptive input names (3 records)

The generated function computes the same expression directly using spot_price, implied_volatility, time_to_expiry, strike, and risk_free_rate, without the intermediate aliases. It uses the same inline normal-density expansion.

The two forms differ only in variable naming and harmless numeric-literal formatting (for example, 1 versus 1.0).

## Why the sensitivity evaluator disagreed

The three descriptive-name formulas are the three sensitivity exact matches. The 12 alias-style formulas are the 12 sensitivity non-equivalences. On records where strict validation diagnostics were saved, the parser reports:

~~~
FormulaParseError: unmapped symbol: S
~~~

This is a schema/normalization failure: S is explicitly assigned from spot_price, and likewise for sigma, T, K, and r. The evaluator did not consistently propagate those local assignments before comparing the expressions. The mathematical identity for the inline normal density is also not normalized by the strict symbolic comparison.

For PCA 80/20, the historical record does not include the same symbolic_validation detail object, but its saved generated formula was inspected directly and matches Form A. The family-level sensitivity artifact classifies those five records as non-equivalent.

## Numerical stabilizer qualification

The protocol's numerical generator adds 1e-10 to sigma * sqrt(T) when computing d1. The saved symbolic target omits this implementation stabilizer, and the generated LLM formulas also omit it. Since the declared domain has strictly positive volatility and time to expiry, the stabilizer is only a tiny numerical perturbation; it does not change the intended analytic Vega equation. Accordingly, this report calls the formulas **source-backed mathematically equivalent to the saved analytic target**, not bit-for-bit identical to the generator's floating-point implementation.

## Adjudication decision

1. Reclassify all 12 Vega sensitivity non-equivalences as **evaluator false positives** in the separate scientific adjudication layer.
2. Retain the historical sensitivity statuses (3 exact, 12 non-equivalent) unchanged for reproducibility.
3. Do not edit saved formulas, targets, prompts, or historical JSON.
4. Add a future evaluator regression test for local assignment propagation and inline normal-density normalization. The test should verify both generated-code forms against the analytic target under the recorded constants and positive input domain.
5. Keep the tiny 1e-10 implementation stabilizer explicit in future numerical-vs-symbolic reports.

## Record provenance

All 15 records were read from these committed files:

| Collection | File path |
|---|---|
| Random 40/60 | hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/hypatiax_defi_benchmark_v3c_4060_results.json and the corresponding seed99, seed123, seed777, and seed2024 files |
| PCA 40/60 | hypatiax/data/results/comparison_results/noise-noiseless/15_pca/hypatiax_defi_benchmark_pca_results_seed{42,99,123,777,2024}.json |
| PCA 80/20 | hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_pca_8020/hypatiax_defi_benchmark_pca_8020_results_seed{42,99,123,777,2024}.json |

Canonical source: hypatiax/protocols/experiment_protocol_defi.py, Vega test block. The source-backed alias mapping is in scripts/analysis/adjudicate_4060_source_backed_aliases.py.

No benchmark reruns, LLM/provider calls, or model training were performed. This was a read-only record/source inspection.
