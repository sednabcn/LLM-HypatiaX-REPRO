# Scientific evaluation and publication case — HypatiaX

**Status:** initial evidence synthesis; not a final publication sign-off  
**Working branch:** `paper/scientific-evaluation-v1`  
**Scope:** main-paper positioning, Core-15 evidence, LLM contribution, DeFi audit evidence, and publication gates.

## 1. Publication thesis

The defensible thesis is not that HypatiaX is already proven superior to symbolic regression, neural regression, or LLM-based methods. The defensible thesis is:

> Scientific equation discovery should be evaluated as a staged process in which candidate generation, scientific admissibility, completion, interpolation, and extrapolation are measured separately. HypatiaX provides an explicit hybrid architecture and an auditable experimental programme for studying these dimensions; the current evidence is mixed and identifies both promising behaviour and important limits.

This supports an empirical-methods or scientific-machine-learning paper if the manuscript is transparent about the scope of each experiment and does not convert descriptive differences into causal or general superiority claims.

## 2. Evidence ledger: what can be said now

### 2.1 Core-15 five-seed adapter comparison

Source: workflow [47709382247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47709382247), source revision `87d62ee8baa5381fc0feb840edd17f5e4f3f823d`; detailed close-out: [EXP1_CORE15_FIVE_SEED_MANUSCRIPT_CLOSEOUT_2026-12-07.md](reports/EXP1_CORE15_FIVE_SEED_MANUSCRIPT_CLOSEOUT_2026-12-07.md).

- Five seeds: 42, 99, 123, 777, 2024; 15 equations; 200 generated samples per equation; 5% noise; 80/20 train/holdout.
- The hybrid v50_2 adapter's median normalized far error was 19.9%, compared with 190.4% for System 2 Symbolic; its seed-wise median was lower in all five seeds.
- This is descriptive, not conclusive paired evidence: among 55 jointly finite seed-equation cases, Hybrid was lower in 31, System 2 in 18, and six tied. After aggregating repeated seeds within equation, Hybrid was lower on 8 of 13 comparable equations, higher on 3, and tied on 2. The equation-cluster bootstrap interval for the paired median difference includes zero.
- Hybrid v50_2 completion was 61/75 versus 65/75 for System 2, and median runtime was 409.10 s versus 188.27 s.
- The neural network completed 75/75 and was fastest (0.50 s median), but its median normalized far error was 16,139.7%.
- **Critical scope restriction:** this adapter calls v50_2 without an LLM proposal step. It does not test the full LLM-proposal-plus-routing HypatiaX architecture.

Permitted claim: a descriptive signal of lower far-error median for this adapter, qualified by inconclusive paired inference, lower completion, higher runtime, and the absence of an LLM proposal stage.

Not permitted: statistically established superiority, a causal LLM benefit, an overall reliability win, or a controlled speedup.

### 2.2 Core-15 three-arm, four-split matrix

Historical recovery and performance audits:
- [Recovery audit](reports/CORE15_MATRIX_RECOVERY_AUDIT_49038178334.md)
- [Performance audit](reports/CORE15_MATRIX_PERFORMANCE_49038178334.md)
- Manuscript section: [04_core15_five_seed_results.tex](../../paper/exp1/04_core15_five_seed_results.tex)

The current matched campaign is [workflow run 49381716759](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759). Its aggregate artifact (ID 16802993989; SHA-256 25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b) contains all 60 worker result files and 900 equation records. An independent raw-artifact check compared dataset fingerprints for every split × seed × equation and found 300/300 groups identical across all three arms. This campaign therefore permits paired analysis. It is distinct from historical campaign 49038178334, whose separate recovery audit reported 45 mismatches; those historical mismatches must not be attributed to this newer artifact.

Across 300 records per arm, evaluation success was PySR-only 300/300, Hypatia-noLLM 229/300, and Hypatia 248/300. The independent scientific gate passed 283/300, 240/300, and 254/300, respectively. Finite-case median far-OOD R² was 0.99939, 0.99896, and 0.99985. For the LLM toggle, all four split-specific equation-cluster bootstrap intervals for paired far-R² differences include zero; Holm-adjusted p-values across 12 pairwise tests range from 0.1406 to 0.6680 for the LLM/no-LLM contrasts. The campaign does not establish a statistically robust incremental LLM predictive benefit.

