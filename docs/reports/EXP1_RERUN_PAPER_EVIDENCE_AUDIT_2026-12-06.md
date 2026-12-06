# Exp1 rerun and manuscript evidence audit

**Audit date:** 2026-12-06  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Purpose:** reusable execution and evidence register for the Exp1 reruns, performance evaluation, component-attribution analysis, and manuscript table/section updates.

## Executive decision

Do not launch an indiscriminate rerun of every Exp1 condition. Preserve validated historical artifacts and rerun only where the intended paper evidence is not cleanly reproducible or the source/provenance/summary contract is unresolved.

| Experiment | Current evidence | Required action before paper freeze |
|---|---|---|
| `exp1b_pca` (PCA 40/60) | Fresh workflow run `47687021266`; all five seeds (42, 99, 123, 777, 2024) passed validation with 74 records each. Summary: 370 total, 360 scored, 10 undefined, 195 passes. | The record-count and denominator discrepancy is resolved for this run. Preserve the run-pinned artifacts/provenance and update the paper table to report all-record and finite-metric denominators separately. |
| `exp1_five` (Core-15 five-system) | Dispatch `47692189512` explicitly requested five seeds but the plan assigned five domain tasks to one worker; the worker environment defaults `PYSR_SEED=42`. The workflow does not implement five-seed fan-out for this experiment. | Treat this dispatch as a single-seed/invalid multi-seed attempt. Fix the workflow to create one isolated worker/output/provenance set per seed, each running all 15 equations, then rerun and validate 5 × 15 × 5 method records. |
| `exp1_hypatiax_stats_defi` | Archived 40/60 and 80/20 three-arm runs are complete and validated at source revision `3903fbd92e861a80018aacd3b163e2fdbb94d962`. | Freshly rerun both split protocols if the paper is to report current-code confirmation. Follow the documented smoke gate and A/B/C/D resumable full-run procedure. Keep the archived runs as historical comparators. |
| Random 40/60 component reconstruction | Read-only reconstruction of saved NN, LLM-formula, and selected-hybrid outputs; no fits, LLM calls, or benchmark reruns. | No model rerun is required for this reconstruction. Keep its scope restricted to the random 40/60 collection. |

## Executable rerun commands

The exact GitHub CLI dispatch, monitoring, recovery, and post-run validation commands are maintained in the [Exp1 rerun GitHub CLI runbook](./EXP1_RERUN_GH_COMMANDS_2026-12-06.md). Use that runbook against the reviewed `master` revision; it reflects the actual `ci_runner_repro.yml` workflow inputs.

## Reusable repository documents

These documents are inputs to this audit; preserve their scopes and do not overwrite their historical evidence.

1. [Fresh rerun readiness register](../FRESH_RERUN_READINESS.md) — general preflight, smoke, clean-output, and acceptance-gate policy.
2. [Exp1 provenance matrix](../exp1/EXP1_PROVENANCE_MATRIX_2026-11-29.md) — experiment identity, seed, split, workflow, source-revision and configuration gaps.
3. [DeFi statistical-ablation protocol](../experiments/exp1_hypatiax_stats_defi_ablation.md) — three-arm estimand, matched data/split contract, workflow inputs, and A/B/C/D resumable run procedure.
4. [DeFi D0 artifact provenance close-out](./DEFI_HYBRID_D0_ARTIFACT_PROVENANCE_CLOSEOUT_2026-12-04.md) — archived 40/60 and 80/20 artifact integrity, arm semantics, completion, and failure accounting.
5. [74-equation evidence matrix](./hypatiax_74_equation_evidence_matrix.md) — equation-level matched comparisons, exact sign-flip inference, multiplicity, and coverage limitations.
6. [Saved DeFi 40/60 symbolic audit](../../research/reports/defi-4060-saved-results-audit.md) — separate symbolic-equivalence audit; it does not recompute benchmark predictions.

## Experiment-specific audit findings

### 1. PCA 40/60 — `exp1b_pca`

The canonical runner script `scripts/ci/run_exp1b_pca.sh` runs all 74 DeFi cases for seeds 42, 99, 123, 777, and 2024. It stages each seed in an isolated directory, validates each output against the canonical 74-case catalogue and PCA split metadata, finalizes a pooled summary, and only then promotes the staged files.

The current validator, `scripts/ci/exp1b_pca_seed_outputs.py`, distinguishes:
- `validated_case_records`: all 370 expected task--seed records;
- `n_scored`: records with a finite, accepted Hybrid test R²;
- `n_undefined`: records without such a score;
- `solve_rate`: threshold passes divided by all 370 records;
- `finite_metric_solve_rate`: threshold passes divided by finite scored records.

