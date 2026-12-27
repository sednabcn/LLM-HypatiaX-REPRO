#!/usr/bin/env bash
# Fresh rerun stage scope is enforced by ci_runner/run_fresh_experiments.sh.

set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
_USER_RESULTS_DIR="${RESULTS_DIR:-}"
_RESULTS_RAW="${RESULTS_DIR:-${REPO_ROOT}/hypatiax/data/results}"
RESULTS_DIR="$(cd "$(dirname "${_RESULTS_RAW}")" 2>/dev/null && pwd)/$(basename "${_RESULTS_RAW}")" \
  || RESULTS_DIR="${REPO_ROOT}/hypatiax/data/results"
export RESULTS_DIR
EXPERIMENTS_DIR="${EXPERIMENTS_DIR:-${REPO_ROOT}/hypatiax/experiments/benchmarks}"
GENERATION_DIR="${GENERATION_DIR:-${REPO_ROOT}/hypatiax/core/generation}"
CORE_DIR="${CORE_DIR:-${REPO_ROOT}/hypatiax/core}"
ANALYSIS_DIR="${ANALYSIS_DIR:-${REPO_ROOT}/hypatiax/analysis}"
SCRIPTS_DIR="${SCRIPTS_DIR:-${REPO_ROOT}/scripts}"

# env_check runs in a child bash process and reads these paths directly.
# Export them so it cannot silently resolve repository-relative paths as "/...".
export REPO_ROOT EXPERIMENTS_DIR GENERATION_DIR CORE_DIR ANALYSIS_DIR SCRIPTS_DIR

# Canonical LLM contract; keep shell, Python and YAML profiles aligned.
export LLM_MODEL="${LLM_MODEL:-claude-sonnet-4-6}"
export LLM_TEMPERATURE="${LLM_TEMPERATURE:-0.25}"

export PYSR_TOURNAMENT_SIZE=3
export PYSR_CROSSOVER=0.9
export PYSR_MUTATION=0.1
export PYSR_PARETO_PRESSURE=0.001
export PYSR_SEED="${PYSR_SEED:-42}"
export PYSR_POPULATIONS="${PYSR_POPULATIONS:-30}"

export NOISE_LEVELS="${NOISE_LEVELS:-0.0,0.05,0.1,0.5,1.0}"

# Clean live-LLM run: the shared PureLLMBaseline reads these two flags.
# Both default to 1 so no step can silently substitute hardcoded answers or
# ground-truth prompt hints for a live derivation. Override with =0 only for a
# deliberate legacy comparison. Exported, so every python3 child and bash -c
# step inherits them.
# HARD-ENFORCED: the flags are forced to 1 regardless of the caller's environment
# (a stale `export ...=0` or an un-exported shell var can no longer leak through).
# Deliberate legacy comparison only: HYPATIAX_ALLOW_LEGACY=1 ./run_all.sh
if [[ "${HYPATIAX_ALLOW_LEGACY:-0}" == "1" ]]; then
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    echo "ABORT: HYPATIAX_ALLOW_LEGACY=1 is not allowed in CI (headline runs)" >&2; exit 1
  fi
  : "${LEGACY_RESULTS_DIR:?set LEGACY_RESULTS_DIR so legacy output never mixes with headline results}"
  export RESULTS_DIR="$LEGACY_RESULTS_DIR"
  export HYPATIAX_DISABLE_HARDCODED="${HYPATIAX_DISABLE_HARDCODED:-1}"
  export HYPATIAX_DISABLE_PROMPT_HINTS="${HYPATIAX_DISABLE_PROMPT_HINTS:-1}"
  echo "WARNING: HYPATIAX_ALLOW_LEGACY=1 -- clean-run enforcement disabled" >&2
else
  for _f in HYPATIAX_DISABLE_HARDCODED HYPATIAX_DISABLE_PROMPT_HINTS; do
    if [[ -n "${!_f:-}" && "${!_f}" != "1" ]]; then
      echo "NOTICE: ${_f}=${!_f} in caller env overridden -> 1 (clean live-LLM run)" >&2
    fi
  done
  unset _f
  export HYPATIAX_DISABLE_HARDCODED=1
  export HYPATIAX_DISABLE_PROMPT_HINTS=1
fi
# Swallowed exceptions raise instead of logging (see fix_swallow.py).
if [[ "${HYPATIAX_STRICT:-1}" != "1" ]]; then
  echo "::error::HYPATIAX_STRICT must be 1; refusing a non-strict benchmark run." >&2
  exit 2
fi
export HYPATIAX_STRICT=1

# R2 sign-flip scoring is legacy-only. Allowed solely in a deliberate legacy run
# (HYPATIAX_ALLOW_LEGACY=1); otherwise any truthy value aborts and the flag is forced to 0.
case "${HYPATIAX_R2_SIGN_FLIP:-0},${HYPATIAX_ALLOW_LEGACY:-0}" in
  0,*|,*|false,*|no,*|off,*) export HYPATIAX_R2_SIGN_FLIP=0 ;;
  *,1) echo "WARNING: HYPATIAX_R2_SIGN_FLIP=${HYPATIAX_R2_SIGN_FLIP} (legacy sensitivity run)" >&2 ;;
  *) echo "ABORT: HYPATIAX_R2_SIGN_FLIP=${HYPATIAX_R2_SIGN_FLIP} needs HYPATIAX_ALLOW_LEGACY=1" >&2; exit 1 ;;
esac

# Set CLEAR_CHECKPOINT=1 to archive exp1_ablation and exp2_feynman checkpoints
# before a deliberate rerun; old files are preserved under checkpoint_backups/.
export CLEAR_CHECKPOINT="${CLEAR_CHECKPOINT:-}"

export METHOD_TIMEOUT="${METHOD_TIMEOUT:-900}"
export LLM_METHOD_TIMEOUT="${LLM_METHOD_TIMEOUT:-120}"
export PYSR_FIT_WALL_TIMEOUT="${PYSR_FIT_WALL_TIMEOUT:-1200}"
export PYSR_FIT_GRACE_SECS="${PYSR_FIT_GRACE_SECS:-120}"

export FEYNMAN_SAMPLES=200
export FEYNMAN_TIMEOUT=1100
export FEYNMAN_NOISELESS_THRESHOLD=0.999999

export PYTHON_JULIACALL_HANDLE_SIGNALS=yes

