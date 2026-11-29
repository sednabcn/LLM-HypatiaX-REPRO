# Exp1 Results Audit and Repair Plan

**Date:** 2026-11-28  
**Repository:** sednabcn/LLM-HypatiaX-REPRO  
**Scope:** exp1, exp1_pca, exp1b, exp1b_pca, exp1_seeds, exp1_4060_seeds, exp1_ablation_seeds.

> Retrospective audit and repair plan. No new benchmark, API/provider call, Julia/PySR discovery, or costly experiment was launched for this report. The currently running exp1_ablation_seeds workflow is a hold point; its final outcome is not yet assessed.

## Executive conclusions

- Random 40/60 has substantially higher mean hybrid held-out predictive R² than PCA-directed 40/60 in the available five-seed summaries.
- PCA is heterogeneous: 35/365 finite scores are at or above R²=0.999999, while the reported mean of seed-level hybrid means is 0.0832. The near-perfect subset does not establish better generalisation.
- The portfolio result is promising but narrow. Two seeds recover the expected two-asset portfolio standard-deviation structure with far-OOD R²=1.0, but other seeds are poor or catastrophic.
- The historical Core-15 exp1_ablation_seeds collection is not safely aggregatable across all five seeds: seed 777 has a different source revision and benchmark-script hash.
- Predictive R², symbolic equivalence, physical validity, and successful execution are separate endpoints. No current result set alone justifies broad symbolic-recovery superiority over PySR.

## 1. Experiment inventory

| Collection | Scope / protocol | Evidence status |
|---|---|---|
| exp1 | Full DeFi baseline; feature-directed 40/60; pinned seed-42 artifact | Historical baseline, not a five-seed estimate |
| exp1_pca | PCA-directed DeFi 40/60; latest five-seed manifest reports 370 records | Adjacent 51/74 summary is stale (2026-09-19); regenerate |
| exp1b | Portfolio-focused variance task; five-seed sweep | Narrow one-family pilot |
| exp1b_pca | PCA-directed DeFi 40/60; five seeds, 370 records, 365 finite hybrid scores | Aggregate available; one constant-target case per seed undefined |
| exp1_seeds | No canonical artifact collection identified under this exact name | Resolve identity before citing |
| exp1_4060_seeds | Random DeFi 40/60; five seeds, 370 records | Strongest broad predictive comparison set |
| exp1_ablation_seeds | Core-15; 15 equation families × 5 seeds × 3 arms | Historical manifest rejects full aggregation |

Feature-directed, random, and PCA-directed splits are different experimental conditions and must not be pooled into one leaderboard.

## 2. DeFi random 40/60 versus PCA 40/60

Random 40/60 has 370/370 finite hybrid held-out R² values. Approximate seed means reconstructed from rounded logs: seed 42 0.8535; 99 0.8153; 123 0.7946; 777 0.8681; 2024 0.7497; approximate mean 0.8162. Recompute from raw records before publication.

PCA 40/60 has 365 finite scores (73 per seed); one case per seed has undefined R² because the target is constant. Reported mean of five seed-level means is 0.0832 (SD 0.0162). Thirty-five of 365 finite scores meet R² ≥ 0.999999. This is a heterogeneous distribution, not evidence of better typical performance.

**Conclusion:** random 40/60 is descriptively stronger on average hybrid held-out prediction. PCA is a distinct and difficult split condition. Recompute both collections from raw records using one analysis script and identical metric definitions.

**Routing qualification:** many final DeFi predictions use fallback, neural, or ensemble routes. High hybrid R² does not prove that the LLM-generated formula was correct or selected. Report routed-predictor metrics separately from formula-quality metrics.

## 3. Portfolio-only exp1b

Saved far-OOD R², PySR-only / Hypatia:

| Seed | PySR-only | Hypatia |
|---:|---:|---:|
| 42 | -21.004 | -0.023 |
| 99 | -1.226 | -15.191 |
| 123 | -18.651 | -18.090 |
| 777 | -0.438 | 1.000 |
| 2024 | -118.448 | 1.000 |

Hypatia is better in four of five paired seeds, but three Hypatia outcomes remain poor. Seeds 777 and 2024 recover the expected structure:
\[
\sigma_p = \sqrt{s_1^2 + 2\rho s_1s_2 + s_2^2}
\]
This is proof-of-feasibility on one known equation family, not reliable recovery across a domain.

