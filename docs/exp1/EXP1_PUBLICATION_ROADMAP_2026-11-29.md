# Exp1 Publication Roadmap and Evidence-to-Paper Plan

**Date:** 2026-11-29  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Status:** Planning document; no new experiment or provider/API run is authorized or implied.  
**Companion audit:** [Exp1 Results Audit and Repair Plan](./EXP1_RESULTS_AUDIT_AND_REPAIR_PLAN_2026-11-28.md)

## 1. Purpose and publication strategy

This document converts the Exp1 audit and completed five-seed Core-15 ablation into an actionable publication plan. It distinguishes completed evidence from analyses still required and from experiments that may only be considered after offline work.

The recommended first paper is:

> **Split sensitivity and failure-aware evaluation of hybrid symbolic regression.**

The defensible central contribution is an empirical analysis of how split protocol, equation family, system routing, and evaluation failures affect the apparent performance of hybrid symbolic-regression systems. Predictive performance, execution reliability, far-OOD behavior, and symbolic correctness must be treated as distinct endpoints.

The current evidence does **not** establish broad HypatiaX superiority over PySR, nor a consistent benefit from enabling the LLM. The paper should not be framed around either claim.

### Research questions

- **RQ1 — Split sensitivity:** How do random and PCA-directed DeFi split protocols affect predictive performance and route behavior?
- **RQ2 — Method contribution:** Under matched Core-15 conditions, how do PySR-only, Hypatia, and Hypatia-noLLM compare in completion, predictive performance, and far-OOD behavior?
- **RQ3 — Scientific recovery:** Do recovered expressions match known ground-truth relationships under a predeclared symbolic-equivalence policy?

Keep these questions and their primary endpoints separate. Do not pool feature-directed, random, and PCA-directed splits as one leaderboard.

## 2. Evidence inventory and status

| Collection | Current evidence | Publication role / remaining work |
|---|---|---|
| `exp1` | Full DeFi benchmark, feature-directed 40/60, pinned seed-42 artifact | Historical single-seed reference; not a five-seed estimate |
| `exp1_4060_seeds` | Random DeFi 40/60, five seeds, 370 records | Main predictive baseline; recompute from raw records |
| `exp1_pca` | PCA-directed DeFi 40/60, five seeds, 370 records | Split-sensitivity condition; regenerate stale adjacent summary |
| `exp1b_pca` | PCA DeFi 40/60, five seeds, 370 records; 365 finite hybrid scores | Supporting route/predictor analysis; retain undefined-score coverage |
| `exp1b` | Portfolio variance sweep, five seeds, one equation family | Exploratory one-family case study; not evidence of domain-wide generality |
| `exp1_seeds` | No canonical collection identified under this exact name | Resolve exact run, manifest, and artifact identity or state unavailable |
| `exp1_ablation_seeds` | Core-15, 15 equation families × five seeds × three arms | Completed provenance-matched five-seed ablation; formula-level audit remains |

### Completed Core-15 provenance gate

The authoritative gather workflow is [46172874606](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606). Its manifest reports `all_complete: true` and `cross_seed_problems: []`.

- Seeds: 42, 99, 123, 777, 2024.
- Arms: `pysr_only`, `hypatia`, `hypatia_nollm`.
- All seeds share source revision `a0a437d7708bbcb61cfbafb8bc772bebc72b74c9`.
- All seeds share benchmark-script SHA-256 `2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e`.
- All use `search_profile=baseline`, the same recorded configuration, and clean worktree state.
- Parent gather workflow: `46172874606`.
- Seed worker runs: 42 `46172892200`; 99 `46172894417`; 123 `46172896519`; 777 `46172898559`; 2024 `46172900582`.

The earlier seed-777 provenance mismatch belongs to the historical collection and is resolved for this new collection. Worker run `46172896519` is the seed-123 worker within the five-seed collection, not a separate parent experiment.

## 3. Core-15 results to report accurately

There are 75 attempted equation-seed units per arm. Successful-case R² summaries exclude failed evaluations; they are not failure-adjusted.

| Measure | PySR-only | Hypatia | Hypatia-noLLM |
|---|---:|---:|---:|
| Evaluation successes | 75/75 | 57/75 | 61/75 |
| Evaluation failures | 0/75 | 18/75 | 14/75 |
| Success rate | 100.0% | 76.0% | 81.3% |
| Successful-case median test R² | 0.99686 | 0.99704 | 0.99724 |
| Successful-case mean test R² | 0.98271 | 0.91490 | 0.99653 |
| Far-OOD categorical catastrophic flags | 5 | 2 | 0 |
| Candidate-contract eligible | 59/75 | 59/75 | 65/75 |

Interpretation requirements:

