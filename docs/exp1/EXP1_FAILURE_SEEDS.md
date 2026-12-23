# exp1_failure_seeds and exp1_failure_pca_seeds

Two Exp1 experiments that run the **literature-failure dataset** (341 equations: `literature_failures` 23,
`controls` 4, `feynman_extrap` 114, `generated_families` 200; see `reports/exp2_extrap_eval/literature_failure_dataset/GUIDE.md`)
through the same hybrid (LLM formula + NN, trust gate, OOD-weighted ensemble) and NN code as the DeFi benchmarks.

| Experiment | Hybrid/NN code | Result directory (under `hypatiax/data/results/`) |
|---|---|---|
| `exp1_failure_seeds` | `hypatiax_defi_benchmark_v3c.py` | `comparison_results/noise-noiseless/noiseless/defi_failure_v3c/` |
| `exp1_failure_pca_seeds` | `hypatiax_defi_benchmark_pca.py` | `comparison_results/noise-noiseless/noiseless/defi_failure_pca/` |

Runner: `hypatiax/experiments/benchmarks/exp1_failure_benchmark.py` (`--variant v3c|pca --seed N`).
Result files: `exp1_failure_<v3c|pca>_results_seed<N>.json`, one per seed (42, 99, 123, 777, 2024).

## What differs from the DeFi runs

* **Split.** The protocol fixes it: rows `[:split_index]` are the (noisy) training region, the rest the clean **far region**.
  A random 80/20 or PCA split would leak far-region points into training, so both experiments use the protocol split.
  `test_r2` of every arm is therefore the **far-region R²** (canonical R²); `far_failure` = R² < 0.95 or non-finite.
* **PCA variant.** Same data and split. It gives the PCA benchmark code a PC1 validation axis computed from the *training*
  covariates only (orientation from test covariates, never labels). It is the PCA *code path*, not a PCA-directed outer split.
* **Seeds** vary NN initialisation, PySR and LLM sampling. The data of each equation is fixed by the protocol.
* **Prompt.** Reused unchanged from the benchmark: it says "DeFi" and receives only the case name, stratum, variable names,
  constants and guidance. Ground truth is audit-only. Neutral case names mean the LLM cannot recall the law in the
  generated strata, while `feynman_extrap` uses named laws (see the memorisation note in the pre-registration).

## Run

* GitHub Actions: dispatch `ci_runner_repro.yml` with `experiment` = `exp1_failure_seeds` or `exp1_failure_pca_seeds`
  (three jobs: `failure_plan` builds the matrix, `failure_run_seeds` runs **15 cases of one seed per job**,
  `failure_aggregate` merges the chunks into the per-seed files and commits once). 341 cases = 23 chunks, so
  5 seeds x 23 chunks = **115 jobs per experiment**, each well inside the 340-minute job limit, at most 10 in parallel.
  Missing cases are never hidden: `exp1_failure_<v3c|pca>_merge_report.json` lists them and marks a seed `complete: false`.
  A smoke run (`task_ids_override` set) keeps results as artifacts only. Needs `ANTHROPIC_API_KEY`, no Julia.
  Roughly 341 LLM calls and 341 NN fits per seed and experiment.
* Locally: `bash run_all.sh --step exp1_failure_seeds` (all seeds) or `SEED=42 STRATA="controls" bash run_all.sh --step exp1_failure_pca_seeds`.
  Smoke: `python hypatiax/experiments/benchmarks/exp1_failure_benchmark.py --variant v3c --list`.

## Analysis (after the runs)

Pre-registration is in `hypatiax/protocols/experiment_protocol_literature_failures.py::PREREGISTRATION`: cluster means per
equation/family/law, strata never pooled, headline stratum `feynman_extrap`, controls must stay >= 0.95 or the run is flagged
as a pipeline fault. No selector, prompt or threshold may be tuned on this benchmark.

## LLM vs no-LLM contribution to far-region R²

Each record now has three far-region arms, all scored on the far region with the canonical R²:
`neural_network` (the no-LLM arm; its quality gate is included), `llm_only` (the LLM formula alone, taken from the
hybrid's own evaluation, so no extra LLM call) and `hybrid` (LLM + NN routed). Each case also records
`llm_called`, `bypass_kind`, `has_formula`, and the log line prints them. `summary_by_stratum` adds
`hybrid_minus_nn_far_r2` (how many cases the LLM helped or hurt by more than 0.01) and the routing counts.

After a full run: `python scripts/analysis/exp1_failure_llm_contribution.py --input-dir <results dir>` writes
`reports/exp1_failure_llm_contribution/{summary.json,contrasts.csv}`: paired contrasts hybrid-noLLM, LLM-only-noLLM
and hybrid-LLM-only per stratum and overall (unit = equation, seeds averaged; bootstrap CI, Wilcoxon, Holm).
Undefined values are counted, never imputed. In v3c the pure-LLM route is never taken (the degradation estimate is
`not_calibrated`), so the hybrid-minus-noLLM contrast measures the LLM's effect through the ensemble weight and the
trust gate; `llm_only` shows what the formula would have achieved by itself.
