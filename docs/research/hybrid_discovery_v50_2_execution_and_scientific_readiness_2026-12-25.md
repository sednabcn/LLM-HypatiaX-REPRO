# HybridDiscoverySystem v50.2 — Execution and Scientific Readiness Assessment

**Assessment date:** 2026-12-25  
**Repository baseline:** `master` at `86cde7cebf6529b8cdff61e7029cffe1b9ae4586`  
**Scope:** Feynman Exp2 / HybridDiscoverySystem v50.2. The separate prospective DeFi Exp2 protocol is discussed only as a design reference.

## Decision

**Operational readiness: conditional GO for a bounded, controlled pilot.**  
**Full 98-equation execution on the newly integrated fitted-model contract: HOLD pending one current-commit end-to-end pilot.**  
**Scientific evaluation / publication-grade claims: NOT READY.**

The repository has a working orchestrated runner, mature artifact validation, and passing software regression gates. However, the last complete 98-equation v50.2 benchmark artifact predates the fitted-model-contract integration now on master. There is not yet a full benchmark result proving that the current merged implementation preserves the earlier results and artifact semantics. In addition, the existing paired historical comparison is partially aligned and source-confounded, and one-seed evidence cannot establish robustness.

This is not a claim that the system cannot run. It is a decision not to treat a fresh full run as scientifically interpretable until the current implementation passes a small end-to-end gate and the comparison protocol is frozen.

## Evidence supporting operational readiness

1. **Full software regression suite:** workflow run [51794322066](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/51794322066), on master commit `86cde7c...`, passed:
   - 2,166 passed, 3 skipped, 0 failed, 12 warnings.
   - HybridDiscovery timeout regressions passed.
   - Non-finite routing and failure-gate regressions passed.
   - Experiment/workflow contract regressions passed.
   - R² policy and recovery evaluator checks passed.
2. **Runner smoke and policy workflows:** the master push workflows at `86cde7c...` passed.
3. **Fitted-model contract integration:** PR #849 was merged into `86cde7c...`; targeted contract, fold-promotion, and Rabi isolated checks passed on its head before merge.
4. **Runner availability:** `.github/workflows/ci_runner_repro.yml` exposes `exp2_feynman_extrap` and related v50.2 diagnostic modes. It defaults to resume enabled and force-rerun disabled; those settings protect prior experiment state and should not be casually overridden.
5. **Existing full-cohort artifact:** run [51568118145](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/51568118145) contains a 98-equation, six-method, 200-sample, seed-42 result. It is a useful baseline artifact, but it ran on commit `59c6d703...`, not the current merged implementation.

## Why a full run is still on hold

### 1. Current-commit benchmark gap

The latest full 98-equation artifact is from `59c6d703...`. Current master is `86cde7c...` and includes the canonical fitted symbolic model contract and worker replay integration. The full suite verifies software behavior but does not prove end-to-end benchmark behavior on all 98 equations after that integration. A bounded pilot on the exact current commit is the missing bridge.

### 2. Historical comparisons are not yet causal

The artifact-only comparison of runs [50367383115](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50367383115) and [51568118145](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/51568118145) found:
- v50.2 scored-success coverage rose from 44/98 to 76/98;
- exact far-target vectors aligned for 92/98 cases;
- among 31 strict paired v50.2 score successes, 10 improved, 15 worsened, and 6 tied.

The source commits differ and six far-target arrays differ. This supports a coverage observation, not causal attribution or uniform improvement.

### 3. Scientific correctness is distinct from predictive fit

Existing diagnostic evidence includes high far-region scores without physical equation recovery. In the Coulomb audit, structural analysis did not find the selected PySR expression to match the expected charge-product and inverse-square relationships. The worker-reported RMSE and authoritative replay RMSE also differed by many orders of magnitude; this remains an evidence/reporting defect to resolve before using worker metrics as scientific outcomes.

### 4. Ablation/intervention isolation needs explicit verification

