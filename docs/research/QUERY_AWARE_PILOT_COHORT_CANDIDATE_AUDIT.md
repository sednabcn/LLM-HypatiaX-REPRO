# Query-aware pilot: cohort candidate and novelty audit

**Status:** candidate-screening draft; not a frozen cohort  
**Protocol:** `query_aware_far_extrapolation_pilot`  
**Scope:** source/provenance review and targeted repository-overlap screening only. No arrays generated, no model calls, no PySR searches, no provider spend.

## Decision

This document specifies a candidate slate, not an accepted cohort. Direct repository overlaps were found for Planck/blackbody radiation, Stefan–Boltzmann, and Hooke's law; those tempting candidates are excluded. Four other familiar-law candidates had no direct exact-name task hit in the targeted searches, but this is not proof of novelty. All eight families remain pending independent review.

## Familiar physical-law candidates

| ID | Family and evaluator-side relationship | Assumptions to encode | Initial repository screen | Status |
|---|---|---|---|---|
| PHY-01 | Newton cooling: (T(t)=T_s+(T_0-T_s)e^{-kt}) | Lumped body, constant ambient temperature and positive cooling coefficient; no phase change/time-varying convection | Exact-name search for Newton cooling/cooling law returned no direct task hit. Check semantic overlap with other exponential-decay tasks. | pending |
| PHY-02 | Kepler two-body third law: (P^2=4\pi^2a^3/[G(M+m)]) | Bound Newtonian two-body orbit; (a) is relative-orbit semimajor axis | Exact-name search returned no direct task hit. General gravity/Kepler references exist; no task-level match identified. | pending |
| PHY-03 | Small-angle pendulum: (P=2\pi\sqrt{L/g}) | Point bob, massless inextensible string, negligible damping, small amplitude | Exact-name search returned no direct task hit. Require semantic comparison with harmonic-oscillator tasks. | pending |
| PHY-04 | Radioactive decay: (N(t)=N_0e^{-\lambda t}) | Single nuclide, constant decay probability, no production/feeding | Exact-name search returned no direct task hit. Check overlap with capacitor discharge, cooling, and other exponential families. | pending |

These four families are a candidate slate, not four independent demonstrations of LLM prior knowledge. The intended test is conditional far-range prediction with equation identity withheld.

### Source leads (pin edition/page before acceptance)

- Newton cooling: https://www.sciencedirect.com/topics/mathematics/newtons-law
- Kepler/Newton central-force derivation: https://stem.elearning.unipd.it/pluginfile.php/342104/mod_resource/content/2/%28Pure%20and%20applied%20mathematics%20a%20series%20of%20monographs%20and%20textbooks%2060%29%20Morris%20W.%20Hirsch%2C%20Stephen%20Smale%20-%20Differential%20equations%2C%20dynamical%20systems%2C%20and%20linear%20algebra-Academic%20Press%20%281974%29%28O%29%28617s%29_MCet_.pdf
- Small-angle pendulum: https://link.springer.com/chapter/10.1007/978-3-030-15195-9_10
- Radioactive decay: https://qualifications.pearson.com/content/dam/pdf/International-Advanced-Level/Physics/2018/Exam-materials/wph15-01-que-20240116.pdf

These are source leads, not completed source adjudications. A reviewer must verify assumptions, units, notation, and exact equation-to-task mapping.

## Synthetic family generator slate

The following are newly authored candidate generators, not imported benchmark tasks. They are evaluator-side specifications and must never enter model prompts. Freeze the generator implementation and parameter schedule before generating the two instances per family.

| ID | Family | Proposed deterministic form |
|---|---|---|
| SYN-01 | Exponential-polynomial composition | (y=a e^{-b x}+c x^2+d) |
| SYN-02 | Log-rational composition | (y=a\log(1+b x)+c/(1+d x)) |
| SYN-03 | Damped oscillatory composition | (y=a e^{-b x}\sin(c x)+d x) |
| SYN-04 | Saturating-rational plus polynomial | (y=a x/(b+x)+c x^2+d) |

“Novel” here means newly constructed and held out from this repository's prior task catalogue, not mathematically unprecedented. Their common algebraic building blocks require canonical-expression and semantic-equivalence checks.

### Generation requirements (not yet executed)

1. Implement a standalone versioned generator with no model, prompt, routing, or scoring imports.
2. Specify two fixed parameter records per family, with units/scales and domain constraints. No runtime-random parameter selection.
3. Freeze train/query grid construction, noise policy, and extrapolation multiplier before data generation.
4. Hash generator source, parameter table, train/query features, and targets. Keep query targets evaluator-side and sealed.
5. Generate only after family and protocol review. Then populate the existing manifest schema with eight families, two instances each, three fixed seeds, matched arm configurations, and all required hashes.
6. Run manifest validation and runtime sealing tests. Draft validity does not constitute novelty approval; every family audit must pass before freezing.

## Repository overlap screen

Targeted repository searches found these direct prior uses, which are excluded:

- Planck/blackbody radiation: `hypatiax/protocols/experiment_protocol_benchmark_v2.py`, task `I_41_16_simplified`.
- Stefan–Boltzmann: task `FEY_THERMO_SB`, including prior far-holdout diagnostics.
- Hooke's law: `hypatiax/protocols/experiment_protocol_all_30.py` and historical experiment logs/results.

No direct task-level search hit was returned for PHY-01 through PHY-04. Search indexing is not exhaustive and can miss aliases, formula-only records, archived outputs, and algebraically equivalent expressions.

Before acceptance, inspect Core-15, historical v4c/Exp1 and 74-equation catalogues, Protocol-30, ALL-30, Nguyen-12, Feynman/Exp2 registries, and archived JSON/CSV/JSONL/log artifacts. Record exact commit, paths searched, canonical form, search scope, reviewer, and rationale. Exclude and replace any equivalent family before generating data.

## Cohort controls

- Four familiar candidates and four synthetic candidates; two parameterized instances per family.
- Retain the protocol's three fixed seeds; seeds are repeated measurements, not independent families.
- Arms: P = PySR-only; N = v50.2 with LLM proposals disabled; H = same v50.2 configuration with LLM proposals enabled.
- Identical training arrays and identical unlabeled query coordinates across arms.
- Withhold equation ID, name, description, canonical formula, and source citation from all arms.
- Keep query targets sealed until all P/N/H predictions are durably frozen.
- Primary contrast H versus N; H versus P secondary. Failures remain in the fixed denominator.

## Completion state

**Completed:** candidate slate, initial targeted repository searches, direct-overlap exclusions, source leads, proposed synthetic forms, and pre-generation controls.

**Not completed:** full repository semantic scan, independent source review, generator implementation/freeze, parameter schedule, dataset generation, array hashing, manifest population, and family acceptance.

No experiment was run. No model was called. No PySR search or paid compute occurred. The manifest must remain draft; this document alone does not authorize dispatch.
