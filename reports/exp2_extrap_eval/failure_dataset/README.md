# Failure dataset: exp2 extrapolation, run 50367383115

Built by `scripts/analysis/build_failure_dataset.py` (no LLM, no network) from the saved
`benchmark_results_extrap.json` and `discovery_reports_extrap.json`.

## Files
- `failures_by_method.csv|json` - all 588 (equation variant x method) records with a failure label.
- `failures_only.csv` - the 184 records where the method did not reach R2 >= 0.99 in both regions.
- `candidates_v50_2.csv` - all 419 HybridDiscovery v50.2 candidates (332 LLM proposals, 87 PySR) with
  provenance, Pareto/selection flags and hard-constraint failures. Candidates carry no far-region R2 by
  design (far data is never used for selection).
- `summary.json` - counts.

## Failure modes (threshold R2 = 0.99; train = `train_r2`, far = `far_r2`)
| category | meaning |
|---|---|
| `both` | wrong formula: fails in the training region and in the far region |
| `extrapolation_only` | fits the training region but fails far away |
| `in_sample_only` | fails in sample but passes far (rare) |
| `no_prediction` | method returned no usable predictor |
| `none` | not a failure |

`recomputed_train_r2` / `recomputed_far_r2` re-evaluate the saved formula against the ground-truth law
on fresh points (single-variable variants only, 184 records); 154 of 164 comparable records agree with
the saved far R2 within 0.05. Treat these as a cross-check, not as the primary metric.

## What the data show
- LLM family (PureLLM, EnhancedHybrid, HybridLLMNN): 12 failures each, all `both` - wrong formula on four
  laws (Nernst, Clausius-Mossotti, Fourier, Zeeman); they never fail by extrapolation alone.
- ImprovedNN: 46 `extrapolation_only` failures - it fits the training region but does not extrapolate.
- SymbolicEngine+LLM and v50.2: the dominant failure is `no_prediction` (41 and 54); when they do return a
  formula it is almost always right. Several of these were handoff bugs fixed after this run (PRs 731, 736,
  738, 742), so the counts overstate the methods' intrinsic failure rate.

## Caveats
Single seed, noiseless data, 30 laws (variants of one law are correlated). Equation names contain named-law
text, so LLM successes may be recall. Not a general benchmark of failure modes.
