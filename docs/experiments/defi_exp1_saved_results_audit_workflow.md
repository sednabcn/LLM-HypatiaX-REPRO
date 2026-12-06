# DeFi Exp1 saved-results audit workflow

The manual **DeFi Exp1 saved-results audit (read-only)** workflow runs
`scripts/analysis/audit_saved_defi_exp1_four_runners.py` against the four
committed historical result collections:

- Random 40/60
- Random 80/20
- PCA 40/60
- PCA 80/20

## Safety and scope

This workflow is deliberately separate from `ci_runner_repro.yml`. It has no
experiment selector, no dispatch inputs, no write permissions, no provider
secrets, and no benchmark/model execution step. It installs only the pinned
SymPy dependency needed by the restricted symbolic adjudicator.

The script reads saved JSON files and writes two fresh reports to the workflow
workspace. It does not modify historical result files, commit to the repository,
launch a benchmark, train a model, or call an LLM. Reports are uploaded as a
90-day Actions artifact.

The JSON report contains per-case symbolic status, formula-metadata validation,
source file, seed, equation ID, and provenance fields, plus status/reason counts
grouped by equation ID. The Markdown report includes collection-level counts,
per-equation parser/schema reason breakdowns, and metadata diagnostics. Treat
`not_assessable` as distinct from symbolic mismatch; do not infer aliases
automatically or interpret predictive R² as proof of symbolic identity.

## Running it

In GitHub Actions, select **DeFi Exp1 saved-results audit (read-only)** and
choose **Run workflow** on the desired branch. Download the artifact named
`defi-exp1-saved-results-audit-<run-id>` after the job completes.

The workflow is manual-only and is not wired into benchmark dispatch or
scheduled experiment execution.