**Repair:** expand to independently defined portfolio families: multi-asset variance, covariance/correlation, return-risk relationships, and constrained formulations. Define ground truth, assumptions, units, variable maps, and valid domains before discovery. Compare PySR-only, Hypatia, and Hypatia-noLLM under identical splits, seeds, and budgets.

## 4. Core-15 ablation and provenance

Current historical exp1_ablation_seeds has 75 equation-seed units per arm. Descriptive saved-file counts:

| Arm | Successful | Failed | Successful-case median test R² |
|---|---:|---:|---:|
| PySR-only | 75/75 | 0 | 0.99693 |
| Hypatia | 58/75 | 17 | 0.99700 |
| Hypatia-noLLM | 63/75 | 12 | 0.99708 |

Medians exclude failures and are not failure-adjusted comparisons.

The historical manifest rejects complete aggregation. Seeds 42, 99, 123, and 2024 share source revision 5a196c3e4ed04a744416b9154d3920d12ce6ab1e and benchmark hash cf697d2aa07f42c76f91f48f58684b4df0692302de5544b8fd54ee9ab6d3163d. Historical seed 777 has source revision 1bb4c9d7ccf4813b10014fc85a67b4a28d8f18c4 and benchmark hash 5a5eae79a57eeee3d0fcfd01f2dcf48fb2bfe5c924560db1a278891491fa0d70.

**Repair:** preserve historical artifacts. Finish the current workflow and inspect its terminal state and all shard provenance. For a clean confirmatory collection, create a new versioned dataset with all five seeds pinned to one immutable source commit, one benchmark-script SHA, one search profile, and identical configuration. Do not rerun only seed 777 or mix old and new seeds.

## 5. Symbolic-recovery endpoint

Prediction R², exact symbolic equivalence, domain-restricted equivalence, physical validity, and execution success are distinct. High R² is not exact symbolic recovery. A record lacking adequate ground truth or variable mapping is **not assessable**, not automatically a failure.

A separate source-backed DeFi formula audit reports 510 strictly equivalent, 218 not equivalent, and 12 not assessable out of 740. Another 40/60 investigation notes missing formula_context.ground_truth_expression in historical records. Reconcile by record ID before presenting these as one unified assessment.

## 6. Repair plan — work packages 1–8

1. **Freeze and inventory evidence.** Record run ID, artifact path, seed, source revision, benchmark-script SHA, split protocol, profile, data version, and configuration. Mark historical artifacts read-only.
2. **Resolve exp1_seeds identity.** Locate exact run, manifest, and output path. Document canonical collection or state explicitly that no artifact exists.
3. **Rebuild exp1_pca metrics.** Generate a versioned summary from latest five-seed raw records; include per-seed distributions, finite/undefined counts, median, spread, and coverage.
4. **Recompute random/PCA 40/60.** Use one analysis script and definitions; publish per-seed results, paired seed-case differences, failure/undefined counts, and route usage. Keep protocols separate.
5. **Repair Core-15 provenance via clean v2.** Wait for current workflow; validate all five seeds' source SHA, benchmark SHA, profile, overrides, configuration, and split identity. Require strict manifest equality.
6. **Expand portfolio benchmark.** Add multiple independently specified equation families with ground truth, variable maps, dimensions, assumptions, and valid domains. Validate offline before API calls.
7. **Establish symbolic adjudication.** Define exact, domain-equivalent, non-equivalent, and not-assessable outcomes. Audit ground-truth coverage; report symbolic and prediction metrics separately.
8. **Run matched confirmatory experiments.** Only after 1–7 pass, compare PySR-only, Hypatia, and Hypatia-noLLM on identical data, seeds, splits, and comparable budgets. Include failures, uncertainty, far-OOD behavior, immutable provenance. Obtain explicit approval before provider/API runs.

## 7. Hold point: current workflow 46172896519

During repository inspection, master contained commit fb1b59b9d56a3d55a4a3ac738b9308b3307753e4, titled “ci: exp1_ablation shard2 results (10 file(s)) — run 46172896519 — 2026-11-28T19:44:33Z”. This confirms at least one shard emitted artifacts; it does **not** prove workflow completion.

