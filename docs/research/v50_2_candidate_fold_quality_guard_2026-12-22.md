# v50.2 candidate promotion and fold-quality guard

Date: 2026-12-22

## Change in this PR

The Exp2 v50.2 adapter now declares an operational
`max_candidate_mean_normalized_rmse=1.0` threshold for the candidate's
training-only forward-fold validation. The threshold is deliberately separate
from `max_mean_normalized_rmse`, which controls search-configuration selection.

The Pareto selector still ranks candidates using training-only evidence and
does not consume far/test metrics. If the selected candidate's mean finite
forward-fold normalized RMSE exceeds the configured candidate threshold, the
report retains the candidate and its Pareto evidence but changes its status to
`provisional`. This avoids silently calling a candidate accepted merely
because it has strong full-training replay.

The threshold is an explicit operational policy inherited from an existing
v60 training-CV convention. It is **not** a calibrated probability, a
universal physical acceptance limit, or evidence that a candidate below 1.0
will extrapolate successfully. It must be evaluated on a broader held-out
equation/domain dataset before being described as statistically calibrated.

## What this changes for the audited capacitor case

The audited selected candidate had mean forward-fold normalized RMSE about
2.3755. Under this policy it would remain available for inspection but its
candidate report would be provisional, despite full-training replay R2 about
0.9979. The threshold is evaluated only from internal training folds; no far
scores are read by the selector.

This PR does not rerun the capacitor experiment and does not rewrite any
historical artifact. The status is a prospective policy change.

## Fold-local expression promotion: deliberately not automatic yet

The investigation found near-quadratic expressions in fold-local search
diagnostics. Those expressions were discovered under fold-specific learned
transforms, scaling, feature engineering, and fit partitions. Copying their
display strings directly into the final full-training search as raw-space
initial guesses would be unsafe: the expression may refer to fold-space
features or transformed targets, and the artifact does not yet provide a
verified inverse transform / seed schema for every expression.

A safe promotion implementation must therefore:

1. Persist each fold candidate's raw feature schema, fitted preprocessing
   state, target transform, expression, and seed lineage.
2. Convert or refit each promoted candidate under a fresh full-training
   preprocessing state using only the full training region.
3. Treat promoted candidates as additional search proposals, not as accepted
   answers; run the same typed scientific gates and full set of training-only
   forward folds on them.
4. Record source fold IDs, source expression hash, full-training refit result,
   and whether the candidate was selected.
5. Never consult far/test targets during promotion or ranking.

That is a separate implementation because the current fold-search output does
not expose a proven raw-space candidate-seed contract. This PR does not fake
that handoff or treat retrospective far scores as a selection signal.

## Artifact data contract required for a stronger EDF audit

Future protocol artifacts should optionally persist, for each split:

- ordered raw `X_train` and `X_far` matrices, column names, dtype, shape,
  row ordering, and a split fingerprint;
- each candidate's far prediction vector keyed by immutable candidate ID,
  expression hash, and predictor/preprocessor version;
- each fold's expression, feature schema, fitted transform state, target
  transform, and fold row indices;
- declared units, variable domains, physical constraints, and the exact
  source of each declaration.

These are passive audit outputs. They must not trigger candidate evaluation,
worker execution, or recomputation during artifact collection. Far predictions
may be computed only in the normal experiment evaluation path, after
selection is frozen, and must remain excluded from all selection gates.

## Validation scope

The new unit tests cover provisional status, passing thresholds, and invalid
threshold values. The smoke workflow runs the focused Pareto report tests.
No experiment workers, workflow dispatches, checkpoint restores, canonical
result writes, or scientific reruns are part of this PR.
