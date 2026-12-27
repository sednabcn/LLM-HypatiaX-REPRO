# Paper 1 — Minimal Execution Plan

**Working title:** *Measuring the Incremental Contribution of Large Language Models to Hybrid Symbolic Regression: A Controlled Evaluation of HDS v50.2*

**Status:** Planning document. No experiment launch or paid API use is authorized by this plan.

## 1. Objective and scope

Answer one primary question:

> Does enabling the LLM improve HDS v50.2 compared with the same HDS configuration with the LLM disabled?

The primary causal contrast is:

- **B — Control:** HDS v50.2 with the LLM disabled.
- **C — Treatment:** HDS v50.2 with the LLM enabled.

Keep the data, seeds, PySR version and configuration, operator grammar and constraints, search budget, preprocessing, candidate-selection/evaluation procedure, and compute conditions the same. The intended LLM contribution must be the only systematic difference.

This is a deliberately bounded Paper 1. Extrapolation to unseen equation families belongs to Paper 2 and is out of scope.

## 2. Existing CI experiments to reuse

| Runner experiment | Paper 1 role | Decision |
|---|---|---|
| `exp1_ablation` | Core-15, three-arm comparison including HypatiaX and HypatiaX-noLLM | **Primary existing starting point.** Use the paired B-versus-C contrast after auditing implementation and data. |
| `exp1_ablation_seeds` | Multi-seed replication of the Core-15 ablation | **Reuse for robustness.** Seeds are repeated runs, not independent equations. |
| `exp1_four_way_matched` | Hybrid, LLM-only, PySR-only and NN-only context | Optional context only; not required for the minimum paper. |
| `exp1_llm_sens` | LLM-condition sensitivity | Defer; not part of the primary experiment. |
| `exp1_hypatiax_stats_4060_seeds` and `exp1_hypatiax_stats_8020_seeds` | DeFi predictive comparisons | Optional supporting evidence only after provenance, parity and split audits. Not evidence of symbolic recovery when ground truth is unknown. |
| `exp2_feynman` / `exp2_feynman_extrap` | Far-region or extrapolation tests | Exclude from Paper 1 primary analysis; reserve for Paper 2. |

Reuse existing scripts, manifests, checkpointing and aggregation where valid. An existing runner entry or completed CI job is not, by itself, proof that the experiment meets the Paper 1 protocol.

**Runner location:** `.github/workflows/ci_runner_repro.yml` and `run_all.sh`. The previously reviewed branch did not expose a distinct `run_llsh` file/entry; if that is a separate launcher, its path must be identified and audited before relying on it.

## 3. Minimum benchmark and outcomes

### Benchmark

1. Audit the existing Core-15 cases and their equation identities, provenance, splits and independence.
2. Reuse Core-15 if it meets the protocol; otherwise document precisely which deficiencies prevent its use.
3. Add only a **small synthetic known-equation set** if needed to provide ground truth for symbolic recovery. Give each equation a stable ID, ground-truth expression, family/template label and prespecified sampling domain.
4. Keep related or algebraically equivalent templates from crossing train/test partitions. Do not use final test labels to choose prompts, operators, settings or candidates.

Do not expand into a large multi-domain benchmark programme.

### Outcomes

- **Primary:** held-out normalized root mean squared error (NRMSE), normalized by the training-target standard deviation.
- **One secondary outcome:** symbolic recovery on known-equation cases, with the equivalence rule defined before evaluation.
- Report valid-run/completion rates and failures so failed runs are not silently dropped.

Prediction on sourced datasets with unknown equations can support predictive claims, but cannot establish recovery of the underlying scientific law.

### Analysis

- Pair B and C on the same equation, data split and seed.
- Treat the independent equation (or independent equation family where dependence requires clustering) as the inferential unit; do not count rows or seeds as independent samples.
- Report the paired effect, uncertainty interval and sample/failed-run denominators.
- Keep secondary analyses explicitly secondary and avoid turning exploratory comparisons into confirmatory claims.

## 4. Four-week preparation and feasibility schedule

The schedule covers audit, implementation, validation and a decision gate. A confirmatory campaign is not automatically included.

