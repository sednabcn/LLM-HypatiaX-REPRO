# DeFi Exp1 four-runner source-backed symbolic adjudication

**Date:** 2026-12-06  
**Scope:** The 65 `not_symbolically_equivalent` records from the offline four-runner saved-results audit. This is a source adjudication of existing records, not a rerun.

## Executive result

The original audit reported 65 strict symbolic mismatches across the three collections with saved ground truth. Source inspection separates them into:

| Family | Cases | Source-backed conclusion |
|---|---:|---|
| Four liquidation-price families | 60 | Confirmed generated-formula deviations from the canonical protocol |
| Impermanent-loss breakeven | 5 | Formal difference at zero volume share; zero is outside the generated domain. The protocol's numerical target also includes a small stabilizer absent from its saved expression. |
| **Total** | **65** | The strict symbolic status remains unchanged; interpretation is refined by the declared input domain. |

The 60 liquidation cases comprise four equation families across five seeds in each of Random 40/60, PCA 40/60, and PCA 80/20. The five impermanent-loss cases are in Random 40/60.

## Confirmed liquidation deviations

The canonical source is `hypatiax/protocols/experiment_protocol_defi.py`.

The trading generator sets `maintenance_margin = 0.8` and computes:

- Long: `entry_price * (1 - 1 / (leverage * maintenance_margin))`
- Short: `entry_price * (1 + 1 / (leverage * maintenance_margin))`

The liquidation generator independently documents and computes the same definitions. Its metadata records the explicit `0.8` factor and constant. Existing contract tests in `tests/test_4060_defi_formula_contracts.py` also assert the numerical long/short behavior.

In the saved generated formulas:
- `Liquidation Price Long` and `Liquidation Price Short` omit the `0.8` maintenance factor.
- `Liquidation price for leveraged long` uses a different leverage coefficient.
- `Liquidation price for leveraged short` uses a different coefficient and sign.

These are actual formula deviations under the repository's own canonical protocol and variable schema, not naming or parser failures.

## Impermanent-loss breakeven: domain-qualified result

The canonical liquidity generator creates:

```python
il_pct = np.linspace(0.001, 0.15, n)
volume_share = np.linspace(0.001, 0.10, n)
breakeven_fee = il_pct / (volume_share + 1e-10)
```

Its saved ground-truth string is `il_pct / volume_share`. The generated expression in the five saved records adds a zero guard using `np.where(volume_share == 0, np.inf, ...)`.

There are two distinct comparisons:

1. **Generated expression versus saved ground-truth string:** they agree whenever `volume_share != 0`. The canonical generator's declared range is 0.001–0.10, so zero is not in the generated domain and the guard does not change any benchmark input.
2. **Numerical target versus saved ground-truth string:** the numerical target divides by `volume_share + 1e-10`, while the saved string omits that stabilizer. This creates a small numerical difference on positive inputs. It is not a zero-guard failure, and it should not be silently called exact equality.

Therefore, retain the strict global symbolic mismatch status in the historical audit, but describe these five records as **domain-equivalent with a small target-stabilizer discrepancy**, not as five confirmed generated-formula errors.

## Regression coverage

The source-backed test added to `tests/test_4060_defi_formula_contracts.py` checks:

- the canonical saved expression;
- the generated positive `volume_share` range excludes zero;
- the zero-guarded expression is finite on every generated input;
- the numerical target with its `1e-10` stabilizer is close to the saved expression over the declared domain.

This test protects the domain qualification without changing the historical result records, answer-key strings, prompts, or generated formulas.

## Reproducibility and safeguards

- Read-only source inspection of the canonical protocol and saved-result audit findings.
- No benchmark or model reruns, no LLM/provider calls, and no training.
- No historical result JSON or saved answer-key metadata modified.
- The original four-runner audit's strict symbolic counts are not rewritten; this report adds source and domain interpretation.
