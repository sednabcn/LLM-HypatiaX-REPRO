# Paper 1 — Experiment Design

**Working title:** Measuring the Incremental Contribution of Large Language Models to Hybrid Symbolic Regression: A Controlled Evaluation of HDS v50.2

**Status:** Design document for protocol development. This document does not authorize or initiate experiments. Confirmatory runs, paid API usage, and large-scale benchmark execution require separate explicit approval.

## 1. Research question and scope

Does enabling the LLM component in HDS v50.2 improve predictive and symbolic-discovery performance during training and in-distribution (ID) testing, relative to the same HDS v50.2 pipeline with the LLM disabled?

Paper 1 is restricted to learning and ID evaluation. Range extrapolation and transfer to unseen equation families are reserved for Paper 2 and must not be folded into Paper 1's primary claim.

## 2. Causal estimand and experimental arms

The primary causal contrast is:

- **B — HDS v50.2, LLM disabled:** the hybrid pipeline with the LLM contribution disabled.
- **C — HDS v50.2, LLM enabled:** the same pipeline with its LLM contribution enabled.

All other components must be held constant: PySR/SymbolicRegression version and settings, operator grammar, constraints, data, preprocessing, search budget, candidate ranking, validation, stopping rules, hardware/parallelism, and evaluation code. The intended treatment difference is the LLM contribution only.

Optional contextual comparators:
- **A — PySR-only:** contextual algorithmic baseline.
- **D — LLM-only:** contextual generative baseline.

A and D are descriptive/contextual comparisons. They do not replace the matched B-versus-C contrast and must not be used to claim an isolated LLM effect.

## 3. Hypotheses

- **H1 (primary; prediction):** Enabling the LLM reduces held-out ID normalized prediction error compared with the LLM-disabled hybrid.
- **H2 (secondary; symbolic recovery):** Enabling the LLM increases the probability of recovering the known generating relationship under prespecified equivalence criteria.
- **H3 (secondary; reliability):** Enabling the LLM improves the probability of a valid, finite, evaluable result without increasing failure or invalid-output rates.
- **H4 (secondary; efficiency):** Any quality improvement is assessed alongside wall-clock time, compute use, LLM latency, token use, and monetary cost.

These are hypotheses, not findings. No expected direction should be presented as an observed result.

## 4. Benchmark cohorts

### 4.1 Synthetic known-ground-truth cohort

Construct a benchmark spanning prespecified functional families, such as:
- linear and low-order polynomial relationships;
- multivariate interactions;
- rational functions;
- exponential and logarithmic relationships;
- trigonometric relationships;
- selected physically motivated laws.

The independent sampling unit is the generating equation or equation family—not an individual row, random seed, or repeated noisy dataset. Generate enough independently specified equations within each family to support family-level inference. Record exact generating expressions, parameter values, variable domains, noise models, and data-generation seeds in a sealed manifest.

### 4.2 Sourced scientific-data cohort

A secondary cohort may include scientific datasets with documented provenance, units, preprocessing, and licensing. These datasets can inform predictive performance and practical validity. Unless the generating law is independently known, they cannot substantiate exact equation-recovery claims.

## 5. Splitting and leakage prevention

- Split synthetic data by equation family/template, not merely by rows.
- Keep algebraically equivalent or reparameterized variants within the same partition.
- Use identical observations and data fingerprints for B and C.
- Fit all preprocessing transformations on training data only.
- Use nested validation for all model selection and tuning.
- Seal test labels until the protocol, code, and analysis plan are frozen.
- Do not use test labels to select prompts, operator sets, constraints, hyperparameters, candidate-ranking rules, or stopping criteria.
- Document all information supplied to each arm. Scientific descriptions, family labels, units, and hints must be balanced so one arm does not receive privileged target information.

## 6. Implementation and information-parity controls

Before any confirmatory run, verify and record:
- HDS route identity: `hybrid_discovery`; implementation/version identity: `v50_2`; intended variant: `llm_plus_pysr` when enabled.
- The exact code commit, dependency lock, Python/runtime environment, PySR/SymbolicRegression versions, and configuration hashes.
- The exact LLM provider/model/version, prompt templates, decoding parameters, tool access, retry policy, and any caching.
- Operator grammar, dimensional/domain constraints, complexity limits, search iterations, timeouts, and candidate budgets.
- Candidate filtering, ranking, validation, and tie-breaking rules.
- Hardware, concurrency, parallelization, and resource limits.

The LLM-disabled arm must not retain hidden LLM-derived candidates or cached outputs. The enabled arm must not receive target equations, test labels, or privileged family-specific hints unavailable to the control arm.

## 7. Outcomes

### 7.1 Primary endpoint

Held-out ID normalized root mean squared error (NRMSE), with normalization fixed in advance using the training-target standard deviation:

\[
\mathrm{NRMSE}=\frac{\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}}
{\mathrm{SD}(y_{\mathrm{train}})}.
\]

The primary estimand is the equal-equation-family-weighted paired difference:
\[
\Delta=\mathrm{NRMSE}_{C}-\mathrm{NRMSE}_{B}.
\]
Negative values favour the LLM-enabled arm. Pairing is at the same equation/data/seed block, with equation family as the independent clustering level. The aggregation rule and handling of multiple seeds must be fixed before confirmatory evaluation.