The inspected shard-2 commit includes a seed-123 provenance record with source revision a0a437d7708bbcb61cfbafb8bc772bebc72b74c9 and benchmark hash 2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e. These differ from the older historical manifest values. Because this is a new in-progress run and other shard records may still arrive, this observation is preliminary, not a final cross-seed verdict.

After completion: confirm conclusion/time; all shard/job states; five-seed coverage and common github_run_id; source revision, script SHA, profile, overrides, configuration and split/data identity; final manifest and strict gatherer acceptance. If provenance differs, preserve everything and diagnose before deciding whether a new run is justified.

Until then: **“Run 46172896519 has emitted partial shard artifacts; final completion and cross-seed provenance validation are pending.”**

## 8. Publication-safe conclusions

**Supported:** random 40/60 has stronger average hybrid held-out predictive performance than PCA-directed 40/60 in available summaries. Selected portfolio seeds recover a known two-asset variance expression. Core-15 successful-case test scores are high, but evaluation failures and far-OOD instability remain material.

**Not established:** PCA improves generalisation; Hypatia reliably beats PySR across Core-15; enabling the LLM consistently improves over noLLM; or hybrid predictive scores prove symbolic formula recovery.

Suggested wording:

> Predictive performance is sensitive to the split protocol. Random 40/60 outperforms PCA-directed 40/60 on average hybrid held-out prediction in the available summaries, while PCA exhibits a heterogeneous distribution with a small near-perfect subset. Portfolio experiments demonstrate recovery feasibility on selected seeds but not consistent reliability. Core-15 multi-seed aggregation is currently limited by provenance inconsistency and should be repeated under a pinned protocol. Symbolic-recovery superiority remains an open empirical question requiring matched, ground-truth-based evaluation.

## Sources / audit trail

- Repository: https://github.com/sednabcn/LLM-HypatiaX-REPRO
- Random 40/60 summary: hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060/exp1_4060_seeds_summary.json
- PCA summary and pooled report: hypatiax/data/results/comparison_results/noise-noiseless/15_pca/exp1b_pca_summary.json; hypatiax/data/results/comparison_results/noise-noiseless/15_pca/hypatiax_defi_benchmark_pca_pooled_seed_report.json
- Portfolio sweep: hypatiax/data/results/comparison_results/noise-noiseless/15/portfolio_variance_seed_sweep.json
- Core-15 manifest: hypatiax/data/results/ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json
- Related reports: docs/reports/exp1_ablation_five_seed_deep_investigation.md; research/reports/defi-pca-vs-random-4060-performance-2026-11-27.md

**Limitations:** random 40/60 means are approximate reconstructions from rounded logs. Latest exp1_pca summary is stale. Current ablation workflow was not complete at report time. Recompute headline metrics from immutable raw records before publication.


---

# Addendum — completed five-seed Core-15 results and publication readiness

**Updated:** 2026-11-29  
**This addendum supersedes the provisional Core-15 status and historical counts in Sections 4 and 7 above.** The earlier text remains as a dated record of what was known when the first audit was written.

## A. Correct five-seed run: provenance gate passed

The relevant run is **[workflow 46172874606](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606)**, whose gather job and PCA gate completed successfully. Its manifest was committed at 2026-11-28T21:44:01Z.

The manifest `hypatiax/data/results/ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json` reports:

- `all_complete: true`
- `cross_seed_problems: []`
- Seeds: 42, 99, 123, 777, 2024
- 15 equation families and the three expected arms: `pysr_only`, `hypatia`, `hypatia_nollm`
- All five seeds use source revision `a0a437d7708bbcb61cfbafb8bc772bebc72b74c9`
- All five use benchmark-script SHA-256 `2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e`
- All five use `search_profile=baseline`, with empty overrides for Kinetic Energy, Gravitational Force, and Ideal Gas Law
- Engine version 5.4, populations 30, niterations 1000, model `claude-sonnet-4-6`; clean tracked/untracked worktree state is recorded in each provenance file.

Per-seed worker run IDs recorded in the manifest are: seed 42 `46172892200`; seed 99 `46172894417`; seed 123 `46172896519`; seed 777 `46172898559`; seed 2024 `46172900582`.

