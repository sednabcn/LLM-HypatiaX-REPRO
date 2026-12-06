# DeFi Exp2 scientific protocol specification

**Protocol ID:** `defi_exp2_scientific_v0.1`  
**Status:** design specification; preregistration and execution are not authorized  
**Created:** 2026-12-06  
**Scope:** a prospective DeFi equation-family benchmark, separate from historical DeFi Exp1 and from the repository's existing Feynman/other Exp2 workflows.

## 1. Purpose and naming boundary

DeFi Exp2 is a prospective scientific benchmark for evaluating equation understanding, formula recovery, and predictive generalization across independently defined DeFi/financial equation families.

The repository already uses `Exp2` for other experiments, including Feynman extrapolation and Protocol-30 workflows. This document therefore uses the explicit identifier `defi_exp2_scientific`. It does not redefine, replace, or authorize changes to those existing Exp2 experiments.

DeFi Exp2 is not a rerun, repair, or relabeling of Exp1. Exp1 prompts, generated formulas, ground truths, result JSON, audit statuses, and historical conclusions remain immutable. Exp1 findings may inform prospective design choices, but historical records must not be silently migrated into the new cohort.

### Scientific questions

The proposed study should answer, separately:

1. **Equation recovery:** can a method produce a formula that is mathematically equivalent to the declared target under its stated assumptions?
2. **Predictive generalization:** how well do methods predict observations outside the region used for fitting or formula selection?
3. **Intervention attribution:** what changes when an LLM-assisted component is enabled or disabled, holding the equation, data, split, and evaluation contract fixed?
4. **Scientific validity:** are failures attributable to formula errors, invalid domain assumptions, protocol/version mismatch, numerical approximation, or an under-specified task?

Predictive fit is not proof of symbolic equivalence. A symbolic mismatch is not automatically a domain-science error if the task definition itself is ambiguous. These outcomes must remain distinct in both records and reports.

## 2. Equation taxonomy — mandatory separation

Every candidate task must be assigned exactly one primary class before inclusion. Secondary tags may be added, but may not replace the primary class.

### Class A — canonical financial/mathematical equations

A canonical equation expresses a generally accepted mathematical or financial relationship, with its assumptions and conventions explicitly stated. Examples of candidate *families* include:

- constant-product AMM invariant and swap output;
- impermanent-loss ratio for a specified constant-product pool model;
- option-pricing equations with named model assumptions;
- Value-at-Risk as a specified loss-distribution quantile;
- Expected Shortfall as a specified tail conditional expectation;
- Kelly fraction under a stated return and utility model;
- collateralization and leverage identities when the definitions of debt, collateral value, and ratios are fixed.

“Canonical” does not mean assumption-free. The source, convention, units, domain, and model assumptions must be recorded. A textbook identity must not be presented as a protocol implementation rule.

### Class B — protocol-specific equations

A protocol-specific equation is valid only for a named protocol, version, market, contract, or implementation regime. Candidate families may include:

- Uniswap v2 swap-fee and reserve transitions;
- Uniswap v3 concentrated-liquidity token amounts and position accounting;
- lending-protocol health factor, liquidation threshold, and close-factor mechanics;
- staking/reward accrual rules tied to a named protocol;
- funding, fee, or margin calculations tied to a named exchange contract.

Each such task must identify the protocol and version (or exact contract/source revision), the relevant configuration parameters, token/asset conventions, and the applicable state regime. “DeFi standard formula” is not an acceptable source label.

### Class C — approximations and reduced models

An approximation simplifies a more complete model. It is not interchangeable with the exact model and must never be labelled canonical without qualification. Examples include:

- first-order or second-order price-impact approximations;
- linearized impermanent-loss approximations near the initial price;
- continuous-compounding approximations to discrete reward accrual;
- simplified liquidation-price formulas that omit fees, funding, or maintenance tiers.

Every approximation record must state:

- the exact parent model it approximates;
- the approximation order or derivation;
- the validity region and excluded regimes;
- omitted terms and assumptions;
- an error measure or a documented reason why a formal bound is unavailable;
- whether the evaluator scores the approximation against the approximate target or the full parent model.

If the benchmark uses an approximate target, the exact parent equation must still be retained as provenance. Approximation error and model-generation error must be reported separately where measurable.

### Class D — synthetic benchmark tasks

Synthetic tasks are constructed to test symbolic or predictive capabilities without claiming to represent a deployed financial protocol. Examples include controlled polynomial/rational functions, known compositions, bounded nonlinear transforms, and deliberately designed extrapolation controls.

