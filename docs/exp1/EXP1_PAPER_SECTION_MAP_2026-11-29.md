# Exp1 paper-section map (2026-11-29)

**Purpose:** map the existing manuscript's claims, sections, tables, and supplementary material to the Exp1 evidence programme before changing the WP1 experiment inventory. This is a documentary crosswalk, not a validation of the manuscript's numerical claims.

**Manuscript files inspected**
- Main text: [paper/jmlr_paper_main_cleaned.tex](../../paper/jmlr_paper_main_cleaned.tex)
- Submission copy: [paper/tex/jmlr_paper_main_submission.tex](../../paper/tex/jmlr_paper_main_submission.tex)
- Supplementary benchmark report: [paper/supp_benchmark_report_cleaned.tex](../../paper/supp_benchmark_report_cleaned.tex)
- Supplementary routing report: [paper/supp_routing_improvements_cleaned.tex](../../paper/supp_routing_improvements_cleaned.tex)
- Post-submission audit: [paper/tex/post_submission_report.tex](../../paper/tex/post_submission_report.tex)

The cleaned main text and submission copy contain overlapping manuscript material. This map uses the cleaned main text as the primary section reference; section labels should be checked against the final submission copy before manuscript edits.

## 1. Directly relevant main-paper sections

| Manuscript location | Content / current claim | Exp1 evidence relationship | WP implication |
|---|---|---|---|
| Abstract | 74-task DeFi benchmark; task-specific extrapolation results; corrected DeFi attribution; portfolio variance examples | Directly tied to DeFi Exp1, but current summary is a mixture of single-seed and other benchmark evidence | Reconcile every DeFi headline against the correct 74-task collection and label seed/split explicitly |
| §1 Introduction; §1.1 Contributions | 74-task DeFi contribution, 40/60 split, corrected near-perfect rate, five-seed runtime audit | Directly relevant; manuscript itself says released DeFi files do not identify whether the 40/60 split was single-axis or PCA-directed | RQ1 must resolve split identity and separate historical single-run evidence from replicated collections |
| §2 Related Work | Symbolic regression, LLMs, hybrid systems, extrapolation | Context only; not an Exp1 result | No WP1 data work beyond ensuring claims are not presented as empirical Exp1 findings |
| §3 Empirical Evidence of LLM Performance Across Domains | 40 interpolation-based tasks across physics, chemistry, biology and DeFi; pure-LLM failure taxonomy and case studies | Adjacent historical context, not the 74-task DeFi experiment or the new random/PCA split comparison | Keep its task set, interpolation endpoint and denominators separate from Exp1 |
| §4 Theoretical Framework; §5 Problem Formulation | Definitions and theoretical motivation for interpolation/extrapolation, stability and catastrophic failure | Provides terminology and conceptual framing, not direct evidence | Audit definitions against the actual metric implementations before reuse |
| §6 Benchmark Design | 74 DeFi tasks; §6.4 Extrapolation Protocol (sec:split); v3c single-axis versus PCA-directed 40/60 variants; §6.5 pipeline corrections | Central protocol description for DeFi Exp1. The text says the two 40/60 variants share the catalogue and evaluation but differ in cut construction | Compare actual runner/split disclosures with manuscript wording; explicitly identify transductive PCA fit and overlap rules where applicable |
| §7 Methodology; §8 HypatiaX Architecture | LLM, NN, routing, executor, architecture and validation layers | Relevant to method description and route interpretation; the paper's conceptual architecture is not proof that every experiment used identical implementation/configuration | Link each collection to exact code revision, runner, config and route fields |
| §9 Experimental Setup | 74-task benchmark; methods; metrics; runtime and implementation | Directly relevant to the 74-task DeFi results; includes fixed-denominator and finite-score rules | Reconcile metric definitions with raw-record analysis scripts; preserve failures, NaNs and denominator distinctions |
| §10 Results — §10.2 Overall Extrapolation Performance (DeFi v3.0), label sec:results_defi | 74-task seed-42 DeFi results, including corrected attribution table | Directly relevant historical anchor; it is not a five-seed random/PCA comparison | Keep seed-42 reference separate; recompute any replacement headline from raw per-case records |
| §10 Results — Performance by Difficulty, label sec:difficulty | Easy/medium/hard breakdown and attribution correction | Directly relevant to the 74-task collection; the tiers are DeFi benchmark tiers, not Core-15 family groupings | Recompute per collection only if the same task definitions and tier assignments are preserved |
| §10 Results — Hybrid Decision-Attribution Bug, label sec:hybrid-attribution-bug | 23 uncorroborated seed-42 near-perfect hybrid successes; corrected 44/74 rate; cross-seed discussion | Critical audit evidence for route-selected predictor accounting | Keep reported hybrid score separate from score of the predictor actually selected; test correction on each new collection |
| §10 Results — Runtime Analysis, label sec:timing | Five 74-task v3 files and five 74-task PCA files; timing/routing counts; split provenance caveats | Relevant to route and runtime claims, but these legacy files are not automatically the same collections as the newer 40/60 or 80/20 seed sweeps | Verify file hashes and split identity before merging or reusing; do not treat timing blocks as controlled split effects |
| §10 Results — Portfolio Variance seed sweep, label sec:portfolio_seed_sweep | Five-seed, one-equation-family portfolio case | Directly related to the exp1b pilot, but narrowly exploratory | Retain as a case study; no portfolio-domain generality claim |
| §10 Results — Core-15 ablation, label tab:llm_ablation and related discussion | PySR/Hypatia comparison on 15 equation families | Related Exp1 evidence but a distinct benchmark and estimand from the 74-task DeFi split comparison | Report separately; do not pool its equation-seed units with DeFi task-seed units |
| §10 Results — Protocol-30 and Nguyen-12 | Separate 30-equation and 12-equation benchmarks | Contextual external-benchmark evidence, not the DeFi Exp1 collections | Keep separate in inventory and in all summaries |
| Discussion, threats to validity, conclusion | Interpretation, limitations, scope and final claims | Must synthesize the DeFi split comparison, Core-15 ablation, symbolic audit and route accounting without conflating them | WP8 claim-to-evidence audit after the new primary comparison is defined |

