# Paper 1 — Core-15 primary analysis

- Primary contrast (test R², LLM on − LLM off): **-0.008336**
- Equation-cluster bootstrap 95% interval: **[-0.025046, 0.000051]**
- Equations with paired finite metrics: 12/15
- Repeated seeds per equation: 5

## Arm completion

| Arm | Successful / attempted | Completion rate |
|---|---:|---:|
| hypatia | 63 / 75 | 0.840 |
| hypatia_nollm | 61 / 75 | 0.813 |

## Interpretation limits

- This is an in-domain random-row holdout, not an unseen-equation-family generalization test.
- The inferential resampling unit is the equation; seeds are repeated measurements.
- Failed or non-finite outcomes remain in completion denominators and are not silently counted as successes.
- This script does not score symbolic recovery and makes no equation-recovery claim.
- The bootstrap interval is descriptive uncertainty over the 15 fixed Core-15 equations; external generalization requires a broader benchmark.
- Recorded fingerprints match; arrays were not independently regenerated here.
- Worker manifests are shared configuration records, not proof of identical realised compute.
- Reported worker code and engine_version must not be conflated with a v50.2 product label.
- Training-score and corrected test-score replay not rerun here; prior ledger documents hybrid replay.
- The historical configurations are not established to differ only in LLM enablement.
