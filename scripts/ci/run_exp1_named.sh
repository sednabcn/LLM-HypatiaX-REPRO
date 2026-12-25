#!/usr/bin/env bash
# run_exp1_named.sh - run one planner exp1* experiment with ITS OWN defaults.
#
#   run_exp1_named.sh <experiment_id> [seed]     (no seed = every default seed, sequentially)
#   DRY_RUN=1 run_exp1_named.sh <experiment_id>   print the commands only
#
# Covers the experiments that run_all.sh had no step for: exp1-provenance, exp1b_seeds,
# exp1_pca_seeds, exp1_pca_8020_seeds, the three exp1_ablation_matrix_* arms and the failure-dataset
# experiments exp1_failure_seeds / exp1_failure_pca_seeds. Scripts,
# default seeds, split and result directory all come from .github/config/planner_exp1_map.json
# (the single mapping); results always land under hypatiax/data/results/<result_subdir>.
set -euo pipefail

EXP="${1:?usage: run_exp1_named.sh <experiment_id> [seed]}"
ONE_SEED="${2:-}"
REPO_ROOT="${REPO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
cd "${REPO_ROOT}"
RESULTS_DIR="${RESULTS_DIR:-${REPO_ROOT}/hypatiax/data/results}"
CFG="${REPO_ROOT}/.github/config/planner_exp1_map.json"
DRY_RUN="${DRY_RUN:-0}"

field() {  # field <name>  -> value of that key for $EXP ("" if absent)
  python3 - "$CFG" "$EXP" "$1" <<'PY'
import json, sys
cfg, exp, key = sys.argv[1:4]
for e in json.load(open(cfg))["experiments"]:
    if e["experiment_id"] == exp:
        v = e.get(key, "")
        print(v if not isinstance(v, bool) else str(v).lower())
        break
else:
    sys.exit(f"unknown exp1 experiment: {exp}")
PY
}
act() { if [[ "${DRY_RUN}" == "1" ]]; then printf '[dry-run] %s\n' "$*"; else "$@"; fi; }

SCRIPT_REL="$(field script)"
SEEDS_DEFAULT="$(field default_seeds)"
SUBDIR="$(python3 .github/scripts/result_subdir_map.py "${EXP}")"
SPLIT="$(field split_protocol)"
ARM="$(field arm)"
IFS=',' read -r -a SEEDS <<< "${ONE_SEED:-${SEEDS_DEFAULT}}"
echo "[${EXP}] script=${SCRIPT_REL} seeds=${SEEDS[*]} results=${RESULTS_DIR}/${SUBDIR}"

