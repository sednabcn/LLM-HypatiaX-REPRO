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