The detailed raw-data analysis, split-level tables, status counts, and paired statistics are recorded in [the campaign results report](reports/CORE15_CAMPAIGN_49381716759_SCIENTIFIC_RESULTS.md). The reproducible analysis entry point is scripts/analyze_core15_campaign_artifact.py. The campaign's permanent Git-branch archival step was added after this run and still requires a successful execution before durable repository storage can be claimed.

### 2.3 DeFi LLM-proposal ablation

Source: [03_ablation_evidence.tex](../../tex/03_ablation_evidence.tex) and [DEFI_EXP1_FINAL_SCIENTIFIC_ADJUDICATION_V1_2026-12-06.md](reports/DEFI_EXP1_FINAL_SCIENTIFIC_ADJUDICATION_V1_2026-12-06.md).

The matched Hypatia versus Hypatia-noLLM comparisons report family-clustered confidence intervals that include zero and non-significant tests. Median paired differences are zero in the reported PCA-directed comparisons. Positive point estimates are sensitive to completed-case selection and extreme outcomes.

Permitted claim: the available matched ablation does not establish a statistically significant incremental predictive benefit from enabling LLM proposals under those protocols.

Not permitted: a general statement that LLM proposals improve accuracy, extrapolation, or reliability.

### 2.4 Domain-specific formula audit

Source: [DEFI_EXP1_FINAL_SCIENTIFIC_ADJUDICATION_V1_2026-12-06.md](reports/DEFI_EXP1_FINAL_SCIENTIFIC_ADJUDICATION_V1_2026-12-06.md).

The audit distinguishes strict symbolic matching from source-backed sensitivity analysis and then adjudicates apparent non-equivalences. In the sensitivity adjudication, 281 cases are confirmed formula/target deviations, 35 are domain-equivalent differences, 15 are task-definition ambiguities, and 12 are evaluator false positives (Vega aliases). These are audit classifications, not predictive-performance scores.

Permitted claim: scientific formula validation requires explicit task definitions, source-backed constants, variable domains, and evaluator adjudication; raw symbolic mismatch counts can contain evaluator false positives and benchmark-definition ambiguities.

Not permitted: treating every initial mismatch as a model error or interpreting predictive R-squared as proof of scientific correctness.

## 3. Defensible arguments for publication

1. **A meaningful scientific problem.** Interpolation, symbolic plausibility, scientific validity, and extrapolation are different properties. A paper that measures them separately addresses a real methodological weakness in equation-discovery evaluation.
2. **An explicit system decomposition.** Candidate generation, symbolic search, routing, execution, and validation can be inspected and ablated. The paper should state exactly which experiment exercises which components.
3. **Failure-aware reporting.** Fixed denominators, completion rates, non-finite outputs, catastrophic outcomes, and unavailable evaluations prevent successful-case summaries from hiding operational or scientific failure.
4. **Negative results are informative.** Non-significant LLM ablations and invalid paired matrices are not evidence of success, but they are valuable evidence about where attribution and reproducibility fail.
5. **Auditability is a contribution only when operationalized.** Run IDs, immutable configurations, dataset fingerprints, output checksums, worker manifests, and reproducible analysis scripts make the claims inspectable. A successful CI suite is software-quality evidence, not a substitute for scientific replication.

The paper should be positioned as a transparent framework and empirical evaluation with qualified results, not as a demonstrated universal winner.

## 4. Claim-strength policy for the manuscript

| Evidence class | Language to use | Language to avoid |
|---|---|---|
| Directly measured, complete, validated | “We observed…” / “In this benchmark…” | “Always…” / “Generally…” |
| Descriptive conditional summaries | “The median among completed/finite cases was…” | “Outperformed” without denominator and paired analysis |
| Inconclusive inferential result | “The interval includes zero; evidence is inconclusive.” | “Trend proves improvement” |
| Matched dataset fingerprints | “Paired analysis is permitted; inference remains uncertain.” | “Causal benefit” without an appropriate confirmatory design |
| Historical adapter omits LLM stage | “v50_2 adapter result.” | “Full LLM-enabled HypatiaX result.” |
| Scientific gate / formula audit | “Passed the specified gate” / “source-adjudicated equivalent” | “Scientifically correct” without domain and source qualifications |
| Workflow completion | “All expected workers/artifacts were collected.” | “All candidates succeeded” or “the science is validated” |