RC=0
for SEED in "${SEEDS[@]}"; do
  case "${EXP}" in
    exp1-provenance|exp1b_seeds)
      OUT="${RESULTS_DIR}/${SUBDIR}"
      [[ "${EXP}" == "exp1-provenance" ]] && OUT="${OUT}/run-${GITHUB_RUN_ID:-local}-attempt-${GITHUB_RUN_ATTEMPT:-1}"
      act mkdir -p "${OUT}"
      act env DEFI_SEEDS="${SEED}" SHARD_SEEDS="${SEED}" PYSR_SEED="${SEED}" EXPERIMENT_SEED="${SEED}" \
        NN_SEED="${SEED}" RESULTS_DIR="${RESULTS_DIR}" OUT_BASE="${RESULTS_DIR}" NUMERICAL_ONLY=true \
        python3 "${SCRIPT_REL}" --output-dir "${OUT}"
      ;;
    exp1_pca_seeds|exp1_pca_8020_seeds)
      # scratch first: --force-fresh must never clear sibling seeds' committed results
      SCRATCH="${RUNNER_TEMP:-/tmp}/${EXP}_seed${SEED}"
      DEST="${RESULTS_DIR}/${SUBDIR}"
      act rm -rf "${SCRATCH}"; act mkdir -p "${SCRATCH}" "${DEST}"
      act env DEFI_SEEDS="${SEED}" SHARD_SEEDS="${SEED}" PYSR_SEED="${SEED}" EXPERIMENT_SEED="${SEED}" \
        NN_SEED="${SEED}" RESULTS_DIR="${RESULTS_DIR}" OUT_BASE="${RESULTS_DIR}" NUMERICAL_ONLY=true \
        python3 "${SCRIPT_REL}" --output-dir "${SCRATCH}" --force-fresh
      if [[ "${DRY_RUN}" != "1" ]]; then
        while IFS= read -r f; do
          bn="$(basename "${f}")"
          case "${bn}" in *checkpoint*|*disclosure*|*summary*) continue ;; esac
          [[ "${bn}" =~ seed${SEED}([^0-9]|$) ]] || bn="${bn%.json}_seed${SEED}.json"
          cp -v "${f}" "${DEST}/${bn}"
        done < <(find "${SCRATCH}" -maxdepth 1 -type f -name '*.json' | sort)
      fi
      ;;
    exp1_ablation_matrix_pysr_only|exp1_ablation_matrix_hypatia_nollm|exp1_ablation_matrix_hypatia)
      act env CORE15_ARM="${ARM}" EXP1_SPLIT_PROTOCOL="${EXP1_SPLIT_PROTOCOL:-${SPLIT}}" \
        CORE15_MATRIX_RUN_ID="${CORE15_MATRIX_RUN_ID:-local}" SHARD_SEEDS="${SEED}" PYSR_SEED="${SEED}" \
        RESULTS_DIR="${RESULTS_DIR}" OUT_BASE="${RESULTS_DIR}" NUMERICAL_ONLY=true \
        bash "${REPO_ROOT}/run_all.sh" --step exp1_ablation_matrix_child
      ;;
    exp1_failure_seeds|exp1_failure_pca_seeds)
      # literature-failure protocol (341 equations, protocol far-region split); STRATA="controls ..." narrows it
      VARIANT="$(field variant)"
      DEST="${RESULTS_DIR}/${SUBDIR}"
      [[ -n "${CHUNK_SIZE:-}" ]] && DEST="${DEST}/chunks"   # CI: one 15-case chunk per job
      act mkdir -p "${DEST}"
      # shellcheck disable=SC2086
      act env PYSR_SEED="${SEED}" EXPERIMENT_SEED="${SEED}" NN_SEED="${SEED}" HYPATIAX_ENGINE_SEED="${SEED}" \
        RESULTS_DIR="${RESULTS_DIR}" OUT_BASE="${RESULTS_DIR}" NUMERICAL_ONLY=true \
        python3 "${SCRIPT_REL}" --variant "${VARIANT}" --seed "${SEED}" --output-dir "${DEST}" \
        ${STRATA:+--strata ${STRATA}} ${RESUME:+--resume} \
        ${CHUNK_SIZE:+--chunk-size ${CHUNK_SIZE} --chunk-index ${CHUNK_INDEX:-0}}
      ;;
    exp1_v4_failure)
      # One LLM call per equation per seed. A failed seed does not stop the others.
      V4C_SET="${V4C_SET:-pilot}"
      OUT="${RESULTS_DIR}/${SUBDIR}/${V4C_SET}"
      # shellcheck disable=SC2086
      act python3 -m hypatiax.experiments.benchmarks.hypatiax_defi_benchmark_v4c \
        --set "${V4C_SET}" --seeds "${SEED}" --out-dir "${OUT}/seed${SEED}" ${RESUME:+--resume} \
        ${SHARD:+--shard ${SHARD}} ${PRIOR_DIR:+--prior "${PRIOR_DIR}"} \
        ${BUDGET_S:+--budget-s ${BUDGET_S}} ${RETRY_TIMEOUT_S:+--retry-timeout-s ${RETRY_TIMEOUT_S}} || RC=1
      ;;
    *)
      echo "run_exp1_named.sh handles only experiments without a dedicated run_all.sh step; use: run_all.sh --step ${EXP}" >&2
      exit 2 ;;
  esac
done

if [[ "${EXP}" == "exp1_v4_failure" && -z "${ONE_SEED}" ]]; then
  OUT="${RESULTS_DIR}/${SUBDIR}/${V4C_SET}"
  act python3 -m hypatiax.experiments.benchmarks.hypatiax_defi_benchmark_v4c \
    --set "${V4C_SET}" --seeds "${SEEDS[@]}" --merge "${OUT}" --out-dir "${OUT}" || RC=1
fi
exit "${RC}"
