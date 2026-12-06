# Exp1 rerun runbook — GitHub CLI commands

**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Workflow:** `.github/workflows/ci_runner_repro.yml`  
**Branch:** `master` (change `REF` only if the intended code is on another reviewed branch)  
**Purpose:** execute the targeted reruns required by the Exp1 paper evidence audit.

This is an operator runbook. The commands dispatch GitHub Actions; they do not run experiments in the current ChatGPT session.

## 0. Prerequisites and verify the target

Install/authenticate GitHub CLI and confirm write access:

```bash
gh auth status
gh repo view sednabcn/LLM-HypatiaX-REPRO
```

Set common variables:

```bash
export REPO="sednabcn/LLM-HypatiaX-REPRO"
export REF="master"
export WF="ci_runner_repro.yml"
```

Confirm the workflow exists and the branch contains the expected workflow:

```bash
gh workflow list --repo "$REPO"
gh workflow view "$WF" --repo "$REPO"
```

Check recent executions before starting:

```bash
gh run list --repo "$REPO" --workflow "$WF" --branch "$REF" --limit 20
```

Do not put API keys in command-line arguments. The Actions workflow must have the required repository secrets configured (in particular `ANTHROPIC_API_KEY`; the PCA runner also passes the configured OpenAI key if present).

## 1. PCA 40/60 — `exp1b_pca`

### 1.1 Dispatch a fresh five-seed run

The dedicated workflow job runs all 74 cases for seeds 42, 99, 123, 777, and 2024. `force_rerun=true` bypasses the existing-results guard; the script uses isolated scratch/staging directories and validates all five outputs before promotion.

```bash
gh workflow run "$WF" \
  --repo "$REPO" --ref "$REF" \
  -f experiment=exp1b_pca \
  -f force_rerun=true \
  -f archive_isolated=true
```

### 1.2 Watch the run

Get the new run ID from the latest matching dispatch:

```bash
gh run list --repo "$REPO" --workflow "$WF" --branch "$REF" --limit 10
```

Then:

```bash
gh run watch <RUN_ID> --repo "$REPO" --exit-status
gh run view <RUN_ID> --repo "$REPO" --log
```

### 1.3 Validate the committed outputs

After the workflow succeeds, pull the updated branch and inspect:

```bash
git fetch origin "$REF"
git switch "$REF"
git pull --ff-only origin "$REF"

PCA_DIR="hypatiax/data/results/comparison_results/noise-noiseless/15_pca"
ls -lh "$PCA_DIR"/hypatiax_defi_benchmark_pca_results_seed*.json
python - <<'PY'
import json
from pathlib import Path

root = Path("hypatiax/data/results/comparison_results/noise-noiseless/15_pca")
seeds = (42, 99, 123, 777, 2024)
for seed in seeds:
    p = root / f"hypatiax_defi_benchmark_pca_results_seed{seed}.json"
    rows = json.loads(p.read_text())
    assert len(rows) == 74, (seed, len(rows))
    assert {r.get("seed") for r in rows} == {seed}
    print(seed, len(rows), "records: PASS")
summary = json.loads((root / "exp1b_pca_summary.json").read_text())
assert summary["validated_case_records"] == 370
assert summary["n_total"] == 370
assert summary["expected_case_records"] == 370
print("summary:", {k: summary.get(k) for k in
      ("n_pass", "n_total", "n_scored", "n_undefined",
       "solve_rate", "finite_metric_solve_rate", "metric_coverage")})
PY
```

**Acceptance:** five seed files × 74 unique canonical equation records = 370 records; summary `n_total=370`; finite scored and undefined counts are reported separately; split disclosure confirms PCA 40/60 and transductive status. If the assertions fail, stop and inspect the run logs before using any PCA values in the paper.

### 1.4 Validated rerun record — workflow run `47687021266`

The operator reported the following successful per-seed checks and pooled summary for `exp1b_pca`:

```text
42   74 records: PASS
99   74 records: PASS
123  74 records: PASS
777  74 records: PASS
2024 74 records: PASS

n_pass=195
n_total=370
n_scored=360
n_undefined=10
solve_rate=0.5270270270
finite_metric_solve_rate=0.5416666667
metric_coverage=0.9729729730
```

