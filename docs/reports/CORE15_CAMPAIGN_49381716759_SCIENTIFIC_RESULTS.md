# Core-15 campaign 49381716759 — scientific results

**Analysis status:** independent artifact re-analysis completed; exploratory, not preregistered confirmatory inference.  
**Master workflow:** [49381716759](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759)  
**Aggregate artifact:** ID 16802993989 (8,331,444 bytes)  
**Artifact SHA-256:** 25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b  
**Companion child manifest:** artifact ID 16805035958  
**Analysis code:** scripts/analyze_core15_campaign_artifact.py

## 1. Design and provenance

The campaign contains three arms, four split protocols, five seeds, and 15 equations:

- Arms: pysr_only, hypatia_nollm, hypatia.
- Splits: random 80/20, random 40/60, PCA 80/20, PCA 40/60.
- Seeds: 42, 99, 123, 777, 2024.
- 60 worker result files × 15 equations = 900 equation records.
- Each equation dataset uses 200 generated samples, 5% noise, and 100 samples per OOD regime.

The worker manifests consistently identify model claude-sonnet-4-6, requested temperature 0.25, prompt-template SHA-256 5e80eb8e91c93244f10e5c4989e87f7dac1cfd051daf719ad54b9931627ff3fe, and benchmark-source SHA-256 bd8a3136648a05c7f85cd7c8464b05fac88b6df48d35dd0157701f4306e2f8f3. The provider did not expose an immutable backend build ID. The LLM-enabled arm recorded 300 live provider requests and 898 parsed/returned candidates; the no-LLM and PySR-only arms recorded zero LLM calls.

### Dataset identity check

I independently read every exp1_ablation_results.json file in the aggregate ZIP and compared the dataset_fingerprint.sha256 for each split × seed × equation across all three arms.

| Integrity check | Result |
|---|---:|
| Worker result files present | 60/60 |
| Equation records present | 900/900 |
| Split × seed × equation groups compared | 300 |
| Groups with identical fingerprint in all three arms | 300/300 |
| Cross-arm fingerprint mismatches | 0 |
| Worker records marked terminal/completed | 900/900 |

This campaign passes the data-identity prerequisite for paired analysis. It is distinct from historical campaign audit 49038178334, which reported 45 mismatches. The old audit must not be used to describe the fingerprints in this artifact.

The exact child-run mapping in the companion manifest is:
- random 80/20: PySR-only 49177796295; no-LLM 49177799172; LLM 49177801372.
- random 40/60: PySR-only 49190543608; no-LLM 49195276632; LLM 49203317831.
- PCA 80/20: PySR-only 49210523461; no-LLM 49214495235; LLM 49217083171.
- PCA 40/60: PySR-only 49304176794; no-LLM 49304181673; LLM 49304188673.

The artifact's core15_matrix_validation.json reports 12/12 children, 60/60 workers, and 900/900 evaluation cells validated, while its statistics_executed field is false. All descriptive and inferential statistics in this report were therefore computed independently from the 60 raw result JSON files, rather than copied from the workflow validation report.

## 2. Split × arm results

Each cell has 75 equation–seed records. Evaluation success is the method output's success flag. Gate pass is the independent scientific_status == pass flag. All worker records are terminal, but terminal is not equivalent to successful evaluation.

