# v50.2 EDF follow-up: candidate and fold evidence from existing artifacts

**Date:** 22 December 2026  
**Scope:** Read-only inspection of the existing seed-42 v50.2 gap-verification artifact and closure diagnostic. No experiment was run or dispatched.

## Artifacts inspected

| Artifact | Workflow run | ZIP SHA-256 | Contents used |
|---|---:|---|---|
| Gap verification | [#50928977239](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50928977239), artifact [17494536263](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50928977239/artifacts/17494536263) | `8a5a63ab39e5f576c2dfa911e1bf9920cb1cc11afdd0aca5c98a7eab6ffd5513` | Three protocol JSONs, saved candidate records, fold metrics, raw component vectors, frozen far predictions |
| Six-case closure diagnostic | [#50880640088](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50880640088), artifact [17474058098](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50880640088/artifacts/17474058098) | `45ae2f127ba44a0873474f827708c71a642c8679057bb227cddb2667931a201a` | Closure context only; it does not add candidate-level far predictions or input-coordinate arrays for these three gap cases |

The gap ZIP contains exactly one protocol record for each of the three cases. The saved method records mark all three selected methods successful, contain 40-row frozen-predictor far audits, and include a 160-value raw `hybrid_discovery_symbolic_fit` training vector for each case. The raw vectors are finite. These are prediction values, not the corresponding input coordinates.

## What the saved candidate records show

Each case records eight candidates: six LLM proposals and two PySR-search candidates. All eight are marked eligible in the saved candidate record. Eligibility is a recorded pipeline status; it is not evidence that the expression is physically correct. The selected candidate is a PySR-search candidate in all three cases.

| Case | Selected candidate | Selected candidate mean training-fold normalized RMSE | Fold values | Distinct fold-fitted expressions | Pareto candidates | Candidate mean-NRMSE range |
|---|---|---:|---|---:|---:|---:|
| Capacitor joint | `1836c25efec9b81e74d1` | 2.3755 | 3.5790, 3.3777, 0.1698 | 3 of 3 | 5 | 2.3755–4.0613 |
| Stefan T | `656a79ca954256653f24` | 2.1469 | 4.9987, 0.8699, 0.5722 | 3 of 3 | 1 | 2.1469–7.7833 |
| Coulomb q1 | `015f98a00851790cc45f` | 0.1175 | 0.0022, 0.2306, 0.1198 | 3 of 3 | 4 | 0.1175–2.6513 |

The fold values above are the recorded normalized RMSEs for the selected candidate's three expanding-window validation folds. The artifact records the same three-fold schedule (64/32, 96/32, 128/32). The fold-fitted expression-stability summaries report three unique expressions from three folds and a dominant-expression fraction of one third for each selected candidate. Thus, the selected candidate's fitted expression is not invariant across the three training prefixes under the recorded normalization.

The selected candidate's mean fold score is not a proxy for far-region accuracy. In particular, the capacitor's selected candidate has a mean normalized fold RMSE of 2.3755 while its frozen far R² is 0.3230. The fold statistic and far R² use different scoring contexts; this is a warning against reading the former as an extrapolation guarantee, not evidence of a specific cause.

### Selected expression inspection

The saved selected expressions are not simple textbook forms:

- **Capacitor joint:** nested exponential, square-root, trigonometric/inverse-trigonometric, clipping and power structure; the serialized expression includes `asin`, `sin`, `Max/Min`, and a non-integer exponent.
- **Stefan T:** nested fractional powers and a shifted square-root argument; the serialized expression includes a fitted offset inside the radical and a non-integer outer power.
- **Coulomb q1:** a multivariable expression involving logarithms, inverse-trigonometric and trigonometric terms, plus fitted offsets and coefficients.

These are literal descriptions of the saved expression strings, not dimensional-analysis results. The protocol problem contracts report zero constraints for all three cases. No independent physical-law, dimensional, sign, monotonicity, asymptotic, or conservation-law audit is present in these artifacts. It would therefore be premature to label any expression physically invalid solely from its appearance—or to call it recovered physics because its far R² is high.

## Updated EDF assessment

### Capacitor energy, joint features

**Measured:** train replay R² 0.997859; far R² 0.323018; gap 0.674841. Eight saved candidates, five Pareto IDs, selected PySR candidate; selected fold-normalized RMSEs 3.5790/3.3777/0.1698; three distinct fold-fitted expressions. The raw symbolic training vector is present and finite (160 values).

**Interpretation:** the poor far score is robustly observed in this artifact. Fold-to-fold expression variation and the very uneven fold errors make parameter/structural instability a reasonable investigation hypothesis (P/I), but do not distinguish them. The candidate list's mean normalized fold scores span 2.3755–4.0613, yet there are no candidate-specific far predictions to determine whether training-equivalent candidates diverge outside support. Joint-domain distance (D) remains unmeasured because the input coordinates are absent. Regime-transition evidence (R) is absent.

**EDF status:** U (undetermined), with severe measured extrapolation degradation. Do not yet classify this as S, P, or I.

### Stefan–Boltzmann temperature

**Measured:** train replay R² 0.995251; far R² 0.981406; gap 0.013845. Eight saved candidates, one Pareto ID, selected PySR candidate; selected fold-normalized RMSEs 4.9987/0.8699/0.5722; three distinct fold-fitted expressions. The raw symbolic training vector is present and finite (160 values).

**Interpretation:** far-region performance is strong for this sampled split. The three selected-candidate fold expressions differ, and the first fold's normalized error is materially higher than later folds. This is a parameter/identifiability warning signal, not a demonstrated failure: the final frozen predictor scores well on the declared far set. No input coordinates or candidate-specific far predictions are archived, so D and candidate disagreement remain unmeasured. Physical form is not established.

**EDF status:** A-like observed performance only; parameter/identifiability questions remain open.

### Coulomb charge q1

**Measured:** train replay R² 0.996983; far R² 0.998880; gap −0.001897. Eight saved candidates, four Pareto IDs, selected PySR candidate; selected fold-normalized RMSEs 0.0022/0.2306/0.1198; three distinct fold-fitted expressions. The raw symbolic training vector is present and finite (160 values).

**Interpretation:** far-region performance is strong for this sampled split. The fold score is much smaller than the other two cases, although it varies across prefixes. The selected expression is multivariable and structurally elaborate; no independent physics or dimensional audit is recorded. No candidate-specific far predictions or input coordinates are available, so candidate disagreement and normalized domain distance cannot be computed.

**EDF status:** A-like observed performance only; not proof of unique identification or unlimited-range validity.

## Diagnostics the artifacts do not support

The inspection confirms two important data gaps:

1. **No input-coordinate arrays** for the 160 training and 40 far rows are saved in the relevant protocol records. The raw component prediction vector cannot reconstruct its input rows. Consequently, normalized marginal distances, joint-support distances, nearest-neighbour distances, and coverage/hull diagnostics cannot be recomputed from these ZIPs.
2. **No per-candidate far prediction vectors** are saved. Only the selected frozen predictor has the far prediction audit. Consequently, candidate disagreement such as
   `Var_j[f_j(x)]` over the far region is not estimable from these artifacts. The eight candidate expressions and training-fold scores are insufficient to reconstruct it safely: doing so would require executing/evaluating candidate expressions against the exact far input rows, which are not present.

The saved `expression_stability` field does provide a narrow training-only signal: each selected candidate has three unique fold-fitted expressions from three folds. This supports further investigation of P/I, but it is not a calibrated identifiability score and must not be conflated with far-domain disagreement.

## Recommended next data-contract improvement

For future diagnostics—not as a request to rerun these three cases—consider a versioned, artifact-only evidence payload that records:

- ordered train/far input matrices with exact variable names, dtype, shape, split identity, and SHA-256;
- the selected predictor's train/far predictions (already partly present) and each retained/Pareto candidate's far predictions, with candidate IDs and expression hashes;
- fold-specific fitted expressions, parameter values where separately represented, fold metrics, and the exact normalization definition for every normalized score;
- explicit physical-constraint evaluation outcomes, kept separate from statistical fit;
- support-distance outputs computed from training inputs only, with the metric and scaling rule recorded.

Any such collection must remain passive with respect to experiment execution: it should consume already-produced records and never invoke a worker. Candidate disagreement and support distance should be computed only when the required source arrays exist, and otherwise reported as unavailable.

## Reproducibility and tests

The companion tool `scripts/ci/audit_exp2_v502_edf_candidate_evidence.py` reads the existing ZIP without extracting files, evaluating expressions, or importing experiment runners. It reports candidate source counts, selected candidate and fold stability summaries, raw-vector availability, and explicit availability flags for missing input/candidate-far data. Its synthetic ZIP regression test is `tests/test_audit_exp2_v502_edf_candidate_evidence.py`.

This is a read-only artifact audit and evidence report. It does not change the earlier conclusion: the capacitor failure is measured, but its EDF cause remains undetermined; Stefan and Coulomb have strong single-split far scores, but structural recovery and identifiability are not demonstrated. No probability calibration is attempted.
