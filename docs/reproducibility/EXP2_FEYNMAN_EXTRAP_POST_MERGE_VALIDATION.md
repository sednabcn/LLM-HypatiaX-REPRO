# Exp2 Feynman extrapolation: post-merge validation runbook

This runbook describes how to execute and audit the Exp2 Feynman far-extrapolation benchmark after the provenance-aware audit changes are merged. It does not claim that a new experiment has already run.

## 1. Merge the implementation

Merge the pull request that adds:

- `scripts/analysis/audit_exp2_feynman_extrap.py`
- `tests/test_exp2_feynman_extrap_audit.py`
- the descriptive audit report under `hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap/`

Run the repository's required CI checks against the latest PR commit before merging.

## 2. Dispatch the experiment with resume enabled

The repository already exposes `.github/workflows/ci_runner_repro.yml` through `workflow_dispatch`. After the implementation is on `master`, open **Actions → HypatiaX - runner (repro) → Run workflow** and use:

| Input | Value |
|---|---|
| Branch | `master` |
| `experiment` | `exp2_feynman_extrap` |
| `resume` | `true` |
| `dry_run` | `false` |
| `force_rerun` | `false` |
| `clean_llm_rerun` | `false` |
| `n_samples` | `200` |
| `n_shards` | `1` |

The workflow's default resume value is already `true`; set it explicitly for auditability. Keep `force_rerun=false` and `clean_llm_rerun=false`: the clean-LLM rerun mode intentionally disables resume and clears checkpoint files. Do not set `CLEAR_CHECKPOINT=1`.

The dispatch requires the repository's configured Actions secrets and a runner with the project's Python, Julia/PySR and LLM API dependencies. If the run fails environment checks, fix the runner/secrets rather than weakening strict-mode or clean-LLM safeguards.

## 3. Confirm the run actually completed

In the Actions run, verify that the `exp2_feynman_extrap` job completed successfully and inspect its logs and artifacts. Confirm the expected result directory is populated:

`hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap/`

Do not treat the workflow's task-level `success` flag as proof that far extrapolation succeeded. Check that the run produced the expected `benchmark_results_extrap.json` and `protocol_core_extrap_*.json` outputs.

## 4. Run the audit against the new benchmark output

From the repository root:

```bash
INPUT=hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap/benchmark_results_extrap.json
OUT=hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap

sha256sum "$INPUT"
python scripts/analysis/audit_exp2_feynman_extrap.py \
  --input "$INPUT" \
  --output-json "$OUT/exp2_extrap_post_run_audit.json" \
  --output-md "$OUT/exp2_extrap_post_run_audit.md"

python -m pytest -q tests/test_exp2_feynman_extrap_audit.py
```

Use the new `*_post_run_audit.*` filenames so the pre-run descriptive audit is preserved. Record the Actions run URL, commit SHA, input SHA-256, and audit outputs in the PR or experiment record.

## 5. Review the audit before making claims

Review, at minimum:

- failed records separately from successful task/training records;
- explicitly excluded and unverified/missing-formula records;
- missing and non-finite far metrics;
- negative far-`R²` records at the equation level;
- per-method medians only alongside the number of valid, non-excluded rows.

A non-placeholder formula string is not independent proof of formula provenance. A method-level median can conceal individual equation failures. Report the audit as descriptive unless provenance has been independently established.

## Safety and preservation

- Do not clear or delete existing checkpoints for this resume validation.
- Do not overwrite the historical audit files; use the post-run filenames above.
- Do not replace the historical benchmark snapshot until the new run has been reviewed and its provenance recorded.
- A dry-run is useful for checking dispatch configuration, but it is not experiment execution and must not be reported as a completed benchmark.
