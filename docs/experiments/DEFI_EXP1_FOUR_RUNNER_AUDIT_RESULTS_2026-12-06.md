# DeFi Exp1 four-runner saved-results audit — 2026-12-06

## Execution record

- GitHub Actions run: [47663064247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47663064247)
- Branch: `master`
- Audited commit: `b54955cb885e285bf7908447189147f6b628ce89`
- Outcome: successful; both the strict symbolic audit and source-backed alias sensitivity audit completed and their four detailed output files were uploaded as the workflow artifact.
- Scope: offline, read-only adjudication of committed per-case JSON records. No benchmark reruns, LLM calls, model training, or changes to historical result files.

## Strict symbolic audit

| Collection | Cases | Exact symbolic | Not equivalent | Not assessable | Ground truth missing |
|---|---:|---:|---:|---:|---:|
| Random 40/60 | 370 | 80 | 25 | 265 | 0 |
| Random 80/20 | 370 | 0 | 0 | 0 | 370 |
| PCA 40/60 | 370 | 85 | 20 | 265 | 0 |
| PCA 80/20 | 370 | 85 | 20 | 265 | 0 |
| **Total** | **1,480** | **250** | **65** | **795** | **370** |

Formula metadata was valid for all 1,480 records. The 370 Random 80/20 records have no saved ground-truth expressions and remain `ground_truth_missing`; no answer key was reconstructed.

## Source-backed alias sensitivity audit

This secondary analysis applies equation-specific aliases and source-backed constants. It does not replace the strict baseline.

| Collection | Cases | Exact symbolic | Not equivalent | Not assessable | Ground truth missing |
|---|---:|---:|---:|---:|---:|
| Random 40/60 | 370 | 251 | 114 | 5 | 0 |
| Random 80/20 | 370 | 0 | 0 | 0 | 370 |
| PCA 40/60 | 370 | 248 | 114 | 8 | 0 |
| PCA 80/20 | 370 | 252 | 115 | 3 | 0 |
| **Total** | **1,480** | **751** | **343** | **16** | **370** |

No invalid alias targets were reported. This only establishes that proposed targets were present in the declared record schema or source-backed constants; it does **not** establish semantic correctness. Each applied mapping must be checked against its canonical equation definition before being used to support a scientific claim.

## Interpretation and limitations

- The increase from 250 to 751 exact symbolic matches indicates that source-backed naming/constant mappings make many previously unassessable cases comparable.
- The 343 source-backed non-equivalences are not directly comparable to the 65 strict non-equivalences: the sensitivity pass makes substantially more cases assessable.
- Liquidation-price and impermanent-loss breakeven fee-rate deviations remain important review targets.
- The missing-ground-truth set remains unchanged at 370 cases.
- Predictive fit metrics are not evidence of symbolic identity.

## Detailed outputs

The successful workflow uploaded the full detailed reports and machine-readable JSON outputs in artifact [`defi-exp1-saved-results-audit-47663064247`](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47663064247/artifacts/15992334864). The artifact contains:
- `DEFI_EXP1_FOUR_RUNNER_SAVED_RESULTS_AUDIT_2026-12-06.md`
- `defi-exp1-four-runner-symbolic-audit-2026-12-06.json`
- `DEFI_EXP1_FOUR_RUNNER_ALIAS_SENSITIVITY.md`
- `defi-exp1-four-runner-alias-sensitivity.json`

The Actions artifact has a 90-day retention period; this committed summary is the durable repository record of the run.
