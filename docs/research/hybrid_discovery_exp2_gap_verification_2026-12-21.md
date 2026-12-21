# HybridDiscovery Exp2 gap-verification protocol (2026-12-21)

## Purpose

Measure whether PR #765's training-only `expanding_window` validation changes HybridDiscovery's extrapolation results on three fixed cases selected from the previous 98-case Exp2 artifact. This is a bounded diagnostic, not an official aggregate and not evidence about all equations.

**Causal limitation:** the historical run predates PR #758 (parser, failure handling, and hybrid-search repairs), PR #761 (subprocess output repair), PR #763 (acceptance telemetry), and PR #765 (expanding-window validation). Therefore a before/after score difference measures the combined evolution of the pipeline; it cannot be attributed to PR #765 alone. A same-source randomized-fold control would be required for isolated causal attribution.

## Fixed cases

| Task | Equation ID | Domain | Direction | Earlier training R² | Earlier far R² |
|---|---|---|---|---:|---:|
| Capacitor energy | `II_11_28_capacitor` | electromagnetism | joint | 0.997860000683020 | 0.324446720401815 |
| Stefan–Boltzmann | `FEY_THERMO_SB` | thermodynamics | T | 0.997383603910973 | 0.904390763743688 |
| Coulomb's law | `I.12.2` | electrostatics | q1 | 0.993820010965534 | 0.983736700771775 |

Historical reference: workflow run [50634657642](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50634657642), seed 42, 200 samples, 80/20 split, multiplier 2.0, source commit `698fb7c143262af5dc482c1740f10b3912f9ee40`.

The helper stores, per case:
- Earlier training R² and far-region R²/RMSE.
- Earlier far-target SHA-256 computed from the 40 ordered float64 target values.
- Earlier training-range maximum and far ceiling.
- Equation identity, domain, direction, and feature schema.

## Comparability gate

A new result is labelled comparable only when all of the following match:
1. Seed 42 and 200 samples.
2. 160 training rows, 40 far rows, train fraction 0.8, multiplier 2.0.
3. The saved far target vector has the same SHA-256 as the historical run.
4. The training-range maximum and far ceiling match the historical run within tight floating-point tolerance.
5. The reported far R² matches a fresh calculation from the saved aligned far target and prediction arrays using the canonical R² scorer.

If any comparability test fails, the diagnostic records the outcome as non-comparable and does not report an R² delta. It does not silently call a changed split an improvement or regression.

## Execution controls

- One shard, fixed task manifest of exactly three equation/direction cases.
- HybridDiscovery method 6 only.
- Seed 42, 200 samples, 80/20 split, multiplier 2.0.
- Each case writes to a fresh isolated output directory.
- Existing runner helper uses `--no-checkpoint` and disables the LLM cache for these direct runs.
- Workflow checkpoint-plan and worker-cache restore/save, committed-checkpoint seeding, checkpoint copying, repository commit, and commit-verification steps are disabled for this diagnostic.
- Outputs are uploaded as a run artifact only. No canonical result files are changed.
- Each case failure is preserved in the summary; the fixed manifest continues to the next case.
- No method acceptance threshold is modified and far-region labels are never used for candidate selection.

## Interpretation

For the training-to-far gap, the helper uses the saved frozen-predictor training replay R² only when its verification flag is true. It reports `training_replay_R² − far_R²`, the change in the absolute gap relative to the historical artifact, and a separate `training_far_gap_closed` flag. This is distinct from the far-R² delta: a gap can narrow because training fit changed, because far performance changed, or both.

The result reports:
- Training R² (recorded by the benchmark) and available frozen-predictor training replay R².
- Far-region R² recomputed from saved aligned predictions.
- Per-case change from the historical far R², but only where the comparability gate passes.
- Selected candidate route and method path when the report exposes them.
- A count of comparable, improved, degraded, and non-comparable cases.

A better far-region R² on this diagnostic is evidence only for that equation/direction and seed. It does not establish general improvement across the 98-case benchmark. A score change without a matching target-vector fingerprint and split boundary is not considered protocol-comparable. Even when protocol-comparable, the historical code revision differs, so the delta is not evidence that expanding-window validation alone caused the change.

No experiment workers are dispatched by this PR. A manual workflow dispatch after PR merge is required for measurement.