**Interpretation:** the old seed-777 source/script mismatch is resolved for this new five-seed collection. The earlier run `46172896519` is the seed-123 worker inside this collection, not the five-seed gather workflow itself. The separate five-shard run with the same numeric ID discussed in the prior status note should not be mistaken for the gather workflow. The authoritative five-seed manifest is the one generated by workflow `46172874606`.

## B. Recomputed outcome counts from the five raw result JSONs

I re-read the five per-seed `exp1_ablation_results.json` files and recomputed evaluation success, test R², far-OOD catastrophic flags, and candidate-contract eligibility across all 75 equation-seed units per arm.

### Overall arm-level summary

| Arm | Evaluation successes | Evaluation failures | Success rate | Successful-case median test R² | Successful-case mean test R² | Far-OOD catastrophic flags | Candidate contract eligible |
|---|---:|---:|---:|---:|---:|---:|---:|
| PySR-only | 75/75 | 0/75 | 100.0% | 0.99686 | 0.98271 | 5 | 59/75 |
| Hypatia | 57/75 | 18/75 | 76.0% | 0.99704 | 0.91490 | 2 | 59/75 |
| Hypatia-noLLM | 61/75 | 14/75 | 81.3% | 0.99724 | 0.99653 | 0 | 65/75 |

The means and medians in this table are calculated only over successful evaluations. They are **not** failure-adjusted. A failed evaluation is not assigned an artificial R² of zero; instead, failure rate is shown separately and retained in the denominator. The Hypatia mean is strongly affected by a very poor successful-case test result in seed 777 (test R² = -3.2709).

“Candidate contract eligible” is the stored scientific/physical candidate-screen result. It is **not** an exact-symbolic-equivalence rate and must not be described as such.

### Per-seed evaluation reliability and predictive fit

Each cell below is successful evaluations / 15. Test R² mean and median are calculated over successful cases only.

| Seed | PySR-only success; mean / median R² | Hypatia success; mean / median R² | Hypatia-noLLM success; mean / median R² |
|---:|---|---|---|
| 42 | 15/15; 0.98250 / 0.99659 | 11/15; 0.99120 / 0.99722 | 12/15; 0.99500 / 0.99728 |
| 99 | 15/15; 0.96533 / 0.99685 | 12/15; 0.97206 / 0.99689 | 12/15; 0.99667 / 0.99698 |
| 123 | 15/15; 0.98840 / 0.99704 | 12/15; 0.99318 / 0.99716 | 13/15; 0.99727 / 0.99740 |
| 777 | 15/15; 0.98911 / 0.99709 | 11/15; 0.60959 / 0.99733 | 12/15; 0.99743 / 0.99759 |
| 2024 | 15/15; 0.98820 / 0.99672 | 11/15; 0.99618 / 0.99693 | 12/15; 0.99619 / 0.99693 |

The successful-case medians are all high and close together. They hide substantial differences in evaluation reliability and in the lower tail of the test-R² distribution. Seed 777 Hypatia is a particularly clear example: median 0.99733 but mean 0.60959 because of one very poor successful-case result. Report both distributional summaries and failure rates.

### Which equation families account for the failures?

| Equation family | PySR-only failures | Hypatia failures | Hypatia-noLLM failures |
|---|---:|---:|---:|
| Arrhenius | 0/5 | 4/5 | 4/5 |
| Henderson–Hasselbalch | 0/5 | 5/5 | 0/5 |
| Ideal Gas Law | 0/5 | 4/5 | 0/5 |
| Gravitational Force | 0/5 | 0/5 | 5/5 |
| Impermanent Loss | 0/5 | 5/5 | 5/5 |
| All other 10 families | 0/50 | 0/50 | 0/50 |

The Hypatia failures are predominantly recorded as “no credible candidate” / formula `N/A`. Hypatia-noLLM fails all five Gravitational Force cases: four contain predictor-build/SymPy parse errors where diagnostic text such as `[X-normalised: ...]` appears in the expression being parsed; one returns `N/A`. It also fails all five Impermanent Loss cases and four Arrhenius cases. These are real end-to-end evaluation failures and remain in the denominator, even where a failure appears to be a pipeline/parser defect rather than a bad scientific equation.

### Far-OOD behavior