A fresh PCA rerun (GitHub Actions workflow run `47687021266`, reported by the operator) has now passed validation for all five seed files: 42, 99, 123, 777, and 2024 each contain 74 records. The resulting summary is `n_pass=195`, `n_total=370`, `n_scored=360`, and `n_undefined=10`; `solve_rate=0.5270270270` (195/370), `finite_metric_solve_rate=0.5416666667` (195/360), and `metric_coverage=0.9729729730` (360/370). Thus the denominator discrepancy is resolved for this rerun: 370 is the total record count, while 360 is the finite-scored count. The ten undefined metrics remain explicitly accounted for. These values supersede the older 365-finite/5-undefined paper figures for this run; do not mix them with the historical summary.

**Evidence handling:** retain the five raw seed files, regenerated summary, workflow logs, source revision, script/config/data identity, and output hashes alongside run ID `47687021266`. The five 74-record validations establish record completeness; they do not alone establish predictive superiority or remove the transductive nature of the PCA-directed split.

The split is PCA-directed 40/60 and transductive: PCA is fit on raw feature rows to order the outer split; it is not a strict inductive unseen-feature evaluation. Do not describe it otherwise.

### 2. Core-15 five-system — `exp1_five`

The current `provenance_map_exp1_five.json` records:
- `seed: 42`;
- `source_revision: 1d6cf44052b9739f045120b4d5507f6f0f25e25f`;
- `git_dirty: true`;
- five systems evaluated over the Core-15 collection.

The experiment implementation imports five method classes: Pure LLM, Neural Network, System 3 LLM+Fallback, System 2 Symbolic, and Hybrid v50_2. The source docstring explicitly warns that Hybrid v50_2 is not the same condition as the LLM-enabled `hypatia` arm in `exp1_ablation`: it uses a different call path and no LLM proposal step. Do not merge or directly equate those rows.

The existing five-system JSON reports 15 equations, but only one global seed is recorded. Its performance and extrapolation summaries are highly skewed by extreme negative outliers; report medians, means, finite-score coverage, and failures together. For example, the existing far-extrapolation summary gives Neural Network median R² -13.32 (n=11) and System 2 Symbolic median R² approximately 0.99966 (n=12), while Hybrid v50_2 has median approximately 0.99957 (n=13) but mean -3.98. These are descriptive seed-42 results, not multi-seed estimates.

**Confirmed workflow defect (dispatch `47692189512`, head `4753afdf3dcb3542b6a5fd71cd1f6cbe01aee84a`):** the plan log shows `EFFECTIVE_SEEDS=42,99,123,777,2024`, but the task planner reports `Total=5` with task IDs representing the five domain tasks and creates a single shard (`N_SHARDS=1`). The `exp1_five` metadata selects `exp1_five_system.py` and its generic default seed is 42. In the worker, `SHARD_SEEDS` falls through to `PYSR_SEED` (42); unlike the seed-aware experiment branches, `exp1_five` has no per-seed worker dispatch or seed-specific output path. The script reads `_GLOBAL_SEED` from `PYSR_SEED` and writes fixed `exp1_five_*` filenames, so the `seeds` input is not actually applied as five independent replications. The plan/credential jobs passing does not validate the experiment. This is a workflow wiring defect, not evidence that five independent seeds ran and failed scientifically.

**Required fix before rerun:** implement a dedicated five-seed matrix for `exp1_five`: one worker per requested seed, each worker runs the complete Core-15 (15 equations) with `PYSR_SEED` and `NN_SEED` set to that seed, and writes to a seed-isolated directory/label (e.g. `seed42/exp1_five_seed42_*`). Provenance must record the seed and run ID. Add strict validation that each seed has exactly 15 equation entries and all five method rows, and that the five outputs are distinct. Generate a pooled report only after all five workers validate. Preserve the existing seed-42 artifact unchanged.

### 3. DeFi matched statistical ablation — 40/60 and 80/20

The runner compares:
- `pysr_only`: standalone PySR symbolic-regression baseline;
- `hypatia`: HypatiaX symbolic discovery with LLM proposal generation enabled;
- `hypatia_nollm`: the same symbolic-discovery runner with LLM proposals disabled.

Neither Hypatia arm trains an independent NN. The primary contrast is `hypatia - hypatia_nollm`, not LLM-only versus NN-only and not an LLM--NN blend. The Hypatia predictor is a discovered expression or a training-mean fallback selected using inner validation. This experiment cannot identify NN contribution or LLM--NN complementarity.

