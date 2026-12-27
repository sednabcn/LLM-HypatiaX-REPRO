# Paper 1 — Fixed-Scope Execution Plan

**Working title:** *Measuring the Incremental Contribution of Large Language Models to Hybrid Symbolic Regression: A Controlled Evaluation of HDS v50.2*

**Pipeline:** `.github/workflows/ci_runner_paper1.yml`

**Status:** Implementation and preparation only. Creating this plan or workflow does not authorize model runs, LLM API calls, paid usage, or a confirmatory campaign.

## 1. One research question

Does enabling the LLM improve the in-domain held-out predictive performance of HDS v50.2 compared with the same HDS configuration with the LLM disabled?

- **B — control:** HDS v50.2, LLM disabled (`hypatia_nollm`).
- **C — treatment:** HDS v50.2, LLM enabled (`hypatia`).
- `pysr_only` is retained as a contextual arm, not the primary causal contrast.

The only intended treatment difference is LLM availability. The two HDS arms must share the same equation data, split, PySR engine/configuration, operator grammar and constraints, search budget, preprocessing, candidate evaluation, and compute conditions. The LLM-off arm must have telemetry proving no LLM attempt or call.

## 2. Bounded benchmark and outcomes

### Benchmark

Reuse the existing **Core-15** benchmark and its established runner. It contains 15 fixed known equation cases and existing per-equation ground-truth definitions. The current Paper 1 pipeline uses the existing random 80/20 in-domain split with an untouched outer test partition.

This is an in-domain predictive evaluation. It is **not** an unseen-equation-family or extrapolation experiment; those belong to Paper 2.

Do not add a new synthetic benchmark in this minimum version. If the Core-15 audit fails to establish the required pairing, provenance, and holdout integrity, stop and report the blocker rather than expanding the benchmark silently.

### Primary outcome

- **Held-out test R²** on the untouched outer test set.
- Primary contrast: `hypatia - hypatia_nollm`; positive values favour LLM-enabled HDS.
- Pair B and C on the same equation, split and seed.
- Average the repeated seed-level paired differences within each equation, then summarize across the 15 equation units.
- The equation is the inferential/resampling unit. Five seeds are repeated measurements, not 75 independent equations.
- The analysis script reports the equation-level mean contrast and a 10,000-replicate equation-cluster bootstrap 95% interval.

Test R² is selected because it is already recorded by the existing Core-15 experiment output. Do not relabel far-region R² as the primary in-domain outcome.

### Required execution accounting

- Preserve all 15 equation records and all three arm records for each seed.
- Report completion rates and retain failed/non-finite outcomes in denominators.
- Verify the LLM-off arm has zero LLM attempts and calls; missing telemetry fails closed.
- Verify the untouched outer test scope and matching protocol provenance across seeds.
- Do not claim symbolic recovery in this minimum pipeline. The current analysis is predictive; a separate symbolic-equivalence evaluator would be required before making equation-recovery claims.

## 3. Existing experiments used

| Runner entry | Paper 1 role | Pipeline status |
|---|---|---|
| `exp1_ablation` | Core-15, one seed, three arms | Used for the seed-42 execution stage |
| `exp1_ablation_seeds` | Core-15, fixed five seeds | Used for the five-seed replication stage |
| `gather_ablation_seeds.py` | Validates the five seed outputs, arm records and provenance | Used before analysis |
| `aggregate_exp1_ablation_multiseed.py` | Existing descriptive aggregation | Used as a supplementary output |
| `paper1_analyze_core15.py` | Paired in-domain test-R² contrast and equation-level bootstrap | Paper 1 primary analysis |

Four-way comparisons, LLM sensitivity, DeFi PCA campaigns, far-region/Feynman experiments and operator ablations are outside the fixed minimum scope.

## 4. Complete staged pipeline

The workflow exposes one stage per manual dispatch. It never advances to an experiment stage automatically.