## 5. Statistical analysis plan required before final claims

1. Define the independent sampling unit. For Core-15, equation family is the primary cluster; seeds are repeated stochastic replications within equation, not independent scientific families.
2. Keep random and PCA splits separate. Keep 80/20 and 40/60 separate. Do not pool incompatible split estimands.
3. Preserve fixed denominators for completion, gate passage, and OOD status. Report metric distributions conditional on completion only alongside those denominators.
4. Use paired comparisons only when dataset identity is verified across arms for every included equation, split, and seed. If identity fails, retain arm-specific summaries and stop paired inference.
5. Report equation-cluster bootstrap intervals and pre-specified paired tests. State multiplicity correction, tie tolerance, missingness policy, and effect-size estimand.
6. Treat non-finite, catastrophic, invalid, and unavailable outcomes as explicit categories. Do not replace them with zero or silently drop them.
7. Report normalized error for cross-equation comparisons; raw RMSE may be supplementary because target units and scales differ.
8. Treat runtime as a separate outcome. A speed claim requires matched compute budgets, retry policy, hardware, caching, and execution boundaries.
9. Separate candidate scientific-gate passage from downstream evaluation completion and predictive accuracy.
10. Freeze analysis code and the protocol before examining any new confirmatory results.

## 6. Publication blockers and required gates

### Gate A — data identity and campaign integrity
- Confirm the exact 12-child manifest and all 60 seed-worker outputs.
- Verify each worker's run, commit, config, seed, split, arm, dataset fingerprints, and output hashes.
- Preserve the successful 300/300 fingerprint comparison and independently rerun it from the archived raw artifact.
- Keep the historical 45/300 mismatch audit distinct from the newer matched campaign.
- Store the validated raw outputs, merged outputs, child manifest, validation report, and checksums in a permanent repository branch. The archival workflow change is committed, but a successful archival run and branch inspection are still required.

### Gate B — scientific analysis
- Recompute all tables directly from immutable raw artifacts using versioned analysis scripts.
- Generate split-stratified summaries, fixed-denominator completion/gate/OOD tables, equation-clustered uncertainty, and failure taxonomy.
- Verify that the reported tables can be regenerated byte-for-byte or within declared numeric tolerances.
- Reconcile the new four-way campaign with historical Core-15 experiments without overwriting or pooling historical records.
- Treat the present paired tests as exploratory because the analysis was not preregistered; confirm the LLM-toggle estimand on additional independent equation families.

### Gate C — manuscript integrity
- Ensure every table and figure identifies its benchmark, split, seed set, run ID, source revision, and denominator.
- Clearly distinguish the v50_2 adapter from LLM-enabled Hypatia.
- Include the DeFi ablation's inconclusive result and the current Core-15 paired analysis, including the nonsignificant adjusted tests.
- Remove unsupported theorem/proposition language unless a formal statement and proof are supplied. Empirical regularities must be called findings, not theorems.
- Complete related work with accurate citations and compare methods under like-for-like estimands.
- Build the LaTeX paper and supplements from a clean checkout; check all figures, references, labels, and table sources.

### Gate D — external reproducibility
- Publish code, protocol/configuration, environment lock, raw or appropriately licensed result artifacts, analysis scripts, and a manifest with hashes.
- State model/provider identity and inference settings where applicable, while documenting any unavailable historical metadata.
- Provide a one-command or documented reproducibility path and distinguish deterministic from stochastic stages.

## 7. Immediate next work

1. Re-run scripts/analyze_core15_campaign_artifact.py against the exact downloaded artifact and compare generated CSVs with the committed result tables.
2. Inspect the manuscript compilation and bibliography on a clean checkout; no paper build has yet been verified on this working branch.
3. Extend the confirmatory study to additional independent equation families with a preregistered primary LLM-toggle estimand and harmonized compute budgets.
4. Keep this working draft separate from `master` until the author reviews the publication positioning and evidence gates.

## 8. Current software-check status

The repository test workflows for commit `177cade03259fa3c143dd5a0db326f81daf1aaf4` completed successfully:
- [Full test suite and experiment/workflow contract jobs](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49383038735)
- [Offline smoke tests](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49383038765)

These results support software/workflow confidence only. They do not validate the scientific hypotheses, dataset pairing, or publication claims.
