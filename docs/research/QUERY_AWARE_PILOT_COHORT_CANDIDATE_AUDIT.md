# Query-aware pilot: cohort candidate and novelty audit

**Status:** revised candidate-screening draft; cohort is not frozen.  
**Audit base:** `master` at merge commit `bf0a0b17cc622fd4e3dbbe7dba75785cca144f4a` (PR #890).  
**Scope:** repository-wide indexed keyword/formula search plus direct inspection of the Core-15 registry, Feynman/Exp2 registry, ALL-30 catalogue references, and existing semantic-adjudication report. This is a stronger screen, not a formal proof of novelty or statistical independence.  
**Execution:** no arrays generated, no model/provider calls, no PySR searches, no experiment dispatch, no paid compute.

## Decision

The first candidate slate contained two important family-level overlaps that exact-name searches missed:

1. **Kepler's third law is excluded.** The repository already contains Newton's law of gravitation (Feynman I.12.1) and extensive gravity benchmark/results history. Kepler's two-body law is a direct consequence of Newtonian gravitation under the two-body assumptions; it is too closely related to count as an independent familiar-law family in this pilot.
2. **Newton cooling and radioactive decay must not both count as independent families.** Both instantiate the same one-dimensional exponential relaxation/decay structure, (y(t)=y_0 e^{-kt}) (up to an offset and physical interpretation). The repository also contains multiple exponential/Arrhenius tasks. Keep at most one of the two; retain Newton cooling provisionally and remove radioactive decay from the cohort slate.

The revised familiar-law slate is therefore:

- PHY-01 Newton's law of cooling — retained provisionally.
- PHY-05 Archimedes' buoyancy principle — retained provisionally.
- PHY-06 centripetal acceleration — retained provisionally.
- PHY-07 linear thermal expansion — replacement candidate for the pendulum.

All four remain **provisional**. Formula/source checks are complete for Newton cooling, Archimedes buoyancy, centripetal acceleration, and linear thermal expansion. Repository novelty remains a screening conclusion, not a certificate. The pendulum is excluded from the independent-family slate because its small-angle dynamics are exactly simple harmonic motion, creating a strong family-level overlap with the repository's Hooke-law task. The synthetic four remain provisional pending canonical-form and generator review.

## Familiar physical-law candidates

| ID | Family and evaluator-side relationship | Assumptions to encode | Repository review | Status |
|---|---|---|---|---|
| PHY-01 | Newton cooling: (T(t)=T_s+(T_0-T_s)e^{-kt}) | Lumped body; constant ambient temperature and positive cooling coefficient; no phase change or time-varying convection | No direct named task found. Shares exponential operator structure with Arrhenius and other exponential tasks; distinct physical law, but disclose this operator-family overlap. Do not pair with radioactive decay as an independent family. | provisional |
| PHY-05 | Archimedes buoyancy: (F_B=\rho_f g V_{disp}) | Hydrostatic fluid; displaced volume defined; fluid density and gravitational acceleration constant; distinguish fully submerged from floating-body equilibrium | No direct Archimedes/buoyancy task hit found. Newtonian gravity exists elsewhere, but this is a distinct hydrostatic pressure/displacement law. | provisional |
| PHY-06 | Centripetal acceleration: (a_c=v^2/r) | Uniform circular motion; (v) is speed and (r) radius of curvature; do not substitute centripetal force as the target | No direct centripetal/circular-motion task hit found. It is conceptually related to Newton's second law and gravitational orbital examples, but the target is the kinematic acceleration relation. | provisional |
| PHY-07 | Linear thermal expansion: (\Delta L=\alpha L\Delta T) | Homogeneous isotropic solid; free expansion; approximately constant coefficient \alpha; modest temperature interval | No direct thermal-expansion task hit in the indexed task/catalogue search. It is in the thermal domain like Newton cooling, but is a distinct constitutive relation (length change versus temperature change), not an exponential relaxation law. Check archived artifacts and linear-model task overlap before acceptance. | provisional |

### Removed from the first slate and subsequent review

| Original candidate | Decision | Reason |
|---|---|---|
| Kepler two-body third law | Exclude | Derived from Newtonian gravitation; repository already has Newton gravity (Feynman I.12.1) and related gravity runs. Not an independent family for this small pilot. |
| Radioactive decay | Exclude from this cohort | Shares the same single-exponential decay structure as Newton cooling. Keeping both would overweight one mathematical family. It could replace cooling in a later protocol, but not appear as a second independent family here. |
| Small-angle pendulum period | Exclude from the independent-family slate | OpenStax derives the small-angle pendulum equation as simple harmonic motion, with the same linear restoring-acceleration structure as a spring/Hooke oscillator. The repository already contains Hooke's law. It may be retained as a related diagnostic, but not counted as an independent family alongside Hooke-like tasks. |

### Source leads for the revised candidates

The following textbook sources were checked for the stated relationships and assumptions. This verifies the formulae, not repository novelty or family independence.

- Newton cooling: OpenStax Precalculus 2e, §4.7 — https://openstax.org/books/precalculus-2e/pages/4-7-exponential-and-logarithmic-models. Use \(k>0\) and \(T(t)=T_s+(T_0-T_s)e^{-kt}\); the model assumes a fixed ambient temperature and is an approximation for a body exchanging heat with a much larger environment.
- Archimedes' principle: OpenStax University Physics Vol. 1, §14.4 — https://openstax.org/books/university-physics-volume-1/pages/14-4-archimedes-principle-and-buoyancy. \(F_B\) equals the weight of displaced fluid; for uniform fluid density and constant \(g\), this becomes \(\rho_f g V_{disp}\).
- Centripetal acceleration: OpenStax University Physics Vol. 1, §4.4 — https://openstax.org/books/university-physics-volume-1/pages/4-4-uniform-and-nonuniform-circular-motion. \(a_c=v^2/r\), where \(v\) is speed and \(r\) is radius of curvature.
- Linear thermal expansion: OpenStax University Physics Vol. 2, §1.3 — https://openstax.org/books/university-physics-volume-2/pages/1-3-thermal-expansion. \(\Delta L=\alpha L\Delta T\) is a small-interval approximation with nearly constant material coefficient \(\alpha\).

The pendulum source is retained as the reason for exclusion: OpenStax University Physics Vol. 1, §15.4 — https://openstax.org/books/university-physics-volume-1/pages/15-4-pendulums. It explicitly reduces the small-angle pendulum to simple harmonic motion. A second reviewer must still check repository novelty, units, and family-independence decisions.

## Synthetic family generator slate

The following are newly authored evaluator-side candidates, not imported benchmark tasks. They must never enter model prompts. The repository's prior symbolic-recovery report includes polynomial, rational, exponential/logarithmic, and trigonometric function classes. Novelty here therefore means new composed ground-truth forms, not unseen operators. Freeze generator implementation and parameter schedule before generating two instances per family.

| ID | Family | Proposed deterministic form | Pairwise concern |
|---|---|---|---|
| SYN-01 | Exponential-polynomial composition | (y=a e^{-b x}+c x^2+d) | Shares the exponential-envelope motif with SYN-03 and polynomial terms with SYN-04. Treat SYN-01/SYN-03 as a related motif cluster in inference. |
| SYN-02 | Log-rational composition | (y=a\log(1+b x)+c/(1+d x)) | Shares rational-denominator vocabulary with SYN-04; related motif cluster, not independent operator coverage. Check exact form against archived tasks. |
| SYN-03 | Damped oscillatory composition | (y=a e^{-b x}\sin(c x)+d x) | Shares the exponential-envelope motif with SYN-01 and trigonometric operators already present in prior symbolic-recovery work. |
| SYN-04 | Saturating-rational plus polynomial | (y=a x/(b+x)+c x^2+d) | Shares rational-denominator vocabulary with SYN-02 and polynomial terms with SYN-01. |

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
- **Hooke/spring oscillation:** the small-angle pendulum is excluded as an independent family because its linearized equation is simple harmonic motion, the same mathematical structure as a Hooke oscillator.
- **Thermal expansion:** no direct task-level hit was found in indexed searches for thermal expansion, linear expansion, or coefficient of linear expansion; generic linear regression code is not itself a task-level duplicate.

### Search scope and results

The review used the repository's GitHub code-search index with exact names, common aliases, and formula/mechanism terms, plus direct inspection of:

- Core-15 definitions in `hypatiax/experiments/benchmarks/exp1_ablation.py`.
- Feynman/Exp2 registry in `hypatiax/protocols/experiment_protocol_benchmark_v2.py`, including the explicit Newton-gravity task.
- ALL-30 catalogue source and its task index, including the identified Hooke, Poiseuille, thin-lens, and Snell tasks.
- DeFi 74-case catalogue in `hypatiax/experiments/benchmarks/defi_stats_catalogue.py`.
- Existing `docs/SURFACEBENCH_SEMANTIC_ADJUDICATION.md`, which documents a prior formula-level comparison against Core-15 and the historical 74-case cohort, but does not adjudicate these proposed families.
- Indexed historical reports/results/logs for relevant terms and aliases.

No direct task-level hits were returned for PHY-01, PHY-05, PHY-06, or PHY-07 in the indexed searches. PHY-03 is deliberately excluded due to its simple-harmonic-oscillator relationship to Hooke's law. The indexed search is not exhaustive: it can miss archived files, unindexed artifacts, alternate notation, formula-only records, and mathematical equivalence not expressed in words. Therefore this result is a **screen**, not a novelty certificate.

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

**Completed:** initial candidate slate; direct exclusions; indexed search across Core-15, Feynman/Exp2, ALL-30, DeFi-74, and historical reports/results; inspection of Core-15 and Feynman registry definitions; exclusion of Kepler/Newton-gravity and radioactive-decay/Newton-cooling family overlaps; exclusion of pendulum/Hooke simple-harmonic overlap; textbook formula/assumption checks for the four retained familiar candidates; provisional replacement with linear thermal expansion; identification of synthetic motif clusters.

**Not completed:** exhaustive repository-history/artifact scan; independent human second reviewer; final family acceptance; synthetic exact-form/canonical-equivalence review; generator implementation/freeze; parameter schedule; dataset generation; array hashing; manifest population; runtime manifest validation.

The cohort must remain **draft and unfrozen**. Current familiar slate: Newton cooling, Archimedes buoyancy, centripetal acceleration, and linear thermal expansion. The pendulum is excluded pending any future decision to include a simple-harmonic-oscillator family; do not count it independently from Hooke's law. The synthetic slate is provisionally four composed forms, with two related motif pairs (SYN-01/SYN-03 and SYN-02/SYN-04) that must be respected in family-level inference. This audit does not authorize experiment dispatch. No experiment was run, no model/provider was called, no PySR search occurred, and no paid compute was used.
