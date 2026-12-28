# Paper 1 — Task 3: statistical analysis and replay validation

**Date:** 2026-12-28 (UK). **Stage:** 00:30–00:45 of the two-hour closeout plan.  
**Status:** complete retrospective analysis with documented replay exceptions; conditional GO for manuscript drafting, **NO-GO for submission until reviewed**. No model fits, provider requests or workflow dispatches were performed.

## Research question and provenance

Does enabling LLM proposals improve in-domain prediction in the historical HDS configurations? The archive is campaign 49381716759, artifact 16802993989, SHA-256 `25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b`. Random 80/20 only (15 equations, five repeated seeds, 200 noisy samples per equation/seed, 160 train and 40 test). The design is retrospective and not preregistered.

Version ambiguity resolved: the benchmark and engine source bytes at [3f94940af77c7040b73208a65a711f02a92a863e](https://github.com/sednabcn/LLM-HypatiaX-REPRO/commit/3f94940af77c7040b73208a65a711f02a92a863e) match the archived SHA-256 hashes. The benchmark imports `hypatiax/tools/symbolic/hybrid_system_v50_2.py` (lines 312–333), whose `ENGINE_VERSION = "5.4"` (line 585) is published as each B/C record's `engine_version` (benchmark line 1732). Thus the paper should name **HDS v50.2 implementation, internal engine version 5.4, pinned source revision**, not an unspecified current engine. Both B/C use the same constructor and shared declared configuration with `use_llm` and mode toggled (benchmark lines 1398–1426). All 225 record protocol signatures match their worker manifests; all 75 B/C search-override pairs match. Both B/C record a 3600 s wall-clock cap and three PySR attempts allowed. A PySR-only records 1400 s and one attempt. These are declared settings, not proof of equal realized computation, candidate opportunities or operator access; LLM-informed search paths can differ. The prior campaign report warns about unequal paths and budgets. C recorded 75 calls/attempts/requests; B recorded zero of each. Requested model alias claude-sonnet-4-6, temperature 0.25; immutable provider backend build unavailable.

## Primary result (frozen Task 1 success + finite test-R² inclusion)

| Quantity | Value |
|---|---:|
| Expected B/C seed pairs | 75 |
| Both evaluation-successful and finite | 58 (77.3%) |
| Equation clusters represented | 12/15 |
| Equation-weighted mean C − B test R² | −0.0083356157 |
| Equation-cluster percentile bootstrap 95% interval | [−0.0250455091, +0.0000506127] |
| Bootstrap replicates / seed | 10,000 / 20261227 |
| Median equation-level difference (descriptive) | −0.0000002622 |

The mean uses paired seed differences averaged within equation, then equal weight across represented equations; bootstrapping resamples equations, not seeds. All 58 pairs reproduce saved test scores in the separate offline replay; one pair has inconsistent training score evidence (see below). Therefore this frozen complete-case result is provisional with respect to the stricter training-replay eligibility gate. The strict-replay sensitivity removes that pair, keeping all 12 represented equations. Neither interval establishes an LLM benefit, harm, or equivalence. The fixed-benchmark uncertainty interval should not be generalized to unseen equation families.

## Completion and failure

| Arm | Terminal / attempted | Evaluation success | Finite test R² | Scientific gate pass |
|---|---:|---:|---:|---:|
| A PySR-only (context) | 75/75 | 75 (100%) | 75 | 71 |
| B HDS without LLM | 75/75 | 61 (81.3%) | 65 | 65 |
| C HDS with LLM | 75/75 | 63 (84.0%) | 63 | 63 |

B/C paired success statuses: both 58, only B 3, only C 5, neither 9. C−B evaluation success difference is +2.67 percentage points; equation-cluster bootstrap 95% interval [−8.00, +16.00] points (all 15 equation clusters). B: ten no-credible-candidate failures, four failed evaluation despite successful fitting and finite test R² (Gravitational Force, missing training RMSE); C: twelve no-credible-candidate failures. No failure scores imputed and gate not recomputed. The 3 equations with no primary pairs are Arrhenius, Gravitational Force and Impermanent Loss. Ideal Gas Law contributes three seed pairs; the other 11 included equations contribute five each. Thus 17/75 attempted pairs are excluded, so results are conditional on joint evaluation success.

## Independent deterministic replay

Executed only hash-pinned source definitions for the historical dataset generator, predictor and numerical metrics in isolation; no PySR, torch, model fitting or provider imports. All 75 regenerated random-80/20 dataset fingerprints matched **exactly**, including encoded ordered train/test and extrapolation arrays. All 128 saved B/C candidate formulas reproduced test R², RMSE and MAE (relative tolerance 1e-8, absolute 1e-12); 22 B/C attempts had no saved candidate. The two corrected C formulas (Arrhenius/Price Impact at seed 777) were evaluated without the redundant outer signed-log inversion. This verifies the corrected held-out metrics, not a rerun of the discovery search or gate. Current numerical runtime differs from the historical runtime (numpy 2.3.5 versus 2.5.5; scipy 1.17.0 versus 1.18.1; scikit-learn 1.8.0 versus 1.9.1; sympy 1.14.0 matches), but all selected data and test metrics reproduced.

| Replayed metric | Matches | Mismatches | Unavailable recorded |
|---|---:|---:|---:|
| Test R² | 128 | 0 | 0 |
| Test RMSE | 128 | 0 | 0 |
| Test MAE | 128 | 0 | 0 |
| Training R² | 125 | 3 | 0 |
| Training RMSE | 122 | 2 | 4 |

Training-score exceptions: B Gravitational Force seed 99 and 2024 (training R² differs; missing RMSE); B Gravitational Force seeds 123 and 777 (missing RMSE); B Price Impact seed 777 (training R² difference); C Arrhenius and Price Impact seed 777 (training RMSE differs after correction). The archive ledger did not correct the engine's training metrics. The internal training R² may reflect a different fit objective rather than final formula replay. These observations are not used to retroactively redefine success. Only Price Impact seed 777 affects an otherwise eligible primary pair. Strict replay of training and test R²/RMSE plus test MAE excludes it; the other 57 pairs pass every checked metric. PySR-only formula replay is outside this primary B/C validation. See [record-level replay](analysis/core15_formula_replay.json).

## Labelled post-hoc sensitivities (not primary replacements)

| Inclusion / sensitivity | Seed pairs | Equation clusters | Mean paired ΔR² | 95% interval |
|---|---:|---:|---:|---|
| Frozen success + finite (primary) | 58 | 12 | −0.00833562 | [−0.02504551, +0.00005061] |
| Strict train + test score replay | 57 | 12 | −0.00833898 | [−0.02504966, +0.00004872] |
| Both finite test R², regardless of success | 61 | 13 | −0.00767611 | [−0.02310651, +0.00007545] |
| Omit Allometric Scaling (influence check only) | 53 | 11 | +0.00001063 | [−0.00003838, +0.00007062] |

The main negative contribution is Allometric Scaling (equation mean −0.10014431), dominated by seed 2024: B test R² 0.99638528 and C 0.49579678, difference −0.50058850. This reflects the saved C expression `0.073*M**0.75` instead of a coefficient near 0.1; the poorer score reproduces. It is not excluded from the primary, and the influence analysis is not proof of equivalence. The remaining 11 represented equations show a near-zero mean difference. The finite-only sensitivity adds three Gravitational Force pairs with B's failed evaluation but finite test R², not three reclassified successes.

## Decision and manuscript handoff

**Scientific conclusion:** the archived configurations do not establish a reliable incremental improvement in held-out in-domain R² due to LLM integration. The sample is narrow and retrospective, with failure-dependent missingness and unequal realized search opportunities. A transparent negative/inconclusive result is appropriate. Do not claim a preregistered confirmatory test, generalization, symbolic recovery or isolated causal superiority. The study can be drafted now using the verified held-out metrics and strict sensitivity; before submission, document training-score exceptions and confirm venue/authorship/reproducibility checks.

### Outputs and reproduction

- [Primary analyzer output](analysis/core15_primary_analysis.json) and [summary](analysis/core15_primary_analysis.md).
- [Full Task 3 statistics and sensitivities](analysis/core15_task3_statistics.json).
- [Paired cells](analysis/core15_paired_cells.csv) and [equation-level results](analysis/core15_equation_results.csv).
- [Record-level formula replay](analysis/core15_formula_replay.json).
- [Archive input audit](analysis/core15_archive_input_audit.json) (per-worker manifests, correction ledger provenance).
- New replay and sensitivity scripts in `scripts/ci/`. Nine existing adapter/analyzer unit tests passed before analysis.

To reproduce, preserve the original ZIP, use the committed correction ledger, and copy exact source files to a temporary directory from the pinned commit (using `git show COMMIT:path`):

| File | Original repository path |
|---|---|
| exp1_ablation.py | hypatiax/experiments/benchmarks/exp1_ablation.py |
| hybrid_system_v50_2.py | hypatiax/tools/symbolic/hybrid_system_v50_2.py |
| constants.py | hypatiax/core/constants.py |
| extreme_scale_preprocessing.py | hypatiax/tools/symbolic/extreme_scale_preprocessing.py |
| r2_canonical.py | hypatiax/core/r2_canonical.py |

From repository root (using numerical dependencies above):
```bash
python scripts/ci/paper1_replay_core15_archive.py \
  --artifact-zip /path/to/original.zip --source-dir /path/to/pinned-sources \
  --output paper1/analysis/core15_formula_replay.json
python scripts/ci/paper1_analyze_core15.py \
  --artifact-zip /path/to/original.zip --output-dir paper1/analysis
python scripts/ci/paper1_core15_task3_summary.py \
  --artifact-zip /path/to/original.zip --source-dir /path/to/pinned-sources \
  --output-dir paper1/analysis
```

No new experiment is needed for Task 4. The historical archive still expires on 2027-03-14; retain the original separately.
