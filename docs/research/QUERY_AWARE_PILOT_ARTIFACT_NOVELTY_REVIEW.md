# Query-aware pilot: artifact-level novelty and family-independence review

**Status:** internal desk review completed; cohort remains provisional and unfrozen.  
**Repository snapshot:** \`master\` at \`ca115ce3a435ae08ebc07076a980dc363d493cd8\` (after PR #891).  
**Review type:** current-tree inventory, targeted registry inspection, and selected archived-result inspection by the same assistant. This is **not** an independent second-human review, formal novelty certification, or exhaustive symbolic-equivalence proof.  
**Execution:** no data generation, no manifest freeze, no provider/model calls, no PySR searches, no experiment dispatch, and no paid compute.

## 1. Executive decision

The current familiar-law slate remains a defensible *provisional* set of four candidates:

1. Newton cooling.
2. Archimedes buoyancy.
3. Centripetal acceleration.
4. Linear thermal expansion.

The small-angle pendulum remains excluded from the independent-family slate because its small-angle equation is simple harmonic motion, overlapping the repository's Hooke/spring oscillator content.

The artifact-level pass found no direct named task or exact formula-string match for the four retained familiar candidates in the inspected task registries and selected canonical result artifacts. However, there are important neighboring structures:

- Newton cooling shares exponential relaxation vocabulary with Arrhenius and other exponential tasks.
- Buoyancy uses gravitational acceleration and fluid density, but the target relationship is displaced-fluid weight, not Newtonian gravitational force.
- Centripetal acceleration is used in orbital mechanics and is related to Newton's second law, but its target is the kinematic acceleration magnitude \(a_c=v^2/r\), not centripetal force or a gravitational law.
- Linear thermal expansion is in the thermal domain alongside heat-transfer tasks, but its target is length change, not heat flux or energy transfer.

The synthetic slate is **not certified as four independent or repository-novel families**. Existing repository code and reports already use exponential, polynomial, rational, logarithmic, and trigonometric operators. The four proposed formulas are new *compositions proposed for this pilot*, not unseen mathematical primitives. Keep the identified motif pairs visible in analysis and require canonical-form/provenance review before acceptance.

## 2. Repository inventory and reproducible scope

The recursive Git tree for the snapshot above contains **3,037 tracked blobs**. A broad path/extension inventory identified **2,098** result-, report-, archive-, benchmark-, experiment-, catalogue-, or candidate-related text/data files. A narrower path inventory identified **659 candidate files** in the Feynman Exp2, Exp2 extrapolation, Core-15/Exp1 ablation, and Core-15 matrix result areas. This is an inventory count, not a claim that all 659 file contents were downloaded or symbolically adjudicated.

### Task registries and design documents inspected directly

- \`hypatiax/protocols/experiment_protocol_all_30.py\` — 61,179 characters; direct line scan for candidate names and related mechanisms.
- \`hypatiax/protocols/experiment_protocol_benchmark_v2.py\` — 82,004 characters; direct line scan of the Feynman/Exp2 task registry.
- \`hypatiax/experiments/benchmarks/exp1_ablation.py\` — 169,301 characters; Core-15 definitions and Arrhenius-specific search setup.
- \`hypatiax/experiments/benchmarks/defi_stats_catalogue.py\` — 16,404 characters; DeFi catalogue task names and formula-type metadata.
- \`hypatiax/tools/symbolic/physics_aware_regressor.py\` — 94,093 characters; symbolic population templates and generator/mutation operators.
- \`docs/research/REPORT_4060_PCA_SMALL_DATA_AND_SYMBOLIC_RECOVERY.md\` — 26,511 characters; prior synthetic symbolic-recovery design.
- \`docs/SURFACEBENCH_SEMANTIC_ADJUDICATION.md\` and \`data/external_candidates/surfacebench_semantic_adjudication.json\` — prior formula/template overlap screen and its explicit limits.

### Selected canonical result artifacts inspected directly

- \`hypatiax/data/results/comparison_results/feynman-tests/exp2/benchmark_results.json\` (69,587 characters).
- \`hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap/benchmark_results_extrap.json\` (3,236,802 characters).
- \`hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap/exp2_extrap_summary.json\` (9,218 characters).
- \`hypatiax/data/results/ablation/exp1_ablation/exp1_ablation_results.json\` (267,038 characters).
- \`hypatiax/data/results/ablation/exp1_ablation_multiseed/exp1_ablation_multiseed_summary.json\` (66,602 characters).
- \`hypatiax/data/results/ablation/core15_matrix_49038178334/core15_matrix_performance_summary.csv\` (1,703 characters).

A literal line scan of those six selected result files found no direct strings for buoyancy/Archimedes, centripetal acceleration, thermal expansion, Newton cooling, pendulum, simple harmonic motion, Hooke's law, or radioactive decay. This is a negative string-search result only; it does not prove the absence of algebraically equivalent formulas, aliases, or formulae represented under opaque IDs.

### History and search-index limitations

- The Git tree is a snapshot of the current branch. It does not include deleted files, unreachable commits, other branches, external source repositories, or every workflow artifact retained outside Git.
- The path-specific history endpoint for \`hypatiax/data/results\` returned its first 100 commits in the inspected request; older pages were not exhaustively traversed. The ALL-30 registry history endpoint returned the initial import snapshot, while the benchmark-v2 path has a short change history. These do not constitute a complete repository-wide historical scan.
- GitHub code-search responses in this review referenced an older indexed tree at \`ff2b1e69...\`, not the current \`ca115ce3...\` snapshot. They were therefore not treated as authoritative evidence about current \`master\`.
- The broad inventory of 659 result candidates was not fully content-scanned. A later automated local clone/archive scan would be the appropriate next step if complete historical artifact coverage is required.

## 3. Familiar physical-law adjudication

| ID | Canonical relationship | Repository evidence and nearest neighbor | Desk-review decision |
|---|---|---|---|
| PHY-01 Newton cooling | \(T(t)=T_s+(T_0-T_s)e^{-kt}\), \(k>0\) | No direct named task found in the inspected Core-15, Feynman/Exp2, ALL-30, or DeFi task registries. Core-15 and ALL-30 do contain Arrhenius/exponential tasks. Arrhenius is not the same law: its exponent depends on reciprocal absolute temperature, whereas cooling relaxes in time toward ambient temperature. | **Provisional retain.** Disclose exponential-operator neighborhood; do not count radioactive decay as a second independent exponential-relaxation family. |
| PHY-05 Archimedes buoyancy | \(F_B=\rho_f gV_{\rm disp}\) for uniform \(\rho_f\) and constant \(g\) | No direct buoyancy/Archimedes task found in inspected registries or selected results. Newtonian gravitation is present in Feynman I.12.1; Hooke, Bernoulli, and other fluid/force tasks are present elsewhere. Buoyancy is the weight of displaced fluid arising from hydrostatic pressure variation, not the gravitational force law itself. | **Provisional retain.** Define the target as buoyant force; encode fluid density, displaced volume, and \(g\) explicitly. Do not use floating equilibrium as a different target. |
| PHY-06 Centripetal acceleration | \(a_c=v^2/r\), inward radial direction | No direct named centripetal/circular-motion task found in inspected registries or selected results. Feynman contains Newtonian gravitation and spring energy, and circular/orbital examples are physically related. The proposed target is acceleration magnitude, not \(F_c=mv^2/r\), orbital period, or a gravitational force. | **Provisional retain.** Freeze constant-speed circular motion and radius definition; do not conflate acceleration with centripetal force. |
| PHY-07 Linear thermal expansion | \(\Delta L=\alpha L\Delta T\) | No direct task-level thermal-expansion match found in inspected registries or selected results. Thermal/heat-transfer tasks exist, including Arrhenius and Fourier-type heat conduction, but their targets are not length change. | **Provisional retain.** Restrict to free expansion of an approximately isotropic solid with nearly constant \(\alpha\); pin material and units. |

### Excluded candidate: small-angle pendulum

For a small angular displacement, the pendulum's restoring dynamics linearize to simple harmonic motion. The repository already contains Hooke's law and spring-energy material. The period formula \(P=2\pi\sqrt{L/g}\) is physically distinct in its parameters and setup, but its governing dynamics reduce to the same oscillator structure. For a small pilot intended to count independent equation families, exclusion is the conservative decision. It may be retained as a *related transfer diagnostic*, not as an independent family.

### Textbook source verification

The sources below verify the relationships and key assumptions. They do not establish repository novelty.

- Newton cooling: OpenStax Precalculus 2e, §4.7 — https://openstax.org/books/precalculus-2e/pages/4-7-exponential-and-logarithmic-models. The text gives an exponential approach to ambient temperature, \(T(t)=Ae^{kt}+T_s\), with \(k<0\) for cooling.
- Archimedes: OpenStax University Physics Vol. 1, §14.4 — https://openstax.org/books/university-physics-volume-1/pages/14-4-archimedes-principle-and-buoyancy. Buoyant force equals the weight of displaced fluid; the density-volume form follows for uniform density and constant \(g\).
- Centripetal acceleration: OpenStax University Physics Vol. 1, §4.4 — https://openstax.org/books/university-physics-volume-1/pages/4-4-uniform-and-nonuniform-circular-motion. For constant-speed circular motion, the magnitude is \(v^2/r\) and points toward the center.
- Linear thermal expansion: OpenStax University Physics Vol. 2, §1.3 — https://openstax.org/books/university-physics-volume-2/pages/1-3-thermal-expansion. The relation \(\Delta L=\alpha L\Delta T\) is an approximation using nearly constant material coefficient \(\alpha\); the source describes isotropic, unconstrained solids.
- Pendulum exclusion: OpenStax University Physics Vol. 1, §15.4 — https://openstax.org/books/university-physics-volume-1/pages/15-4-pendulums. The small-angle approximation yields simple harmonic motion.

## 4. Synthetic-family adjudication

The prior 4060 symbolic-recovery report explicitly proposes coverage of polynomial, rational, exponential/logarithmic, and trigonometric functions. The physics-aware regressor also contains rational and Arrhenius-style exponential initialization/mutation templates, including simple rational \((a x+c)/(b+x)\), exponential-linear combinations, and Hill/Michaelis-style forms. The DeFi catalogue contains many rational and exponential task classes. Consequently, the pilot's synthetic formulas are not novel because of their operators.

| ID | Proposed formula | Closest repository neighborhood | Desk-review decision |
|---|---|---|---|
| SYN-01 | \(y=ae^{-bx}+cx^2+d\) | Exponential and polynomial classes occur in prior symbolic-recovery design; the regressor includes exponential and polynomial compositions. | Keep only as a new composed generator candidate, pending exact-form scan and source/generator provenance. |
| SYN-02 | \(y=a\log(1+bx)+c/(1+dx)\) | Logarithmic forms occur in Nernst/Feynman tasks; rational and logarithmic operators occur in symbolic tooling and prior synthetic coverage. | Keep only as a new composed generator candidate; verify domain \(1+bx>0\), denominator nonzero, and exact-form distinction. |
| SYN-03 | \(y=ae^{-bx}\sin(cx)+dx\) | The SurfaceBench adjudication records exponential envelopes combined with oscillatory terms, and trigonometric/exponential operators occur in prior symbolic-recovery work. The inspected SurfaceBench examples are not shown to be exact one-dimensional duplicates. | Keep only as a new composed generator candidate; mark as an oscillatory/exponential motif neighbor, not unseen operator coverage. |
| SYN-04 | \(y=ax/(b+x)+cx^2+d\) | Saturating rational/Hill/Michaelis-style and general rational forms occur in existing symbolic tooling and task catalogues; polynomial components are also common. | Keep only as a new composed generator candidate; verify it is not reducible to or copied from an existing saturating/rational task after parameter restrictions. |

### Pairwise dependence cautions

- SYN-01 and SYN-03 share an exponential envelope \(e^{-bx}\).
- SYN-02 and SYN-04 share rational-denominator structure.
- SYN-01 and SYN-04 both include a quadratic polynomial term.
- SYN-02's logarithmic term and SYN-03's trigonometric term are established operator classes in the repository's broader symbolic work.

These observations do **not** prove that the full functions are mathematically equivalent. A shared subexpression is not enough to merge equations, as the repository's own SurfaceBench adjudication correctly states. But it is also not defensible to describe the four as four wholly independent operator families. Treat the proposed functions as four generator families only if their deterministic generator provenance is distinct and canonical-form review finds no exact or parameter-equivalent duplicates. Report sensitivity to the two obvious motif clusters; do not treat three seeds or two parameter instances as additional independent families.

## 5. Required decisions before freezing

1. Obtain a second human reviewer who did not prepare this audit. Ask them to sign each of the eight candidate decisions and the pendulum exclusion. This review cannot be self-certified by the author of this document.
2. Complete a full local scan of the 659 inventoried result candidates plus deleted/history artifacts, including JSON, JSONL, CSV, logs, checkpoints, archives, and protocol snapshots. Search normalized formulas and aliases, not only names.
3. For each synthetic candidate, run symbolic canonicalization under explicit parameter/domain constraints and compare against repository task formulas and saved ground-truth/candidate formulae. Record exact match, parameter-equivalent match, derived/near-neighbor, or no match.
4. Pin exact source edition/section/page, units, assumptions, and valid domain for each physical law.
5. Only after reviewer sign-off, implement a standalone deterministic generator, freeze parameter records and grids, generate arrays, hash all inputs/targets, and populate the pilot manifest.
6. Preserve the P/N/H matched-information contract, fresh training-fold structure search, sealed query targets, shared atomic spend reservations, and explicit user authorization before any paid provider call.

## 6. Completion ledger

**Completed in this desk pass:** current tree inventory; targeted direct inspection of the Core-15, Feynman/Exp2, ALL-30, and DeFi registries; inspection of symbolic-regressor templates and prior synthetic-coverage report; inspection of SurfaceBench formula/template adjudication; selected canonical Exp1 and Exp2 result-file string scans; formula/assumption source checks; confirmation of the pendulum/Hooke oscillator overlap; documentation of synthetic motif neighbors.

**Still open:** exhaustive content scan of all 659 candidate result artifacts; complete deleted-file and historical-branch scan; symbolic canonicalization of synthetic formulas against all stored formulae; independent human review; final acceptance of all eight families; generator and parameter freeze; data generation; manifest validation.

**Final status: HOLD — cohort draft and unfrozen.** This review does not authorize experiment dispatch, model/provider calls, PySR searches, or paid compute.


## 7. Follow-up scan against the post-PR-892 master snapshot

**Snapshot:** `master` at `e7e85acea62f7a3cd8ec357bd5cc0e46950e22ad` (the recursive tree endpoint resolved this exact commit). This follow-up supersedes the older snapshot identifier in the original desk-review header for the checks described in this section only.

### Current-tree inventory

The recursive tree contains **3,038 tracked blobs**. A path-and-extension inventory found:

- **2,106** text/data files under result/artifact/data locations (JSON, JSONL, CSV, text, logs, and Markdown), totaling approximately **779.1 MB** of tracked content.
- **1,218** paths matching protocol/catalogue/ablation/benchmark/result naming patterns. This set overlaps the result-data inventory and is not an additional count.
- **264** paths matching archive/history/checkpoint/run-log patterns. This set also overlaps the other inventories.

These counts describe tracked paths and file sizes, not files whose contents were all read. The inventory is substantially larger than a practical one-pass contents review through individual file fetches. In particular, this follow-up did **not** download or content-scan all 2,106 result/data files or the full 659-file narrower set identified in the earlier review.

### Additional direct current-master inspection

The following files were fetched directly from `master` at the snapshot above and searched by line, including formula/operator and physical-neighbor terms:

- `hypatiax/protocols/experiment_protocol_all_30.py`
- `hypatiax/protocols/experiment_protocol_benchmark_v2.py`
- `hypatiax/experiments/benchmarks/exp1_ablation.py`
- `hypatiax/experiments/benchmarks/defi_stats_catalogue.py`
- `hypatiax/data/results/comparison_results/feynman-tests/exp2/benchmark_results.json`
- `hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap/benchmark_results_extrap.json`
- `hypatiax/data/results/ablation/exp1_ablation/exp1_ablation_results.json`

The two Feynman result files are large canonical artifacts (about 69.6 kB and 3.24 MB respectively); the Exp1 ablation result file is about 267 kB. The scan confirms the already-known Planck and Stefan–Boltzmann entries and the existing Arrhenius/kinetic-energy examples. It found no direct named Newton-cooling, Archimedes/buoyancy, centripetal-acceleration, or linear-thermal-expansion task in these seven fetched files. This remains a bounded direct-file result, not a repository-wide negative proof.

### Refined near-neighbor decisions

1. **PHY-01 Newton cooling — retain provisionally, with an explicit exponential-neighbor flag.** ALL-30 has an Arrhenius task at approximately lines 774–786, Exp2's registry has Arrhenius around lines 826–837, and Exp1 includes a reciprocal-temperature Arrhenius search contract around lines 1044–1048. These are not the Newton-cooling law: Arrhenius uses an exponential of reciprocal absolute temperature, while Newton cooling is an exponential relaxation in time toward an ambient asymptote. The shared exponential operator is a motif-level dependency, not a duplicate target.

2. **PHY-05 Archimedes buoyancy — retain provisionally but upgrade its near-neighbor warning.** ALL-30 contains a Bernoulli/energy equation at approximately lines 442–484:
   `P + 0.5*rho*v**2 + rho*g*h`.
   This explicitly uses fluid density and a hydrostatic `rho*g*h` term. It is not the Archimedes target `F_B = rho_f*g*V_disp`, but it is a closer fluid-statics/pressure neighbor than the earlier summary emphasized. The pilot must define the output strictly as buoyant force on a displaced volume, not pressure, pressure head, or a floating-equilibrium condition. Reviewer adjudication should decide whether this physical-mechanism proximity is acceptable for the intended family-independence claim.

3. **PHY-06 centripetal acceleration — retain provisionally.** ALL-30 and Exp2 contain kinetic-energy expressions involving `v**2`; Exp2 also contains Newtonian gravitational force. Those are related contexts but do not implement `a_c=v**2/r`. The target must remain acceleration magnitude, with inward direction stated separately; do not silently switch to centripetal force `m*v**2/r` or orbital prediction.

4. **PHY-07 linear thermal expansion — retain provisionally.** The inspected registries/results contain thermal-conduction and Arrhenius tasks, but no direct length-change relationship. The token `alpha` occurs in Exp2 for dielectric polarizability; this is not evidence of a prior thermal-expansion coefficient. Novelty review should compare the actual dimensional formula and target, not variable-name hits.

5. **Pendulum — continue to exclude from the independent-family count.** The ALL-30 catalogue explicitly contains Hooke's law, and the small-angle pendulum reduction remains a shared simple-harmonic-oscillator structure. It can be a related diagnostic, not an independent familiar-law family.

### What this follow-up does not establish

- It does not content-scan all 2,106 tracked result/data files, all 659 earlier candidate files, or the 264 history/archive paths.
- It does not scan deleted files, all prior branches, unreachable commits, or external workflow artifacts.
- It does not run SymPy or another canonicalizer across every stored formula.
- It does not adjudicate synthetic-family equivalence. SYN-01 through SYN-04 remain composition-level candidates with shared motifs, not four certified independent families.
- It does not replace the missing independent human reviewer.

**Updated decision: HOLD.** The four familiar-law candidates remain provisional. Archimedes buoyancy now carries a stronger Bernoulli/hydrostatic-neighbor caveat. No cohort freeze, data generation, provider call, PySR search, experiment dispatch, or paid compute was performed.