A previous diagnostic configured `HYPATIAX_NOLLM_ARM=1`, but the method-6 protocol still recorded `llm_called=true`. Therefore that environment variable cannot be treated as proof that the method-6 LLM contribution was disabled. Any causal LLM/no-LLM comparison needs route-level assertions in the artifacts.

### 5. One seed and a small diagnostic cohort do not establish robustness

The 98-equation comparison is seed 42. The three-case gap-verification cohort is a selected diagnostic, not a calibration population. No confidence interval or cross-seed generalization claim should be inferred from these results.

## Required gates before the 98-equation full run

| Gate | Required evidence | Status |
|---|---|---|
| Software regression | Full suite and policy/contract gates pass on the exact frozen commit | **PASS** on `86cde7c...` |
| Current-commit end-to-end pilot | Small predeclared cohort, all six methods, frozen splits, replay and artifact audit on `86cde7c...` | **NOT YET SHOWN** |
| Metric integrity | Recompute metrics from saved prediction/target arrays; reconcile worker vs replay fields | **PARTIAL / OPEN** |
| Route integrity | Verify actual LLM invocation and route for each method/arm; prove ablations do what their labels claim | **OPEN** |
| Baseline comparability | Same commit, equation IDs, seeds, generated arrays, split IDs, evaluator, model IDs, and budgets for paired arms | **OPEN** |
| Scientific adjudication | Symbolic/domain equivalence evaluated separately from predictive generalization | **PARTIAL** |
| Robustness | Predeclared multi-seed or repeated-family design and failure-aware statistics | **OPEN** |
| Reproducibility package | Frozen commit/config/environment, immutable artifacts, hashes, predictions, formulas, failure ledger | **PARTIAL** |

## Recommended execution sequence

1. Freeze the exact master commit and configuration; do not change thresholds, route behavior, candidate selection, or data generation during the validation sequence.
2. Run a **small, predeclared current-commit pilot** using the orchestrated runner. Do not reuse a prior aggregate/checkpoint ID for changed code. Keep the runner's safe resume/force-rerun defaults unless the run manifest explicitly requires otherwise.
3. Validate all six methods and all pilot cases. Independently recompute far-region metrics from saved predictions and targets; require replay contract verification and reconcile any worker/replay discrepancies.
4. Inspect per-case failures, selected formulas, route provenance, LLM-call provenance, and structural/domain-equivalence outcomes. Do not use far/test targets in selection.
5. If the pilot passes, freeze the protocol and paired comparison arms. Run the full cohort only after explicit authorization and with immutable provenance.
6. For scientific evaluation, report family/equation-level paired outcomes, coverage, error distributions, failures/timeouts, symbolic equivalence, runtime/cost, and uncertainty separately. Use a preregistered multi-seed design where robustness is claimed.

## Scientific readiness standard

A scientific evaluation should answer at least three separate questions:

- **Formula recovery:** Is the discovered expression mathematically/domain-equivalent to the source equation under declared assumptions and units?
- **Predictive generalization:** Does the frozen predictor perform on untouched in-domain and far-region data generated under the registered protocol?
- **System reliability:** Are routes, timeouts, replay, metrics, failure states, and artifacts correct and reproducible?

Passing one category does not imply passing the others. A high (R^2) or low NRMSE alone is not proof of equation recovery.

The repository's prospective DeFi protocol explicitly requires source-backed equations, family independence, preregistration, offline dry-run integrity, pilot review, and a separate full-run authorization. That protocol is a useful governance model, but it is not itself a completed approval for the Feynman benchmark.

## Final recommendation

**Do not dispatch the full 98-equation run yet.** First execute and audit a small pilot on the current merged master commit. If it passes the gates above, the system is operationally ready for a controlled full benchmark. Scientific evaluation remains conditional on a frozen, paired, failure-aware protocol and separate symbolic-equivalence adjudication.

No benchmark was dispatched and no production code, thresholds, checkpoints, or experiment artifacts were changed as part of this assessment.
