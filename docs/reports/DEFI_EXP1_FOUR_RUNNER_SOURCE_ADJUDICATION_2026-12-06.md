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


## Focused cross-check: the 60 liquidation cases in the four-runner sensitivity audit

The later four-runner source-backed alias sensitivity run (Actions run [47663064247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47663064247), audited source revision `b54955cb885e285bf7908447189147f6b628ce89`) reports 343 source-backed non-equivalent cases. A direct read of the committed case JSONs confirms that the same four liquidation families account for 60 of those cases:

| Collection | Seeds | Liquidation cases |
|---|---|---:|
| Random 40/60 | 42, 99, 123, 777, 2024 | 20 |
| PCA 40/60 | 42, 99, 123, 777, 2024 | 20 |
| PCA 80/20 | 42, 99, 123, 777, 2024 | 20 |
| **Total** | **15 collection/seed runs** | **60** |

Each of the four equation families occurs once per seed in each collection (15 records per family). The Random 80/20 collection is excluded because its saved ground-truth expressions are absent.

### Record-level formula comparison

The saved variable schema is `entry_price, leverage` in all four families. The saved expressions and generated formulas are identical across the five seeds and three collections, apart from whitespace in the leveraged-short expression.

| Saved equation ID | Canonical saved ground truth | Generated formula in historical record | Adjudication |
|---|---|---|---|
| `Liquidation Price Long` | `entry_price * (1 - 1/(leverage * 0.8))` | `entry_price * (1 - 1/leverage)` | Omits the 0.8 factor; long-side coefficient is wrong. |
| `Liquidation Price Short` | `entry_price * (1 + 1/(leverage * 0.8))` | `entry_price * (1 + 1/leverage)` | Omits the 0.8 factor; short-side coefficient is wrong. |
| `Liquidation price for leveraged long` | `entry_price * (1 - 1/(leverage * 0.8))` | `entry_price * (1 - 1/leverage + 0.8/leverage)` | Simplifies to `entry_price * (1 - 0.2/leverage)`; canonical decrement is `1.25/leverage`. |
| `Liquidation price for leveraged short` | `entry_price * (1 + 1/(leverage * 0.8))` | `entry_price * (1 - 1/leverage + 0.8/leverage)` | Also simplifies to `entry_price * (1 - 0.2/leverage)`; it is below entry for positive leverage, contrary to the canonical short-side direction. |

### Source evidence and a provenance qualification

At the audited source revision, `DeFiExperimentProtocol._generate_trading_tests` and `_generate_liquidation_tests` independently compute the long and short definitions using `maintenance_margin = 0.8`. The current source also supplies `maintenance_margin` and formula guidance in the generated metadata for these cases. The contract tests in `tests/test_4060_defi_formula_contracts.py` assert the numerical long/short behavior and the 0.8 constant.

However, the historical saved case records do not all carry the same metadata as the current generator source:
- The two records named `Liquidation Price Long/Short` have an empty saved `constants` object.
- The two records named `Liquidation price for leveraged long/short` save `maintenance_margin: 0.8`.
- None of the four historical record groups carries the current `formula_guidance` field.

This is a source/artifact provenance difference. The current protocol source establishes the repository's canonical mathematical definition, but by itself does not prove that every current metadata field was present in the original generation prompt for these historical records. In particular, omission of the 0.8 constant from the first two saved contexts may have under-specified those prompts. Conversely, the latter two saved contexts did include the constant and still produced incorrect formulas. The saved outputs are therefore confirmed deviations from the repository's canonical expression; causal attribution to prompt ambiguity versus model reasoning should remain qualified by the historical prompt/source revision.

### Decision

- Retain all 60 as non-equivalent generated formulas relative to the repository's canonical saved ground truth; do not change historical statuses.
- Treat the first two families as both a formula failure and a historical metadata/provenance gap (missing saved constant).
- Treat the latter two as formula-generation/reasoning failures despite the saved 0.8 constant; the leveraged-short family additionally violates the expected side-of-entry direction.
- For future benchmark versions, keep the constant and explicit long/short directional guidance in the prompt metadata, with the answer key excluded. Record the exact protocol commit and prompt metadata used for each run.
- Do not repair historical formulas, insert aliases, or retroactively count any of the 60 as exact.

This cross-check was read-only: it parsed the 15 committed seed files in each of the three collections and inspected the protocol source and tests. No experiment, model, or LLM was run, and no historical result file was changed.


## Impermanent-loss family adjudication against the four-runner sensitivity records

This section cross-checks the historical saved records in Random 40/60, PCA 40/60, and PCA 80/20 (five seeds each) against the audited protocol source at `b54955cb885e285bf7908447189147f6b628ce89`. It distinguishes three separate tasks that share the phrase “impermanent loss”.