## 2. Supplementary material that intersects Exp1

| Supplement | Content | Treatment |
|---|---|---|
| paper/supp_routing_improvements_cleaned.tex | DeFi routing fixes, attribution correction, timing and related audits | Primary supporting source for route/attribution claims; verify its cited raw-file identities |
| paper/supp_benchmark_report_cleaned.tex | Protocol-30 random 80/20 and PCA-directed 40/60 tables, supplementary benchmarks and readiness notes | Do not conflate with the 74-task DeFi experiment. This is a separate 30-equation benchmark with its own split and method caveats |
| paper/tex/post_submission_report.tex | Post-submission corrections and unresolved manuscript issues | Use as a manuscript audit log, not as a substitute for raw experimental provenance |
| paper/paper_table_exceptions.json | Table-level reproducibility/exception notes | Consult before reusing any table; some legacy paper values are explicitly unverified or only partially regenerated |

## 3. Critical distinction: two different benchmark families

The manuscript contains similarly named but scientifically distinct materials:

1. **74-task DeFi Exp1:** the main DeFi benchmark, historically described with aggressive 40/60 extrapolation; the paper explicitly notes that some released files do not encode whether the 40/60 split was single-axis or PCA-directed.
2. **30-equation Protocol-30:** supplementary benchmark tables include random 80/20 and PCA-directed 40/60 protocols. This is not the 74-task DeFi benchmark.
3. **Core-15:** a separate 15-family ablation with five seeds and three arms.
4. **Nguyen-12:** a separate standard symbolic-regression suite.
5. **40-task LLM interpolation study:** a separate pure-LLM study described in the main text.

The paper's Protocol-30 random 80/20 table must not be treated as prior DeFi random 80/20 evidence. Likewise, the Protocol-30 PCA 40/60 split must not be used to identify the DeFi PCA protocol.

## 4. Recommended evidence-to-paper focus

The most coherent Exp1 paper focus remains **split sensitivity and failure-aware evaluation of hybrid symbolic regression**, with a bounded DeFi primary analysis and distinct supporting studies.