Interpretation: the all-record solve rate is 195/370 = 52.70%; the finite-metric solve rate is 195/360 = 54.17%; metric coverage is 360/370 = 97.30%. The ten undefined records are retained in the all-record denominator and excluded only from the finite-metric denominator. This supersedes the older 365-finite/5-undefined figures for this rerun. Retain the raw files, regenerated summary, workflow logs, source/configuration identity, and output hashes with the run evidence; record completeness is not by itself evidence of predictive superiority.

## 2. Core-15 five-system — `exp1_five`

### 2.1 Dispatch the five intended seeds

The workflow metadata sets the default for `exp1_five` to seed 42, but its `seeds` input overrides that default. Set the full seed list explicitly and disable checkpoint resume so this is a fresh execution:

```bash
gh workflow run "$WF" \
  --repo "$REPO" --ref "$REF" \
  -f experiment=exp1_five \
  -f seeds=42,99,123,777,2024 \
  -f resume=false \
  -f archive_isolated=true
```

This asks the workflow to execute the five-system Core-15 protocol for the five listed seeds. Do not confuse the five systems/methods with five independent seeds.

### 2.2 Watch and inspect

```bash
gh run list --repo "$REPO" --workflow "$WF" --branch "$REF" --limit 10
gh run watch <RUN_ID> --repo "$REPO" --exit-status
gh run view <RUN_ID> --repo "$REPO" --log
gh run download <RUN_ID> --repo "$REPO" --dir "artifacts/exp1_five-<RUN_ID>"
```

After the workflow commits results, inspect the canonical result directory:

```bash
FIVE_DIR="hypatiax/data/results/five_systems/exp1_five"
find "$FIVE_DIR" -maxdepth 3 -type f -print | sort
```

**Acceptance:** the provenance must identify each requested seed, source revision, clean/dirty state, run ID, configuration and output file. Confirm that each seed has all 15 Core-15 equations and the five intended methods. If the workflow emits only one seed or overwrites earlier seed outputs, stop: do not aggregate or call the result five-seed evidence until the output-isolation issue is fixed.

The existing seed-42 artifact with `git_dirty=true` remains historical evidence; do not overwrite its provenance or describe it as a clean multi-seed run.

## 3. DeFi three-arm statistical ablation — 40/60 and 80/20

The workflow's DeFi runner supports a one-case smoke mode and a full 74-case mode. For a full run, leaving `aggregate_run_id` blank activates the automatic A→B→C→D family chain and generates a campaign ID. Run the two split protocols as separate campaigns.

### 3.1 Smoke-test 40/60

```bash
gh workflow run "$WF" \
  --repo "$REPO" --ref "$REF" \
  -f experiment=exp1_hypatiax_stats_4060_seeds \
  -f defi_stats_full_run=false \
  -f defi_stats_config="Value at Risk at 95%:100:20:300"
```

Inspect the Actions run and verify that the three arms are present, LLM-enabled state is correct, and all arms share the same data and split hashes. The smoke run is not part of the full statistical aggregate.

### 3.2 Full 40/60 campaign (automatic A–D)

Only after the smoke test passes:

```bash
gh workflow run "$WF" \
  --repo "$REPO" --ref "$REF" \
  -f experiment=exp1_hypatiax_stats_4060_seeds \
  -f defi_stats_full_run=true \
  -f defi_stats_config="Value at Risk at 95%:100:20:300"
```

Leave `aggregate_run_id` empty. Do not append a family suffix to `defi_stats_config`; the workflow generates a campaign ID and chains families A, B, C, and D after successful checkpoints.

### 3.3 Smoke-test and full 80/20 campaign

Smoke:

```bash
gh workflow run "$WF" \
  --repo "$REPO" --ref "$REF" \
  -f experiment=exp1_hypatiax_stats_8020_seeds \
  -f defi_stats_full_run=false \
  -f defi_stats_config="Value at Risk at 95%:100:20:300"
```

After validating the smoke run, dispatch the full campaign:

```bash
gh workflow run "$WF" \
  --repo "$REPO" --ref "$REF" \
  -f experiment=exp1_hypatiax_stats_8020_seeds \
  -f defi_stats_full_run=true \
  -f defi_stats_config="Value at Risk at 95%:100:20:300"
```

**Run the full 40/60 and 80/20 campaigns sequentially**, not concurrently, unless compute/API capacity has been explicitly approved. Each full campaign includes five seeds and the three arms.

### 3.4 Monitor the automatic A–D chain

List recent runs and identify the campaign ID shown in each run title:

```bash
gh run list --repo "$REPO" --workflow "$WF" --branch "$REF" --limit 40
```