### 1. Impermanent loss percentage: 11 confirmed scale errors

The protocol's AMM generator computes:

```python
price_ratio = np.linspace(0.5, 2.0, n)
il_pct = (2 * np.sqrt(price_ratio) / (1 + price_ratio) - 1) * 100
```

Its declared ground truth is `(2*sqrt(r)/(1+r) - 1) * 100`, with a positive price-ratio domain `[0.5, 2.0]`.

The saved generated formulas split as follows:

| Collection | Seeds missing the ×100 factor | Seeds with ×100 | Confirmed mismatches |
|---|---|---|---:|
| Random 40/60 | 42 | 99, 123, 777, 2024 | 1 |
| PCA 40/60 | 42, 99, 123, 777, 2024 | — | 5 |
| PCA 80/20 | 42, 99, 123, 777, 2024 | — | 5 |
| **Total** | **11** | **4** | **11** |

The 11 incorrect formulas return the fractional impermanent-loss expression but omit the percentage multiplier. This is not a parser or alias issue, and it is not rescued by the positive input domain: it is a factor-of-100 semantic scale error throughout the declared domain. The four Random 40/60 records that include `* 100` match the saved expression.

**Adjudication:** retain these 11 as confirmed generated-formula errors. The proper target is `100 * (2*sqrt(price_ratio)/(1+price_ratio) - 1)` (equivalently, the saved expression above). Do not modify historical records.

### 2. Impermanent-loss breakeven fee rate (IL divided by volume share): five domain-equivalent cases with a small target stabilizer

A separate liquidity-domain generator computes:

```python
il_pct = np.linspace(0.001, 0.15, n)
volume_share = np.linspace(0.001, 0.10, n)
breakeven_fee = il_pct / (volume_share + 1e-10)
```

The saved ground-truth expression is `il_pct / volume_share`. All five Random 40/60 generated formulas use `il_pct / volume_share`, with a `volume_share == 0` guard; all five PCA 40/60 and all five PCA 80/20 records use the unguarded division. Thus, the five strict mismatches from the Random 40/60 collection are not evidence of a generated-formula failure on the declared domain.

The declared domain guarantees `volume_share >= 0.001`; zero is never supplied, so the generated zero guard is inactive. The only numerical difference is the target's `1e-10` denominator stabilizer, absent from the saved ground-truth string. On the declared positive domain, the relative difference between division by `volume_share` and division by `volume_share + 1e-10` is at most approximately `1e-7`. The repository contract test `test_il_breakeven_guard_is_inactive_on_declared_positive_domain` checks the positive range, inactive guard, and numerical closeness.

**Adjudication:** keep the historical strict symbolic mismatch classification unchanged, but interpret these five cases as domain-equivalent within the documented numerical tolerance, not as five confirmed model errors. Preserve the explicit distinction between the numerical target and its simplified saved expression.

### 3. Impermanent loss in constant product: not a mismatch in these records

The protocol's separate constant-product AMM task uses:

```python
il = 2 * np.sqrt(price_ratio) / (1 + price_ratio) - 1
```

with positive price-ratio inputs spanning the declared training/extrapolation ranges. The saved ground truth is `2*sqrt(r)/(1+r) - 1`; all 15 historical generated formulas across the three collections express the same equation. This task has no percentage multiplier because its output is a fractional return, unlike “Impermanent loss percentage”.

**Adjudication:** do not merge this task with the percentage task. It is formula-equivalent in the inspected four-runner records; its previously documented model-fit/extrapolation difficulties are a separate predictive-model issue, not an LLM formula-equivalence error.

### 4. A distinct AMM breakeven task must not be conflated with the liquidity ratio task

The current protocol source also defines `Impermanent loss breakeven fee rate for LP profitability` as a one-input AMM task:

```python
fee_breakeven = 1.0 - 2.0 * np.sqrt(price_ratio) / (1.0 + price_ratio)
```

with `price_ratio` sampled log-uniformly from `[0.25, 4.0]`. This is the explicit absolute impermanent-loss function. It is mathematically different from the older liquidity task `il_pct / volume_share` (two inputs). The inspected historical four-runner records carry the latter task and its ground truth, not this one-input AMM equation. They must remain separate equation IDs/contracts in future reports and tests.

### Overall decision

- **11 confirmed formula errors:** percentage multiplier omitted.
- **5 domain-equivalent strict mismatches:** breakeven zero guard inactive; only a tiny `1e-10` target-stabilizer difference remains.
- **15 formula-equivalent records:** constant-product fractional impermanent loss; no symbolic error found.
- Do not retroactively alter strict audit counts, saved targets, prompts, or generated formulas. Add future tests that assert the percentage scale explicitly and retain the existing positive-domain breakeven contract.
- This was read-only source and saved-record inspection. No benchmark, model, LLM, or training job was run.
