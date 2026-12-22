# HybridDiscovery v50.2 — Exp2 failure audit

**Evidence source:** aggregate artifact from workflow run [50634657642](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50634657642), seed 42, one extrapolation split, 98 equation/direction records.  
**Purpose:** distinguish equation difficulty from discovery, validation, replay, and execution failures.  
**Scope:** offline artifact/code audit. No experiment workers were dispatched for this audit or the associated code changes.

## Executive finding

The 28 non-accepted records are not 28 demonstrated equation-level failures. They divide into four materially different outcomes:

| Outcome | Records | Interpretation |
|---|---:|---|
| Subprocess/adapter execution failures | 11 | Search did not return a trustworthy result; scientific outcome is unknown |
| Insufficient validation evidence | 5 | Candidate evidence exists, but the current validation/selection pipeline could not establish eligibility |
| Final training acceptance failures | 11 | A candidate was selected, but its full-training replay did not meet the configured acceptance gate |
| Predictor replay failure | 1 | Candidate selection completed, but the evaluator could not replay the selected expression |

The aggregate report's former `no_credible_candidate` label for the 11 subprocess failures was misleading. It represented an adapter-synthesized report after a failed subprocess, not proof that search completed and exhausted its candidate space.

## Case-level findings

### 1. Eleven execution failures — unknown scientific outcome

Affected records include:

- Michaelis–Menten, joint direction.
- Dielectric polarisation, n, alpha, and joint directions.
- Gaussian distribution, theta, sigma, and joint directions.
- Coulomb force, q1 and q2 directions.
- Fourier heat conduction, T2 direction.
- Stefan–Boltzmann, joint direction.

The preserved artifact traces contain subprocess exits, invalid inverse-trigonometric evaluations, expression-complexity/power-operator diagnostics, and an API error fragment. However, the historical wrapper retained only a short stderr tail and the adapter truncated the error string. These fragments do not establish a single root cause for all 11 cases.

**Classification:** execution failure; equation-level capability unresolved. The updated runner now records a structured failure stage, return code/timeout, and a longer bounded stderr tail. The adapter and the top-level discovery exception boundary emit the distinct `execution_failed` discovery status rather than treating an interrupted search as `no_credible_candidate`.

### 2. Five insufficient-validation cases — candidate pipeline defects

| Equation / direction | Evidence | Interpretation |
|---|---|---|
| Photon energy, f and joint | LLM proposals used constants such as h, hbar, and k_B; fold refit parsing did not receive the declared constant registry; PySR was skipped | Fold-parser constant contract and premature LLM short-circuit |
| Rabi frequency, B | LLM proposals used q_e; fold refit parsing did not receive the declared constant registry; PySR was skipped | Fold-parser constant contract and premature LLM short-circuit |
| Bose–Einstein, f | PySR candidates had three valid folds and low normalized fold error, but complexity was unavailable; LLM proposals also used physical constants | Pareto complexity parser did not support the emitted expression/constant vocabulary |
| Rabi frequency, joint | PySR candidate fold normalized RMSE was approximately 6.9e-16, but complexity was unavailable; LLM proposals used physical constant q_e | Candidate had promising fit evidence but was excluded by complexity parsing |

Two defects are addressed in this change set:

1. The restricted AST parser now accepts bounded, positional SymPy-style `Max(...)` and `Min(...)` calls emitted by PySR.
2. Both fold-level symbolic refitting and Pareto complexity parsing now use the same explicitly declared physical-constant registry as scientific candidate validation. Physical constants are excluded from the set of free numeric coefficients, so fold refitting cannot silently change h, k_B, q_e, etc.

The parser still rejects undeclared names and arbitrary function calls. This does not weaken the scientific contract.

### 3. Eleven final training-acceptance failures — candidate-quality limitations

The selected candidates and full-training scores were:

| Equation / direction | Selected source | Training R² |
|---|---|---:|
| Logistic growth, N | LLM | 0.2527 |
| Arrhenius, T | PySR | 0.0018 |
| Arrhenius, joint | PySR | 0.0018 |
| Dielectric polarisation, E | LLM | -0.9041 |
| Coulomb's law, joint | PySR | 0.8859 |
| Bose–Einstein, T | PySR | 0.7228 |
| Bose–Einstein, joint | PySR | 0.9160 |
| Fermi–Dirac, E | PySR | 0.8072 |
| Fermi–Dirac, μ | PySR | 0.7246 |
| Fermi–Dirac, T | PySR | 0.7962 |
| Fermi–Dirac, joint | PySR | 0.7220 |

These are genuine failures of the current candidate/fit pipeline under the existing acceptance policy. They are not proof that the underlying equations are unsolvable by HybridDiscovery. In several cases the fold-validation and full-training scores diverge; that gap requires further investigation.

The 0.97 acceptance threshold is intentionally unchanged. The Arrhenius historical error text reported 0.9 while the report/protocol metadata recorded 0.97. This audit did not silently normalize that historical discrepancy; it remains a verification item for the next focused run.

### 4. One predictor replay failure — evaluator compatibility defect

The Snell's-law n2 case selected a candidate using the bare `asin(...)` spelling. The restricted predictor interpreter supported `arcsin` but not the equivalent `asin` alias. The safe formula interpreter now maps bare `asin` to clipped NumPy arcsine, consistent with its existing `arcsin` handling.

## Method capability evidence from the same run

- 70 of 98 records were accepted.
- All 70 accepted reports had a successful usable HybridDiscovery predictor handoff (70/70 conditional handoff).
- The 70 accepted records had mean far-region R² approximately 0.988 and median 1.000.
- Selected candidate sources among accepted reports: 49 PySR and 21 LLM.
- One accepted case (capacitor energy, joint direction) had far-region R² approximately 0.324, so accepted training fit does not guarantee successful extrapolation.
- Results are one seed and one split. They do not establish multi-seed reliability or general superiority over individual methods.

## Code changes in this closure work

1. **Candidate comparison:** in `llm_mode="hybrid"`, a high in-sample LLM R² no longer short-circuits PySR before HybridDiscovery's outer training-fold candidate validation. If the candidate budget is exhausted, telemetry now distinguishes budget exhaustion from LLM-score short-circuiting. Non-hybrid modes retain their existing short-circuit behavior.
2. **Pareto expression support:** safe `Max`/`Min` calls and declared physical constants are supported by the restricted complexity parser.
3. **Predictor replay:** bare `asin` is supported as a safe alias.
4. **Failure semantics:** subprocess/adapter execution failures receive the explicit `execution_failed` status; they are no longer mislabeled as completed searches with no credible candidate.
5. **Diagnostics:** subprocess stage, return code or timeout, bounded stderr/stdout tails, and full bounded adapter error are preserved in method metadata.

## Remaining closure work

This PR is a targeted repair, not final scientific closure. After CI passes and the user explicitly authorizes focused verification, inspect only the affected cases. The verification should establish:

- the five validation cases can now be parsed/compared without weakening variable or physical-constant declarations;
- hybrid-mode LLM candidates are compared with PySR candidates through the same training-only fold policy;
- Snell's-law predictor replay handles the supported inverse-trigonometric alias;
- subprocess failures produce actionable diagnostics and an `execution_failed` report;
- the 11 final-training failures remain honestly rejected unless their actual candidate fit improves under unchanged acceptance criteria.

No full 98-case rerun is justified solely by these code changes. EnhancedHybridSystemDeFi remains out of scope until HybridDiscovery v50.2 has completed this focused verification and case-level closure.