The saved raw status flags mark five PySR-only cases as catastrophic, two Hypatia cases as catastrophic, and no Hypatia-noLLM cases as catastrophic. The PySR catastrophic cases are Arrhenius (seeds 42, 123, 777) and Michaelis–Menten (seeds 99, 777). The Hypatia catastrophic cases are Impermanent Loss (seeds 123 and 2024). The Hypatia seed-777 Price Impact far-OOD result is also extremely poor (R² = -63.1053) in the per-seed LLM-contribution table, even though it is not counted in the result JSON's categorical catastrophic count; retain the raw metric rather than relying only on a binary flag.

A zero catastrophic-flag count for Hypatia-noLLM does not mean zero risk: 14 evaluation failures have no valid far-OOD result, including all five Gravitational Force and all five Impermanent Loss cases. Missing far-OOD outcomes must be shown separately from finite, non-catastrophic outcomes.

## C. Does the LLM improve the result?

The Hypatia arm recorded an LLM call for all 75 equation-seed units. That establishes exposure to the LLM, not causal benefit.

For the direct Hypatia versus Hypatia-noLLM evaluation-status comparison across matched equation-seed units:

- Both arms succeeded: 52
- Hypatia succeeded and noLLM failed: 5
- noLLM succeeded and Hypatia failed: 9
- Both failed: 9

Thus, the noLLM arm has four more successful evaluations overall (61 versus 57). Among the 52 both-success cases, the median paired test-R² difference is zero. This is not evidence of a Hypatia advantage.

The saved per-seed LLM-contribution tests compare far-OOD scores on only 9–10 equation families per seed, with a tie tolerance of 0.01 and Holm correction across three pairwise comparisons. The Hypatia-versus-noLLM Holm-adjusted one-sided Wilcoxon p-values are 0.75, 1.00, 0.75, 1.00, and 1.00 for seeds 42, 99, 123, 777, and 2024, respectively. None is statistically significant. The analysis is small and highly tied; it should be reported as no detected difference, not proof of equivalence.

**Conclusion on LLM contribution:** this run does not show that enabling the LLM improves evaluation reliability, held-out prediction, or far-OOD performance over the noLLM arm. The noLLM arm has fewer evaluation failures and a higher successful-case mean test R². This is a descriptive finding for this benchmark and budget, not a universal claim that LLMs cannot help.

## D. Updated Core-15 scientific verdict

1. **Provenance is now adequate for a five-seed descriptive comparison.** The manifest confirms all five seeds, common source/script hashes, common baseline profile, and no cross-seed problems.
2. **PySR-only has the highest evaluation completion rate:** 75/75, compared with 57/75 Hypatia and 61/75 Hypatia-noLLM.
3. **Successful-case test medians are similar and high**, but these medians omit failed evaluations and conceal poor lower-tail results. They cannot establish a method winner alone.
4. **Hypatia does not demonstrate an LLM benefit.** Its success count is lower than noLLM, paired median test-R² difference is zero among both-success cases, and the small far-OOD tests are nonsignificant after correction.
5. **Far-OOD remains a major differentiator and needs careful accounting.** PySR has more categorical catastrophic flags, but Hypatia-noLLM has substantial missing far-OOD coverage due to evaluation failures. Do not rank arms from catastrophic counts alone.
6. **Exact symbolic recovery remains unadjudicated by these counts.** Candidate-contract eligibility is not a ground-truth equivalence test. A formula-level audit with explicit ground truth, variable mapping, and equivalence policy is still required for any symbolic-recovery claim.

A defensible Core-15 statement is:

> Under the completed, provenance-matched five-seed Core-15 protocol, PySR-only completed all 75 evaluations, while Hypatia and Hypatia-noLLM completed 57 and 61, respectively. Successful-case test-R² medians were similar and high, but failures and far-OOD outcomes materially changed the interpretation. The present results do not demonstrate a consistent benefit from enabling the LLM, and they do not establish exact symbolic-recovery superiority.

## E. Minimum publication conditions for Exp1 results

There is no universal rule that a paper must use exactly five seeds or reach a particular R². The minimum depends on the claim. A single carefully documented run can support a narrow case-study description; a claim of comparative method superiority requires replicated, paired evidence and uncertainty estimates. Five seeds are a useful practical replication level for a stochastic system, but five seeds do not create five independent equation families.

For a defensible Exp1 paper, the minimum conditions are:

1. **Define a bounded research question and primary endpoint.** State whether the paper is about predictive generalisation, symbolic equation recovery, the value of the LLM, or the end-to-end routed system. Do not switch the primary endpoint after inspecting results.
2. **Freeze the experimental protocol.** Publish exact benchmark version, equation list, variable mappings, units, assumptions, train/validation/test and OOD split rules, seeds, preprocessing, search profile, hyperparameters, stopping rules, and compute/API budgets. Feature-directed, random, and PCA splits are separate conditions.
3. **Demonstrate no leakage.** The test and far-OOD sets must not be used for fitting, model selection, prompt tuning, threshold selection, or choosing among candidate equations. Document any row-index fallback and the realized sample counts.
4. **Use matched baselines for comparative claims.** PySR-only, Hypatia, and Hypatia-noLLM must receive the same task data, split, seed, and comparable compute budgets. If budgets cannot be equal, report them and avoid attributing gains solely to the algorithm or LLM.
5. **Retain all attempted cases in the accounting.** Report successes, failures, timeouts, invalid formulas, undefined metrics, missing far-OOD results, and fallbacks. Give denominators and reasons. Never calculate the headline success rate only over successful runs.
6. **Report distributions and uncertainty.** Give per-seed and per-equation-family results, means and medians, dispersion or confidence intervals, paired differences, and multiplicity correction where several comparisons are tested. Treat equation family as the primary scientific unit; seeds are repeated runs nested within a family.
7. **Separate prediction from symbolic correctness.** For a symbolic-recovery claim, provide ground-truth expressions and documented variable mappings. Predefine exact equivalence, justified domain-restricted equivalence, non-equivalence, and not-assessable outcomes. Check required variables, dimensions/units, signs, exponents, and valid domains. Do not infer symbolic recovery from high R² or candidate-screen eligibility.
8. **Explain the deployed system being measured.** If final predictions can come from a neural model, ensemble, fallback, or trust gate, report route frequencies and evaluate the selected predictor separately from the generated symbolic formula.
9. **Make the run reproducible.** Archive immutable raw outputs, source commit, benchmark-script SHA, configuration, environment/dependency versions, model/provider identifier, prompts or prompt-template version, API settings, seeds, logs, runtime, and analysis scripts. The manifest should validate all seeds under one protocol.
10. **Make the evidence inspectable.** Release or provide access to the benchmark definitions, analysis code, raw per-case outputs, and a report that can be regenerated. CI passing validates software contracts; it does not prove empirical superiority.
11. **State limitations and scope honestly.** Separate exploratory pilot findings from confirmatory findings. Report null results and failures. Avoid generalising from one equation family or one split protocol to all DeFi or scientific equations.

### Minimum status of the current Exp1 package

- **Core-15 provenance:** pass for the new five-seed manifest.
- **Core-15 descriptive evaluation:** available and recomputed above; publication should include the failure and far-OOD breakdowns.
- **Core-15 symbolic correctness:** still needs record-level ground-truth adjudication.
- **Random versus PCA DeFi prediction:** promising descriptive comparison, but recompute headline metrics from raw records with one analysis script and provide uncertainty/paired analysis before a comparative claim.
- **Latest exp1_pca:** regenerate its stale adjacent summary from the latest raw five-seed records.
- **exp1 baseline:** can be described as a pinned single-seed feature-directed baseline, not as a multi-seed estimate.
- **exp1_seeds:** exact canonical identity still needs to be resolved before citation.
- **Portfolio exp1b:** report as a narrow one-family pilot unless the benchmark is expanded.
- **Overall superiority claim:** not currently supported. A narrower paper on the observed split sensitivity and failure-aware results is more defensible than a broad claim that HypatiaX outperforms PySR.

## F. Updated artifact references

- Five-seed gather workflow: https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606
- Five-seed manifest: https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json
- Seed 42 results: https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/ablation/exp1_ablation/exp1_ablation_results.json
- Seed 99 results: https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/ablation/exp1_ablation_seed99/exp1_ablation_results.json
- Seed 123 results: https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/ablation/exp1_ablation_seed123/exp1_ablation_results.json
- Seed 777 results: https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/ablation/exp1_ablation_seed777/exp1_ablation_results.json
- Seed 2024 results: https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/ablation/exp1_ablation_seed2024/exp1_ablation_results.json

**No new benchmark, rerun, or API/provider call was launched for this update.**