1. PySR-only completed all 75 evaluations; Hypatia and Hypatia-noLLM completed 57 and 61.
2. Successful-case test medians are close and high, but conceal failures and lower-tail behavior.
3. Hypatia's successful-case mean is affected by a very poor seed-777 successful result; do not report only the median.
4. A zero catastrophic-flag count for noLLM does not mean zero risk: failed evaluations have missing far-OOD outcomes. Report missing coverage separately.
5. Candidate-contract eligibility is a screening outcome, **not** exact symbolic equivalence.
6. LLM calls in the Hypatia arm establish LLM exposure, not LLM benefit.

Matched Hypatia versus noLLM status: both succeeded 52; Hypatia-only succeeded 5; noLLM-only succeeded 9; both failed 9. NoLLM therefore has four more successes overall. Among 52 both-success cases, the median paired test-R² difference is zero. The saved per-seed far-OOD tests are small and tied; no corrected comparison detected a significant Hypatia-versus-noLLM difference. Report this as no demonstrated benefit in this benchmark and budget, not as proof of equivalence or a universal claim about LLMs.

Equation-family failure concentrations should be included in the main results or supplement: Hypatia has 4/5 Arrhenius, 5/5 Henderson–Hasselbalch, 4/5 Ideal Gas Law, and 5/5 Impermanent Loss failures; noLLM has 4/5 Arrhenius, 5/5 Gravitational Force, and 5/5 Impermanent Loss failures. PySR-only has no evaluation failures. Explain parser/predictor-build failures as end-to-end failures while retaining them in denominators.

## 4. Work packages and acceptance criteria

### WP1 — Freeze and inventory evidence

**Actions**
- Create a canonical inventory of each experiment, workflow/run ID, artifact path, seed, source revision, benchmark-script hash, split protocol, profile, data version, and configuration.
- Resolve the exact identity of `exp1_seeds`.
- Mark historical artifacts as immutable; create versioned derived summaries rather than overwriting source outputs.
- Label each collection as historical, exploratory, descriptive, or confirmatory.

**Deliverables:** master experiment manifest; artifact index; provenance matrix.

**Acceptance:** every reported number traces to a raw artifact and exact configuration.

### WP2 — Recompute DeFi random/PCA predictive results

**Actions**
- Recompute both collections from raw per-case records with one analysis implementation and metric definitions.
- Regenerate the stale `exp1_pca` summary.
- Report per-seed and per-case distributions, finite/undefined counts, coverage, and failure accounting.
- Calculate paired differences only for correctly matched seed-case records.
- Report route frequencies (symbolic, neural, ensemble, fallback/trust gate) separately from formula-quality outcomes.

**Deliverables:** versioned analysis script, refreshed summaries, per-seed tables, paired comparison, figures.

**Acceptance:** all headline statistics regenerate from raw records; paired units and missingness are explicit.

**Current qualification:** random 40/60 is descriptively stronger on average hybrid held-out prediction in available summaries, but the approximate means must be recomputed before publication. PCA is heterogeneous; the near-perfect subset does not establish better typical generalisation.

### WP3 — Reproduce Core-15 descriptive analysis

**Actions**
- Preserve all five raw seed result JSONs and the authoritative manifest.
- Produce one deterministic analysis over all 75 equation-seed units per arm.
- Report completion, failures and reasons, per-seed/per-family metrics, test distributions, far-OOD scores and missingness.
- Retain raw catastrophic flags and continuous metrics; do not rank methods by flags alone.

**Deliverables:** reproducible Core-15 analysis script, tables, plots, and failure taxonomy.

**Acceptance:** all published Core-15 summaries regenerate from the five raw JSON files and manifest.

### WP4 — Adjudicate symbolic correctness

**Critical gap:** the Core-15 candidate-contract counts do not establish ground-truth symbolic equivalence.

**Actions**
- Audit each benchmark's ground-truth equation, variable mapping, units/dimensions, assumptions, and valid domain.
- Predefine outcomes: **exact**, **domain-equivalent** (only under explicit justified restrictions), **non-equivalent**, and **not assessable**.
- Inspect required variables, signs, exponents, dimensions, domains, and malformed/undefined expressions.
- Keep not-assessable separate from non-equivalent.
- Reconcile the historical DeFi symbolic audit by record ID before combining counts; prior records include missing `formula_context.ground_truth_expression`.

**Deliverables:** record-level adjudication dataset, policy document, per-method/per-family equivalence summaries, illustrative correct and incorrect cases.

**Acceptance:** every symbolic-recovery claim has an explicit ground truth, documented mapping, adjudication rule, and denominator.

### WP5 — Decide whether portfolio expansion is needed