The archived runs have 74 equations × 5 seeds × 3 arms = 1,110 terminal records per split, with identical checked dataset and split hashes across arms. Archived completion was:
- 40/60: PySR 370/370, Hypatia 240/370, Hypatia-noLLM 218/370;
- 80/20: PySR 370/370, Hypatia 217/370, Hypatia-noLLM 203/370.

The LLM-enabled arm's higher completion is a reliability/completion result, not evidence of better predictive accuracy. The equation-level evidence matrix reports no significant exact paired sign-flip result for any equation, before or after Holm correction. With five seeds, the minimum attainable two-sided exact sign-flip p-value for five non-zero paired differences is 0.0625. Do not claim a statistically significant predictive-quality benefit.

For fresh confirmation, follow the A/B/C/D resumable family procedure in the DeFi ablation protocol. Run each split independently, use a distinct safe campaign ID per split, wait for each family checkpoint to complete before dispatching the next, and retain manifests, per-seed records, worker logs, aggregate CSV/JSON/Markdown, source revision, and runtime metadata. Run the documented one-equation smoke test before the full campaign. A/B/C/D are execution partitions, not scientific groups.

## Contribution claims for the manuscript

| Component / comparison | Defensible statement | Not established by these experiments |
|---|---|---|
| PySR | Provides the standalone symbolic-regression baseline in the DeFi matched ablation. | General superiority or inferiority across all split protocols. |
| LLM proposal generation | In the DeFi ablation, enabling LLM proposals changes completion and is the intervention in the paired Hypatia-vs-noLLM comparison. | A statistically significant predictive-quality gain. |
| Neural network | Is evaluated as a separate predictor in the Core-15 five-system experiment and in the random-40/60 component reconstruction. | A DeFi-ablation NN effect or a causal NN regularisation effect. |
| LLM formula + NN | The random-40/60 reconstruction suggests conditional complementarity in the selected ensemble subset. | Universal LLM superiority, general LLM--NN complementarity across splits, or transfer to PCA/80-20/DeFi statistical-ablation experiments. |
| Routing / fallback | Can preserve the NN-side prediction when the LLM/formula side is not selected or is unreliable in the reconstructed random-40/60 pipeline. | That the DeFi statistical-ablation mean fallback is an NN route; it is a training-mean predictor. |

## Manuscript reconciliation gates

Do not finalize the Exp1 tables until these conflicts are resolved:

1. **PCA 40/60 denominator:** resolved for fresh workflow run `47687021266`: 370 total records, 360 finite-scored, 10 undefined; 195 passes. Replace the older 365-finite/5-undefined paper figures for this run. Keep the 370-record solve-rate denominator distinct from the 360-record finite-metric denominator.
2. **DeFi paired statistics:** `paper/exp1/03_ablation_evidence.tex` currently reports 48/43 families and 211/193 matched pairs with a clustered-bootstrap/sign-flip presentation. The 74-equation evidence matrix instead reports equation-level exact sign-flip tests with coverage of 48/43 equations for Hypatia vs noLLM and 52/47 for Hypatia vs PySR, and no significant equation-level tests. These are different analysis populations/estimands; identify the source and method for every manuscript number and choose one clearly described primary analysis. Do not splice values from the two methods into one table.
3. **Core-15 seed scope:** dispatch `47692189512` does not constitute five-seed evidence: its planner created one shard over five domain tasks and the worker seed defaulted to 42. The existing five-system provenance is also seed 42 with a dirty worktree. Require a workflow fix and five isolated seed outputs before claiming multi-seed robustness.
4. **PCA 80/20:** preserve the transductive raw-feature PC1 disclosure and its distinct runner/runtime. Do not imply it is a split-only controlled contrast against random 80/20 without confirming implementation and environment parity.
5. **Random 40/60 component reconstruction:** keep this separate from the DeFi three-arm proposal ablation and restrict its claims to the reconstructed random 40/60 collection.

### Paper-ready contribution paragraph

The DeFi matched ablation evaluates the incremental effect of enabling LLM proposal generation within HypatiaX's symbolic-discovery pipeline. Its `hypatia` and `hypatia_nollm` arms share the symbolic-discovery runner and differ in whether the LLM proposal path is enabled; the third arm is a standalone PySR baseline. No independent neural-network predictor is trained in this experiment. The LLM-enabled arm completes more attempts in both archived split conditions, but the paired predictive-quality analyses do not establish a statistically significant benefit. Consequently, these results support a completion/reliability observation, not a claim that LLM proposals improve held-out accuracy or that an LLM--NN hybrid is superior. Evidence concerning NN predictions and LLM--NN complementarity comes from a separate random-40/60 component reconstruction and must be interpreted within that experiment's narrower scope.