| Week | Work | Deliverable / exit criterion |
|---|---|---|
| **1 — Audit** | Trace `exp1_ablation` and `exp1_ablation_seeds` from workflow through scripts to outputs. Check B/C arm identity, data pairing, seeds, PySR settings, operators, budgets, preprocessing, candidate selection, metrics, failures and provenance. | **Audit report**: reusable components, concrete gaps, and a go/no-go recommendation for reusing Core-15. |
| **2 — Minimal implementation** | Fix only gaps found in Week 1. Add a small synthetic equation registry/generator only if Core-15 cannot provide the required known-ground-truth cases. Add family/template split and leakage checks. Add or adapt a basic symbolic-recovery evaluator. | **Runnable implementation** with stable manifests and small engineering fixtures; no benchmark campaign. |
| **3 — Validation and protocol freeze** | Run CI/engineering checks, verify B/C parity and deterministic data pairing, test metric/evaluator correctness, validate aggregation and failure accounting. Write down the primary estimand and analysis before any confirmatory test is accessed. | **Frozen protocol and experiment manifest**; CI passes; unresolved deviations documented. |
| **4 — Feasibility decision** | Only if separately authorized, run a small feasibility pilot to assess execution reliability, missingness/failure rates, variability and resource/cost requirements. Do not use pilot results to tune against sealed test labels. | **Feasibility report and go/no-go decision** for a separately proposed confirmatory run. |

If the audit shows existing data already meet the requirements, do not build a redundant synthetic benchmark. If the audit reveals a major validity problem, stop and revise the scope rather than silently broadening it.

## 5. Approval gates

1. **Gate A — Audit complete:** approve the benchmark and treatment definitions before implementation expands.
2. **Gate B — Protocol frozen:** approve any pilot separately before launching it.
3. **Gate C — Confirmatory proposal:** after feasibility review, submit the proposed equation count, seeds, compute/API budget, stopping rules and analysis plan for explicit authorization.
4. **Gate D — Analysis and reporting:** preserve the frozen protocol, disclose deviations and report all failures and denominators.

No paid API calls, pilot, large benchmark, confirmatory run, or merge to the default branch is authorized merely by this document. Work should remain on `docs/two-paper-research-programme` unless explicitly directed otherwise.

## 6. Explicitly deferred

- Paper 2 extrapolation and unseen-family generalization.
- Large synthetic benchmark expansion or broad multi-domain campaigns.
- Four-way/five-way/six-way comparisons as central evidence.
- Extensive LLM prompt/model sensitivity studies.
- Multiple PCA split campaigns.
- Broad operator ablations and unrelated HDS architecture changes.
- A large bespoke power-analysis framework unless the feasibility data show it is needed.

## 7. Paper 1 completion criteria

Paper 1 is ready for substantive results writing when:

- The B-versus-C comparison is demonstrably controlled and paired.
- The benchmark's equation identity, provenance and split logic are documented.
- The primary metric and analysis are fixed in advance.
- Symbolic recovery is evaluated only where ground truth exists.
- Failures, exclusions, costs and deviations are transparently reported.
- Claims are limited to the population and evaluation setting actually tested.

**Scope rule:** one research question, two primary arms, one primary metric, one limited benchmark, and a small set of supporting analyses. Reduce experiment count—not the validity of the primary comparison.


## 8. CI execution pipeline

The dedicated workflow is [`.github/workflows/ci_runner_paper1.yml`](../.github/workflows/ci_runner_paper1.yml). It orchestrates the existing `ci_runner_repro.yml` rather than duplicating its experiment environment.

Available manual dispatch modes:

- `audit_only` (default): preflight, protocol parsing and a dry-run of the Core-15 ablation path. It does not dispatch an experiment or call the LLM provider.
- `core15_single_seed`: dispatches the existing `exp1_ablation` runner for seed 42.
- `core15_multiseed`: dispatches `exp1_ablation_seeds` for seeds 42, 99, 123, 777 and 2024.

Experiment modes require the explicit `confirm_experiment_run=true) input. The workflow waits for the child reproduction run and collects its available artifacts into a Paper 1 handoff artifact. Artifact collection is not scientific validation.

This first pipeline version runs only the reusable Core-15 ablation path. It does **not** claim that the synthetic known-equation benchmark, family-aware leakage checks or final Paper 1 statistical analysis have been implemented. Those remain gated implementation work from Sections 3–5. No workflow has been dispatched as part of creating this file.
