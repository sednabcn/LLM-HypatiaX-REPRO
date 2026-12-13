# Core-15 three-arm matrix: descriptive performance audit

**Campaign:** [workflow run 49038178334](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49038178334)  
**Status:** 60/60 workers recovered; 900/900 equation records terminal; strict paired-matrix validation **fails**.

## Main findings

- Pipeline completion: PySR-only 298/300; Hypatia no-LLM 231/300; Hypatia 220/300.
- Independent scientific gate passes: 274/300, 239/300, and 229/300, respectively. Gate passage is not the same as pipeline completion.
- Completed-case median test R² is 0.99694–0.99734 for PySR-only and 0.99724–0.99743 for the hybrid arms on random splits. PCA medians vary more (0.96905–0.99478).
- Far-OOD statuses across 300 records: PySR-only 270 ok, 21 catastrophic, 7 non-finite, 2 out-of-range; no-LLM 235 ok, 3 catastrophic, 1 out-of-range, 61 unavailable; Hypatia 222 ok, 6 catastrophic, 1 out-of-range, 71 unavailable.
- Recorded hybrid runtimes are lower, but this is not a controlled speedup because budgets, retry policies, and route mix differ.
- No incremental LLM effect is established.

## Split × arm summary

Medians are conditional on successful evaluation; completion and scientific-gate counts use all 75 records.

| Split | Arm | Completion | Gate pass | Median test R² | Median runtime (s) |
|---|---|---:|---:|---:|---:|
| Random 80/20 | PySR-only | 75/75 | 69/75 | 0.99694 | 901.60 |
| Random 80/20 | Hypatia no-LLM | 61/75 | 64/75 | 0.99724 | 392.08 |
| Random 80/20 | Hypatia | 59/75 | 60/75 | 0.99703 | 359.97 |
| Random 40/60 | PySR-only | 75/75 | 70/75 | 0.99734 | 901.47 |
| Random 40/60 | Hypatia no-LLM | 61/75 | 63/75 | 0.99743 | 283.27 |
| Random 40/60 | Hypatia | 58/75 | 61/75 | 0.99743 | 250.80 |
| PCA 80/20 | PySR-only | 74/75 | 67/75 | 0.96905 | 901.59 |
| PCA 80/20 | Hypatia no-LLM | 59/75 | 60/75 | 0.99253 | 328.41 |
| PCA 80/20 | Hypatia | 56/75 | 60/75 | 0.98178 | 344.94 |
| PCA 40/60 | PySR-only | 74/75 | 68/75 | 0.98917 | 901.54 |
| PCA 40/60 | Hypatia no-LLM | 50/75 | 52/75 | 0.99477 | 407.21 |
| PCA 40/60 | Hypatia | 47/75 | 48/75 | 0.99478 | 497.16 |

## Validation blocker

Cross-arm per-equation dataset fingerprints mismatch for 45/300 equation-seed groups: random 80/20 15/75; random 40/60 6/75; PCA 80/20 12/75; PCA 40/60 12/75. The strict validator fails at `random_8020/seed42/equation0`. Therefore, all summaries are arm-specific descriptive results only. No paired tests, confidence intervals, or pooled treatment effects are reported. Do not alter fingerprints or weaken the validator.

See the [recovery audit](CORE15_MATRIX_RECOVERY_AUDIT_49038178334.md) for artifact IDs and provenance.