Synthetic tasks must be labelled `synthetic_control`, carry a generator/version identifier, and be reported in a separate stratum. They do not count toward the primary DeFi equation-family denominator and cannot be used to pad the 30-family cohort.

## 3. Unit of analysis and family independence

The primary unit of analysis is the **equation family**, not a task row, generated sample, seed, prompt paraphrase, or protocol parameter setting.

The primary cohort target is 30 independent DeFi equation families. The number 30 is a design target, not a claim that 30 qualifying families have already been identified.

Before the cohort is frozen, an inclusion/exclusion ledger must:

1. assign each candidate a stable `equation_id` and `family_id`;
2. compare it against Exp1's 74-task catalogue, the existing 21-sensitive-plus-6-control LLM-sensitive cohort, Core-15, other DeFi registries, and other relevant benchmark catalogues;
3. identify algebraic rearrangements, aliases, parameter variants, and shared parent equations;
4. document whether two candidates represent genuinely distinct scientific relationships or merely different parameterizations of one family;
5. exclude duplicates from the primary family count, or justify a separate family with a scientifically meaningful distinction;
6. retain excluded candidates and reasons in the ledger.

A family may have multiple task instances, parameter regimes, or protocol versions. These are nested observations within the family, not additional independent families. Repeated seeds are repeated measurements within a family.

**Gate:** no primary cohort is declared complete until 30 family IDs have passed independent review. If fewer than 30 qualify, report the smaller number and revise the scope explicitly; do not manufacture independence by renaming variants.

## 4. Mandatory equation registry contract

Each registered equation must have a machine-readable record with at least these fields:

| Field | Required content |
|---|---|
| `schema_version` | Version of the registry schema |
| `protocol_id` | `defi_exp2_scientific_v0.1` or later |
| `equation_id`, `family_id` | Stable identifiers |
| `primary_class` | `canonical`, `protocol_specific`, `approximation`, or `synthetic_control` |
| `domain`, `task_name` | Financial domain and unambiguous task label |
| `target_expression` | Canonical evaluator-side expression |
| `variable_schema` | Names, definitions, units, types, and ordering |
| `constants` | Values, units, and source of each constant |
| `assumptions` | Explicit model and regime assumptions |
| `input_domain` | Valid ranges, constraints, and boundary conditions |
| `output_schema` | Meaning, units, sign convention, and expected range |
| `source_refs` | Primary sources, version/section, retrieval date, and immutable revision where available |
| `derivation_note` | Derivation or mapping from source to implemented expression |
| `evaluator_id` | Versioned evaluator implementation |
| `numerical_policy` | Stabilizers, precision, clipping, and undefined-case behavior |
| `family_review` | Reviewer, overlap decision, and rationale |
| `status` | Proposed, reviewed, accepted, excluded, or retired |

Ground truth and source-only metadata are evaluator-side data. They must not be included in prompts, model-visible context, or any feature used to generate a formula. The artifact must record that this separation was enforced.

## 5. Source and adjudication hierarchy

For every non-synthetic equation, use the strongest available source for the exact claim being benchmarked:

1. protocol specification, official documentation, or verified contract/source code for protocol-specific behavior;
2. original paper or authoritative technical publication for a model's mathematical definition;
3. recognized textbook or peer-reviewed reference for established canonical relationships;
4. secondary explanations only as supporting context, not sole authority for a disputed implementation detail.

Record source version, section/page/function, immutable commit or contract address where possible, and the exact mapping from source notation to registry variables.

An equation review must distinguish:
- **formula identity:** whether two expressions are algebraically equivalent;
- **domain equivalence:** whether they agree only under declared assumptions or within a regime;
- **implementation equivalence:** whether a source implementation's numerical details (fees, rounding, fixed-point arithmetic, stabilizers) match the mathematical expression;
- **task-definition ambiguity:** whether the task name or inputs fail to identify one unique target;
- **source conflict:** whether authoritative sources genuinely define different versions or conventions.

No single status may collapse these questions. Numerical stabilizers and finite-precision behavior must be recorded, not silently removed from source-backed adjudication.

## 6. Required treatment of known Exp1 lessons

The following are prospective design constraints, not retrospective changes to Exp1:

- A task name is not a mathematical specification. Capital Efficiency showed that an ambiguous label can admit multiple plausible targets; future tasks must name the measured quantity and comparator.
- Input features must be justified by the target contract. An unused feature may be legitimate, but its presence must be explained; otherwise the feature/target mismatch is a registry defect.
- Protocol-specific equations must include version and state regime. For example, Uniswap v3 position amounts depend on lower bound, upper bound, current price, liquidity, and the in-range/out-of-range regime. A boundary-only score must not be labelled the full capital-efficiency calculation.
- Preserve the difference between strict algebraic mismatch and scientific mis-specification. A strict mismatch can remain while the scientific interpretation is classified as ambiguous.
- A predictive (R^2), including a high one, does not establish symbolic identity or source validity.
- Aliases and constants must be explicit, versioned, and record-local. Do not infer aliases from generated formula text or apply a global alias because names look similar.
- Undefined values, singularities, and numerical stabilizers need declared behavior. Do not hide them through clipping or silently drop affected rows.