The current `exp1b` is a one-family pilot. Selected seeds recover the expected two-asset variance structure, but other seeds remain poor or catastrophic.

**Actions if portfolio generality is a paper objective**
- Define multiple independent equation families (e.g. multi-asset variance, covariance/correlation, risk-return relationships, constrained formulations).
- Freeze equations, assumptions, units, variable maps, and valid domains before discovery.
- Compare all three arms on matched splits, seeds, and budgets.
- Evaluate in-domain, held-out, and far-OOD behavior.

**Deliverables:** expanded benchmark specification and ground-truth validation.

**Acceptance:** generality claims rely on multiple independently defined families, not selected seeds from one family.

This expansion is optional for the recommended Paper A if the portfolio result is explicitly labeled exploratory.

### WP6 — Statistical analysis

**Actions**
- Report means, medians, dispersion, and confidence intervals.
- Use paired comparisons where experimental units are genuinely matched.
- Treat equation family as the main scientific unit and seeds as nested repeated runs; do not treat all seed-case observations as independent scientific families.
- Apply multiplicity correction for families of comparisons.
- Separate missing outcomes, failures, undefined metrics, and finite poor scores.
- Report both successful-case metric distributions and unconditional completion/failure rates.

**Deliverables:** analysis plan, uncertainty estimates, paired-effect tables, multiplicity-adjusted tests.

**Acceptance:** each comparative claim has a stated unit, estimand, uncertainty method, and missing-data policy.

### WP7 — Reproducibility and release package

**Actions**
- Freeze the final source revision and benchmark version.
- Archive immutable raw outputs, manifests, configs, analysis scripts, and derived tables/figures.
- Record dependencies/environment, model/provider identifiers, prompt/template versions, API settings, budgets, runtime, and logs where applicable.
- Document all fallback and routing behavior.
- Make tables and plots regenerable.

**Deliverables:** reproducibility package and data/artifact index.

**Acceptance:** an independent reader can trace and regenerate the reported analyses.

### WP8 — Manuscript and claim audit

**Actions**
- Draft methods and endpoints before finalizing the results narrative.
- Keep prediction, execution reliability, far-OOD behavior, symbolic correctness, and routed-system performance distinct.
- Include null results and failures.
- Validate every numerical statement against generated tables.
- State scope, limitations, and exploratory/confirmatory status.

**Deliverables:** manuscript, supplementary material, reproducibility statement, final claim-to-evidence matrix.

**Acceptance:** every headline claim maps to an auditable result and is no broader than the evidence.

## 5. Priority and sequencing

### P0 — required before comparative publication claims
1. Recompute random/PCA DeFi metrics from raw data (WP2).
2. Reproduce Core-15 descriptive results (WP3).
3. Complete record-level symbolic adjudication for any symbolic-recovery claim (WP4).
4. Calculate paired effects and uncertainty with correct experimental units (WP6).

### P1 — required for a complete, inspectable paper
5. Freeze the canonical experiment inventory and resolve `exp1_seeds` (WP1).
6. Prepare the reproducibility package (WP7).
7. Write the manuscript and complete the claim audit (WP8).

### P2 — conditional scope expansion
8. Expand the portfolio benchmark only if the paper intends to claim portfolio-domain generality (WP5).
9. Consider further confirmatory runs only after offline audits identify a specific unresolved question and a frozen protocol.

**No new benchmark, Julia/PySR discovery, provider/API call, or costly run is authorized by this roadmap.** Obtain explicit approval before any such work. Prefer completing offline analysis and symbolic adjudication first.

## 6. Recommended manuscript organization

1. Introduction and bounded research questions.
2. Related work: symbolic regression, LLM-assisted discovery, hybrid systems, generalisation.
3. HypatiaX architecture and deployed routing/fallback behavior.
4. Experimental design: DeFi conditions, Core-15, portfolio pilot, splits, seeds, budgets, baselines.
5. Results: split sensitivity; Core-15 ablation; failures; far-OOD; symbolic adjudication; exploratory portfolio case.
6. Discussion: prediction versus symbolic recovery, LLM contribution, reliability, limits.
7. Threats to validity: benchmark coverage, family dependence, seeds, provider/model dependence, ground truth, routing.
8. Conclusion with bounded claims.

## 7. Recommended figures and tables

### Figures
1. System architecture and end-to-end evaluation workflow.
2. Experiment inventory and split protocols.
3. Random versus PCA per-seed predictive distributions.
4. Core-15 test-R² distributions by arm, with failures/coverage shown separately.
5. Evaluation failures by equation family.
6. Far-OOD scores and missing-result coverage.
7. Symbolic-equivalence outcomes by arm and equation family.
8. Selected formula case studies, including failures.

