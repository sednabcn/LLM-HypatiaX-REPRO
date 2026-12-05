#!/usr/bin/env bash
set -euo pipefail

: "${REPO_ROOT:?REPO_ROOT must be set by run_all.sh}"
: "${RESULTS_DIR:?RESULTS_DIR must be set by run_all.sh}"
EXPERIMENTS_DIR="${EXPERIMENTS_DIR:-${REPO_ROOT}/hypatiax/experiments/benchmarks}"
OUTPUT_DIR="${RESULTS_DIR}/comparison_results/noise-noiseless/15_pca"
RUN_ID="${GITHUB_RUN_ID:-local}_attempt_${GITHUB_RUN_ATTEMPT:-1}_$$"
SCRATCH_ROOT="${RUNNER_TEMP:-/tmp}/exp1b_pca_seed_workers_${RUN_ID}"
STAGING_DIR="${OUTPUT_DIR}/.exp1b_pca_staging_${RUN_ID}"
RUN_LOG="${SCRATCH_ROOT}/exp1b_pca_run.log"
VALIDATOR="${REPO_ROOT}/scripts/ci/exp1b_pca_seed_outputs.py"
BENCHMARK="${EXPERIMENTS_DIR}/hypatiax_defi_benchmark_pca.py"
SEEDS=(42 99 123 777 2024)

mkdir -p "${OUTPUT_DIR}" "${SCRATCH_ROOT}" "${STAGING_DIR}"
: > "${RUN_LOG}"
cleanup() {
  rm -rf "${SCRATCH_ROOT}" "${STAGING_DIR}"
}
trap cleanup EXIT

# Build and validate a complete replacement set away from the canonical files.
# A failed seed or failed validation leaves the previously committed set intact.
for seed in "${SEEDS[@]}"; do
  scratch="${SCRATCH_ROOT}/seed${seed}"
  mkdir -p "${scratch}"
  echo "[exp1b_pca] Running all 74 PCA cases for seed ${seed}"
  DEFI_SEEDS="${seed}" \
  PYSR_SEED="${seed}" \
  EXPERIMENT_SEED="${seed}" \
  NN_SEED="${seed}" \
  HYPATIAX_ENGINE_SEED="${seed}" \
  TASK_IDS="" SHARD_IDS="" DOMAIN_FILTER="" DEFI_TASK_FILTER="" \
  ONE_EQUATION="" CASE_RANGE_START="" CASE_RANGE_END="" \
    python3 "${BENCHMARK}" --output-dir "${scratch}" --force-fresh \
      2>&1 | tee -a "${RUN_LOG}"

  if [[ "${seed}" == "42" ]]; then
    source_file="${scratch}/hypatiax_defi_benchmark_pca_results.json"
  else
    source_file="${scratch}/hypatiax_defi_benchmark_pca_results_seed${seed}.json"
  fi
  python3 "${VALIDATOR}" validate \
    --source "${source_file}" \
    --destination "${STAGING_DIR}/hypatiax_defi_benchmark_pca_results_seed${seed}.json" \
    --seed "${seed}"
done

python3 "${VALIDATOR}" finalize --directory "${STAGING_DIR}"

# Preflight the entire replacement set before touching any canonical artifact.
for seed in "${SEEDS[@]}"; do
  test -s "${STAGING_DIR}/hypatiax_defi_benchmark_pca_results_seed${seed}.json"
done
test -s "${STAGING_DIR}/exp1b_pca_summary.json"
test -s "${STAGING_DIR}/split_protocol_disclosure.json"

# Staging lives under OUTPUT_DIR, so each rename is same-filesystem and atomic.
for seed in "${SEEDS[@]}"; do
  mv -f "${STAGING_DIR}/hypatiax_defi_benchmark_pca_results_seed${seed}.json" \
    "${OUTPUT_DIR}/hypatiax_defi_benchmark_pca_results_seed${seed}.json"
done
mv -f "${STAGING_DIR}/exp1b_pca_summary.json" "${OUTPUT_DIR}/exp1b_pca_summary.json"
mv -f "${STAGING_DIR}/split_protocol_disclosure.json" "${OUTPUT_DIR}/split_protocol_disclosure.json"
cp "${RUN_LOG}" "${RESULTS_DIR}/.exp1b_pca_run.log.tmp"
mv -f "${RESULTS_DIR}/.exp1b_pca_run.log.tmp" "${RESULTS_DIR}/exp1b_pca_run.log"

echo "[exp1b_pca] Verified and promoted isolated results for all five seeds."
find "${OUTPUT_DIR}" -maxdepth 1 -type f -name 'hypatiax_defi_benchmark_pca_results_seed*.json' -print | sort
