#!/usr/bin/env bash
# Run the Exp2 far-region protocol for exactly Feynman III.7.38 (Rabi frequency).
# This is intentionally a one-equation, six-method run with fresh LLM calls.
set -Eeuo pipefail

if REPO_ROOT_FROM_GIT="$(git rev-parse --show-toplevel 2>/dev/null)"; then
  REPO_ROOT="${REPO_ROOT_FROM_GIT}"
else
  REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
fi
cd "${REPO_ROOT}"

EQUATION_NAME="III.7.38"
EQUATION_LABEL="Rabi frequency of two-level atom in magnetic field"
FEYNMAN_ID="III.7.38"
DOMAIN="feynman_quantum"
SAMPLES="${FEYNMAN_SAMPLES:-160}"
PYSR_TIMEOUT="${FEYNMAN_TIMEOUT:-1100}"
METHOD_TIMEOUT="${METHOD_TIMEOUT:-900}"
POPULATIONS="${PYSR_POPULATIONS:-30}"
OUTPUT_ROOT="${RESULTS_DIR:-${REPO_ROOT}/hypatiax/data/results/comparison_results/feynman-tests}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUTPUT_DIR="${1:-${OUTPUT_ROOT}/exp2_extrap_rabi_${STAMP}}"

[[ -n "${ANTHROPIC_API_KEY:-}" ]] || {
  echo "ERROR: ANTHROPIC_API_KEY is required for the live-LLM six-method comparison." >&2
  exit 2
}
[[ "${SAMPLES}" =~ ^[0-9]+$ && "${SAMPLES}" -ge 20 ]] || {
  echo "ERROR: FEYNMAN_SAMPLES must be an integer >= 20." >&2
  exit 2
}
[[ "${PYSR_TIMEOUT}" =~ ^[0-9]+$ && "${METHOD_TIMEOUT}" =~ ^[0-9]+$ ]] || {
  echo "ERROR: timeout values must be positive integers." >&2
  exit 2
}
[[ ! -e "${OUTPUT_DIR}" ]] || {
  echo "ERROR: output directory already exists; refusing to reuse results/checkpoints: ${OUTPUT_DIR}" >&2
  exit 2
}
mkdir -p "${OUTPUT_DIR}"

export PYTHONPATH="${REPO_ROOT}${PYTHONPATH:+:${PYTHONPATH}}"
export PYTHON_JULIACALL_HANDLE_SIGNALS="${PYTHON_JULIACALL_HANDLE_SIGNALS:-yes}"
export FEYNMAN_PYSR_TIMEOUT="${PYSR_TIMEOUT}"
export FEYNMAN_METHOD_TIMEOUT="${METHOD_TIMEOUT}"
export JOB_DEADLINE="${JOB_DEADLINE:-19800}"
export HYPATIAX_ENGINE_SEED="${HYPATIAX_ENGINE_SEED:-42}"
export PYSR_SEED="${PYSR_SEED:-42}"
unset HYPATIAX_LLM_CACHE_DIR HYPATIAX_LLM_REPLAY_DIR HYPATIAX_LLM_FREEZE_CACHE

python3 "${REPO_ROOT}/hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py" \
  --benchmark feynman \
  --domain "${DOMAIN}" \
  --test "${EQUATION_NAME}" \
  --extrap \
  --extrap-multiplier "${EXTRAP_MULTIPLIER:-2.0}" \
  --extrap-train-frac "${EXTRAP_TRAIN_FRAC:-0.8}" \
  --samples "${SAMPLES}" \
  --pysr-timeout "${PYSR_TIMEOUT}" \
  --method-timeout "${METHOD_TIMEOUT}" \
  --populations "${POPULATIONS}" \
  --parsimony 0.01 \
  --use-transcendental-compositions \
  --nn-seeds 3 \
  --noiseless \
  --threshold 0.999999 \
  --no-llm-cache \
  --no-checkpoint \
  --hybrid-implementation v50_2 \
  --output-dir "${OUTPUT_DIR}" \
  2>&1 | tee "${OUTPUT_DIR}/rabi_frequency_only.log"

python3 - "${OUTPUT_DIR}" "${EQUATION_LABEL}" "${FEYNMAN_ID}" <<'PY'
import json
import sys
from pathlib import Path

out_dir, equation_name, feynman_id = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
manifest = {
    "experiment": "exp2_feynman_extrap_rabi_only",
    "status": "runner_completed",
    "equation_name": equation_name,
    "feynman_id": feynman_id,
    "domain": "feynman_quantum",
    "protocol": "Exp2 Feynman far-region extrapolation",
    "methods": [
        "PureLLM Baseline",
        "ImprovedNN",
        "EnhancedHybridSystemDeFi",
        "HybridSystemLLMNN",
        "SymbolicEngineWithLLM",
        "HybridDiscoverySystem v50_2",
    ],
    "llm_cache": "disabled",
    "checkpointing": "disabled",
    "output_dir": str(out_dir.resolve()),
}
(out_dir / "rabi_frequency_only_manifest.json").write_text(
    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
)
print(f"One-equation run output: {out_dir}")
print(f"Target: Feynman {feynman_id} — {equation_name}")
PY