| Stage | Workflow input | What it does | Exit condition |
|---|---|---|---|
| **1. Preflight** | `preflight` | Offline file checks, YAML/Python/shell validation, runner registration checks, CLI checks and Core-15 dry-run | All checks pass; no model execution or provider call |
| **2. Seed-42 execution** | `core15_seed42` | Dispatches existing `exp1_ablation` for seed 42; waits for child workflow; records child metadata/artifacts | Child run succeeds; execution artifacts retained |
| **3. Five-seed replication** | `core15_five_seed` | Dispatches existing `exp1_ablation_seeds` with fixed seeds 42, 99, 123, 777, 2024 | Child run succeeds and the existing runner's seed gather is complete |
| **4. Validation and analysis** | `analyze_core15` | Validates all five seeds and provenance; runs existing descriptive aggregation; computes Paper 1 paired primary analysis | All validators pass and analysis artifacts are uploaded |

Stage 1 is the safe first stage. Stages 2 and 3 require the explicit `confirm_experiment_run=true` workflow input. Stage 4 does not fit models or call an LLM; it reads completed, committed experiment outputs.

### Running the stages

1. Open GitHub Actions and select **Paper 1 — staged controlled ablation pipeline** on branch `docs/two-paper-research-programme`.
2. Run `preflight` first with `confirm_experiment_run=false`.
3. Review the preflight artifact and workflow logs.
4. Run `core15_seed42` only after separately authorizing the model run and any possible provider cost.
5. Review seed-42 execution and decide whether to authorize `core15_five_seed`.
6. Once the five-seed runner has committed its results, run `analyze_core15`.
7. Download the `paper1-core15-analysis` artifact and inspect JSON/Markdown reports before drafting scientific claims.

Do not select an experiment stage merely to test the workflow. The confirmation input is an actual execution gate.

## 5. Pipeline outputs

The analysis stage uploads:

- `core15_primary_analysis.json` — machine-readable primary result and protocol record.
- `core15_primary_analysis.md` — concise human-readable report.
- `existing_runner_summary/` — existing descriptive aggregation.
- `exp1_ablation_seeds_manifest.json` — validation manifest for the five-seed campaign.

The execution stage separately uploads child-run metadata and any child artifacts exposed by the reproduction workflow.

Artifacts and successful CI jobs demonstrate execution and validation status, not by themselves a scientific finding.

## 6. Stop conditions

Stop the pipeline and report a blocker if any of the following occurs:

- The workflow or runner entry points do not parse or resolve.
- Core-15 dry-run fails.
- A seed is missing, has incomplete arms, or has inconsistent provenance.
- The split is not random 80/20 with an untouched outer test.
- B/C protocol fields differ.
- The LLM-off arm has any LLM call/attempt or missing telemetry.
- There are fewer than two equations with paired finite test R² values.
- Existing outputs are stale, mixed across revisions, or otherwise fail validation.

Do not repair a scientific failure by silently dropping equations, changing the search profile, changing the split, or adding new benchmark families.

## 7. Explicit exclusions

- Paper 2 extrapolation and unseen-family generalization.
- New large synthetic or multi-domain benchmark programmes.
- Four-way/five-way/six-way comparisons as central evidence.
- Extensive prompt/model sensitivity studies.
- Multiple PCA campaigns and operator ablations.
- Symbolic-recovery claims without a separately implemented and validated equivalence evaluator.
- Paid API calls, pilot runs, confirmatory runs, or changes to the default branch without the required explicit authorization.

## 8. Completion criteria for Paper 1 analysis

The minimum experiment package is ready for scientific interpretation only when:

1. The B/C treatment contrast and shared data/protocol are verified.
2. All five seeds pass the result and provenance validator.
3. LLM-off telemetry proves no LLM call or attempt.
4. The primary test-R² contrast, uncertainty interval, completion denominators and equation-level records are available.
5. Failures, deviations and scope limitations are reported.
6. Claims are restricted to in-domain predictive performance on the Core-15 cases.

**Scope rule:** one research question, two primary arms, one primary metric, one fixed benchmark, five repeated seeds, one analysis pipeline.