### Uniswap v3 example contract

If a future family covers in-range Uniswap v3 position amounts, its task definition must specify token orientation and the regime (P_a < P_c < P_b). Under the usual token1-per-token0 price convention, the core amount relations are:

```text
amount0 = L * (1/sqrt(Pc) - 1/sqrt(Pb))
amount1 = L * (sqrt(Pc) - sqrt(Pa))
```

These are position-amount equations, not by themselves a universal scalar capital-efficiency multiplier. A multiplier requires an explicitly named baseline and a declared invariant for the comparison (for example, equal capital or equal price impact). Out-of-range regimes require their own equations and tests. This example is illustrative and is not yet an accepted cohort entry.

## 7. Data generation and numerical contract

Data generation must be deterministic and independent of model outputs.

For every family and seed:

- define a versioned sampler over the valid input domain;
- record units, transformations, support, correlations, and any constraints between variables;
- sample training, validation, in-domain test, and extrapolation regions using a declared deterministic rule;
- avoid accidental target leakage through row ordering, feature construction, or source metadata;
- preserve exact input/target arrays or immutable hashes sufficient for independent rescoring;
- record the generator code hash, configuration hash, seed, and generated-data hash;
- test the evaluator against hand-calculated points, boundaries, and invalid inputs before generating benchmark data.

Numerical rules must be explicit for division by zero, logarithm/square-root domain violations, overflow, underflow, infinities, NaNs, clipping, rounding, and protocol fixed-point arithmetic. A stabilizer such as `epsilon` changes the implemented function and must be part of the equation contract. It is not a harmless implementation detail.

The data protocol must not use a single generic sampler for every equation. The sampler must respect each equation's physical/economic domain and produce meaningful variation in every input that affects the target. Correlated or redundant inputs must be justified and documented.

## 8. Experimental design — proposed, not yet frozen

The following is the recommended design to take into preregistration. Exact arm definitions, model identifiers, budgets, and split parameters remain open until the equation registry and implementation feasibility review are complete.

### 8.1 Arms and paired comparisons

Use a paired design: every accepted equation-family/seed instance receives the same generated data and the same declared partitions in each eligible arm.

The preregistration must name each arm precisely, including model implementation, prompt protocol, provider/model version where relevant, temperature, proposal budget, symbolic-regression budget, cache policy, and failure/timeout rules. At minimum, the study should include:
- a non-LLM symbolic or model baseline;
- an LLM-assisted formula-generation condition;
- a condition that isolates the LLM contribution by changing only the declared LLM intervention;
- the deployed/hybrid method, if system-level routing is a target of the study.

Do not treat these as approved arm names or assume that existing methods are equivalent. The arm map and primary contrasts require review before execution.

### 8.2 Seeds and partitions

Recommended seed set: `42, 99, 123, 777, 2024`. Seeds are repeated measurements, not independent equation families.

For each family, preregister:
- an in-domain train/validation/test partition;
- one or more far-extrapolation partitions aligned to meaningful input dimensions and domain boundaries;
- a joint or stress regime only where its economic interpretation is valid;
- exact row IDs or deterministic split indices and hashes.

Do not assume that sorting every task by its first input is a valid extrapolation design. For multivariate equations, test each scientifically meaningful direction or explicitly justify why a direction is not meaningful. For constrained domains, define extrapolation relative to the feasible region, not by generating impossible inputs.

All fitting, feature transforms, candidate selection, hyperparameter tuning, trust gates, and route decisions must be training/validation-only. Outer test labels remain sealed until final scoring. Any use of test features to define a transductive split must be disclosed as a distinct condition and must not be called inductive.

### 8.3 Primary and secondary outcomes

The preregistration must choose one primary outcome and one primary contrast before data generation or model calls. Recommended outcome hierarchy:

1. **Primary symbolic outcome:** source-backed exact/domain-equivalence status under the frozen evaluator and declared assumptions, with ambiguous/unassessable cases reported separately.
2. **Primary predictive outcome (if system generalization is a co-primary aim):** far-region (R^2) or a predeclared scale-aware error metric, computed from the exact saved predictions and arrays.
3. **Secondary outcomes:** in-domain test error, MAE/RMSE, catastrophic failure rate, formula validity, evaluator exceptions, abstention/route rate, runtime, token/provider usage, and cost.

