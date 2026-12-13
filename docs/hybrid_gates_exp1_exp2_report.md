# Hybrid Validation Gates in Exp1 and Exp2

**Technical report — repository state reviewed 13 December 2026**

## Executive summary

HypatiaX uses a layered validation approach to prevent a high-fitting symbolic expression from being accepted solely because it matches observed data. The four validation dimensions documented here are:

1. **Symbolic validity** — the expression can be parsed safely and uses an allowed, declared mathematical vocabulary.
2. **Dimensional consistency** — the expression is compatible with the declared physical units.
3. **Physical and domain validity** — the expression obeys the scientific constraints explicitly declared for the problem.
4. **Numerical validity** — the expression evaluates to finite, usable predictions over the relevant evaluation domain.

These four dimensions are not four separate learning algorithms. They are validation gates applied around candidate generation and evaluation. In the current v50.2 typed-discovery path, the first three are represented directly in `CandidateValidator`; numerical screening is also represented by problem-specific constraints (for example, Core-15's finite-output screen) and by the four-layer `EnsembleValidator`.

After candidate validation, the newer HybridDiscovery path adds a separate **training-only fold evaluation and Pareto selection stage**. It uses eligible candidates' training-fold evidence, declared soft constraints, and provenance to select a candidate. It does not use far-region targets for candidate selection. These selection controls are important, but should not be confused with the four validation dimensions.

The practical distinction between the experiments is:

- **Exp1 / Core-15:** the scientific contract can encode equation-family-specific structural requirements (for example, inverse-square distance for gravitational force, or reciprocal-temperature dependence for Arrhenius kinetics). This makes the physical gate comparatively strong and task-specific.
- **Exp2 / Feynman extrapolation:** the same HybridDiscovery v50.2 candidate-report and training-only selection machinery is available when a typed discovery problem and its constraints are supplied. Exp2 additionally evaluates the retained predictor on a separate far region. The far targets are for evaluation, not selection. The isolated Rabi-frequency run is evidence for the end-to-end runner and predictor handoff on one equation, not evidence that every Feynman equation has a complete, equally specific physical contract.

## 1. Architecture at a glance

### 1.1 Four validation gates

```mermaid
flowchart TD
    A["LLM / PySR / physics-aware candidate proposals"] --> B["1. Symbolic validity"]
    B -->|pass| C["2. Dimensional consistency"]
    C -->|pass or not applicable| D["3. Physical / declared-domain validity"]
    D -->|hard constraints pass| E["4. Numerical validity"]
    E -->|finite and usable| F["Eligible candidate"]
    B -->|fail| R["Reject + retain audit reason"]
    C -->|hard fail or unknown| R
    D -->|hard fail or unknown| R
    E -->|invalid numerical behaviour| R
    F --> G["Training-only fold evaluation"]
    G --> H["Pareto report + candidate selection"]
    H --> I["Selected predictor; independent evaluation"]
```

A candidate can be rejected at any hard gate. The rejection record should preserve the candidate identity, source, constraint outcomes, and reasons, rather than silently dropping the proposal.

### 1.2 Where the gates sit in the HybridDiscovery path

```mermaid
flowchart LR
    subgraph PROPOSE["Proposal generation"]
      L["LLM proposals"]
      P["PySR search"]
      W["Physics-aware / warm-start route"]
    end
    subgraph VALIDATE["Candidate validation"]
      S["Symbolic"]
      U["Units"]
      D["Declared physics / domain"]
      N["Numerical screens"]
    end
    subgraph SELECT["Selection — training data only"]
      F["Inner training folds"]
      Q["Pareto / soft-constraint trade-offs"]
      T["Selected candidate ID"]
    end
    subgraph EVAL["Evaluation"]
      R["Replay frozen predictor transforms"]
      X["Held-out / far-region scoring"]
    end
    L --> S
    P --> S
    W --> S
    S --> U --> D --> N --> F --> Q --> T --> R --> X
```

The diagram is conceptual: individual code paths may perform some numerical checks at different points. In particular, the older `EnsembleValidator` is an aggregate validator, while the newer `CandidateValidator` is the fail-closed candidate-admission contract used by the typed discovery path.

## 2. Gate 1 — Symbolic validity

**Question:** Is the proposed formula a valid symbolic expression over the variables and mathematical operations declared for this task?

### Characteristics

- Parses expressions through a restricted SymPy-oriented parser rather than treating arbitrary generated text as executable code.
- Checks for invalid or non-finite symbolic objects such as NaN, infinity, and complex infinity.
- Checks declared variable names and rejects undeclared symbols.
- Expands engineered-feature substitutions back into the physical input variables before the candidate is treated as a physical expression.
- Records symbolic validity as a hard built-in outcome in `CandidateValidator`.

### Advantages

- Stops malformed, unsafe, or semantically unbound expressions early.
- Prevents a formula from appearing acceptable merely because it refers to an engineered feature whose physical meaning has not been resolved.
- Makes candidate rejection auditable and reproducible.
- Separates a syntactically valid expression from a scientifically acceptable one; passing this gate does not imply that the formula is physically correct.

### Limitations

- A valid symbolic expression can still be dimensionally wrong, physically implausible, or numerically unstable.
- Symbolic parsing does not prove an identity over all real inputs or all physically admissible states.
- Algebraically equivalent expressions may have different textual forms; candidate identity and formula provenance must therefore be tracked separately from string equality.
- The allowed grammar and feature-substitution rules define what the validator can understand. Unsupported but legitimate mathematics may be rejected or require an explicit extension.

### Exp1 and Exp2 use

- **Exp1:** Core-15 contracts require every declared independent variable to appear in the selected expression. Equation-specific structure is then checked by the physical/domain gate.
- **Exp2:** the v50.2 typed candidate path uses the same symbolic candidate validation when a `DiscoveryProblem` is active. The Rabi-frequency benchmark also checks that the selected report record is bound to the executable candidate result by candidate ID and preserves raw and fit-space formula provenance.

## 3. Gate 2 — Dimensional consistency

**Question:** Are the units of the candidate's terms and output compatible with the declared input and target units?

### Characteristics

- Uses declared variable units and target units; it does not infer units from variable names.
- Uses the shared dimensional validator / Pint unit analysis where the problem contract supplies the required unit declarations.
- A dimensional mismatch is a hard failure.
- If no units are declared, the typed candidate validator records dimensional validation as **not applicable**, rather than inventing assumptions.
- If a target unit is declared but the variable-unit declarations needed to check it are missing, the result is **unknown** and blocks a hard-gated candidate.

### Advantages

- Rejects equations that fit numerically but combine incompatible physical quantities.
- Provides a principled check that complements symbolic syntax and statistical fit.
- Explicitly distinguishes “not applicable” from “passed”, avoiding false claims of dimensional verification.
- Encourages scientific metadata to be stated as part of the problem contract.

### Limitations

- It is only as complete as the declared unit metadata and the dimensional rules supported by the validator.
- Dimensionally consistent equations are not necessarily correct; many incorrect formulas have valid units.
- Unit analysis alone cannot establish coefficient values, functional form, conservation laws, or boundary behaviour.
- If unit declarations are absent, this gate contributes no positive evidence. “Not applicable” must not be reported as “dimensionally validated”.

### Exp1 and Exp2 use

- **Exp1:** Core-15's discovery contract is explicit about variables, ranges, and equation structure, but the shown Core-15 contract builder does not populate a complete `variable_units` / `target_unit` map. Therefore, dimensional checking may be not applicable for that path unless the caller supplies units elsewhere. The report must not overstate this as a universal active check in every Core-15 case.
- **Exp2:** the general v50.2 validator supports dimensional constraints, but the degree of actual checking depends on the Feynman problem metadata. A benchmark result should record whether the dimensional gate passed, failed, was unknown, or was not applicable for each candidate.

## 4. Gate 3 — Physical and declared-domain validity

**Question:** Does the candidate respect the scientific assumptions explicitly declared for the equation and its input domain?

### Characteristics

The gate is contract-driven. It does not infer physical laws from variable names. The `DiscoveryProblem` can declare:

- Required and forbidden variables or function families.
- Required powers, reciprocal relationships, and other structural properties.
- Positivity or non-positivity of outputs over a declared domain.
- Finite-output, monotonicity, concavity, symmetry, and related sampled-domain screens.
- Hard constraints, which determine eligibility, and soft constraints, which are retained as trade-off evidence rather than automatically disqualifying a candidate.

A hard constraint that fails, or cannot be evaluated safely, blocks eligibility. This is a deliberate fail-closed policy.

### Exp1: equation-specific Core-15 contracts

Examples encoded by the Core-15 contract builder include:

| Equation family | Declared structural / physical requirements |
|---|---|
| Kinetic energy | Linear in mass; quadratic in velocity; no logarithmic functions; constant exponents |
| Gravitational force | Linear in both masses; inverse-square in distance; no logarithmic functions; constant exponents |
| Ideal gas law | Linear in amount of substance and temperature; inverse in volume; fixed exponents |
| Arrhenius | Exponential dependence with reciprocal absolute temperature in the exponent; no nested exponential |
| Michaelis–Menten | Substrate concentration in the saturation denominator; increasing and concave-down shape |
| Logistic growth | Quadratic population term; increasing and concave-down over the declared pre-capacity interval |
| Impermanent loss | Non-positive output; square-root price-ratio structure; reciprocal symmetry |

These are declared benchmark priors. They are not universal laws inferred automatically by the software. Their scientific appropriateness depends on the exact equation definition and domain.

### Exp2: general Feynman discovery

The v50.2 engine supports the same contract mechanism and records constraint outcomes in candidate reports. The specificity of the physical gate depends on which constraints are actually attached to each Feynman task. A generic Feynman run must not be described as having all the Core-15-specific structural checks. For the Rabi-frequency experiment, the strongest demonstrated properties in the recorded run are the successful candidate/report handoff, training-only selection, and frozen predictor replay; the available evidence does not justify claiming that every possible Rabi physical prior was independently encoded and checked.

### Advantages

- Prevents a flexible symbolic regressor from winning solely by fitting the observed points with an implausible expression.
- Makes scientific assumptions explicit, inspectable, versionable, and testable.
- Hard/soft severity permits non-negotiable scientific rules to be separated from preferences or weaker evidence.
- The same candidate contract can be applied to proposals from different sources (LLM, PySR, or other routes).

### Limitations

- Incorrect, incomplete, or overly restrictive contracts can reject valid discoveries or admit invalid ones.
- A finite deterministic sample of the declared domain is a screening test, not a mathematical proof over a continuous domain.
- Structural priors can bias discovery toward the expected equation family and reduce the chance of finding a genuinely novel alternative.
- Soft constraints need careful interpretation: they are not equivalent to hard scientific requirements.
- A hard constraint marked unknown blocks eligibility, which improves safety but can reduce candidate yield when metadata or symbolic support is incomplete.

## 5. Gate 4 — Numerical validity

**Question:** Does the expression produce finite, correctly shaped, numerically usable predictions over the domain on which it is being checked?

### Characteristics

Two related mechanisms appear in the repository:

1. **Candidate-level numerical constraints.** Core-15 declares a hard `finite_output_screen` over a deterministic grid covering the declared training domain. Other problem contracts can declare positivity, non-positivity, monotonicity, or concavity screens. These checks are part of scientific candidate admission.
2. **Ensemble numerical validation.** `EnsembleValidator` evaluates a lambdified expression on caller-supplied test data to detect NaN, Inf, overflow, and underflow. Its documented default aggregate weights are symbolic 30%, dimensional 30%, domain 30%, and numerical 10%, with an acceptance threshold of 85/100.

The ensemble's numerical test data must be scoped carefully. In a discovery or model-selection path, it must be training-domain data only. Held-out and far-region targets must remain unavailable to candidate selection.

### Advantages

- Catches formulas that are symbolically valid but fail at runtime.
- Detects overflow, underflow, invalid operations, and unusable output shapes before a score is trusted.
- Provides a practical bridge between symbolic expressions and executable predictors.
- In Exp2, the frozen transform replay and train-metric consistency checks additionally test that the selected expression is evaluated in the same transformed feature space in which it was fitted.

### Limitations

- Passing a finite grid does not prove stability at every point between grid samples or outside the checked domain.
- A formula can be stable on the training range and fail in extrapolation.
- Numerical validation depends on the sampled inputs, tolerances, floating-point implementation, and transform state.
- A numerical score is not evidence of physical correctness.
- The legacy aggregate score can conceal a weak layer unless per-layer outcomes are retained and inspected.

### Exp1 and Exp2 use

- **Exp1:** Core-15's finite-output screen is explicitly declared as a hard constraint. The final selected expression is also audited, but that post-selection audit should not be confused with the candidate-selection evidence itself.
- **Exp2:** the far-region evaluation is an external test of extrapolation, not a selection gate. The v50.2 predictor-handoff work replays frozen input/target transforms, engineered features, and fit-space expressions; the runner checks that replayed training R²/RMSE agree with worker metrics before accepting the predictor for far scoring. This protects against scoring a formula in the wrong coordinate system.

## 6. The selection controls after validation

The following controls are essential to the hybrid design, but they are **not additional members of the four validation gates**.

### 6.1 Hard and soft constraints

- **Hard:** a failed or unevaluable hard constraint makes the candidate ineligible.
- **Soft:** evidence is retained for trade-offs; a soft failure does not by itself make the candidate ineligible.
- Duplicate candidate identities are coalesced. If duplicate proposals with the same stable identity disagree on eligibility or gate evidence, the merged identity is made ineligible and the conflict is recorded.

### 6.2 Training-only fold validation

Eligible candidates are evaluated on folds made only from the outer training partition. Fold evaluation may replay the candidate's fit transforms and refit coefficients within each fold. A configured training-only stage is mandatory for the typed path; the engine must not silently fall back to an ordinary retry-loop R² winner when that stage cannot run.

### 6.3 Pareto selection

The report combines candidate eligibility, training-fold evidence, complexity/structure evidence when configured, and soft constraints. Pareto selection retains non-dominated trade-offs rather than reducing every candidate to a single opaque score. The selected candidate is then bound to its actual result by stable candidate ID.

### 6.4 Far-region evaluation is downstream

For Exp2, the far-region targets are used to calculate extrapolation metrics after the predictor has been selected and reconstructed. They must not be used to admit, rank, tune, or select candidates. This separation is essential to avoid optimistic extrapolation estimates.

## 7. Advantages of the overall hybrid-gate design

1. **Scientific plausibility complements fit quality.** A candidate must satisfy more than a high training R².
2. **Multiple proposal sources can be compared consistently.** LLM and PySR proposals pass through common validation and provenance recording.
3. **Fail-closed behaviour is explicit.** Unknown hard evidence is not silently treated as success.
4. **Auditability improves.** Candidate IDs, formula hashes, source provenance, rejection reasons, constraint outcomes, and selected-candidate identity can be retained.
5. **Selection/evaluation leakage is reduced.** Training-only folds select the candidate; far targets are reserved for independent Exp2 evaluation.
6. **Transform integrity is testable.** Frozen preprocessing and feature-engineering state can be replayed and checked against the original training metrics.

## 8. Limitations and risks across Exp1 and Exp2

1. **Contract coverage is uneven.** Exp1 Core-15 has several explicit equation-family priors. Exp2's physical gate is only as strong as the constraints actually declared for each Feynman equation.
2. **A gate pass is not a proof.** Sampled numerical and domain checks cannot establish global mathematical truth.
3. **Prior-driven validation can suppress novelty.** Requiring the expected structure is appropriate for a known-law recovery benchmark, but it is not neutral for open-ended law discovery.
4. **Dimensional checks can be inactive.** Missing unit metadata means the gate may be not applicable, not passed.
5. **Candidate-pool collapse is possible.** Duplicate proposals or a small number of distinct eligible expressions can leave insufficient diversity for meaningful Pareto comparison.
6. **Runtime budgets can reduce coverage.** LLM calls, PySR searches, and fold validation compete for a finite wall-clock budget. An incomplete fold stage should be reported as incomplete, not treated as a successful selection.
7. **Numerical robustness is domain-specific.** Training-range stability does not guarantee far-region stability.
8. **One equation and one seed are not general evidence.** The isolated Feynman III.7.38 Rabi-frequency run is a useful integration check. It does not establish general superiority of HybridDiscovery across Feynman equations, seeds, noise levels, or matched proposal budgets.
9. **Perfect scores require provenance inspection.** In a simple noiseless equation, different method labels can produce the same formula. Identical formulas are not independent discoveries and exact far scores do not, by themselves, demonstrate a superior search method.

## 9. Exp1 vs Exp2 comparison

| Aspect | Exp1 / Core-15 | Exp2 / Feynman extrapolation |
|---|---|---|
| Primary purpose | Ablation and recovery of a curated set of known equations | Compare methods on out-of-range generalisation |
| Physical gate | Often equation-family-specific, explicitly declared constraints | Depends on the per-equation Feynman contract; do not assume Core-15 priors transfer automatically |
| Numerical gate | Hard finite-output screen over declared training domain, plus validation utilities | Predictor replay and training-metric consistency; far-region metrics are downstream evaluation |
| Selection evidence | Candidate eligibility and configured training-only selection | Training-only candidate/fold selection; far targets excluded |
| Main risk | Priors can favour the known target structure and make the task less open-ended | A single equation/run can overstate generalisation; extrapolation is sensitive to split and predictor reconstruction |
| Appropriate claim | Recovery under stated Core-15 contracts | Performance on the specified Feynman equation, split, direction, and seed |

## 10. Reporting checklist

For every experiment and equation, the report or machine-readable artifact should include:

- [ ] Gate status for symbolic, dimensional, declared-domain/physical, and numerical checks: pass / fail / unknown / not applicable.
- [ ] Exact constraint IDs, severity (hard/soft), parameters, and evidence.
- [ ] Candidate source and proposal lineage (LLM, PySR, physics-aware, fallback).
- [ ] Stable candidate ID and raw/normalized/fit-space formula provenance.
- [ ] Number of proposals, unique candidate identities, duplicates, eligible candidates, and rejection reasons.
- [ ] Training-only fold strategy, fold count, valid-fold minimum, and fold-evaluation status.
- [ ] Pareto-front size, selected candidate ID, and selection-policy name.
- [ ] Confirmation that held-out/far targets were not used for candidate selection.
- [ ] Numerical domain and sample coverage used by each numerical screen.
- [ ] For Exp2, frozen-transform replay status, train-metric consistency, far sample count, far R², and training-scale-normalized far RMSE.
- [ ] Run seed, time budget, LLM mode/call telemetry, PySR budget, and completion/failure status.

## 11. Source files

The implementation details described above are grounded in these repository files:

- [HybridDiscovery v50.2](../hypatiax/tools/symbolic/hybrid_system_v50_2.py) — candidate validation, typed candidate attempts, training-fold evaluation, Pareto report construction, candidate identity binding, and selected predictor handoff.
- [Candidate validation](../hypatiax/tools/symbolic/discovery_validation.py) — symbolic, dimensional, and declared-domain checks; hard/soft severity and fail-closed eligibility.
- [Discovery contracts](../hypatiax/tools/symbolic/discovery_contracts.py) — immutable problem, constraint, and budget contracts.
- [Ensemble validator](../hypatiax/tools/validation/ensemble_validator.py) — four-layer symbolic/dimensional/domain/numerical validation and documented aggregate scoring.
- [Exp1 Core-15 contracts](../hypatiax/experiments/benchmarks/exp1_ablation_contracts.py) — equation-specific structural priors and training-domain screens.
- [Exp1 ablation runner](../hypatiax/experiments/benchmarks/exp1_ablation.py) — Core-15 experiment arms, split/search profiles, and provenance outputs.
- [Exp2 benchmark runner](../hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py) — six-method comparison, training-only validation metadata, and far-region evaluation.
- [Exp2 extrapolation core](../hypatiax/experiments/benchmarks/exp2_extrapolation_core.py) — directional split construction and extrapolation metrics.

## Conclusion

The four gates provide complementary safeguards: symbolic validity checks expression integrity; dimensional validity checks units where declared; physical/domain validity checks explicit scientific assumptions; and numerical validity checks executable behaviour over a specified domain. Their value comes from being explicit and auditable, not from any one gate guaranteeing correctness.

Exp1 currently demonstrates the richer equation-specific contract pattern on Core-15. Exp2 demonstrates how candidate validation and training-only selection can be separated from far-region evaluation, with predictor-transform replay providing an additional integrity check. The remaining methodological priority is consistent per-equation gate coverage and complete reporting of gate outcomes, candidate-pool diversity, and repeated matched benchmarks.