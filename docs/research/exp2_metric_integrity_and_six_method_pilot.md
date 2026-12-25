# Exp2 metric-integrity audit and bounded six-method pilot

**Status:** preparation only; no experiment was dispatched by this change.

## Frozen starting point

- Master baseline: `e891f6ccae5afd42402d728e064ee49e96f613ef` (PR #858 merge).
- Route smoke: run `51840825913`, seed 42, three cases; this passed its route/no-LLM acceptance gate.
- The route smoke exercises method 6 only. It is not evidence that methods 1-5 work end-to-end.
- Prior artifacts summarize prediction hashes/row counts but do not expose aligned target and prediction vectors needed for independent recomputation. Consequently, worker-vs-replay metric integrity remains unresolved.

## New bounded pilot

`scripts/ci/run_exp2_six_method_pilot.py` runs one pre-registered equation (Photon energy, `I.34.27`) once with methods 1-6, seed 42, 40 samples, five PySR populations, and 180-second PySR/method timeouts. It refuses a non-empty output directory and writes a diagnostic summary. It is not the 98-equation cohort and must not be used to make scientific generalization claims.

Run only after the branch has passed CI and a human reviews the resource profile:

```bash
python scripts/ci/run_exp2_six_method_pilot.py \
  --output-root /tmp/exp2-six-method-pilot
```

The summary verifies that all six method records exist. Method success/failure remains explicit per method; a present record is not itself a pass.

## Metric audit input contract

`scripts/ci/audit_exp2_prediction_metrics.py` accepts a JSON file with this schema:

```json
{
  "schema_version": "exp2_metric_audit_input_v1",
  "records": [
    {
      "case_id": "I.34.27",
      "method": "method_6",
      "y_true": [1.0, 2.0, 3.0],
      "y_pred": [1.0, 2.0, 2.0],
      "reported_r2": 0.5,
      "reported_rmse": 0.5773502691896257
    }
  ]
}
```

The audit recomputes R² and RMSE from same-length finite vectors, rejects zero-variance targets and duplicate case/method records, and fails on reported-vs-recomputed mismatches. It deliberately does not fabricate vectors or infer them from hashes. Existing protocol artifacts must first be extended/exported to provide aligned targets and predictions, or an exact deterministic replay must reconstruct them from saved inputs, fitted expressions, and preprocessing state.

## Acceptance gates

1. **Artifact sufficiency:** every scored case/method has immutable target/prediction vectors (or reproducible replay inputs), row alignment metadata, and hashes.
2. **Metric agreement:** independently recomputed R²/RMSE match reported metrics within pre-registered tolerances; any discrepancy is investigated, not averaged away.
3. **Six-method pilot:** all six method records exist; each method's success, errors, route, and prediction provenance are inspected. No absent method is counted as a pass.
4. **No cohort dispatch:** no full 98-equation run until gates 1-3 pass, configuration/commit are frozen, paired arms are specified, and explicit authorization is given.

## Scope and safety

This branch does not change master, seed/checkpoint branches, or official benchmark definitions. It does not launch PySR, LLM, neural, or full-cohort jobs during CI. The pilot is an explicit command and should be run once on an isolated output root after review.
