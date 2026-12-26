# Query-aware pilot: cohort candidate and novelty audit

**Status:** revised candidate-screening draft; cohort is not frozen.  
**Audit base:** `master` at merge commit `ff2b1e69db81ff5657b63f794c7f5d1ce852dc0e` (PR #889).  
**Scope:** repository-wide indexed keyword/formula search plus direct inspection of the Core-15 registry, Feynman/Exp2 registry, ALL-30 catalogue references, and existing semantic-adjudication report. This is a stronger screen, not a formal proof of novelty or statistical independence.  
**Execution:** no arrays generated, no model/provider calls, no PySR searches, no experiment dispatch, no paid compute.

## Decision

The first candidate slate contained two important family-level overlaps that exact-name searches missed:

1. **Kepler's third law is excluded.** The repository already contains Newton's law of gravitation (Feynman I.12.1) and extensive gravity benchmark/results history. Kepler's two-body law is a direct consequence of Newtonian gravitation under the two-body assumptions; it is too closely related to count as an independent familiar-law family in this pilot.
2. **Newton cooling and radioactive decay must not both count as independent families.** Both instantiate the same one-dimensional exponential relaxation/decay structure, (y(t)=y_0 e^{-kt}) (up to an offset and physical interpretation). The repository also contains multiple exponential/Arrhenius tasks. Keep at most one of the two; retain Newton cooling provisionally and remove radioactive decay from the cohort slate.

The revised familiar-law slate is therefore:

- PHY-01 Newton's law of cooling — retained provisionally.
- PHY-03 small-angle pendulum period — retained provisionally.
- PHY-05 Archimedes' buoyancy principle — replacement candidate.
- PHY-06 centripetal acceleration — replacement candidate.

All four remain **pending independent source and semantic review**. The two replacements had no direct task-level hits in the indexed repository searches described below, but absence of a search hit is not certification. The synthetic four also remain provisional pending a canonical-form and generator review.

## Familiar physical-law candidates

| ID | Family and evaluator-side relationship | Assumptions to encode | Repository review | Status |
|---|---|---|---|---|
| PHY-01 | Newton cooling: (T(t)=T_s+(T_0-T_s)e^{-kt}) | Lumped body; constant ambient temperature and positive cooling coefficient; no phase change or time-varying convection | No direct named task found. Shares exponential operator structure with Arrhenius and other exponential tasks; distinct physical law, but disclose this operator-family overlap. Do not pair with radioactive decay as an independent family. | provisional |
| PHY-03 | Small-angle pendulum: (P=2\\pi\\sqrt{L/g}) | Point bob, massless inextensible string, negligible damping, small amplitude | No direct pendulum task hit found. However, its small-angle dynamics reduce to simple harmonic motion, structurally related to the repository's Hooke-law task. Treat as a near-neighbor and require reviewer sign-off before counting as independent. | provisional |
| PHY-05 | Archimedes buoyancy: (F_B=\rho_f g V_{disp}) | Hydrostatic fluid; displaced volume defined; fluid density and gravitational acceleration constant; distinguish fully submerged from floating-body equilibrium | No direct Archimedes/buoyancy task hit found. Newtonian gravity exists elsewhere, but this is a distinct hydrostatic pressure/displacement law. | provisional |
| PHY-06 | Centripetal acceleration: (a_c=v^2/r) | Uniform circular motion; (v) is speed and (r) radius of curvature; do not substitute centripetal force as the target | No direct centripetal/circular-motion task hit found. It is conceptually related to Newton's second law and gravitational orbital examples, but the target is the kinematic acceleration relation. | provisional |

### Removed from the first slate

| Original candidate | Decision | Reason |
|---|---|---|
| Kepler two-body third law | Exclude | Derived from Newtonian gravitation; repository already has Newton gravity (Feynman I.12.1) and related gravity runs. Not an independent family for this small pilot. |
| Radioactive decay | Exclude from this cohort | Shares the same single-exponential decay structure as Newton cooling. Keeping both would overweight one mathematical family. It could replace cooling in a later protocol, but not appear as a second independent family here. |

### Source leads for the revised candidates

These textbook sources were checked for the stated relationships: OpenStax §4.7 gives Newton cooling as an exponential approach to ambient temperature; OpenStax §15.4 derives the small-angle pendulum period and states the small-angle condition; OpenStax §14.4 states Archimedes' displaced-fluid-weight principle; OpenStax §4.4 gives centripetal acceleration. This verifies the candidate formulae, not repository novelty or family independence. A second reviewer must still check the assumptions, units, and overlap decisions.

- Newton cooling: OpenStax Precalculus 2e, §4.7 — https://openstax.org/books/precalculus-2e/pages/4-7-exponential-and-logarithmic-models
- Small-angle pendulum: OpenStax University Physics Vol. 1, §15.4 — https://openstax.org/books/university-physics-volume-1/pages/15-4-pendulums
- Archimedes' principle: OpenStax University Physics Vol. 1, §14.4 — https://openstax.org/books/university-physics-volume-1/pages/14-4-archimedes-principle-and-buoyancy
- Centripetal acceleration: OpenStax University Physics Vol. 1, §4.4 — https://openstax.org/books/university-physics-volume-1/pages/4-4-uniform-and-nonuniform-circular-motion

## Synthetic family generator slate

The following are newly authored evaluator-side candidates, not imported benchmark tasks. They must never enter model prompts. Freeze generator implementation and parameter schedule before generating two instances per family.

| ID | Family | Proposed deterministic form | Pairwise concern |
|---|---|---|---|
| SYN-01 | Exponential-polynomial composition | (y=a e^{-b x}+c x^2+d) | Shares an exponential operator with SYN-03 and existing exponential tasks; whole-form distinction must be checked. |
| SYN-02 | Log-rational composition | (y=a\log(1+b x)+c/(1+d x)) | Uses common log/rational primitives; check against existing rational/log tasks. |
| SYN-03 | Damped oscillatory composition | (y=a e^{-b x}\sin(c x)+d x) | Shares an exponential factor with SYN-01 but adds oscillatory modulation and linear drift. |
| SYN-04 | Saturating-rational plus polynomial | (y=a x/(b+x)+c x^2+d) | Shares rational and polynomial primitives with existing tasks; whole-form equivalence review required. |

“Novel” means newly constructed and held out from the repository's prior task catalogue, not mathematically unprecedented. Similar operator vocabulary is not enough to merge families; exact canonical forms and their construction provenance must be reviewed. Conversely, a shared generator template or parameter substitution may mean two apparent formulas are one family.

### Generation requirements (not yet executed)

1. Implement a standalone versioned generator with no model, prompt, routing, or scoring imports.
2. Specify two fixed parameter records per family, with units/scales and domain constraints. No runtime-random parameter selection.
3. Freeze train/query grid construction, noise policy, and extrapolation multiplier before data generation.
4. Hash generator source, parameter table, train/query features, and targets. Keep query targets evaluator-side and sealed.
5. Generate only after family and protocol review. Then populate the existing manifest schema with eight families, two instances each, three fixed seeds, matched arm configurations, and all required hashes.
6. Run manifest validation and runtime sealing tests. Draft validity does not constitute novelty approval; every family audit must pass before freezing.

## Repository overlap screen

### Confirmed exclusions and close relationships

- **Planck/blackbody radiation:** `hypatiax/protocols/experiment_protocol_benchmark_v2.py`, including Photon/Planck tasks and prior diagnostics.
- **Stefan–Boltzmann:** task `FEY_THERMO_SB`, including prior far-holdout diagnostics.
- **Hooke's law:** `hypatiax/protocols/experiment_protocol_all_30.py` and historical experiment logs/results.
- **Newtonian gravitation:** Feynman task `I.12.1`, with Newton/gravity aliases and saved benchmark results. This is why Kepler's third law was removed as a close derived family.
- **Hagen–Poiseuille flow:** ALL-30 task `M.12` and historical results; not a replacement candidate.
- **Thin-lens equation:** ALL-30 task `M.13` and historical results; not a replacement candidate.
- **Snell's law:** ALL-30 task `M.14` and historical results; not a replacement candidate.
- **Arrhenius and other exponential structures:** Core-15 includes Arrhenius; ALL-30 and DeFi catalogues include further exponential tasks. These are operator/family-neighborhood overlaps for Newton cooling and the synthetic exponential candidates, not automatically identical governing laws.

### Search scope and results

The review used the repository's GitHub code-search index with exact names, common aliases, and formula/mechanism terms, plus direct inspection of:

- Core-15 definitions in `hypatiax/experiments/benchmarks/exp1_ablation.py`.
- Feynman/Exp2 registry in `hypatiax/protocols/experiment_protocol_benchmark_v2.py`, including the explicit Newton-gravity task.
- ALL-30 catalogue source and its task index, including the identified Hooke, Poiseuille, thin-lens, and Snell tasks.
- DeFi 74-case catalogue in `hypatiax/experiments/benchmarks/defi_stats_catalogue.py`.
- Existing `docs/SURFACEBENCH_SEMANTIC_ADJUDICATION.md`, which documents a prior formula-level comparison against Core-15 and the historical 74-case cohort, but does not adjudicate these proposed families.
- Indexed historical reports/results/logs for relevant terms and aliases.

No direct task-level hits were returned for the revised PHY-01, PHY-03, PHY-05, or PHY-06 candidates. The indexed search is not exhaustive: it can miss archived files, unindexed artifacts, alternate notation, formula-only records, and mathematical equivalence not expressed in words. Therefore this result is a **screen**, not a novelty certificate.

### Required final audit before cohort acceptance

For every retained familiar and synthetic family, record:

- exact base commit and all paths/artifact classes searched;
- canonical formula and allowed algebraic rearrangements;
- aliases, units, assumptions, and domain restrictions;
- exact matches, derived-law relationships, shared mechanisms, and why each is or is not a family-level overlap;
- pinned source edition/section/page and reviewer;
- explicit accept/reject/replace decision.

Search repository history and archived JSON/CSV/JSONL/log artifacts beyond the indexed results. Independently review the four revised familiar candidates and all four synthetic forms. If a candidate is equivalent to an existing benchmark or another candidate, replace it before generating data.

## Cohort controls

- Four familiar candidates and four synthetic candidates; two parameterized instances per family.
- Retain the protocol's three fixed seeds; seeds are repeated measurements, not independent families.
- Arms: P = PySR-only; N = v50.2 with LLM proposals disabled; H = same v50.2 configuration with LLM proposals enabled.
- Identical training arrays and identical unlabeled query coordinates across arms.
- Withhold equation ID, name, description, canonical formula, and source citation from all arms.
- Keep query targets sealed until all P/N/H predictions are durably frozen.
- Primary contrast H versus N; H versus P secondary. Failures remain in the fixed denominator.

## Completion state

**Completed:** initial candidate slate; direct exclusions; deeper indexed search across Core-15, Feynman/Exp2, ALL-30, DeFi-74, historical reports/results; inspection of Core-15 and Feynman registry definitions; identification of Kepler/Newton-gravity and cooling/radioactive-decay family overlap; revised four-family familiar-law slate; preliminary source leads.

**Not completed:** exhaustive repository-history/artifact scan; independent second reviewer; source edition/page pinning; final family acceptance; synthetic canonical-equivalence review; generator implementation/freeze; parameter schedule; dataset generation; array hashing; manifest population; runtime manifest validation.

The cohort must remain **draft and unfrozen**. This audit does not authorize experiment dispatch. No experiment was run, no model/provider was called, no PySR search occurred, and no paid compute was used.