### 7.2 Secondary endpoints

- **Symbolic recovery:** report separately (i) exact symbolic equivalence, (ii) algebraic/reparameterized equivalence under a prespecified symbolic procedure, and (iii) numerical equivalence over a prespecified domain and tolerance. Parameter recovery is a separate endpoint.
- **Reliability:** run completion, valid expression, finite predictions, domain-valid evaluation, and scientific/dimensional validity.
- **Complexity:** expression complexity and redundancy, using fixed definitions.
- **Efficiency:** wall-clock time, CPU/GPU resources where available, LLM latency, tokens, retries, and cost.
- **Robustness:** variation across prespecified seeds and sensitivity analyses.

Failed, timed-out, invalid, or non-finite runs remain in the denominator. Report failure categories explicitly; do not silently drop them from the primary reliability accounting. Any composite treatment of failures in predictive error must be specified before unblinding.

## 8. Statistical analysis

- Treat independently generated equations/families as the inferential units. Rows and repeated seeds are not independent equation-level observations.
- Use paired B-versus-C comparisons on matched benchmark instances.
- Report the equal-family-weighted effect estimate, confidence interval, and family-cluster bootstrap interval (target at least 10,000 resamples, subject to computational feasibility).
- Use a mixed-effects sensitivity analysis with treatment as a fixed effect and equation/family structure represented appropriately.
- For binary endpoints, report paired risk differences and confidence intervals.
- Control multiplicity for secondary confirmatory hypotheses using a prespecified method (for example, Holm adjustment).
- Report effect sizes and uncertainty, not p-values alone. Distinguish statistical evidence from practical/scientific importance.
- Prespecify treatment of missing outcomes, failed runs, ties, and non-finite metrics.

## 9. Sample-size and power strategy

Do not select an arbitrary benchmark size. Use a staged process:

1. **Blinded feasibility pilot:** assess arm validity, reproducibility, data/seed pairing, failure rates, metric variability, within-family correlation, runtime, token use, and cost. The pilot is for feasibility and nuisance-parameter estimation, not winner selection or test-set tuning.
2. **Power simulation:** estimate sample size from pilot variance components, within-family correlation, failure rates, and a scientifically justified minimum practically important effect (MPIE). Target at least 90% power for the primary paired estimand, with the confidence-interval and multiplicity strategy reflected in the simulation.
3. **Protocol freeze:** document the benchmark manifest, exclusions, estimand, MPIE, power code, and analysis scripts before confirmatory test labels are exposed.
4. **Confirmatory evaluation:** proceed only after explicit authorization and independent review of pilot feasibility and protocol integrity.

The MPIE must be justified scientifically; it must not be chosen after observing which value makes the available sample size look adequate.

## 10. Logging, provenance, and exclusions

For every attempted run, preserve:
- experiment/instance/family/seed identifiers and data fingerprints;
- arm and immutable configuration hash;
- code commit and environment metadata;
- prompt/model/version and token/cost/latency metadata for LLM-enabled runs;
- candidate expressions, scores, validation traces, and selected expression;
- runtime/resource use, warnings, retries, exceptions, and failure reason;
- raw predictions and endpoint calculations, with train/validation/test partitions identified.

Define exclusions before confirmatory execution. Exclude only objective protocol violations or corrupted inputs under prespecified rules. Retain failed runs in the run ledger and report exclusions with counts and reasons. Maintain a blinded audit trail for any adjudication.

## 11. Decision and reporting rules

A claim of incremental LLM benefit requires a favourable B-versus-C primary estimate with uncertainty sufficiently narrow to assess the prespecified MPIE, alongside reliability and cost reporting. A statistically detectable but practically negligible change is not a meaningful scientific benefit. If the interval is compatible with both benefit and harm, report the result as inconclusive. If predictive error improves while symbolic recovery, validity, or cost worsens, report the trade-off rather than a single unqualified win.

Do not infer causal benefit from historical runs with unmatched configurations, unequal information, non-identical data, or different search budgets. Historical evidence may motivate the study but does not replace the controlled experiment.

## 12. Execution gate and current status

This document is a design specification only. It does not authorize:
- paid LLM API calls or other paid compute;
- new pilot or confirmatory runs;
- large benchmark campaigns;
- tuning against sealed test labels;
- merges into `master`.

The next permitted research step is a protocol and implementation audit followed by a separately approved, small feasibility pilot. A confirmatory run requires explicit authorization after the pilot, power simulation, and protocol freeze.

## 13. Planned paper structure

1. Introduction and research question
2. HDS v50.2 system and treatment definition
3. Benchmark construction and provenance
4. Experimental protocol and information parity
5. Outcomes and statistical analysis
6. Results (to be populated only from verified confirmatory outputs)
7. Ablations and sensitivity analyses
8. Limitations, threats to validity, and reproducibility
9. Discussion and conclusions

**Reporting constraint:** all numerical result fields remain unfilled until independently verified experimental outputs exist. No results are implied by this design document.