The parent dispatch starts family A; subsequent family runs are chained by successful checkpoint completion. Watch each campaign run until the D family and aggregate finish. To inspect one run:

```bash
gh run watch <RUN_ID> --repo "$REPO" --exit-status
gh run view <RUN_ID> --repo "$REPO" --log
gh run download <RUN_ID> --repo "$REPO" --dir "artifacts/defi-<RUN_ID>"
```

For each split, require all four family checkpoints, all five seed workers, the final strict aggregate, and the committed manifest/CSV/JSON/Markdown report. A green family A run alone is not a completed experiment.

### 3.5 Optional manual family recovery

Normally use the automatic campaign above. If a family must be recovered manually, the workflow supports an explicit safe campaign ID and family letter. Reuse the exact same campaign ID for all families of that split, and dispatch A, B, C, D in order:

```bash
CAMPAIGN="defi74-4060-recovery-001"   # use a unique ID for this recovery
# Family A:
gh workflow run "$WF" --repo "$REPO" --ref "$REF" \
  -f experiment=exp1_hypatiax_stats_4060_seeds \
  -f aggregate_run_id="$CAMPAIGN" \
  -f defi_stats_full_run=true \
  -f defi_stats_config="Value at Risk at 95%:100:20:300:A"
# Wait for A and its five seed workers/checkpoints to succeed before B.
# Repeat the same command with :B, then :C, then :D.
```

For an intentional family restart, add `-f force_rerun=true` to that family dispatch. Rerunning A restarts the campaign; rerunning B/C/D preserves predecessor families and invalidates that family and all later families. Do not force-rerun a family just to retry a failed downstream job without first checking the campaign checkpoint branch.

For 80/20, use a distinct campaign ID and change the experiment ID to `exp1_hypatiax_stats_8020_seeds`.

## 4. Common run inspection commands

List recent runs:

```bash
gh run list --repo "$REPO" --workflow "$WF" --branch "$REF" --limit 50
```

View run metadata and jobs:

```bash
gh run view <RUN_ID> --repo "$REPO"
gh run view <RUN_ID> --repo "$REPO" --json databaseId,displayTitle,status,conclusion,headSha,headBranch,jobs
```

Watch until completion (non-zero exit for a failed run):

```bash
gh run watch <RUN_ID> --repo "$REPO" --exit-status
```

Download uploaded artifacts:

```bash
mkdir -p "artifacts/run-<RUN_ID>"
gh run download <RUN_ID> --repo "$REPO" --dir "artifacts/run-<RUN_ID>"
```

After workflow commits, update the local checkout before auditing files:

```bash
git fetch origin "$REF"
git switch "$REF"
git pull --ff-only origin "$REF"
git status --short
```

## 5. Final evidence acceptance checklist

- [ ] Every run is pinned to the intended branch and source SHA.
- [ ] Run ID, attempt, source revision, configuration, package/runtime versions, and output hashes are retained.
- [ ] `exp1b_pca`: all 370 equation-seed records validate; denominator and finite-score coverage are separate.
- [ ] `exp1_five`: all five requested seeds × 15 equations × five systems are present, with seed-specific provenance and no silent overwrites.
- [ ] DeFi 40/60: A–D complete; five seeds × 74 equations × three arms validated.
- [ ] DeFi 80/20: A–D complete; five seeds × 74 equations × three arms validated.
- [ ] For each DeFi equation-seed unit, dataset, target, train, validation and test hashes match across all three arms.
- [ ] Failed attempts and non-finite scores remain in the denominator/coverage report; no failures are silently dropped or assigned fabricated scores.
- [ ] Aggregates and manuscript tables are regenerated from the newly validated raw artifacts.
- [ ] Historical results remain distinguishable from fresh rerun results.

## 6. Important scientific scope reminders

- `exp1b_pca` is the transductive PCA-directed 40/60 experiment. Preserve that qualification.
- `exp1_five` is the five-system Core-15 comparison; only the explicitly run seeds establish seed replication.
- The DeFi `hypatia` versus `hypatia_nollm` contrast isolates enabling LLM proposal generation within the symbolic-discovery pipeline. Neither arm trains an independent NN.
- The DeFi statistical ablation is not an LLM-only versus NN-only experiment and does not evaluate an LLM–NN blend.
- Keep the separate random-40/60 component reconstruction separate from these three reruns.
- Do not claim a rerun is complete until its raw artifacts, manifests, provenance and regenerated aggregate have been inspected.