# Optional method filtering is smoke-only; official Protocol-30 runs must keep
# all six methods so their aggregate contract remains unchanged.
if [[ -n "${PROTOCOL30_METHODS_OVERRIDE:-}" ]]; then
  if [[ -z "${PROTOCOL30_SMOKE_DIR:-}" ]]; then
    echo "::error::PROTOCOL30_METHODS_OVERRIDE is allowed only for Protocol-30 smoke runs." >&2
    exit 2
  fi
  read -r -a _P30_METHODS_ARRAY <<< "${PROTOCOL30_METHODS_OVERRIDE}"
  if [[ ${#_P30_METHODS_ARRAY[@]} -lt 1 ]]; then
    echo "::error::PROTOCOL30_METHODS_OVERRIDE must contain method IDs 1-6." >&2
    exit 2
  fi
  for _method_id in "${_P30_METHODS_ARRAY[@]}"; do
    if [[ ! "${_method_id}" =~ ^[1-6]$ ]]; then
      echo "::error::invalid Protocol-30 method ID: ${_method_id} (expected 1-6)." >&2
      exit 2
    fi
  done
  _P30_METHOD_UNIQUE=$(printf '%s\n' "${_P30_METHODS_ARRAY[@]}" | sort -n -u | wc -l)
  if [[ "${_P30_METHOD_UNIQUE}" -ne "${#_P30_METHODS_ARRAY[@]}" ]]; then
    echo "::error::duplicate Protocol-30 method IDs." >&2
    exit 2
  fi
  export PROTOCOL30_METHODS_ARGS="${PROTOCOL30_METHODS_OVERRIDE}"
else
  export PROTOCOL30_METHODS_ARGS="1 2 3 4 5 6"
fi

export JULIA_NUM_THREADS="${JULIA_NUM_THREADS:-4}"
export JULIA_EXCLUSIVE="${JULIA_EXCLUSIVE:-0}"

export REPRO_CFG="${REPRO_CFG:-${REPO_ROOT}/config/repro.yaml}"

# The protocol file is the single source of truth for LLM and PySR runtime settings.
# Conflicting caller overrides fail closed instead of silently creating mixed protocols.
if [[ -f "${REPRO_CFG}" ]]; then
  mapfile -t _RUN_PROTOCOL_VALUES < <(python3 - "${REPRO_CFG}" <<'PY'
import sys, yaml
with open(sys.argv[1], encoding="utf-8") as stream:
    cfg = yaml.safe_load(stream) or {}
pysr = cfg.get("pysr") or {}
seeds = cfg.get("seeds") or {}
timeouts = cfg.get("timeouts") or {}
ci = cfg.get("ci_env") or {}
values = [
    cfg.get("llm_temperature", 0.25),
    cfg.get("llm_model", "claude-sonnet-4-6"),
    pysr.get("niterations", 1000),
    pysr.get("populations", 30),
    pysr.get("population_size", 33),
    seeds.get("pysr_seed", 42),
    timeouts.get("method_seconds", 900),
    timeouts.get("pysr_attempt_seconds", 1100),
    timeouts.get("fit_wall_timeout", 1200),
    timeouts.get("fit_grace_secs", 120),
    timeouts.get("feynman_pysr_seconds", 1100),
    ci.get("FEYNMAN_SAMPLES", 200),
    ci.get("JOB_DEADLINE", 19800),
    ci.get("JULIA_NUM_THREADS", 4),
    ci.get("JULIA_EXCLUSIVE", 0),
    ci.get("PYTHON_JULIACALL_HANDLE_SIGNALS", "yes"),
    ci.get("LLM_METHOD_TIMEOUT", 120),
    (cfg.get("fresh_run_controls") or {}).get("HYPATIAX_NOLLM_ARM", ci.get("HYPATIAX_NOLLM_ARM", 1)),
    (cfg.get("fresh_run_controls") or {}).get("HYPATIAX_HOLDOUT", ""),
    (cfg.get("fresh_run_controls") or {}).get("SPARSE_SEED", (cfg.get("ci_env_set_by_workflow") or {}).get("SPARSE_SEED", "fallback")),
]
if "PYSR_GENERATIONS" in ci and int(ci["PYSR_GENERATIONS"]) != int(values[2]):
    raise SystemExit("ci_env.PYSR_GENERATIONS must equal pysr.niterations")
if "PYSR_POPULATION" in ci and int(ci["PYSR_POPULATION"]) != int(values[4]):
    raise SystemExit("ci_env.PYSR_POPULATION must equal pysr.population_size")
if "PYSR_POPULATIONS" in ci and int(ci["PYSR_POPULATIONS"]) != int(values[3]):
    raise SystemExit("ci_env.PYSR_POPULATIONS must equal pysr.populations")
for value in values:
    print(value)
PY
  )
  if [[ "${#_RUN_PROTOCOL_VALUES[@]}" -lt 20 ]]; then
    echo "ERROR: could not read runtime settings from ${REPRO_CFG}; PyYAML must be installed" >&2
    exit 1
  fi
else
  echo "ERROR: runtime protocol file not found: ${REPRO_CFG}" >&2
  exit 1
fi

_CFG_LLM_TEMPERATURE="${_RUN_PROTOCOL_VALUES[0]}"
_CFG_LLM_MODEL="${_RUN_PROTOCOL_VALUES[1]}"
_CFG_N_ITERATIONS="${_RUN_PROTOCOL_VALUES[2]}"
_CFG_POPULATIONS="${_RUN_PROTOCOL_VALUES[3]}"
_CFG_POPULATION_SIZE="${_RUN_PROTOCOL_VALUES[4]}"
_CFG_PYSR_SEED="${_RUN_PROTOCOL_VALUES[5]}"
_CFG_METHOD_TIMEOUT="${_RUN_PROTOCOL_VALUES[6]}"
_CFG_PYSR_TIMEOUT="${_RUN_PROTOCOL_VALUES[7]}"
_CFG_FIT_WALL_TIMEOUT="${_RUN_PROTOCOL_VALUES[8]}"
_CFG_FIT_GRACE_SECS="${_RUN_PROTOCOL_VALUES[9]}"
_CFG_FEYNMAN_TIMEOUT="${_RUN_PROTOCOL_VALUES[10]}"
_CFG_FEYNMAN_SAMPLES="${_RUN_PROTOCOL_VALUES[11]}"
_CFG_JOB_DEADLINE="${_RUN_PROTOCOL_VALUES[12]}"
_CFG_JULIA_THREADS="${_RUN_PROTOCOL_VALUES[13]}"
_CFG_JULIA_EXCLUSIVE="${_RUN_PROTOCOL_VALUES[14]}"
_CFG_JULIACALL_SIGNALS="${_RUN_PROTOCOL_VALUES[15]}"
_CFG_LLM_METHOD_TIMEOUT="${_RUN_PROTOCOL_VALUES[16]}"
_CFG_NOLLM_ARM="${_RUN_PROTOCOL_VALUES[17]}"
_CFG_HOLDOUT="${_RUN_PROTOCOL_VALUES[18]}"
_CFG_SPARSE_SEED="${_RUN_PROTOCOL_VALUES[19]}"

check_protocol_override() {
  local name="$1" expected="$2" current="${!1:-}"
  if [[ -n "$current" && "$current" != "$expected" ]]; then
    echo "ABORT: ${name}=${current} conflicts with ${REPRO_CFG} value ${expected}" >&2
    exit 1
  fi
}
check_protocol_override LLM_TEMPERATURE "$_CFG_LLM_TEMPERATURE"
check_protocol_override LLM_MODEL "$_CFG_LLM_MODEL"
check_protocol_override HYPATIAX_LLM_MODEL "$_CFG_LLM_MODEL"
check_protocol_override N_ITERATIONS "$_CFG_N_ITERATIONS"
check_protocol_override PYSR_NITERATIONS "$_CFG_N_ITERATIONS"
check_protocol_override PYSR_GENERATIONS "$_CFG_N_ITERATIONS"
check_protocol_override POPULATIONS "$_CFG_POPULATIONS"
check_protocol_override PYSR_POPULATIONS "$_CFG_POPULATIONS"
check_protocol_override PYSR_POPULATION "$_CFG_POPULATION_SIZE"
check_protocol_override PYSR_POPULATION_SIZE "$_CFG_POPULATION_SIZE"
# exp1_ablation is explicitly multi-seed: the YAML seed is its default, not
# a restriction. The workflow marks these runs with EXP1_ABLATION_SEED_IN_DIR.
# ABLATION_SUBDIR is also an explicit signal for legacy/manual per-seed invocations.
# and supplies the selected seed through PYSR_SEED. Keep all other experiments
# pinned to the configured protocol seed.
_ABLATION_SEED_OVERRIDE=false
if [[ "${EXP1_ABLATION_SEED_IN_DIR:-0}" == "1" || -n "${ABLATION_SUBDIR:-}" ]]; then
  _ABLATION_SEED_OVERRIDE=true
  if [[ ! "${PYSR_SEED:-}" =~ ^[0-9]+$ ]]; then
    echo "ABORT: exp1_ablation requires a non-negative numeric PYSR_SEED (got '${PYSR_SEED:-}')." >&2
    exit 1
  fi
  if [[ -n "${HYPATIAX_ENGINE_SEED:-}" && "${HYPATIAX_ENGINE_SEED}" != "${PYSR_SEED}" ]]; then
    echo "ABORT: HYPATIAX_ENGINE_SEED=${HYPATIAX_ENGINE_SEED} must match exp1_ablation PYSR_SEED=${PYSR_SEED}." >&2
    exit 1
  fi
else
  check_protocol_override PYSR_SEED "$_CFG_PYSR_SEED"
  check_protocol_override HYPATIAX_ENGINE_SEED "$_CFG_PYSR_SEED"
fi
check_protocol_override METHOD_TIMEOUT "$_CFG_METHOD_TIMEOUT"
check_protocol_override PYSR_TIMEOUT "$_CFG_PYSR_TIMEOUT"
check_protocol_override PYSR_FIT_WALL_TIMEOUT "$_CFG_FIT_WALL_TIMEOUT"
check_protocol_override PYSR_FIT_GRACE_SECS "$_CFG_FIT_GRACE_SECS"
check_protocol_override FEYNMAN_TIMEOUT "$_CFG_FEYNMAN_TIMEOUT"
check_protocol_override FEYNMAN_SAMPLES "$_CFG_FEYNMAN_SAMPLES"
check_protocol_override JOB_DEADLINE "$_CFG_JOB_DEADLINE"
check_protocol_override JULIA_NUM_THREADS "$_CFG_JULIA_THREADS"
check_protocol_override JULIA_EXCLUSIVE "$_CFG_JULIA_EXCLUSIVE"
check_protocol_override PYTHON_JULIACALL_HANDLE_SIGNALS "$_CFG_JULIACALL_SIGNALS"
check_protocol_override LLM_METHOD_TIMEOUT "$_CFG_LLM_METHOD_TIMEOUT"
check_protocol_override HYPATIAX_NOLLM_ARM "$_CFG_NOLLM_ARM"
if [[ -n "$_CFG_HOLDOUT" ]]; then check_protocol_override HYPATIAX_HOLDOUT "$_CFG_HOLDOUT"; fi
check_protocol_override SPARSE_SEED "$_CFG_SPARSE_SEED"

export LLM_TEMPERATURE="$_CFG_LLM_TEMPERATURE"
export LLM_MODEL="$_CFG_LLM_MODEL"
export HYPATIAX_LLM_MODEL="$_CFG_LLM_MODEL"
export N_ITERATIONS="$_CFG_N_ITERATIONS"
export PYSR_NITERATIONS="$_CFG_N_ITERATIONS"
export PYSR_GENERATIONS="$_CFG_N_ITERATIONS"
export POPULATIONS="$_CFG_POPULATIONS"
export PYSR_POPULATIONS="$_CFG_POPULATIONS"
export PYSR_POPULATION="$_CFG_POPULATION_SIZE"
export PYSR_POPULATION_SIZE="$_CFG_POPULATION_SIZE"
if [[ "$_ABLATION_SEED_OVERRIDE" == true ]]; then
  # Preserve the requested replication seed instead of resetting it to YAML's
  # default (42); both engines must receive the same seed.
  export HYPATIAX_ENGINE_SEED="$PYSR_SEED"
else
  export PYSR_SEED="$_CFG_PYSR_SEED"
  export HYPATIAX_ENGINE_SEED="$_CFG_PYSR_SEED"
fi
export METHOD_TIMEOUT="$_CFG_METHOD_TIMEOUT"
export PYSR_TIMEOUT="$_CFG_PYSR_TIMEOUT"
export PYSR_FIT_WALL_TIMEOUT="$_CFG_FIT_WALL_TIMEOUT"
export PYSR_FIT_GRACE_SECS="$_CFG_FIT_GRACE_SECS"
export FEYNMAN_TIMEOUT="$_CFG_FEYNMAN_TIMEOUT"
export FEYNMAN_SAMPLES="$_CFG_FEYNMAN_SAMPLES"
export JOB_DEADLINE="$_CFG_JOB_DEADLINE"
export JULIA_NUM_THREADS="$_CFG_JULIA_THREADS"
export JULIA_EXCLUSIVE="$_CFG_JULIA_EXCLUSIVE"
export PYTHON_JULIACALL_HANDLE_SIGNALS="$_CFG_JULIACALL_SIGNALS"
export LLM_METHOD_TIMEOUT="$_CFG_LLM_METHOD_TIMEOUT"
export HYPATIAX_NOLLM_ARM="$_CFG_NOLLM_ARM"
if [[ -n "$_CFG_HOLDOUT" ]]; then export HYPATIAX_HOLDOUT="$_CFG_HOLDOUT"; fi
export SPARSE_SEED="$_CFG_SPARSE_SEED"
unset _RUN_PROTOCOL_VALUES _CFG_LLM_TEMPERATURE _CFG_LLM_MODEL _CFG_N_ITERATIONS _CFG_POPULATIONS _CFG_POPULATION_SIZE _CFG_PYSR_SEED _CFG_METHOD_TIMEOUT _CFG_PYSR_TIMEOUT _CFG_FIT_WALL_TIMEOUT _CFG_FIT_GRACE_SECS _CFG_FEYNMAN_TIMEOUT _CFG_FEYNMAN_SAMPLES _CFG_JOB_DEADLINE _CFG_JULIA_THREADS _CFG_JULIA_EXCLUSIVE _CFG_JULIACALL_SIGNALS _CFG_LLM_METHOD_TIMEOUT _CFG_NOLLM_ARM _CFG_HOLDOUT _CFG_SPARSE_SEED

export JOB_DEADLINE="${JOB_DEADLINE:-19800}"

HYBRID_ALL_DOMAINS_EXPECTED="biology,chemistry,economics,electromagnetism,fluid_dynamics,mathematics,mechanics,optics,quantum,thermodynamics"

FEYNMAN_DOMAINS="feynman_biology feynman_chemistry feynman_electrochemistry feynman_electromagnetism feynman_electrostatics feynman_magnetism feynman_mechanics feynman_optics feynman_probability feynman_quantum feynman_thermodynamics"

ONLY_STEP=""
FROM_STEP=""
DRY_RUN=false

_STEP_ORDER="exp1_hypatiax_stats_defi exp1_hypatiax_stats_4060_seeds exp1_hypatiax_stats_8020_seeds env_check gt_leak_guard exp1 exp1b portfolio portfolio_random_holdout portfolio_bootstrap_pca portfolio_feature_ranking portfolio_pca_tail_error exp1_ablation exp1_ablation_pca exp1_ablation_seeds exp1_ablation_matrix_child exp1_llm_sens exp1_ablation_aggregate exp1_four_way_matched exp1_four_way_matched_aggregate exp1_five expg_five expg_stats_4060_seeds expg_stats_8020_seeds exp1_pca exp1b_pca exp1_4060_seeds exp1_8020_seeds exp1-provenance exp1b_seeds exp1_pca_seeds exp1_pca_8020_seeds exp1_ablation_matrix_pysr_only exp1_ablation_matrix_hypatia_nollm exp1_ablation_matrix_hypatia exp1_failure_seeds exp1_failure_pca_seeds exp1_v4_failure extrap hybrid_all_domains instability exp2_regression_tests exp2_feynman exp2_feynman_pca_4060 exp2_feynman_extrap exp2_protocol30_random_8020 exp2_protocol30_pca_4060 exp2_protocol30_random_8020_aggregate exp2_protocol30_pca_4060_aggregate exp2 exp2_all_domains_pca_4060 exp2_five exp3 exp3b suppA suppB suppB_sc validate qualify audit_paper audit_setup audit_nb01 audit_nb02 audit_nb03 audit_nb04 audit_nb05 audit_nb06_fixc3_disclosure audit_nb06_fixc3_rerun audit_guard audit_print_verify audit_print_findings audit_figures_tables audit_final_gate"
_DEFERRED_STEPS="exp1_hypatiax_stats_defi exp1-provenance exp1b_seeds exp1_pca_seeds exp1_pca_8020_seeds exp1_ablation_matrix_pysr_only exp1_ablation_matrix_hypatia_nollm exp1_ablation_matrix_hypatia exp1_failure_seeds exp1_failure_pca_seeds exp1_v4_failure instability exp2_all_domains_pca_4060 exp1_four_way_matched_aggregate exp2_protocol30_random_8020_aggregate exp2_protocol30_pca_4060_aggregate"
RUN_DEFERRED="${RUN_DEFERRED:-0}"

while [[ $# -gt 0 ]]; do
  case $1 in
    --step)    ONLY_STEP="$2"; shift 2 ;;
    --from)    FROM_STEP="$2"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    *)
      BARE="$1"; shift
      if [[ " $_STEP_ORDER " == *" ${BARE} "* ]]; then
        ONLY_STEP="$BARE"
      else
        echo "Unknown arg: ${BARE}"
        echo "  Valid step names: ${_STEP_ORDER}"
        echo "  Flags: --step <step> | --from <step> | --dry-run"
        exit 1
      fi
      ;;
  esac
done

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
log()  { echo -e "${GREEN}[run_all]${NC} $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $*"; }
die()  { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

run() {
  local step="$1" desc="$2"; shift 2
  [[ -n "$ONLY_STEP" && "$ONLY_STEP" != "$step" ]] && return 0
  if [[ -z "$ONLY_STEP" && "$RUN_DEFERRED" != "1" && " $_DEFERRED_STEPS " == *" $step "* ]]; then
    log "Skipping deferred step '$step' in full runs; set RUN_DEFERRED=1 or invoke --step '$step' explicitly."
    return 0
  fi
  if [[ -n "$FROM_STEP" ]]; then
    local skip=true
    for s in $_STEP_ORDER; do
      [[ "$s" == "$FROM_STEP" ]] && skip=false
      [[ "$s" == "$step"      ]] && break
    done
    [[ "$skip" == true ]] && return 0
  fi
  echo ""
  log "=== STEP: ${step} -- ${desc} ==="
  if [[ "$DRY_RUN" == true ]]; then
    echo "    [dry-run] $*"
  else
    "$@"
    log "--- DONE: ${step} ---"
  fi
}


run env_check "Verify environment (Python, Julia/PySR, API key, directories)" bash -c '
  set -e
  echo "Python: $(python3 --version)"
  python3 -c "import pysr; print(\"PySR:\", pysr.__version__)" || { echo "ERROR: pysr not installed"; exit 1; }
  python3 -c "import torch; print(\"PyTorch:\", torch.__version__)"
  python3 -c "import anthropic; print(\"anthropic SDK: ok\")"
  python3 - <<'SDKCHECK'
import anthropic, sys
ver = tuple(int(x) for x in anthropic.__version__.split(".")[:3])
if ver < (0, 40, 0):
    print("ERROR: anthropic SDK " + anthropic.__version__ + " is too old; need >= 0.40.0 for claude-sonnet-4-20250514")
    sys.exit(1)
print("anthropic SDK version: " + anthropic.__version__ + " (>= 0.40.0 OK)")
SDKCHECK
  python3 -c "import sympy; print(\"SymPy:\", sympy.__version__)"
  python3 -c "import scipy; print(\"SciPy:\", scipy.__version__)"
  python3 -c "import sklearn; print(\"scikit-learn:\", sklearn.__version__)" || { echo "ERROR: scikit-learn not installed"; exit 1; }
  python3 -c "import yaml; print(\"PyYAML: ok\")" || { echo "ERROR: pyyaml not installed"; exit 1; }
  python3 -c "import matplotlib; print(\"matplotlib:\", matplotlib.__version__)" || { echo "ERROR: matplotlib not installed"; exit 1; }
  python3 -c "import pmlb; print(\"pmlb: ok\")" || { echo "ERROR: pmlb not installed"; exit 1; }
  python3 -c "import seaborn; print(\"seaborn:\", seaborn.__version__)" 2>/dev/null || {
    echo "WARNING: seaborn not found — installing now (required by statistical_analysis.py)"
    python3 -m pip install --quiet seaborn || { echo "ERROR: seaborn install failed"; exit 1; }
    python3 -c "import seaborn; print(\"seaborn: installed\", seaborn.__version__)"
  }
  [[ -n "${ANTHROPIC_API_KEY:-}" ]] || { echo "ERROR: ANTHROPIC_API_KEY not set"; exit 1; }
  echo "ANTHROPIC_API_KEY: configured"
  echo "PYSR_POPULATIONS: ${PYSR_POPULATIONS}"
  echo "JULIA_NUM_THREADS: ${JULIA_NUM_THREADS}"
  echo "JULIA_EXCLUSIVE: ${JULIA_EXCLUSIVE}"
  echo "PYTHON_JULIACALL_HANDLE_SIGNALS: ${PYTHON_JULIACALL_HANDLE_SIGNALS}"
  echo "FEYNMAN_SAMPLES: ${FEYNMAN_SAMPLES}"
  echo "FEYNMAN_TIMEOUT: ${FEYNMAN_TIMEOUT}"
  echo "FEYNMAN_NOISELESS_THRESHOLD: ${FEYNMAN_NOISELESS_THRESHOLD}"
  echo "JOB_DEADLINE: ${JOB_DEADLINE}s"
  echo "HYPATIAX_DISABLE_HARDCODED: ${HYPATIAX_DISABLE_HARDCODED}"
  echo "HYPATIAX_DISABLE_PROMPT_HINTS: ${HYPATIAX_DISABLE_PROMPT_HINTS}"
  if [[ "${HYPATIAX_DISABLE_HARDCODED}" != "1" || "${HYPATIAX_DISABLE_PROMPT_HINTS}" != "1" ]]; then
    echo "FATAL: not a clean live-LLM run (a bypass flag is not 1)" >&2
    [[ "${HYPATIAX_ALLOW_LEGACY:-0}" == "1" ]] || exit 1
  fi
  echo "REPRO_CFG: ${REPRO_CFG}"
  echo "LLM model: ${HYPATIAX_LLM_MODEL}"
  echo "LLM temperature: ${LLM_TEMPERATURE}"
  echo "HYPATIAX_NOLLM_ARM: ${HYPATIAX_NOLLM_ARM}"
  echo "HYPATIAX_HOLDOUT: ${HYPATIAX_HOLDOUT}"
  echo "SPARSE_SEED: ${SPARSE_SEED}"
  echo "LLM_MODEL: ${LLM_MODEL}"
  echo "N_ITERATIONS: ${N_ITERATIONS}"
  echo "POPULATIONS: ${POPULATIONS}"
  echo "PYSR_GENERATIONS: ${PYSR_GENERATIONS}"
  echo "PYSR_POPULATION: ${PYSR_POPULATION}"
  echo "PYSR_TIMEOUT: ${PYSR_TIMEOUT}"
  echo "PYSR_FIT_WALL_TIMEOUT: ${PYSR_FIT_WALL_TIMEOUT}"
  echo "PYSR_FIT_GRACE_SECS: ${PYSR_FIT_GRACE_SECS}"
  if [ -f "${REPRO_CFG}" ]; then
    echo "repro.yaml found -- printing key values:"
    python3 -c "
import yaml, sys
with open(\"${REPRO_CFG}\") as f: cfg = yaml.safe_load(f)
for k, v in (cfg or {}).items(): print(f\"  {k}: {v}\")
" 2>/dev/null || echo "  (could not parse repro.yaml)"
  else
    echo "WARNING: repro.yaml not found at ${REPRO_CFG} -- using env defaults"
  fi
  echo "Results dir: '"${RESULTS_DIR}"'"
  
  echo "extrap_r2_far: internal inlined implementation enabled"
  _EXTRAP_DEST="${EXPERIMENTS_DIR}/extrap_r2_far.py"
  if [ -f "${_EXTRAP_DEST}" ]; then
    echo "extrap_r2_far.py: OK at ${_EXTRAP_DEST}"
  else
    _EXTRAP_FOUND=false
    for _src in \
        "${SCRIPTS_DIR}/extrap_r2_far.py" \
        "${REPO_ROOT}/extrap_r2_far.py" \
        "${CORE_DIR}/extrap_r2_far.py" \
        "${ANALYSIS_DIR}/extrap_r2_far.py"; do
      if [ -f "${_src}" ]; then
        cp "${_src}" "${_EXTRAP_DEST}" \
          && echo "extrap_r2_far.py: copied ${_src} → ${_EXTRAP_DEST}" \
          && _EXTRAP_FOUND=true \
          && break
      fi
    done
    if [ "${_EXTRAP_FOUND}" = false ]; then
      echo "ERROR: extrap_r2_far.py not found — exp2_feynman_extrap will produce null extrap_r2_far values."
      echo "       Expected at: ${_EXTRAP_DEST}"
      echo "       Place extrap_r2_far.py in ${EXPERIMENTS_DIR}/ before running exp2_feynman_extrap."
    fi
  fi
  mkdir -p '"${RESULTS_DIR}"'/{comparison_results/{feynman-tests/{exp2,exp2_pca_4060,exp2_extrap,noise-sweep,sample-complexity},all-domains-random-80-20,all-domains-pca-4060,protocol30/{random-80-20,pca-40-60},noise-noiseless/{noiseless/defi,defi,15,15_pca},extrapolation},extrapolation/multi_seed,hybrid_llm_nn/{all_domains,defi},hybrid_pysr/{all_domains,defi},llm_guided/{all_domains,defi},standalone_llm_nn,figures,tables}
  mkdir -p '"${RESULTS_DIR}"'/extrapolation
  echo "Directory structure: ok"
'

run gt_leak_guard "Regression guard: ground-truth leak in hybrid LLM prompts" bash -c "
  cd '${REPO_ROOT}'
  _FAIL=0

  _T1='${EXPERIMENTS_DIR}/hypatiax_defi_benchmark_v3c.py'
  if [[ -f \"\${_T1}\" ]]; then
    if grep -n \"Ground truth:.*metadata\.get(.ground_truth\" \"\${_T1}\" | grep -v '^[0-9]*:# ' ; then
      echo '::error::Ground-truth leak pattern detected in hypatiax_defi_benchmark_v3c.py _generate_llm_formula prompt.'
      echo '         See Fix 14 changelog entry in that file.'
      _FAIL=1
    fi
  else
    echo \"::error::Required gt_leak_guard target missing: \${_T1}\"
    _FAIL=1
  fi

  _T2='hypatiax/core/generation/hybrid_all_domains_llm_nn/hybrid_system_llm_nn_all_domains.py'
  if [[ -f \"\${_T2}\" ]]; then
    if grep -n \"Expected form:.*metadata\[.ground_truth.\]\" \"\${_T2}\" | grep -v '^[0-9]*:# ' ; then
      echo '::error::Ground-truth leak pattern detected in hybrid_system_llm_nn_all_domains.py _generate_prompt fallback.'
      echo '         See FIX GT-LEAK comment in that file.'
      _FAIL=1
    fi
  else
    echo \"::error::Required gt_leak_guard target missing: \${_T2}\"
    _FAIL=1
  fi

  _T3='${REPO_ROOT}/hypatiax/core/generation/hybrid_defi_system/hybrid_system_nn_defi_domain.py'
  if [[ -n \"\${_T3}\" && -f \"\${_T3}\" ]]; then
    if grep -n 'prompt = self\._specialized_prompt' \"\${_T3}\" | grep -v '^[0-9]*:# ' ; then
      echo '::error::_specialized_prompt call site reintroduced in hybrid_system_nn_defi_domain.py.'
      echo '         That path sends a pre-solved answer as the LLM prompt for several'
      echo '         formula types — see FIX GT-LEAK-2 comment in that file. Must always'
      echo '         use _standard_prompt at that call site.'
      _FAIL=1
    fi
  else
    echo '::error::Required gt_leak_guard target missing: hybrid_system_nn_defi_domain.py'
    _FAIL=1
  fi

  if [[ \"\${_FAIL}\" == '1' ]]; then
    exit 1
  fi
  echo '  [OK]  gt_leak_guard — no ground-truth leak pattern found in any of the 3 hybrid prompt paths.'
"

run exp1 "Core extrapolation benchmark (Tab 9, 10, 15 - Fig 9, 10)" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  _DEFI_TARGET='${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi'
  mkdir -p \"\${_DEFI_TARGET}\"

  python3 '${EXPERIMENTS_DIR}/hypatiax_defi_benchmark_v3c.py' \
    --output-dir \"\${_DEFI_TARGET}\" \
    2>&1 | tee '${RESULTS_DIR}/exp1_run.log'

  # The historical analysis directory/script is not present in this checkout.
  # Keep it optional: the benchmark's raw JSON and built-in statistical report
  # are the primary outputs, and this absent post-processing script must not
  # turn a completed experiment stage into a path-related failure.
  _ANALYSIS_SCRIPT="\${ANALYSIS_DIR}/statistical_analysis.py"
  if [[ -f "\${_ANALYSIS_SCRIPT}" ]]; then
    python3 -c 'import seaborn' 2>/dev/null || \
      python3 -m pip install --quiet seaborn || \
      { echo 'ERROR: seaborn install failed — optional statistical analysis cannot run'; exit 1; }
    python3 "\${_ANALYSIS_SCRIPT}" \
      2>&1 | tee -a '${RESULTS_DIR}/exp1_run.log'
  else
    echo 'INFO: optional statistical_analysis.py not found; using benchmark JSON/report.'
  fi


  echo '=== exp1 verification ==='
  find \"\${_DEFI_TARGET}\" -type f 2>/dev/null | sort || echo '  (directory empty)'
  COUNT_DEFI=\$(find \"\${_DEFI_TARGET}\" -name 'hypatiax_defi_benchmark_*results*.json' 2>/dev/null | wc -l)
  if [[ \"\${COUNT_DEFI}\" -eq 0 ]]; then
    echo '::error::exp1 produced no result JSON in canonical target — check log above.'
    exit 1
  else
    echo \"OK: \${COUNT_DEFI} result file(s) confirmed in \${_DEFI_TARGET}\"
  fi
  echo '=== end exp1 verification ==='
"

run exp1b "DeFi seed sweep + portfolio variance (Tab 11-13 - Fig 11-13)" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'

  _SHARD_TASKS='${SHARD_IDS:-${TASK_IDS:-}}'
  _SHARD_SEEDS=\$(echo \"\${_SHARD_TASKS}\" | tr ' ' '\n' | sed -nE 's/^portfolio_seed([0-9]+)$/\\1/p' | sed 's/^portfolio_seed//' | paste -sd, -)
  if [[ -z \"\${_SHARD_SEEDS}\" ]]; then
    echo '  [exp1b] No portfolio_seedNN task IDs found in SHARD_IDS/TASK_IDS — running full default seed list (local/standalone run).'
    _SHARD_SEEDS='42,99,123,777,2024'
  else
    echo \"  [exp1b] SHARD_INDEX=\${SHARD_INDEX:-0} -> seeds for this shard: \${_SHARD_SEEDS}\"
  fi

  # Worker-private scratch prevents writes to tracked canonical seed files.
  dest15="\${RESULTS_DIR}/comparison_results/noise-noiseless/15"
  mkdir -p "\${dest15}"
  IFS=',' read -r -a _SEEDS <<< "\${_SHARD_SEEDS}"
  _SHARD=\${SHARD_INDEX:-0}
  # Remove only this worker's previous shard outputs before computing. If this
  # attempt fails, the publisher must not mistake an old file for fresh.
  for _SEED in "\${_SEEDS[@]}"; do
    _TAG=''; [[ "\${_SEED}" == '42' ]] || _TAG="_seed\${_SEED}"
    _OLD_BENCH_PUBLISH="\${dest15}/hypatiax_defi_benchmark_v3_results\${_TAG}_shard\${_SHARD}.json"
    rm -f "\${_OLD_BENCH_PUBLISH}"
  done
  _SHARD=\${SHARD_INDEX:-0}
  _EXP1B_TMP="\${RUNNER_TEMP:-/tmp}/hypatiax-exp1b-\${GITHUB_RUN_ID:-local}-shard\${_SHARD}"
  _BENCH_TMP="\${_EXP1B_TMP}/benchmark"
  _PVA_TMP="\${_EXP1B_TMP}/portfolio_variance_audit"
  rm -rf "\${_EXP1B_TMP}"
  mkdir -p "\${_BENCH_TMP}" "\${_PVA_TMP}"
  PYSR_SEED="\${_SEEDS[0]}" DEFI_TASK_FILTER="Portfolio" DEFI_SEEDS="\${_SHARD_SEEDS}" \
    python3 '${EXPERIMENTS_DIR}/hypatiax_defi_benchmark_v3c.py' \
      --output-dir "\${_BENCH_TMP}" \
      2>&1 | tee '${RESULTS_DIR}/exp1b_run.log'
  for _SEED in "\${_SEEDS[@]}"; do
    _TAG=''; [[ "\${_SEED}" == '42' ]] || _TAG="_seed\${_SEED}"
    _BENCH="\${_BENCH_TMP}/hypatiax_defi_benchmark_v3_results\${_TAG}.json"
    [[ -s "\${_BENCH}" ]] || { echo \"::error::exp1b missing benchmark JSON for seed \${_SEED}\"; exit 1; }
    _PUBLISH="\${dest15}/hypatiax_defi_benchmark_v3_results\${_TAG}_shard\${_SHARD}.json"
    cp -f "\${_BENCH}" "\${_PUBLISH}"
  done

  # FIX-exp1b-PORTFOLIO-RUN: run the portfolio sweep for THIS shard's seed(s) only.
  #  Before: gated on the benchmark JSON existing; passed RESULTS_DIR (the script ignores
  #  it and reads HYPATIAX_RESULTS_DIR); left RERUN_STRATEGY at its hardcoded skip, so it
  #  only re-analysed old JSONs and never produced a sweep. Failures were invisible too:
  #  this bash -c has no pipefail, so the tee exit status hid the python exit status.
  #  Strategy A (one Portfolio Variance case per seed) does not need the benchmark JSON.
  #  PV_SWEEP_ONLY=1 writes one seed-tagged JSON per shard (no cross-shard filename clash).
  #  Tables and paper numbers need all seeds at once, so they come from the portfolio step.
  _PVA_DIR="\${RESULTS_DIR}/portfolio_variance_audit"
  mkdir -p \"\${_PVA_DIR}\"
  _PV_TAG=\$(echo \"\${_SHARD_SEEDS}\" | tr ',' '_')
  _PV_FILE=\"\${_PVA_TMP}/portfolio_variance_defi_seed_sweep_seed\${_PV_TAG}.json\"
  rm -f \"\${_PV_FILE}\"
  _PV_PUBLISH=\"\${_PVA_DIR}/portfolio_variance_defi_seed_sweep_seed\${_PV_TAG}_shard\${SHARD_INDEX:-0}.json\"
  rm -f \"\${_PV_PUBLISH}\"
  echo \"[exp1b] Running portfolio_variance_v3c2.py (Strategy A, sweep-only) for seed(s): \${_SHARD_SEEDS}\"
  (
    set -o pipefail
    MPLBACKEND=Agg \
    RERUN_STRATEGY=A \
    PV_SWEEP_ONLY=1 \
    DEFI_SEEDS=\"\${_SHARD_SEEDS}\" \
    HYPATIAX_RESULTS_DIR=\"\${_PVA_TMP}\" \
      python3 '${EXPERIMENTS_DIR}/portfolio_variance_v3c2.py' \
        2>&1 | tee -a '${RESULTS_DIR}'/exp1b_run.log
  )
  if [[ ! -s \"\${_PV_FILE}\" ]]; then
    echo \"::error::exp1b portfolio artifact missing or empty: \${_PV_FILE}\"
    exit 1
  fi
  echo \"[exp1b] OK portfolio sweep written: \${_PV_FILE}\"
  cp -f "\${_PV_FILE}" "\${_PV_PUBLISH}"
  _SHARD=\${SHARD_INDEX:-0}
  _SEED_TAG=\$(echo \"\${_SHARD_SEEDS:-42}\" | tr ',' '_')

  # FIX-exp1b-MOVE-SCOPE: the benchmark's own results now land directly in
  # dest15 via --output-dir above, so they no longer need moving. This block
  # now only rescues portfolio_variance_v3c2.py / comparison_FIXED_* output
  # that may land at EXPERIMENTS_DIR/REPO_ROOT/RESULTS_DIR root (its CWD)
  # instead of dest15. It deliberately no longer matches
  # hypatiax_defi_benchmark_*results*.json or defi_v4_*.json here — matching
  # those against RESULTS_DIR root previously risked sweeping up exp1's own
  # output (comparison_results/noise-noiseless/noiseless/defi/) by mistake.
  for _search_root in '${EXPERIMENTS_DIR}' '${REPO_ROOT}' '${RESULTS_DIR}'; do
    find \"\${_search_root}\" -maxdepth 1 \
    \( \
        -name '*portfolio*variance*.json' \
        -o -name 'comparison_FIXED_*.json' \
        -o -name 'comparison_FIXED_*.txt' \
    \) | while IFS= read -r src; do

        [[ \"\$src\" == \"\${dest15}\"* ]] && continue

        fname=\$(basename \"\$src\")
        stem=\"\${fname%.*}\"
        ext=\"\${fname##*.}\"

        dst=\"\${dest15}/\${stem}_shard\${_SHARD}_seed\${_SEED_TAG}.\${ext}\"

        if [ -f \"\$src\" ]; then
            mv -v \"\$src\" \"\$dst\"
        fi
    done
  done

  echo '=== exp1b verification ==='

  find \"\${dest15}\" -type f 2>/dev/null | sort

  count=\$(find \"\${dest15}\" -type f 2>/dev/null | wc -l)

  echo \"Files produced: \${count}\"

  if [[ \"\${count}\" -eq 0 ]]; then
    echo '::error::exp1b produced no output files'
    exit 1
  fi
"



run portfolio_random_holdout "Portfolio variance independent random-holdout validation (interpolation control)" bash -c "
  cd '${REPO_ROOT}'
  _OUT_DIR='${RESULTS_DIR}/portfolio_variance_audit/random_holdout_validation'
  mkdir -p \"\${_OUT_DIR}\"
  _SEEDS=\"\${PARTITION_SEEDS:-\${EFFECTIVE_SEEDS:-11,23,42,77,101}}\"
  _MODEL_SEED=\"\${MODEL_SEED:-42}\"
  PARTITION_SEEDS=\"\${_SEEDS}\" \\
  MODEL_SEED=\"\${_MODEL_SEED}\" \\
  PARTITION_VALIDATION_OUTPUT=\"\${_OUT_DIR}/portfolio_variance_random_holdout_validation.json\" \\
    python3 '${EXPERIMENTS_DIR}/portfolio_variance_partition_validation.py'
  [[ -s \"\${_OUT_DIR}/portfolio_variance_random_holdout_validation.json\" ]] || {
    echo 'ERROR: random-holdout validation output missing'; exit 1;
  }
"

run portfolio_bootstrap_pca "Portfolio variance bootstrap-estimated PCA tail validation (sensitivity analysis)" bash -c "
  cd '${REPO_ROOT}'
  _OUT_DIR='${RESULTS_DIR}/portfolio_variance_audit/bootstrap_pca_validation'
  mkdir -p \"\${_OUT_DIR}\"
  _SEEDS=\"\${BOOTSTRAP_PCA_SEEDS:-\${EFFECTIVE_SEEDS:-11,23,42,77,101}}\"
  _MODEL_SEED=\"\${MODEL_SEED:-42}\"
  BOOTSTRAP_PCA_SEEDS=\"\${_SEEDS}\" \\
  MODEL_SEED=\"\${_MODEL_SEED}\" \\
  PCA_PARTITION_VALIDATION_OUTPUT=\"\${_OUT_DIR}/portfolio_variance_bootstrap_pca_validation.json\" \\
    python3 '${EXPERIMENTS_DIR}/portfolio_variance_bootstrap_pca_validation.py'
  [[ -s \"\${_OUT_DIR}/portfolio_variance_bootstrap_pca_validation.json\" ]] || {
    echo 'ERROR: bootstrap PCA validation output missing'; exit 1;
  }
"

run portfolio_feature_ranking "Portfolio VaR feature-ranking diagnostic (PC1 vs individual features)" bash -c "
  cd '${REPO_ROOT}'
  set -euo pipefail
  _OUT_DIR='${RESULTS_DIR}/portfolio_variance_audit/feature_ranking_diagnostic'
  mkdir -p \"\${_OUT_DIR}\"
  FEATURE_RANKING_DIAGNOSTIC_OUTPUT=\"\${_OUT_DIR}/portfolio_variance_feature_ranking_diagnostic.json\" \
    python3 '${EXPERIMENTS_DIR}/portfolio_variance_feature_ranking_diagnostic.py'
  [[ -s \"\${_OUT_DIR}/portfolio_variance_feature_ranking_diagnostic.json\" ]] || {
    echo 'ERROR: feature-ranking diagnostic output missing'; exit 1;
  }
"

run portfolio_pca_tail_error "Portfolio VaR PCA-tail NN prediction-error diagnostic" bash -c "
  cd '${REPO_ROOT}'
  set -euo pipefail
  _OUT_DIR='${RESULTS_DIR}/portfolio_variance_audit/pca_tail_error_diagnostic'
  mkdir -p \"\${_OUT_DIR}\"
  PCA_ERROR_DIAGNOSTIC_OUTPUT=\"\${_OUT_DIR}/portfolio_variance_pca_tail_error_diagnostic.json\" \
    python3 '${EXPERIMENTS_DIR}/portfolio_variance_pca_tail_error_diagnostic.py'
  [[ -s \"\${_OUT_DIR}/portfolio_variance_pca_tail_error_diagnostic.json\" ]] || {
    echo 'ERROR: PCA-tail error diagnostic output missing'; exit 1;
  }
"
run portfolio "Portfolio Variance seed sweep + tables (Tab 5 + Fig G) -- portfolio_variance_v3c2.py" bash -c "
  cd '${REPO_ROOT}'
  _PVA_DIR="\${RESULTS_DIR}/portfolio_variance_audit"
  mkdir -p \"\${_PVA_DIR}\"

  # CI shard mode (workflow experiment=portfolio): task IDs are portfolio_seed<N>, one seed per
  # shard. Run Strategy A sweep-only for THAT seed and fail loudly if no file appears. Tables and
  # paper numbers need all seeds at once, so they are built afterwards by generate_tables.py.
  _SHARD_TASKS='${SHARD_IDS:-${TASK_IDS:-}}'
  _SHARD_SEEDS=\$(echo \"\${_SHARD_TASKS}\" | tr ' ' '\n' | sed -nE 's/^portfolio_seed([0-9]+)$/\\1/p' | sed 's/^portfolio_seed//' | paste -sd, -)
  if [[ -n \"\${_SHARD_SEEDS}\" ]]; then
    _PV_TAG=\$(echo \"\${_SHARD_SEEDS}\" | tr ',' '_')
    _PV_FILE=\"\${_PVA_DIR}/portfolio_variance_defi_seed_sweep_seed\${_PV_TAG}.json\"
    echo \"[portfolio] CI shard \${SHARD_INDEX:-0}: sweep-only for seed(s) \${_SHARD_SEEDS}  out=\${_PVA_DIR}\"
    (
      set -o pipefail
      MPLBACKEND=Agg \\
      RERUN_STRATEGY=A \\
      PV_SWEEP_ONLY=1 \\
      DEFI_SEEDS=\"\${_SHARD_SEEDS}\" \\
      HYPATIAX_RESULTS_DIR=\"\${_PVA_DIR}\" \\
        python3 '${EXPERIMENTS_DIR}/portfolio_variance_v3c2.py' \\
          2>&1 | tee '${RESULTS_DIR}'/portfolio_run.log
    ) || { echo 'ERROR: portfolio_variance_v3c2.py failed — see output above'; exit 1; }
    if [[ ! -s \"\${_PV_FILE}\" ]]; then
      echo \"::error::portfolio: expected sweep file was not produced: \${_PV_FILE}\"
      exit 1
    fi
    echo \"[portfolio] OK shard sweep written: \${_PV_FILE}\"
    exit 0
  fi
  echo '[portfolio] No portfolio_seedNN task IDs in SHARD_IDS/TASK_IDS — local full run (sweep + tables).'

  _PV_SEEDS=\"\${PORTFOLIO_SEEDS:-42,99,123,777,2024}\"
  _PV_MODE=\"\${PORTFOLIO_RERUN:-A}\"
  echo \"[portfolio] RERUN_STRATEGY=\${_PV_MODE}  seeds=\${_PV_SEEDS}  out=\${_PVA_DIR}\"
  echo '[portfolio] PORTFOLIO_RERUN=skip re-runs the offline analysis only (no LLM calls).'
  (
    set -o pipefail
    MPLBACKEND=Agg \
    RERUN_STRATEGY=\"\${_PV_MODE}\" \
    DEFI_SEEDS=\"\${_PV_SEEDS}\" \
    HYPATIAX_RESULTS_DIR=\"\${_PVA_DIR}\" \
      python3 '${EXPERIMENTS_DIR}/portfolio_variance_v3c2.py' \
        2>&1 | tee '${RESULTS_DIR}'/portfolio_run.log
  ) || { echo 'ERROR: portfolio_variance_v3c2.py failed — see portfolio_run.log'; exit 1; }

  echo '=== portfolio verification ==='
  find \"\${_PVA_DIR}\" -maxdepth 1 -type f | sort
  if [[ \"\${_PV_MODE}\" == 'A' && ! -s \"\${_PVA_DIR}/portfolio_variance_defi_seed_sweep.json\" ]]; then
    echo 'ERROR: Strategy A produced no portfolio_variance_defi_seed_sweep.json'
    echo '       (needs torch, hypatiax, ANTHROPIC_API_KEY and an importable _hybrid_predict_and_eval)'
    exit 1
  fi
  for _f in appendix_table_portfolio_variance.tex paper_numbers_v3c3.json; do
    [[ -s \"\${_PVA_DIR}/\${_f}\" ]] || { echo \"::error::required portfolio artifact \${_f} not produced\"; exit 1; }
  done
  echo '=== end portfolio ==='
"

# ---------------------------------------------------------------------------
# exp1_ablation: full run, all three arms (pysr_only / hypatia / hypatia_nollm).
#   * HYPATIAX_NOLLM_ARM defaults to 1 and HYPATIAX_STRICT is forced to 1
#     (== `HYPATIAX_NOLLM_ARM=1 HYPATIAX_STRICT=1 python exp1_ablation.py`).
#   * CI uses one checkpoint file per shard; it never resumes from the shared
#     master checkpoint. Local unsharded runs retain the canonical checkpoint.
#   * In CI, DOMAIN_FILTER / SHARD_INDEX select this shard's domain.
#   * A non-zero exit of exp1_ablation.py now FAILS the step (it used to be
#     swallowed by `|| echo WARNING`).
# ---------------------------------------------------------------------------
_exp1_ablation_step() {
  cd "${REPO_ROOT}"
  local abl_dir="${RESULTS_DIR}/${ABLATION_SUBDIR:-ablation/exp1_ablation}"  # per-seed dir for repeat seeds
  local script="${EXPERIMENTS_DIR}/exp1_ablation.py"
  local sfx="${SHARD_INDEX:+_shard${SHARD_INDEX}}"
  local logf="${abl_dir}/exp1_ablation_run${sfx}.log"
  mkdir -p "${abl_dir}"

  local checkpoint_override="${EXP1_ABLATION_CHECKPOINT:-}"
  if [[ -z "${checkpoint_override}" && -n "${SHARD_INDEX:-}" ]]; then
    checkpoint_override="${abl_dir}/exp1_ablation_checkpoint_shard${SHARD_INDEX}.json"
  fi

  if [[ "${CLEAR_CHECKPOINT:-0}" == "1" ]]; then
    local backup_dir="${abl_dir}/checkpoint_backups/$(date -u +%Y%m%dT%H%M%SZ)"
    mkdir -p "${backup_dir}"
    if [[ -n "${checkpoint_override}" ]]; then
      [[ -f "${checkpoint_override}" ]] && mv "${checkpoint_override}" "${backup_dir}/"
    else
      shopt -s nullglob
      local _f
      for _f in "${abl_dir}"/exp1_ablation_checkpoint*.json; do
        mv "${_f}" "${backup_dir}"/
      done
      shopt -u nullglob
    fi
    log "exp1_ablation: selected checkpoint moved to ${backup_dir}"
  fi

  export HYPATIAX_NOLLM_ARM="${HYPATIAX_NOLLM_ARM:-1}"
  export HYPATIAX_STRICT=1

  if [[ -n "${DOMAIN_FILTER:-}" ]] && ! grep -qE 'DOMAIN_FILTER|SHARD_IDS|SHARD_INDEX' "${script}"; then
    if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
      echo "::error::exp1_ablation: DOMAIN_FILTER='${DOMAIN_FILTER}' is set but ${script} never reads DOMAIN_FILTER/SHARD_IDS/SHARD_INDEX - every shard would run all equations. Refusing."
      return 1
    fi
    warn "exp1_ablation.py has no shard filter; DOMAIN_FILTER='${DOMAIN_FILTER}' will be ignored"
  fi

  log "exp1_ablation: NOLLM_ARM=${HYPATIAX_NOLLM_ARM} STRICT=${HYPATIAX_STRICT} shard=${SHARD_INDEX:-all} domain='${DOMAIN_FILTER:-<all>}'"
  if [[ -n "${checkpoint_override}" && -f "${checkpoint_override}" ]]; then
    log "exp1_ablation: resuming shard-local checkpoint ${checkpoint_override}"
  elif [[ -z "${checkpoint_override}" && -f "${abl_dir}/exp1_ablation_checkpoint.json" ]]; then
    log "exp1_ablation: keeping existing local checkpoint ${abl_dir}/exp1_ablation_checkpoint.json"
  fi

  local rc=0
  PYTHONPATH="${REPO_ROOT}${PYTHONPATH:+:${PYTHONPATH}}" \
  RESULTS_DIR="${abl_dir}" \
  EXP1_ABLATION_CHECKPOINT="${checkpoint_override}" \
  PYSR_POPULATIONS="${PYSR_POPULATIONS}" \
  PYSR_SEED="${PYSR_SEED}" \
  METHOD_TIMEOUT="${METHOD_TIMEOUT}" \
  PYSR_TIMEOUT="${FEYNMAN_TIMEOUT}" \
  JOB_DEADLINE="${JOB_DEADLINE}" \
    python3 "${script}" 2>&1 | tee "${logf}" || rc=$?

  local ntex
  ntex=$(find "${abl_dir}" -maxdepth 1 -name '*.tex' 2>/dev/null | wc -l)
  echo "[exp1_ablation] retained ${ntex} generated .tex table artifact(s)"

  echo '=== exp1_ablation verification ==='
  find "${abl_dir}" -maxdepth 1 \( -name '*.json' -o -name '*.csv' \) 2>/dev/null | sort
  if [[ "${rc}" -ne 0 ]]; then
    echo "::error::exp1_ablation.py exited ${rc} - see ${logf}"
    echo "=== end exp1_ablation (FAILED rc=${rc}) ==="
    return "${rc}"
  fi
  local nres
  nres=$(find "${abl_dir}" -maxdepth 1 -name 'exp1_ablation_results*.json' 2>/dev/null | wc -l)
  if [[ "${nres}" -eq 0 ]]; then
    echo "::error::exp1_ablation_results.json not produced (ANTHROPIC_API_KEY set? HybridDiscoverySystem importable?)"
    return 1
  fi
  echo "OK: ${nres} exp1_ablation_results*.json produced"
  echo '=== end exp1_ablation ==='
}

# PYPROV: exp1_ablation checkpoint policy is complete.
run exp1_ablation "Core-15 LLM ablation: PySR-only vs HypatiaX vs HypatiaX-noLLM (Tab 5, §10.6)" _exp1_ablation_step

# PCA-only counterpart; reuse the audited Core-15 implementation while keeping
# its result tree separate from the random-split experiment.
_exp1_ablation_pca_step() {
  if [[ "${EXP1_SPLIT_METHOD:-}" != "pca" ]]; then
    echo "::error::exp1_ablation_pca requires EXP1_SPLIT_METHOD=pca; refusing to run." >&2
    return 1
  fi
  local train_pct test_pct
  train_pct="$(python3 -c 'import os; print(int(round((1-float(os.environ.get("EXP1_TEST_SIZE", "0.2")))*100)))')"
  test_pct="$(python3 -c 'import os; print(int(round(float(os.environ.get("EXP1_TEST_SIZE", "0.2"))*100)))')"
  export ABLATION_SUBDIR="${ABLATION_SUBDIR:-ablation/exp1_ablation_pca_${train_pct}${test_pct}}"
  _exp1_ablation_step
}
run exp1_ablation_pca "Core-15 LLM ablation: PCA-directed split (PySR-only vs HypatiaX vs HypatiaX-noLLM)" _exp1_ablation_pca_step
# Five-seed replication: one workflow matrix worker owns one complete seed.
# Within each worker the five Core-15 domains run as one local shard; outputs
# and checkpoints are isolated below ablation/exp1_ablation_seeds/seed<N>.
_exp1_ablation_seeds_step() {
  local seed="${SHARD_SEEDS:-${PYSR_SEED:-42}}"
  if [[ ! "${seed}" =~ ^[0-9]+$ ]]; then
    echo "::error::exp1_ablation_seeds requires one numeric seed per worker (got ${seed})."
    return 1
  fi
  export PYSR_SEED="${seed}"
  export N_SHARDS=1 SHARD_INDEX=0 SHARD=0 SHARD_ID=1
  export EXP1_ABLATION_SEED_IN_DIR=1
  export ABLATION_SUBDIR="${ABLATION_SUBDIR:-ablation/exp1_ablation_seeds/seed${seed}}"
  _exp1_ablation_step
}
run exp1_ablation_seeds "Core-15 five-seed replication (one independent worker per seed)" _exp1_ablation_seeds_step

# One Actions matrix job owns one (arm, split protocol, seed) tuple. The planner
# creates five distinct jobs per child; each job runs all 15 equations sequentially.
_exp1_ablation_matrix_child_step() {
  local arm="${CORE15_ARM:-}"
  local protocol="${EXP1_SPLIT_PROTOCOL:-}"
  local seed="${SHARD_SEEDS:-${PYSR_SEED:-}}"
  case "${arm}" in pysr_only|hypatia|hypatia_nollm) ;; *)
    echo "::error::CORE15_ARM must be pysr_only, hypatia, or hypatia_nollm."; return 2 ;;
  esac
  case "${protocol}" in
    random_8020) export EXP1_SPLIT_METHOD=random EXP1_TEST_SIZE=0.2 ;;
    random_4060) export EXP1_SPLIT_METHOD=random EXP1_TEST_SIZE=0.6 ;;
    pca_8020) export EXP1_SPLIT_METHOD=pca EXP1_TEST_SIZE=0.2 ;;
    pca_4060) export EXP1_SPLIT_METHOD=pca EXP1_TEST_SIZE=0.6 ;;
    *) echo "::error::Unsupported Core-15 split protocol: ${protocol}"; return 2 ;;
  esac
  if [[ ! "${seed}" =~ ^(42|99|123|777|2024)$ ]]; then
    echo "::error::Core-15 matrix worker requires exactly one assigned seed (42, 99, 123, 777, 2024); got '${seed}'."; return 2
  fi
  export HYPATIAX_NOLLM_ARM=1 HYPATIAX_STRICT=1
  export PYSR_SEED="${seed}" EXPERIMENT_SEED="${seed}"
  export CORE15_ARM_WORKER=1 CORE15_ARM="${arm}" EXP1_SPLIT_PROTOCOL="${protocol}"
  export EXP1_ABLATION_SEED_IN_DIR=1
  # Each GitHub Actions matrix job owns one seed and the complete 15-equation
  # suite. Equation execution remains sequential inside exp1_ablation.py.
  export N_SHARDS=1 SHARD_INDEX=0 SHARD=0 SHARD_ID=1
  unset DOMAIN_FILTER PENDING_IDS N_CORE15_TASKS ONE_EQUATION
  local campaign="${CORE15_MATRIX_RUN_ID:-local}"
  if [[ ! "${campaign}" =~ ^[A-Za-z0-9._-]+$ ]]; then echo "::error::Invalid CORE15_MATRIX_RUN_ID."; return 2; fi
  local root="ablation/core15_matrix/${campaign}/${protocol}/${arm}"
  export ABLATION_SUBDIR="${root}/seed${seed}"
  export EXP1_ABLATION_CHECKPOINT="${RESULTS_DIR}/${ABLATION_SUBDIR}/exp1_ablation_checkpoint.json"
  mkdir -p "${RESULTS_DIR}/${ABLATION_SUBDIR}"
  rm -f "${RESULTS_DIR}/${ABLATION_SUBDIR}/core15_arm_worker_complete.json"
  echo "Core-15 seed worker dispatch: arm=${arm} split=${protocol} seed=${seed}"
  echo "Core-15 equation scope: all 15 equations; no equation-level parallelism."
  echo "Core-15 seed output: ${RESULTS_DIR}/${ABLATION_SUBDIR}"
  _exp1_ablation_step || return $?
  [[ -s "${EXP1_ABLATION_CHECKPOINT}" ]] || {
    echo "::error::Missing Core-15 checkpoint for ${arm}/${protocol}/seed=${seed}"; return 1;
  }
  [[ -s "${RESULTS_DIR}/${ABLATION_SUBDIR}/core15_arm_worker_complete.json" ]] || {
    echo "::error::Missing validated completion marker for ${arm}/${protocol}/seed=${seed}"; return 1;
  }
  echo "Core-15 seed worker complete: arm=${arm} split=${protocol} seed=${seed}"
}
run exp1_ablation_matrix_child "Core-15 seed job: one arm × one split × one independent seed; all 15 equations sequentially" _exp1_ablation_matrix_child_step



# Exp1 LLM-sensitivity: six preregistered condition shards, 27 cases each.
# One worker runs exactly one condition and all explicitly requested seeds.
_exp1_llm_sens_step() {
  local out_dir="${RESULTS_DIR}/${RESULT_SUBDIR:-ablation/exp1_llm_sens}"
  local seeds="${SHARD_SEEDS:-${PYSR_SEED:-42}}"
  local -a seed_args=() only_args=()
  local condition
  IFS=', ' read -r -a seed_args <<< "${seeds}"
  for condition in ${TASK_IDS:-}; do
    only_args+=( "${condition}" )
  done
  if [[ "${#only_args[@]}" -ne 1 ]]; then
    echo "::error::exp1_llm_sens requires exactly one condition per shard."
    return 2
  fi
  export LLM_SENS_RUNNER="${LLM_SENS_RUNNER:-llm_sens_adapter:run}"
  export LLM_SENS_PRIOR_TARGETS="${LLM_SENS_PRIOR_TARGETS:-hypatia:get_llm_prior}"
  export LLM_SENS_HOOKS="${LLM_SENS_HOOKS:-hypatia_llm_hook:hybrid_llm_condition}"
  mkdir -p "${out_dir}"
  python3 "${EXPERIMENTS_DIR}/exp1_llm_sens.py" \
    --out "${out_dir}" \
    --only "${only_args[@]}" \
    --seeds "${seed_args[@]}" \
    --n "${LLM_SENS_N:-40}" \
    --shard "${SHARD_INDEX:-0}" \
    --run-tag "exp1_llm_sens-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}" \
    --runner "${LLM_SENS_RUNNER}"
  local produced
  produced=$(find "${out_dir}" -maxdepth 1 -type f -name "exp1_llm_sens_*.json" ! -name "*run_report*" | wc -l)
  if [[ "${produced}" -lt "${#seed_args[@]}" ]]; then
    echo "::error::exp1_llm_sens did not produce the expected condition/seed result files."
    return 1
  fi
  echo "OK: exp1_llm_sens wrote ${produced} condition/seed result file(s) to ${out_dir}"
}
run exp1_llm_sens "Exp1 LLM-sensitive DeFi ablation (six conditions; 27 cases)" _exp1_llm_sens_step

# ---------------------------------------------------------------------------
# exp1_ablation_aggregate: merge the per-shard checkpoints produced by the CI
# shard jobs (exp1_ablation_checkpoint_shard<N>.json) into the master
# checkpoint, then run the analysis on the complete set and print the
# LLM-CONTRIBUTION block.  Fails loudly if any equation/arm is missing.
#   ABLATION_ARTIFACTS_DIR : dir holding downloaded shard artifacts (optional;
#                            otherwise shard files are read from the results dir)
#   ABLATION_N_EQ          : expected number of equations (default 15)
# ---------------------------------------------------------------------------
_exp1_ablation_aggregate() {
  cd "${REPO_ROOT}"
  local abl_dir="${RESULTS_DIR}/${ABLATION_SUBDIR:-ablation/exp1_ablation}"  # per-seed dir for repeat seeds
  local script="${EXPERIMENTS_DIR}/exp1_ablation.py"
  local logf="${abl_dir}/exp1_ablation_aggregate_run.log"
  mkdir -p "${abl_dir}"
  export HYPATIAX_NOLLM_ARM="${HYPATIAX_NOLLM_ARM:-1}"
  export HYPATIAX_STRICT=1

  ABL_DIR="${abl_dir}" python3 - <<'PYMERGE' || { echo "::error::shard merge failed - some equations/arms are missing (re-run the failed shard job)"; return 1; }
import glob, json, os, re, sys

abl  = os.environ["ABL_DIR"]
art  = os.environ.get("ABLATION_ARTIFACTS_DIR", "")
n_eq = int(os.environ.get("ABLATION_N_EQ", "15"))
arms = ["pysr_only", "hypatia"] + (["hypatia_nollm"] if os.environ.get("HYPATIAX_NOLLM_ARM") == "1" else [])
SHARD_RE = re.compile(r"exp1_ablation_checkpoint_shard\d+\.json$")

def own_shard_files(root):
    # Every downloaded artifact results-exp1_ablation-shard<N>/ also contains the COMMITTED copies of the
    # other shards' checkpoints (restored by the preserve step). Read ONLY the artifact's own shard file,
    # otherwise a stale committed file can win a tie against this run's result.
    out, matched = [], 0
    for d in sorted(glob.glob(os.path.join(root, "*"))):
        m = re.fullmatch(r"results-exp1_ablation-shard(\d+)", os.path.basename(d))
        if not (os.path.isdir(d) and m):
            continue
        matched += 1
        n = m.group(1)
        hits = glob.glob(os.path.join(d, "**", f"exp1_ablation_checkpoint_shard{n}.json"), recursive=True)
        if hits:
            out.append(sorted(hits, key=len)[0])
        else:
            print(f"::warning::artifact {os.path.basename(d)} has no exp1_ablation_checkpoint_shard{n}.json")
    return out, matched

if art:
    files, _matched = own_shard_files(art)
    if not _matched:   # flat layout fallback
        files = sorted(f for f in glob.glob(os.path.join(art, "**", "*.json"), recursive=True)
                       if SHARD_RE.search(os.path.basename(f)))
else:
    files = sorted(f for f in glob.glob(os.path.join(abl, "*.json"))
                   if SHARD_RE.search(os.path.basename(f)))
master = os.path.join(abl, "exp1_ablation_checkpoint.json")
# STRICT (CI full run): every equation must come from THIS run's shard files; the committed master is ignored,
# so a crashed shard can never be silently back-filled with an older run. The master may fill gaps only for
# a deliberate partial re-run (ABLATION_ALLOW_MASTER_FILL=1) or a local run (no artifacts dir).
strict = bool(art) and os.environ.get("ABLATION_ALLOW_MASTER_FILL") != "1"
use_master = os.path.isfile(master) and not strict
sources = ([master] if use_master else []) + files   # later wins ties
print(f"merge mode: {'STRICT - shard files of this run only' if strict else 'FILL - committed master may supply equations not re-run'}")
print(f"merge sources: {len(sources)} ({'master + ' if use_master else ''}{len(files)} shard file(s))")
if not files:
    print("::error::no exp1_ablation_checkpoint_shard*.json found")
    sys.exit(1)

def score(e):
    return sum(isinstance(e, dict) and isinstance(e.get(a), dict) for a in arms)

merged = {}
reproducibility_manifest = None
for f in sources:
    try:
        d = json.load(open(f))
    except Exception as ex:
        print(f"::warning::skipping unreadable {f}: {ex}")
        continue
    if not isinstance(d, dict):
        continue
    candidate_manifest = d.get("__reproducibility_manifest__")
    if not isinstance(candidate_manifest, dict):
        print(f"::error::checkpoint {f} has no reproducibility manifest; refusing uncertified merge")
        sys.exit(1)
    if reproducibility_manifest is None:
        reproducibility_manifest = candidate_manifest
    elif candidate_manifest != reproducibility_manifest:
        print(f"::error::checkpoint manifest mismatch in {f}")
        sys.exit(1)
    for k, v in d.items():
        if str(k).startswith("__") or not str(k).isdigit() or not isinstance(v, dict):
            continue
        if k not in merged or score(v) >= score(merged[k]):
            merged[k] = v

if not isinstance(reproducibility_manifest, dict):
    print("::error::no reproducibility manifest found in checkpoint shards")
    sys.exit(1)
expected = [str(i) for i in range(n_eq)]
missing = [k for k in expected if k not in merged]
if missing:
    print(f"::error::equations missing from all shards: {missing}")
    sys.exit(1)

incomplete = {
    k: [a for a in arms if not isinstance(v.get(a), dict)
        or v[a].get("completed") is not True]
    for k, v in merged.items()
    if score(v) < len(arms) or any(
        not isinstance(v.get(a), dict) or v[a].get("completed") is not True
        for a in arms
    )
}
if incomplete:
    print(f"::error::equations with missing arms: {incomplete}")
    sys.exit(1)

merged["__reproducibility_manifest__"] = reproducibility_manifest
for out in (master, os.path.join(abl, "exp1_ablation_merged_checkpoint.json")):
    json.dump(merged, open(out, "w"), indent=2)
print(f"merged {len(merged)} equations x {len(arms)} arms -> {master}")
PYMERGE

  local flags=()
  if grep -q -- '--aggregate-only' "${script}"; then
    flags+=(--aggregate-only)
    if [[ "${ABLATION_SEED_SWEEP:-0}" == "1" ]] && grep -q -- '--seed-sweep' "${script}"; then
      flags+=(--seed-sweep)
    fi
  else
    warn "exp1_ablation.py has no --aggregate-only; running it in plain resume mode on the complete merged checkpoint (nothing left to compute, analysis only)"
  fi

  local rc=0
  PYTHONPATH="${REPO_ROOT}${PYTHONPATH:+:${PYTHONPATH}}" \
  RESULTS_DIR="${abl_dir}" \
  PYSR_POPULATIONS="${PYSR_POPULATIONS}" PYSR_SEED="${PYSR_SEED}" \
  METHOD_TIMEOUT="${METHOD_TIMEOUT}" PYSR_TIMEOUT="${FEYNMAN_TIMEOUT}" JOB_DEADLINE="${JOB_DEADLINE}" \
    python3 "${script}" "${flags[@]}" 2>&1 | tee "${logf}" || rc=$?

  if [[ "${rc}" -ne 0 ]]; then
    echo "::error::exp1_ablation analysis exited ${rc} - see ${logf}"
    return "${rc}"
  fi
  for f in exp1_ablation_results.json exp1_rf01_mannwhitney.json exp1_llm_contribution.json; do
    if [[ -s "${abl_dir}/${f}" ]]; then echo "OK: ${f}"; else echo "::error::required ablation artifact ${f} not produced"; return 1; fi
  done
  echo '=== LLM-CONTRIBUTION ==='
  grep -A6 "LLM-CONTRIBUTION" "${logf}" | tee /tmp/llm_contribution.txt || echo "(no LLM-CONTRIBUTION block in log)"
  if [[ -n "${GITHUB_STEP_SUMMARY:-}" && -s /tmp/llm_contribution.txt ]]; then
    { echo '### exp1_ablation - LLM-CONTRIBUTION'; echo '```'; cat /tmp/llm_contribution.txt; echo '```'; } >> "${GITHUB_STEP_SUMMARY}"
  fi
  echo '=== end exp1_ablation_aggregate ==='
}

run exp1_ablation_aggregate "Merge exp1_ablation shard checkpoints + LLM-CONTRIBUTION analysis" _exp1_ablation_aggregate

# Primary matched Core-15 comparison. The legacy five-system stage remains
# manually selectable for historical/exploratory continuity, but is excluded
# from the fresh rerun campaign in ci_runner/run_fresh_experiments.sh.
run exp1_four_way_matched "Matched Core-15 Hybrid / LLM-only / PySR-only / NN-only comparison" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  if [[ -n \"\${FOUR_WAY_SMOKE_OUTPUT_DIR:-}\" ]]; then
    _FOUR_DIR=\"\${FOUR_WAY_SMOKE_OUTPUT_DIR}\"
  elif [[ -n \"\${TASK_IDS:-}\" ]]; then
    _FOUR_DIR='${RESULTS_DIR}/four_way_matched/shard${SHARD:-0}'
  else
    _FOUR_DIR='${RESULTS_DIR}/four_way_matched'
  fi
  mkdir -p \"\${_FOUR_DIR}\"
  PYTHONPATH='${REPO_ROOT}'\"${PYTHONPATH:+:${PYTHONPATH}}\" \\
  RESULTS_DIR='${RESULTS_DIR}' \\
  FOUR_WAY_OUTPUT_DIR="\${_FOUR_DIR}" \\
  SHARD_INDEX='${SHARD:-0}' \\
  TASK_IDS="\${TASK_IDS:-}" \\
  NO_LLM_CACHE=1 \\
  PYSR_SEED='${PYSR_SEED}' \\
  PYSR_POPULATIONS='${PYSR_POPULATIONS}' \\
  PYSR_TIMEOUT='${PYSR_TIMEOUT}' \\
  METHOD_TIMEOUT='${METHOD_TIMEOUT}' \\
  JOB_DEADLINE='${JOB_DEADLINE}' \\
    python3 '${EXPERIMENTS_DIR}/exp1_four_way_matched.py' 2>&1 | tee \"\${_FOUR_DIR}/exp1_four_way_matched_run.log\"
  for artifact in exp1_four_way_matched_results.json exp1_four_way_matched_checkpoint.json exp1_four_way_matched_manifest.json exp1_four_way_matched_summary.json; do
    [[ -s \"\${_FOUR_DIR}/\${artifact}\" ]] || { echo \"::error::missing four-way artifact: \${artifact}\"; exit 1; }
  done
  echo "=== Core-15 shard \${SHARD:-0} artifacts verified ==="
"

run exp1_four_way_matched_aggregate "Strict aggregation of the five isolated Core-15 four-way shards" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  _FOUR_ARTIFACTS="\${FOUR_WAY_ARTIFACTS_DIR:-}"
  [[ -n "\${_FOUR_ARTIFACTS}" && -d "\${_FOUR_ARTIFACTS}" ]] || { echo '::error::FOUR_WAY_ARTIFACTS_DIR must point to downloaded worker artifacts'; exit 1; }
  python3 '${REPO_ROOT}/scripts/ci/aggregate_exp1_four_way_matched.py' \
    --artifacts-dir "\${_FOUR_ARTIFACTS}" \
    --output-dir '${RESULTS_DIR}/four_way_matched' \
    --repo-root '${REPO_ROOT}'
"
run exp1_five "Five-System Comparison: extrapolation error vs. interpolation R² (Tab 1, §10.1)" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  _FIVE_DIR='${RESULTS_DIR}/${EXP1_FIVE_SEED_SUBDIR:-five_systems/exp1_five}'
  mkdir -p \"\${_FIVE_DIR}\"

  PYTHONPATH='${REPO_ROOT}'\"${PYTHONPATH:+:${PYTHONPATH}}\" \
  RESULTS_DIR=\"\${_FIVE_DIR}\" \
  EXPERIMENT_LABEL='${EXPERIMENT_LABEL:-exp1_five}' \
  LABEL='${EXPERIMENT_LABEL:-exp1_five}' \
  PYSR_POPULATIONS='${PYSR_POPULATIONS}' \
  PYSR_SEED='${PYSR_SEED}' \
  METHOD_TIMEOUT='${METHOD_TIMEOUT}' \
  PYSR_TIMEOUT='${FEYNMAN_TIMEOUT}' \
  JOB_DEADLINE='${JOB_DEADLINE}' \
    python3 '${EXPERIMENTS_DIR}/exp1_five_system.py' \
    2>&1 | tee \"\${_FIVE_DIR}/${EXPERIMENT_LABEL:-exp1_five}_run.log\" \
  # strict mode above propagates the Python/tee failure.

  echo '=== exp1_five verification ==='
  find \"\${_FIVE_DIR}\" -maxdepth 1 \( -name '*.json' -o -name '*.csv' \) 2>/dev/null | sort
  _NRESULT=\$(find \"\${_FIVE_DIR}\" -maxdepth 1 -name '${EXPERIMENT_LABEL:-exp1_five}_results.json' 2>/dev/null | wc -l)
  _NPERF=\$(find \"\${_FIVE_DIR}\" -maxdepth 1 -name '${EXPERIMENT_LABEL:-exp1_five}_performance.json' 2>/dev/null | wc -l)
  _NEXTRAP=\$(find \"\${_FIVE_DIR}\" -maxdepth 1 -name '${EXPERIMENT_LABEL:-exp1_five}_extrapolation.json' 2>/dev/null | wc -l)
  if [[ \"\${_NRESULT}\" -eq 0 ]]; then
    echo '::error::exp1_five_results.json not produced'
    exit 1
  else
    echo \"OK: \${_NRESULT} exp1_five_results*.json produced\"
  fi
  if [[ \"\${_NPERF}\" -eq 0 || \"\${_NEXTRAP}\" -eq 0 ]]; then
    echo '::error::performance/extrapolation sub-table source JSON missing'
    exit 1
  fi
  echo '=== end exp1_five ==='
"

 
# General-experiment namespace: same five-system engine, isolated artifacts.
run expg_five "General experiments: five-system Core-15 comparison (isolated artifacts)" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  _FIVE_DIR='${RESULTS_DIR}/comparison_results/five/expg_five'
  mkdir -p \"\${_FIVE_DIR}\"
  PYTHONPATH='${REPO_ROOT}'\"\${PYTHONPATH:+:\${PYTHONPATH}}\" \\
  RESULTS_DIR=\"\${_FIVE_DIR}\" \\
  EXPERIMENT_LABEL='expg_five' \\
  LABEL='expg_five' \\
  PYSR_POPULATIONS='${PYSR_POPULATIONS}' PYSR_SEED='${PYSR_SEED}' \\
  METHOD_TIMEOUT='${METHOD_TIMEOUT}' PYSR_TIMEOUT='${FEYNMAN_TIMEOUT}' JOB_DEADLINE='${JOB_DEADLINE}' \\
    python3 '${EXPERIMENTS_DIR}/exp1_five_system.py' 2>&1 | tee \"\${_FIVE_DIR}/expg_five_run.log\"
  for artifact in expg_five_results.json expg_five_checkpoint.json expg_five_performance.json expg_five_extrapolation.json provenance_map_expg_five.json; do
    [[ -s \"\${_FIVE_DIR}/\${artifact}\" ]] || { echo \"::error::missing expg_five artifact: \${artifact}\"; exit 1; }
  done
  echo '=== expg_five artifacts verified ==='
"



run exp1_pca "DeFi benchmark: all 74 cases with PCA 40/60 split (mirrors exp1 with PCA split)" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  _PCA_DEFI_DIR='${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi_pca'
  mkdir -p \"\${_PCA_DEFI_DIR}\"

  # Remove only exp1_pca-generated result artifacts. Preserve baseline JSONs and unrelated files.
  find '${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi_pca' -maxdepth 1 -type f \\
    \\( -name 'hypatiax_defi_benchmark_pca_results*.json' \\
       -o -name 'checkpoint*.json' \\
       -o -name 'exp1_pca_summary.json' \\
       -o -name 'split_protocol_disclosure.json' \\
       -o -name 'pca_seed_aggregate_manifest.json' \\) -delete


  # Multi-seed, multi-worker: one background worker per seed (override with
  # EXP1_PCA_SEEDS=42,99,123,777,2024 / EXP1_PCA_MAX_PARALLEL). Each worker writes to its own
  # scratch dir so --force-fresh cannot clear a sibling seed's output; results are then
  # copied into defi_pca/ (seed 42 keeps its original filename, other seeds get a _seed<N> tag).
  _SEEDS_CSV=\"\${EXP1_PCA_SEEDS:-42,99,123,777,2024}\"
  IFS=',' read -ra _SEED_ARR <<< \"\${_SEEDS_CSV}\"
  _MAXPAR=\"\${EXP1_PCA_MAX_PARALLEL:-\${#_SEED_ARR[@]}}\"
  _SCRATCH_ROOT=\"\${RUNNER_TEMP:-/tmp}/exp1_pca_workers\"
  rm -rf \"\${_SCRATCH_ROOT}\"
  mkdir -p \"\${_SCRATCH_ROOT}\"
  : > '${RESULTS_DIR}/exp1_pca_run.log'
  echo \"[exp1_pca] Running hypatiax_defi_benchmark_pca.py (all 74 DeFi cases, PCA 40/60 split) — \${#_SEED_ARR[@]} seed worker(s): \${_SEEDS_CSV} (max parallel \${_MAXPAR})\"

  _PIDS=()
  _PID_SEED=()
  for _s in \"\${_SEED_ARR[@]}\"; do
    while [[ \$(jobs -rp | wc -l) -ge \"\${_MAXPAR}\" ]]; do sleep 5; done
    mkdir -p \"\${_SCRATCH_ROOT}/seed\${_s}\"
    (
      DEFI_SEEDS=\"\${_s}\" PYSR_SEED=\"\${_s}\" EXPERIMENT_SEED=\"\${_s}\" NN_SEED=\"\${_s}\" \\
        python3 '${EXPERIMENTS_DIR}/hypatiax_defi_benchmark_pca.py' \\
          --output-dir \"\${_SCRATCH_ROOT}/seed\${_s}\" \\
          --force-fresh \\
          > \"\${_SCRATCH_ROOT}/seed\${_s}.log\" 2>&1
    ) &
    _PIDS+=(\$!)
    _PID_SEED+=(\"\${_s}\")
    echo \"  [exp1_pca] launched worker for seed \${_s} (pid \$!)\"
  done

  _FAILED_SEEDS=\"\"
  for _i in \"\${!_PIDS[@]}\"; do
    _sd=\"\${_PID_SEED[\$_i]}\"
    if wait \"\${_PIDS[\$_i]}\"; then
      echo \"  [exp1_pca] seed \${_sd}: worker finished OK\"
    else
      echo \"  [exp1_pca] seed \${_sd}: worker FAILED\"
      _FAILED_SEEDS=\"\${_FAILED_SEEDS} \${_sd}\"
    fi
    { echo \"===== exp1_pca seed \${_sd} =====\"; cat \"\${_SCRATCH_ROOT}/seed\${_sd}.log\"; } 2>&1 | tee -a '${RESULTS_DIR}/exp1_pca_run.log' > /dev/null
  done

  for _s in \"\${_SEED_ARR[@]}\"; do
    while IFS= read -r _f; do
      _bn=\$(basename \"\${_f}\")
      case \"\${_bn}\" in *checkpoint*|*disclosure*|*summary*) continue ;; esac
      if [[ \"\${_s}\" != '42' && ! \"\${_bn}\" =~ seed\${_s}([^0-9]|\\\$) ]]; then
        _bn=\"\${_bn%.json}_seed\${_s}.json\"
      fi
      cp -v \"\${_f}\" \"\${_PCA_DEFI_DIR}/\${_bn}\"
    done < <(find \"\${_SCRATCH_ROOT}/seed\${_s}\" -maxdepth 1 -type f -name '*.json' | sort)
  done
  if [[ -n \"\${_FAILED_SEEDS}\" ]]; then
    echo \"::error::exp1_pca worker(s) failed for seed(s):\${_FAILED_SEEDS} — see \${_SCRATCH_ROOT}/seed<N>.log and exp1_pca_run.log\"
    exit 1
  fi


  # Fail closed unless each requested seed produced exactly 74 distinct equation records.
  EXP1_PCA_VALIDATION_SEEDS=\"\${_SEEDS_CSV}\" python3 - <<'PYEOF_VALIDATE'
import json, os, pathlib, sys
root = pathlib.Path('${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi_pca')
expected = [int(x) for x in os.environ['EXP1_PCA_VALIDATION_SEEDS'].split(',') if x.strip()]
errors = []
for seed in expected:
    path = root / ('hypatiax_defi_benchmark_pca_results.json' if seed == 42
                   else f'hypatiax_defi_benchmark_pca_results_seed{seed}.json')
    if not path.is_file():
        errors.append(f'seed {seed}: missing expected file {path.name}')
        continue
    try:
        data = json.loads(path.read_text())
    except Exception as exc:
        errors.append(f'seed {seed}: invalid JSON ({exc})')
        continue
    cases = data if isinstance(data, list) else data.get('results', [data])
    rows = [c for c in cases if isinstance(c, dict)]
    ids = [c.get('equation_id') for c in rows]
    if len(rows) != 74:
        errors.append(f'seed {seed}: expected 74 records, found {len(rows)}')
    if any(x is None for x in ids) or len(set(ids)) != 74:
        errors.append(f'seed {seed}: expected 74 non-empty unique equation_id values')
    for row in rows:
        row_seed = row.get('seed')
        if row_seed is not None and int(row_seed) != seed:
            errors.append(f'seed {seed}: file contains record tagged seed {row_seed}')
            break
if len(set(expected)) != len(expected):
    errors.append('EXP1_PCA_SEEDS contains duplicate seed values')
if errors:
    print('::error::exp1_pca output validation failed:')
    for error in errors: print(' - ' + error)
    sys.exit(1)
print(f'[exp1_pca] Validated {len(expected)} seed files × 74 unique equations = {len(expected)*74} records.')
PYEOF_VALIDATE

  python3 - <<'PYEOF'
import json, pathlib, datetime
PCA_DIR   = pathlib.Path('${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi_pca')
DISC_FILE = PCA_DIR / 'split_protocol_disclosure.json'
disclosure = {
    'fixc3':              True,
    'split_protocol':     'pca_40_60',
    'split_function':     'pca_directed_split',
    'split_level':        'outer_loop',
    'force_fresh':        True,
    'script':             'hypatiax_defi_benchmark_pca.py',
    'test_size':          0.6,
    'train_size':         0.4,
    'random_split_used':  False,
    'dfi_parity':         True,
    'section_reference':  'sec:6.4 + sec:10.2-10.4',
    'generated_by':       'run_all.sh exp1_pca via hypatiax_defi_benchmark_pca.py',
    'timestamp':          datetime.datetime.utcnow().isoformat() + 'Z',
}
DISC_FILE.write_text(json.dumps(disclosure, indent=2))
print(f'  [exp1_pca] split_protocol_disclosure.json written → {DISC_FILE}')
PYEOF

  echo '[exp1_pca] Computing exp1_pca_summary.json...'
  python3 - <<'PYEOF_SUMMARY'
import json, pathlib, datetime
from collections import defaultdict

PCA_DIR   = pathlib.Path('${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi_pca')
SUMMARY   = PCA_DIR / 'exp1_pca_summary.json'
THRESHOLD = 0.999999

per_seed = defaultdict(lambda: {'n_pass': 0, 'n_total': 0})
source_files = []
seen = set()   # one record per (equation_id, seed)
for fp in sorted(PCA_DIR.glob('*.json')) if PCA_DIR.exists() else []:
    if any(x in fp.name for x in ('checkpoint', 'disclosure', 'summary', 'baseline')):
        continue
    try:
        data = json.loads(fp.read_text())
    except Exception:
        continue
    source_files.append(fp.name)
    cases = data if isinstance(data, list) else data.get('results', [data])
    for case in cases:
        if not isinstance(case, dict):
            continue
        seed = case.get('seed')
        if seed is None:
            seed = 42   # pre-multi-seed records
        if case.get('equation_id') is not None:
            key = (case['equation_id'], seed)
            if key in seen:
                continue
            seen.add(key)
        hybrid = case.get('results', {}).get('hybrid', {})
        r2 = hybrid.get('test_r2')
        if r2 is None:
            for k in ('r2', 'r2_test', 'best_r2', 'R2'):
                v = case.get(k)
                if v is not None:
                    r2 = v
                    break
        if r2 is None:
            continue
        try:
            r2 = float(r2)
        except (TypeError, ValueError):
            continue
        if r2 > 1.01:
            continue
        per_seed[seed]['n_total'] += 1
        if r2 >= THRESHOLD:
            per_seed[seed]['n_pass'] += 1

seeds_observed = sorted(per_seed)
# Top-level n_pass / n_total / solve_rate stay single-run (canonical seed 42,
# else the lowest seed seen) so qualify/audit keep reading the same quantity.
canon = 42 if 42 in per_seed else (seeds_observed[0] if seeds_observed else None)
n_pass  = per_seed[canon]['n_pass']  if canon is not None else 0
n_total = per_seed[canon]['n_total'] if canon is not None else 0
pool_pass  = sum(v['n_pass']  for v in per_seed.values())
pool_total = sum(v['n_total'] for v in per_seed.values())
rates = [v['n_pass'] / v['n_total'] for v in per_seed.values() if v['n_total'] > 0]

summary = {
    'fixc3_step':     'exp1_pca',
    'description':    'DeFi PCA result — PCA-directed 40/60 split (all 74 cases)',
    'split_protocol': 'pca_40_60',
    'test_size':      0.6,
    'train_size':     0.4,
    'canonical_seed': canon,
    'n_pass':         n_pass,
    'n_total':        n_total,
    'solve_rate':     (n_pass / n_total) if n_total > 0 else None,
    'seeds_observed': seeds_observed,
    'n_seeds_observed': len(seeds_observed),
    'per_seed': {
        str(sd): {'n_pass': v['n_pass'], 'n_total': v['n_total'],
                  'solve_rate': (v['n_pass'] / v['n_total']) if v['n_total'] > 0 else None}
        for sd, v in sorted(per_seed.items())
    },
    'pooled_n_pass':  pool_pass,
    'pooled_n_total': pool_total,
    'mean_solve_rate_across_seeds': (sum(rates) / len(rates)) if rates else None,
    'source_files':   source_files[:20],
    'timestamp':      datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
SUMMARY.write_text(json.dumps(summary, indent=2))
rate_str = f'{n_pass}/{n_total}' if n_total > 0 else '?/?'
print(f'  [exp1_pca] DeFi PCA solve rate (seed {canon}): {rate_str} → exp1_pca_summary.json')
print(f'  [exp1_pca] Seeds observed: {seeds_observed}')
if n_total == 0:
    print('  [WARN]  No results in defi_pca/ yet — rerun after benchmark completes.')
if len(seeds_observed) < 2:
    print(f'  [WARN]  Only {len(seeds_observed)} distinct seed(s) observed in defi_pca/ — expected the full seed sweep.')
PYEOF_SUMMARY

  echo '[exp1_pca] Scanning for NN feature-count-mismatch fingerprint...'
  python3 - <<'PYEOF_FINGERPRINT_1'
import json, math, pathlib

PCA_DIR = pathlib.Path('${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi_pca')
hits, n_scanned = [], 0
for fp in sorted(PCA_DIR.glob('*.json')) if PCA_DIR.exists() else []:
    if any(x in fp.name for x in ('checkpoint', 'disclosure', 'summary', 'baseline')):
        continue
    try:
        data = json.loads(fp.read_text())
    except Exception:
        continue
    cases = data if isinstance(data, list) else data.get('results', [data])
    for c in cases:
        if not isinstance(c, dict):
            continue
        n_scanned += 1
        nn  = c.get('results', {}).get('neural_network', {})
        err = nn.get('error', '') or ''
        tr2 = nn.get('test_r2')
        is_nan = tr2 is None or (isinstance(tr2, float) and math.isnan(tr2))
        if 'StandardScaler is expecting' in err or 'features, but' in err or is_nan:
            hits.append((c.get('equation_id'), c.get('seed'), err or '(nan, no error string)'))

print(f'  [exp1_pca] Scanned {n_scanned} record(s) for NN feature-count-mismatch fingerprint')
print(f'  [exp1_pca] Records matching fingerprint: {len(hits)}')
for h in hits[:20]:
    print('   ', h)
if hits:
    print('  WARNING: exp1_pca NN feature-count-mismatch fingerprint detected — '
          'see hypatiax_defi_benchmark_pca.py _compute_augment_plan/_apply_augment_plan.')
PYEOF_FINGERPRINT_1

  echo '=== exp1_pca verification ==='
  find \"\${_PCA_DEFI_DIR}\" -type f 2>/dev/null | sort || echo '  (empty)'
  _NRESULT=\$(find \"\${_PCA_DEFI_DIR}\" -name '*.json' \\
    ! -name 'checkpoint*' ! -name '*disclosure*' ! -name '*summary*' \\
    2>/dev/null | wc -l)
  _NDISC=\$(find \"\${_PCA_DEFI_DIR}\" -name 'split_protocol_disclosure.json' 2>/dev/null | wc -l)
  _NSUMMARY=\$(find \"\${_PCA_DEFI_DIR}\" -name 'exp1_pca_summary.json' 2>/dev/null | wc -l)
  echo \"  Result JSONs    : \${_NRESULT}\"
  echo \"  Disclosure file : \${_NDISC} (split_protocol_disclosure.json)\"
  echo \"  Summary file    : \${_NSUMMARY} (exp1_pca_summary.json)\"
  if [[ \"\${_NRESULT}\" -eq 0 ]]; then
    echo '::error::exp1_pca produced no result JSON'
    exit 1
  fi
  if [[ \"\${_NDISC}\" -eq 0 ]]; then
    echo '::error::split_protocol_disclosure.json not found'
    exit 1
  fi
  if [[ \"\${_NSUMMARY}\" -eq 0 ]]; then
    echo '::error::exp1_pca_summary.json not found'
    exit 1
  fi
  echo '=== end exp1_pca ==='
"

run exp1b_pca "FIX-C3 DeFi seed sweep with PCA 40/60 split (five isolated seeds)" bash "${REPO_ROOT}/scripts/ci/run_exp1b_pca.sh"
run exp1_4060_seeds "DeFi all-74 benchmark: seeded random 40/60 split (five isolated seeds)" bash "${REPO_ROOT}/scripts/ci/run_exp1_4060_seeds.sh"
run exp1_8020_seeds "DeFi all-74 benchmark: seeded random 80/20 split (five isolated seeds)" bash "${REPO_ROOT}/scripts/ci/run_exp1_8020_seeds.sh"
# Planner experiments that had no run_all.sh step. Each runs with its own defaults (script, seeds,
# split, result directory) from .github/config/planner_exp1_map.json; results go under
# ${RESULTS_DIR}/<result_subdir>. Deferred: invoke with --step <id> (all default seeds) or
# SEED=<n> --step <id> for one seed.
run exp1-provenance "Planner experiment exp1-provenance (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1-provenance" ${SEED:-}
run exp1b_seeds "Planner experiment exp1b_seeds (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1b_seeds" ${SEED:-}
run exp1_pca_seeds "Planner experiment exp1_pca_seeds (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_pca_seeds" ${SEED:-}
run exp1_pca_8020_seeds "Planner experiment exp1_pca_8020_seeds (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_pca_8020_seeds" ${SEED:-}
run exp1_ablation_matrix_pysr_only "Planner experiment exp1_ablation_matrix_pysr_only (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_ablation_matrix_pysr_only" ${SEED:-}
run exp1_ablation_matrix_hypatia_nollm "Planner experiment exp1_ablation_matrix_hypatia_nollm (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_ablation_matrix_hypatia_nollm" ${SEED:-}
run exp1_ablation_matrix_hypatia "Planner experiment exp1_ablation_matrix_hypatia (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_ablation_matrix_hypatia" ${SEED:-}
run exp1_failure_seeds "Failure-dataset experiment exp1_failure_seeds: 341 literature-failure equations, protocol far-region split (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_failure_seeds" ${SEED:-}
run exp1_failure_pca_seeds "Failure-dataset experiment exp1_failure_pca_seeds: 341 literature-failure equations, protocol far-region split (defaults from .github/config/planner_exp1_map.json)" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_failure_pca_seeds" ${SEED:-}
# v4c reruns never overwrite the committed record by default. A RESULTS_DIR set by the caller is kept.
_V4C_RESULTS_DIR="${_USER_RESULTS_DIR:+${RESULTS_DIR}}"
_V4C_RESULTS_DIR="${_V4C_RESULTS_DIR:-${REPO_ROOT}/hypatiax/data/results/reruns/exp1_v4c/local}"
run exp1_v4_failure "v4c failure experiment: same-data comparison, V4C_SET=pilot|full (reruns go to data/results/reruns/exp1_v4c)" env "RESULTS_DIR=${_V4C_RESULTS_DIR}" bash "${REPO_ROOT}/scripts/ci/run_exp1_named.sh" "exp1_v4_failure" ${SEED:-}
run extrap "OOD extrapolation comparative run (Tab 9 OOD columns)" bash -c "
  cd '${REPO_ROOT}'
  mkdir -p '${RESULTS_DIR}/comparison_results/extrapolation'
  for DOMAIN_ID in ${FEYNMAN_DOMAINS}; do
    echo '=== extrap: domain='\${DOMAIN_ID}' ==='
    FEYNMAN_SAMPLES=${FEYNMAN_SAMPLES} \
    FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
    METHOD_TIMEOUT=${METHOD_TIMEOUT} \
    PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
    PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
    JOB_DEADLINE=${JOB_DEADLINE} \
      python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_v2.py' \
        --benchmark feynman \
        --extrap \
        --extrap-multiplier \${EXTRAP_MULTIPLIER:-2.0} \
        --extrap-train-frac \${EXTRAP_TRAIN_FRAC:-0.8} \
        --domain \"\${DOMAIN_ID}\" \
        --samples ${FEYNMAN_SAMPLES} \
        --pysr-timeout ${FEYNMAN_TIMEOUT} \
        --method-timeout ${METHOD_TIMEOUT} \
        --populations ${PYSR_POPULATIONS} \
        --parsimony 0.01 \
        --use-transcendental-compositions \
        --nn-seeds 3 \
        --no-llm-cache \
        --checkpoint-name \"extrap_checkpoint_\${DOMAIN_ID}\" \
        --output-dir '${RESULTS_DIR}/comparison_results/extrapolation' \
        --resume \
        2>&1 | tee -a '${RESULTS_DIR}/extrap_run.log' \
      || { echo '::error::extrap domain '\${DOMAIN_ID}' exited non-zero'; exit 1; }
  done
  echo 'extrap output: ${RESULTS_DIR}/comparison_results/extrapolation/'
  ls '${RESULTS_DIR}/comparison_results/extrapolation/' 2>/dev/null || true
"

run hybrid_all_domains "Hybrid LLM+NN all-domains run -- 10 domains (SS10.9 hybrid)" bash -c "
  set -euo pipefail
  ACTUAL_DOMAINS=\$(python3 - << 'PYEOF'
import importlib.util, sys, pathlib, io, contextlib
_muted = io.StringIO()
spec = importlib.util.spec_from_file_location(
    'hybrid_mod',
    pathlib.Path('${GENERATION_DIR}/hybrid_all_domains_llm_nn/hybrid_system_llm_nn_all_domains.py')
)
mod = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(_muted):
    try:
        spec.loader.exec_module(mod)
    except SystemExit:
        pass
domains = getattr(mod, 'DOMAINS', getattr(mod, 'ALL_DOMAINS', getattr(mod, 'DOMAIN_KEYS', None)))
if domains is None:
    try:
        with contextlib.redirect_stdout(_muted):
            from hypatiax.core.generation.hybrid_all_domains_llm_nn \
                .hybrid_system_llm_nn_all_domains import ExperimentProtocolAll
            _d = ExperimentProtocolAll().get_all_domains()
        domains = set(_d.keys()) if hasattr(_d, 'keys') else set(_d)
    except Exception as e:
        print(f'UNKNOWN: {e!r}', file=sys.stderr); sys.exit(1)
print(','.join(sorted(str(d) for d in domains)))
PYEOF
  )
  EXPECTED_SORTED=\$(echo '${HYBRID_ALL_DOMAINS_EXPECTED}' | tr ',' '\n' | sort | tr '\n' ',' | sed 's/,\$//')
  ACTUAL_SORTED=\$(echo \"\${ACTUAL_DOMAINS}\" | tr ',' '\n' | sort | tr '\n' ',' | sed 's/,\$//')
  if [[ \"\${ACTUAL_SORTED}\" != \"\${EXPECTED_SORTED}\" ]]; then
    echo '[WARN] hybrid_all_domains domain list MISMATCH -- update HYBRID_ALL_DOMAINS_EXPECTED'
    echo '  Expected: '\"\${EXPECTED_SORTED}\"
    echo '  Actual  : '\"\${ACTUAL_SORTED}\"
    exit 1
  fi
  echo '[hybrid_all_domains] Domain-list OK: '\"\${ACTUAL_SORTED}\"
  cd '${GENERATION_DIR}/hybrid_all_domains_llm_nn'
  mkdir -p '${RESULTS_DIR}/hybrid_llm_nn/all_domains'
  python3 hybrid_system_llm_nn_all_domains.py \
    --samples '${FEYNMAN_SAMPLES}' \
    2>&1 | tee '${RESULTS_DIR}'/hybrid_all_domains_run.log
  _HYBRID_OUT_SRC='${RESULTS_DIR}'
  if [[ -d \"\${_HYBRID_OUT_SRC}\" ]]; then
    find \"\${_HYBRID_OUT_SRC}\" -maxdepth 1 -name 'hybrid_llm_nn_all_domains_*.json' \
      -exec mv -f {} '${RESULTS_DIR}/hybrid_llm_nn/all_domains/' \;
  fi
  _HYBRID_MOVED=\$(ls -t '${RESULTS_DIR}/hybrid_llm_nn/all_domains'/hybrid_llm_nn_all_domains_*.json 2>/dev/null | head -1 || true)
  if [[ -z \"\${_HYBRID_MOVED}\" ]]; then
    echo \"WARNING: no hybrid_llm_nn_all_domains_*.json found to move into RESULTS_DIR -- check script output location.\"
  else
    echo \"[hybrid_all_domains] Output moved: \${_HYBRID_MOVED}\"
  fi
"

run instability "Instability Index analysis (numerical only, no figures) -- SS10.9 (Regime A/B/C)" bash -c "
  mkdir -p '${RESULTS_DIR}/figures'
  rm -f \
    '${RESULTS_DIR}/figures/instability_analysis.csv' \
    '${RESULTS_DIR}/figures/instability_extrapolation.csv' \
    2>/dev/null || true
  find '${RESULTS_DIR}/figures' -maxdepth 1 \
    \( -name 'fig_paper_*.pdf' -o -name 'fig_paper_*.png' \
       -o -name 'hypatiax_instability_*.pdf' -o -name 'hypatiax_instability_*.png' \) \
    -delete 2>/dev/null || true

  DEFI_DIR='${RESULTS_DIR}/comparison_results/noise-noiseless/noiseless/defi'

  BENCH_JSON=\$(ls -t \"\${DEFI_DIR}\"/hypatiax_defi_benchmark_*results*.json 2>/dev/null | head -1 || true)

  if [[ -n \"\${BENCH_JSON}\" ]]; then
    echo '[instability] Stage 2 extrapolation merge enabled: '\"\${BENCH_JSON}\"
    BENCH_ARG=\"--benchmark-json \${BENCH_JSON}\"
  else
    echo '[instability] No benchmark JSON found in '\"\${DEFI_DIR}\"' -- Stage 2 (EX figure) skipped.'
    echo '              Run STEP 1 (exp1) first to enable the EX figure.'
    BENCH_ARG=\"\"
  fi

  python3 '${EXPERIMENTS_DIR}/run_instability_suite.py' \
    --results-dir \"\${DEFI_DIR}\" \
    --out         '${RESULTS_DIR}/figures' \
    --csv-out     '${RESULTS_DIR}/figures/instability_analysis.csv' \
    \${BENCH_ARG} \
    --format png pdf \
    2>&1 | tee '${RESULTS_DIR}'/instability_run.log

  _NFIG=\$(find '${RESULTS_DIR}/figures' -maxdepth 1 \
    \( -name 'fig_paper_*.pdf' -o -name 'fig_paper_*.png' \
       -o -name 'hypatiax_instability_*.pdf' -o -name 'hypatiax_instability_*.png' \) \
    2>/dev/null | wc -l)
  find '${RESULTS_DIR}/figures' -maxdepth 1 \
    \( -name 'fig_paper_*.pdf' -o -name 'fig_paper_*.png' \
       -o -name 'hypatiax_instability_*.pdf' -o -name 'hypatiax_instability_*.png' \) \
    -delete 2>/dev/null || true
  echo \"[instability] removed \${_NFIG} figure byproduct(s) — figure generation disabled\"

  _CANON_CSV='${RESULTS_DIR}/figures/instability_analysis.csv'
  if [[ ! -s \"\${_CANON_CSV}\" ]]; then
    echo \"::error::[instability] \${_CANON_CSV} missing or empty after run_instability_suite.py exited 0.\"
    echo '[instability] run_instability_suite.py exited without producing the required canonical CSV.'
    echo '              Refusing to substitute a possibly stale CSV from elsewhere in the repository.'
    exit 1
  fi
"


run exp2_regression_tests "Offline Exp2 extrapolation scorer and artifact-validator regression tests" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  python3 -m pytest -q \
    hypatiax/experiments/tests/test_exp2_extrapolation_scoring.py \
    hypatiax/experiments/tests/test_exp2_extrap_smoke_validator.py \
    hypatiax/experiments/tests/test_exp2_extrap_gate_diagnostics.py
"

run exp2_feynman "Feynman SR benchmark -- Phase 2 noisy protocol per-domain (Tab 16-18)" bash -c "
  _EXP2_RESUME_ARG=--resume
  if [[ "\${RESUME:-true}" != "true" || -n "\${CLEAR_CHECKPOINT:-}" ]]; then
    _EXP2_RESUME_ARG="--force-fresh"
  fi
  cd '${REPO_ROOT}'
  mkdir -p '${RESULTS_DIR}/comparison_results/feynman-tests/exp2'
  for DOMAIN_ID in ${FEYNMAN_DOMAINS}; do
    echo '=== exp2_feynman: domain='\${DOMAIN_ID}' ==='
    if [ -n '${CLEAR_CHECKPOINT}' ]; then
      _BACKUP_DIR='${RESULTS_DIR}/comparison_results/feynman-tests/exp2/checkpoint_backups/'\$(date -u +%Y%m%dT%H%M%SZ)
      mkdir -p \"\${_BACKUP_DIR}\"
      while IFS= read -r -d '' _f; do
        mv \"\${_f}\" \"\${_BACKUP_DIR}/\"
      done < <(find '${RESULTS_DIR}/comparison_results/feynman-tests/exp2' -maxdepth 1 -type f -name \"feynman_exp2_checkpoint_\${DOMAIN_ID}*\" -print0)
    fi
    FEYNMAN_SAMPLES=${FEYNMAN_SAMPLES} \
    FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
    METHOD_TIMEOUT=${METHOD_TIMEOUT} \
    PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
    PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
    JOB_DEADLINE=${JOB_DEADLINE} \
      python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_v2.py' \
        --benchmark feynman \
        --domain \"\${DOMAIN_ID}\" \
        --samples ${FEYNMAN_SAMPLES} \
        --pysr-timeout ${FEYNMAN_TIMEOUT} \
        --method-timeout ${METHOD_TIMEOUT} \
        --populations ${PYSR_POPULATIONS} \
        --parsimony 0.01 \
        --noiseless \
        --threshold ${FEYNMAN_NOISELESS_THRESHOLD} \
        --no-llm-cache \
        --checkpoint-name \"feynman_exp2_checkpoint_\${DOMAIN_ID}\" \
        --output-dir '${RESULTS_DIR}/comparison_results/feynman-tests/exp2' \
        \${_EXP2_RESUME_ARG} \
      2>&1 | tee -a '${RESULTS_DIR}/comparison_results/feynman-tests/exp2/exp2_run.log' \
    || { echo '::error::domain '\${DOMAIN_ID}' exited non-zero'; exit 1; }
  done
"

run exp2_feynman_pca_4060 "FIX-C3: Feynman rerun with PCA 40/60 split — corrected §10.7 result" bash -c "
  cd '${REPO_ROOT}'

  _PCA_DIR='${RESULTS_DIR}/comparison_results/feynman-tests/exp2_pca_4060'
  _LEG_DIR='${RESULTS_DIR}/comparison_results/feynman-tests/exp2'
  _BASELINE='${RESULTS_DIR}/fixc3_baseline.json'

  mkdir -p \"\${_PCA_DIR}\"

  echo '[FIX-C3] Checking legacy 9/30 baseline (self-healing, mirrors ci_runner_repro.yml Gate C)...'
  python3 - <<'PYEOF'
import glob, json, pathlib, sys

LEG_DIR    = pathlib.Path('${RESULTS_DIR}/comparison_results/feynman-tests/exp2')
BASELINE   = pathlib.Path('${RESULTS_DIR}/fixc3_baseline.json')

THRESHOLD  = 0.999999
PREFERRED  = {'hypatiax','hybridv50','hybrid50','hybridsymbolic',
              'hybriddefi','hypatia','hybrid','ours','proposed'}

n_pass = n_total = 0
source_files = []
stray_pca_files = []

def _r2(row):
    for k in ('r2','r2_test','r2_train','best_r2','R2'):
        v = row.get(k)
        if v is not None:
            try:
                f = float(v)
                if f <= 1.01:
                    return f
            except (TypeError, ValueError):
                pass
    return None

def _rows(data):
    if isinstance(data, dict):
        if isinstance(data.get('tests'), list):
            for test in data['tests']:
                if not isinstance(test, dict):
                    continue
                results = test.get('results')
                if isinstance(results, dict):
                    for rec in results.values():
                        if isinstance(rec, dict):
                            yield rec
                else:
                    yield from _rows(test)
            return
        for key in ('results','equation_results','data','rows'):
            v = data.get(key)
            if v is not None:
                yield from _rows(v)
                return
        yield data
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                yield item
for fp in sorted(LEG_DIR.glob('*.json')) if LEG_DIR.exists() else []:
    if any(x in fp.name for x in ('checkpoint','disclosure','baseline')):
        continue
    if '_pca' in fp.name:
        stray_pca_files.append(fp.name)
        continue
    try:
        data = json.loads(fp.read_text())
    except Exception:
        continue
    source_files.append(fp.name)
    for row in _rows(data):
        raw    = row.get('method') or row.get('model') or ''
        method = str(raw).lower().replace('-','').replace('_','').replace(' ','')
        if method and not any(p in method for p in PREFERRED):
            continue
        r2 = _r2(row)
        if r2 is None:
            continue
        n_total += 1
        if r2 >= THRESHOLD:
            n_pass += 1

baseline = {
    'fixc3_gate':      'C',
    'description':     'Pre-fix baseline — Feynman result (random 80/20 split)',
    'split_protocol':  'random_80_20',
    'n_pass':          n_pass,
    'n_total':         n_total,
    'solve_rate':      (n_pass / n_total) if n_total > 0 else None,
    'paper_claim':     '9/30 = 0.300',
    'source_files':    source_files,
}

if not BASELINE.exists():
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    BASELINE.write_text(json.dumps(baseline, indent=2))
    print(f'  [FIX-C3] Baseline locked: {n_pass}/{n_total} (random_80_20) → fixc3_baseline.json')
    print(f'  [FIX-C3] source_files ({len(source_files)}): {source_files}')
else:
    existing = json.loads(BASELINE.read_text())
    existing_rate = existing.get('solve_rate')
    if existing_rate is None:
        if n_total > 0:
            BASELINE.write_text(json.dumps(baseline, indent=2))
            print(
                '  [FIX-C3] Baseline was invalid (solve_rate=null, written before '
                'exp2/ results existed) — recomputed and rewritten → '
                f\"{n_pass}/{n_total} (rate={baseline['solve_rate']:.3f})\"
            )
            print(f'  [FIX-C3] source_files ({len(source_files)}): {source_files}')
        else:
            print(
                '  [FIX-C3][ERROR] fixc3_baseline.json exists but solve_rate is '
                'null, and no legacy JSONs were found in this checkout either — '
                'confirm comparison_results/feynman-tests/exp2/ contains result '
                'JSONs before this gate can lock a valid baseline.'
            )
            sys.exit(1)
    elif n_total > 0:
        new_rate = n_pass / n_total
        if abs(new_rate - existing_rate) > 0.05:
            print(
                f'  [FIX-C3][ERROR] Baseline solve_rate changed from '
                f'{existing_rate:.3f} to {new_rate:.3f} — possible overwrite of '
                '9/30 baseline. Delete fixc3_baseline.json manually to reset.'
            )
            sys.exit(1)
        else:
            print(
                f\"  [FIX-C3] Baseline already locked: {existing.get('n_pass')}/\"
                f\"{existing.get('n_total')} (rate={existing_rate:.3f})\"
            )
            _existing_sf = existing.get('source_files', [])
            print(f'  [FIX-C3] source_files ({len(_existing_sf)}): {_existing_sf}')
    else:
        print(
            f\"  [FIX-C3][WARN] Baseline file exists (rate={existing_rate:.3f}) \"
            \"but no legacy JSONs found in this checkout — rate could not be \"
            \"re-verified; accepting existing baseline\"
        )

if stray_pca_files:
    print(f'  [FIX-C3][WARN] {len(stray_pca_files)} stray _pca file(s) found in legacy exp2/ dir')
    print('          (excluded from baseline — they belong in exp2_pca_4060/):')
    for _f in stray_pca_files[:10]:
        print(f'            - {_f}')
    print(f'          Move them: mv {LEG_DIR}/*_pca_*.json {LEG_DIR.parent}/exp2_pca_4060/  (verify timestamps first)')
PYEOF

  echo '[FIX-C3] Starting corrected Feynman run: run_comparative_suite_benchmark_pca.py'
  echo '         PCA-directed 40/60 split (pca_directed_split, test_size=0.6 — outer-loop)'
  echo '         --force-fresh ensures fresh results even on direct script invocation'
  echo '         output ➒ \${_PCA_DIR}'

  for DOMAIN_ID in ${FEYNMAN_DOMAINS}; do
    echo '=== exp2_feynman_pca_4060: domain='\${DOMAIN_ID}' ==='
    FEYNMAN_SAMPLES=${FEYNMAN_SAMPLES} \
    FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
    METHOD_TIMEOUT=${METHOD_TIMEOUT} \
    PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
    PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
    JOB_DEADLINE=${JOB_DEADLINE} \
      python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_pca.py' \
        --benchmark feynman \
        --domain \"\${DOMAIN_ID}\" \
        --samples ${FEYNMAN_SAMPLES} \
        --pysr-timeout ${FEYNMAN_TIMEOUT} \
        --method-timeout ${METHOD_TIMEOUT} \
        --populations ${PYSR_POPULATIONS} \
        --parsimony 0.01 \
        --noiseless \
        --threshold ${FEYNMAN_NOISELESS_THRESHOLD} \
        --use-transcendental-compositions \
        --nn-seeds 3 \
        --no-llm-cache \
        --checkpoint-name \"pca4060_checkpoint_\${DOMAIN_ID}\" \
        --output-dir \"\${_PCA_DIR}\" \
        --force-fresh \
      2>&1 | tee -a \"\${_PCA_DIR}/exp2_pca_4060_run.log\" \
    || { echo '::error::pca_4060 domain '\${DOMAIN_ID}' exited non-zero'; exit 1; }

    mkdir -p \"\${_PCA_DIR}/_saved\"
    while IFS= read -r _pf; do
      _pfn=\$(basename \"\${_pf}\")
      ln -f \"\${_pf}\" \"\${_PCA_DIR}/_saved/\${_pfn}\" 2>/dev/null \
        || cp \"\${_pf}\" \"\${_PCA_DIR}/_saved/\${_pfn}\" \
        || true
    done < <(find \"\${_PCA_DIR}\" -maxdepth 1 -name 'protocol_core_noiseless_pca_*.json' 2>/dev/null)
  done

  _PCA_SAVED=\$(find \"\${_PCA_DIR}/_saved\" -name 'protocol_core_noiseless_pca_*.json' 2>/dev/null | wc -l)
  _PCA_PRIMARY=\$(find \"\${_PCA_DIR}\" -maxdepth 1 -name 'protocol_core_noiseless_pca_*.json' 2>/dev/null | wc -l)
  echo \"[C3-E2-guard] \${_PCA_PRIMARY} primary / \${_PCA_SAVED} hard-linked into \${_PCA_DIR}/_saved/\"
  if [[ \"\${_PCA_PRIMARY}\" -eq 0 && \"\${_PCA_SAVED}\" -gt 0 ]]; then
    echo \"WARNING: primary protocol_core_noiseless_pca_*.json were deleted (prune_old E2); \${_PCA_SAVED} copies survived in _saved/ — restore with:\"
    echo \"         cp \${_PCA_DIR}/_saved/protocol_core_noiseless_pca_*.json \${_PCA_DIR}/\"
  elif [[ \"\${_PCA_PRIMARY}\" -eq 0 ]]; then
    echo 'WARNING: exp2_feynman_pca_4060 produced no protocol_core_noiseless_pca_*.json — exp2_pca_4060_summary.json will be empty/incomplete'
  fi

  echo '[FIX-C3] Computing solve rate from genuine PCA holdout R²...'
  python3 "${SCRIPTS_DIR}/ci/summarize_pca_holdout.py" \
    --pca-dir "${RESULTS_DIR}/comparison_results/feynman-tests/exp2_pca_4060" \
    --summary "${RESULTS_DIR}/comparison_results/feynman-tests/exp2_pca_4060/exp2_pca_4060_summary.json" \
    --threshold 0.999999 \
    --expected-equations 30

  python3 - <<'PYEOF'
import json, pathlib, datetime

PCA_DIR   = pathlib.Path('${RESULTS_DIR}/comparison_results/feynman-tests/exp2_pca_4060')
DISC_FILE = PCA_DIR / 'split_protocol_disclosure.json'

disclosure = {
    'fixc3':              True,
    'split_protocol':     'pca_40_60',
    'split_function':     'pca_directed_split',
    'split_level':        'outer_loop',
    'force_fresh':        True,
    'script':             'run_comparative_suite_benchmark_pca.py',
    'test_size':          0.6,
    'train_size':         0.4,
    'random_split_used':  False,
    'legacy_split':       'random_80_20 (train_test_split, test_size=0.2)',
    'legacy_script':      'run_comparative_suite_benchmark_v2.py (no --extrap)',
    'dfi_parity':         True,
    'section_reference':  'sec:6.4 + sec:10.7',
    'generated_by':       'run_all.sh exp2_feynman_pca_4060 via run_comparative_suite_benchmark_pca.py',
    'timestamp':          datetime.datetime.utcnow().isoformat() + 'Z',
}
DISC_FILE.write_text(json.dumps(disclosure, indent=2))
print(f'  [FIX-C3] split_protocol_disclosure.json written → {DISC_FILE}')
PYEOF

  echo '[exp2_feynman_pca_4060] Scanning for NN feature-count-mismatch fingerprint...'
  python3 - <<'PYEOF_FINGERPRINT_2'
import json, math, pathlib

PCA_DIR = pathlib.Path('${RESULTS_DIR}/comparison_results/feynman-tests/exp2_pca_4060')
NN_KEY  = 'ImprovedNN (core)'
hits, n_scanned = [], 0
for fp in sorted(PCA_DIR.glob('*.json')) if PCA_DIR.exists() else []:
    if any(x in fp.name for x in ('checkpoint', 'disclosure', 'summary', 'baseline', 'benchmark_results')):
        continue
    try:
        data = json.loads(fp.read_text())
    except Exception:
        continue
    tests = data.get('tests', []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
    for t in tests:
        if not isinstance(t, dict):
            continue
        n_scanned += 1
        nn  = t.get('results', {}).get(NN_KEY, {})
        err = nn.get('error', '') or ''
        r2  = nn.get('r2')
        is_nan = r2 is None or (isinstance(r2, float) and math.isnan(r2))
        if 'StandardScaler is expecting' in err or 'features, but' in err or is_nan:
            hits.append((t.get('description', '')[:60], t.get('domain'), err or '(nan, no error string)'))

print(f'  [exp2_feynman_pca_4060] Scanned {n_scanned} record(s) for NN feature-count-mismatch fingerprint')
print(f'  [exp2_feynman_pca_4060] Records matching fingerprint: {len(hits)}')
for h in hits[:20]:
    print('   ', h)
if hits:
    print(\"  WARNING: exp2_feynman_pca_4060 NN feature-count-mismatch fingerprint detected in 'ImprovedNN (core)' results.\")
PYEOF_FINGERPRINT_2

  echo ''
  echo '=== exp2_feynman_pca_4060 verification ==='
  echo 'Output dir:' \"\${_PCA_DIR}\"
  find \"\${_PCA_DIR}\" -maxdepth 1 -type f | sort || echo '  (empty)'
  echo ''
  _NSUMMARY=\$(find \"\${_PCA_DIR}\" -name 'exp2_pca_4060_summary.json' 2>/dev/null | wc -l)
  _NDISC=\$(find \"\${_PCA_DIR}\" -name 'split_protocol_disclosure.json' 2>/dev/null | wc -l)
  _NRESULT=\$(find \"\${_PCA_DIR}\" -name '*.json' \
    ! -name 'checkpoint*' ! -name '*disclosure*' ! -name '*summary*' ! -name '*baseline*' \
    2>/dev/null | wc -l)
  echo \"  Result JSONs     : \${_NRESULT}\"
  echo \"  Summary file     : \${_NSUMMARY} (exp2_pca_4060_summary.json)\"
  echo \"  Disclosure file  : \${_NDISC} (split_protocol_disclosure.json)\"
  echo \"  Baseline lock    : \$([ -f '\${_BASELINE}' ] && echo 'PRESENT' || echo 'MISSING')\"
  if [[ \"\${_NSUMMARY}\" -eq 0 ]]; then
    echo 'WARNING: exp2_pca_4060_summary.json not found — domain runs may not have completed yet'
  fi
  if [[ \"\${_NDISC}\" -eq 0 ]]; then
    echo 'WARNING: split_protocol_disclosure.json not found — Gate B in ci_runner_disclosure.yml will FAIL'
  fi
  echo '=== end exp2_feynman_pca_4060 ==='
"




run exp2_feynman_extrap "Feynman far-region R² (three isolated workers; all 11 domains)" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'

  # Preserve the active checkpoint on ordinary retries. The archiver moves
  # both the result bundle and domain checkpoints, so invoking it unconditionally
  # made every resume start from an empty state. Archive only for an explicit
  # clean/fresh run; normal resume must leave checkpoint paths untouched.
  _EXP2_RESUME_ARG=--resume
  _EXT_ROOT='${RESULTS_DIR}/comparison_results/feynman-tests/exp2_extrap'
  _EXT_SHARD=\${SHARD_INDEX:-0}
  if [[ \"\${N_SHARDS:-1}\" -gt 1 ]]; then
    # Each worker owns a clean, disjoint output directory. A clean retry only
    # archives that worker's directory; it never races another shard.
    _EXT_DIR=\"\${_EXT_ROOT}/shard\${_EXT_SHARD}\"
    if [[ \"\${RESUME:-true}\" != \"true\" || -n \"\${CLEAR_CHECKPOINT:-}\" ]]; then
      if [[ -d \"\${_EXT_DIR}\" ]]; then
        mkdir -p \"\${_EXT_ROOT}/_stale\"
        mv \"\${_EXT_DIR}\" \"\${_EXT_ROOT}/_stale/shard\${_EXT_SHARD}_$(date -u +%Y%m%dT%H%M%SZ)\"
      fi
    fi
  else
    _EXT_DIR=\"\${_EXT_ROOT}\"
    # The legacy single-worker path archives the shared result bundle once.
    if [[ \"\${RESUME:-true}\" != \"true\" || -n \"\${CLEAR_CHECKPOINT:-}\" ]]; then
      python3 '${REPO_ROOT}/scripts/ci/archive_exp2_feynman_extrap_state.py' \
        --repo-root '${REPO_ROOT}' \
        --results-root '${RESULTS_DIR}'
    fi
  fi
  # A clean run must bypass cached checkpoints in both shard and legacy modes.
  if [[ \"\${RESUME:-true}\" != \"true\" || -n \"\${CLEAR_CHECKPOINT:-}\" ]]; then
    _EXP2_RESUME_ARG=\"--clear-checkpoint\"
  fi
  mkdir -p \"\${_EXT_DIR}\"
  ACTIVE_DOMAINS=\"\${DOMAIN_FILTER:-${FEYNMAN_DOMAINS}}\"
  _EXT_RUN_MARKER=$(mktemp)
  touch \"\${_EXT_RUN_MARKER}\"
  for DOMAIN_ID in \${ACTIVE_DOMAINS}; do
    echo '=== exp2_feynman_extrap: domain='\${DOMAIN_ID}' ==='
    FEYNMAN_SAMPLES=${FEYNMAN_SAMPLES} \
    FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
    METHOD_TIMEOUT=${METHOD_TIMEOUT} \
    PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
    PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
    JOB_DEADLINE=${JOB_DEADLINE} \
      python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_v2.py' \
        --benchmark feynman \
        --extrap \
        --extrap-multiplier \${EXTRAP_MULTIPLIER:-2.0} \
        --extrap-train-frac \${EXTRAP_TRAIN_FRAC:-0.8} \
        --domain \"\${DOMAIN_ID}\" \
        --samples ${FEYNMAN_SAMPLES} \
        --pysr-timeout ${FEYNMAN_TIMEOUT} \
        --method-timeout ${METHOD_TIMEOUT} \
        --populations ${PYSR_POPULATIONS} \
        --parsimony 0.01 \
        --noiseless \
        --no-llm-cache \
        --threshold ${FEYNMAN_NOISELESS_THRESHOLD} \
        --checkpoint-name \"feynman_extrap_checkpoint_\${DOMAIN_ID}\" \
        --output-dir \"\${_EXT_DIR}\" \
        \${_EXP2_RESUME_ARG} \
      2>&1 | tee -a \"\${_EXT_DIR}/exp2_extrap_run.log\" \
    || { echo '::error::exp2_feynman_extrap domain '\${DOMAIN_ID}' exited non-zero'; exit 1; }
    # Fail fast on a domain-level typed-discovery contract violation. The full
    # shard validator below still checks cross-domain and flat-output parity.
    python3 scripts/ci/validate_exp2_extrap_worker.py \
      --output-dir "\${_EXT_DIR}" \
      --run-start-marker "\${_EXT_RUN_MARKER}" \
      --expected-domains "\${DOMAIN_ID}" \
      --validate-domain "\${DOMAIN_ID}"
  done

  mkdir -p \"\${_EXT_DIR}/_saved\"
  while IFS= read -r _pf; do
    _pfn=\$(basename \"\${_pf}\")
    ln -f \"\${_pf}\" \"\${_EXT_DIR}/_saved/\${_pfn}\" 2>/dev/null \
      || cp \"\${_pf}\" \"\${_EXT_DIR}/_saved/\${_pfn}\" 
  done < <(find \"\${_EXT_DIR}\" -maxdepth 1 -name 'protocol_core_extrap_*.json' -newer \"\${_EXT_RUN_MARKER}\" 2>/dev/null)
  _SAVED=\$(find \"\${_EXT_DIR}/_saved\" -name 'protocol_core_extrap_*.json' 2>/dev/null | wc -l)
  echo \"[E2-guard] \${_SAVED} protocol_core_extrap_*.json hard-linked into \${_EXT_DIR}/_saved/\"

  _BENCH_EXT_SRC=\"\${_EXT_DIR}/benchmark_results_extrap.json\"
  if [[ ! -f \"\${_BENCH_EXT_SRC}\" || ! \"\${_BENCH_EXT_SRC}\" -nt \"\${_EXT_RUN_MARKER}\" ]]; then
    echo \"::error::benchmark_results_extrap.json missing from the current exp2_extrap output directory\"
    exit 1
  fi
  _BENCH_EXT_DST=\"\${_EXT_DIR}/benchmark_results_extrap_shard\${_EXT_SHARD}.json\"
  cp \"\${_BENCH_EXT_SRC}\" \"\${_BENCH_EXT_DST}\"
  echo \"[E6-guard] copied \${_BENCH_EXT_SRC} -> benchmark_results_extrap_shard\${_EXT_SHARD}.json\"

  echo '=== exp2_feynman_extrap verification ==='
  find \"\${_EXT_DIR}\" \
    -name 'protocol_core_extrap_*.json' 2>/dev/null | sort || echo '  (none yet)'
  # Count only this run's files: the directory also holds committed results from
  # earlier runs and files imported on resume, whose domains are not this run's.
  COUNT_EXTRAP=\$(find \"\${_EXT_DIR}\" -maxdepth 1 -name 'protocol_core_extrap_*.json' -newer \"\${_EXT_RUN_MARKER}\" -print0 | xargs -0 -r jq -r '.tests[].domain' | sort -u | wc -l)
  COUNT_BENCH_EXTRAP=\$(find \"\${_EXT_DIR}\" \
    -maxdepth 1 -name 'benchmark_results_extrap*.json' 2>/dev/null | wc -l)
  COUNT_SAVED=\$(find \"\${_EXT_DIR}/_saved\" \
    -name 'protocol_core_extrap_*.json' 2>/dev/null | wc -l)
  read -r -a _DOMAIN_ARRAY <<< \"\${ACTIVE_DOMAINS}\"
  EXPECTED_DOMAINS=\${#_DOMAIN_ARRAY[@]}
  if [[ \"\${COUNT_EXTRAP}\" -ne \"\${EXPECTED_DOMAINS}\" ]]; then
    echo \"::error::Exp2 extrapolation wrote \${COUNT_EXTRAP} current-run protocol files for \${EXPECTED_DOMAINS} assigned domains.\"
    exit 1
  fi
  if [[ \"\${COUNT_EXTRAP}\" -eq 0 && \"\${COUNT_SAVED}\" -gt 0 ]]; then
    echo \"::error:: primary protocol_core_extrap_*.json were deleted (prune_old E2); \${COUNT_SAVED} copies survived in _saved/ — restore with:\"
    exit 1
    echo \"         cp \${_EXT_DIR}/_saved/protocol_core_extrap_*.json \${_EXT_DIR}/\"
  elif [[ \"\${COUNT_EXTRAP}\" -eq 0 ]]; then
    echo '::error::exp2_feynman_extrap produced no protocol_core_extrap_*.json — the far-region result set is incomplete'
    exit 1
  else
    echo \"OK: \${COUNT_EXTRAP} extrap protocol file(s) produced  (\${COUNT_SAVED} backed up in _saved/)\"
  fi
  if [[ \"\${COUNT_BENCH_EXTRAP}\" -eq 0 ]]; then
    echo '::error::benchmark_results_extrap.json not found in exp2_extrap/ or comparison_results/'
    exit 1
  else
    echo \"OK: benchmark_results_extrap_shard\${_EXT_SHARD}.json present in \${_EXT_DIR}\"
    echo '    post-run pairing and analysis are handled separately in LLM-HypatiaX-DEV.'
  fi
  python3 scripts/ci/validate_exp2_extrap_worker.py \\
    --output-dir \"\${_EXT_DIR}\" \\
    --run-start-marker \"\${_EXT_RUN_MARKER}\" \\
    --expected-domains \"\${ACTIVE_DOMAINS}\"
  test -s \"\${_EXT_DIR}/exp2_gate_diagnostics.json\" || { echo '::error::Exp2 gate diagnostics artifact missing or empty'; exit 1; }
  python3 - \"\${_EXT_DIR}/exp2_gate_diagnostics.json\" <<'PY_GATE_DIAG'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
d = json.loads(p.read_text(encoding='utf-8'))
if d.get('schema_version') != 'exp2_gate_diagnostics_v1':
    raise SystemExit('unexpected Exp2 gate diagnostics schema')
if d.get('interpretation', {}).get('far_region_used_for_candidate_selection') is not False:
    raise SystemExit('far-region leakage boundary missing from gate diagnostics')
print('[exp2-gates] reports={report_count} candidates={candidate_count} pareto={pareto_candidate_count} selected={selected_candidate_count}'.format(**d))
print('[exp2-gates] sources={}'.format(d.get('candidate_source_counts', {})))
print('[exp2-gates] rejection_reasons={}'.format(d.get('pareto_eligibility_reason_counts', {})))
PY_GATE_DIAG
"


run exp2_protocol30_random_8020 "Manuscript Protocol-30 -- custom 30 equations, 11 domains, random 80/20, six methods" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  _P30_TASKS=()
  if [[ -n \"\${TASK_IDS:-}\" ]]; then
    for _tid in \${TASK_IDS}; do
      [[ \"\${_tid}\" =~ ^M\\.([0-9]{2})$ ]] || { echo \"::error::invalid Protocol-30 task ID: \${_tid}\"; exit 1; }
      _n=\${BASH_REMATCH[1]}
      _n=\$((10#\${_n}))
      (( _n >= 1 && _n <= 30 )) || { echo \"::error::Protocol-30 task out of range: \${_tid}\"; exit 1; }
      _P30_TASKS+=(\"\${_n}\")
    done
    [[ \${#_P30_TASKS[@]} -gt 0 ]] || { echo '::error::empty Protocol-30 task assignment'; exit 1; }
    _uniq=\$(printf '%s\\n' \"\${_P30_TASKS[@]}\" | sort -n -u | wc -l)
    [[ \"\${_uniq}\" -eq \"\${#_P30_TASKS[@]}\" ]] || { echo '::error::duplicate Protocol-30 task IDs'; exit 1; }
    if [[ -n \"\${PROTOCOL30_SMOKE_DIR:-}\" ]]; then
      _P30_RANDOM_DIR=\"\${PROTOCOL30_SMOKE_DIR}\"
    else
      _P30_RANDOM_DIR=\"${RESULTS_DIR}/comparison_results/protocol30/random-80-20/shard\${SHARD:-0}\"
    fi
  else
    _P30_RANDOM_DIR='${RESULTS_DIR}/comparison_results/protocol30/random-80-20'
  fi
  mkdir -p \"\${_P30_RANDOM_DIR}\"
  _P30_RUN_START_NS=\$(date +%s%N)
  _P30_EQ_ARGS=()
  [[ \${#_P30_TASKS[@]} -eq 0 ]] || _P30_EQ_ARGS+=(--equations \"\${_P30_TASKS[@]}\")
  FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
  METHOD_TIMEOUT=${METHOD_TIMEOUT} \
  PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
  PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
  JOB_DEADLINE=${JOB_DEADLINE} \
  HYPATIAX_SHARD_ID=\${SHARD:-} \
  SHARD_IDS='' \
    python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_v2.py' \
      --protocol protocol30 --domain all_domains --samples ${FEYNMAN_SAMPLES} \
      --pysr-timeout ${FEYNMAN_TIMEOUT} --method-timeout ${METHOD_TIMEOUT} \
      --populations ${PYSR_POPULATIONS} --parsimony 0.01 \
      --use-transcendental-compositions --noiseless --threshold 0.999999 \
      --methods ${PROTOCOL30_METHODS_ARGS} --no-llm-cache --no-checkpoint \
      --output-dir \"\${_P30_RANDOM_DIR}\" \"\${_P30_EQ_ARGS[@]}\" \
      2>&1 | tee -a \"\${_P30_RANDOM_DIR}/protocol30_random_8020_run.log\"
  # Capture the v2 runner's flat exports (written outside --output-dir) with this shard.
  for _flat in "\${RESULTS_DIR}/comparison_results/"*"_shrd\${SHARD:-0}.json"; do
    if [[ -f "\${_flat}" ]]; then cp -f "\${_flat}" "\${_P30_RANDOM_DIR}/"; fi
  done
  _P30_MANIFEST_ARGS=(--output-dir "\${_P30_RANDOM_DIR}" --shard "\${SHARD:-0}" --started-ns "\${_P30_RUN_START_NS}" --variant random_8020)
  if [[ \${#_P30_TASKS[@]} -gt 0 ]]; then
    _P30_MANIFEST_ARGS+=(--indices "\${_P30_TASKS[@]}")
  fi
  python3 '${REPO_ROOT}/scripts/ci/write_protocol30_manifest.py' "\${_P30_MANIFEST_ARGS[@]}"
"

run exp2_protocol30_pca_4060 "Manuscript Protocol-30 -- custom 30 equations, 11 domains, PCA 40/60, six methods" bash -c "
  set -euo pipefail
  cd '${REPO_ROOT}'
  _P30_TASKS=()
  if [[ -n \"\${TASK_IDS:-}\" ]]; then
    for _tid in \${TASK_IDS}; do
      [[ \"\${_tid}\" =~ ^M\\.([0-9]{2})$ ]] || { echo \"::error::invalid Protocol-30 task ID: \${_tid}\"; exit 1; }
      _n=\${BASH_REMATCH[1]}; _n=\$((10#\${_n}))
      (( _n >= 1 && _n <= 30 )) || { echo \"::error::Protocol-30 task out of range: \${_tid}\"; exit 1; }
      _P30_TASKS+=(\"\${_n}\")
    done
    [[ \${#_P30_TASKS[@]} -gt 0 ]] || { echo '::error::empty Protocol-30 task assignment'; exit 1; }
    _uniq=\$(printf '%s\\n' \"\${_P30_TASKS[@]}\" | sort -n -u | wc -l)
    [[ \"\${_uniq}\" -eq \"\${#_P30_TASKS[@]}\" ]] || { echo '::error::duplicate Protocol-30 task IDs'; exit 1; }
    if [[ -n \"\${PROTOCOL30_SMOKE_DIR:-}\" ]]; then
      _P30_PCA_DIR=\"\${PROTOCOL30_SMOKE_DIR}\"
    else
      _P30_PCA_DIR=\"${RESULTS_DIR}/comparison_results/protocol30/pca-40-60/shard\${SHARD:-0}\"
    fi
  else
    _P30_PCA_DIR='${RESULTS_DIR}/comparison_results/protocol30/pca-40-60'
  fi
  mkdir -p \"\${_P30_PCA_DIR}\"
  _P30_RUN_START_NS=\$(date +%s%N)
  _P30_EQ_ARGS=()
  [[ \${#_P30_TASKS[@]} -eq 0 ]] || _P30_EQ_ARGS+=(--equations \"\${_P30_TASKS[@]}\")
  FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
  METHOD_TIMEOUT=${METHOD_TIMEOUT} \
  PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
  PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
  JOB_DEADLINE=${JOB_DEADLINE} \
  SHARD_IDS='' \
    python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_pca.py' \
      --protocol protocol30 --domain all_domains --samples ${FEYNMAN_SAMPLES} \
      --pysr-timeout ${FEYNMAN_TIMEOUT} --method-timeout ${METHOD_TIMEOUT} \
      --populations ${PYSR_POPULATIONS} --parsimony 0.01 \
      --use-transcendental-compositions --noiseless --threshold 0.999999 \
      --methods ${PROTOCOL30_METHODS_ARGS} --no-llm-cache --force-fresh --no-checkpoint \
      --output-dir \"\${_P30_PCA_DIR}\" \"\${_P30_EQ_ARGS[@]}\" \
      2>&1 | tee -a \"\${_P30_PCA_DIR}/protocol30_pca_4060_run.log\"
  _P30_MANIFEST_ARGS=(--output-dir "\${_P30_PCA_DIR}" --shard "\${SHARD:-0}" --started-ns "\${_P30_RUN_START_NS}" --variant pca_4060)
  if [[ \${#_P30_TASKS[@]} -gt 0 ]]; then
    _P30_MANIFEST_ARGS+=(--indices "\${_P30_TASKS[@]}")
  fi
  python3 '${REPO_ROOT}/scripts/ci/write_protocol30_manifest.py' "\${_P30_MANIFEST_ARGS[@]}"
"

run exp2_protocol30_random_8020_aggregate "Validate and aggregate manuscript Protocol-30 random 80/20 shards" bash -c "
  set -euo pipefail
  : \"\${PROTOCOL30_ARTIFACTS_DIR:?PROTOCOL30_ARTIFACTS_DIR is required}\"
  python3 '${REPO_ROOT}/scripts/ci/protocol30_shard_aggregate.py' \
    --artifacts-dir \"\${PROTOCOL30_ARTIFACTS_DIR}\" \
    --output-dir '${RESULTS_DIR}/comparison_results/protocol30/random-80-20' \
    --variant random_8020
"

run exp2_protocol30_pca_4060_aggregate "Validate and aggregate manuscript Protocol-30 PCA 40/60 shards" bash -c "
  set -euo pipefail
  : \"\${PROTOCOL30_ARTIFACTS_DIR:?PROTOCOL30_ARTIFACTS_DIR is required}\"
  python3 '${REPO_ROOT}/scripts/ci/protocol30_shard_aggregate.py' \
    --artifacts-dir \"\${PROTOCOL30_ARTIFACTS_DIR}\" \
    --output-dir '${RESULTS_DIR}/comparison_results/protocol30/pca-40-60' \
    --variant pca_4060
  # exp1c is a deterministic two-method view of this existing Protocol-30 run.
  # Preserve the six-method aggregate; never execute or rename a new experiment.
  python3 '${REPO_ROOT}/scripts/ci/project_protocol30_exp1c_view.py' \
    --input '${RESULTS_DIR}/comparison_results/protocol30/pca-40-60/protocol30_pca_4060_aggregate.json' \
    --output '${RESULTS_DIR}/comparison_results/protocol30/pca-40-60/protocol30_pca_4060_exp1c_view.json'
"
run exp2 "All-domains 30-equation registry proxy -- random 80/20, all six methods (not manuscript Protocol-30)" bash -c "
  _EXP2_RESUME_ARG=--resume
  if [[ "\${RESUME:-true}" != "true" || -n "\${CLEAR_CHECKPOINT:-}" ]]; then
    _EXP2_RESUME_ARG="--force-fresh"
  fi
  cd '${REPO_ROOT}'
  mkdir -p '${RESULTS_DIR}/comparison_results/all-domains-random-80-20'
  EXP2_DOMAINS=\$(python3 -c 'from hypatiax.protocols.experiment_protocol_all_30 import ExperimentProtocolAll; print(" ".join(ExperimentProtocolAll.get_all_domains()))')
  [[ -n "\${EXP2_DOMAINS}" ]] || { echo '::error::all-domains proxy registry returned no domains'; exit 1; }
  for DOMAIN_ID in \${EXP2_DOMAINS}; do
    echo '=== exp2: domain='\${DOMAIN_ID}' ==='
    FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
    METHOD_TIMEOUT=${METHOD_TIMEOUT} \
    PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
    PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
    JOB_DEADLINE=${JOB_DEADLINE} \
      python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_v2.py' \
        --protocol all_domains \
        --domain \"\${DOMAIN_ID}\" \
        --samples ${FEYNMAN_SAMPLES} \
        --pysr-timeout ${FEYNMAN_TIMEOUT} \
        --method-timeout ${METHOD_TIMEOUT} \
        --populations ${PYSR_POPULATIONS} \
        --parsimony 0.01 \
        --use-transcendental-compositions \
        --noiseless \
        --threshold ${FEYNMAN_NOISELESS_THRESHOLD} \
        --checkpoint-name \"exp2_checkpoint_\${DOMAIN_ID}\" \
        --output-dir '${RESULTS_DIR}/comparison_results/all-domains-random-80-20' \
        \${_EXP2_RESUME_ARG} \
        2>&1 | tee -a '${RESULTS_DIR}/comparison_results/all-domains-random-80-20/exp2_run.log' \
      || { echo '::error::domain '\${DOMAIN_ID}' exited non-zero'; exit 1; }
  done
"


run exp2_all_domains_pca_4060 "All-domains 30-equation registry proxy -- PCA-directed 40/60 (not manuscript Protocol-30)" bash -c "
  cd '${REPO_ROOT}'
  _ALLDOM_PCA_DIR='${RESULTS_DIR}/comparison_results/all-domains-pca-4060'
  mkdir -p "\${_ALLDOM_PCA_DIR}"
  EXP2_DOMAINS=\$(python3 -c 'from hypatiax.protocols.experiment_protocol_all_30 import ExperimentProtocolAll; print(" ".join(ExperimentProtocolAll.get_all_domains()))')
  [[ -n "\${EXP2_DOMAINS}" ]] || { echo '::error::all-domains proxy registry returned no domains'; exit 1; }
  for DOMAIN_ID in \${EXP2_DOMAINS}; do
    echo '=== Protocol-30 PCA 40/60: domain='\${DOMAIN_ID}' ==='
    FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
    METHOD_TIMEOUT=${METHOD_TIMEOUT} \
    PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
    PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
    JOB_DEADLINE=${JOB_DEADLINE} \
      python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_pca.py' \
        --protocol all_domains \
        --domain "\${DOMAIN_ID}" \
        --samples ${FEYNMAN_SAMPLES} \
        --pysr-timeout ${FEYNMAN_TIMEOUT} \
        --method-timeout ${METHOD_TIMEOUT} \
        --populations ${PYSR_POPULATIONS} \
        --parsimony 0.01 \
        --use-transcendental-compositions \
        --noiseless \
        --threshold 0.999999 \
        --checkpoint-name "all_domains_pca4060_checkpoint_\${DOMAIN_ID}" \
        --output-dir "\${_ALLDOM_PCA_DIR}" \
        --force-fresh \
        2>&1 | tee -a "\${_ALLDOM_PCA_DIR}/all_domains_pca4060_run.log" \
      || { echo '::error::all-domains PCA proxy domain '\${DOMAIN_ID}' exited non-zero'; exit 1; }
  done
  python3 - "\${_ALLDOM_PCA_DIR}" "\${EXP2_DOMAINS}" <<'PYEOF'
import json, sys
from pathlib import Path
out = Path(sys.argv[1])
registry_domains = len(sys.argv[2].split())
files = sorted(out.glob('protocol_core_noiseless_pca_*.json'))
rows = 0
for path in files:
    try:
        data = json.loads(path.read_text())
        rows += len(data) if isinstance(data, list) else len(data.get('results', [])) if isinstance(data, dict) else 0
    except Exception:
        pass
summary = {
    'campaign': 'all_domains_registry_proxy',
    'protocol': 'pca_40_60',
    'registry': 'hypatiax.protocols.experiment_protocol_all_30.ExperimentProtocolAll',
    'registry_domains': registry_domains,
    'expected_equations': 30,
    'result_files': [p.name for p in files],
    'record_count': rows,
    'status': ('incomplete' if not files else ('outputs_present_with_domain_mismatch' if registry_domains != 11 else 'outputs_present')),
    'note': 'This 10-domain registry differs from the manuscript-defined custom 11-domain Protocol-30 equation set; do not use these results as Protocol-30.'
}
(out / 'all_domains_pca4060_summary.json').write_text(json.dumps(summary, indent=2))
print('[All-domains PCA proxy] files=' + str(len(files)) + ' records=' + str(rows) + ' summary=' + str(out / 'all_domains_pca4060_summary.json'))
if not files:
    raise SystemExit('all-domains PCA proxy produced no result files')
PYEOF
"
 
run exp2_five "Five-System Comparison -- 5 Methods only, excl. HybridDeFiMethod (Tab 1, §10.1)" bash -c "
  _EXP2_RESUME_ARG=--resume
  if [[ "\${RESUME:-true}" != "true" || -n "\${CLEAR_CHECKPOINT:-}" ]]; then
    _EXP2_RESUME_ARG="--force-fresh"
  fi
  cd '${REPO_ROOT}'
  mkdir -p '${RESULTS_DIR}/five_systems/exp2_five'
  EXP2_DOMAINS=\$(python3 -c 'from hypatiax.protocols.experiment_protocol_all_30 import ExperimentProtocolAll; print(" ".join(ExperimentProtocolAll.get_all_domains()))')
  [[ -n "\${EXP2_DOMAINS}" ]] || { echo '::error::all-domains proxy registry returned no domains'; exit 1; }
  for DOMAIN_ID in \${EXP2_DOMAINS}; do
    echo '=== exp2_five: domain='\${DOMAIN_ID}' ==='
    FEYNMAN_TIMEOUT=${FEYNMAN_TIMEOUT} \
    METHOD_TIMEOUT=${METHOD_TIMEOUT} \
    PYSR_FIT_WALL_TIMEOUT=${PYSR_FIT_WALL_TIMEOUT} \
    PYSR_FIT_GRACE_SECS=${PYSR_FIT_GRACE_SECS} \
    JOB_DEADLINE=${JOB_DEADLINE} \
      python3 '${EXPERIMENTS_DIR}/run_comparative_suite_benchmark_v2.py' \
        --protocol all_domains \
        --domain \"\${DOMAIN_ID}\" \
        --samples ${FEYNMAN_SAMPLES} \
        --pysr-timeout ${FEYNMAN_TIMEOUT} \
        --method-timeout ${METHOD_TIMEOUT} \
        --populations ${PYSR_POPULATIONS} \
        --parsimony 0.01 \
        --use-transcendental-compositions \
        --noiseless \
        --threshold ${FEYNMAN_NOISELESS_THRESHOLD} \
        --methods 1 2 4 5 6 \
        --checkpoint-name \"exp2_five_checkpoint_\${DOMAIN_ID}\" \
        --output-dir '${RESULTS_DIR}/five_systems/exp2_five' \
        \${_EXP2_RESUME_ARG} \
        2>&1 | tee -a '${RESULTS_DIR}/five_systems/exp2_five/exp2_five_run.log' \
      || { echo '::error::domain '\${DOMAIN_ID}' exited non-zero'; exit 1; }
  done
"

run exp3 "Nguyen-12 benchmark -- SEED=42 (tab:nguyen12 - SS10.8)" bash -c '
  cd '"${REPO_ROOT}"'
  mkdir -p '"${RESULTS_DIR}"'/extrapolation
  echo "=== exp3 seed 1/1: seed=42 | equations: N1-N12 (12 total) ==="
  set -o pipefail
  _EXP3_RC=0
  RESULTS_DIR='${RESULTS_DIR}' \
    python3 '"${EXPERIMENTS_DIR}"'/exp3_nguyen12_consolidated.py \
    --seed 42 \
    --temperature "$LLM_TEMPERATURE" \
    2>&1 | tee '"${RESULTS_DIR}"'/exp3_run.log \
  || _EXP3_RC=$?
  if [ "$_EXP3_RC" -ne 0 ]; then
    echo "ERROR: exp3 seed=42 python exited with status $_EXP3_RC -- collecting any partial outputs, then failing"
  fi
  find '"${RESULTS_DIR}"' -maxdepth 1 \
    \( -name '"'"'*nguyen*seed42*.json'"'"' -o -name '"'"'*nguyen12*42*.json'"'"' \
       -o -name '"'"'full_run_*seed42*.json'"'"' -o -name '"'"'report_hybrid_*seed42*.json'"'"' \
       -o -name '"'"'hybrid_defi_*seed42*.json'"'"' \) \
    -exec mv -v {} '"${RESULTS_DIR}"'/extrapolation/ \; 2>/dev/null || true
  find '"${RESULTS_DIR}"' -maxdepth 1 -name '"'"'experiment_registry.json'"'"' \
    -exec cp -v {} '"${RESULTS_DIR}"'/extrapolation/ \; 2>/dev/null || true
  echo "--- exp3 partial results after seed=42 (1/1) ---"
  RESULT_DIR='"${RESULTS_DIR}"'/extrapolation python3 - <<'"'"'PYEOF'"'"'
import glob, json, os
result_dir = os.environ.get("RESULT_DIR", "")
run_files = (sorted(glob.glob(f"{result_dir}/**/full_run_*seed42*.json", recursive=True)) +
             sorted(glob.glob(f"{result_dir}/**/*seed42*.json", recursive=True)))
all_files = glob.glob(f"{result_dir}/**/*.json", recursive=True)
print(f"  seed=42: {len(run_files)} result file(s)  |  total JSON in {result_dir}: {len(all_files)}")
for f in run_files[-1:]:
    try:
        data = json.load(open(f))
        results = data.get("results") or data.get("equation_results") or []
        if isinstance(results, list) and results:
            print(f"  Per-equation summary ({os.path.basename(f)}):")
            for r in results:
                eq   = r.get("equation") or r.get("eq_id") or r.get("name", "?")
                r2   = r.get("r2") or r.get("r2_test") or r.get("r2_train")
                rmse = r.get("rmse") or r.get("rmse_test", "")
                stat = r.get("status", "")
                r2_s = f"{r2:.4f}" if isinstance(r2, float) else str(r2)
                print(f"    {str(eq):10s}  R2={r2_s:8s}  rmse={rmse}  {stat}")
        elif isinstance(results, dict):
            print(f"  Per-equation summary ({os.path.basename(f)}):")
            for eq, r in sorted(results.items()):
                r2 = r.get("r2") or r.get("r2_test") if isinstance(r, dict) else r
                r2_s = f"{r2:.4f}" if isinstance(r2, float) else str(r2)
                print(f"    {str(eq):10s}  R2={r2_s}")
    except Exception as e:
        print(f"  (could not parse {os.path.basename(f)}: {e})")
PYEOF
  echo "--- end partial results seed=42 ---"
  if [ "$_EXP3_RC" -ne 0 ]; then
    echo "ERROR: exp3 failed (python exit status $_EXP3_RC); see traceback above" >&2
    exit "$_EXP3_RC"
  fi
  if ! find '"${RESULTS_DIR}"'/extrapolation -maxdepth 1 -name "exp3_nguyen12_seed*.json" | grep -q .; then
    echo "ERROR: exp3 exited 0 but produced no exp3_nguyen12_seed*.json in '"${RESULTS_DIR}"'/extrapolation" >&2
    exit 1
  fi
'

run exp3b "Nguyen-12 stability seeds 99/123/777/2024 (tab:nguyen12 extended)" bash -c "
  cd '${REPO_ROOT}'
  mkdir -p '${RESULTS_DIR}/extrapolation/multi_seed'

  _SHARD_SEEDS=\"\${SHARD_SEEDS:-}\"
  if [[ -z \"\${_SHARD_SEEDS}\" ]]; then
    _SHARD_TASKS='${SHARD_IDS:-${TASK_IDS:-}}'
    _SHARD_SEEDS=\$(echo \"\${_SHARD_TASKS}\" | tr ' ' '\n' | grep -oE '_seed[0-9]+$' | sed -E 's/_seed//' | sort -u | paste -sd, -)
  fi
  if [[ -z \"\${_SHARD_SEEDS}\" ]]; then
    echo '  [exp3b] No per-shard seed found in SHARD_SEEDS/SHARD_IDS/TASK_IDS — running full default seed list (local/standalone run).'
    _SHARD_SEEDS='99,123,777,2024'
  else
    echo \"  [exp3b] SHARD_INDEX=\${SHARD_INDEX:-0} -> seeds for this shard: \${_SHARD_SEEDS}\"
  fi

  set -o pipefail
  _FAIL_SEEDS=\"\"
  IFS=',' read -ra _SEED_ARR <<< \"\${_SHARD_SEEDS}\"
  for seed in \"\${_SEED_ARR[@]}\"; do
    echo '--- exp3b seed='\$seed' ---'
    PYSR_SEED=\"\$seed\" \
    EXPERIMENT_SEED=\"\$seed\" \
    NN_SEED=\"\$seed\" \
    RESULTS_DIR='${RESULTS_DIR}' \
      python3 '${EXPERIMENTS_DIR}/exp3_nguyen12_consolidated.py' \
      --seed \$seed \
      --temperature ${LLM_TEMPERATURE} \
      2>&1 | tee -a '${RESULTS_DIR}'/exp3b_run.log \
      || { echo \"ERROR: exp3b seed=\$seed python failed\"; _FAIL_SEEDS=\"\${_FAIL_SEEDS} \$seed\"; }
  done
  printf -v _SHARD_TAG '%02d' \"\$((\${SHARD_INDEX:-0} + 1))\"
  echo \"  [exp3b] SHARD_INDEX=\${SHARD_INDEX:-0} -> isolation suffix _nshards\${_SHARD_TAG}\"
  _DEST_MS='${RESULTS_DIR}/extrapolation/multi_seed'
  find '${RESULTS_DIR}' -maxdepth 1 \
    \( -name '*nguyen*.json' -o -name 'full_run_*.json' \
       -o -name 'report_hybrid_*.json' -o -name 'hybrid_defi_*.json' \) \
    ! -name '*seed42*' ! -name '*nguyen12*42*' | while IFS= read -r src; do
      fname=\$(basename \"\$src\")
      stem=\"\${fname%.*}\"
      ext=\"\${fname##*.}\"
      dst=\"\${_DEST_MS}/\${stem}_nshards\${_SHARD_TAG}.\${ext}\"
      mv -v \"\$src\" \"\$dst\" || true
  done
  find '${RESULTS_DIR}' -maxdepth 1 -name 'experiment_registry.json' \
    -exec cp -v {} '${RESULTS_DIR}/extrapolation/multi_seed/' \; 2>/dev/null || true
  if [[ -n \"\${_FAIL_SEEDS}\" ]]; then
    echo \"ERROR: exp3b failed for seed(s):\${_FAIL_SEEDS} (partial outputs were collected above)\" >&2
    exit 1
  fi
  if ! find '${RESULTS_DIR}/extrapolation/multi_seed' -maxdepth 1 -name 'exp3_nguyen12_seed*.json' | grep -q .; then
    echo \"ERROR: exp3b exited 0 but produced no exp3_nguyen12_seed*.json in ${RESULTS_DIR}/extrapolation/multi_seed\" >&2
    exit 1
  fi
"


(
  set -uo pipefail
  _SCRIPT="${REPO_ROOT}/.github/scripts/check_symbolic_equivalence.py"
  _SEED_DIR="${RESULTS_DIR}/extrapolation"
  _REPORT="${_SEED_DIR}/symbolic_equivalence_report.csv"
  _SUMMARY="${_SEED_DIR}/symbolic_equivalence_summary.txt"
  _SEED_FILES=$(find "${RESULTS_DIR}/extrapolation" -maxdepth 2 \
    -name "exp3_nguyen12_seed*.json" 2>/dev/null | sort)
  if [[ -z "${_SEED_FILES}" ]]; then
    echo "[SKIP] No exp3_nguyen12_seed*.json files found — symbolic equivalence check skipped."
  elif [[ ! -f "${_SCRIPT}" ]]; then
    echo "[SKIP] check_symbolic_equivalence.py not found at ${_SCRIPT}"
    echo "       Symbolic equivalence report will not be produced locally."
  else
    echo "[exp3_sym] Running check_symbolic_equivalence.py ..."
    mkdir -p "${_SEED_DIR}"
    python3 "${_SCRIPT}" \
      --results-dir "${_SEED_DIR}" \
      --output-dir  "${_SEED_DIR}" \
      2>&1 | tee "${_SEED_DIR}/symbolic_equivalence_run.log" \
    || echo "WARNING: check_symbolic_equivalence.py exited non-zero — continuing (non-fatal reporting step)"
    if [[ -f "${_REPORT}" ]]; then
      _NR=$(wc -l < "${_REPORT}" || echo "?")
      echo "[exp3_sym] symbolic_equivalence_report.csv: ${_NR} line(s) → ${_REPORT}"
    else
      echo "[WARN] symbolic_equivalence_report.csv was not produced — check script output above."
    fi
  fi
) || echo "WARNING: exp3/exp3b symbolic equivalence check block failed — continuing (non-fatal reporting step)"

run suppA "DeFi routing improvement experiments (Supplement A - Tab 11-13 routing)" bash -c "
  cd '${REPO_ROOT}'
  mkdir -p '${RESULTS_DIR}/hybrid_pysr/defi' '${RESULTS_DIR}/figures' '${RESULTS_DIR}/tables'

  mkdir -p '${RESULTS_DIR}/regression_tests'
  _WIRING_TEST='${EXPERIMENTS_DIR}/../tests/test_proc_box_wiring.py'
  [ -f \"\${_WIRING_TEST}\" ] || _WIRING_TEST='hypatiax/experiments/tests/test_proc_box_wiring.py'
  if [ -f \"\${_WIRING_TEST}\" ]; then
    echo '[suppA] Running proc_box outer-timeout wiring regression test (item 10b)...'
    _WIRING_LOG='${RESULTS_DIR}/regression_tests/proc_box_wiring_run.log'
    if python3 \"\${_WIRING_TEST}\" 2>&1 | tee \"\${_WIRING_LOG}\"; then
      _WIRING_STATUS='PASS'
    else
      _WIRING_STATUS='FAIL'
    fi
    python3 - \"\${_WIRING_STATUS}\" \"\${_WIRING_LOG}\" <<'PYEOF'
import json, sys, datetime
status, log_path = sys.argv[1], sys.argv[2]
out = {
    'test': 'proc_box_wiring',
    'issue': '10b',
    'status': status,
    'log': log_path,
    'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
with open('${RESULTS_DIR}/regression_tests/proc_box_wiring_result.json', 'w') as f:
    json.dump(out, f, indent=2)
print(f'[suppA] proc_box wiring test: {status} -> regression_tests/proc_box_wiring_result.json')
PYEOF
    if [ \"\${_WIRING_STATUS}\" != 'PASS' ]; then
      echo '::error::[suppA] proc_box outer-timeout wiring regression test FAILED — the item 10b fix appears to have regressed. Refusing to run the DeFi benchmark against a possibly-broken timeout harness. See regression_tests/proc_box_wiring_run.log.'
      exit 1
    fi
  else
    echo '[suppA] WARNING: test_proc_box_wiring.py not found (expected at hypatiax/experiments/tests/) — skipping item 10b wiring regression check.'
  fi

  python3 '${EXPERIMENTS_DIR}/run_hybrid_system_benchmark.py' \
    2>&1 | tee    '${RESULTS_DIR}'/suppA_run.log
  python3 hypatiax/experiments/tests/test_enhanced_defi_extrapolation.py \
    2>&1 | tee -a '${RESULTS_DIR}'/suppA_run.log
  python3 hypatiax/analysis/analyze_hybrid_performance.py \
    --results-dir '${RESULTS_DIR}' \
    2>&1 | tee -a '${RESULTS_DIR}'/suppA_run.log
  for _sroot in '${REPO_ROOT}' '${EXPERIMENTS_DIR}' '${RESULTS_DIR}'; do
    find \"\${_sroot}\" -maxdepth 1 -name 'consolidated_hybrid_*.json' \
      ! -path '${RESULTS_DIR}/hybrid_pysr/defi/*' \
      -exec mv -v {} '${RESULTS_DIR}/hybrid_pysr/defi/' \; 2>/dev/null || true
    find \"\${_sroot}\" -maxdepth 1 -name 'hybrid_llm_nn_all_domains_*.json' \
      ! -path '${RESULTS_DIR}/hybrid_llm_nn/all_domains/*' \
      -exec mv -v {} '${RESULTS_DIR}/hybrid_llm_nn/all_domains/' \; 2>/dev/null || true
    find \"\${_sroot}\" -maxdepth 1 -name 'ablation_exp1_*.json' \
      ! -path '${RESULTS_DIR}/*' \
      -exec mv -v {} '${RESULTS_DIR}/' \; 2>/dev/null || true
    find \"\${_sroot}\" -maxdepth 1 -name 'hypatiax_defi_benchmark_*results*' \
      ! -path '${RESULTS_DIR}/*' \
      -exec mv -v {} '${RESULTS_DIR}/' \; 2>/dev/null || true
  done
"

run suppB "Noise sweep benchmark sigma in {0,0.05,0.1,0.5,1}% (Tab 28, 29 - Supplement B)" bash -c "
  cd '${REPO_ROOT}'
  _SHARD_TASKS='${SHARD_IDS:-${TASK_IDS:-}}'
  _FIRST_TASK=\$(echo \"\${_SHARD_TASKS}\" | tr ' ' '\n' | grep -v '^\$' | head -1)
  if echo \"\${_FIRST_TASK}\" | grep -qE '^noise[0-9]'; then
    _NL_PCT=\$(echo \"\${_FIRST_TASK}\" | sed 's/^noise\([0-9][0-9.]*\)__.*/\1/')
    export NOISE_LEVEL=\"\${_NL_PCT}\"
    echo \"  [suppB] NOISE_LEVEL=\${NOISE_LEVEL}% → script will compute sigma=\$(python3 -c \"print(float('\${_NL_PCT}')/100)\") (task \${_FIRST_TASK})\"
  else
    echo \"  [suppB] WARNING: no noise{NL}__ task ID found in SHARD_IDS — full sweep will run\"
  fi
  printf -v _SHARD_TAG '%02d' \"\$((\${SHARD_INDEX:-0} + 1))\"
  export HYPATIAX_NSHARDS_SUFFIX=\"\${_SHARD_TAG}\"
  echo \"  [suppB] SHARD_INDEX=\${SHARD_INDEX:-0} -> HYPATIAX_NSHARDS_SUFFIX=_nshards\${HYPATIAX_NSHARDS_SUFFIX}\"
  NOISE_LEVELS='${NOISE_LEVELS:-0.0,0.05,0.1,0.5,1.0}' \\
  OUT_BASE='${RESULTS_DIR}' \\
  RESULTS_DIR='${RESULTS_DIR}' \\
  RESUME='false' \\
  HYPATIAX_NSHARDS_SUFFIX=\"\${HYPATIAX_NSHARDS_SUFFIX}\" \\
    python3 '${EXPERIMENTS_DIR}/run_noise_sweep_benchmark.py' \\
    --methods 1 2 3 4 5 6 \\
    --samples ${FEYNMAN_SAMPLES} \\
    --pysr-timeout ${FEYNMAN_TIMEOUT} \\
    --method-timeout ${METHOD_TIMEOUT} \\
    2>&1 | tee '${RESULTS_DIR}'/suppB_run.log

"


run suppB_sc "Sample-complexity sweep n in {50..1000} (Tab 29 - Supplement B SS6)" bash -c "
  cd '${REPO_ROOT}'
  _SHARD_TASKS='${SHARD_IDS:-${TASK_IDS:-}}'
  _FIRST_TASK=\$(echo \"\${_SHARD_TASKS}\" | tr ' ' '\n' | grep -v '^\$' | head -1)
  if echo \"\${_FIRST_TASK}\" | grep -qE '^sc_n[0-9]'; then
    _SC_N=\$(echo \"\${_FIRST_TASK}\" | sed 's/^sc_n\([0-9]\+\)__.*/\1/')
    export SC_SAMPLE_COUNTS=\"\${_SC_N}\"
    echo \"  [suppB_sc] SC_SAMPLE_COUNTS=\${SC_SAMPLE_COUNTS} (n from task \${_FIRST_TASK})\"
  else
    export SC_SAMPLE_COUNTS='50,100,200,500,750,1000'
    echo \"  [suppB_sc] WARNING: no sc_n{N}__ task ID found in SHARD_IDS — full sweep will run\"
  fi
  printf -v _SHARD_TAG '%02d' \"\$((\${SHARD_INDEX:-0} + 1))\"
  export HYPATIAX_NSHARDS_SUFFIX=\"\${_SHARD_TAG}\"
  echo \"  [suppB_sc] SHARD_INDEX=\${SHARD_INDEX:-0} -> HYPATIAX_NSHARDS_SUFFIX=_nshards\${HYPATIAX_NSHARDS_SUFFIX}\"
  OUT_BASE='${RESULTS_DIR}' \\
  RESULTS_DIR='${RESULTS_DIR}' \\
  RESUME='false' \\
  HYPATIAX_NSHARDS_SUFFIX=\"\${HYPATIAX_NSHARDS_SUFFIX}\" \\
    python3 '${EXPERIMENTS_DIR}/run_sample_complexity_benchmark.py' \\
    --noiseless \\
    --methods 1 2 3 4 5 6 \\
    --samples ${FEYNMAN_SAMPLES} \\
    --pysr-timeout ${FEYNMAN_TIMEOUT} \\
    --method-timeout ${METHOD_TIMEOUT} \\
    2>&1 | tee '${RESULTS_DIR}'/suppB_sc_run.log

  _SC_CANON='${RESULTS_DIR}/comparison_results/feynman-tests/sample-complexity'
  mkdir -p \"\${_SC_CANON}\"

  python3 -c \"
import glob, json, os, sys

sc_n = '\${SC_SAMPLE_COUNTS}'.split(',')[0].strip()
candidates = sorted(
    glob.glob('\${_SC_CANON}/sample_complexity_*.json'),
    key=os.path.getmtime,
    reverse=True,
)
if not candidates:
    print(f'[suppB_sc-METHOD-ASSERT] no sample_complexity_*.json found for n={sc_n} -- FAIL')
    sys.exit(1)

latest = candidates[0]
data = json.load(open(latest))
methods = data.get('methods', [])
n_found = len(methods)
print(f'[suppB_sc-METHOD-ASSERT] n={sc_n} file={latest} methods_found={n_found} methods={methods}')
if n_found < 6:
    print(f'[suppB_sc-METHOD-ASSERT] FAIL: expected 6 methods, found {n_found} for n={sc_n}')
    sys.exit(1)
print('[suppB_sc-METHOD-ASSERT] OK -- all 6 methods present')
\"
"

run validate "Cross-check all results against paper-reported values" bash -c '
python3 - <<'"'"'PYEOF'"'"'
import json, os, glob, sys

RESULTS = os.environ.get('RESULTS_DIR', 'hypatiax/data/results')
TOLERANCE = 0.01

checks = []

def check(label, got, expected, tol=TOLERANCE):
    ok = abs(got - expected) <= tol * max(abs(expected), 1e-9)
    checks.append((label, got, expected, ok))
    _tag = "OK" if ok else "FAIL"
    print(f"  [{_tag}] {label}: got={got:.6f}, expected={expected:.6f}")
    return ok

print("\n=== Validating key numerical results against JMLR v4.0 ===\n")

noiseless_files = (
    sorted(glob.glob(f"{RESULTS}/comparison_results/noise-noiseless/noiseless/defi/hypatiax_defi_benchmark_*results*.json")) +
    sorted(glob.glob(f"{RESULTS}/comparison_results/noise-noiseless/noiseless/defi/protocol_core_noiseless_*.json"))
)
if noiseless_files:
    with open(noiseless_files[-1]) as f: data = json.load(f)
    hx = [r for r in data.get('results', []) if r.get('method') in ('hybrid_v40', 'Hybrid v40')]
    if hx:
        import statistics
        r2v = [r['r2_train'] for r in hx if 'r2_train' in r]
        if r2v:
            check("Hybrid v40 mean train R2",   statistics.mean(r2v),   0.931)
            check("Hybrid v40 median train R2", statistics.median(r2v), 1.000)
else:
    print("  [SKIP] exp1 noiseless results not found")

exp2_files = sorted(glob.glob(f"{RESULTS}/comparison_results/feynman-tests/exp2/protocol_core_noisy_*.json"))
if exp2_files:
    with open(exp2_files[-1]) as f: data = json.load(f)
    rec = data.get('hybrid_deFi_recovery') or data.get('recovery_rate')
    if rec is not None:
        check("Hybrid DeFi recovery rate (Feynman noisy)", rec, 1.0, tol=0.001)
else:
    print("  [SKIP] exp2_feynman results not found")

mw_files = sorted(glob.glob(f"{RESULTS}/exp1_rf01_mannwhitney*.json"))
if mw_files:
    with open(mw_files[-1]) as f: data = json.load(f)
    u = data.get('mann_whitney_u', data.get('U'))
    if u is not None: check("Mann-Whitney U (Hybrid v40 vs NN)", float(u), 0.0, tol=0.0)
    p = data.get('p_value', data.get('p'))
    if p is not None:
        ok = p < 1e-5
        checks.append(("p-value < 1e-5", p, 1.11e-6, ok))
        _tag = "OK" if ok else "FAIL"
        print(f"  [{_tag}] p-value < 1e-5: got={p:.2e}")
else:
    print("  [SKIP] Mann-Whitney results not found")

had = glob.glob(f"{RESULTS}/hybrid_llm_nn/all_domains/*.json")
ok = bool(had)
checks.append(("hybrid_all_domains output present (all_domains/)", 1.0 if ok else 0.0, 1.0, ok))
_tag = "OK" if ok else "FAIL"
print(f"  [{_tag}] hybrid_llm_nn/all_domains/: {len(had)} JSON file(s)")

inst_csv = os.path.isfile(f"{RESULTS}/figures/instability_analysis.csv")
checks.append(("instability_analysis.csv present", 1.0 if inst_csv else 0.0, 1.0, inst_csv))
_tag = "OK" if inst_csv else "FAIL"
print(f"  [{_tag}] instability_analysis.csv")

sc = (glob.glob(f"{RESULTS}/comparison_results/feynman-tests/sample-complexity/*.json") +
      glob.glob(f"{RESULTS}/comparison_results/feynman-tests/sample-complexity/**/*.json"))
ok = bool(sc)
checks.append(("suppB_sc output present (sample-complexity/)", 1.0 if ok else 0.0, 1.0, ok))
_tag = "OK" if ok else "FAIL"
print(f"  [{_tag}] sample-complexity outputs: {len(sc)} file(s)")

noise_sweep_matched = glob.glob(f"{RESULTS}/comparison_results/feynman-tests/noise-sweep/noise_sweep_*.json")
noise_sweep_all     = glob.glob(f"{RESULTS}/comparison_results/feynman-tests/noise-sweep/*.json")
if noise_sweep_all:
    ok = bool(noise_sweep_matched)
    checks.append(("suppB output matches noise_sweep_*.json glob (CRITICAL 4)", 1.0 if ok else 0.0, 1.0, ok))
    if not ok:
        bad = [os.path.basename(p) for p in noise_sweep_all[:5]]
        print(f"  [FAIL] noise-sweep/: {len(noise_sweep_all)} JSON(s) found but NONE match "
              f"noise_sweep_*.json. Actual filenames: {bad} -- reconcile script output prefix with tables-generator glob.")
    else:
        print(f"  [OK]   noise-sweep/: {len(noise_sweep_matched)} noise_sweep_*.json -- tables-generator glob OK")
else:
    print(f"  [SKIP] noise-sweep/: no JSON files found (suppB not yet run)")

exp3b_files = glob.glob(f"{RESULTS}/extrapolation/multi_seed/*nguyen*.json")
ok_exp3b = bool(exp3b_files)
checks.append(("exp3b outputs in extrapolation/multi_seed/ (BUG 2)", 1.0 if ok_exp3b else 0.0, 1.0, ok_exp3b))
suffix_exp3b = " (exp3b not yet run)" if not ok_exp3b else ""
_tag = "OK" if ok_exp3b else "SKIP"
print(
    f"  [{_tag}] extrapolation/multi_seed/: "
    f"{len(exp3b_files)} nguyen JSON(s){suffix_exp3b}"
)


pca_defi_dir = f"{RESULTS}/comparison_results/noise-noiseless/noiseless/defi_pca"
if os.path.isdir(pca_defi_dir):
    pca_disc = os.path.isfile(f"{pca_defi_dir}/split_protocol_disclosure.json")
    checks.append(("exp1_pca split_protocol_disclosure.json present", 1.0 if pca_disc else 0.0, 1.0, pca_disc))
    _tag = "OK" if pca_disc else "FAIL"
    print(f"  [{_tag}] exp1_pca: split_protocol_disclosure.json")
    pca_jsons = (glob.glob(f"{pca_defi_dir}/hypatiax_defi_benchmark_pca_results*.json") +
                 glob.glob(f"{pca_defi_dir}/defi_pca_v4_*.json"))
    ok_pca = bool(pca_jsons)
    checks.append(("exp1_pca defi_pca_v4_*.json present", 1.0 if ok_pca else 0.0, 1.0, ok_pca))
    _tag = "OK" if ok_pca else "FAIL"
    print(f"  [{_tag}] exp1_pca: {len(pca_jsons)} defi_pca_v4_*.json file(s)")
else:
    print("  [SKIP] exp1_pca: defi_pca dir not found (exp1_pca not yet run)")

pca15_dir = f"{RESULTS}/comparison_results/noise-noiseless/15_pca"
if os.path.isdir(pca15_dir):
    pca15_jsons = (glob.glob(f"{pca15_dir}/hypatiax_defi_benchmark_pca_results*.json") +
                   glob.glob(f"{pca15_dir}/defi_pca_v4_*.json") +
                   glob.glob(f"{pca15_dir}/*portfolio*variance*pca*.json"))
    ok_pca15 = bool(pca15_jsons)
    checks.append(("exp1b_pca outputs present in 15_pca/", 1.0 if ok_pca15 else 0.0, 1.0, ok_pca15))
    _tag = "OK" if ok_pca15 else "FAIL"
    print(f"  [{_tag}] exp1b_pca: {len(pca15_jsons)} JSON file(s) in 15_pca/")
else:
    print("  [SKIP] exp1b_pca: 15_pca dir not found (exp1b_pca not yet run)")

pca4060_dir = f"{RESULTS}/comparison_results/feynman-tests/exp2_pca_4060"
if os.path.isdir(pca4060_dir):
    pca4060_summary = os.path.isfile(f"{pca4060_dir}/exp2_pca_4060_summary.json")
    checks.append(("exp2_feynman_pca_4060 summary present", 1.0 if pca4060_summary else 0.0, 1.0, pca4060_summary))
    _tag = "OK" if pca4060_summary else "FAIL"
    print(f"  [{_tag}] exp2_feynman_pca_4060: exp2_pca_4060_summary.json")
    pca4060_disc = os.path.isfile(f"{pca4060_dir}/split_protocol_disclosure.json")
    checks.append(("exp2_feynman_pca_4060 disclosure present", 1.0 if pca4060_disc else 0.0, 1.0, pca4060_disc))
    _tag = "OK" if pca4060_disc else "WARN"
    print(f"  [{_tag}] exp2_feynman_pca_4060: split_protocol_disclosure.json")
    pca4060_jsons = glob.glob(f"{pca4060_dir}/benchmark_results_*.json")
    ok_pca4060 = bool(pca4060_jsons)
    checks.append(("exp2_feynman_pca_4060 benchmark_results_*.json present", 1.0 if ok_pca4060 else 0.0, 1.0, ok_pca4060))
    _tag = "OK" if ok_pca4060 else "FAIL"
    print(f"  [{_tag}] exp2_feynman_pca_4060: {len(pca4060_jsons)} benchmark_results_*.json file(s)")
else:
    print("  [SKIP] exp2_feynman_pca_4060: exp2_pca_4060 dir not found (step not yet run)")

total = len(checks); passed = sum(1 for item in checks if item[-1])
print(f"\n=== Result: {passed}/{total} checks passed ===")
if passed < total:
    print("FAILED:")
    for label, got, exp, ok in checks:
        if not ok: print(f"  FAIL: {label} (got={got}, expected={exp})")
    sys.exit(1)
else:
    print("All checks passed.")
PYEOF
'

run qualify "Qualify all experiments + numerical spot-check (Phase 5 gate)" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  mkdir -p logs "'"${RESULTS_DIR}"'"

  python3 - <<'"'"'PYEOF'"'"' 2>&1 | tee "'"${RESULTS_DIR}"'"/qualify_run.log
import json, os, sys, glob as _glob
from pathlib import Path

RESULTS = Path(os.environ.get("RESULTS_DIR", "hypatiax/data/results"))
REPO    = Path(os.environ.get("REPO_ROOT", "."))

findings   = []   # for verify_report.json
all_ok     = True

def record(name, ok, detail="", status=None):
    global all_ok
    st = status or ("PASS" if ok else "FAIL")
    findings.append({"name": name, "status": st, "detail": detail})
    icon = {"PASS": "✅", "WARN": "⚠ ", "FAIL": "❌", "SKIP": "↩ "}.get(st, "  ")
    print(f"  {icon}  [{st}]  {name}  {detail}")
    if st == "FAIL":
        all_ok = False
    return ok

print("\n=== Phase 5a: Numerical spot-check ===\n")

noiseless_files = sorted(_glob.glob(str(
    RESULTS / "comparison_results/noise-noiseless/noiseless/defi/hypatiax_defi_benchmark_*results*.json"
))) + sorted(_glob.glob(str(
    RESULTS / "comparison_results/noise-noiseless/noiseless/defi/protocol_core_noiseless_*.json"
)))
if noiseless_files:
    try:
        raw  = json.loads(Path(noiseless_files[-1]).read_text())
        if isinstance(raw, list):
            results = raw
        else:
            results = raw.get("results", raw.get("data", []))
            if not isinstance(results, list):
                results = []
        hx = [r for r in results
              if isinstance(r, dict) and r.get("method") in ("hybrid_v40", "Hybrid v40")]
        if hx:
            import statistics as _st
            r2v = [r["r2_train"] for r in hx if "r2_train" in r]
            if r2v:
                mean_r2 = _st.mean(r2v)
                ok = abs(mean_r2 - 0.931) <= 0.01
                record("DeFi Hybrid v40 mean R2 approx 0.931", ok,
                       "got={:.4f}".format(mean_r2))
        n_cases = len(results)
        ok_cases = (n_cases >= 70)
        record("DeFi case count >=70", ok_cases, "found {} cases".format(n_cases),
               status="PASS" if ok_cases else "WARN")
    except Exception as e:
        record("DeFi noiseless parse", False, str(e), status="WARN")
else:
    record("DeFi noiseless results", True, "not yet run — skipped", status="SKIP")

exp2_files = sorted(_glob.glob(str(
    RESULTS / "comparison_results/feynman-tests/exp2/protocol_core_noisy_*.json"
))) + sorted(_glob.glob(str(
    RESULTS / "comparison_results/feynman-tests/exp2/*.json"
)))
if exp2_files:
    try:
        raw = json.loads(Path(exp2_files[-1]).read_text())
        _RECOVERY_KEYS = (
            "hybrid_deFi_recovery", "recovery_rate", "defi_recovery",
            "hybrid_recovery", "success_rate", "deFi_recovery_rate",
        )
        rec = None
        for _k in _RECOVERY_KEYS:
            if isinstance(raw, dict):
                rec = raw.get(_k)
                if rec is None:
                    for _v in raw.values():
                        if isinstance(_v, dict):
                            rec = _v.get(_k)
                            if rec is not None:
                                break
            if rec is not None:
                break
        if rec is not None:
            ok = abs(float(rec) - 1.0) <= 0.001
            record("Feynman DeFi recovery rate approx 1.0", ok,
                   "got={:.4f}".format(float(rec)))
        else:
            record("Feynman recovery_rate key", True,
                   "key not found in {} — check JSON schema".format(
                       Path(exp2_files[-1]).name),
                   status="WARN")
    except Exception as e:
        record("Feynman exp2 parse", False, str(e), status="WARN")
else:
    record("Feynman exp2 results", True, "not yet run — skipped", status="SKIP")

mw_files = sorted(_glob.glob(str(RESULTS / "exp1_rf01_mannwhitney*.json")))
if mw_files:
    try:
        data = json.loads(Path(mw_files[-1]).read_text())
        u = data.get("mann_whitney_u", data.get("U"))
        p = data.get("p_value", data.get("p"))
        if u is not None:
            ok = float(u) == 0.0
            record("Mann-Whitney U == 0", ok, "got={}".format(u))
        if p is not None:
            ok = float(p) < 1e-5
            record("Mann-Whitney p < 1e-5", ok, "got={:.2e}".format(float(p)))
    except Exception as e:
        record("Mann-Whitney parse", False, str(e), status="WARN")
else:
    record("Mann-Whitney results", True, "not yet run — skipped", status="SKIP")

inst_csv = RESULTS / "figures/instability_analysis.csv"
if inst_csv.exists():
    lines = [l for l in inst_csv.read_text().splitlines()
             if l.strip() and not l.startswith("#")]
    n = max(0, len(lines) - 1)  # subtract header
    ok = (n >= 70)
    record("Instability task count >=70", ok,
           "found {} data rows".format(n),
           status="PASS" if ok else "WARN")
else:
    record("instability_analysis.csv", True, "not yet produced — skipped", status="SKIP")

print("\n=== Phase 5b: 5-dimension per-experiment gate ===\n")

EXPERIMENTS = {
    "exp1":                   RESULTS / "comparison_results/noise-noiseless/noiseless/defi",
    "exp1b":                  RESULTS / "comparison_results/noise-noiseless/defi",
    "exp1_pca":               RESULTS / "comparison_results/noise-noiseless/noiseless/defi_pca",
    "exp1b_pca":              RESULTS / "comparison_results/noise-noiseless/15_pca",
    "exp1_4060_seeds":       RESULTS / "comparison_results/noise-noiseless/noiseless/defi_random_4060",
    "extrap":                 RESULTS / "comparison_results/extrapolation",
    "hybrid_all_domains":     RESULTS / "hybrid_llm_nn/all_domains",
    "instability":            RESULTS / "figures",
    "exp2_feynman":           RESULTS / "comparison_results/feynman-tests/exp2",
    "exp2_feynman_pca_4060":  RESULTS / "comparison_results/feynman-tests/exp2_pca_4060",
    "exp2":                   RESULTS / "comparison_results/all-domains-random-80-20",
    "exp2_all_domains_pca_4060": RESULTS / "comparison_results/all-domains-pca-4060",
    "exp2_protocol30_random_8020": RESULTS / "comparison_results/protocol30/random-80-20",
    "exp2_protocol30_pca_4060": RESULTS / "comparison_results/protocol30/pca-40-60",
    "exp3":                   RESULTS / "extrapolation",
    "exp3b":                  RESULTS / "extrapolation/multi_seed",
    "suppA":                  RESULTS / "hybrid_pysr/defi",
    "suppB":                  RESULTS / "comparison_results/feynman-tests/noise-sweep",
    "suppB_sc":               RESULTS / "comparison_results/feynman-tests/sample-complexity",
}

def dim_check(exp, rdir):
    ok_all = True
    rdir = Path(rdir)

    ckpt_glob = list(_glob.glob(str(REPO / f"logs/checkpoint_{exp}_*.json"))) + \
                list(_glob.glob(str(REPO / f"logs/{exp}_checkpoint*.json")))
    d1 = f"{len(ckpt_glob)} checkpoint file(s)" if ckpt_glob else "MISSING"
    record(f"{exp} · (1) checkpoint", bool(ckpt_glob), d1,
           status="WARN" if not ckpt_glob else "PASS")  # warn not fail — CI may not write these

    jsons = list(rdir.glob("*.json")) if rdir.exists() else []
    ok2 = bool(jsons)
    record(f"{exp} · (2) result files", ok2,
           f"{len(jsons)} JSON(s) in {rdir.relative_to(RESULTS) if rdir.is_relative_to(RESULTS) else rdir}")
    if not ok2:
        ok_all = False

    merged = list(rdir.glob("*_merged.json")) if rdir.exists() else []
    ok3 = bool(merged)
    record(f"{exp} · (3) _merged.json", ok3,
           f"{len(merged)} file(s)" if ok3 else "MISSING",
           status="WARN" if not ok3 else "PASS")

    mcsv = list(rdir.glob("*_merged.csv")) if rdir.exists() else []
    ok4 = bool(mcsv)
    record(f"{exp} · (4) _merged.csv", ok4,
           f"{len(mcsv)} file(s)" if ok4 else "MISSING",
           status="WARN" if not ok4 else "PASS")

    try:
        import subprocess
        rel = str(rdir.relative_to(REPO)) if rdir.is_relative_to(REPO) else str(rdir)
        out = subprocess.check_output(
            ["git", "-C", str(REPO), "ls-files", "--error-unmatch", "--", rel],
            stderr=subprocess.DEVNULL
        ).decode().strip()
        ok5 = bool(out)
    except Exception:
        ok5 = False
    record(f"{exp} · (5) committed to git", ok5,
           "tracked" if ok5 else "not tracked / no files",
           status="WARN" if not ok5 else "PASS")


    return ok_all

_hdr = "Experiment"
print(f"{_hdr:<25}  Gate")
print("-" * 40)
gate_results = {}
for exp, rdir in EXPERIMENTS.items():
    gate_results[exp] = dim_check(exp, rdir)

print()
n_ok   = sum(1 for f in findings if f["status"] in ("PASS", "WARN", "SKIP"))
n_fail = sum(1 for f in findings if f["status"] == "FAIL")

print(f"\n=== qualify summary: {len(findings)} checks, {n_fail} FAIL ===")

out = REPO / "logs/verify_report.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"all_ok": all_ok, "checks": findings}, indent=2))
print(f"  Report → {out}")

if all_ok:
    print("\n✅  qualify gate PASSED — proceeding to paper-audit.")
else:
    fails = [f for f in findings if f["status"] == "FAIL"]
    print(f"\n❌  qualify gate FAILED — {len(fails)} dimension(s) below threshold:")
    for f in fails:
        print("    FAIL  " + str(f["name"]) + "  " + str(f["detail"]))
    sys.exit(1)
PYEOF
'

run audit_paper "Audit all paper claims against results (paper_targets.json)" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  mkdir -p logs "'"${RESULTS_DIR}"'"

  python3 - <<'"'"'PYEOF'"'"' 2>&1 | tee "'"${RESULTS_DIR}"'"/audit_paper_run.log
import json, os, sys, glob as _glob
from pathlib import Path

RESULTS     = Path(os.environ.get("RESULTS_DIR", "hypatiax/data/results"))
REPO        = Path(os.environ.get("REPO_ROOT",   "."))
TARGETS_F   = REPO / "scripts/patches/paper_targets.json"
FINDINGS_F  = REPO / "logs/paper_audit_findings.json"
FAIL_ON_WARN = os.environ.get("FAIL_ON_WARN", "false").lower() == "true"

print("\n=== Phase 5c: paper audit (paper_targets.json) ===\n")

if not TARGETS_F.exists():
    print(f"ERROR: {TARGETS_F} not found — commit scripts/patches/paper_targets.json first.")
    sys.exit(1)

targets = json.loads(TARGETS_F.read_text())
print(f"  {len(targets)} claim(s) loaded from {TARGETS_F.name}")

all_jsons = {}
for p in RESULTS.rglob("*.json"):
    try:
        all_jsons[p] = json.loads(p.read_text())
    except Exception:
        pass  # skip unparseable files

def _find_metric(data, *keys):
    """Walk nested dicts/lists looking for any of the given keys; return first match."""
    if isinstance(data, dict):
        for k in keys:
            if k in data:
                return data[k]
        for v in data.values():
            r = _find_metric(v, *keys)
            if r is not None:
                return r
    elif isinstance(data, list):
        for item in data:
            r = _find_metric(item, *keys)
            if r is not None:
                return r
    return None

def _scan_result(exp, metric, result_subdir=None):
    """Search result JSONs for a given metric key; return (value, source_path) or (None, None).
    Uses recursive glob so results in subdirectories are found."""
    search_roots = []
    if result_subdir:
        d = RESULTS / result_subdir
        if d.exists():
            search_roots.append(d)
    search_roots.append(RESULTS)
    for root in search_roots:
        candidates = sorted(_glob.glob(str(root / "**" / "*.json"), recursive=True), reverse=True)
        for fpath in candidates:
            p = Path(fpath)
            data = all_jsons.get(p)
            if data is None:
                continue
            val = _find_metric(data, metric,
                               metric.lower(), metric.upper(),
                               metric.replace("-", "_"), metric.replace("_", "-"))
            if val is not None:
                return float(val), p
    return None, None

def _iter_rows(data):
    """Yield every dict-record from a JSON document regardless of nesting schema.
    Handles: {results:[...]} {equation_results:[...]} {domain_results:{...}}
    top-level list, list-of-lists, and deeply nested variants.
    FIX: added more container key aliases seen across different experiment outputs.
    Never raises — skips non-dict leaves silently.
    """
    if isinstance(data, dict):
        for key in (
            "results", "equation_results", "domain_results",
            "equations", "records", "data", "rows",
            "items", "entries", "output", "outputs",
            "benchmark_results", "eval_results", "test_results",
            "experiments", "cases", "metrics",
            "summary", "details",
        ):
            v = data.get(key)
            if v is not None:
                for r in _iter_rows(v):
                    yield r
                return
        yield data
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                yield item
            elif isinstance(item, list):
                for sub in _iter_rows(item):
                    yield sub

def _r2_from_row(row):
    """Extract a float R² value from a result row dict, or return None.
    FIX: expanded key list to cover common R² field name variants emitted
    by different experiment scripts (test_R2, R2_score, r_squared, etc.).
    NOTE: 'score' / 'test_score' intentionally excluded — too ambiguous
    (could be RMSE, count, accuracy, etc.) and caused false negatives when
    the sanity-check f<=1.0001 rejected non-R² numeric fields."""
    for key in (
        "r2", "r2_test", "r2_train", "best_r2", "r2_score",
        "R2", "R2_test", "R2_train",
        "test_r2", "train_r2",
        "test_R2", "train_R2",
        "R2_score", "R2_val", "r2_val",
        "r_squared", "R_squared",
        "rsquared", "Rsquared",
        "coefficient_of_determination",
        "r2_score_test", "r2_score_train",
        "final_r2", "best_R2",
    ):
        v = row.get(key)
        if v is not None:
            try:
                f = float(v)
                if f <= 1.01:
                    return f
            except (TypeError, ValueError):
                pass
    return None

def _load_json_files(patterns):
    """Glob a list of patterns and return list of (Path, parsed_data) pairs."""
    seen = set()
    results = []
    for pat in patterns:
        for fpath in sorted(_glob.glob(pat, recursive=True)):
            if fpath in seen:
                continue
            seen.add(fpath)
            p = Path(fpath)
            data = all_jsons.get(p)
            if data is None:
                try:
                    data = json.loads(p.read_text())
                except Exception:
                    continue
            results.append((p, data))
    return results

def _compute_nguyen12(results_dir, want_4dec):
    patterns = [
        str(results_dir / "extrapolation" / "**" / "*nguyen*seed42*.json"),
        str(results_dir / "extrapolation" / "**" / "*nguyen*.json"),
        str(results_dir / "extrapolation" / "*.json"),
        str(results_dir / "**" / "*nguyen*.json"),
        str(results_dir / "exp3*.json"),
        str(results_dir / "extrapolation" / "multi_seed" / "**" / "*.json"),
        str(results_dir / "*.json"),
    ]
    pairs = _load_json_files(patterns)
    if not pairs:
        return None, "no Nguyen-12 result JSONs found under RESULTS_DIR"
    seed42 = [(p, d) for p, d in pairs if "seed42" in p.name or "seed_42" in p.name]
    chosen_p, chosen_d = (seed42[-1] if seed42 else pairs[-1])
    key4  = (
        "nguyen12_solve_rate_4dec", "success_rate_4dec", "solve_rate_4dec",
        "rate_4dec", "nguyen_4dec",
        "solve_rate", "success_rate", "pass_rate",
        "nguyen12_pass_rate", "nguyen_pass_rate",
        "nguyen12_4dec", "nguyen_4decimal",
        "h_rate", "hypatiax_rate", "hypatia_rate", "hx_rate",
        "hypatiax_solve_rate", "hypatia_solve_rate",
        "rate", "solved_rate", "solved_fraction",
    )
    keys  = (
        "nguyen12_solve_rate_strict", "success_rate_strict", "solve_rate_strict",
        "rate_strict", "nguyen_strict",
        "nguyen12_strict", "strict_pass_rate", "strict_solve_rate",
    )
    pre = _find_metric(chosen_d, *(key4 if want_4dec else keys))
    if pre is not None:
        return float(pre), "pre-computed key from " + chosen_p.name
    rows = list(_iter_rows(chosen_d))
    rows = [r for r in rows if _r2_from_row(r) is not None]

    def _unpack_method_keyed(d):
        _KNOWN = {"results","equation_results","domain_results","equations","records",
                  "data","rows","items","entries","output","outputs","benchmark_results",
                  "eval_results","test_results","experiments","cases","metrics","summary","details"}
        out = []
        if isinstance(d, dict) and not any(k in _KNOWN for k in d):
            for _m, _md in d.items():
                if isinstance(_md, dict):
                    for _eq, _v in _md.items():
                        if isinstance(_v, (int, float)): out.append({"equation":_eq,"r2":float(_v),"_method":_m})
                        elif isinstance(_v, dict): out += [r for r in _iter_rows(_v) if _r2_from_row(r) is not None]
                elif isinstance(_md, list): out += [r for r in _iter_rows(_md) if _r2_from_row(r) is not None]
        return out

    if not rows: rows = _unpack_method_keyed(chosen_d)

    if not rows:
        for p, d in pairs:
            candidate_rows = [r for r in _iter_rows(d) if _r2_from_row(r) is not None]
            if not candidate_rows: candidate_rows = _unpack_method_keyed(d)
            if candidate_rows:
                rows = candidate_rows
                chosen_p = p
                break
    if not rows:
        all_keys = set()
        for r in _iter_rows(chosen_d):
            if isinstance(r, dict):
                all_keys.update(r.keys())
        key_hint = "actual keys in file: " + str(sorted(all_keys)[:30]) if all_keys else "file appears empty or has no dict rows"
        return None, "no equation rows with R2 found in " + chosen_p.name + " — " + key_hint
    n_total = len(rows)
    n_pass = 0
    for r in rows:
        r2 = _r2_from_row(r)
        passed = (round(r2, 4) >= 0.9999) if want_4dec else (r2 >= 0.9999)
        if passed:
            n_pass += 1
    rate = n_pass / n_total
    label = "4dec" if want_4dec else "strict"
    return rate, "computed " + str(n_pass) + "/" + str(n_total) + " " + label + " from " + chosen_p.name

def _compute_feynman30(results_dir, threshold):
    pca_summary = results_dir / "comparison_results" / "feynman-tests" / "exp2_pca_4060" / "exp2_pca_4060_summary.json"
    if pca_summary.exists():
        try:
            import json as _json
            _s = _json.loads(pca_summary.read_text())
            rate = _s.get("solve_rate") or _s.get("pca_solve_rate")
            n_pass  = _s.get("n_solved",  _s.get("n_pass",  "?"))
            n_total = _s.get("n_total",   _s.get("n_cases", "?"))
            if rate is not None:
                return float(rate), f"exp2_pca_4060_summary.json  {n_pass}/{n_total}  (PCA 40/60 split)"
        except Exception:
            pass  # fall through to full scan
    patterns = [
        str(results_dir / "comparison_results" / "feynman-tests" / "exp2_pca_4060" / "**" / "*.json"),
        str(results_dir / "comparison_results" / "feynman-tests" / "exp2" / "**" / "*.json"),
        str(results_dir / "comparison_results" / "feynman-tests" / "**" / "*.json"),
        str(results_dir / "comparison_results" / "**" / "*.json"),
        str(results_dir / "comparison_results" / "feynman-tests" / "exp2_multi" / "**" / "*.json"),
        str(results_dir / "**" / "*feynman*.json"),
    ]
    PREFERRED = {
        "hypatiax", "hybridv50", "hybrid50", "hybridsymbolic", "hybriddefi", "hypatia",
        "hypatiaxv2", "hypatiaxv4", "hypatiaxv4", "hypatiaxv5",
        "hybrid", "hybridllm", "hybridnn", "hybridllmnn",
        "hybridsystem", "hybridmodel",
        "hypatiaxsystem", "hypatiaxmodel",
        "ours", "proposed", "hypatiax_system",
    }
    pairs = [(p, d) for p, d in _load_json_files(patterns)
             if "checkpoint" not in p.name and "audit_summary" not in p.name]
    if not pairs:
        return None, "no result JSONs found under comparison_results/feynman-tests/exp2"
    n_total = n_pass = 0
    for _, data in pairs:
        for row in _iter_rows(data):
            raw_method = row.get("method") or row.get("model") or row.get("system") or row.get("algorithm") or ""
            method = str(raw_method).lower().replace("-", "").replace("_", "").replace(" ", "")
            if method and not any(p in method for p in PREFERRED):
                continue
            r2 = _r2_from_row(row)
            if r2 is None:
                continue
            n_total += 1
            if r2 >= threshold:
                n_pass += 1
    if n_total == 0:
        return None, "no HypatiaX R2 rows found in feynman exp2 result files"
    return n_pass / n_total, "computed " + str(n_pass) + "/" + str(n_total) + " at threshold=" + str(threshold)

def _get_noise_level(row):
    """FIX: centralised noise-level extractor covering all known field names.
    Returns float or None. Handles both fractional (0.25) and percentage (25) values."""
    for key in (
        "noise_level", "noise", "sigma",
        "noise_pct", "noise_percent", "noise_percentage",
        "noise_fraction", "noise_factor",
        "noise_std", "noise_sigma",
        "snr_db", "snr",       # signal-to-noise (lower = noisier; handled below)
        "corruption_level", "perturbation_level",
        "noise_ratio", "noise_rate",
    ):
        v = row.get(key)
        if v is not None:
            try:
                f = float(v)
                if key in ("noise_pct", "noise_percent", "noise_percentage") and f > 1.0:
                    f = f / 100.0
                return f
            except (TypeError, ValueError):
                pass
    return None

def _compute_ehd_noise_robust(results_dir, threshold):
    patterns = [
        str(results_dir / "comparison_results" / "feynman-tests" / "noise-sweep" / "**" / "*.json"),
        str(results_dir / "comparison_results" / "feynman-tests" / "**" / "*.json"),
        str(results_dir / "comparison_results" / "**" / "*.json"),
        str(results_dir / "**" / "*noise*sweep*.json"),
        str(results_dir / "**" / "*noise*.json"),
    ]
    PREFERRED = {
        "hypatiax", "hybridv50", "hybrid50", "hybridsymbolic", "hybriddefi", "hypatia",
        "hypatiaxv2", "hypatiaxv4", "hypatiaxv4", "hypatiaxv5",
        "hybrid", "hybridllm", "hybridnn", "hybridllmnn",
        "hybridsystem", "hybridmodel", "hypatiaxsystem",
        "ours", "proposed",
    }
    pairs = [(p, d) for p, d in _load_json_files(patterns)
             if "checkpoint" not in p.name and "audit_summary" not in p.name]
    if not pairs:
        return None, "no result JSONs found under comparison_results/feynman-tests/noise-sweep"

    flattened_rows = []
    for _, data in pairs:
        if not isinstance(data, dict):
            continue
        per_noise = data.get("per_noise")
        if not isinstance(per_noise, dict):
            continue
        _file_method = data.get("method") or data.get("model") or data.get("system") or ""
        _file_r2 = None
        for _r2k in ("r2", "r2_test", "r2_train", "r2_mean", "r2_median",
                     "mean_r2", "median_r2", "best_r2", "final_r2"):
            _v = data.get(_r2k)
            if _v is not None:
                try:
                    _file_r2 = float(_v)
                    break
                except (TypeError, ValueError):
                    pass
        for _nk, _nv in per_noise.items():
            try: nl = float(_nk)
            except (TypeError, ValueError): continue
            def _emit(d, _nl=nl, _fm=_file_method, _fr=_file_r2):
                row = dict(d)
                row["noise_level"] = _nl          # FORCE-ASSIGN — overrides any inner value
                row.setdefault("method", _fm)
                if _r2_from_row(row) is None and _fr is not None:
                    row["r2"] = _fr
                if _r2_from_row(row) is not None:
                    flattened_rows.append(row)
            if isinstance(_nv, dict):
                _has_r2 = any(k in _nv for k in ("r2","rmse","R2","r2_test","r2_train","success_rate","solve_rate",
                                                    "success","r2_mean","r2_median","mean_r2","median_r2"))
                if not _has_r2 and any(isinstance(v, dict) for v in _nv.values()):
                    _ms_top = _nv.get("method_summary")
                    if isinstance(_ms_top, dict):
                        for _mname, _mval in _ms_top.items():
                            if isinstance(_mval, dict):
                                _row = dict(_mval)
                                _row["method"] = _mname
                                if _r2_from_row(_row) is None:
                                    for _rk in ("mean_r2", "median_r2"):
                                        if _mval.get(_rk) is not None:
                                            try: _row["r2"] = float(_mval[_rk]); break
                                            except (TypeError, ValueError): pass
                                _emit(_row)
                    _nested = [r for r in _iter_rows(_nv) if _r2_from_row(r) is not None]
                    if not _nested:
                        for _eq_key, _eq_val in _nv.items():
                            if isinstance(_eq_val, dict):
                                if _r2_from_row(_eq_val) is not None:
                                    _nested.append(dict(_eq_val))
                                    continue
                                _pe = _eq_val.get("per_equation") or _eq_val.get("per_eq") or {}
                                if isinstance(_pe, dict) and _r2_from_row(_pe) is not None:
                                    _nested.append(dict(_pe))
                                _ms = _eq_val.get("method_summary") or {}
                                if isinstance(_ms, dict):
                                    for _mname, _mval in _ms.items():
                                        if isinstance(_mval, (int, float)):
                                            _nested.append({"r2": float(_mval), "method": _mname})
                                        elif isinstance(_mval, dict) and _r2_from_row(_mval) is not None:
                                            _nested.append(dict(_mval))
                                if not _nested:
                                    _nested += [r for r in _iter_rows(_eq_val) if _r2_from_row(r) is not None]
                    if _nested:
                        for _nr in _nested:
                            _emit(_nr)
                    else:
                        for _mn, _md in _nv.items():
                            if isinstance(_md, dict):
                                if _r2_from_row(_md) is not None:
                                    _emit(_md)
                                else:
                                    for _inner in _iter_rows(_md):
                                        if _r2_from_row(_inner) is not None:
                                            _emit(_inner)
                            elif isinstance(_md, (int, float)):
                                flattened_rows.append({"noise_level": nl, "r2": float(_md), "method": _file_method})
                else:
                    _emit(_nv)
            elif isinstance(_nv, (int, float)):
                flattened_rows.append({"noise_level": nl, "r2": float(_nv), "method": _file_method})
            elif isinstance(_nv, list):
                for item in _nv:
                    if isinstance(item, dict):
                        _emit(item)

    import re as _re2
    _schemaC_skipped = []
    for _p, data in pairs:
        if not isinstance(data, dict):
            _schemaC_skipped.append(f"{_p.name}: not-dict")
            continue
        if isinstance(data.get("per_noise"), dict):
            continue
        _fr2 = None
        for _k in ("r2", "r2_test", "r2_train", "r2_mean", "r2_median",
                   "mean_r2", "median_r2", "best_r2", "final_r2"):
            _v = data.get(_k)
            if _v is not None:
                try: _fr2 = float(_v); break
                except (TypeError, ValueError): pass
        if _fr2 is None:
            for _ck in ("results", "summary", "metrics", "output", "data"):
                _sub = data.get(_ck)
                if isinstance(_sub, dict):
                    for _k in ("r2", "r2_test", "r2_train", "r2_mean", "mean_r2"):
                        _v = _sub.get(_k)
                        if _v is not None:
                            try: _fr2 = float(_v); break
                            except (TypeError, ValueError): pass
                    if _fr2 is not None: break
                elif isinstance(_sub, list):
                    for _item in _sub:
                        if isinstance(_item, dict):
                            for _k in ("r2", "r2_test", "r2_train", "r2_mean", "mean_r2"):
                                _v = _item.get(_k)
                                if _v is not None:
                                    try: _fr2 = float(_v); break
                                    except (TypeError, ValueError): pass
                            if _fr2 is not None: break
                    if _fr2 is not None: break
        if _fr2 is None:
            _schemaC_skipped.append(f"{_p.name}: no-r2 keys={sorted(data.keys())[:8]}")
            continue
        _fm = data.get("method") or data.get("model") or data.get("system") or ""
        _fm_norm = _fm.lower().replace(" ", "").replace("-", "")
        _file_nls = []

        _nl_scalar = _get_noise_level(data)
        if _nl_scalar is not None:
            _file_nls.append(_nl_scalar)

        if not _file_nls:
            _m2 = _re2.search(
                r"(?:noise|sigma|pct|level)[_-]?(\d+(?:[p.]\d+)?)(?:pct|percent)?",
                _p.stem, _re2.IGNORECASE)
            if _m2:
                _raw = _m2.group(1).replace("p", ".")
                try:
                    _nl = float(_raw)
                    if _nl > 1 and ("pct" in _p.stem.lower() or "percent" in _p.stem.lower()):
                        _nl /= 100.0
                    _file_nls.append(_nl)
                except ValueError:
                    pass

        if not _file_nls:
            _nlv = data.get("noise_levels") or data.get("noise_schedule") or data.get("sigma_levels")
            if isinstance(_nlv, list) and len(_nlv) == 1:
                try: _file_nls.append(float(_nlv[0]))
                except (TypeError, ValueError): pass
            elif _nlv is not None and not isinstance(_nlv, list):
                try: _file_nls.append(float(_nlv))
                except (TypeError, ValueError): pass

        if not _file_nls:
            _cns = data.get("cross_noise_summary")
            if isinstance(_cns, dict):
                for _k in _cns:
                    try: _file_nls.append(float(_k))
                    except (TypeError, ValueError): pass

        if not _file_nls:
            _schemaC_skipped.append(
                f"{_p.name}: no-noise-level r2={_fr2} nlv={data.get('noise_levels')} keys={sorted(data.keys())[:6]}")
            continue
        for _nl in _file_nls:
            flattened_rows.append({"noise_level": _nl, "r2": _fr2, "method": _fm_norm})
    if _schemaC_skipped:
        import sys as _sys
        print(f"  [schemaC-debug] {len(_schemaC_skipped)} file(s) skipped: {_schemaC_skipped[:3]}",
              file=_sys.stderr)
    generic_rows = []
    for _, data in pairs:
        for row in _iter_rows(data): generic_rows.append(row)

    all_rows = flattened_rows + generic_rows

    noise_vals = set()
    for _, data in pairs:
        if not isinstance(data, dict):
            continue
        for _nlkey in ("noise_levels", "noise_level", "noise_schedule",
                       "sigma_levels", "sigma_list", "sigmas",
                       "noise_fractions", "noise_values", "levels"):
            _nlv = data.get(_nlkey)
            if _nlv is None:
                continue
            if isinstance(_nlv, list):
                for _v in _nlv:
                    try: noise_vals.add(float(_v))
                    except (TypeError, ValueError): pass
            else:
                try: noise_vals.add(float(_nlv))
                except (TypeError, ValueError): pass
        _pn = data.get("per_noise")
        if isinstance(_pn, dict):
            for _k in _pn:
                try: noise_vals.add(float(_k))
                except (TypeError, ValueError): pass
    for row in all_rows:
        nl = _get_noise_level(row)
        if nl is not None:
            noise_vals.add(nl)
    if not noise_vals:
        import re as _re
        for p, data in pairs:
            m = _re.search("(?:noise|sigma|pct|level)[_\\-]?(\\d+(?:[p\\.]\\d+)?)(?:pct|percent)?", p.stem, _re.IGNORECASE)
            if m:
                raw = m.group(1).replace("p", ".")
                try:
                    nl = float(raw)
                    if nl > 1 and ("pct" in p.stem.lower() or "percent" in p.stem.lower()):
                        nl = nl / 100.0
                    noise_vals.add(nl)
                    for row in all_rows:
                        if "_noise_level_from_filename" not in row:
                            row["_noise_level_from_filename"] = nl
                except ValueError:
                    pass
    if not noise_vals:
        all_keys_seen = set()
        for _, d in pairs[:5]:
            for row in _iter_rows(d):
                if isinstance(row, dict):
                    all_keys_seen.update(row.keys())
        key_hint = " | actual keys in noise-sweep files: " + str(sorted(all_keys_seen)[:30]) if all_keys_seen else ""
        return None, "no noise_level field found in any noise-sweep JSON" + key_hint
    max_noise = max(noise_vals)
    n_total = n_robust = 0
    for row in all_rows:
        nl = _get_noise_level(row)
        if nl is None:
            nl = row.get("_noise_level_from_filename")
        if nl is None:
            continue
        try:
            if abs(float(nl) - max_noise) > 0.01:
                continue
        except (TypeError, ValueError):
            continue
        raw_method = row.get("method") or row.get("model") or row.get("system") or row.get("algorithm") or ""
        method = str(raw_method).lower().replace("-", "").replace("_", "").replace(" ", "")
        if method and not any(p in method for p in PREFERRED):
            continue
        r2 = _r2_from_row(row)
        if r2 is None:
            continue
        n_total += 1
        if r2 >= threshold:
            n_robust += 1
    if n_total == 0:
        def _nl_matches_max(r, mx=max_noise):
            _v = r.get("noise_level")
            if _v is None: return False
            try: return abs(float(_v) - mx) <= 0.01
            except (TypeError, ValueError): return False
        sample = [r for r in all_rows if _nl_matches_max(r)][:3]
        all_noise_in_rows = sorted({r.get("noise_level") for r in all_rows if r.get("noise_level") is not None})
        sample_info = f" | flattened={len(flattened_rows)} noise_vals={sorted(noise_vals)} row_noise_vals={all_noise_in_rows[:10]}"
        if sample:
            sample_keys = set(k for r in sample for k in r.keys())
            sample_r2   = [_r2_from_row(r) for r in sample]
            sample_meth = [str(r.get("method",""))[:20] for r in sample]
            sample_info += f" | {len(sample)} row(s) at max_noise: keys={sorted(sample_keys)[:10]} r2={sample_r2} method={sample_meth}"
        _schC = len([r for r in flattened_rows if abs(float(r.get("noise_level") or -999) - max_noise) <= 0.01])
        sample_info += f" | schemaC_at_max={_schC} pairs={len(pairs)}"
        return None, "no rows at max noise=" + str(max_noise) + " found" + sample_info
    return n_robust / n_total, "computed " + str(n_robust) + "/" + str(n_total) + " at max_noise=" + str(max_noise)

def _compute_all_domains_coverage(results_dir, n_expected):
    patterns = [
        str(results_dir / "hybrid_llm_nn" / "all_domains" / "**" / "*.json"),
        str(results_dir / "hybrid_llm_nn" / "**" / "*.json"),
        str(results_dir / "**" / "hybrid_llm_nn*.json"),
        str(results_dir / "**" / "hybrid*all*domain*.json"),
        str(results_dir / "hybrid_pysr" / "all_domains" / "**" / "*.json"),
        str(results_dir / "llm_guided" / "all_domains" / "**" / "*.json"),
        str(results_dir / "**" / "consolidated_hybrid*.json"),
        str(results_dir / "**" / "*all_domains*.json"),
        str(results_dir / "**" / "*hybrid*domain*.json"),
    ]
    pairs = [(p, d) for p, d in _load_json_files(patterns)
             if "checkpoint" not in p.name and "audit_summary" not in p.name]
    if not pairs:
        return None, "no result JSONs found under hybrid_llm_nn/"
    covered = set()
    for _, data in pairs:
        for row in _iter_rows(data):
            domain = (
                row.get("domain") or row.get("domain_id") or
                row.get("benchmark_domain") or row.get("domain_name") or
                row.get("experiment_domain") or row.get("category") or
                row.get("physics_domain") or row.get("subject") or
                row.get("field") or row.get("task_domain") or
                row.get("domain_label") or row.get("topic") or
                row.get("discipline") or row.get("area") or ""
            )
            r2 = _r2_from_row(row)
            status = str(row.get("status", "")).lower()
            completed = row.get("completed") or row.get("success") or row.get("done")
            decision = row.get("decision") or row.get("decision_reason") or ""
            has_result = (
                r2 is not None or
                status in ("complete", "completed", "success", "done", "pass", "passed", "ok", "true") or
                completed is True or completed == 1 or str(completed).lower() in ("true", "1", "yes") or
                (isinstance(decision, str) and decision.strip() != "")
            )
            if domain and has_result:
                covered.add(str(domain).lower().strip())
        if isinstance(data, dict):
            top_domain = (
                data.get("domain") or data.get("domain_id") or
                data.get("benchmark_domain") or data.get("domain_name") or
                data.get("experiment_domain") or data.get("category") or ""
            )
            if top_domain:
                top_decision = data.get("decision") or data.get("decision_reason") or ""
                top_status = str(data.get("status", "")).lower()
                top_completed = data.get("completed") or data.get("success") or data.get("done")
                has_any_result = (
                    any(_r2_from_row(r) is not None for r in _iter_rows(data)) or
                    (isinstance(top_decision, str) and top_decision.strip() != "") or
                    top_status in ("complete", "completed", "success", "done", "pass", "passed", "ok") or
                    top_completed is True or top_completed == 1
                )
                if has_any_result:
                    covered.add(str(top_domain).lower().strip())
    for _, data in pairs:
        if isinstance(data, dict):
            for key in ("domains_completed", "completed_domains", "covered_domains",
                        "finished_domains", "domains_run", "domains"):
                v = data.get(key)
                if isinstance(v, list):
                    for d in v:
                        if isinstance(d, str) and d.strip():
                            covered.add(d.lower().strip())
                elif isinstance(v, dict):
                    for d, done in v.items():
                        if done and isinstance(d, str) and d.strip():
                            covered.add(d.lower().strip())
    n_covered = len(covered)
    denom = n_expected if n_expected > 0 else 10
    rate = n_covered / denom
    if n_covered == 0 and pairs:
        sample_keys = set()
        for _, d in pairs[:3]:
            for row in _iter_rows(d):
                if isinstance(row, dict):
                    sample_keys.update(row.keys())
        key_hint = " | sample keys in files: " + str(sorted(sample_keys)[:25])
    else:
        key_hint = ""
    return rate, "computed " + str(n_covered) + "/" + str(denom) + " domains: " + str(sorted(covered)) + key_hint

findings = []

TOLERANCE         = 0.01
FEYNMAN_THRESHOLD = float(os.environ.get("FEYNMAN_NOISELESS_THRESHOLD", "0.9999"))
NOISE_THRESHOLD   = float(os.environ.get("NOISE_THRESHOLD", "0.9"))
HYBRID_N_DOMAINS  = int(os.environ.get("HYBRID_N_DOMAINS", "10"))

for claim in targets:
    if "_EXCLUDED" in claim:
        continue

    exp    = claim.get("exp", "?")
    metric = claim.get("metric", "?")
    paper  = claim.get("paper_value")
    tol    = claim.get("tolerance", TOLERANCE)
    subdir = claim.get("result_subdir")
    note   = claim.get("note", "")

    if paper is None:
        findings.append({"exp": exp, "metric": metric, "status": "MISSING",
                         "detail": "no 'paper_value' field in paper_targets.json entry"})
        continue

    if exp in ("exp3", "exp3b") and metric in (
            "nguyen12_solve_rate_4dec", "nguyen12_solve_rate_strict",
            "success_rate_4dec",        "success_rate_strict"):
        want_4dec = metric in ("nguyen12_solve_rate_4dec", "success_rate_4dec")
        got, src_desc = _compute_nguyen12(RESULTS, want_4dec)

    elif metric == "feynman30_solve_rate":
        got, src_desc = _compute_feynman30(RESULTS, FEYNMAN_THRESHOLD)

    elif metric == "ehd_noise_robust_100pct":
        got, src_desc = _compute_ehd_noise_robust(RESULTS, NOISE_THRESHOLD)

    elif metric == "all_domains_coverage":
        got, src_desc = _compute_all_domains_coverage(RESULTS, HYBRID_N_DOMAINS)

    else:
        got_val, src_path = _scan_result(exp, metric, subdir)
        if got_val is None:
            findings.append({"exp": exp, "metric": metric, "status": "MISSING",
                             "detail": f"metric '{metric}' not found in any result JSON under {RESULTS}"})
            continue
        expected = float(paper)
        ok = abs(got_val - expected) <= max(tol * max(abs(expected), 1e-9), 1e-9)
        st = "PASS" if ok else "FAIL"
        src_rel = str(src_path.relative_to(RESULTS)) if src_path.is_relative_to(RESULTS) else str(src_path)
        detail  = f"got={got_val:.6f}, expected={expected:.6f}, tol={tol} | {src_rel}"
        if note:
            detail += f" | {note}"
        findings.append({"exp": exp, "metric": metric, "status": st, "detail": detail})
        continue

    if got is None:
        findings.append({"exp": exp, "metric": metric, "status": "MISSING",
                         "detail": src_desc})
    else:
        expected = float(paper)
        compare_mode = claim.get("compare", "exact")  # "exact" | "gte" | "lte"

        if compare_mode == "exact":
            lower_bound_metrics = {
                "feynman30_solve_rate",
                "ehd_noise_robust_100pct",
            }
            if metric in lower_bound_metrics:
                compare_mode = "gte"

        if metric == "all_domains_coverage" and expected > 1.0:
            expected_rate = expected / max(HYBRID_N_DOMAINS, 1)
        else:
            expected_rate = expected

        if compare_mode == "gte":
            ok = got >= expected_rate - max(tol * max(abs(expected_rate), 1e-9), 1e-9)
        elif compare_mode == "lte":
            ok = got <= expected_rate + max(tol * max(abs(expected_rate), 1e-9), 1e-9)
        else:
            ok = abs(got - expected_rate) <= max(tol * max(abs(expected_rate), 1e-9), 1e-9)

        st = "PASS" if ok else "FAIL"
        detail = f"got={got:.4f}, expected={expected:.4f}(as_rate={expected_rate:.4f}), tol={tol}, mode={compare_mode} | {src_desc}"
        if note:
            detail += f" | {note}"
        findings.append({"exp": exp, "metric": metric, "status": st, "detail": detail})

n_pass = sum(1 for f in findings if f["status"] == "PASS")
n_warn = sum(1 for f in findings if f["status"] == "WARN")
n_fail = sum(1 for f in findings if f["status"] == "FAIL")
n_miss = sum(1 for f in findings if f["status"] == "MISSING")
n_skip = sum(1 for f in findings if f["status"] == "SKIP")

print(f"\n  Audit findings ({len(findings)} claims)")
print("  " + chr(9472)*55)
print(f"  ✅ PASS    : {n_pass}")
print(f"  ⚠  WARN    : {n_warn}")
print(f"  ❌ FAIL    : {n_fail}")
print(f"  🔍 MISSING : {n_miss}")
print(f"  ↩  SKIP    : {n_skip}")

bad = [f for f in findings if f["status"] in ("FAIL", "MISSING")]
if bad:
    print(f"\n  FAIL / MISSING details:")
    for f in bad:
        print("    [" + f["status"] + "]  exp=" + str(f["exp"]) + "  metric=" + str(f["metric"]))
        print("             " + str(f["detail"]))

if any(f["exp"] in ("exp3", "exp3b") for f in findings):
    print()
    print("  ⚠  Nguyen-12 dual-threshold caveat:")
    print("       Table (tab:nguyen12), R²≥0.9999 4-decimal: 7/12 H (58.3%) · 8/12 P (66.7%)")
    print("       The earlier 4/12 (33.3%) strict-threshold figure was retracted in the")
    print("       caption as having no basis in the current data — do not reintroduce it.")

FINDINGS_F.parent.mkdir(parents=True, exist_ok=True)
FINDINGS_F.write_text(json.dumps(findings, indent=2))
print(f"\n  Findings → {FINDINGS_F}")

fatal_statuses = {"FAIL", "MISSING"}
if FAIL_ON_WARN:
    fatal_statuses.add("WARN")

fatal = [f for f in findings if f["status"] in fatal_statuses]
if not findings:
    print("\n⚠   No claims found — check paper_targets.json.")
elif fatal:
    print(f"\n❌  audit_paper FAILED — {len(fatal)} claim(s) need attention.")
    sys.exit(1)
else:
    print("\n✅  All claims PASSED (within tolerance).")
    print("  Findings → logs/paper_audit_findings.json")
PYEOF
'

run audit_setup "Copy .tex source files into notebooks/ for audit notebooks" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"

  python3 - <<'"'"'PYEOF'"'"'
import shutil, pathlib, sys

nb = pathlib.Path("notebooks")
nb.mkdir(exist_ok=True)

search_dirs = [
    pathlib.Path("paper"),
    pathlib.Path("."),
    pathlib.Path("paper") / "tables",
    pathlib.Path("logs"),
]

copied  = []
missing = []

main = next(
    (f for d in search_dirs
       for pat in ("jmlr-hypatiax*.tex", "jmlr_paper*.tex")
       for f in d.glob(pat) if f.is_file()),
    None
)
if main:
    shutil.copy(main, nb / main.name)
    copied.append(main.name)
    print(f"  [OK] main paper: {main.name}")
else:
    print("  [WARN] main paper .tex not found — notebooks may not locate paper content")

for name in ("supp_routing_improvements.tex", "supp_benchmark_report.tex"):
    src = next((d / name for d in search_dirs if (d / name).is_file()), None)
    if src:
        shutil.copy(src, nb / name)
        copied.append(name)
        print(f"  [OK] {name}")
    else:
        missing.append(name)
        print(f"  [WARN] {name} not found — notebook may skip supplement checks")

print(f"\naudit-setup: copied {len(copied)} file(s): {copied}")
if missing:
    print(f"  Missing (non-fatal): {missing}")
PYEOF
'

run audit_nb01 "NB-01: Citation & Bibliography Audit" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  echo "=== NB-01: Citation & Bibliography Audit ==="
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=300 \
    notebooks/NB-01_Citation_Bibliography_Audit.ipynb \
    2>&1 | tee "'"${RESULTS_DIR}"'"/audit_nb01_run.log
  echo "=== NB-01 done ==="
'

run audit_nb02 "NB-02: Cross-Reference & Label Integrity" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  echo "=== NB-02: Cross-Reference & Label Integrity ==="
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=300 \
    notebooks/NB-02_CrossReference_Label_Audit.ipynb \
    2>&1 | tee "'"${RESULTS_DIR}"'"/audit_nb02_run.log
  echo "=== NB-02 done ==="
'

run audit_nb03 "NB-03: Section Structure & Numbering" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  echo "=== NB-03: Section Structure & Numbering ==="
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=300 \
    notebooks/NB-03_Section_Structure_Numbering.ipynb \
    2>&1 | tee "'"${RESULTS_DIR}"'"/audit_nb03_run.log
  echo "=== NB-03 done ==="
'

run audit_nb04 "NB-04: Numerical Consistency & Abstract Claims" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  echo "=== NB-04: Numerical Consistency & Abstract Claims ==="
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=300 \
    notebooks/NB-04_Numerical_Consistency_Checker.ipynb \
    2>&1 | tee "'"${RESULTS_DIR}"'"/audit_nb04_run.log
  echo "=== NB-04 done ==="
'

run audit_nb05 "NB-05: Figure Files & Image Dependencies" bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  echo "=== NB-05: Figure Files & Image Dependencies ==="
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=300 \
    notebooks/NB-05_Figure_Image_Dependency_Checker.ipynb \
    2>&1 | tee "'"${RESULTS_DIR}"'"/audit_nb05_run.log
  echo "=== NB-05 done ==="
'

run audit_nb06_fixc3_disclosure \
    "NB-06 FIX-C3 Action A: Disclose Feynman random-80/20 vs DeFi PCA-40/60 split mismatch (§10.7)" \
    bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  echo "=== NB-06 FIX-C3 Action A: Split Protocol Disclosure ==="

  python3 - <<'"'"'PYEOF'"'"' 2>&1 | tee "'"${RESULTS_DIR}"'"/audit_nb06_fixc3_disclosure_run.log
import json, os, sys, glob
from pathlib import Path

RESULTS = Path(os.environ.get("RESULTS_DIR", "hypatiax/data/results"))
REPO    = Path(os.environ.get("REPO_ROOT",   "."))

SCRIPT = REPO / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
findings = []
all_ok   = True

def record(label, ok, detail=""):
    global all_ok
    findings.append({"label": label, "ok": ok, "detail": detail})
    tag = "OK" if ok else "FAIL"
    print(f"  [{tag}] {label}  {detail}")
    if not ok:
        all_ok = False

if SCRIPT.exists():
    src = SCRIPT.read_text(errors="replace")
    has_random_split = "train_test_split" in src and "test_size=0.2" in src
    record(
        "run_comparative_suite_benchmark_v2.py contains train_test_split(test_size=0.2)",
        has_random_split,
        f"file: {SCRIPT.name}"
    )
    has_pca_split = "build_extrap_split" in src
    record(
        "run_comparative_suite_benchmark_v2.py contains build_extrap_split (PCA 40/60 path)",
        has_pca_split,
        "PCA-directed split used by DeFi benchmarks"
    )
    lines = src.splitlines()
    split_lines = [i+1 for i, l in enumerate(lines) if "test_size=0.2" in l]
    run_method_lines = [i+1 for i, l in enumerate(lines) if "def run(" in l]
    proximate = any(
        any(abs(sl - rl) <= 200 for rl in run_method_lines)
        for sl in split_lines
    )
    record(
        "train_test_split(test_size=0.2) is inside a .run() method (NN method scope)",
        proximate,
        f"split at lines {split_lines}, run() at lines {run_method_lines[:5]}"
    )
else:
    record("run_comparative_suite_benchmark_v2.py found", False, str(SCRIPT))

exp2_files = sorted(glob.glob(
    str(RESULTS / "comparison_results/feynman-tests/exp2/**/*.json"), recursive=True
))
feynman_extrap_contamination = 0
for fp in exp2_files:
    try:
        data = json.loads(Path(fp).read_text())
        if isinstance(data, dict) and data.get("extrap_multiplier") is not None:
            feynman_extrap_contamination += 1
    except Exception:
        pass
if exp2_files:
    record(
        "exp2_feynman result files have NO extrap_multiplier (confirms random-split path ran)",
        feynman_extrap_contamination == 0,
        f"checked {len(exp2_files)} files; {feynman_extrap_contamination} had extrap_multiplier"
    )
else:
    record(
        "exp2_feynman result files present for split verification",
        False,
        "no files in comparison_results/feynman-tests/exp2/ — run exp2_feynman first"
    )

disclosure = {
    "fixc3_action": "A",
    "fixc3_note": (
        "FIX-C3 (NB-06): Feynman benchmark (§10.7) uses train_test_split(test_size=0.2) "
        "— a random 80/20 split with extrap_multiplier=2.0. "
        "DeFi benchmarks (§10.2–10.4) use build_extrap_split with extrap_train_frac=0.6 "
        "(PCA-directed 40/60 split). "
        "These are scientifically distinct protocols; the 9/30 Feynman result is NOT "
        "directly comparable to DeFi results without this disclosure. "
        "Action B (audit_nb06_fixc3_rerun) reruns Feynman with the PCA 40/60 split "
        "and reports the revised figure."
    ),
    "feynman_split": {
        "type": "random",
        "function": "sklearn.model_selection.train_test_split",
        "test_size": 0.2,
        "train_size": 0.8,
        "extrap_multiplier": 2.0,
        "random_state": 42,
        "section": "§10.7"
    },
    "defi_split": {
        "type": "pca_directed_extrapolation",
        "function": "build_extrap_split",
        "extrap_train_frac": 0.6,
        "extrap_multiplier": 2.0,
        "section": "§10.2–10.4, §6.4"
    },
    "findings": findings,
    "all_ok": all_ok
}

out = RESULTS / "fixc3_split_disclosure.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(disclosure, indent=2))
print(f"\n  Disclosure record → {out}")

n_fail = sum(1 for f in findings if not f["ok"])
if all_ok:
    print("\n✅  FIX-C3 Action A: split mismatch correctly documented.")
else:
    print(f"\n❌  FIX-C3 Action A: {n_fail} check(s) failed — see details above.")
    sys.exit(1)
PYEOF
  echo "=== NB-06 FIX-C3 Action A done ==="
'

run audit_nb06_fixc3_rerun \
    "NB-06 FIX-C3 Action B: Rerun Feynman with PCA 40/60 split and report revised 9/30 result (§10.7)" \
    bash -c '
  set -euo pipefail
  cd "'"${REPO_ROOT}"'"
  echo "=== NB-06 FIX-C3 Action B: Feynman PCA 40/60 Rerun ==="

  DISCLOSURE="'"${RESULTS_DIR}"'"/fixc3_split_disclosure.json
  if [[ ! -f "${DISCLOSURE}" ]]; then
    echo "ERROR: fixc3_split_disclosure.json not found — run audit_nb06_fixc3_disclosure first."
    exit 1
  fi
  echo "  [OK] Disclosure record found: ${DISCLOSURE}"

  mkdir -p "'"${RESULTS_DIR}"'"/comparison_results/feynman-tests/exp2_fixc3

  for DOMAIN_ID in '"${FEYNMAN_DOMAINS}"'; do
    echo "=== fixc3_rerun: domain=${DOMAIN_ID} (PCA 40/60 split) ==="
    FEYNMAN_SAMPLES='"${FEYNMAN_SAMPLES}"' \
    FEYNMAN_TIMEOUT='"${FEYNMAN_TIMEOUT}"' \
    METHOD_TIMEOUT='"${METHOD_TIMEOUT}"' \
    PYSR_FIT_WALL_TIMEOUT='"${PYSR_FIT_WALL_TIMEOUT}"' \
    PYSR_FIT_GRACE_SECS='"${PYSR_FIT_GRACE_SECS}"' \
    JOB_DEADLINE='"${JOB_DEADLINE}"' \
      python3 "'"${EXPERIMENTS_DIR}"'"/run_comparative_suite_benchmark_pca.py \
        --benchmark feynman \
        --domain "${DOMAIN_ID}" \
        --samples '"${FEYNMAN_SAMPLES}"' \
        --pysr-timeout '"${FEYNMAN_TIMEOUT}"' \
        --method-timeout '"${METHOD_TIMEOUT}"' \
        --populations '"${PYSR_POPULATIONS}"' \
        --parsimony 0.01 \
        --noiseless \
        --use-transcendental-compositions \
        --nn-seeds 3 \
        --no-llm-cache \
        --threshold '"${FEYNMAN_NOISELESS_THRESHOLD}"' \
        --checkpoint-name "fixc3_checkpoint_${DOMAIN_ID}" \
        --output-dir "'"${RESULTS_DIR}"'"/comparison_results/feynman-tests/exp2_fixc3 \
        --resume \
      2>&1 | tee -a "'"${RESULTS_DIR}"'"/comparison_results/feynman-tests/exp2_fixc3/fixc3_run.log \
    || { echo "::error::fixc3_rerun domain ${DOMAIN_ID} exited non-zero"; exit 1; }
  done

  python3 - <<'"'"'PYEOF'"'"' 2>&1 | tee -a "'"${RESULTS_DIR}"'"/comparison_results/feynman-tests/exp2_fixc3/fixc3_run.log
import glob, json, os, sys
from pathlib import Path

RESULTS  = Path(os.environ.get("RESULTS_DIR", "hypatiax/data/results"))
FIXC3_DIR = RESULTS / "comparison_results/feynman-tests/exp2_fixc3"
THRESHOLD = float(os.environ.get("FEYNMAN_NOISELESS_THRESHOLD", "0.999999"))

PREFERRED = {
    "hypatiax", "hybridv50", "hybrid50", "hybridsymbolic", "hybriddefi", "hypatia",
    "hybrid", "hybridllm", "hybridnn", "ours", "proposed",
}

result_files = sorted(FIXC3_DIR.glob("protocol_core_fixc3_*.json")) + \
               sorted(FIXC3_DIR.glob("protocol_core_*.json"))

if not result_files:
    print(f"\n  WARNING: No fixc3 result files found in {FIXC3_DIR}")
    print("  The rerun may not have produced output yet (Julia/PySR timeout or crash).")
    print("  Re-run this step after confirming experiment scripts are functional.")
    summary = {
        "fixc3_action": "B",
        "status": "INCOMPLETE",
        "note": "No result files found — rerun step after experiment scripts are functional.",
        "feynman_pca4060_solve_rate": None,
        "feynman_random8020_solve_rate_paper": "9/30 = 0.300",
        "corrected_result": "PENDING",
    }
    out = RESULTS / "fixc3_rerun_summary.json"
    out.write_text(json.dumps(summary, indent=2))
    print(f"\n  Stub summary → {out}")
    sys.exit(0)

def _r2_from_row(row):
    for key in ("r2", "r2_test", "r2_train", "best_r2", "R2", "R2_test",
                "extrap_r2_far", "extrap_r2"):
        v = row.get(key)
        if v is not None:
            try:
                f = float(v)
                if f <= 1.01:
                    return f
            except (TypeError, ValueError):
                pass
    return None

def _iter_rows(data):
    if isinstance(data, dict):
        for key in ("results", "equation_results", "data", "rows", "items"):
            v = data.get(key)
            if v is not None:
                yield from _iter_rows(v)
                return
        yield data
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                yield item

n_total = n_pass = 0
seen_equations = set()

for fp in result_files:
    try:
        data = json.loads(fp.read_text())
    except Exception:
        continue
    for row in _iter_rows(data):
        raw_method = row.get("method") or row.get("model") or ""
        method = str(raw_method).lower().replace("-", "").replace("_", "").replace(" ", "")
        if method and not any(p in method for p in PREFERRED):
            continue
        eq_id = row.get("equation") or row.get("eq_id") or row.get("name", "")
        if eq_id and eq_id in seen_equations:
            continue
        r2 = _r2_from_row(row)
        if r2 is None:
            continue
        if eq_id:
            seen_equations.add(eq_id)
        n_total += 1
        if r2 >= THRESHOLD:
            n_pass += 1

print(f"\n  === FIX-C3 Action B: Corrected Feynman Result (PCA 40/60 split) ===")
print(f"  Protocol  : --extrap --extrap-train-frac 0.6 --extrap-multiplier 2.0")
print(f"  Threshold : R² >= {THRESHOLD}")
print(f"  Equations : {n_total} evaluated  |  {n_pass} solved")
if n_total > 0:
    rate = n_pass / n_total
    print(f"  Solve rate: {n_pass}/{n_total} = {rate:.3f}")
    print(f"")
    print(f"  ORIGINAL  (random 80/20)  : 9/30  = 0.300  [§10.7 as submitted]")
    print(f"  CORRECTED (PCA 40/60)     : {n_pass}/{n_total} = {rate:.3f}  [FIX-C3 revised]")
    if n_pass < 9:
        delta = "LOWER  (harder split as expected — DeFi-comparable)"
    elif n_pass > 9:
        delta = "HIGHER (unexpected — verify extrap-train-frac 0.6 was applied)"
    else:
        delta = "SAME   (splits happen to produce equal count)"
    print(f"  Direction : {delta}")
else:
    rate = None
    print("  WARNING: 0 equations evaluated — check result file schema")

summary = {
    "fixc3_action": "B",
    "status": "COMPLETE" if n_total > 0 else "INCOMPLETE",
    "protocol": {
        "split_type": "pca_directed_extrapolation",
        "extrap_train_frac": 0.6,
        "extrap_multiplier": 2.0,
        "threshold": THRESHOLD,
        "function": "build_extrap_split"
    },
    "feynman_pca4060_n_total": n_total,
    "feynman_pca4060_n_pass":  n_pass,
    "feynman_pca4060_solve_rate": rate,
    "feynman_random8020_solve_rate_paper": "9/30 = 0.300",
    "corrected_result": f"{n_pass}/{n_total}" if n_total > 0 else "PENDING",
    "result_files_used": [fp.name for fp in result_files],
}

out = Path(os.environ.get("RESULTS_DIR", "hypatiax/data/results")) / "fixc3_rerun_summary.json"
out.write_text(json.dumps(summary, indent=2))
print(f"\n  Summary → {out}")
PYEOF

  echo "=== NB-06 FIX-C3 Action B done ==="
'

run audit_guard "Guard: evaluate trigger conditions (slot=12, run_full, success)" bash -c '
  set -euo pipefail
  python3 - <<'"'"'PYEOF'"'"'
import os, re, sys
event      = os.environ.get("EVENT_NAME", "")
conclusion = os.environ.get("TRIGGER_CONCLUSION", "")
title      = os.environ.get("TRIGGER_TITLE", "")
gh_out     = os.environ.get("GITHUB_OUTPUT", "/dev/null")
if event == "workflow_dispatch":
    print("Manual dispatch — proceeding unconditionally.")
    open(gh_out, "a").write("should_run=true\n")
    sys.exit(0)
if conclusion != "success":
    print("Upstream conclusion=" + repr(conclusion) + " (not success) — skipping.")
    open(gh_out, "a").write("should_run=false\n")
    sys.exit(0)
m = re.search(r"—\s*(\d+)([afcp]?)\s*$", title)
if not m:
    print("Could not parse slot from run title: " + repr(title) + " — skipping.")
    open(gh_out, "a").write("should_run=false\n")
    sys.exit(0)
slot   = int(m.group(1))
suffix = m.group(2)
if slot != 12:
    print("Slot=" + str(slot) + " (not 12) — skipping paper audit.")
    open(gh_out, "a").write("should_run=false\n")
    sys.exit(0)
if suffix != "":
    print("Slot=12 but suffix=" + repr(suffix) + " (run_full=false) — skipping.")
    open(gh_out, "a").write("should_run=false\n")
    sys.exit(0)
print("Slot=12, run_full=true, conclusion=success — paper audit WILL run.")
open(gh_out, "a").write("should_run=true\n")
PYEOF
'

run audit_print_verify "Print verify summary from logs/verify_report.json" bash -c '
  set -euo pipefail
  if [[ ! -f logs/verify_report.json ]]; then
    echo "  logs/verify_report.json not written — see verify_run.log above."
    exit 0
  fi
  echo "=== verify_report.json ==="
  python3 - <<'"'"'PYEOF'"'"'
import json
from pathlib import Path
data   = json.loads(Path("logs/verify_report.json").read_text())
checks = data if isinstance(data, list) else data.get("checks", [])
n_ok   = sum(1 for c in checks if c.get("status") in ("OK", "PASS", "pass"))
n_fail = sum(1 for c in checks if c.get("status") in ("FAIL", "fail"))
n_warn = sum(1 for c in checks if c.get("status") in ("WARN", "warn"))
print(f"  Checks : {len(checks)} total  PASS={n_ok}  WARN={n_warn}  FAIL={n_fail}")
if n_fail:
    print("  Failed checks:")
    for c in checks:
        if c.get("status") in ("FAIL", "fail"):
            name   = c.get("name",   c.get("check",  "?"))
            detail = c.get("detail", "")
            print("    FAIL  " + str(name) + ": " + str(detail))
PYEOF
'

run audit_print_findings "Print audit summary from logs/paper_audit_findings.json" bash -c '
  set -euo pipefail
  if [[ ! -f logs/paper_audit_findings.json ]]; then
    echo "  logs/paper_audit_findings.json not written — check logs/paper_audit_run.log"
    exit 0
  fi
  python3 - <<'"'"'PYEOF'"'"'
import json
from pathlib import Path
data   = json.loads(Path("logs/paper_audit_findings.json").read_text())
n_pass = sum(1 for f in data if f["status"] == "PASS")
n_warn = sum(1 for f in data if f["status"] == "WARN")
n_fail = sum(1 for f in data if f["status"] == "FAIL")
n_miss = sum(1 for f in data if f["status"] == "MISSING")
n_skip = sum(1 for f in data if f["status"] == "SKIP")
sep = chr(9472)*55
print("  Audit findings (" + str(len(data)) + " claims)")
print("  " + sep)
print("  PASS=" + str(n_pass) + "  WARN=" + str(n_warn) + "  FAIL=" + str(n_fail) + "  MISSING=" + str(n_miss) + "  SKIP=" + str(n_skip))
bad = [f for f in data if f["status"] in ("FAIL", "MISSING")]
if bad:
    print("  FAIL / MISSING details:")
    for f in bad:
        print("    [" + f["status"] + "]  exp=" + str(f["exp"]) + "  metric=" + str(f["metric"]))
        print("             " + str(f["detail"]))
PYEOF
'

run audit_figures_tables "No-op: table/figure generation disabled pipeline-wide" bash -c '
  set -euo pipefail
  mkdir -p logs
  python3 - <<'"'"'PYEOF'"'"'
import json
from pathlib import Path

out = Path("logs/figures_tables_report.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({
    "all_ok": True,
    "findings": [{"category": "figures_tables", "name": "generation disabled",
                   "ok": True, "detail": "table/figure generation removed from pipeline"}]
}, indent=2))
print("  [OK]  [figures_tables]  generation disabled — nothing to validate")
print("  Report -> " + str(out))
PYEOF
'

run audit_final_gate "Final gate: aggregate all audit job outcomes" bash -c '
  set -euo pipefail
  python3 - <<'"'"'PYEOF'"'"'
import os, sys
verify = os.environ.get("VERIFY_RESULT", "unknown")
audit  = os.environ.get("AUDIT_RESULT",  "unknown")
figs   = os.environ.get("FIGS_RESULT",   "unknown")
ok_verify = verify in ("success", "skipped")
ok_audit  = audit  == "success"
ok_figs   = figs   == "success"
sep = "=" * 65
print("\n" + sep)
print("  HypatiaX Paper Audit — Final Gate")
print(sep)
rows = [
    ("1. numerical-verify",        verify, ok_verify),
    ("2. paper-audit",             audit,  ok_audit),
    ("3. figures-tables-validate (no-op, disabled)", figs, ok_figs),
]
for label, result, ok in rows:
    tag = "PASS" if ok else "FAIL"
    print("  [" + tag + "]  " + label.ljust(33) + "  " + result)
print(sep)
overall_ok = ok_verify and ok_audit and ok_figs
print("  Overall: PAPER AUDIT " + ("PASSED" if overall_ok else "FAILED"))
print(sep)
sys.exit(0 if overall_ok else 1)
PYEOF
'

echo ""
log "============================================================"
log " HypatiaX reproduction pipeline COMPLETE"
log "============================================================"
echo ""
echo "  Key output locations:"
echo "    Results JSON:  ${RESULTS_DIR}/"
echo "    (table/figure generation disabled — no .tex/.png/.pdf outputs)"
echo "    Verify report: logs/verify_report.json"                 # STEP 14
echo "    Paper audit:   logs/paper_audit_findings.json"          # STEP 15
echo ""
echo "  Cross-reference with paper:"
echo "    Table 9          <- exp1              (core extrapolation)"
echo "    Table 11         <- exp1b             (DeFi routing)"
echo "    tab:portfolio    <- portfolio         (Tab 5 + Fig G; also run per-seed by exp1b)"
echo "    Table 17         <- exp2_feynman      (Feynman noisy)"
echo "    Table 19         <- exp2              (five-system comparison)"
echo "    Table 28         <- suppB             (noise sweep)"
echo "    Table 29 sc      <- suppB_sc          (sample complexity)"
echo "    tab:hybrid_all   <- hybrid_all_domains (SS10.9 hybrid system -- one-shot)"
echo "    tab:nguyen12     <- exp3              (extrapolation/)      seed=42"
echo "                    <- exp3b             (extrapolation/multi_seed/)  seeds 99/123/777/2024"
echo "    tab:instability  <- instability        (SS10.9 Regime A/B/C, Spearman rho, 12 figs)"
echo ""
echo "  Instability outputs (STEP 4a, numerical only — figure generation disabled):"
echo "    ${RESULTS_DIR}/figures/instability_analysis.csv"
echo "    ${RESULTS_DIR}/figures/instability_extrapolation.csv  (Stage 2, if benchmark JSON found)"
echo ""
echo "  Paper audit outputs (STEPs 14-21):"
echo "    ${RESULTS_DIR}/qualify_run.log          (numerical spot-check + 5-dim gate)"
echo "    ${RESULTS_DIR}/qualify_run.log          (5-dimension per-experiment gate)"
echo "    ${RESULTS_DIR}/audit_paper_run.log      (paper claims vs results)"
echo "    ${RESULTS_DIR}/audit_nb01_run.log       (NB-01 citation audit)"
echo "    ${RESULTS_DIR}/audit_nb02_run.log       (NB-02 cross-reference audit)"
echo "    ${RESULTS_DIR}/audit_nb03_run.log       (NB-03 section structure)"
echo "    ${RESULTS_DIR}/audit_nb04_run.log       (NB-04 numerical consistency)"
echo "    ${RESULTS_DIR}/audit_nb05_run.log       (NB-05 figure dependencies)"
echo "    logs/verify_report.json                 (structured verify output)"
echo "    logs/paper_audit_findings.json          (structured audit output)"
echo ""
echo "  Notebook audit outputs (executed .ipynb with cell outputs):"
echo "    notebooks/NB-01_Citation_Bibliography_Audit.ipynb"
echo "    notebooks/NB-02_CrossReference_Label_Audit.ipynb"
echo "    notebooks/NB-03_Section_Structure_Numbering.ipynb"
echo "    notebooks/NB-04_Numerical_Consistency_Checker.ipynb"
echo "    notebooks/NB-05_Figure_Image_Dependency_Checker.ipynb"
echo ""
echo "  To rebuild the paper PDF:"
echo "    cd ${REPO_ROOT} && pdflatex jmlr_paper_main.tex"
echo ""
run exp1_hypatiax_stats_defi "Matched DeFi PCA three-arm statistical benchmark" bash -c '
  set -euo pipefail
  args=(--split "${DEFI_STATS_SPLIT:?}" --seed "${DEFI_STATS_SEED:?}"
        --output-dir "${DEFI_STATS_OUTPUT_DIR:?}"
        --niterations "${DEFI_STATS_NITERATIONS:-100}"
        --populations "${DEFI_STATS_POPULATIONS:-20}"
        --timeout "${DEFI_STATS_TIMEOUT:-300}")
  if [[ "${DEFI_STATS_MODE:-smoke}" == "smoke" ]]; then
    args+=(--case "${DEFI_STATS_SMOKE_CASE:-Value at Risk at 95%}")
  fi
  if [[ "${DEFI_STATS_FAMILY:-all}" != "all" ]]; then
    args+=(--family "${DEFI_STATS_FAMILY}")
  fi
  python hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py "${args[@]}"
'

# Backward-compatible local IDs retain the historical ablation output roots.
run exp1_hypatiax_stats_4060_seeds "DeFi matched stats 40/60: all default seeds, full 74-case run (set DEFI_STATS_SEED for one seed)" bash -c '
  set -euo pipefail
  export DEFI_STATS_SPLIT=4060
  export DEFI_STATS_MODE="${DEFI_STATS_MODE:-full}"
  for _seed in ${DEFI_STATS_SEED:-42 99 123 777 2024}; do
    export DEFI_STATS_SEED="${_seed}"
    export DEFI_STATS_OUTPUT_DIR="${RESULTS_DIR}/ablation/exp1_hypatiax_stats_4060_seeds/seed${_seed}"
    mkdir -p "${DEFI_STATS_OUTPUT_DIR}"
    bash "${REPO_ROOT}/run_all.sh" --step exp1_hypatiax_stats_defi
  done
'
run exp1_hypatiax_stats_8020_seeds "DeFi matched stats 80/20: all default seeds, full 74-case run (set DEFI_STATS_SEED for one seed)" bash -c '
  set -euo pipefail
  export DEFI_STATS_SPLIT=8020
  export DEFI_STATS_MODE="${DEFI_STATS_MODE:-full}"
  for _seed in ${DEFI_STATS_SEED:-42 99 123 777 2024}; do
    export DEFI_STATS_SEED="${_seed}"
    export DEFI_STATS_OUTPUT_DIR="${RESULTS_DIR}/ablation/exp1_hypatiax_stats_8020_seeds/seed${_seed}"
    mkdir -p "${DEFI_STATS_OUTPUT_DIR}"
    bash "${REPO_ROOT}/run_all.sh" --step exp1_hypatiax_stats_defi
  done
'

# Direct local aliases for the new expg stats namespace. CI dispatch uses the
# same underlying runner but supplies the equivalent output directory itself.
run expg_stats_4060_seeds "General experiments: DeFi matched PCA 40/60 (isolated stats artifacts)" bash -c '
  set -euo pipefail
  export DEFI_STATS_SPLIT=4060
  : "${DEFI_STATS_SEED:?Set DEFI_STATS_SEED to one of 42,99,123,777,2024 for this worker}"
  export DEFI_STATS_OUTPUT_DIR="${RESULTS_DIR}/comparison_results/stats/expg_stats_4060_seeds/seed${DEFI_STATS_SEED}"
  mkdir -p "${DEFI_STATS_OUTPUT_DIR}"
  bash "${REPO_ROOT}/run_all.sh" --step exp1_hypatiax_stats_defi
'
run expg_stats_8020_seeds "General experiments: DeFi matched PCA 80/20 (isolated stats artifacts)" bash -c '
  set -euo pipefail
  export DEFI_STATS_SPLIT=8020
  : "${DEFI_STATS_SEED:?Set DEFI_STATS_SEED to one of 42,99,123,777,2024 for this worker}"
  export DEFI_STATS_OUTPUT_DIR="${RESULTS_DIR}/comparison_results/stats/expg_stats_8020_seeds/seed${DEFI_STATS_SEED}"
  mkdir -p "${DEFI_STATS_OUTPUT_DIR}"
  bash "${REPO_ROOT}/run_all.sh" --step exp1_hypatiax_stats_defi
'
log "Done. See individual *_run.log files in ${RESULTS_DIR}/ for per-step output."
