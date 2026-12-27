# Core-15 campaign 49381716759: double log inversion

## Defect
The candidate gate publishes a formula in original units, with the log inversion inside it. `discover()` still reported `y_log=True`, so the evaluator inverted it again.

## Affected records
Eight, all in the LLM arm: Price Impact (4), Arrhenius (2), Rate Law (2).

## Verification
- Run on x86_64 with the campaign code (`3f94940a`) and numpy 2.5.5, scipy 1.18.1, scikit-learn 1.9.1, sympy 1.14.0.
- All 300 datasets reproduced: 220 fingerprints match exactly. For the other 80 (PCA splits) the regenerated arrays hashed with the recorded PCA statistics give the recorded fingerprint, so only those statistics differ.
- The recorded test and far R2 of all 494 scored hybrid-arm formulas reproduce. PySR-only scores were not rechecked here.

## Effect
| Measure | Recorded | Corrected |
|---|---:|---:|
| LLM-arm evaluation success | 248/300 | 250/300 |
| LLM minus no-LLM, points | 6.33 [-5.0, 21.7] | 7.00 [-4.33, 22.33] |
| With the 11 missing-RMSE records | 2.67 [-5.3, 11.3] | 3.33 [-4.33, 11.67] |
| Exact sign-flip p (recorded / with 11) | 0.53 / 0.63 | 0.44 / 0.50 |
| LLM-arm median test R2 | 0.99698 | 0.99701 |

The paired far-R2 table is identical. The scientific gate was not re-evaluated.

## Files
- `CORE15_DOUBLE_LOG_INVERSE_CORRECTION_2026-12-27.json`: recorded and corrected values per record.
- `docs/reports/CORE15_CAMPAIGN_49381716759_CORRECTED_*.csv`: corrected split summary and far status.
- `scripts/analysis/correct_core15_double_log_inverse.py`: rebuilds the record and a corrected artifact copy. The original artifact is not modified.