Do not combine symbolic status and predictive score into an undocumented scalar. Report family-level denominators and failures for every outcome. If a metric is undefined, preserve a typed status and reason rather than substituting zero or dropping the case.

### 8.4 Statistical analysis

- Aggregate repeated seeds within each equation family before family-level inference.
- Use paired family-level contrasts for the preregistered primary comparison.
- Report effect sizes, confidence intervals, family counts, seed counts, missingness, and failure-aware sensitivity analyses.
- Predeclare the statistical test, multiplicity correction, confidence level, bootstrap/resampling unit, and handling of ties/undefined outcomes.
- Do not treat task variants or repeated seeds as independent observations.
- Report all registered families, including failed and excluded-after-registration cases, with reasons.
- No threshold, arm, or metric may be selected after inspecting held-out test results.

The exact test and multiplicity procedure are intentionally not frozen in v0.1; they must be written into the preregistration addendum before any execution.

## 9. Artifact and provenance contract

Every equation/arm/seed result must include:

- protocol/schema version, run ID, commit SHA, runner hash, config hash, dependency/runtime identity;
- equation ID, family ID, primary class, source/evaluator version;
- seed, generator version, data hash, split protocol, split indices/row IDs and hashes;
- arm ID and full model/prompt/config identity;
- generated formula exactly as evaluated, plus validation and symbolic-adjudication metadata;
- predictions and the exact row scope used for each metric, or immutable artifacts enabling exact recomputation;
- in-domain and far-region metrics separately;
- selected predictor, route decision, abstention, trust-gate diagnostics, and reason;
- success/failure state, structured failure reason, timeout, runtime, token/provider usage, and cost;
- artifact hash and aggregation inclusion/exclusion status.

A backend-reported metric must not override a metric recomputed from saved predictions on the declared row scope. Metric provenance must name the arrays and partition used. Full-dataset metrics and far-partition metrics are not interchangeable.

## 10. Inclusion, exclusion, and failure rules

Exclude from the primary cohort before registration if:
- the equation family duplicates another accepted family without a defensible scientific distinction;
- the target cannot be uniquely specified from its sources and assumptions;
- required variables, units, protocol version, or output convention cannot be resolved;
- no evaluator can be independently validated;
- the data domain cannot be sampled without violating the declared model regime.

Retain in the ledger as a secondary/diagnostic task if:
- it is an approximation with a clearly defined parent model but no independent scientific family;
- it is a synthetic control;
- it is a useful protocol variant nested within an already counted family;
- it is under-specified but valuable as a task-definition stress test.

After registration, never silently remove a failed family. Report it with its failure state and apply the preregistered failure-aware analysis. A source correction that changes the target requires a new protocol/equation version and a documented impact assessment; it must not rewrite prior outputs.

## 11. Governance and release gates

| Gate | Required evidence | Permitted next step |
|---|---|---|
| G0 — taxonomy | All candidate tasks assigned to one primary class | Begin source and overlap review |
| G1 — source validity | Source, assumptions, units, regime, and evaluator reviewed | Approve individual equation definitions |
| G2 — family independence | Overlap matrix and inclusion/exclusion ledger; 30 accepted families or explicit smaller scope | Freeze the cohort registry |
| G3 — preregistration | Frozen question, arms, seeds, data/split rules, outcomes, statistics, failures, budgets | Authorize implementation and offline tests |
| G4 — dry-run integrity | Deterministic fixtures, evaluator tests, leakage tests, artifact-schema tests, no provider calls | Request explicit pilot authorization |
| G5 — pilot review | Pilot provenance, cost, failures, and protocol-conformance report | Request separate full-run authorization |
| G6 — full execution | Explicit approval, frozen commit/config, immutable run artifacts | Analyze only under preregistered plan |

This document satisfies none of G1–G6 by itself. It does not authorize model training, provider/LLM calls, paid computation, workflow dispatch, or a full benchmark run.

## 12. Immediate work plan

1. Inventory the existing DeFi equation catalogues and all candidate sources.
2. Build the equation-family overlap matrix, including Exp1's 74-task catalogue and the existing 21+6 LLM-sensitive cohort.
3. Create a proposed registry with source, class, assumptions, units, domain, and evaluator for each candidate.
4. Have a domain reviewer adjudicate source validity and family independence.
5. Resolve open task definitions (including the Capital Efficiency ambiguity) prospectively, without changing Exp1.
6. Freeze 30 independent families only if the evidence supports 30; otherwise document the supported cohort size.
7. Complete the preregistration addendum for arms, partitions, outcomes, statistical plan, failure handling, and budgets.
8. Implement and test the registry/evaluators/artifact contract offline.
9. Seek explicit authorization before any pilot or full execution.

