# HybridDiscovery v50.2: evidence-based EDF assessment

**Date:** 22 December 2026  
**Scope:** Seed-42, 200-sample, 80/20 Feynman Exp2 diagnostic; three predeclared extrapolation cases.  
**Purpose:** Translate the existing artifact evidence into an Extrapolation Defect Framework (EDF) assessment without inventing causal diagnoses or uncalibrated probabilities.

## Executive finding

The three-case gap-verification artifact from run [#50928977239](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50928977239) contains valid frozen-predictor measurements for all three cases and verifies the intended expanding-window search folds. A later read-only artifact-audit implementation (PR [#772](https://github.com/sednabcn/LLM-HypatiaX-REPRO/pull/772)) checks target fingerprints, split boundaries, fold manifests, finite aligned predictions, and independently recomputed far-region R². The Stefan target-provenance follow-up (PR [#773](https://github.com/sednabcn/LLM-HypatiaX-REPRO/pull/773), merged as `c7564cb76203e76b05bb4c77a728df1268f5b0e5`) retains exact hashes while allowing the observed machine-precision target difference under a locked `rtol=1e-14, atol=0` equivalence rule.

The observed outcomes are mixed: capacitor remains a severe far-region failure; Stefan–Boltzmann and Coulomb have strong far-region scores in this one split. These are descriptive results, not evidence that expanding-window validation caused an improvement. The historical baseline and new run use different source revisions, and intervening changes include search-route, parser, subprocess, telemetry, and validation behavior.

**No calibrated probability of success can be assigned from the current evidence.** Three selected cases at one seed do not constitute a calibration population. The defensible EDF output is therefore a measured outcome profile plus explicit unknowns and hypotheses.

## Evidence and protocol

The registered comparison protocol is seed 42, 200 samples, 160 training rows, 40 far rows, 80/20 split, and extrapolation multiplier 2.0. The historical baseline is run [#50634657642](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50634657642), source `698fb7c143262af5dc482c1740f10b3912f9ee40`. The new diagnostic is run #50928977239, source `2dd5fd39c95fb5613facbf545f020bd025973e93`.

The first attempt, run #50920238527, failed before candidate search because the shared evaluator incorrectly required expanding-window folds to partition all training rows. It produced no scientific score. PR #767 corrected the strategy-specific semantics; the later #50928977239 artifact records all three expanding-window folds (64/32, 96/32, 128/32), fit scope `fold_fitting_rows_only`, successful method outcomes, and frozen-predictor replay. PR #772 added a read-only archive auditor; PR #773 resolved the Stefan target fingerprint discrepancy as numerical equivalence while preserving both exact hashes.

The comparison table below uses the historical baseline and the new run's independently reported/recomputed metrics as recorded in the artifact investigation. Deltas are new minus historical.

## Per-case measurements

| Case | Historical train replay R² | Historical far R² | New train replay R² | New far R² | New train–far gap | Far R² delta |
|---|---:|---:|---:|---:|---:|---:|
| Capacitor energy, joint | 0.997860 | 0.324447 | 0.997859 | 0.323018 | 0.674841 | −0.001429 |
| Stefan–Boltzmann, T | 0.997384 | 0.904391 | 0.995251 | 0.981406 | 0.013845 | +0.077015 |
| Coulomb, q1 | 0.993820 | 0.983737 | 0.996983 | 0.998880 | −0.001897 | +0.015143 |

The new-run gaps are calculated as frozen training replay R² minus far R². A negative gap means far R² slightly exceeds training replay R²; it is not an error.

### Comparability and interpretation

- **Capacitor:** target fingerprint and split contract match; far performance remains poor. The far R² change is negligible and slightly negative.
- **Stefan–Boltzmann:** exact target SHA-256 differs, but the ordered 40-value arrays differ at only one element, by at most (5.960464477539063\times10^{-8}) (about two float64 ULPs at that magnitude). The arrays meet the strict locked numerical-equivalence tolerance. Far R² recomputes to 0.9814062380084028 against either target vector. This makes the metric comparison numerically comparable; it does not prove why the floating-point variation occurred. The recorded platform differs, which is a plausible but unproven explanation.
- **Coulomb:** target fingerprint and split contract match; far performance is strong in this split.

All three new-run far prediction sets contained 40 aligned finite rows, and the selected expanding-window fold contract was verified. These checks support the validity of the recorded measurements; they do not establish equation recovery, physical correctness, or performance across seeds.

## EDF profile: measured facts versus diagnosis

EDF is represented as ((S,P,R,I,D)):

- **S — Structural:** whether the selected functional family/operators/interactions are appropriate.
- **P — Parameter:** uncertainty or instability in coefficients, exponents, scales, and constants.
- **R — Regime transition:** thresholds, saturation, singularities, or piecewise/phase changes.
- **I — Identifiability:** whether materially different candidates fit training similarly but diverge outside support.
- **D — Domain distance:** separation between training support and extrapolation support, including joint-feature support.

Each component should be tagged measured, estimated, hypothesised, or unknown. A far R² value alone cannot identify S, P, R, or I.

| Case | Directly measured | EDF interpretation currently justified | Qualitative status |
|---|---|---|---|
| Capacitor joint | Train replay R² 0.997859; far R² 0.323018; gap 0.674841; fixed train/far boundaries and valid frozen replay. | **D:** extrapolation is beyond the observed training boundary by the declared protocol; the joint-feature support geometry has not yet been quantified. **S/P/R/I:** unknown. A domain-distance contribution is plausible, not established as the cause. | **U — undetermined**, with severe observed extrapolation degradation. Do not label structural failure without candidate/physics analysis. |
| Stefan–Boltzmann T | Train replay R² 0.995251; far R² 0.981406; gap 0.013845; target vectors numerically equivalent under the locked tolerance. | **S/P/R/I:** unknown; strong performance in this sampled far region does not prove unique identification or stable parameters. **D:** boundary extension is known, but a normalized distance profile is not yet reported. **R:** no transition diagnostic established. | **A-like observed stability** for this one protocol, not a validated structural-identification label. |
| Coulomb q1 | Train replay R² 0.996983; far R² 0.998880; gap −0.001897; matching target fingerprint and split. | **S/P/R/I:** unknown. **D:** boundary extension is known; a normalized support-distance profile is not yet reported. **R:** no transition diagnostic established. | **A-like observed stability** for this one protocol, not proof of unlimited-range reliability. |

The A–E/U labels are qualitative descriptors, not a single ordinal score. For this report, “A-like” deliberately describes the observed score pattern only; the structural and identifiability requirements for a full A classification have not been demonstrated.

### Important unmeasured diagnostics

The current artifacts do not provide a complete empirical diagnosis of:
1. Candidate-family adequacy against independent physical constraints and asymptotic limits (S).
2. Parameter uncertainty/stability under resampling, perturbation, or alternative training subsets (P).
3. Regime-boundary detection and targeted tests around possible transitions (R).
4. Diversity of training-equivalent candidates and their far-domain prediction disagreement (I).
5. Normalized marginal and joint support distances for each far point (D).

The candidate disagreement statistic
[
ED_{\mathrm{div}}=\frac{1}{|\Omega_{\mathrm{far}}|}\int_{\Omega_{\mathrm{far}}}
\frac{\operatorname{Var}_j[f_j(x)]}{\sigma_f^2+\epsilon}\,dx
]
could support the I assessment if the candidate set, query grid, and normalization are fixed before inspecting far labels. High disagreement indicates ambiguity, not necessarily error; low disagreement does not rule out shared bias.

## Probabilistic assessment: not yet estimable

The desired predictive quantity should be declared prospectively, for example
[
P(R^2_{\mathrm{far}}\geq0.90\mid X_{\mathrm{pre}})
quad\text{or}\quad
P(G\leq0.10\mid X_{\mathrm{pre}}),
]
where (G=R^2_{\mathrm{train,replay}}-R^2_{\mathrm{far}}) and every feature in (X_{\mathrm{pre}}) is available before far-target evaluation.

The present evidence cannot support calibrated probabilities:
- only three selected cases are in this focused comparison;
- they are not a random or representative sample of the deployment population;
- there is only one seed;
- the cases span different physical domains and target directions;
- source revisions differ, creating method/version confounding;
- no held-out-equation calibration set or prospective evaluation set has been assembled.

Accordingly, this report assigns **no numeric success probability** to any case. In particular, do not convert the three observed outcomes into a 2/3 success rate or use the three points to fit a probability model.

A future calibration dataset should group all seeds and variants of an equation in the same partition, hold out equations (and preferably domains), fit preprocessing and calibration only within training folds, and report reliability curves, calibration slope/intercept, Brier score, log loss, and uncertainty. Track the probability of obtaining a valid frozen predictor separately from the conditional probability that its far score clears a threshold. Infrastructure failures are not low scientific scores, but they must remain visible in the denominator.

## Causal limits and confounders

The new run differs from the historical baseline in source revision. Intervening changes include parser support, subprocess reliability, route reachability, candidate acceptance telemetry, and the expanding-window validation path. Therefore:
- the Stefan and Coulomb score increases are descriptive before/after differences;
- the capacitor result shows no material improvement;
- none of the deltas isolates the causal effect of expanding-window validation;
- a successful workflow, fold contract, artifact audit, or frozen replay does not by itself prove physical equation recovery.

A causal test would require a same-source, paired comparison of expanding-window and a predeclared randomized/blocked-fold control, using identical generated data, split, seeds, candidate/search budget, and scoring code. This is a future experiment, not a reason to rerun the current cases broadly.

## Recommended next steps (no experiment dispatch implied)

1. Preserve the three existing artifacts and this comparison as the seed-42 diagnostic record; do not rerun these cases merely to reproduce already available measurements.
2. Extend the read-only analysis to compute normalized marginal and joint support distances, parameter stability, and candidate disagreement from existing saved candidates/predictions where those data are available.
3. Mark unavailable EDF dimensions explicitly rather than reconstructing them from final scores.
4. Assemble a comparable multi-equation, multi-seed historical dataset before fitting any probability model; use grouped held-out-equation/domain validation.
5. If causal attribution to fold strategy is required, design a paired same-source control and obtain explicit authorization before any worker dispatch.

## Overall conclusion

The v50.2 evidence establishes a serious capacitor extrapolation weakness and strong one-split far-region scores for Stefan–Boltzmann and Coulomb. It does **not** establish why the capacitor fails, prove structural identification for the two stronger cases, calibrate probabilities of success, or demonstrate that expanding-window validation caused the observed changes. The appropriate current output is a mixed measured-performance profile with S/P/R/I largely unknown, D only partially characterized, and probabilistic estimates withheld pending a defensible calibration population.