## Execution and reporting status

The operator reports that workflow run `47687021266` completed the `exp1b_pca` five-seed validation: each seed produced 74 records, and the pooled summary reported 370 total, 360 scored, 10 undefined, and 195 passes. This closes the PCA record-count/denominator discrepancy for that run. The run ID and validation figures are recorded here; the repository raw artifacts, manifests, logs, source/configuration identity, and output hashes should remain attached to the run evidence before treating the complete provenance package as frozen. The `exp1_five` dispatch `47692189512` is under investigation and is not accepted as multi-seed evidence. Its plan log proves the five-seed input was not fanned out: one worker shard received five domain task IDs, while the generic worker seed default is 42. The workflow requires correction before a valid five-seed rerun. The other reruns in this audit remain recommendations, not completed work.



### 2a. Completed seed-42 diagnostic — workflow run `47692189512` (2026-12-06)

The worker has now completed successfully at workflow level. The run produced a current `exp1_five_results.json`, performance/extrapolation summaries, and provenance at source revision `4753afdf3dcb3542b6a5fd71cd1f6cbe01aee84a`. The current provenance is clean (`git_dirty: false`) and records seed 42, Core-15, 200 samples, 5% noise, and 80/20 holdout. This supersedes the older seed-42 provenance snapshot above for this particular run; it does not make the dispatch a five-seed run.

**Observed result quality and defects:**

- The JSON contains all 15 Core-15 equation entries and all five method labels. However, the run log's own terminal summary says `Complete: 12/15 equations (all 5 methods)`; interpret this as incomplete method/equation completion, not 75 successful method fits.
- Finite test-R² coverage from the current results JSON: Pure LLM 13/15 (mean -0.3380, median 0.8612); Neural Network 15/15 (mean 0.9863, median 0.9966); System 3 LLM+Fallback 13/15 (mean -0.3380, median 0.8612); System 2 Symbolic 13/15 (mean 0.9953, median 0.9973); Hybrid v50_2 13/15 (mean 0.9953, median 0.9972).
- Pure LLM and System 3 both have invalid test evaluations on Henderson–Hasselbalch and Logistic Growth. System 2 has invalid evaluations on Henderson–Hasselbalch and Gravitational Force. Hybrid v50_2 fails candidate acceptance on Logistic Growth (training R² -482654 against a 0.97 acceptance threshold) and reports no credible candidate for Gravitational Force. Neural Network has finite test R² for all 15 equations.
- **System 3 degenerates to the Pure LLM result in this run:** its test R² and RMSE exactly match Pure LLM on all 15 equations. The run log repeatedly records a swallowed `NameError("name 'nn' is not defined")` immediately before the System 3 result. This row must not be described as an independently validated LLM-plus-fallback method until the missing-name error and fallback semantics are fixed and retested.
- Means are materially affected by extreme outliers: Pure LLM/System 3 mean test R² is -0.338 while the median is 0.861. Report coverage and medians with means; do not present a single average as representative.
- Evaluation code is also fragile: several records have `fit_success: true` but `success: false` because test prediction validation raises a NumPy `isfinite` TypeError, or rejects missing/non-finite/wrong-length predictions. Keep fit success distinct from successful held-out evaluation.
- The log explicitly emits `OVERWRITE DETECTED` for the six shared canonical result files (`exp1_five_checkpoint.json`, `exp1_five_extrapolation.json`, `exp1_five_performance.json`, `exp1_five_results.json`, `exp1_five_run.log`, and `provenance_map_exp1_five.json`). It proceeds with the push despite the collision warning. A run-specific archive directory was created, but shared canonical paths were still overwritten. This is a data-integrity defect, not merely a naming concern.

**Decision:** accept this as a completed single-seed diagnostic run only. Do not use it as multi-seed evidence, do not treat workflow success as method-level success, and do not fan out five workers against the current shared-output implementation. Before the five-seed rerun: (1) fix System 3's swallowed `nn` NameError and prove its output is not a duplicate of Pure LLM unless explicitly intended; (2) repair prediction-type/finite/length validation and retain typed error records; (3) prevent any worker from writing to shared canonical filenames; (4) give each seed its own results, checkpoint, log, summaries, and provenance directory; (5) add acceptance gates requiring 15 equations per seed, per-method coverage accounting, seed/provenance consistency, and no shared-path modifications. Only aggregate after all five isolated seed outputs pass.

**Run evidence:** [workflow 47692189512](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47692189512); [current results JSON](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/five_systems/exp1_five/exp1_five_results.json); [current provenance](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/data/results/five_systems/exp1_five/provenance_map_exp1_five.json).
