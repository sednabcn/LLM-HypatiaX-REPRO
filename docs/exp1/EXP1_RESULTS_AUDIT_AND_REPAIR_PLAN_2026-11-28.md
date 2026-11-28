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
