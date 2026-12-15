# Exp2 Feynman extrapolation results audit

 > Descriptive audit of existing records; no experiment was run and no input was changed.

- Records: 180
- Domains: 11
- Methods: 6
- Successful records (task success flag): 179
- Failed records: 1
- Explicitly excluded records: 30
- Unverified/missing formula records: 31
- Missing far-metric records: 122
- Non-finite far-metric records: 9
- Negative far-R² records: 13

## Per-method summary

| Method | Records | Excluded | Non-placeholder formula fields | Valid far metrics | Median far R² | Median far RMSE | Negative far R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| EnhancedHybridSystemDeFi (core) | 30 | 0 | 30 | 0 | n/a | n/a | 0 |
| HybridDiscoverySystem v50_2 (tools) | 30 | 0 | 30 | 23 | 0.99999994 | 0.00013412434 | 8 |
| HybridSystemLLMNN all-domains (core) | 30 | 30 | 0 | 0 | n/a | n/a | 0 |
| ImprovedNN (core) | 30 | 0 | 30 | 0 | n/a | n/a | 0 |
| PureLLM Baseline (core) | 30 | 0 | 29 | 0 | n/a | n/a | 0 |
| SymbolicEngineWithLLM (tools) | 30 | 0 | 30 | 26 | 1.0000000 | 0.000017372044 | 5 |

## Audit flags
- `failed_records`: 1
- `explicitly_excluded_records`: 30
- `unverified_or_missing_formula_records`: 31
- `missing_far_metrics`: 122
- `nonfinite_far_metrics`: 9
- `negative_far_r2`: 13

Descriptive audit only. A non-placeholder formula field is not proof of independently verified provenance. Do not interpret training success as far-extrapolation success. Excluded or unverified rows are not evidence of verified discovery. Missing/non-finite far metrics are not scored.