## 13. Explicit non-goals

- No alteration or reclassification of historical Exp1 records.
- No retroactive replacement of Exp1 ground truths.
- No claim that Exp1's 74 tasks or the 21+6 sensitivity cases are 30 independent families.
- No mixing of canonical equations, protocol-specific mechanics, approximations, and synthetic controls in one undifferentiated score.
- No LLM/provider calls, model training, full benchmark execution, or cost-incurring workflow dispatch.
- No claim of protocol compliance merely because a runner or CI test succeeds.

## 14. Reference anchors

Repository evidence and prior adjudications:
- `docs/EXP1_SCIENTIFIC_VALUE_AND_REDESIGN.md` — proposed independent-family cohort and phased programme.
- `docs/reports/DEFI_EXP1_PROTOCOL_ALIGNMENT_SPEC_2026-12-05.md` — historical Exp1 collection differences and safeguards.
- `docs/reports/DEFI_EXP1_CAPITAL_EFFICIENCY_PROTOCOL_SOURCE_RESOLUTION_2026-12-06.md` — source-backed task-definition ambiguity.
- `hypatiax/protocols/experiment_protocol_defi.py` — existing DeFi task generators; not automatically a canonical equation registry.
- `hypatiax/experiments/benchmarks/` — existing runners and benchmark-specific candidate catalogues.

Primary external source anchor for the illustrative Uniswap v3 example:
- Uniswap v3 Core whitepaper: https://app.uniswap.org/whitepaper-v3.pdf
- Uniswap Developers, Concentrated Liquidity: https://developers.uniswap.org/docs/get-started/concepts/liquidity-providers/concentrated-liquidity
- Uniswap Labs, Uniswap v3 Math Primer, Part 2: https://blog.uniswap.org/uniswap-v3-math-primer-2

The references above are source anchors, not blanket validation of every candidate equation. Each accepted registry entry needs its own claim-level citation and review.


## 15. Repository implementation companion files

The canonical protocol copy is also stored at
`hypatiax/protocols/defi_exp2_scientific_protocol_v0_1.md`.
Its provisional machine-readable candidate inventory is
`hypatiax/protocols/defi_exp2_equation_registry_v0_1.json`, and the
cross-catalogue audit is
`hypatiax/protocols/defi_exp2_overlap_matrix_v0_1.csv`.

The v0.1 inventory currently contains 34 *candidate task records*, not 34 accepted
independent families. Candidate records are clustered by `family_id`;
variants in the same cluster count once. Every candidate remains
`proposed_not_accepted` until claim-level source pinning, variable/unit/domain
review, evaluator validation, and independent family-overlap adjudication are
complete. The current 34 rows collapse to 26 provisional `family_id` clusters;
zero have passed the acceptance gate. Synthetic controls are not part of the primary family count.

The current repository evidence plus an initial primary-source expansion does not support declaring a frozen 30-family
cohort. The overlap matrix therefore records known, likely, and unresolved
cross-catalogue relationships explicitly. The next scientific gate is to
resolve those clusters and source contracts, including the four newly sourced Curve, Balancer, Lido, and GMX candidates; if fewer than 30 independent
families survive, the cohort size must be reported honestly rather than padded.


### Primary-source expansion update — 2026-12-06

The candidate inventory was expanded with four protocol-specific candidates sourced from official technical documentation:

- Curve StableSwap invariant — https://resources.curve.finance/developer/resources/derivations and https://docs.curve.finance/assets/pdf/whitepaper_stableswap.pdf
- Balancer weighted-pool invariant — https://balancer.gitbook.io/balancer-v2/concepts/math/weighted-math
- Lido stETH share-to-balance conversion — https://docs.lido.fi/contracts/lido/ and https://docs.lido.fi/guides/lido-tokens-integration-guide/
- GMX cumulative-factor borrowing fee — https://docs.gmx.io/docs/trading/fees/

Official source anchors were also added for existing Uniswap v2 constant-product and Aave health-factor candidates:
- https://developers.uniswap.org/docs/protocols/v2/concepts/pricing
- https://aave.com/docs/aave-v3/markets/health-factor

These are source anchors, not completed claim-level validations. Candidate units, domains, exact protocol versions/configuration, evaluator tests, and independent overlap decisions remain unresolved. The four new families are therefore still proposed_not_accepted. The expanded inventory has 34 candidate records and 26 provisional family IDs; accepted independent new families remain zero.