| Priority | Manuscript target | Evidence needed |
|---|---|---|
| Primary | §6 Benchmark Design / §9 Experimental Setup | Exact protocol for each DeFi collection: random vs PCA, 40/60 vs 80/20, split implementation, preprocessing, overlap, seeds and code/config identity |
| Primary | §10 Results, DeFi performance and split sensitivity | Common raw-record recomputation across the four DeFi split cells; per-seed/per-case distributions, coverage, failures, route frequencies and valid matched differences |
| Primary | §10 attribution and difficulty analysis | Selected-predictor verification and difficulty/family stratification with fixed definitions |
| Primary if symbolic claims retained | Symbolic recovery discussion and supplement | Record-level ground-truth adjudication: exact, justified domain-equivalent, non-equivalent, not assessable |
| Supporting | Core-15 ablation results | Five-seed three-arm completion, failure reasons, far-OOD coverage and uncertainty; keep separate from DeFi |
| Supporting / exploratory | Portfolio variance | One-family seed sweep only; no domain-general claim |
| Required closeout | Discussion, threats to validity, conclusion | Claim-to-evidence mapping, benchmark-family distinctions, missingness, provenance limitations and null findings |

### Four-cell DeFi comparison to target

The intended comparison after WP1 confirms the new collection identities is:

| Split method | 40/60 | 80/20 |
|---|---|---|
| Random | exp1_4060_seeds | exp1_8020_seeds |
| PCA-directed | exp1b_pca (confirm as the intended 40/60 collection) | exp1_pca_8020_seeds (workflow-defined PCA 80/20; reported alias `exp_pca_8929_seeds` remains unconfirmed) |

This is a target design, not yet a declaration that the four cells are matched or comparable. Do not assume identical seeds, task coverage, preprocessing, model configuration, or PCA fitting rules until those properties are verified from each collection's raw artifacts and provenance.

## 5. Manuscript issues to preserve as explicit audit flags

- The paper's 74-task DeFi main result is seed-42 historical evidence; the new multi-seed split collections require their own results and should not be silently substituted into existing tables.
- The manuscript's runtime comparison combines older five-seed v3 and PCA files and itself notes heterogeneous provenance and uncertain split identification. It is not a controlled estimate of the effect of split strategy.
- The main text's split description includes a PCA overlap band and says PCA supersedes v3c as the primary protocol. New 80/20 evidence must be described according to the actual runner, not retrofitted into that 40/60 wording.
- The Protocol-30 random 80/20 and PCA 40/60 results are separate from DeFi and cannot fill a missing DeFi cell.
- Prediction R², route-selected predictor correctness, evaluation completion, far-OOD performance and symbolic equivalence are distinct endpoints.
- Any manuscript section or table whose source is marked unverified in paper/paper_table_exceptions.json remains flagged until reconciled against raw data.

## 6. WP1 disposition

This crosswalk establishes where the existing manuscript uses Exp1-related evidence and which paper claims the new comparison could support. The WP1 manifest and provenance matrix now include the runner-defined random and PCA 80/20 conditions. This does **not** close WP1 provenance gaps or validate the paper's current numbers. Before WP2 analysis, recover the PCA 80/20 outputs and run identities, verify source/config parity across the four DeFi cells, and recompute all metrics from raw case records.


### Runner-source clarification (2026-11-29)

The canonical CI experiment ID for the PCA-directed 80/20 DeFi runner is `exp1_pca_8020_seeds`, not `exp_pca_8929_seeds`. The workflow maps it to `hypatiax_defi_benchmark_pca_8020.py` and the `defi_pca_8020/` output directory. Its split is explicitly transductive raw-feature PC1 80/20. The random 80/20 collection is a separate v3c-native random split with a committed five-seed summary. Until the reported alias is linked to the workflow dispatch and PCA outputs are located, keep the PCA 80/20 cell marked runner-defined rather than completed.


### Component-reconstruction addendum (2026-12-04)

