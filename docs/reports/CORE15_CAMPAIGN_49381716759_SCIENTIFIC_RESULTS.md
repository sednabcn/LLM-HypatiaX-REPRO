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