### Tables
1. Benchmark and protocol inventory.
2. Provenance and reproducibility matrix.
3. Random/PCA DeFi comparison.
4. Core-15 three-arm ablation.
5. Failures by equation family and reason.
6. Symbolic-equivalence adjudication.
7. Portfolio pilot, explicitly labeled exploratory.

Predictive R² plots must not imply symbolic correctness. Formula equivalence should have its own endpoint and visualization.

## 8. Claim-to-evidence guardrails

| Potential claim | Current status | Requirement / safe treatment |
|---|---|---|
| Random 40/60 has higher average hybrid predictive performance than PCA 40/60 | Preliminary descriptive support | Recompute raw records and uncertainty before comparative claim |
| Core-15 five-seed provenance is consistent | Supported by manifest | Cite workflow and manifest |
| PySR-only has higher Core-15 evaluation completion | Supported: 75/75 vs 57/75 and 61/75 | Retain failure denominators and reasons |
| Hypatia improves over PySR overall | Not established | Requires an endpoint-specific matched comparison and uncertainty |
| LLM improves over noLLM | Not demonstrated in this run | State no detected benefit for this benchmark/budget; not equivalence |
| Hypatia has better exact symbolic recovery | Not established | Requires ground-truth formula adjudication |
| Portfolio recovery generalizes across scientific equations | Not established | Requires multiple independent equation families |
| HypatiaX is universally superior to PySR | Unsupported | Do not make this claim from Exp1 |

## 9. CI and workflow status notes

The user-reported GitHub status indicates:
- Documentation commit `fd73e324902f3ea0e8513412cdc4496e78eee6d6` was pushed to `master`.
- Its associated Actions run `46221047955` was cancelled.
- The separate **HypatiaX - runner smoke #2725** was also reported as cancelled for commit `24e46109cda80ee970d35c1fa5eea471b3ef72ef`.

A cancelled workflow is neither a pass nor a failure of the scientific results. It means that workflow did not provide a completed CI result. Do not describe either run as passing. Review the workflow logs and intended checks before deciding whether a documentation-only validation rerun is warranted. This roadmap itself does not launch or request a rerun.

## 10. Publication-safe summary

A suitable central statement, subject to completion of the remaining raw-data and symbolic audits, is:

> Exp1 indicates that predictive performance is sensitive to the data-splitting protocol and that evaluation failures and far-OOD coverage materially affect comparisons among hybrid symbolic-regression methods. In the completed provenance-matched five-seed Core-15 protocol, PySR-only completed all 75 evaluations, compared with 57 for Hypatia and 61 for Hypatia-noLLM. Successful-case test-R² medians were similar and high, but these summaries exclude failed evaluations. The current results do not demonstrate a consistent benefit from enabling the LLM and do not establish exact symbolic-recovery superiority.

The recommended publication path is to complete WP2–WP4 and WP6 before deciding whether further experiments are necessary. A focused paper on split sensitivity and failure-aware evaluation is currently more defensible than a broad method-superiority paper.

## 11. Source artifacts

- Main audit and repair plan: [EXP1_RESULTS_AUDIT_AND_REPAIR_PLAN_2026-11-28.md](./EXP1_RESULTS_AUDIT_AND_REPAIR_PLAN_2026-11-28.md)
- Five-seed gather workflow: https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606
- Five-seed manifest: [exp1_ablation_seeds_manifest.json](../../hypatiax/data/results/ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json)
- Random 40/60 summary: `hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/exp1_4060_seeds_summary.json`
- PCA summary: `hypatiax/data/results/comparison_results/noise-noiseless/15_pca/exp1b_pca_summary.json`
- Portfolio sweep: `hypatiax/data/results/comparison_results/noise-noiseless/15/portfolio_variance_seed_sweep.json`

**Audit limitation:** this roadmap summarizes the available audit and the completed Core-15 manifest/results. The DeFi random/PCA headline values still require a common raw-record recomputation, and Core-15 symbolic equivalence remains unadjudicated.

## 12. Data-provenance caveat (added 2026-12-22)

The committed `hypatiax/data/results/ablation/exp1_ablation_seed2024/exp1_ablation_results.json` is **not** the file hashed by the Core-15 manifest (different size and SHA-256; it comes from a later run, first committed 2026-12-15). The manifest-era seed-2024 results survive as `shards/exp1_ablation_merged_checkpoint_shard*.json`, whose SHA-256 matches the manifest. All Core-15 figures in this roadmap reproduce from the manifest-verified files, not from the committed `exp1_ablation_results.json` of seed 2024; `scripts/analysis/exp1_offline_analysis.py` selects files by manifest hash. Do not use the later file for the five-seed collection.