The five-seed random 40/60 collection \texttt{exp1\_4060\_seeds} now has a
successful retrospective component reconstruction (GitHub Actions workflow
run [#33](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47418635008)).
The manuscript's existing DeFi results section
(\S\ref{sec:results_defi}) now includes the component-level results,
paired comparisons, route table, and route-composition figure under
\S\ref{sec:exp1-random4060-components}. The analysis re-executes saved
formulae and reconstructs all saved ensemble cases; all 322 comparable LLM
scores and all 60 ensemble scores match the stored scores within
$10^{-8}$.

This closes the **predictive-component reconstruction** item for this
specific random 40/60 collection. It does not close the collection's full
source/config provenance gaps, identify it with the separate
\texttt{exp1-provenance} collection, establish comparability with the
PCA-directed collection, or complete the four-cell random/PCA by 40/60/80/20
comparison. The seed-42 historical DeFi table remains a distinct result and
is not replaced by the five-seed analysis.


---

## 7. Central scientific question and contribution claim (2026-12-04)

### Research question the Exp1 results must answer

**How do the LLM and neural network contribute differently to extrapolation, and when/how does the Hybrid combine their strengths while controlling their failure modes, given the regularisation applied to the NN and the selection/validation applied by the Hybrid?**

The paper should answer this directly in the Results and return to it in the Discussion. It should not make the reader infer the contribution from separate tables.

### Evidence-backed answer for the five-seed random 40/60 DeFi collection

The retrospective component reconstruction for `exp1_4060_seeds` (seeds 42, 99, 123, 777, 2024; 370 case-seed records) supports the following bounded interpretation:

- **LLM component — high structural/predictive upside, high tail risk.** Of 322 paired finite LLM/NN cases, the LLM scores higher in 247 and lower in 75. Its median test R² is 1.000, but its raw mean is -180,898.938 and 21 finite scores are below -10. Its median paired advantage (+0.001751) therefore does not imply robust mean superiority; the raw mean paired difference is -180,899.731. The LLM prompt path documented in the source-level audit is description/domain/variable/known-constant driven; it does not consume the current split's labelled training examples or NN predictions. Do not claim that the LLM learned from the 40% training rows unless another audited path establishes that.
- **NN component — regularised, comparatively stable predictive baseline.** Across 370 records its mean test R² is 0.79712 and median is 0.99580. In the current DeFi NN implementation, AdamW uses weight decay 1e-4; the network uses LayerNorm and SiLU, with no dropout; training uses a cosine-warm-restart learning-rate schedule and early stopping/best-validation-model tracking. The outer 40/60 split is followed by an internal NN validation holdout of approximately 20% of the outer training partition (subject to the minimum-five-row rule), so the approximate proportions are 32% NN fit / 8% NN validation / 60% test. These controls regularise the NN fit; they do not establish that the NN has learned the true symbolic law or that it will extrapolate reliably under every split.
- **Hybrid — conditional complementarity, not universal LLM correction.** The selected Hybrid has mean test R² 0.81513 and paired mean ΔR² +0.018012 versus NN (family-cluster 95% interval [+0.007710, +0.031184]). Its benefit is concentrated in 60 ensemble-routed cases (18 equation families), with mean selected-Hybrid ΔR² +0.111053 versus NN. The 62 NN route cases contribute +0.0000189 on average and the 248 NN-abstention-fallback cases preserve the NN score (ΔR² 0). In the 60 ensemble cases, all saved LLM formula scores are 1.0; the reconstructed blend mean is 0.987025 (median 0.997723), versus NN mean about 0.87597. Blending therefore trades a little of the LLM's perfect score for a selected predictor that remains strong, while routing/fallback avoids trusting the LLM indiscriminately. The gain is modest in the full cohort because most cases retain the NN-side predictor.

### What “regularisation” means here — and what it does not mean

Keep three mechanisms conceptually separate in the manuscript:

1. **NN parameter regularisation and training control:** AdamW weight decay (1e-4 in the audited DeFi hybrid NN path), LayerNorm, validation-based best-model selection/early stopping, and learning-rate scheduling. The implementation explicitly omits dropout for this small-data configuration. This constrains NN fitting and helps manage variance/overfitting; it is not a guarantee of far-OOD correctness.
2. **LLM formula constraints and Hybrid trust/routing controls:** restricted formula/AST validation, candidate checks, diagnostics, trust gates, abstention, and selection of the NN/LLM/blended output. These are structural and decision-level controls, not L2/L1 regularisation of LLM parameters. The component-reconstruction report is retrospective and does not isolate the causal effect of each gate.
3. **Ensemble blending:** per-query saved blend weights combine NN and LLM predictions on the ensemble route. This is a prediction-combination mechanism, not NN weight decay and not proof of symbolic equivalence. In the 60 reconstructed ensemble cases it reduces the mean from the LLM's 1.0 to 0.9870 while remaining above the NN mean for that subset.

The current five-seed random 40/60 reconstruction did **not** run a regularisation ablation (for example, alternative weight-decay strengths, dropout, architectures, or no-regularisation control). Therefore it supports a description of the regularisation configuration used, and an interpretation of how the Hybrid's routing/blending interacts with the regularised NN baseline; it does **not** support a causal claim that weight decay itself produced the Hybrid gain or that the Hybrid's gain is statistically attributable to regularisation. A controlled regularisation factorial study, tuned on nested training/validation data and evaluated on untouched common test/FAR-OO points, is required for that claim.

### Required manuscript narrative

- **§6 Benchmark Design / §9 Experimental Setup:** state the exact outer split and the NN's internal validation split; distinguish NN fitting rows from validation and test rows. Identify the LLM input path and whether it sees labels, training examples, or NN outputs. State the actual NN regularisation configuration (and no-dropout choice) without presenting it as an experimentally optimised treatment unless the tuning evidence exists.
- **§7–§8 Method/architecture:** distinguish LLM formula proposal, NN fitting, formula validation/trust gates, routing/abstention, and per-query blending. Explicitly label which decisions depend on NN outputs.
- **§10 Results:** present LLM-only, NN-only, and selected-Hybrid metrics on matched cases, with finite-score denominators and the LLM catastrophic tail. Then show route-stratified paired ΔR² and uncertainty. The 60-case ensemble subset must be described as selected by the Hybrid route, not as an unbiased estimate of LLM performance on all tasks.
- **Discussion/conclusion:** state the contribution as conditional exploitation of complementary LLM signal under failure-aware selection with a regularised NN fallback. Do not claim general LLM superiority, universal Hybrid improvement, elimination of catastrophic failures, symbolic recovery, or a causal benefit from NN regularisation based on this reconstruction alone.

### Evidence boundary and scope

The numeric statements above are specific to the retrospective random 40/60 reconstruction report `research/reports/exp1-4060-component-reconstruction-2026-12-04.md`. They must not be transferred to the historical seed-42 table, PCA-directed 40/60, either 80/20 collection, Core-15, Protocol-30, or the 40-task interpolation study. The PCA report's separate results and provenance must be analysed independently. The four-cell random/PCA × 40/60/80/20 comparison remains incomplete and must not be implied by this component reconstruction.

### Source pointers

- Component results and uncertainty: `research/reports/exp1-4060-component-reconstruction-2026-12-04.md`.
- Split, NN validation, LLM prompt inputs, and hybrid dependency audit: `docs/research/REPORT_4060_PCA_SMALL_DATA_AND_SYMBOLIC_RECOVERY.md`.
- DeFi NN training/regularisation: `hypatiax/core/generation/hybrid_defi_system/hybrid_system_nn_defi_domain.py` and `hypatiax/core/training/baseline_neural_network_defi_improved.py`.


### Ablation evidence — required alongside the four split protocols

Exp1 must report ablation as a distinct evidence axis, not as a footnote to the random/PCA split comparison. The current repository contains **two different ablation collections** with different task populations and estimands. They must not be pooled.

#### A. Core-15 three-arm ablation (15 equation families × 5 seeds)

The five-seed Core-15 collection has 75 equation-seed units and 225 arm records:
- `pysr_only`: PySR-only baseline.
- `hypatia`: full Hypatia pipeline.
- `hypatia_nollm`: Hypatia with LLM contribution disabled.

The retrospective five-seed analysis reports near-identical typical test-R² medians across arms (PySR 0.996999, Hypatia 0.996966, noLLM 0.996992), but a worse far-OOD catastrophic count for both Hypatia arms (11/75 each) than PySR (4/75). Hypatia and noLLM select identical final expressions in 34/75 matched equation-seed cases, and test R² is identical to numerical tolerance in 37/75. The descriptive seed-level mean far-OOD contrast Hypatia minus noLLM is -1.2804 (sample SD 2.8677); this is not an inferentially established effect. The arm success populations differ in some analyses, so failures and missing far-OOD outcomes must remain visible.

This ablation does not support a general claim that the LLM improves extrapolation. It shows that LLM activation often does not change the selected expression or score and that the full Hypatia arm has substantial far-OOD tail risk. The Core-15 tasks are not the 74-case DeFi benchmark and cannot be used as a direct decomposition of the DeFi PCA Hybrid-versus-NN result.

Sources: `docs/reports/exp1_ablation_five_seed_deep_investigation.md` and `docs/reports/hypatiax_hybrid_vs_neural_network_statistical_evaluation.md`.

#### B. DeFi matched LLM-proposal ablation (74 cases × 5 seeds × two random split fractions)

A separate, validated DeFi matched ablation compares:
- `hypatia`: the HypatiaX pipeline with LLM proposal generation enabled.
- `hypatia_nollm`: the same pipeline with LLM proposal generation disabled.
- `pysr_only`: external symbolic-regression reference.

It has separate five-seed aggregates for random 40/60 and random 80/20, each with 1,110 terminal arm records (370 attempts per arm). The primary contrast is Hypatia minus noLLM, estimating the incremental LLM-proposal contribution conditional on the rest of the HypatiaX pipeline. It is **not** an LLM-only versus NN-only comparison; noLLM is not a standalone NN arm.

| Split | Matched equation families | Matched seed pairs | Mean paired ΔR² | Median ΔR² | 95% family-cluster CI | Family sign-flip p |
|---|---:|---:|---:|---:|---:|---:|
| Random 40/60 | 48 | 211 | +0.1282 | 0.0000 | [-0.0125, +0.4013] | 0.9262 |
| Random 80/20 | 43 | 193 | +1.8759 | 0.0000 | [-0.0647, +5.6924] | 0.4971 |

Both confidence intervals include zero; both medians are zero; neither family-level test is significant. LLM-enabled completion is modestly higher (+6.0 percentage points at 40/60; +3.8 points at 80/20), but absolute completion remains low (64.9% and 58.6%, respectively). Completion and predictive quality must be reported as separate outcome families. Completed-run mean R² is sensitive to extreme negative outcomes and is conditional on completion; it must not be treated as an all-attempt unbiased comparison.

Sources: `docs/reports/hypatiax_hybrid_vs_neural_network_statistical_evaluation.md`, including its updated DeFi matched-ablation section, and the run-pinned validated aggregates cited there.

#### C. Relationship to the four-way split comparison

The four-way benchmark (random 40/60, random 80/20, PCA 40/60, PCA 80/20) answers how split geometry and training fraction affect the predictive behaviour of the benchmarked tracks. The DeFi matched ablation currently supplies an LLM-on versus LLM-off contrast for **random 40/60 and random 80/20 only**. It does not yet provide the same validated LLM-on/off ablation under PCA 40/60 and PCA 80/20. Therefore:
- Report the four split conditions and the ablation evidence in adjacent but distinct analyses.
- Do not imply that the LLM ablation has been performed across all four split conditions.
- Do not infer that PCA-specific Hybrid gains or failures are caused by the LLM without a matched PCA LLM-on/off ablation.
- Do not conflate the Core-15 ablation with the 74-case DeFi ablation.

#### D. Regularisation and gate ablations are different questions

The existing LLM-on/off ablations do not constitute an NN regularisation ablation. They do not isolate AdamW weight decay, LayerNorm, dropout, early stopping, or the internal validation policy. Likewise, the LLM-on/off toggle is not automatically a gate-specific ablation unless the implementation confirms that only that gate changes.

To make causal claims about the NN regularisation process, a separate controlled comparison is needed: hold architecture, data, splits, seeds, training budget, and model-selection protocol fixed while varying the pre-specified regularisation treatment(s), with tuning confined to nested training/validation data and evaluation on the same untouched test/FAR-OOD rows. To make causal claims about individual Hybrid gates, use one gate-on/gate-off contrast at a time with all other stages fixed, then test interactions in a final factorial or integrated-system analysis.

#### Required manuscript narrative and limits

- **Methods / Experimental design:** describe the four split protocols, then define each ablation collection, its arms, task population, seed structure, matching rule, and primary estimand. State explicitly that the Core-15 and DeFi ablations are separate.
- **Results:** report the four-way split results separately from the Core-15 and DeFi ablations. For ablations, include matched-pair coverage, completion/failure counts, family-cluster uncertainty, median paired differences, and extrapolation-tail metrics. Keep far-OOD separate from ordinary test metrics.
- **Discussion:** current ablation evidence does not establish a statistically reliable incremental LLM predictive benefit in the DeFi random-split study; the Core-15 results likewise do not show general LLM extrapolation superiority. The modest completion-rate differences are a separate reliability observation.
- **Regularisation claim:** describe the NN regularisation actually used, but do not attribute Hybrid gains to it. No controlled NN regularisation ablation has been established in these results.
- **PCA causal claim:** no matched LLM-on/off DeFi ablation under both PCA splits is established here. The causal contribution of the LLM to PCA-specific outcomes remains open.

The overall contribution claim must therefore be bounded: HypatiaX combines LLM proposal generation, a regularised NN component, and failure-aware selection/routing, but current evidence shows protocol- and task-dependent outcomes; it does not yet establish general LLM predictive superiority, a causal benefit from NN regularisation, or the independent causal value of each gate.


### Provenance contract for every Exp1 table and figure

Every reported number must have a reproducible lineage:

`paper table/figure cell → versioned aggregate → raw case-seed records → per-seed result files → run manifest and archived workflow artifact → exact workflow/run ID and source commit → runner/script blob and SHA-256 → configuration, data identity and split/index hashes`.

A manifest validates identity and coverage; it does not establish predictive quality. A successful workflow establishes execution, not scientific superiority. Unknown provenance remains explicitly unknown; never infer run identity from a filename, directory, neighbouring workflow or similar experiment label. Preserve historical artifacts and write corrected summaries as new versioned outputs.

#### Current four-way DeFi provenance status

Use the canonical inventory in `docs/exp1/EXP1_PROVENANCE_MATRIX_2026-11-29.md`, `docs/exp1/EXP1_ARTIFACT_INDEX_2026-11-29.md`, and `docs/exp1/EXP1_MASTER_EXPERIMENT_MANIFEST_2026-11-29.json`. The present status is not uniformly closed:

| Cell | Current provenance position | Publication requirement |
|---|---|---|
| Random 40/60 (`exp1_4060_seeds`) | Five raw input files and hashes, reconstruction workflow #33 / run 47418635008, and reconstructed component scores are recorded. Original benchmark run ID, source revision, script hash and original data/config hashes remain unresolved. | Cite the retrospective reconstruction separately from the original benchmark provenance; do not present reconstruction workflow as the model-generation run. |
| Random 80/20 (`exp1_8020_seeds`) | Five-seed raw results, runner path and split workflow are documented; exact workflow/run, source revision, script SHA-256 and data/config hashes remain unresolved in the provenance matrix. | Recompute tables from raw per-seed files and close run/source/config identity before treating as fully reproducible. |
| PCA 40/60 (`exp1b_pca`) | Five-seed collection and 370 records/365 finite Hybrid scores are indexed; exact workflow, source revision and script SHA-256 remain unresolved in the provenance matrix. Do not substitute the stale single-seed `exp1_pca` artifact. | Reconcile per-seed files and pooled summary; pin run, code and configuration. |
| PCA 80/20 (`exp1_pca_8020_seeds`) | Five worker artifacts and per-seed files are linked to run #387 / 46292067701, attempt 1, source revision `19cc7e24d4f0eef17927a8a9ee17dba20b8f321e`; aggregate recovery was pending in the inventory. The nested shared-utility metadata contains a stale 40/60 label although the explicit split name/test fraction indicate PCA 80/20. | Validate archived artifact bytes against committed files; generate run-pinned aggregate manifest/summary/disclosure; explicitly flag and explain the stale nested metadata field. |

The two 80/20 runners are not automatically a split-only comparison: they use separate benchmark files and different runtime requirements (PCA requests Julia; random does not). Confirm task/data identity, code parity, package/runtime versions, configuration and per-record split hashes before making a causal split-strategy comparison. PCA 80/20 is transductive raw-feature PC1 ordering: all X rows inform the boundary, but y does not construct the split. Describe this accurately.

#### Ablation provenance and estimand correction

The Core-15 ablation and DeFi statistical ablation are separate collections. Core-15 has a verified five-seed parent gather run 46172874606, source revision `a0a437d7708bbcb61cfbafb8bc772bebc72b74c9`, and benchmark SHA-256 `2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e`; data hash/split detail still require explicit disclosure.

The DeFi statistical ablation has stronger artifact-level provenance: source revision `3903fbd92e861a80018aacd3b163e2fdbb94d962`, runner `hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py`, and archived validated artifacts:
- Random 40/60 run 47379608877, artifact 15863576639.
- Random 80/20 run 47379653394, artifact 15863446774.

The close-out audit `docs/reports/DEFI_HYBRID_D0_ARTIFACT_PROVENANCE_CLOSEOUT_2026-12-04.md` establishes a critical semantic correction: these DeFi statistical-ablation arms are **not an LLM-versus-NN or learned LLM–NN blend experiment**. Both `hypatia` and `hypatia_nollm` call the symbolic `HybridDiscoverySystem.discover()` path; the treatment enables/disables LLM proposal generation. The runner does not train or score an independent NN. It selects a valid discovered expression or a training-mean predictor using inner validation. Therefore its primary estimand is the incremental effect of enabling LLM proposals within that symbolic-discovery pipeline, conditional on completion. It cannot estimate NN contribution or LLM–NN complementarity. The earlier statistical-ablation summary must not be described as evidence about an NN-only comparator.

The close-out audit also verifies identical dataset/features/target/train/validation/test hashes across arms for all 370 equation-seed units in each split, and records the shared runner configuration and engine hash. Preserve the distinction between this statistical-ablation architecture and the separate actual LLM–NN Hybrid benchmark used in the random 40/60 component reconstruction.

#### Table reproduction package

For each table row/cell, retain at minimum:
- collection ID, split protocol, seed, equation ID and arm/predictor identity;
- attempted/completed/failed status and explicit failure category;
- raw per-seed result filename and SHA-256;
- aggregate script path, source commit, script SHA-256 and exact command/config;
- workflow run ID, attempt number, artifact ID and artifact digest;
- data/feature/target hashes and ordered outer train, inner fit, validation and test index hashes;
- metric implementation/version and denominator (including matched-pair denominator);
- aggregation/statistical procedure, bootstrap unit, random seed and confidence interval method;
- generated table source path and a machine-readable provenance sidecar.

For the actual LLM–NN component tables, the 40/60 reconstruction report is a retrospective recomputation, not a fresh benchmark. The archived statistical-ablation records cannot be repurposed to reconstruct independent NN or raw LLM predictions: they do not contain those predictions, raw failed LLM candidate text, blend weights or component traces. Future confirmatory runs must persist component-level predictions, routing decisions, weights, validation selection and failure records before aggregation.

#### Release gate

Do not mark the Exp1 tables publication-reproducible until (1) all four split cells have run-pinned manifests and source/config/data identity, (2) every table value is regenerated from raw case-seed records by a versioned script, (3) denominators and failures reconcile to manifests, (4) statistical intervals are independently reproducible, and (5) table sources/sidecars point to exact artifact IDs and code revisions. Until then, label cells as verified, reconstructed, descriptive, or provenance-incomplete rather than presenting a single blanket reproducibility claim.