| Split | Arm | Eval success / 75 | Gate pass / 75 | Median test R² (finite) | Median far R² (finite) | Far R² finite / 75 | Median runtime (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Random 80/20 | PySR-only | 75 | 71 | 0.99704 | 0.99989 | 71 | 901.40 |
| Random 80/20 | Hypatia no-LLM | 61 | 65 | 0.99717 | 0.99959 | 65 | 403.95 |
| Random 80/20 | Hypatia + LLM | 63 | 63 | 0.99704 | 0.99986 | 63 | 373.91 |
| Random 40/60 | PySR-only | 75 | 72 | 0.99734 | 0.99942 | 70 | 901.56 |
| Random 40/60 | Hypatia no-LLM | 58 | 61 | 0.99746 | 0.99836 | 60 | 320.24 |
| Random 40/60 | Hypatia + LLM | 66 | 68 | 0.99743 | 0.99995 | 65 | 233.86 |
| PCA 80/20 | PySR-only | 75 | 72 | 0.97328 | 0.99968 | 67 | 901.48 |
| PCA 80/20 | Hypatia no-LLM | 59 | 61 | 0.97342 | 0.99902 | 60 | 409.09 |
| PCA 80/20 | Hypatia + LLM | 64 | 67 | 0.97185 | 0.99976 | 64 | 277.76 |
| PCA 40/60 | PySR-only | 75 | 68 | 0.98599 | 0.99305 | 68 | 901.74 |
| PCA 40/60 | Hypatia no-LLM | 51 | 53 | 0.99478 | 0.99761 | 52 | 686.06 |
| PCA 40/60 | Hypatia + LLM | 55 | 56 | 0.99620 | 0.99955 | 54 | 735.30 |

Overall totals (fixed denominator 300 per arm):

| Measure | PySR-only | Hypatia no-LLM | Hypatia + LLM |
|---|---:|---:|---:|
| Evaluation success | 300/300 | 229/300 | 248/300 |
| Scientific gate pass | 283/300 | 240/300 | 254/300 |
| Finite far-OOD R² | 276/300 | 237/300 | 246/300 |
| Median test R² | 0.99670 | 0.99704 | 0.99698 |
| Median far-OOD R² (finite cases) | 0.99939 | 0.99896 | 0.99985 |
| Median runtime (s) | 901.57 | 397.62 | 348.10 |

The far-OOD R² medians are conditional on finite results and are close to the ceiling of one. They should not be interpreted alone; the finite denominators and failure statuses are essential.

**Correction (2026-12-27).** Eight LLM-arm records were log-inverted twice. The tables in sections 2 and 3 are as originally recorded. Corrected values: LLM-arm evaluation success 250/300 (PCA 80/20 65/75, PCA 40/60 56/75); LLM-arm far status 246 OK, 7 catastrophic, 1 non-finite, 0 out of range, 46 unavailable; completion difference +7.00 points, 95% interval [−4.33, +22.33]. The paired far-R² table is unchanged. See `docs/exp1/CORE15_DOUBLE_LOG_INVERSE_2026-12-27.md`.

## 3. Far-OOD status accounting

Fixed denominator is 300 per arm.

| Arm | OK | Catastrophic | Non-finite prediction | Out of range | Unavailable |
|---|---:|---:|---:|---:|---:|
| PySR-only | 276 | 18 | 6 | 0 | 0 |
| Hypatia no-LLM | 237 | 2 | 0 | 1 | 60 |
| Hypatia + LLM | 246 | 6 | 0 | 2 | 46 |

Unavailable values are not counted as successful OOD predictions. The hybrid arms have fewer catastrophic statuses but substantially more unavailable statuses than PySR-only. The current data do not justify collapsing these categories into a single failure or success number.

## 4. Paired LLM-toggle analysis

The primary scientific question is whether enabling LLM proposals improves far-OOD predictive performance relative to the same Hypatia pipeline with LLM proposals disabled.

For each split:
1. Pair the LLM and no-LLM values on the same equation and seed.
2. Retain pairs for which both far-OOD R² values are finite.
3. Compute the within-equation median of the paired seed differences (LLM minus no-LLM).
4. Summarize those equation-level differences by their median.
5. Bootstrap equation clusters (100,000 resamples; fixed seed 49381716759) for percentile 95% intervals.
6. Use exploratory two-sided Wilcoxon signed-rank tests and Holm-adjust the 12 tests covering all three pairwise arm contrasts in four splits.

| Split | Paired seed cells | Equation clusters | Median equation-level Δ far R² | Cluster-bootstrap 95% interval | Raw Wilcoxon p | Holm p (12 tests) |
|---|---:|---:|---:|---:|---:|---:|
| Random 80/20 | 61 | 13 | 0.00000055 | [−0.00000000, 0.00005382] | 0.0537 | 0.5371 |
| Random 40/60 | 57 | 13 | 0.00000000 | [0.00000000, 0.00015995] | 0.0742 | 0.6680 |
| PCA 80/20 | 58 | 13 | 0.00003241 | [0.00000000, 0.00015495] | 0.0195 | 0.2148 |
| PCA 40/60 | 47 | 13 | 0.00002245 | [0.00000000, 0.00022637] | 0.0117 | 0.1406 |

All four cluster-bootstrap intervals include zero. Two raw split-specific p-values are below 0.05, but none remains significant after Holm correction across the 12 comparisons. The estimated median paired effects are extremely small in absolute R² units. This is not evidence of a statistically robust incremental far-extrapolation benefit from LLM proposals.

The LLM arm has 248/300 evaluation successes versus 229/300 without LLM proposals, a descriptive difference of +6.33 percentage points. Aggregating success-rate differences within each of the 15 equation clusters gives a median cluster difference of 0 and a mean difference of +6.33 percentage points; the equation-cluster bootstrap 95% interval for the mean is [−5.0, +21.7] percentage points. This does not establish a completion advantage.

Post-hoc sensitivity: 11 no-LLM records (all Gravitational Force) were marked failed only because the training RMSE was missing. Counting them gives 248 versus 240, a mean difference of +2.67 points with a 95% interval of [−5.3, +11.3]. The exact sign-flip p-value over 15 equation clusters is 0.53 as recorded and 0.63 in the sensitivity analysis. See `docs/exp1/CORE15_MISSING_TRAIN_RMSE_2026-12-27.md`.

The analysis can be reproduced with:
python scripts/analyze_core15_campaign_artifact.py --artifact-zip core15-arm-split-matrix-run-49381716759.zip --output-dir analysis/core15_49381716759

The full 12-contrast paired statistics are in CORE15_CAMPAIGN_49381716759_PAIRED_FAR_R2.csv; split-stratified metrics are in CORE15_CAMPAIGN_49381716759_SPLIT_SUMMARY.csv; and status counts are in CORE15_CAMPAIGN_49381716759_FAR_STATUS.csv.

## 5. Runtime interpretation

Median recorded runtime is 901.57 s for PySR-only, 397.62 s for no-LLM Hypatia, and 348.10 s for LLM-enabled Hypatia. These are descriptive only. The arms have different execution paths, timeouts, retry policies, and budgets; this is not a controlled runtime comparison and must not be presented as a speedup claim.

## 6. Defensible publication claims

Supported:
- The campaign has complete 60-worker/900-record artifact coverage.
- All 300 equation–seed datasets match across all three arms by fingerprint, allowing paired analysis.
- The independent scientific gate and predictive evaluation success are distinct outcomes and have different denominators.
- The LLM arm made 300 live provider requests and generated candidate outputs; the no-LLM arm made zero provider calls.
- On these data, the paired far-R² analysis does not establish an incremental LLM predictive benefit after uncertainty and multiplicity are considered.
- The far-OOD status distribution shows a trade-off between catastrophic and unavailable outcomes across arms.

Not supported:
- General superiority of HypatiaX over PySR-only.
- A statistically established LLM contribution to far-extrapolation accuracy.
- A controlled runtime/speed advantage.
- A claim that high finite-case far-R² medians imply universal reliability or scientific correctness.

## 7. Limitations and next confirmatory study

- Only 15 equation families are represented; five seeds are repeated stochastic runs, not 75 independent scientific families.
- Far-R² is ceiling-compressed for many finite cases.
- Conditional metric summaries exclude unavailable or failed values; fixed denominators and failure statuses must accompany them.
- The bootstrap and Wilcoxon analyses are exploratory and were not preregistered.
- Provider backend build identity is unavailable, despite pinning the requested model alias and prompt hash.
- Runtime budgets and execution paths differ by arm.
- A confirmatory study should add independent equation families, preregister one primary LLM-toggle estimand and split, preserve identical data fingerprints, harmonize compute budgets, and freeze the analysis code before execution.

## 8. Archival status

This artifact was downloaded from GitHub Actions and verified by SHA-256. The master run predates the later permanent repository-branch archival implementation. Therefore the raw campaign is currently available as an Actions artifact (listed to expire 2027-03-14), but this report does not claim that the raw results have already been committed to a permanent repository branch. The report and derived CSVs are stored in the paper working branch; the raw worker files still require the separate archival run.


## 9. Why the hybrid has not demonstrated a significant gain

The present results do not show that the hybrid concept is invalid. They show that this implementation and benchmark have not established incremental predictive value from the LLM component.

Plausible, testable explanations are:

1. **Ceiling compression.** Finite far-OOD R² medians are already between 0.99896 and 0.99985. This leaves little room for an accuracy metric to reveal improvements and makes small absolute differences hard to interpret.
2. **Candidate novelty may be low.** LLM proposals may overlap with the symbolic search space already explored by PySR. Candidate count (898 parsed/returned candidates from 300 requests) is not evidence that the proposals add useful information.
3. **Candidate selection may be the bottleneck.** More expressions help only if the pipeline can rank them using evidence that predicts out-of-domain validity, rather than in-domain fit alone.
4. **The integration may be weakly coupled.** If LLM outputs do not materially constrain search, propose useful transformations, or resolve identifiable search failures, the LLM is an expensive side channel rather than a causal component of the method.
5. **Reliability and accuracy are being traded.** PySR-only has more catastrophic/non-finite far-OOD outcomes, whereas both Hypatia arms have many unavailable predictions. Conditional R² among finite cases can conceal this difference.
6. **The scientific sample is small at the equation-family level.** There are 15 equation clusters. Repeated seeds do not create independent scientific problems, so uncertainty about generalization across equation families remains substantial.
7. **The arms are not a clean compute-controlled comparison.** Different execution paths, budgets, retries, and timeouts mean runtime is descriptive and may also affect candidate opportunities.

The LLM-toggle estimates are very small in absolute R² terms; all four cluster-bootstrap intervals include zero and no split contrast survives Holm correction. The LLM arm's 248/300 evaluation successes versus 229/300 without LLM is a descriptive +6.33 percentage-point difference, but its equation-cluster bootstrap interval for the mean difference is −5.0 to +21.7 percentage points. It is therefore not a confirmed completion advantage either.

## 10. Recommended hybrid redesign

The next iteration should focus on making the LLM's contribution explicit, measurable, and falsifiable. Recommended changes, in priority order:

### A. Make LLM proposals genuinely useful to symbolic search

- Ask the LLM for structured candidate expressions, transformations, and domain assumptions, not free-form explanations.
- Require each proposal to include a dimensional/variable-consistency check, a rationale, and an explicit uncertainty or confidence field.
- Canonicalize expressions and deduplicate them against PySR candidates before spending evaluation budget.
- Measure proposal novelty, acceptance rate, downstream improvement, and compute cost separately.
- Use LLM proposals to seed or constrain PySR search only when the proposal passes syntax, dimensional, and data-leakage checks.

### B. Replace in-domain-only ranking with robust candidate selection

- Keep a strict separation between training, validation, and untouched far-OOD test regimes.
- Rank candidates using a preregistered validation objective that combines fit, complexity, stability across resamples, and physically/scientifically meaningful constraints.
- Penalize candidates whose extrapolation changes sharply under small perturbations or whose parameters are poorly identified.
- Report Pareto fronts for accuracy, complexity, stability, and availability rather than selecting a single opaque score.
- Never use the far-OOD test outcomes to choose prompts, candidates, thresholds, or model settings.

### C. Turn the LLM into an adaptive search controller

- Invoke the LLM only after diagnosing a specific search failure (for example, no admissible candidate, unstable coefficients, or disagreement across resamples).
- Pass the LLM a compact failure diagnosis and candidate set, not hidden test data.
- Ask it to propose targeted transformations or search-space changes.
- Use a fixed call budget and log every request, response, parse failure, token/cost measure, and accepted proposal.
- Compare adaptive invocation against always-on LLM and no-LLM under equal total compute budgets.

### D. Improve reliability accounting

- Define outcome categories before the next run: successful prediction, scientific-gate rejection, catastrophic extrapolation, non-finite output, and unavailable output.
- Make unavailable a first-class outcome, never silently drop it from the denominator.
- Add a fallback policy (for example, return the best validated non-LLM candidate) and measure whether it improves coverage without increasing catastrophic predictions.
- Track calibration/uncertainty and abstention quality, not only point R².

### E. Design a confirmatory experiment

- Expand from 15 to a substantially larger, independently curated set of equation families, including difficult extrapolation cases and negative controls.
- Preregister one primary estimand: the paired effect of enabling the LLM on a fixed, prespecified robust OOD score or success outcome.
- Preserve identical dataset fingerprints across arms and use equation family—not seed—as the primary independent cluster.
- Harmonize compute, wall-clock, retry, and candidate-evaluation budgets across arms.
- Include ablations that isolate proposal generation, proposal filtering, adaptive invocation, and candidate ranking.
- Freeze prompts, model identifier, provider metadata, code, and analysis before running; record immutable provider build/version metadata where available.
- Use a held-out equation-family test set and report cluster-bootstrap intervals and multiplicity-adjusted secondary analyses.

### F. Add mechanism-focused diagnostics

For every LLM proposal, record: canonical expression, novelty relative to PySR, syntax validity, dimensional validity, whether it enters search, whether it survives validation, and its paired effect on the final selected candidate. These measurements will distinguish failure to generate useful ideas from failure to integrate or select them.

**Decision rule:** do not claim the LLM improves the method until a preregistered, compute-matched, equation-clustered confirmatory experiment shows a practically meaningful improvement in the primary outcome without an unacceptable increase in catastrophic or unavailable predictions.

## 11. Manuscript and validation status

The scientific-results section, main JMLR skeleton, derived CSV tables, and artifact analysis script are present on the paper working branch. The underlying campaign was an aggregation-only resume of 12 already completed child runs; no new benchmark workers were dispatched for this analysis.

The analysis was independently computed from the raw Actions artifact. The committed analysis script is intended to reproduce the summaries, but the exact committed script has not yet been run in CI or independently executed as a checked reproducibility test. LaTeX compilation has not yet been verified. The draft pull request is intended to trigger the repository's manuscript checks; a green workflow run, not PR creation itself, will be the evidence of successful compilation.

The raw Actions artifact is not yet permanently archived in the repository. The permanent archival workflow was added after this campaign run, so a separate aggregation-only archival run is still required. No fresh benchmark workers are needed for manuscript compilation.


## 12. Scope of canonical-method comparisons

This Core-15 matrix contains three arms: PySR-only, Hypatia without LLM proposals, and Hypatia with LLM proposals. It does **not** contain a separately trained/evaluated neural-network-only baseline. Therefore this campaign can isolate the incremental effect of enabling LLM proposals within Hypatia and compare both Hypatia variants with PySR-only, but it cannot establish whether the hybrid is better or worse than a canonical standalone neural network. A future comparison should add a clearly specified NN-only arm (architecture, training protocol, parameter budget, early stopping, and compute budget fixed in advance) and, if relevant, a neural-symbolic ablation that isolates the NN contribution from the symbolic and LLM components.
