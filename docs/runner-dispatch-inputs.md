# Runner workflow dispatch inputs

This page documents the `advanced_config` JSON object accepted by
`.github/workflows/ci_runner_repro.yml`. It is a compatibility reference, not
a recommendation to enable every option.

## How to pass the configuration

The workflow exposes one `advanced_config` string input. Its default object
contains all supported keys. Keep the keys present and change their string
values as needed; the workflow reads these values through `fromJSON()`.
Values are strings (including booleans and numbers), not JSON booleans or
numbers.

Do not remove a key merely because it is relevant to only one experiment.
Several options are conditional controls used by separate workflow paths,
and the workflow's multi-experiment dispatcher forwards a subset of them to
child dispatches.

## Options by purpose

| Key | Default | Purpose / scope |
|---|---:|---|
| `resume` | `"true"` | Enables the workflow's resume/checkpoint path. Keep distinct from rerun and fresh-mode controls. |
| `dry_run` | `"false"` | Requests dry-run behaviour; the multi-seed gather step is also gated off in dry-run mode. |
| `force_rerun` | `"false"` | Forces the workflow's rerun path. It is not interchangeable with `resume` or `clean_llm_rerun`. |
| `clean_llm_rerun` | `"false"` | Enables the clean LLM rerun behaviour used by worker setup. |
| `fresh_mode` | `"false"` | Opts into a run/attempt-isolated output root and disables checkpoint/cache reuse and normal result commits in the guarded fresh-mode path. Currently restricted by workflow logic to `exp1-provenance`. |
| `archive_isolated` | `"false"` | Enables archival of isolated run outputs in the relevant gather/archive path. |
| `results_dir` | `"hypatiax/data/results"` | Overrides the results directory used by result-handling paths. |
| `n_shards` | `"1"` | Sets the shard count for supported sharded execution paths and is forwarded by the experiment fan-out dispatcher. |
| `sparse_seed` | `"fallback"` | Selects the sparse-seed handling mode in the workflow's task-selection path. |
| `noise_levels` | `"0.0,0.05,0.1,0.5,1.0"` | Supplies the noise-level list to supported noise-sweep experiment paths. |
| `search_profile` | `"baseline"` | Selects the search profile; the selected profile is also used when gathering and validating multi-seed ablation provenance. |
| `exp1_split_protocol` | `"random_8020"` | Selects the Exp1 split protocol. The workflow derives PCA-vs-random selection and test size from this value. |
| `pysr_generations` | `"1000"` | Sets the PySR generation/iteration count in supported worker paths. |
| `pysr_populations` | `"30"` | Sets the PySR population count in supported worker paths. |
| `four_way_smoke` | `"false"` | Enables the four-way smoke path; it is explicitly rejected when combined with the `experiments` fan-out input. |
| `defi_stats_full_run` | `"true"` | Controls the full DeFi statistics run path and its associated aggregation/worker conditions. |
| `methods_override` | `""` | Supplies a Protocol-30 method override. The runner only permits this override for Protocol-30 smoke runs. |
| `ablation_multi_seed` | `"false"` | Opts an `exp1_ablation` dispatch into the multi-seed dispatcher. |
| `ablation_seeds_gather_only` | `"false"` | Selects the gather-only path for `exp1_ablation_seeds`; it avoids launching the per-seed worker dispatches. |

## Important combinations and safety notes

- `resume`, `force_rerun`, `clean_llm_rerun`, and `fresh_mode` control
  different execution/checkpoint behaviours. Do not treat them as synonyms.
- `ablation_multi_seed` starts the multi-seed orchestration from
  `exp1_ablation`; `ablation_seeds_gather_only` is for gathering existing
  per-seed results. Gathering is not a substitute for running missing seeds.
- `four_way_smoke` cannot be combined with the `experiments` fan-out input.
- `methods_override` is restricted to Protocol-30 smoke runs by
  `run_all.sh`; do not use it for official/full Protocol-30 runs.
- `fresh_mode` is deliberately limited to `exp1-provenance` until the
  remaining protocol stages are mapped to the fresh-output architecture.
- `n_shards`, `noise_levels`, `pysr_generations`, and
  `pysr_populations` only affect paths that consume those settings; changing
  them does not imply that every experiment uses them.

## Maintenance rule

Before removing or renaming an option, check all of the following:

1. Workflow expressions, job conditions, environment mappings, and dispatch
   forwarding.
2. Shell/Python consumers and experiment-specific orchestration.
3. Contract tests and validation tests.
4. Existing runbooks and documented dispatch commands.
5. Whether the option affects checkpoint reuse, result paths, provenance, or
   scientific protocol identity.

A low reference count is not sufficient evidence that an option is dead.
Preserve existing keys and defaults unless a dedicated change proves the
option is unused and provides a migration path for existing dispatch callers.
