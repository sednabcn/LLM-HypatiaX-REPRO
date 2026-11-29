#!/usr/bin/env bash
# exp1_8020_seeds helper - DeFi all-74 benchmark with the seeded RANDOM 80/20 split
# (v3c's native protocol). Parallel to run_exp1_4060_seeds.sh.
#
#   run_exp1_8020_seeds.sh <seed>   run one seed (used by the workflow matrix job)
#   run_exp1_8020_seeds.sh          run all five seeds sequentially (used by run_all.sh --step exp1_8020_seeds)
#
# Each seed runs into its own scratch directory; only the final per-case results file is
# copied into the shared result directory, so a fresh run of one seed can never clear
# or overwrite a sibling seed's committed output.
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
cd "${REPO_ROOT}"
RESULTS_DIR="${RESULTS_DIR:-hypatiax/data/results}"
EXPERIMENTS_DIR="${EXPERIMENTS_DIR:-${REPO_ROOT}/hypatiax/experiments/benchmarks}"
SCRIPT="${EXPERIMENTS_DIR}/hypatiax_defi_benchmark_v3c.py"
OUT_DIR="${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi_random_8020"
SEEDS=(42 99 123 777 2024)
[[ $# -ge 1 ]] && SEEDS=("$1")

[[ -f "${SCRIPT}" ]] || { echo "::error::exp1_8020_seeds: benchmark script not found: ${SCRIPT}"; exit 1; }
mkdir -p "${OUT_DIR}"

# Pass only the flags this script's parser actually knows; env-based output redirection
# (OUT_BASE / RESULT_SUBDIR) is always set as well, so either mechanism lands in the scratch dir.
HELP_TEXT="$(python3 "${SCRIPT}" --help 2>&1 || true)"

for SEED in "${SEEDS[@]}"; do
  SUFFIX=""; [[ "${SEED}" == "42" ]] || SUFFIX="_seed${SEED}"
  SCRATCH="${RUNNER_TEMP:-/tmp}/exp1_8020_seed${SEED}"
  rm -rf "${SCRATCH}"; mkdir -p "${SCRATCH}"
  ARGS=()
  grep -q -- '--output-dir' <<<"${HELP_TEXT}" && ARGS+=(--output-dir "${SCRATCH}")
  grep -q -- '--force-fresh' <<<"${HELP_TEXT}" && ARGS+=(--force-fresh)

  echo "[exp1_8020_seeds] seed ${SEED}: random 80/20 split, all 74 equations -> scratch ${SCRATCH}"
  RC=0
  PYSR_SEED="${SEED}" EXPERIMENT_SEED="${SEED}" NN_SEED="${SEED}" DEFI_SEEDS="${SEED}" \
  OUT_BASE="${SCRATCH}" RESULT_SUBDIR="." NUMERICAL_ONLY="true" \
    python3 "${SCRIPT}" "${ARGS[@]}" 2>&1 | tee "${SCRATCH}/run.log" || RC=${PIPESTATUS[0]}
  RC="${RC:-0}"
  cp -f "${SCRATCH}/run.log" "${OUT_DIR}/exp1_8020_seed${SEED}_run.log"
  if [[ "${RC}" -ne 0 ]]; then
    echo "::error::exp1_8020_seeds seed ${SEED}: ${SCRIPT##*/} exited ${RC}"; exit "${RC}"
  fi

  mapfile -t FOUND < <(find "${SCRATCH}" -maxdepth 3 -type f -name '*results*.json' \
      ! -name '*checkpoint*' ! -name '*disclosure*' ! -name '*summary*' | sort)
  if [[ "${#FOUND[@]}" -ne 1 ]]; then
    echo "::error::exp1_8020_seeds seed ${SEED}: expected exactly one results JSON in ${SCRATCH}, found ${#FOUND[@]}:"
    printf '  %s\n' "${FOUND[@]:-<none>}"; exit 1
  fi
  # Validate the scratch file first; it is copied into the shared directory only if it passes.
  python3 "${REPO_ROOT}/scripts/ci/exp1_8020_seed_outputs.py" validate \
    --source "${FOUND[0]}" \
    --destination "${OUT_DIR}/hypatiax_defi_benchmark_v3c_8020_results${SUFFIX}.json" \
    --seed "${SEED}" --log "${SCRATCH}/run.log"
done

# A full sequential run (no seed argument) also writes the five-seed summary + disclosure.
if [[ $# -eq 0 ]]; then
  python3 "${REPO_ROOT}/scripts/ci/exp1_8020_seed_outputs.py" finalize --directory "${OUT_DIR}"
fi
