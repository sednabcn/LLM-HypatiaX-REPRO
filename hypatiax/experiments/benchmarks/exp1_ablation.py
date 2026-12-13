"""
HypatiaX — Experiment 1: LLM Ablation  (§10.6 Core-15)
========================================================
PySR-only vs HypatiaX (HybridDiscoverySystem v5.1) on Core-15.

Paper sections : §10.6 (ablation), §10.9 (instability)
Engine         : hybrid_system_v50_2.py (v5.1)
Output files   : exp1_ablation_results[_seedN].json
                 exp1_ablation_table[_seedN].tex
                 exp1_rf01_mannwhitney[_seedN].json
                 exp1_rf01_significant[_seedN].tex
                 exp1_rf01_subdomain[_seedN].tex
                 exp1_instability_stats[_seedN].json
                 instability_extrapolation_v2[_seedN].csv
                 provenance_map_exp1[_seedN].json

Fixes applied vs original hypatiax_exp1_ablation.ipynb
-------------------------------------------------------
FIX-POP       : populations=30 (was 2 — inflated speedup)
FIX-WIRE      : hypatia → HybridDiscoverySystem v5.1 (was raw PySR + manual warm-start)
FIX-KEY       : checkpoint keyed on eq_id int (survives equation renames)
FIX-APIKEY    : Kaggle Secrets / env var (no hardcoded sk-ant key)
FIX-WALLCLOCK : per-condition wall-clocks; hypatia = 3×PYSR_TIMEOUT+300,
                pysr_only = PYSR_TIMEOUT+300 (shared cap fired inside Julia retry 2)
FIX-A         : RMSE in original units via HybridDiscoverySystem.discover()
FIX-B         : formula/expression/final_formula key aliases resolved in v5.1
FIX-C         : deterministic PySR (allow_nondeterministic=False)
FIX-D         : extreme-scale log-transform active inside discover()
FIX-POW       : auto pow for non-negative X active inside discover()
FIX-SEED      : env-driven seed (PYSR_SEED → NN_SEED → 42); output files namespaced
FIX-RESTORE   : VariableNameSanitizer.restore() uses longest-first sorted keys
                (prevents partial substitutions, e.g. var_N1 → N1 before var_N → N)
"""

# =============================================================================
# §0 · Standard library imports
# =============================================================================

import csv
import importlib.util as _ilu
import inspect
import json
try:
    from hypatiax.core.json_strict import strict_json as json  # strict JSON: non-finite floats -> null
except ImportError:  # run as a bare script, package not on sys.path
    import pathlib as _pl, sys as _sys
    for _up in _pl.Path(__file__).resolve().parents:
        if (_up / "hypatiax" / "core" / "json_strict.py").is_file():
            _sys.path.insert(0, str(_up))
            break
    from hypatiax.core.json_strict import strict_json as json  # strict JSON: non-finite floats -> null
import os
import hashlib
import subprocess
import pathlib as _pl
import random
import re
import signal
import sys
import time
import traceback
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.model_selection import train_test_split
from hypatiax.tools.utils.pca_split_utils import pca_directed_split

from hypatiax.experiments.benchmarks.exp1_ablation_contracts import (
    audit_core15_expression,
    build_core15_discovery_problem,
    formula_pathology_reasons,
    build_integrated_protocol_events,
    build_core15_reproducibility_manifest,
    core15_llm_execution_controls,
    validate_core15_reproducibility_manifest,
    validate_archived_core15_reproducibility_manifest,
    scientific_audit_readiness,
)
from hypatiax.experiments.benchmarks.core15_matrix_worker import write_worker_completion_marker


# =============================================================================
# §1 · Reproducibility & API key
# =============================================================================

_GLOBAL_SEED = int(os.environ.get("PYSR_SEED", os.environ.get("NN_SEED", 42)))
random.seed(_GLOBAL_SEED)
np.random.seed(_GLOBAL_SEED)
os.environ["PYTHONHASHSEED"] = str(_GLOBAL_SEED)

# API key: GITHUB Secrets → environment variable (no hardcoded keys)

if os.environ.get("ANTHROPIC_API_KEY", "").startswith("sk-"):
        print("✅ API key found in environment")
else:
        print("⚠️  ANTHROPIC_API_KEY not set — LLM proposal step will be skipped")

# =============================================================================
# §2 · Output paths
#
# CI layout (ci_experiment.yml):
#   OUT_BASE      = hypatiax/data/results          (workflow-level env)
#   RESULT_SUBDIR = ablation/exp1_ablation         (set in meta step)
#   RESULTS_DIR   = ${OUT_BASE}/${RESULT_SUBDIR}   (worker env var)
#
# The script writes everything under RESULTS_DIR when that env var is set,
# falling back to the local working directory for direct / Kaggle runs.
#
# Seed-namespacing: seed=42 keeps canonical names; other seeds append _seedN
# so multi-seed runs (exp1b style) never overwrite each other.
# =============================================================================

_HERE      = Path().resolve()
# RESULTS_DIR is injected by the CI worker step; fall back to cwd.
_RESULTS_DIR_ENV = os.environ.get("RESULTS_DIR", "")
OUTPUT_DIR = Path(_RESULTS_DIR_ENV) if _RESULTS_DIR_ENV else _HERE
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# CI sets EXP1_ABLATION_SEED_IN_DIR=1 and a per-seed result dir (ablation/exp1_ablation_seed<N>): the seed is then
# in the directory name, so files keep canonical names (the workflow's preserve/merge steps key on them).
_seed_suffix = ("" if os.environ.get("EXP1_ABLATION_SEED_IN_DIR") == "1"
                else (f"_seed{_GLOBAL_SEED}" if _GLOBAL_SEED != 42 else ""))
RESULTS_PATH = OUTPUT_DIR / f"exp1_ablation_results{_seed_suffix}.json"
CKPT_PATH    = Path(os.environ["EXP1_ABLATION_CHECKPOINT"]) if os.environ.get("EXP1_ABLATION_CHECKPOINT") else OUTPUT_DIR / f"exp1_ablation_checkpoint{_seed_suffix}.json"
TEX_PATH     = OUTPUT_DIR / f"exp1_ablation_table{_seed_suffix}.tex"
RF01_JSON    = OUTPUT_DIR / f"exp1_rf01_mannwhitney{_seed_suffix}.json"
RF01_SIGTEX  = OUTPUT_DIR / f"exp1_rf01_significant{_seed_suffix}.tex"
RF01_SUBDTEX = OUTPUT_DIR / f"exp1_rf01_subdomain{_seed_suffix}.tex"
INSTAB_STATS = OUTPUT_DIR / f"exp1_instability_stats{_seed_suffix}.json"
INSTAB_CSV   = OUTPUT_DIR / f"instability_extrapolation_v2{_seed_suffix}.csv"
PROV_PATH    = OUTPUT_DIR / f"provenance_map_exp1{_seed_suffix}.json"

# =============================================================================
# §3 · Run-time parameters
# =============================================================================

# FIX-POP: paper-quality default is populations=30, not 2.
POPULATIONS        = int(os.environ.get("POPULATIONS",    os.environ.get("PYSR_POPULATIONS", "30")))
NITERATIONS        = int(os.environ.get("N_ITERATIONS",   os.environ.get("PYSR_NITERATIONS", "1000")))
PYSR_TIMEOUT_SECS  = int(os.environ.get("PYSR_TIMEOUT",   "1100"))
# METHOD_TIMEOUT is the per-method budget; do not cap it to 300 (previous bug).
_TIMEOUT_ENV       = os.environ.get("METHOD_TIMEOUT") or os.environ.get("PYSR_TIMEOUT", "900")
TIMEOUT_SECS       = int(_TIMEOUT_ENV)
SEED               = _GLOBAL_SEED
# Split protocol is an explicit experimental condition; defaults preserve random 80/20.
EXP1_SPLIT_METHOD = os.environ.get("EXP1_SPLIT_METHOD", "random").strip().lower()
try:
    EXP1_TEST_SIZE = float(os.environ.get("EXP1_TEST_SIZE", "0.2"))
except ValueError as exc:
    raise ValueError("EXP1_TEST_SIZE must be 0.2 or 0.6") from exc
if EXP1_SPLIT_METHOD not in ("random", "pca"):
    raise ValueError(f"EXP1_SPLIT_METHOD must be 'random' or 'pca'; got {EXP1_SPLIT_METHOD!r}")
if EXP1_TEST_SIZE not in (0.2, 0.6):
    raise ValueError(f"EXP1_TEST_SIZE must be 0.2 or 0.6; got {EXP1_TEST_SIZE!r}")
EXP1_SPLIT_LABEL = f"{EXP1_SPLIT_METHOD}_{int(round((1.0-EXP1_TEST_SIZE)*100))}{int(round(EXP1_TEST_SIZE*100))}"
CONDITIONS         = ["pysr_only", "hypatia"] + (
    ["hypatia_nollm"] if os.environ.get("HYPATIAX_NOLLM_ARM") == "1" else [])
_ALL_CONDITIONS = list(CONDITIONS)
_CORE15_ARM_WORKER = None
if os.environ.get("CORE15_ARM_WORKER") == "1":
    _CORE15_ARM_WORKER = os.environ.get("CORE15_ARM", "").strip()
    if _CORE15_ARM_WORKER not in ("pysr_only", "hypatia", "hypatia_nollm"):
        raise ValueError("CORE15_ARM_WORKER=1 requires CORE15_ARM to name one supported Core-15 arm")
    if _CORE15_ARM_WORKER not in _ALL_CONDITIONS:
        raise ValueError(f"CORE15_ARM={_CORE15_ARM_WORKER!r} is not enabled by the current arm configuration")
    ACTIVE_CONDITIONS = [_CORE15_ARM_WORKER]
else:
    ACTIVE_CONDITIONS = list(CONDITIONS)
MODEL_STRING       = os.environ.get("LLM_MODEL", "claude-sonnet-4-6")
# Core-15 protocol: read the shared runner setting, then fail closed if it drifts.
LLM_TEMPERATURE    = float(os.environ.get("LLM_TEMPERATURE", "0.25"))
if not np.isfinite(LLM_TEMPERATURE) or LLM_TEMPERATURE != 0.25:
    raise ValueError(
        f"Core-15 requires LLM_TEMPERATURE=0.25; got {LLM_TEMPERATURE!r}"
    )

# FIX-WALLCLOCK: per-condition wall-clocks.
# hypatia runs _HYPATIA_MAX_RETRIES × PySR attempts — shared cap fired inside
# Julia during attempt 2 (only ~551 s remained after attempt 1 used ~1149 s).
_HYPATIA_MAX_RETRIES = int(os.environ.get("HYPATIA_MAX_RETRIES", "3"))
_POST_PROC_BUDGET    = int(os.environ.get("PYSR_POST_PROC_BUDGET", "300"))
HYPATIA_WALL_CLOCK   = _HYPATIA_MAX_RETRIES * PYSR_TIMEOUT_SECS + _POST_PROC_BUDGET
PYSR_ONLY_WALL_CLOCK = PYSR_TIMEOUT_SECS + _POST_PROC_BUDGET
EQUATION_WALL_CLOCK_TIMEOUT = HYPATIA_WALL_CLOCK  # backward-compat alias

# =============================================================================
# §3b · Search profile (Physics shard hardening)
# =============================================================================
# "baseline"      : historical behaviour, unchanged.
# "physics_boost" : a larger gated-candidate pool for the three Physics laws only
#                   (Kinetic Energy, Gravitational Force, Ideal Gas Law).
# Levers are search-budget / candidate-generation only. No gate is relaxed, no
# held-out value reaches the selector, and the analytic fallback stays disabled.
# The profile and every override actually applied are written to each hypatia row
# and to provenance_map_exp1*.json; gather_ablation_seeds.py requires all five
# seeds to carry the same profile, so old and new runs cannot be aggregated together.
SEARCH_PROFILE = os.environ.get("HYPATIAX_SEARCH_PROFILE", "baseline").strip().lower()
if SEARCH_PROFILE not in ("baseline", "physics_boost", "arrhenius_fold_search_v1"):
    raise ValueError(
        f"HYPATIAX_SEARCH_PROFILE must be 'baseline' or 'physics_boost'; got {SEARCH_PROFILE!r}"
    )

_PHYSICS_BOOST_EQS = ("Kinetic Energy", "Gravitational Force", "Ideal Gas Law")
_ARRHENIUS_SEARCH_EQS = ("Arrhenius",)
_PHYSICS_BOOST = {
    # more independent PySR attempts per equation (each retry uses engine seed + attempt)
    "hypatia_max_retries": int(os.environ.get("PHYSICS_BOOST_RETRIES", "5")),
    # more LLM-proposed structures entering the same gated pool (ignored by hypatia_nollm)
    "llm_n_candidates": int(os.environ.get("PHYSICS_BOOST_LLM_CANDIDATES", "5")),
    # engine-side search-configuration selection on training-only folds. Off by default:
    # enable (PHYSICS_BOOST_SELECT_CONFIG=1) only after confirming in the engine what it launches.
    "select_search_configuration": os.environ.get("PHYSICS_BOOST_SELECT_CONFIG", "0") == "1",
}


_ARRHENIUS_FOLD_SEARCH = {
    # Existing PySR configuration sweep is selected using inner folds from
    # the outer training partition. Candidate admission still uses the
    # unchanged reciprocal-temperature physical validator.
    "hypatia_max_retries": 5,
    "llm_n_candidates": 5,
    "select_search_configuration": True,
}


def search_overrides_for(eq_name: str) -> dict:
    """Hypatia-arm overrides; baseline remains the historical configuration."""
    if SEARCH_PROFILE == "physics_boost" and eq_name in _PHYSICS_BOOST_EQS:
        return dict(_PHYSICS_BOOST)
    if SEARCH_PROFILE == "arrhenius_fold_search_v1" and eq_name in _ARRHENIUS_SEARCH_EQS:
        return dict(_ARRHENIUS_FOLD_SEARCH)
    return {}


# Display-only descriptive names for the diagnostic. They are NOT sent to the engine
# (hybrid_metadata["variable_descriptions"] is untouched, so the LLM prompt is unchanged).
_VARIABLE_LABELS = {
    "Kinetic Energy":      {"m": "Mass", "v": "Velocity"},
    "Gravitational Force": {"m1": "Mass1", "m2": "Mass2", "r": "Distance"},
    "Ideal Gas Law":       {"n": "Moles", "T": "Temp", "V": "Volume"},
}


class _NoCredibleCandidate(Exception):
    """The engine returned no gated candidate (formula 'N/A'). Not a code fault."""


def variable_leverage_report(name, var_names, X, y, min_r2_cost=0.05, original_names=None):
    """Read-only diagnostic: how much does each variable matter for the fit?

    Log-log OLS (exact for power laws). A variable whose removal costs < min_r2_cost of R2
    is a low-influence variable: parsimony pressure tends to leave it out of the fitted
    equation, and a gate that requires it then rejects the candidate. Uses training data only.
    """
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float).reshape(-1)
    out = {"equation": name, "space": "log-log OLS", "variables": {}, "low_influence_variables": []}
    if (X.ndim != 2 or X.shape[1] != len(var_names) or len(y) != len(X)
            or not (np.all(X > 0) and np.all(y > 0))):
        out["note"] = "skipped: needs strictly positive X and y"
        return out
    L, ly = np.log(X), np.log(y)
    tot = float(np.sum((ly - ly.mean()) ** 2))

    def _r2(cols):
        A = np.column_stack([np.ones(len(L))] + [L[:, j] for j in cols])
        coef, *_ = np.linalg.lstsq(A, ly, rcond=None)
        return 1.0 - float(np.sum((ly - A @ coef) ** 2)) / tot if tot > 0 else float("nan")

    cols = list(range(len(var_names)))
    orig = list(original_names) if original_names is not None else list(var_names)
    labels = _VARIABLE_LABELS.get(name, {})
    out["r2_full"] = _r2(cols)
    for j, v in enumerate(var_names):
        label = labels.get(orig[j], orig[j])          # e.g. "T" -> "Temp"
        drop = _r2([k for k in cols if k != j])
        delta = out["r2_full"] - drop
        out["variables"][v] = {
            "label": label,
            "symbol": orig[j],
            "ln_range": float(L[:, j].max() - L[:, j].min()),
            "r2_without": float(drop),
            "r2_cost_of_removal": float(delta),
        }
        if delta < min_r2_cost:
            out["low_influence_variables"].append(label)
    print(f"  [diag] {name}: log-log R2(all vars)={out['r2_full']:.4f}  "
          + "  ".join(f"{d['label']}({d['symbol']}):-{d['r2_cost_of_removal']:.3f}"
                      for d in out["variables"].values())
          + (f"  ⚠ low-influence (likely omitted by the search): {out['low_influence_variables']}"
             if out["low_influence_variables"] else ""))
    return out

_seed_source = (
    "PYSR_SEED"  if os.environ.get("PYSR_SEED")  else
    "NN_SEED"    if os.environ.get("NN_SEED")     else
    "default"
)
print(f"populations : {POPULATIONS}  (paper-quality, FIX-POP)")
print(f"niterations : {NITERATIONS}")
print(f"timeout_s   : METHOD_TIMEOUT={TIMEOUT_SECS}s  PYSR_TIMEOUT={PYSR_TIMEOUT_SECS}s")
print(f"wall-clock  : hypatia={HYPATIA_WALL_CLOCK}s  pysr_only={PYSR_ONLY_WALL_CLOCK}s  (FIX-WALLCLOCK)")
print(f"seed        : {SEED}  (source: {_seed_source})")
print("✅ Parameters ready")

# =============================================================================
# §4 · HybridDiscoverySystem import (v5.1)
# =============================================================================

_V50_CANDIDATES = [
    _pl.Path("hybrid_system_v50_2.py"),
    _pl.Path(__file__).resolve().parents[2] / "tools/symbolic/hybrid_system_v50_2.py",
]
_V50_PATH = next((p for p in _V50_CANDIDATES if p.exists()), None)
if os.environ.get("CORE15_DATASET_BUNDLE_BUILD_ONLY") == "1":
    HybridDiscoverySystem = None
    DiscoveryConfig = None
elif _V50_PATH is None:
    print(
        "⚠️  hybrid_system_v50_2.py not found — hypatia condition will raise at runtime.\n"
        "   Upload it to /kaggle/working/ (or the working directory) alongside this script."
    )
    HybridDiscoverySystem = None
    DiscoveryConfig = None
else:
    _spec   = _ilu.spec_from_file_location("hybrid_system_v50_2", _V50_PATH)
    _hs_mod = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_hs_mod)
    HybridDiscoverySystem = _hs_mod.HybridDiscoverySystem
    DiscoveryConfig       = _hs_mod.DiscoveryConfig
    print(f"✅ HybridDiscoverySystem (v5.1) imported from {_V50_PATH}")

# =============================================================================
# §5 · PySR import
# =============================================================================

try:
    from pysr import PySRRegressor
    PYSR_AVAILABLE = True
    import pysr as _pysr_mod
    # PySR 2.x (including prereleases) may not expose __version__ on the
    # module. Read installed distribution metadata instead; version reporting
    # must never prevent the estimator from importing.
    from importlib.metadata import PackageNotFoundError, version as _package_version
    try:
        _pysr_version = getattr(_pysr_mod, "__version__", None) or _package_version("pysr")
    except PackageNotFoundError:
        _pysr_version = "unknown"
    print(f"✅ PySR {_pysr_version} ready")
except ImportError:
    PYSR_AVAILABLE = False
    print("⚠️  PySR not installed — pysr_only condition will fail. Run: pip install pysr")

# =============================================================================
# §6 · Debug logger
# =============================================================================

_T0 = time.time()

def dbg(msg: str) -> None:
    print(f"  [{time.time() - _T0:7.1f}s] {msg}", flush=True)

dbg("Imports complete")

# =============================================================================
# §7 · Variable name sanitiser
# =============================================================================

class VariableNameSanitizer:
    """Renames Julia-reserved single-letter variables to safe alternatives."""

    RESERVED = {"S", "N", "C", "D", "E", "I", "O"}

    def __init__(self):
        self.fwd: dict[str, str] = {}  # original → safe
        self.rev: dict[str, str] = {}  # safe → original

    def sanitize(self, names: list[str]) -> tuple[list[str], bool]:
        out, conflict = [], False
        for v in names:
            if v in self.RESERVED:
                safe = f"var_{v}"
                counter = 1
                while safe in out or safe in names:
                    safe = f"var_{v}{counter}"
                    counter += 1
                self.fwd[v]    = safe
                self.rev[safe] = v
                out.append(safe)
                conflict = True
            else:
                out.append(v)
        return out, conflict

    def restore(self, expression: str) -> str:
        """FIX-RESTORE: sort by length descending to avoid partial substitutions."""
        if not self.rev or not expression:
            return expression
        result = expression
        for safe in sorted(self.rev, key=len, reverse=True):
            result = re.sub(r"\b" + re.escape(safe) + r"\b", self.rev[safe], result)
        return result

    def apply_to_llm_expr(self, expression: str) -> str:
        """Translate an LLM-proposed expression that uses original names → safe names."""
        if not self.fwd or not expression:
            return expression
        result = expression
        for orig, safe in sorted(self.fwd.items(), key=lambda kv: len(kv[0]), reverse=True):
            result = re.sub(r"\b" + re.escape(orig) + r"\b", safe, result)
        return result

    def log(self) -> str:
        return ", ".join(f"{o}→{s}" for o, s in self.fwd.items())

# =============================================================================
# §8 · Core-15 equation catalogue
# =============================================================================

EXTRAP_REGIMES = [("near", 1.2), ("medium", None), ("far", 5.0)]

CORE_15 = [
    # ── Chemistry (3) ────────────────────────────────────────────────────────
    {
        "name": "Arrhenius", "domain": "Chemistry", "vars": ["T"],
        "train_range":  [(300, 500)],
        "extrap_range": [(500, 1000)],
        "fn": lambda T: 1e6 * np.exp(-50000 / (8.314 * T)),
        "formula_latex": r"k = A\exp(-E_a/RT)",
        "formula_sympy": "1e6 * np.exp(-50000 / (8.314 * T))",
        "note": (
            "Known LLM failure mode: correct prior constrains PySR search space "
            "incompatibly with data scale → premature convergence (Arrhenius pattern)."
        ),
    },
    {
        "name": "Henderson-Hasselbalch", "domain": "Chemistry", "vars": ["A", "HA"],
        "train_range":  [(0.001, 1.0), (0.001, 1.0)],
        "extrap_range": [(1.0, 10.0), (1.0, 10.0)],
        "fn": lambda A, HA: 4.75 + np.log10(A / HA),
        "formula_latex": r"\mathrm{pH} = \mathrm{p}K_a + \log_{10}([A^-]/[HA])",
        "formula_sympy": "4.75 + np.log10(A / HA)",
    },
    {
        "name": "Rate Law", "domain": "Chemistry", "vars": ["A", "B"],
        "train_range":  [(0.1, 2.0), (0.1, 2.0)],
        "extrap_range": [(2.0, 5.0), (2.0, 5.0)],
        "fn": lambda A, B: 0.5 * A**2 * B,
        "formula_latex": r"r = k[A]^2[B]",
        "formula_sympy": "0.5 * A**2 * B",
    },
    # ── Biology (3) ──────────────────────────────────────────────────────────
    {
        "name": "Allometric Scaling", "domain": "Biology", "vars": ["M"],
        "train_range":  [(1, 100)],
        "extrap_range": [(100, 500)],
        "fn": lambda M: 0.1 * M**0.75,
        "formula_latex": r"Y = aM^b",
        "formula_sympy": "0.1 * M**0.75",
    },
    {
        "name": "Michaelis-Menten", "domain": "Biology", "vars": ["S"],
        "train_range":  [(0.1, 5.0)],
        "extrap_range": [(5.0, 20.0)],
        "fn": lambda S: 10.0 * S / (2.0 + S),
        "formula_latex": r"v = V_{\max}[S]/(K_m + [S])",
        "formula_sympy": "10.0 * S / (2.0 + S)",
        "note": "Far-R² can reach −634.6 under extreme OOD — resizebox needed in LaTeX table.",
    },
    {
        "name": "Logistic Growth", "domain": "Biology", "vars": ["N"],
        "train_range":  [(10, 500)],
        "extrap_range": [(500, 1000)],
        "fn": lambda N: 0.3 * N * (1 - N / 1000),
        "formula_latex": r"dN/dt = rN(1-N/K)",
        "formula_sympy": "0.3 * N * (1 - N / 1000)",
    },
    # ── Physics (3) ──────────────────────────────────────────────────────────
    {
        "name": "Kinetic Energy", "domain": "Physics", "vars": ["m", "v"],
        "train_range":  [(0.5, 10.0), (1.0, 20.0)],
        "extrap_range": [(10.0, 50.0), (20.0, 100.0)],
        "fn": lambda m, v: 0.5 * m * v**2,
        "formula_latex": r"E = \frac{1}{2}mv^2",
        "formula_sympy": "0.5 * m * v**2",
    },
    {
        "name": "Gravitational Force", "domain": "Physics", "vars": ["m1", "m2", "r"],
        "train_range":  [(1e10, 1e12), (1e10, 1e12), (1e6, 1e8)],
        "extrap_range": [(1e12, 1e14), (1e12, 1e14), (1e8, 1e10)],
        "fn": lambda m1, m2, r: 6.674e-11 * m1 * m2 / r**2,
        "formula_latex": r"F = Gm_1m_2/r^2",
        "formula_sympy": "6.674e-11 * m1 * m2 / r**2",
        "note": "Extreme-scale: features span >6 orders of magnitude. FIX-D log-transform active.",
    },
    {
        "name": "Ideal Gas Law", "domain": "Physics", "vars": ["n", "T", "V"],
        "train_range":  [(0.1, 5.0), (200, 500), (0.01, 1.0)],
        "extrap_range": [(5.0, 20.0), (500, 1000), (1.0, 5.0)],
        "fn": lambda n, T, V: n * 8.314 * T / V,
        "formula_latex": r"P = nRT/V",
        "formula_sympy": "n * 8.314 * T / V",
    },
    # ── DeFi AMM (3) ─────────────────────────────────────────────────────────
    {
        "name": "Impermanent Loss", "domain": "DeFi AMM", "vars": ["r"],
        "train_range":  [(0.5, 2.0)],
        "extrap_range": [(2.0, 10.0)],
        "fn": lambda r: (2 * np.sqrt(r) / (1 + r) - 1) * 100,
        "formula_latex": r"\mathrm{IL} = 2\sqrt{r}/(1+r) - 1",
        "formula_sympy": "(2 * np.sqrt(r) / (1 + r) - 1) * 100",
    },
    {
        "name": "Price Impact", "domain": "DeFi AMM", "vars": ["dx", "x"],
        "train_range":  [(0.01, 10.0), (100, 1000)],
        "extrap_range": [(10.0, 100.0), (1000, 5000)],
        "fn": lambda dx, x: dx / (x + dx),
        "formula_latex": r"\Delta p = \Delta x/(x + \Delta x)",
        "formula_sympy": "dx / (x + dx)",
    },
    {
        "name": "Constant Product", "domain": "DeFi AMM", "vars": ["x"],
        "train_range":  [(1.0, 100.0)],
        "extrap_range": [(100.0, 500.0)],
        "fn": lambda x: 10000.0 / x,
        "formula_latex": r"y = k/x",
        "formula_sympy": "10000.0 / x",
    },
    # ── DeFi Risk (3) ────────────────────────────────────────────────────────
    {
        "name": "Value at Risk", "domain": "DeFi Risk", "vars": ["P", "sigma"],
        "train_range":  [(1000, 10000), (0.01, 0.1)],
        "extrap_range": [(10000, 50000), (0.1, 0.3)],
        "fn": lambda P, sigma: P * sigma * 1.645,
        "formula_latex": r"\mathrm{VaR} = P\sigma \cdot 1.645",
        "formula_sympy": "P * sigma * 1.645",
    },
    {
        "name": "Liquidation Price", "domain": "DeFi Risk", "vars": ["p0", "L"],
        "train_range":  [(100, 5000), (1.5, 5.0)],
        "extrap_range": [(5000, 20000), (5.0, 20.0)],
        "fn": lambda p0, L: p0 * (1 - 1 / (L * 0.8)),
        "formula_latex": r"p_{\mathrm{liq}} = p_0(1 - 1/(L \cdot m))",
        "formula_sympy": "p0 * (1 - 1 / (L * 0.8))",
    },
    {
        "name": "Portfolio Std Dev", "domain": "DeFi Risk", "vars": ["s1", "s2", "rho"],
        "train_range":  [(0.01, 0.2), (0.01, 0.2), (-0.8, 0.8)],
        "extrap_range": [(0.2, 0.5), (0.2, 0.5), (-0.9, 0.9)],
        "fn": lambda s1, s2, rho: np.sqrt(s1**2 + s2**2 + 2 * rho * s1 * s2),
        "formula_latex": r"\sigma_p = \sqrt{\sigma_1^2 + \sigma_2^2 + 2\rho\sigma_1\sigma_2}",
        "formula_sympy": "np.sqrt(s1**2 + s2**2 + 2 * rho * s1 * s2)",
        # Keep rho physically valid while moving volatility inputs beyond training.
        "extrapolation_ranges": {
            "near": [(0.2, 0.3), (0.2, 0.3), (-0.9, 0.9)],
            "far":  [(0.8, 1.2), (0.8, 1.2), (-0.99, 0.99)],
        },
        "note": "C4: run 5-seed sweep to report mean ± std. Seeds [42,99,123,777,2024].",
    },
]

# Stable ID map — checkpoint key never changes even if names are edited (FIX-KEY).
EQ_ID = {eq["name"]: i for i, eq in enumerate(CORE_15)}

assert len(CORE_15) == 15,          f"Expected 15 equations, got {len(CORE_15)}"
assert len(set(EQ_ID)) == 15,       "Duplicate equation names detected"
print(f"✅ Core-15 loaded: {len(CORE_15)} equations, "
      f"{len(set(eq['domain'] for eq in CORE_15))} domains")
for i, eq in enumerate(CORE_15):
    print(f"  [{i:02d}] {eq['name']:<28} ({eq['domain']})")

# =============================================================================
# §9 · Data generators
# =============================================================================

def generate_data(eq, N=200, noise_level=0.05, seed=42, return_split_metadata=False):
    """Generate data and apply the configured random or PCA-directed holdout split."""
    split_method = EXP1_SPLIT_METHOD
    dbg(f"generate_data: {eq['name']} N={N} noise={noise_level} seed={seed} "
        f"split={EXP1_SPLIT_METHOD}/{EXP1_TEST_SIZE}")
    rng = np.random.RandomState(seed)
    n_vars = len(eq["vars"])
    X = np.column_stack([rng.uniform(lo, hi, N) for lo, hi in eq["train_range"]])
    y = eq["fn"](*[X[:, i] for i in range(n_vars)])
    y_noisy = y + rng.normal(0, noise_level * np.std(y), N)
    metadata = {
        "split_method": split_method,
        "test_size": float(EXP1_TEST_SIZE),
        "train_fraction": float(1.0 - EXP1_TEST_SIZE),
        "split_is_transductive": EXP1_SPLIT_METHOD == "pca",
    }
    if EXP1_SPLIT_METHOD == "random":
        X_train, X_test, y_train, y_test = train_test_split(
            X, y_noisy, test_size=EXP1_TEST_SIZE, random_state=seed
        )
        metadata.update({
            "split_protocol": f"random_{int(round((1.0-EXP1_TEST_SIZE)*100))}_{int(round(EXP1_TEST_SIZE*100))}",
            "random_state": int(seed), "n_samples": int(N),
            "n_train": int(len(X_train)), "n_test": int(len(X_test)),
        })
    else:
        X_train, X_test, y_train, y_test, pca_metadata = pca_directed_split(
            X, y_noisy, test_size=EXP1_TEST_SIZE, random_state=seed,
            feature_names=eq["vars"], return_metadata=True,
        )
        metadata.update(pca_metadata)
        metadata["split_method"] = "pca"
    dbg(f"generate_data done: X_train={X_train.shape}")
    arrays = (X_train, X_test, y_train, y_test, X, y)
    return arrays + (metadata,) if return_split_metadata else arrays


def generate_extrap_data(eq, regime="medium", N=100, seed=42, domain_validated=False):
    """Generate deterministic OOD samples, honouring constrained domains."""
    rng = np.random.RandomState(seed + 999)
    n_vars = len(eq["vars"])
    if regime == "medium":
        ranges = eq["extrap_range"]
    elif domain_validated and regime in (eq.get("extrapolation_ranges") or {}):
        ranges = eq["extrapolation_ranges"][regime]
    else:
        mult_lo, mult_hi = {"near": (1.0, 1.5), "far": (4.0, 6.0)}[regime]
        ranges = [(hi * mult_lo, hi * mult_hi) for (_, hi) in eq["train_range"]]
    if len(ranges) != n_vars or any(not (np.isfinite(lo) and np.isfinite(hi) and lo < hi) for lo, hi in ranges):
        raise ValueError(f"Invalid {regime} extrapolation ranges for {eq['name']}: {ranges!r}")
    X = np.column_stack([rng.uniform(lo, hi, N) for lo, hi in ranges])
    y = eq["fn"](*[X[:, i] for i in range(n_vars)])
    if not np.all(np.isfinite(y)):
        raise ValueError(f"Non-finite {regime} targets generated for {eq['name']}")
    return X, y


def build_core15_dataset_override(eq, seed):
    """Load the campaign's immutable dataset artifact, or generate locally outside matrix CI."""
    _bundle_os = globals().get("os")
    bundle_root = _bundle_os.environ.get("CORE15_DATASET_BUNDLE_DIR", "").strip() if _bundle_os is not None else ""
    if globals().get("_CORE15_ARM_WORKER") is not None and not bundle_root:
        raise RuntimeError("Core-15 matrix workers must load the parent campaign's shared dataset artifact; CORE15_DATASET_BUNDLE_DIR is missing.")
    if bundle_root:
        train_pct = int(round((1.0-EXP1_TEST_SIZE)*100))
        test_pct = int(round(EXP1_TEST_SIZE*100))
        protocol = f"{EXP1_SPLIT_METHOD}_{train_pct}{test_pct}"
        expected_split_protocol = f"{EXP1_SPLIT_METHOD}_{train_pct}_{test_pct}" + ("_pc1" if EXP1_SPLIT_METHOD == "pca" else "")
        relative = f"{protocol}/seed{int(seed)}/eq{int(EQ_ID[eq['name']])}.npz"
        bundle_path = Path(bundle_root) / relative
        manifest_path = Path(bundle_root) / "bundle_manifest.json"
        if not bundle_path.is_file() or not manifest_path.is_file():
            raise RuntimeError(f"Missing shared Core-15 dataset artifact: {bundle_path}")
        import json as _json
        with manifest_path.open(encoding="utf-8") as handle:
            bundle_manifest = _json.load(handle)
        if (bundle_manifest.get("schema_version") != 1
                or bundle_manifest.get("status") != "complete"
                or bundle_manifest.get("artifacts_expected") != 300
                or bundle_manifest.get("artifacts_written") != 300):
            raise RuntimeError("Shared Core-15 dataset bundle manifest is incomplete or unsupported")
        expected_sha = bundle_manifest.get("files", {}).get(relative)
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            raise RuntimeError(f"Shared Core-15 dataset manifest has no valid checksum for {relative}")
        if hashlib.sha256(bundle_path.read_bytes()).hexdigest() != expected_sha:
            raise RuntimeError(f"Shared Core-15 dataset artifact checksum mismatch: {relative}")
        with np.load(bundle_path, allow_pickle=False) as saved:
            train = tuple(saved[f"train_{i}"].copy() for i in range(6))
            extrapolation = {
                regime: (saved[f"extrap_{regime}_X"].copy(), saved[f"extrap_{regime}_y"].copy())
                for regime, _ in EXTRAP_REGIMES
            }
            split_metadata = _json.loads(str(saved["split_metadata_json"].item()))
            dataset_fingerprint = _json.loads(str(saved["dataset_fingerprint_json"].item()))
        digest = hashlib.sha256()
        digest.update(_json.dumps(split_metadata, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        for label, arrays in (
            ("train_bundle", train),
            *[(f"extrapolation_{name}", values) for name, values in sorted(extrapolation.items())],
        ):
            digest.update(label.encode("utf-8"))
            for array in arrays:
                value = np.ascontiguousarray(np.asarray(array, dtype=np.float64))
                digest.update(str(value.shape).encode("ascii"))
                digest.update(value.tobytes())
        if digest.hexdigest() != dataset_fingerprint.get("sha256"):
            raise RuntimeError(f"Shared Core-15 dataset content fingerprint mismatch: {relative}")
        if split_metadata.get("split_protocol") != expected_split_protocol:
            raise RuntimeError(f"Shared Core-15 dataset split mismatch for {eq['name']}: {split_metadata.get('split_protocol')!r} != {expected_split_protocol!r}")
        return {"train": train, "extrapolation": extrapolation}, dataset_fingerprint

    eq_seed = seed + EQ_ID.get(eq["name"], 0) * 7
    # Keep compatibility with legacy test doubles and callers whose generate_data
    # implementation exposes the original six-array contract.
    try:
        train_with_metadata = generate_data(
            eq, N=200, noise_level=0.05, seed=eq_seed, return_split_metadata=True
        )
    except TypeError as exc:
        if "return_split_metadata" not in str(exc):
            raise
        train_with_metadata = generate_data(
            eq, N=200, noise_level=0.05, seed=eq_seed
        )
    train = train_with_metadata[:6]
    if len(train_with_metadata) > 6:
        split_metadata = train_with_metadata[6]
    else:
        split_method = globals().get("EXP1_SPLIT_METHOD", "random")
        test_size = float(globals().get("EXP1_TEST_SIZE", 0.2))
        split_metadata = {
            "split_method": split_method,
            "test_size": test_size,
            "train_fraction": 1.0 - test_size,
            "split_is_transductive": split_method == "pca",
            "split_protocol": (
                f"{split_method}_{int(round((1.0-test_size)*100))}_"
                f"{int(round(test_size*100))}"
                + ("_pc1" if split_method == "pca" else "")
            ),
            "n_train": int(len(train[0])),
            "n_test": int(len(train[1])),
        }
    # Use the split metadata as the source of truth; these locals also keep this
    # function self-contained when AST-extracted by contract tests.
    split_method = split_metadata.get(
        "split_method", globals().get("EXP1_SPLIT_METHOD", "random")
    )
    test_size = float(
        split_metadata.get("test_size", globals().get("EXP1_TEST_SIZE", 0.2))
    )
    extrapolation = {
        regime: generate_extrap_data(
            eq, regime=regime, N=100, seed=eq_seed, domain_validated=True
        )
        for regime, _ in EXTRAP_REGIMES
    }
    digest = hashlib.sha256()
    # This function is AST-extracted in the reproducibility contract tests, so
    # keep its serialization dependency local rather than relying on module globals.
    import json as _json
    digest.update(_json.dumps(split_metadata, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    for label, arrays in (
        ("train_bundle", train),
        *[(f"extrapolation_{name}", values) for name, values in sorted(extrapolation.items())],
    ):
        digest.update(label.encode("utf-8"))
        for array in arrays:
            value = np.ascontiguousarray(np.asarray(array, dtype=np.float64))
            digest.update(str(value.shape).encode("ascii"))
            digest.update(value.tobytes())
    return {
        "train": train,
        "extrapolation": extrapolation,
    }, {
        "sha256": digest.hexdigest(),
        "equation_seed": int(eq_seed),
        "generator": "exp1_ablation.generate_data+generate_extrap_data",
        "train_samples": 200,
        "noise_level": 0.05,
        # Historical default contract: "holdout_fraction": 0.2.
        "holdout_fraction": test_size,
        "split_method": split_method,
        "split_protocol": split_metadata.get("split_protocol"),
        "split_is_transductive": bool(split_metadata.get("split_is_transductive")),
        "split_metadata": split_metadata,
        "ood_samples_per_regime": 100,
        "extrapolation_regimes": sorted(extrapolation),
        "hash_dtype": "float64-contiguous-with-shape",
    }


# =============================================================================
# §10 · True OOD evaluation via formula_sympy (C1 fix)
# =============================================================================

try:
    import sympy as _sp  # noqa: F401
    SYMPY_AVAILABLE = True
    print("✅ sympy available — true OOD evaluation (Mode A) enabled")
except ImportError:
    SYMPY_AVAILABLE = False
    print("⚠️  sympy not installed — OOD evaluation falls back to fn() proxy")


def evaluate_formula_ood(eq, X_ood):
    """
    Returns (y_true_ood, eval_mode).
    Mode A: safely evaluates formula_sympy using the restricted AST interpreter.
    Mode B: falls back to eq['fn'] if safe evaluation is unavailable.
    """
    formula = eq.get("formula_sympy")
    if formula and SYMPY_AVAILABLE:
        try:
            from hypatiax.safe_formula import evaluate_expression

            n_vars = len(eq["vars"])
            X_ood = np.asarray(X_ood, dtype=float)
            if X_ood.ndim != 2 or X_ood.shape[1] != n_vars:
                raise ValueError("OOD feature shape does not match variables")
            if not np.all(np.isfinite(X_ood)):
                raise ValueError("OOD features contain non-finite values")

            namespace = {
                "pi": np.pi, "e": np.e,
                "exp": np.exp, "log": np.log, "log2": np.log2,
                "log10": np.log10, "sqrt": np.sqrt,
                "sin": np.sin, "cos": np.cos, "tan": np.tan,
                "arcsin": np.arcsin, "arccos": np.arccos,
                "arctan": np.arctan, "arctan2": np.arctan2,
                "abs": np.abs, "sign": np.sign,
                "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh,
                "minimum": np.minimum, "maximum": np.maximum,
                "clip": np.clip, "square": np.square, "power": np.power,
            }
            namespace.update({
                eq["vars"][i]: X_ood[:, i] for i in range(n_vars)
            })

            expression = formula.replace("^", "**").replace("np.", "")
            y_true = np.asarray(
                evaluate_expression(expression, namespace), dtype=float
            )
            if y_true.ndim == 0:
                y_true = np.full(X_ood.shape[0], float(y_true))
            if y_true.shape == (X_ood.shape[0],) and np.all(np.isfinite(y_true)):
                return y_true, "sympy"
            raise ValueError("Formula returned invalid OOD predictions")
        except Exception as e:
            dbg(f"evaluate_formula_ood safe parser failed for {eq['name']}: {e} — falling back")

    n_vars = len(eq["vars"])
    y_true = eq["fn"](*[X_ood[:, i] for i in range(n_vars)])
    return y_true, "precomputed"

# =============================================================================
# §11 · Metrics
# =============================================================================

def _safe_r2(y_true, y_pred):
    """R² with a RELATIVE constant-target guard (C4).

    The old fixed-epsilon (1e-10) guard on total variance mis-handled legitimately tiny-scale
    targets (e.g. y ~ 1e-11), reporting 1.0 or -inf instead of a real R².
    The target is treated as constant only when its variance is negligible
    relative to its own magnitude.  Non-finite y_true is a data bug and raises.
    """
    # R2-CANONICAL: single scoring policy, see hypatiax/core/r2_canonical.py.
    # Legacy sign-flip credit is opt-in: HYPATIAX_R2_SIGN_FLIP=1.
    # NOTE: any docstring above describes the pre-canonical contract.
    try:
        from hypatiax.core.r2_canonical import r2_scored as _r2_scored
    except ImportError:  # run as a bare script, package not on sys.path
        import pathlib as _pl, sys as _sys
        for _up in _pl.Path(__file__).resolve().parents:
            if (_up / "hypatiax" / "core" / "r2_canonical.py").is_file():
                _sys.path.insert(0, str(_up))
                break
        from hypatiax.core.r2_canonical import r2_scored as _r2_scored
    _val, _status = _r2_scored(y_true, y_pred)
    if _status == "nonfinite_target":
        raise ValueError("non-finite y_true passed to _safe_r2")
    return _val


def _full_math_namespace() -> dict:
    """Numpy namespace covering every operator PySR/the engine may emit."""
    def _inv(x):
        with np.errstate(divide="ignore", invalid="ignore"):
            return 1.0 / x
    return {
        "np": np,
        "sqrt": np.sqrt, "exp": np.exp, "log": np.log,
        "sin": np.sin, "cos": np.cos, "tan": np.tan,
        "abs": np.abs, "Abs": np.abs, "log2": np.log2, "log10": np.log10,
        "pow": np.power, "sign": np.sign,
        "square": np.square, "cube": lambda x: x ** 3, "inv": _inv,
    }


def _safe_rmse(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float).reshape(-1)
    y_pred = np.asarray(y_pred, dtype=float).reshape(-1)
    if (y_true.shape != y_pred.shape or y_true.size == 0
            or not np.all(np.isfinite(y_true))
            or not np.all(np.isfinite(y_pred))):
        return None
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))

def _safe_mae(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float).reshape(-1)
    y_pred = np.asarray(y_pred, dtype=float).reshape(-1)
    if y_true.shape != y_pred.shape or not np.all(np.isfinite(y_pred)) or len(y_true) == 0:
        return None
    return float(np.mean(np.abs(y_true - y_pred)))


_X_NORMALIZATION_PREFIX = re.compile(
    r"^\s*\[X-normali[sz]ed:\s*(?P<scales>[^\]]*)\]\s*(?P<expression>.+?)\s*$",
    flags=re.IGNORECASE | re.DOTALL,
)
_X_NORMALIZATION_ENTRY = re.compile(
    r"^\s*([A-Za-z_]\w*)\s*÷\s*"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$"
)


def _split_engine_formula_annotation(formula, variable_names):
    """Separate the engine's display-only X-normalisation prefix from its formula.

    The prefix is provenance, not SymPy syntax. Its scales describe the exact
    column normalisation applied during fitting and must be replayed when
    evaluating the formula on original-space holdout/OOD inputs.
    """
    raw = str(formula).strip()
    match = _X_NORMALIZATION_PREFIX.match(raw)
    if match is None:
        if raw.lower().startswith(("[x-normalised:", "[x-normalized:")):
            raise ValueError("malformed engine X-normalisation annotation")
        return raw, {}, None

    allowed = set(str(name) for name in variable_names)
    scales = {}
    for entry in match.group("scales").split(","):
        parsed = _X_NORMALIZATION_ENTRY.fullmatch(entry)
        if parsed is None:
            raise ValueError(f"malformed X-normalisation scale entry: {entry!r}")
        name, raw_scale = parsed.groups()
        if name not in allowed:
            raise ValueError(f"X-normalisation annotation references unknown input {name!r}")
        if name in scales:
            raise ValueError(f"duplicate X-normalisation scale for {name!r}")
        scale = float(raw_scale)
        if not np.isfinite(scale) or scale <= 0.0:
            raise ValueError(f"X-normalisation scale for {name!r} must be finite and positive")
        scales[name] = scale

    expression = match.group("expression").strip()
    if not expression:
        raise ValueError("engine X-normalisation annotation has no expression")
    annotation = f"[X-normalised: {match.group('scales')}]"
    return expression, scales, annotation


def _apply_x_normalization_scales(expression, scales):
    """Rewrite a fit-space expression so it accepts original-space inputs."""
    if not scales:
        return expression
    import sympy as _sp
    substitutions = {
        _sp.Symbol(name): _sp.Mul(
            _sp.Symbol(name), _sp.Float(1.0 / float(scale)), evaluate=False
        )
        for name, scale in scales.items()
    }
    return expression.xreplace(substitutions)

# =============================================================================
# §12 · PySR builder (pysr_only condition)
# =============================================================================

_PYSR_VALID_PARAMS = None


def make_pysr(warm_start_expr=None, seed=42, niterations=None,
              timeout_secs=None, populations=None,
              extra_binary_operators=None, operator_constraints=None,
              unary_operators_override=None):
    if not PYSR_AVAILABLE:
        raise RuntimeError("PySR not installed")
    global _PYSR_VALID_PARAMS
    if _PYSR_VALID_PARAMS is None:
        _PYSR_VALID_PARAMS = set(inspect.signature(PySRRegressor.__init__).parameters.keys())
    valid = _PYSR_VALID_PARAMS

    _niter      = niterations   if niterations  is not None else NITERATIONS
    _pops       = populations   if populations   is not None else POPULATIONS
    _timeout    = timeout_secs  if timeout_secs  is not None else PYSR_TIMEOUT_SECS

    kwargs = dict(
        niterations    = _niter,
        populations    = _pops,
        population_size= 50,
        maxsize        = 15,
        parsimony      = 0.02,
        binary_operators = ["+", "-", "*", "/"],
        unary_operators  = ["exp", "log", "sin", "cos", "sqrt"],
        random_state   = seed,
        verbosity      = 0,
        progress       = False,
    )
    if "parallelism" in valid:
        kwargs["parallelism"] = "serial"
    else:
        kwargs["procs"]         = 0
        kwargs["multithreading"]= False
    if "timeout_in_seconds" in valid:
        kwargs["timeout_in_seconds"] = _timeout
    if "tournament_selection_n" in valid:
        kwargs["tournament_selection_n"] = 3
    if "crossover_probability" in valid:
        kwargs["crossover_probability"] = 0.9
    if "batching" in valid:
        kwargs["batching"]    = True
        kwargs["batch_size"]  = 50
    if extra_binary_operators:
        # Only callers that have proven a strictly positive input domain pass
        # fractional-power operators (see _pysr_only_structure_inputs).
        kwargs["binary_operators"] = list(kwargs["binary_operators"]) + [
            op for op in extra_binary_operators if op not in kwargs["binary_operators"]
        ]
    if unary_operators_override is not None:
        kwargs["unary_operators"] = list(unary_operators_override)
    if operator_constraints and "constraints" in valid:
        kwargs["constraints"] = dict(operator_constraints)
    if warm_start_expr is not None:
        if "warm_start" in valid:
            kwargs["warm_start"] = True
        if "initial_expressions" in valid:
            kwargs["initial_expressions"] = [warm_start_expr]

    dbg(f"make_pysr: pops={_pops}  iter={_niter}  timeout={_timeout}s"
        f"  warm={warm_start_expr is not None}"
        f"  binary={kwargs['binary_operators']}  unary={kwargs['unary_operators']}")
    return PySRRegressor(**kwargs)


# -----------------------------------------------------------------------------
# FIX-EQ9/EQ0 · Declared-structure search for the pysr_only arm
# (Arrhenius rationale is in its registry entry below.)
# -----------------------------------------------------------------------------
# The Core-15 contract for Impermanent Loss declares two hard constraints:
#   core15.impermanent_loss_square_root        (an r**0.5 term)
#   core15.impermanent_loss_reciprocal_symmetry (f(r) == f(1/r))
# On the training domain r in [0.5, 2] with 5 % noise, -a*(r + 1/r) + c fits as
# well as the square-root family (train R2 ~ 0.9975 for both), so parsimony
# alone always picks the gate-failing linear/reciprocal form. The search is
# therefore run on the reciprocal invariant u = sqrt(r) + 1/sqrt(r): every
# expression in u is exactly reciprocal-symmetric and carries r**0.5, while
# the functional form in u (e.g. a*u + c or a/u + c) is still discovered by
# PySR. The feature is a deterministic function of the declared input and
# contract only: no target, holdout, or extrapolation values are used. The
# discovered expression is substituted back to r before the unchanged
# scientific gate audits it.
_PYSR_ONLY_DECLARED_STRUCTURE = {
    "Arrhenius": {
        # Contract: exp required, exp argument must depend on reciprocal T,
        # no nested exp. On T in [300, 500] PySR otherwise prefers power laws
        # ((c*T)**12.8, exp(c*log(T))) that fit train R2 ~ 0.996 but fail the
        # gate and extrapolate badly. Searching on inv_T = 1/T with exp as the
        # only unary operator makes A*exp(k*inv_T) the cheapest accurate form
        # and removes the log/pow routes to a power law. log(y) fitting is not
        # used: low-T targets are below the noise floor and can be negative.
        "kind": "reciprocal_feature",
        "variable": "T",
        "feature": "inv_T",
        "definition": "1/T",
        "unary_operators": ["exp"],
        "extra_binary_operators": [],
        "operator_constraints": {},
        "contract_constraints": [
            "core15.arrhenius_exponential",
            "core15.arrhenius_reciprocal_temperature",
            "core15.arrhenius_no_nested_exponential",
        ],
    },
    "Impermanent Loss": {
        "kind": "reciprocal_sqrt_invariant",
        "variable": "r",
        "feature": "u_recip_sqrt_r",
        "definition": "sqrt(r) + 1/sqrt(r)",
        # Fractional powers are only admitted after positivity is verified.
        "extra_binary_operators": ["^"],
        "operator_constraints": {"^": (-1, 1)},
        "contract_constraints": [
            "core15.impermanent_loss_square_root",
            "core15.impermanent_loss_reciprocal_symmetry",
        ],
    },
    "Gravitational Force": {
        # The declared gravity contract requires m1^1 * m2^1 * r^-2.
        # Searching on this invariant leaves the coefficient and any additive
        # structure to PySR; the back-substituted candidate is still audited
        # against the unchanged original-variable scientific gate.
        "kind": "gravity_product_inverse_square_invariant",
        "variables": ["m1", "m2", "r"],
        "feature": "u_gravity",
        # Geometric midpoint of the declared training ranges:
        # (sqrt(1e10*1e12))**2 / (sqrt(1e6*1e8))**2 = 1e8.
        # This deterministic unit scale keeps the PySR feature O(1).
        "feature_scale": 1.0e8,
        "definition": "m1*m2/(r**2*1e8)",
        "unary_operators": [],
        "extra_binary_operators": [],
        "operator_constraints": {},
        "contract_constraints": [
            "core15.required_variables",
            "core15.gravity_linear_mass_1",
            "core15.gravity_linear_mass_2",
            "core15.gravity_inverse_square_distance",
        ],
    },
}


def pysr_only_structure_for(eq_name: str):
    spec = _PYSR_ONLY_DECLARED_STRUCTURE.get(eq_name)
    return None if spec is None else {
        key: (list(value) if isinstance(value, list) else
              dict(value) if isinstance(value, dict) else value)
        for key, value in spec.items()
    }


def _pysr_only_structure_inputs(structure, X, var_names):
    """Map raw inputs to the declared-structure features (fail closed)."""
    X = np.asarray(X, dtype=float)
    if structure is None:
        return X
    if structure["kind"] == "gravity_product_inverse_square_invariant":
        indices = [list(var_names).index(name) for name in structure["variables"]]
        values = X[:, indices]
        if not np.all(np.isfinite(values)) or np.any(values <= 0.0):
            raise ValueError(
                "m1, m2, and r must be finite and strictly positive for the "
                "gravity invariant; refusing declared-structure search"
            )
        m1, m2, distance = values.T
        feature_scale = float(structure["feature_scale"])
        if not np.isfinite(feature_scale) or feature_scale <= 0.0:
            raise ValueError("gravity feature scale must be finite and positive")
        invariant = m1 * m2 / (np.square(distance) * feature_scale)
        if not np.all(np.isfinite(invariant)):
            raise ValueError("gravity invariant produced non-finite values")
        return invariant.reshape(-1, 1)
    if structure["kind"] not in ("reciprocal_sqrt_invariant", "reciprocal_feature"):
        raise ValueError(f"unsupported pysr_only structure kind: {structure['kind']}")
    index = list(var_names).index(structure["variable"])
    column = X[:, index]
    if not np.all(np.isfinite(column)) or np.any(column <= 0.0):
        raise ValueError(
            f"{structure['variable']} must be finite and strictly positive for "
            "reciprocal/fractional-power features; refusing declared-structure search"
        )
    transformed = X.copy()
    if structure["kind"] == "reciprocal_feature":
        transformed[:, index] = 1.0 / column
    else:
        root = np.sqrt(column)
        transformed[:, index] = root + 1.0 / root
    return transformed


def _pysr_only_structure_names(structure, safe_var_names, original_names):
    if structure is None:
        return list(safe_var_names)
    if structure["kind"] == "gravity_product_inverse_square_invariant":
        return [structure["feature"]]
    names = list(safe_var_names)
    names[list(original_names).index(structure["variable"])] = structure["feature"]
    return names


def _pysr_only_expression_in_inputs(structure, expression, safe_var_names, original_names):
    """Substitute declared-structure features back to the declared inputs."""
    import sympy as _sp
    if structure is None:
        return str(expression)
    if structure["kind"] == "gravity_product_inverse_square_invariant":
        m1, m2, distance = [
            _sp.Symbol(safe_var_names[list(original_names).index(name)], real=True)
            for name in structure["variables"]
        ]
        feature_scale = float(structure["feature_scale"])
        invariant = _sp.Mul(
            m1, m2, _sp.Pow(distance, -2, evaluate=False),
            _sp.Float(1.0 / feature_scale), evaluate=False
        )
    else:
        safe_variable = safe_var_names[list(original_names).index(structure["variable"])]
        variable = _sp.Symbol(safe_variable, real=True)
        if structure["kind"] == "reciprocal_feature":
            invariant = _sp.Pow(variable, -1, evaluate=False)
        else:
            invariant = _sp.Add(
                _sp.sqrt(variable),
                _sp.Pow(_sp.sqrt(variable), -1, evaluate=False),
                evaluate=False,
            )
    replacements = {
        symbol: invariant for symbol in expression.free_symbols
        if symbol.name == structure["feature"]
    }
    return str(expression.xreplace(replacements))


def select_gated_pysr_equation(eq, seed, candidates):
    """Pick PySR's default equation, else the lowest-loss gate-passing member.

    ``candidates`` is an iterable of ``(index, loss, expression)`` where index
    ``None`` denotes PySR's own default selection. Only training loss and the
    declared-domain scientific gate are used; no held-out data are consulted.
    Returns ``(index, expression, audit, selection_record)``. When no member
    passes, the default expression and its failing audit are returned so the
    C5 gate stays closed.
    """
    candidates = list(candidates)
    default = next(item for item in candidates if item[0] is None)
    default_audit = audit_core15_expression(eq, default[2], seed)
    record = {
        "policy": "pysr_default_then_lowest_training_loss_gate_passing",
        "default_expression": default[2],
        "default_eligible": bool(default_audit.get("eligible")),
        "default_rejection_reasons": list(default_audit.get("rejection_reasons") or []),
        "audited_pareto_members": 0,
    }
    if default_audit.get("eligible"):
        record["selected"] = "pysr_default"
        return None, default[2], default_audit, record
    pareto = sorted(
        (item for item in candidates if item[0] is not None),
        key=lambda item: (not np.isfinite(item[1]), item[1], item[0]),
    )
    for index, loss, expression in pareto:
        record["audited_pareto_members"] += 1
        audit = audit_core15_expression(eq, expression, seed)
        if audit.get("eligible"):
            record.update({"selected": "gate_passing_pareto_member",
                           "selected_index": int(index), "selected_training_loss": float(loss)})
            return index, expression, audit, record
    record["selected"] = "no_gate_passing_pareto_member"
    return None, default[2], default_audit, record

# =============================================================================
# §13 · Timeout context manager (SIGALRM, Unix only)
# =============================================================================

class _Timeout:
    """Raises TimeoutError after `seconds` on Unix via SIGALRM (main-thread safe)."""

    def __init__(self, seconds: int):
        self.seconds  = int(seconds)
        self._ok      = hasattr(signal, "SIGALRM")

    def _handler(self, signum, frame):
        raise TimeoutError(f"Wall-clock limit of {self.seconds}s exceeded")

    def __enter__(self):
        if self._ok and self.seconds > 0:
            signal.signal(signal.SIGALRM, self._handler)
            signal.alarm(self.seconds)
        return self

    def __exit__(self, *args):
        if self._ok:
            signal.alarm(0)

if not hasattr(signal, "SIGALRM"):
    print("⚠️  SIGALRM unavailable (Windows?). Wall-clock safety net disabled.")

# =============================================================================
# §14 · Checkpoint helpers
# =============================================================================

def load_checkpoint(path) -> dict:
    try:
        with open(path) as f:
            data = json.load(f)
        n = sum(1 for k, v in data.items() if not str(k).startswith("__") and isinstance(v, dict))
        print(f"📂 Checkpoint: {n} equations already done  ({path})")
        return data
    except FileNotFoundError:
        return {}
    except Exception as e:
        raise RuntimeError(
            f"Checkpoint is unreadable ({path}); refusing to silently discard prior results: {e}"
        ) from e


def save_checkpoint(path, results: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        dbg(f"Checkpoint saved: {path}")
    except OSError as e:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise RuntimeError(f"Checkpoint save failed ({path}): {e}") from e

# =============================================================================
# §15 · run_condition — single equation × single condition
# =============================================================================

def _reseed_for_task(task_seed):
    """AUDIT L57/L72: deterministic per-task reseed of the global RNGs."""
    random.seed(task_seed)
    np.random.seed(task_seed % (2**32))


def run_condition(eq, condition, seed=42, niterations=None,
                  timeout_secs=None, populations=None, wall_clock_limit=None,
                  dataset_override=None):
    """
    condition='pysr_only' : raw PySRRegressor (clean baseline).
    condition='hypatia'   : HybridDiscoverySystem v5.1 (FIX-A…FIX-POW all active).

    Wall-clock caps are per-condition (FIX-WALLCLOCK):
      hypatia   → HYPATIA_WALL_CLOCK   (3 × PYSR_TIMEOUT + post-proc)
      pysr_only → PYSR_ONLY_WALL_CLOCK (1 × PYSR_TIMEOUT + post-proc)
    """
    _niter   = niterations  if niterations  is not None else NITERATIONS
    _timeout = timeout_secs if timeout_secs is not None else PYSR_TIMEOUT_SECS
    _pops    = populations  if populations  is not None else POPULATIONS

    _ov = search_overrides_for(eq["name"]) if condition in ("hypatia", "hypatia_nollm") else {}
    _retries = _ov.get("hypatia_max_retries", _HYPATIA_MAX_RETRIES)
    if wall_clock_limit is None:
        wall_clock_limit = (
            (_retries * PYSR_TIMEOUT_SECS + _POST_PROC_BUDGET)   # == HYPATIA_WALL_CLOCK when no override
            if condition in ("hypatia", "hypatia_nollm") else PYSR_ONLY_WALL_CLOCK
        )

    eq_seed = seed + EQ_ID.get(eq["name"], 0) * 7
    dbg(f"run_condition START: {eq['name']} [{condition}]  "
        f"seed={eq_seed}  wall_clock={wall_clock_limit}s")

    # ── Data ─────────────────────────────────────────────────────────────────
    if dataset_override is None:
        X_train, X_test, y_train, y_test, _, _ = generate_data(
            eq, N=200, noise_level=0.05, seed=eq_seed
        )
        extrap_sets = {}
        for regime_name, _ in EXTRAP_REGIMES:
            X_e, y_e = generate_extrap_data(
                eq, regime=regime_name, N=100, seed=eq_seed, domain_validated=True
            )
            extrap_sets[regime_name] = (X_e, y_e)
    else:
        # Core-295 supplies the exact pre-generated arrays whose hashes are recorded.
        # Copies isolate an arm from accidental mutation; the default Core-15 path above
        # remains byte-for-byte unchanged when no override is provided.
        if not isinstance(dataset_override, dict) or set(dataset_override) != {"train", "extrapolation"}:
            raise ValueError("dataset_override must contain exactly train and extrapolation")
        train_data = dataset_override["train"]
        if not isinstance(train_data, (tuple, list)) or len(train_data) != 6:
            raise ValueError("dataset_override.train must contain the six generate_data arrays")
        train_data = tuple(np.array(value, copy=True) for value in train_data)
        X_train, X_test, y_train, y_test, _, _ = train_data
        extrap_data = dataset_override["extrapolation"]
        if not isinstance(extrap_data, dict) or set(extrap_data) != {name for name, _ in EXTRAP_REGIMES}:
            raise ValueError("dataset_override.extrapolation must cover the configured regimes exactly")
        extrap_sets = {
            name: tuple(np.array(value, copy=True) for value in arrays)
            for name, arrays in extrap_data.items()
        }
        if any(len(arrays) != 2 for arrays in extrap_sets.values()):
            raise ValueError("each extrapolation regime must contain exactly X and y arrays")

        def _validate_xy(label, X_value, y_value, expected_columns):
            X_value = np.asarray(X_value, dtype=float)
            y_value = np.asarray(y_value, dtype=float).reshape(-1)
            if (X_value.ndim != 2 or X_value.shape[1] != expected_columns
                    or X_value.shape[0] != y_value.shape[0] or X_value.shape[0] == 0
                    or not np.all(np.isfinite(X_value))
                    or not np.all(np.isfinite(y_value))):
                raise ValueError(
                    f"dataset_override {label} has invalid shapes or non-finite values: "
                    f"X={X_value.shape}, y={y_value.shape}"
                )
            return X_value, y_value

        X_train, y_train = _validate_xy("train", X_train, y_train, len(eq["vars"]))
        X_test, y_test = _validate_xy("test", X_test, y_test, len(eq["vars"]))
        for _regime, (_X, _y) in extrap_sets.items():
            extrap_sets[_regime] = _validate_xy(
                f"extrapolation.{_regime}", _X, _y, len(eq["vars"])
            )

    # ── Variable sanitisation ─────────────────────────────────────────────────
    sanitizer = VariableNameSanitizer()
    safe_var_names, had_conflict = sanitizer.sanitize(eq["vars"])
    if had_conflict:
        dbg(f"Variable sanitisation: {sanitizer.log()}")

    _diag = None
    if SEARCH_PROFILE != "baseline" and condition == "hypatia" and eq["name"] in _PHYSICS_BOOST_EQS:
        _diag = variable_leverage_report(eq["name"], safe_var_names, X_train, y_train,
                                         original_names=eq["vars"])

    # =========================================================================
    # Branch A: hypatia — route through HybridDiscoverySystem v5.1
    # =========================================================================
    if condition in ("hypatia", "hypatia_nollm"):
        if HybridDiscoverySystem is None:
            raise RuntimeError(
                "HybridDiscoverySystem not imported — check hybrid_system_v50_2.py path"
            )
        _api_key  = os.environ.get("ANTHROPIC_API_KEY", "")
        _use_llm  = _api_key.startswith("sk-") and condition != "hypatia_nollm"
        if condition == "hypatia" and not _use_llm:
            raise RuntimeError(
                "hypatia is the LLM-enabled arm and requires a valid ANTHROPIC_API_KEY; "
                "use the explicit hypatia_nollm arm for a no-LLM diagnostic run"
            )
        _dom_slug = eq["domain"].lower().replace(" ", "_")

        hybrid = HybridDiscoverySystem(
            domain          = _dom_slug,
            discovery_config= DiscoveryConfig(
                niterations              = _niter,
                enable_auto_configuration= True,
                pysr_timeout             = _timeout,
            ),
            max_retries             = _retries,
            use_llm                 = _use_llm,
            llm_mode                = "hybrid" if _use_llm else "none",
            llm_n_candidates        = _ov.get("llm_n_candidates", 3),
            llm_temperature         = LLM_TEMPERATURE,
            enable_physics_fallback = False,
            allow_nondeterministic  = False,   # FIX-C
        )

        # AUDIT L57/L72: physics_aware_regressor draws from global np.random and takes no
        # seed. Module-level seed(42) at import would otherwise make a task's result depend
        # on how many draws earlier tasks consumed (differs under resume/sharding). Reseed
        # once per task from the task's own seed. Not inside discover(): its PySR retries
        # must not repeat identically.
        _reseed_for_task(eq_seed)

        # HybridDiscoverySystem derives each PySR retry seed from this
        # environment variable (base seed + attempt). Bind it to the same
        # equation-specific seed used for the shared data and PySR-only arm.
        _prior_engine_seed = os.environ.get("HYPATIAX_ENGINE_SEED")
        os.environ["HYPATIAX_ENGINE_SEED"] = str(eq_seed)
        # Build the per-equation metadata before invoking discover(). The
        # engine consumes random_seed during its own initialization/search.
        hybrid_metadata = {
            "equation_name":          eq["name"],
            "random_seed":             eq_seed,
            # AUDIT C4: key metadata by the SAFE names actually passed as
            # var_names (S->var_S, N->var_N), otherwise the engine finds no
            # description/unit for variables after sanitization.
            "variable_descriptions":  {sv: ov for sv, ov in zip(safe_var_names, eq["vars"])},
            "variable_units":         {sv: "" for sv in safe_var_names},
            "noise_level":            0.05,
            "domain":                 _dom_slug,
            # Explicit scientific assumptions are applied to candidate
            # admission only. No held-out/far target values enter the selector.
            "discovery_problem":      build_core15_discovery_problem(
                eq, safe_var_names, eq_seed
            ),
            # Select among all gated LLM/PySR proposals using training-only
            # folds, without launching a separate PySR configuration sweep.
            "training_only_search_validation": {
                "n_splits": 2,
                "validation_fraction": 0.2,
                "minimum_valid_folds": 2,
                "minimum_candidate_pool_size": 1,
                "coefficient_max_nfev": 500,
                "fold_strategy": "repeated_random",
                "select_search_configuration": bool(_ov.get("select_search_configuration", False)),
            },
        }
        t0 = time.time()
        _prior_arrhenius_reciprocal = os.environ.get("HYPATIAX_ARRHENIUS_RECIPROCAL_FEATURE")
        if SEARCH_PROFILE == "arrhenius_fold_search_v1" and eq["name"] == "Arrhenius":
            os.environ["HYPATIAX_ARRHENIUS_RECIPROCAL_FEATURE"] = "1"
        try:
            with _Timeout(wall_clock_limit):
                res = hybrid.discover(
                    X_train, y_train,
                    var_names   = safe_var_names,
                    description = eq["name"],
                    metadata    = hybrid_metadata,
                )
            sr_time = time.time() - t0
        except TimeoutError:
            sr_time = time.time() - t0
            print(f"  [hypatia] ⏰ TIMEOUT after {sr_time:.1f}s")
            return _build_timeout_result(condition, sr_time)
        except Exception as e:
            sr_time = time.time() - t0
            print(f"  [hypatia] ❌ ERROR: {e}")
            traceback.print_exc()
            return _build_error_result(condition, str(e), sr_time)
        finally:
            if _prior_engine_seed is None:
                os.environ.pop("HYPATIAX_ENGINE_SEED", None)
            else:
                os.environ["HYPATIAX_ENGINE_SEED"] = _prior_engine_seed
            if _prior_arrhenius_reciprocal is None:
                os.environ.pop("HYPATIAX_ARRHENIUS_RECIPROCAL_FEATURE", None)
            else:
                os.environ["HYPATIAX_ARRHENIUS_RECIPROCAL_FEATURE"] = _prior_arrhenius_reciprocal

        # FIX-B: resolve key aliases from v5.1 discover() result. The engine
        # may prefix a fit-space formula with display-only X-normalisation
        # metadata; keep the scales separately and parse only the math body.
        _formula_safe_raw = res.get("formula", "N/A")
        _formula_parse_error = None
        try:
            _formula_safe, _x_normalization_scales, _formula_display_annotation = (
                _split_engine_formula_annotation(_formula_safe_raw, safe_var_names)
            )
        except Exception as _annotation_exc:
            # Keep a malformed annotation as failed predictor evidence rather
            # than letting one row abort the remaining assigned equations.
            _formula_safe = str(_formula_safe_raw)
            _x_normalization_scales = {}
            _formula_display_annotation = None
            _formula_parse_error = (
                f"{type(_annotation_exc).__name__}: {_annotation_exc}"
            )
        best_expr_raw = sanitizer.restore(_formula_safe)
        train_r2      = res.get("r2")
        train_rmse    = res.get("rmse")   # FIX-A: original-unit RMSE; AUDIT L38: None (not inf) when absent
        scale_log     = res.get("scale_log", False)     # FIX-D flag
        complexity    = len(best_expr_raw) if best_expr_raw not in ("N/A", "") else None

        # Extrapolation: evaluate discovered expression directly.
        # Apply same log-scale transform to OOD X if discover() did so for training.
        #
        # C4: build ONE original-space predictor from the exact transform that
        # discover() recorded (per-column x_log_flags + y_log).  This replaces
        # the old local re-derivation (a hard-coded >6 OOM rule that disagreed
        # with discover()'s thresholds and never inverted a log-scaled y).
        # The formula is in *safe* variable names, so use res["formula"], not
        # the sanitizer-restored best_expr_raw.
        from hypatiax.core.r2_canonical import r2_detail as _r2_detail
        extrap_r2_raw, extrap_r2_status = {}, {}
        extrap_r2, extrap_rmse, extrap_mae = {}, {}, {}
        _x_log_flags = res.get("x_log_flags") or [False] * len(safe_var_names)
        _y_log       = bool(res.get("y_log", False))
        _predict     = None
        _predictor_valid = None
        _ood_note    = None   # why extrap metrics are None (None = predictor built fine)
        try:
            import sympy as _sp_ood
            from hypatiax.core.constants import PHYSICAL_CONSTANTS as _PHYS_CONST
            if _formula_parse_error is not None:
                raise ValueError(f"invalid engine formula annotation: {_formula_parse_error}")
            if str(_formula_safe).strip() in ("", "N/A", "None"):
                # sympify("N/A") parses as sympy.N / Symbol('A') -> misleading TypeError
                raise _NoCredibleCandidate(f"engine returned formula {_formula_safe!r}")
            _expr_sym = _sp_ood.sympify(
                HybridDiscoverySystem._normalise_expression_numeric(_formula_safe),
                locals={_n: _sp_ood.Symbol(_n) for _n in safe_var_names},
            )
            _expr_sym = _apply_x_normalization_scales(
                _expr_sym, _x_normalization_scales
            )
            # Persist a clean, original-input-space expression rather than
            # leaking the engine's human-readable annotation into result rows.
            best_expr_raw = sanitizer.restore(str(_expr_sym))
            complexity = len(best_expr_raw) if best_expr_raw not in ("N/A", "") else None
            _predict = _hs_mod._make_original_space_predictor(
                _expr_sym, safe_var_names, safe_var_names,
                _x_log_flags, _y_log,
                [HybridDiscoverySystem._TRIG_NUMERIC_FUNCS, "numpy"],
                constants=_PHYS_CONST,
            )
            if _predict is None:
                _predictor_valid = False
                _ood_note = ("predictor unavailable: formula references non-input symbols "
                             f"(engineered features): {_formula_safe!r}")
                print(f"  [hypatia] WARN {eq['name']}: {_ood_note}")
        except _NoCredibleCandidate as ee:
            _predictor_valid = False
            _ood_note = f"no credible candidate: {ee}"
            print(f"  [hypatia] WARN {eq['name']}: {_ood_note}")
            _predict = None
        except Exception as ee:
            _predictor_valid = False
            _ood_note = f"predictor build failed: {type(ee).__name__}: {ee}"
            print(traceback.format_exc())
            print(f"  [hypatia] WARN {eq['name']}: {_ood_note}")
            _predict = None

        for regime_name, (X_e, y_e) in extrap_sets.items():
            if _predict is None:
                extrap_r2[regime_name]   = None
                extrap_rmse[regime_name] = None
                extrap_mae[regime_name] = None
                continue
            try:
                y_pred = np.asarray(_predict(X_e), dtype=float)
                extrap_r2[regime_name]   = _safe_r2(y_e, y_pred)
                extrap_rmse[regime_name] = _safe_rmse(y_e, y_pred)
                extrap_mae[regime_name] = _safe_mae(y_e, y_pred)
                extrap_r2_raw[regime_name], extrap_r2_status[regime_name] = _r2_detail(y_e, y_pred)
            except Exception as ee:
                dbg(f"extrap eval failed ({regime_name}): {ee}")
                extrap_r2[regime_name]   = None
                extrap_rmse[regime_name] = None
                extrap_mae[regime_name] = None

        # Outer test rows were generated before any fitting and are never used
        # for fitting, routing, model selection, or threshold selection.
        test_r2 = test_rmse = test_mae = None
        _test_eval_error = None if _predict is not None else _ood_note
        if _predict is not None:
            try:
                _test_pred = np.asarray(_predict(X_test), dtype=float).reshape(-1)
                _predictor_valid = bool(
                    _test_pred.shape == np.asarray(y_test).reshape(-1).shape
                    and np.isfinite(_test_pred).all()
                )
                if not _predictor_valid:
                    _test_eval_error = "predictor output is non-finite or not row-aligned with outer test"
                else:
                    test_r2 = _safe_r2(y_test, _test_pred)
                    test_rmse = _safe_rmse(y_test, _test_pred)
                    test_mae = _safe_mae(y_test, _test_pred)
            except Exception as _test_exc:
                _predictor_valid = False
                _test_eval_error = f"{type(_test_exc).__name__}: {_test_exc}"
                dbg(f"outer test evaluation failed: {_test_eval_error}")

        _primary_test_ok = all(
            value is not None and np.isfinite(float(value))
            for value in (train_r2, train_rmse, test_r2, test_rmse, test_mae)
        )
        if not _primary_test_ok and _test_eval_error is None:
            _test_eval_error = "non_finite_or_missing_primary_test_metric"
        def _f(v):
            if v is None: return "N/A"
            try: return f"{float(v):.4f}" if np.isfinite(float(v)) else "N/A"
            except Exception: return "N/A"

        print(
            f"  [hypatia] {best_expr_raw[:55]}  R²={_f(train_r2)}  "
            f"extrap(near={_f(extrap_r2.get('near'))} "
            f"med={_f(extrap_r2.get('medium'))} "
            f"far={_f(extrap_r2.get('far'))})  {sr_time:.1f}s"
            f"  scale_log={scale_log}  llm={res.get('llm_mode','none')}"
        )
        from hypatiax.core.llm_meta import llm_meta
        _llm_m = llm_meta(res)   # real LLM time/expression/confidence from the engine
        _scientific_audit = res.get("candidate_validation")
        if not isinstance(_scientific_audit, dict):
            # Fallback audit for compatibility with older engine result schemas.
            _scientific_audit = audit_core15_expression(eq, best_expr_raw, eq_seed)
        _llm_attempts = list(res.get("llm_attempt_info") or [])
        _physics_telemetry = res.get("physics_fallback_telemetry")
        _protocol_source = dict(res)
        # Project the per-invocation ledger from the actual engine attempt record.
        # Aggregate request counts across attempts; retain exact provenance from
        # the latest attempt that reached replay or provider execution.
        _ledger_attempts = [
            item for item in _llm_attempts
            if isinstance(item, dict)
            and item.get("llm_response_source") in {
                "live_api_response", "live_api_error", "replay_cache"
            }
        ]
        if _ledger_attempts:
            _ledger = _ledger_attempts[-1]
            _protocol_source.update({
                "llm_model": _ledger.get("llm_model"),
                "llm_prompt_sha256": _ledger.get("llm_prompt_sha256"),
                "llm_response_source": _ledger.get("llm_response_source"),
                "llm_provider_request_count": sum(
                    int(item.get("llm_provider_request_count") or 0)
                    for item in _ledger_attempts
                ),
                "llm_sdk_max_retries": _ledger.get("llm_sdk_max_retries"),
                "llm_sdk_retries_disabled": _ledger.get("llm_sdk_retries_disabled"),
                "llm_temperature_requested": _ledger.get("llm_temperature_requested"),
                "llm_temperature_sent": _ledger.get("llm_temperature_sent"),
                "llm_max_tokens_requested": _ledger.get("llm_max_tokens_requested"),
                "llm_parsed_candidate_count": _ledger.get("llm_parsed_candidate_count"),
                "llm_returned_candidate_count": _ledger.get("llm_returned_candidate_count"),
                "llm_response_replayed": _ledger.get("llm_response_replayed"),
            })
        _protocol_source.update({
            "predictor_valid": _predictor_valid,
            "timed_out": res.get("timed_out"),
            "fallback_failed": (
                bool(_physics_telemetry.get("attempted") is True and _physics_telemetry.get("success") is False)
                if isinstance(_physics_telemetry, dict) else None
            ),
            "failure_reason": _test_eval_error or (
                _physics_telemetry.get("error") if isinstance(_physics_telemetry, dict) else None
            ),
        })
        _protocol_events = build_integrated_protocol_events(_protocol_source)
        def _sum_attempt_usage(field):
            values = [item.get(field) for item in _llm_attempts if isinstance(item, dict)]
            values = [int(value) for value in values if isinstance(value, (int, np.integer)) and not isinstance(value, bool)]
            return sum(values) if values else (0 if field == "llm_provider_request_count" else None)
        return {
            "condition":             condition,
            "completed":             True,
            "fit_status":            "success" if res.get("success", False) else "failed",
            "evaluation_status":     "success" if _primary_test_ok else "failed",
            "evaluation_error":      _test_eval_error,
            "success":               bool(res.get("success", False) and _primary_test_ok),
            "timed_out":             res.get("timed_out"),
            "excluded_from_timing":  False,
            "train_r2":              train_r2,
            "train_rmse":            train_rmse,
            "test_r2":               test_r2,
            "test_rmse":             test_rmse,
            "test_mae":              test_mae,
            "test_scope":            "untouched_outer_test",
            "extrap_r2_near":        extrap_r2.get("near"),
            "extrap_r2_medium":      extrap_r2.get("medium"),
            "extrap_r2_far":         extrap_r2.get("far"),
            "extrap_r2_raw":         {r: extrap_r2_raw.get(r) for r in ("near", "medium", "far")},
            "extrap_r2_status":      {r: extrap_r2_status.get(r) for r in ("near", "medium", "far")},
            "extrap_rmse_near":      extrap_rmse.get("near"),
            "extrap_rmse_medium":    extrap_rmse.get("medium"),
            "extrap_rmse_far":       extrap_rmse.get("far"),
            "extrap_mae_near":        extrap_mae.get("near"),
            "extrap_mae_medium":      extrap_mae.get("medium"),
            "extrap_mae_far":         extrap_mae.get("far"),
            "sr_time_s":             sr_time,
            "llm_time_s":            _llm_m["llm_time_s"],
            "total_time_s":          sr_time,  # discover() wall time includes LLM; llm_time_s is a subset.
            "best_expression":       best_expr_raw,
            "formula_display_annotation": _formula_display_annotation,
            "x_normalization_scales": _x_normalization_scales,
            "complexity":            complexity,
            "llm_expression":        _llm_m["llm_expression"],
            "llm_confidence":        _llm_m["llm_confidence"],
            # v5.4 provenance extras
            "engine_version":        HybridDiscoverySystem.VERSION,
            "scale_log":             scale_log,
            "rmse_original_units":   train_rmse,
            "llm_mode_used":         res.get("llm_mode", "none"),
            "structural_risk_flag":  bool(res.get("structural_risk_flag", False)),
            "structural_risk_tokens": list(res.get("structural_risk_tokens", [])),
            "complexity_routing_enabled": bool(res.get("complexity_routing_enabled", True)),
            "routing_reason":        res.get("routing_reason"),
            "discovery_report":       res.get("discovery_report"),  # lossless engine audit report
            "protocol_events":        _protocol_events,
            "candidate_selection_telemetry": res.get("candidate_selection_telemetry"),
            "physics_fallback_telemetry": _physics_telemetry,
            "timed_out":             res.get("timed_out"),
            "predictor_valid":       _predictor_valid,
            "selected_route":        res.get("selected_route"),
            "selected_candidate_id":  res.get("selected_candidate_id"),
            "selected_predictor_identity": res.get("selected_predictor_identity"),
            "protocol_events_required": True,
            "llm_attempted":         bool(res.get("llm_attempted", False)),
            "llm_called":            bool(res.get("llm_called", False)),   # verified live response
            "llm_proposal_generated": bool(res.get("llm_proposal_generated", False)),
            "llm_response_replayed": bool(res.get("llm_response_replayed", False)),
            "llm_attempt_info": _llm_attempts,
            "llm_provider_request_count": _sum_attempt_usage("llm_provider_request_count"),
            "llm_input_tokens": _sum_attempt_usage("llm_input_tokens"),
            "llm_output_tokens": _sum_attempt_usage("llm_output_tokens"),
            "llm_cache_read_input_tokens": _sum_attempt_usage("llm_cache_read_input_tokens"),
            "llm_cache_creation_input_tokens": _sum_attempt_usage("llm_cache_creation_input_tokens"),
            "llm_cost_usd": None,  # Requires a versioned model-price schedule; never guessed.
            "bypass_kind":           res.get("bypass_kind", "none"),       # B2
            # AUDIT L52: provenance the gate (01_provenance_gate.py) needs. Conservative:
            # "live" only when the LLM was called and the engine reported no bypass.
            "llm_source":            (res.get("llm_source")
                                      or ("live" if (res.get("llm_called") and res.get("bypass_kind", "none") in ("none", "live", None))
                                          else (res.get("bypass_kind") if res.get("llm_called") else None))),
            "llm_enabled":           bool(_use_llm),
            "llm_model":             MODEL_STRING,
            "llm_temperature":       LLM_TEMPERATURE,
            "llm_temperature_requested": res.get("llm_temperature_requested"),
            "llm_temperature_sent":      res.get("llm_temperature_sent"),
            "wall_clock_budget_s":   wall_clock_limit,        # AUDIT C1: unequal arms are disclosed per row
            "pysr_attempts_allowed": _retries,
            "search_profile":        SEARCH_PROFILE,
            "search_overrides":      _ov,
            "search_diagnostics":    _diag,
            "validation_score":      res.get("validation_score"),
            "ood_predictor_note":    _ood_note,    # None when extrap metrics were computed
            "sanitized_vars":        dict(sanitizer.fwd),   # {} when no variable was renamed
            # v3c-derived pathology labels are audit-only; they do not gate or
            # alter the formula, predictions, metrics, or ablation accounting.
            "formula_pathology_reasons": formula_pathology_reasons(best_expr_raw),
            # Scientific validity is separate from pipeline completion and
            # predictive metrics; the audit uses declared inputs/ranges only.
            "scientific_validation": _scientific_audit,
            "scientific_status": (
                "pass" if _scientific_audit.get("eligible") else "failed"
            ),
        }

    # =========================================================================
    # Branch B: pysr_only — raw PySRRegressor (clean baseline; FIX-EQ9 adds a
    # declared-structure search only for contracts listed in
    # _PYSR_ONLY_DECLARED_STRUCTURE)
    # =========================================================================
    _structure = pysr_only_structure_for(eq["name"])
    try:
        # Positivity (and therefore fractional-power admissibility) is checked
        # on every split the model will ever be evaluated on, before fitting.
        _fit_X_train = _pysr_only_structure_inputs(_structure, X_train, eq["vars"])
        _pysr_only_structure_inputs(_structure, X_test, eq["vars"])
        for _X_e, _ in extrap_sets.values():
            _pysr_only_structure_inputs(_structure, _X_e, eq["vars"])
        _fit_var_names = _pysr_only_structure_names(_structure, safe_var_names, eq["vars"])
        model = make_pysr(
            warm_start_expr = None,
            seed            = eq_seed,
            niterations     = _niter,
            timeout_secs    = _timeout,
            populations     = _pops,
            extra_binary_operators = (_structure or {}).get("extra_binary_operators"),
            operator_constraints   = (_structure or {}).get("operator_constraints"),
            unary_operators_override = (_structure or {}).get("unary_operators"),
        )
    except Exception as _build_exc:
        return _build_error_result(
            "pysr_only", f"model construction failed: {type(_build_exc).__name__}: {_build_exc}", 0.0
        )
    if _structure is not None:
        _positive_inputs = (
            ", ".join(_structure["variables"])
            if _structure["kind"] == "gravity_product_inverse_square_invariant"
            else _structure["variable"]
        )
        print(f"  [pysr_only] declared structure: {_structure['feature']} = "
              f"{_structure['definition']}  (+binary {_structure['extra_binary_operators']}; "
              f"unary {_structure.get('unary_operators', 'default')}; "
              f"{_positive_inputs} > 0 verified on train/test/extrapolation)")
    _selected_index = None

    def _predict_pysr(X_value):
        return model.predict(
            _pysr_only_structure_inputs(_structure, X_value, eq["vars"]),
            index=_selected_index,
        )

    t_sr = time.time()
    try:
        with _Timeout(wall_clock_limit):
            model.fit(_fit_X_train, y_train, variable_names=_fit_var_names)
        sr_time = time.time() - t_sr
    except TimeoutError:
        sr_time = time.time() - t_sr
        print(f"  [pysr_only] ⏰ TIMEOUT after {sr_time:.1f}s")
        return _build_timeout_result("pysr_only", sr_time)
    except Exception as e:
        sr_time = time.time() - t_sr
        print(f"  [pysr_only] ❌ ERROR: {e}")
        return _build_error_result("pysr_only", str(e), sr_time)

    test_r2 = test_rmse = test_mae = None
    _evaluation_error = None
    _pysr_selection = None
    _feature_expr = None
    _scientific_audit = None
    try:
        def _input_expression(index):
            return sanitizer.restore(_pysr_only_expression_in_inputs(
                _structure, model.sympy(index), safe_var_names, eq["vars"]
            ))

        # Selection uses training loss + declared-domain gate only, so it is
        # fixed before any holdout or extrapolation prediction below.
        _candidates = [(None, float("nan"), _input_expression(None))]
        _eqs_df = getattr(model, "equations_", None)
        if _eqs_df is not None and len(_eqs_df):
            for _position in range(len(_eqs_df)):
                try:
                    _candidates.append((
                        _position,
                        float(_eqs_df.iloc[_position]["loss"]),
                        _input_expression(_position),
                    ))
                except Exception as _cand_exc:
                    dbg(f"pysr_only: skip Pareto member {_position}: {_cand_exc}")
        (_selected_index, best_expr, _scientific_audit,
         _pysr_selection) = select_gated_pysr_equation(eq, eq_seed, _candidates)
        _feature_expr = str(model.sympy(_selected_index))
        if _pysr_selection["selected"] != "pysr_default":
            print(f"  [pysr_only] scientific gate: default rejected "
                  f"({'; '.join(_pysr_selection['default_rejection_reasons'])[:200]}) → "
                  f"{_pysr_selection['selected']}")

        y_pred_train = _predict_pysr(X_train)
        train_r2     = _safe_r2(y_train, y_pred_train)
        train_rmse   = _safe_rmse(y_train, y_pred_train)
        _test_pred   = np.asarray(_predict_pysr(X_test), dtype=float).reshape(-1)
        test_r2      = _safe_r2(y_test, _test_pred)
        test_rmse    = _safe_rmse(y_test, _test_pred)
        test_mae     = _safe_mae(y_test, _test_pred)

        from hypatiax.core.r2_canonical import r2_detail as _r2_detail
        extrap_r2_raw, extrap_r2_status = {}, {}
        extrap_r2, extrap_rmse, extrap_mae = {}, {}, {}
        for regime_name, (X_e, y_e) in extrap_sets.items():
            y_pred_e                  = _predict_pysr(X_e)
            extrap_r2[regime_name]    = _safe_r2(y_e, y_pred_e)
            extrap_rmse[regime_name]  = _safe_rmse(y_e, y_pred_e)
            extrap_mae[regime_name]   = _safe_mae(y_e, y_pred_e)
            extrap_r2_raw[regime_name], extrap_r2_status[regime_name] = _r2_detail(y_e, y_pred_e)

        try:
            complexity = int(model.get_best(_selected_index)["complexity"])
        except Exception:
            eqs_df     = model.equations_
            complexity = int(eqs_df.loc[eqs_df["loss"].idxmin(), "complexity"])
    except Exception as _eval_exc:
        _evaluation_error = f"{type(_eval_exc).__name__}: {_eval_exc}"
        traceback.print_exc()
        train_r2 = train_rmse = None
        test_r2 = test_rmse = test_mae = None
        extrap_r2   = {r: None for r, _ in EXTRAP_REGIMES}
        extrap_r2_raw, extrap_r2_status = {}, {}
        extrap_rmse = {r: None for r, _ in EXTRAP_REGIMES}
        extrap_mae = {r: None for r, _ in EXTRAP_REGIMES}
        best_expr   = "evaluation_error"
        complexity  = None

    def _f(v): return f"{v:.4f}" if v is not None and np.isfinite(v) else "N/A"
    total_time = time.time() - t_sr   # llm_time=0 for pysr_only
    print(
        f"  [pysr_only] train_R²={_f(train_r2)}  "
        f"extrap(near={_f(extrap_r2.get('near'))} "
        f"med={_f(extrap_r2.get('medium'))} "
        f"far={_f(extrap_r2.get('far'))})  time={total_time:.1f}s"
    )
    _primary_eval_ok = all(
        value is not None and np.isfinite(float(value))
        for value in (train_r2, train_rmse, test_r2, test_rmse, test_mae)
    )
    if not _primary_eval_ok and _evaluation_error is None:
        _evaluation_error = "non_finite_or_missing_primary_metric"
    if _scientific_audit is None or best_expr == "evaluation_error":
        _scientific_audit = audit_core15_expression(eq, best_expr, eq_seed)
    print(f"  [pysr_only] scientific_status="
          f"{'pass' if _scientific_audit.get('eligible') else 'failed'}  expr={best_expr[:80]}")
    return {
        "condition":             "pysr_only",
        "completed":             True,
        "fit_status":            "success",
        "evaluation_status":     "success" if (_evaluation_error is None and _primary_eval_ok) else "failed",
        "evaluation_error":      _evaluation_error,
        "success":               bool(_evaluation_error is None and _primary_eval_ok),
        "timed_out":             False,
        "excluded_from_timing":  False,
        "train_r2":              train_r2,
        "train_rmse":            train_rmse,
        "test_r2":               test_r2,
        "test_rmse":             test_rmse,
        "test_mae":              test_mae,
        "test_scope":            "untouched_outer_test",
        "extrap_r2_near":        extrap_r2.get("near"),
        "extrap_r2_medium":      extrap_r2.get("medium"),
        "extrap_r2_far":         extrap_r2.get("far"),
        "extrap_r2_raw":         {r: extrap_r2_raw.get(r) for r in ("near", "medium", "far")},
        "extrap_r2_status":      {r: extrap_r2_status.get(r) for r in ("near", "medium", "far")},
        "extrap_rmse_near":      extrap_rmse.get("near"),
        "extrap_rmse_medium":    extrap_rmse.get("medium"),
        "extrap_rmse_far":       extrap_rmse.get("far"),
        "extrap_mae_near":        extrap_mae.get("near"),
        "extrap_mae_medium":      extrap_mae.get("medium"),
        "extrap_mae_far":         extrap_mae.get("far"),
        "sr_time_s":             sr_time,
        "llm_time_s":            0.0,
        "total_time_s":          total_time,
        "best_expression":       best_expr,
        "formula_pathology_reasons": formula_pathology_reasons(best_expr),
        "scientific_validation": _scientific_audit,
        "scientific_status": (
            "pass" if _scientific_audit.get("eligible") else "failed"
        ),
        "complexity":            complexity,
        "llm_expression":        None,
        "llm_confidence":        None,
        "llm_called":            False,    # B2: pysr_only baseline never calls the LLM
        "wall_clock_budget_s":   wall_clock_limit,   # AUDIT C1
        "pysr_attempts_allowed": 1,
        "bypass_kind":           "none",
        # FIX-EQ9: auditable search/selection provenance for the baseline arm.
        "pysr_declared_structure": _structure,
        "pysr_feature_expression": _feature_expr,
        "pysr_selection":          _pysr_selection,
    }


# ── Shared timeout / error result builders ────────────────────────────────────

def _build_timeout_result(condition: str, sr_time: float) -> dict:
    base = dict.fromkeys(
        ["train_r2", "train_rmse",
         "extrap_r2_near", "extrap_r2_medium", "extrap_r2_far",
         "extrap_rmse_near", "extrap_rmse_medium", "extrap_rmse_far",
         "llm_expression", "llm_confidence", "complexity"],
        None,
    )
    return {
        **base,
        "condition":            condition,
        "completed":            True,
        "fit_status":           "timeout",
        "evaluation_status":    "not_run",
        "success":              False,
        "timed_out":            True,
        "predictor_valid":       None,
        "failure_reason":        "wall_clock_timeout_before_predictor_validation",
        "excluded_from_timing": True,
        "sr_time_s":            sr_time,
        "llm_time_s":           0.0,
        "total_time_s":         sr_time,
        "best_expression":      "TIMED_OUT",
        "llm_called":           False,
        "bypass_kind":          "none",
    }


def _build_error_result(condition: str, error: str, sr_time: float) -> dict:
    base = dict.fromkeys(
        ["train_r2", "train_rmse",
         "extrap_r2_near", "extrap_r2_medium", "extrap_r2_far",
         "extrap_rmse_near", "extrap_rmse_medium", "extrap_rmse_far",
         "llm_expression", "llm_confidence", "complexity"],
        None,
    )
    return {
        **base,
        "condition":            condition,
        "completed":            True,
        "fit_status":           "error",
        "evaluation_status":    "not_run",
        "success":              False,
        "timed_out":            False,
        "excluded_from_timing": False,
        "error":                error,
        "sr_time_s":            sr_time,
        "llm_time_s":           0.0,
        "total_time_s":         sr_time,
        "best_expression":      "ERROR",
        "llm_called":           False,
        "bypass_kind":          "none",
    }

print("✅ run_condition ready — hypatia → HybridDiscoverySystem v5.1 | pysr_only → raw PySR")

# =============================================================================
# §16 · Main experiment loop
# =============================================================================

def _checkpoint_reproducibility_manifest() -> dict:
    """Capture the complete offline-verifiable Core-15 execution identity."""
    import importlib.metadata as _metadata
    import platform as _platform
    import hypatiax.tools.symbolic.symbolic_engine as _symbolic_engine
    _prompt_method = _symbolic_engine.IntegratedLLMEngine._build_prompt
    _prompt_hash = hashlib.sha256(inspect.getsource(_prompt_method).encode("utf-8")).hexdigest()
    _contracts_source = inspect.getsourcefile(audit_core15_expression)
    _root = Path(__file__).resolve().parents[3]
    _requirements = _root / "requirements.txt"
    if not _requirements.is_file(): raise RuntimeError("Core-15 reproducibility freeze requires the pinned requirements.txt")
    _dependency_hash = hashlib.sha256(_requirements.read_bytes()).hexdigest()
    _source_paths = {"benchmark": Path(__file__).resolve(), "hybrid_engine": Path(_V50_PATH).resolve() if _V50_PATH else None,
                     "contracts": Path(_contracts_source).resolve() if _contracts_source else None,
                     "symbolic_engine": Path(inspect.getsourcefile(_symbolic_engine)).resolve(),
                     "pca_split_utility": Path(inspect.getsourcefile(pca_directed_split)).resolve(),
                     "llm_call": _root / "hypatiax" / "core" / "llm_call.py"}
    _source_hashes = {}
    for _label, _path in _source_paths.items():
        if _path is None or not _path.is_file(): raise RuntimeError(f"Core-15 reproducibility source is missing: {_label}")
        _source_hashes[_label] = hashlib.sha256(_path.read_bytes()).hexdigest()
    _distributions = ("anthropic", "numpy", "scipy", "scikit-learn", "sympy", "pysr", "torch", "psutil", "julia", "juliacall", "juliapkg")
    _installed = {}
    for _name in _distributions:
        try: _installed[_name] = _metadata.version(_name)
        except _metadata.PackageNotFoundError as _exc: raise RuntimeError(f"Cannot identify installed dependency {_name}") from _exc
    _model_build_id = os.environ.get("LLM_PROVIDER_MODEL_BUILD_ID") or None
    _config = {"seed": SEED, "populations": POPULATIONS, "niterations": NITERATIONS,
        "pysr_timeout_s": PYSR_TIMEOUT_SECS, "method_timeout_s": TIMEOUT_SECS,
        "hypatia_max_retries": _HYPATIA_MAX_RETRIES, "post_process_budget_s": _POST_PROC_BUDGET,
        "hypatia_wall_clock_s": HYPATIA_WALL_CLOCK, "pysr_wall_clock_s": PYSR_ONLY_WALL_CLOCK,
        "llm_enabled": bool(os.environ.get("ANTHROPIC_API_KEY", "").startswith("sk-")),
        "model_identifier": MODEL_STRING, "provider_model_build_id": _model_build_id,
        "temperature": LLM_TEMPERATURE, "max_tokens": 2000,
        # Keep the archived protocol identity identical across arm-isolated workers.
        # The selected arm is recorded in the worker marker, not in this shared manifest.
        "conditions": list(CONDITIONS), "worker_condition": None, "search_profile": SEARCH_PROFILE,
        "search_overrides": {name: search_overrides_for(name) for name in _PHYSICS_BOOST_EQS},
        "pysr_only_declared_structure": {
            name: pysr_only_structure_for(name) for name in sorted(_PYSR_ONLY_DECLARED_STRUCTURE)
        },
        "pysr_only_selection_policy": "pysr_default_then_lowest_training_loss_gate_passing",
        "physics_fallback_enabled": False,
        "llm_execution_controls": core15_llm_execution_controls(
            dict(os.environ), engine_max_retries=_HYPATIA_MAX_RETRIES,
            llm_candidates_default=3,
        ),
        "data": {"n": 200, "noise": 0.05, "holdout_fraction": float(EXP1_TEST_SIZE),
                 "split_method": EXP1_SPLIT_METHOD, "split_label": EXP1_SPLIT_LABEL,
                 "split_protocol_version": 1, "ood_n": 100},
        "flags": {key: os.environ.get(key) for key in ("HYPATIAX_DISABLE_HARDCODED", "HYPATIAX_DISABLE_PROMPT_HINTS",
            "HYPATIAX_R2_SIGN_FLIP", "HYPATIAX_ALLOW_LEGACY", "HYPATIAX_HOLDOUT", "HYPATIAX_STRICT",
            "MAX_COMPLEXITY", "ANTHROPIC_BASE_URL", "JULIA_PROJECT", "JULIA_DEPOT_PATH", "JULIA_NUM_THREADS",
            "PYTHONHASHSEED", "PYTHON_JULIACALL_HANDLE_SIGNALS")}}
    return build_core15_reproducibility_manifest({
        "model_identifier": MODEL_STRING,
        "model_identifier_kind": "provider_build_pinned" if _model_build_id else "provider_alias_or_versioned_id",
        "provider_model_build_id": _model_build_id,
        "provider_build_identity_note": ("Explicit provider build identifier supplied by LLM_PROVIDER_MODEL_BUILD_ID." if _model_build_id else
            "Provider did not expose an immutable build identifier; this pins the requested model identifier, not mutable backend weights."),
        "prompt_template_sha256": _prompt_hash, "prompt_template_source": "IntegratedLLMEngine._build_prompt source",
        "dependency_manifest_path": "requirements.txt", "dependency_manifest_sha256": _dependency_hash,
        "runtime": {"python_version": _platform.python_version(), "python_implementation": _platform.python_implementation(),
                    "platform_system": _platform.system(), "platform_machine": _platform.machine()},
        "installed_packages": _installed, "experiment_config": _config, "sources_sha256": _source_hashes})


def _checkpoint_protocol_signature() -> str:
    """Return the digest of the complete Core-15 reproducibility manifest."""
    return _checkpoint_reproducibility_manifest()["fingerprint_sha256"]


def run_experiment():
    all_results = load_checkpoint(CKPT_PATH)
    reproducibility_manifest = _checkpoint_reproducibility_manifest()
    if all_results:
        _manifest_errors = validate_core15_reproducibility_manifest(all_results, reproducibility_manifest)
        if _manifest_errors: raise RuntimeError("Core-15 checkpoint resume blocked: " + "; ".join(_manifest_errors) + " Use a fresh checkpoint path.")
    else: all_results["__reproducibility_manifest__"] = reproducibility_manifest
    protocol_signature = reproducibility_manifest["fingerprint_sha256"]

    # Smoke-test / partial-run support from env vars
    _n_core15 = os.environ.get("N_CORE15_TASKS")
    _one_eq   = os.environ.get("ONE_EQUATION", "0") == "1"
    _n_run    = int(_n_core15) if _n_core15 is not None else (1 if _one_eq else len(CORE_15))
    _CORE_15_RUN = CORE_15[:_n_run]
    if _n_run < len(CORE_15):
        print(f"⚠  Smoke-test: running {_n_run}/{len(CORE_15)} equations")

    # ---------------------------------------------------------------------------
    # Shard partitioning
    # ---------------------------------------------------------------------------
    # Primary mechanism: SHARD_INDEX + N_SHARDS environment variables.
    # The CI sets these for every worker; index-based round-robin guarantees
    # every equation is covered by exactly one shard, regardless of slug names.
    #
    # Legacy / override mechanism: DOMAIN_FILTER (or PENDING_IDS) accepts
    # a JSON array or space/comma string of slugs.  When the slugs match Core-15
    # domain or name strings they override the index-based split.
    #
    # NOTE on the current CI: the Plan script assigns DEFI_TASKS slugs
    # (amm, risk_var, liquidity, expected_shortfall, liquidation, risk, lending,
    # staking, trading, derivatives) to exp1_ablation shards.  These slugs were
    # copied from exp1 (DeFi benchmark) and do NOT cover the 9 Chemistry/Biology/
    # Physics equations in Core-15.  Index-based sharding is therefore the
    # correct default; the slug map below handles the DEFI_TASKS slugs so that
    # if the Plan is not updated the DeFi equations are still correctly partitioned.
    #
    # Environment variables:
    #   SHARD_INDEX  – 0-based shard number  (default: 0)
    #   N_SHARDS     – total number of shards (default: 1)
    #   DOMAIN_FILTER / PENDING_IDS – optional slug override (see above)

    _shard_index = int(os.environ.get("SHARD_INDEX", os.environ.get("SHARD", 0)))
    _n_shards    = int(os.environ.get("N_SHARDS", 1))
    if _n_shards < 1 or not (0 <= _shard_index < _n_shards):
        raise ValueError(
            f"Invalid shard assignment: SHARD_INDEX={_shard_index}, N_SHARDS={_n_shards}"
        )

    # Check for a slug-based override first.
    _domain_filter_raw = (
        os.environ.get("DOMAIN_FILTER", "").strip()
        or os.environ.get("PENDING_IDS", "").strip()
    )
    _shard_slugs: list[str] = []
    if _domain_filter_raw:
        _stripped = _domain_filter_raw.strip()
        if _stripped.startswith("["):
            try:
                import json as _json
                _shard_slugs = [s.lower() for s in _json.loads(_stripped)]
            except Exception:
                _shard_slugs = [s.lower() for s in _stripped.strip("[]").replace(",", " ").split()]
        else:
            _shard_slugs = [s.lower().strip(",") for s in _stripped.replace(",", " ").split()]
        _shard_slugs = [s for s in _shard_slugs if s]

    # Map domain slugs (from Plan script) to Core-15 equation name keywords.
    # Slugs not in this map fall back to substring matching on domain+name.
    _SLUG_TO_EQ_KEYWORDS: dict[str, list[str]] = {
        # ── Canonical slugs (ci_runner.yml registry, current) ─────────────────
        "chemistry":          ["arrhenius", "henderson-hasselbalch", "rate law"],
        "biology":            ["allometric scaling", "michaelis-menten", "logistic growth"],
        "physics":            ["kinetic energy", "gravitational force", "ideal gas law"],
        "defi_amm":           ["impermanent loss", "price impact", "constant product"],
        "defi_risk":          ["value at risk", "liquidation price", "portfolio std dev"],
        # ── Legacy DEFI_TASKS slugs (ci_runner.yml registry, old) ─────────────
        # Kept for backwards-compatibility in case the Plan script is not yet updated.
        "amm":                ["impermanent loss", "price impact", "constant product"],
        "liquidity":          ["impermanent loss", "price impact", "constant product"],
        "risk_var":           ["value at risk"],
        "expected_shortfall": ["value at risk"],
        "liquidation":        ["liquidation price"],
        "risk":               ["portfolio std dev"],
        "lending":            [],   # no Core-15 equation
        "staking":            [],
        "trading":            [],
        "derivatives":        [],
    }

    if _shard_slugs:
        # Resolve slugs to equation name keywords, then filter _CORE_15_RUN
        _target_keywords: set[str] = set()
        _fallback_slugs:  list[str] = []
        for _slug in _shard_slugs:
            if _slug in _SLUG_TO_EQ_KEYWORDS:
                _target_keywords.update(_SLUG_TO_EQ_KEYWORDS[_slug])
            else:
                _fallback_slugs.append(_slug)

        def _eq_matches_slugs(eq: dict) -> bool:
            name_lower   = eq.get("name",   "").lower()
            domain_lower = eq.get("domain", "").lower()
            if any(kw == name_lower for kw in _target_keywords):
                return True
            haystack = domain_lower + " " + name_lower
            return any(fs in haystack for fs in _fallback_slugs)

        _CORE_15_RUN = [eq for eq in _CORE_15_RUN if _eq_matches_slugs(eq)]
        print(f"🔀 Shard filter (slug mode, slugs={_shard_slugs!r}): "
              f"{len(_CORE_15_RUN)}/{len(CORE_15)} equations selected"
              + (f" → {[eq['name'] for eq in _CORE_15_RUN]}"
                 if _CORE_15_RUN else " (valid idle shard: no Core-15 equations assigned)"))

    elif _n_shards > 1:
        # Index-based round-robin: shard i runs equations i, i+n, i+2n, …
        _CORE_15_RUN = [
            eq for j, eq in enumerate(_CORE_15_RUN)
            if j % _n_shards == _shard_index
        ]
        print(f"🔀 Shard filter (index mode, shard {_shard_index}/{_n_shards}): "
              f"{len(_CORE_15_RUN)}/{len(CORE_15)} equations selected"
              f" → {[eq['name'] for eq in _CORE_15_RUN]}")

    # A worker checkpoint is a shard-local artifact. Drop any unrelated legacy
    # rows before resuming so stale master entries cannot masquerade as work
    # performed by this shard or leak into its upload.
    if _shard_slugs or _n_shards > 1:
        _assigned_keys = {str(EQ_ID[eq["name"]]) for eq in _CORE_15_RUN}
        all_results = {k: v for k, v in all_results.items() if k == "__reproducibility_manifest__" or str(k) in _assigned_keys}

    print("=" * 65)
    print("EXPERIMENT 1: LLM ABLATION  (§10.6 Core-15)")
    print(f"Engine      : hybrid_system_v50_2 (v5.1)")
    print(f"Equations   : {len(_CORE_15_RUN)} assigned (Core-15 size {_n_run})  |  Conditions: {ACTIVE_CONDITIONS}")
    print(f"populations : {POPULATIONS}  |  iterations: {NITERATIONS}  |  timeout: {TIMEOUT_SECS}s")
    print(f"Resuming    : {sum(1 for k in all_results if not str(k).startswith("__"))} checkpointed equations")
    print("=" * 65)

    for eq in _CORE_15_RUN:
        # FIX-SHARDKEY: use the equation's true global CORE_15 index (via the
        # existing EQ_ID map), not its position within the shard-filtered
        # _CORE_15_RUN list. The previous `enumerate(_CORE_15_RUN)` produced
        # a 0-based LOCAL index that restarts at 0 for every shard -- e.g.
        # the "chemistry" shard's Arrhenius (local idx 0) and the
        # "defi_amm" shard's Impermanent Loss (local idx 0) both wrote to
        # checkpoint key "0", so merging shards silently overwrote one
        # equation's results with another's under the wrong name. This is
        # the root cause of the Arrhenius/Impermanent Loss, Henderson-
        # Hasselbalch/Price Impact, and Rate Law/Constant Product value
        # swaps found in exp1_rf01_mannwhitney.json (see discrepancy
        # addendum, Issue 14). Global indices are stable and collision-free
        # across shards by construction.
        eq_idx = EQ_ID[eq["name"]]
        eq_key = str(eq_idx)   # string key for JSON compatibility (FIX-KEY)
        dataset_override, dataset_fingerprint = build_core15_dataset_override(eq, SEED)
        entry = all_results.get(eq_key)
        if not isinstance(entry, dict) or entry.get("_protocol_signature") != protocol_signature:
            if isinstance(entry, dict):
                print(f"  ↻ [{eq_idx:02d}] checkpoint protocol changed; discarding stale equation record")
            entry = {
                "name": eq["name"],
                "domain": eq["domain"],
                "_protocol_signature": protocol_signature,
            }
            all_results[eq_key] = entry

        # A successful legacy checkpoint without a contemporaneous input fingerprint
        # cannot be retroactively certified. Refuse to mix it with newly fingerprinted work.
        _prior_arms = [entry.get(name) for name in ACTIVE_CONDITIONS]
        _has_prior_results = any(
            isinstance(row, dict) and row.get("completed") is True
            for row in _prior_arms
        )
        _prior_fingerprint = entry.get("dataset_fingerprint")
        if _has_prior_results and not isinstance(_prior_fingerprint, dict):
            raise RuntimeError(
                f"Existing completed results for {eq['name']} have no dataset fingerprint; "
                "use a fresh output directory to avoid certifying historical inputs retroactively."
            )
        if isinstance(_prior_fingerprint, dict) and _prior_fingerprint != dataset_fingerprint:
            raise RuntimeError(
                f"Dataset fingerprint mismatch for {eq['name']}; refusing to resume mixed inputs."
            )
        entry["dataset_fingerprint"] = dataset_fingerprint
        all_results[eq_key] = entry
        save_checkpoint(CKPT_PATH, all_results)

        # Failed terminal attempts are retained unless RETRY_FAILED=1 is explicit.
        _retry_failed = os.environ.get("HYPATIAX_RETRY_FAILED", "0") == "1"
        to_run = [
            c for c in ACTIVE_CONDITIONS
            if not (
                isinstance(entry.get(c), dict)
                and entry[c].get("completed") is True
                and (entry[c].get("success") is True or not _retry_failed)
            )
        ]
        if not to_run:
            print(f"✓ [{eq_idx:02d}] {eq['name']} — already done")
            continue

        print(f"\n{'─' * 60}")
        print(f"▶  [{eq_idx:02d}] {eq['name']}  [{eq['domain']}]")
        if eq.get("note"):
            print(f"   NOTE: {eq['note'][:100]}")
        print(f"{'─' * 60}")

        for cond in to_run:
            result = run_condition(
                eq, cond, seed=SEED,
                niterations=NITERATIONS,
                timeout_secs=TIMEOUT_SECS,
                populations=POPULATIONS,
                dataset_override=dataset_override,
            )
            entry[cond]          = result
            all_results[eq_key]  = entry
            save_checkpoint(CKPT_PATH, all_results)
            print(f"  ✓ {cond} saved to checkpoint")

        # Arrhenius failure-mode detection
        p_r2 = all_results[eq_key].get("pysr_only", {}).get("train_r2")
        h_r2 = all_results[eq_key].get("hypatia",   {}).get("train_r2")
        if (p_r2 and h_r2 and np.isfinite(p_r2) and np.isfinite(h_r2)
                and p_r2 - h_r2 > 0.05):
            print(f"\n  ⚠️  FAILURE MODE — {eq['name']}: "
                  f"HypatiaX R²={h_r2:.3f} < PySR-only R²={p_r2:.3f}  "
                  f"(Arrhenius pattern — document in §Analysis)")

    with open(RESULTS_PATH, "w") as f:
        json.dump(all_results, f, indent=2)
    n_done = sum(
        1 for v in all_results.values()
        if isinstance(v, dict) and v.get("_protocol_signature") == protocol_signature
        and all(isinstance(v.get(name), dict) and v[name].get("success") is True
                for name in ACTIVE_CONDITIONS)
    )
    print(f"\n✅ Results saved → {RESULTS_PATH}")
    print(
        f"   Successful in this assignment: {n_done}/{len(_CORE_15_RUN)} equations "
        f"(all active conditions: {', '.join(ACTIVE_CONDITIONS)})"
    )
    return all_results

# =============================================================================
# §17 · Summary table (console)
# =============================================================================

def print_summary(all_results: dict) -> None:
    print(f"\n{'─' * 80}")
    print(f"{'Eq':25s}  {'P_near':>7} {'H_near':>7}  {'P_med':>7} {'H_med':>7}  "
          f"{'P_far':>7} {'H_far':>7}  {'P_time':>8} {'H_time':>8}")
    print("─" * 80)

    def _f(v):
        if v is None: return "    N/A"
        try:
            fv = float(v)
            return f"{fv:7.4f}" if np.isfinite(fv) else "    N/A"
        except Exception:
            return "    N/A"

    H_far_all, P_far_all, speedups = [], [], []
    for eq_idx, eq in enumerate(CORE_15):
        res = all_results.get(str(eq_idx), {})
        p   = res.get("pysr_only", {}) or {}
        h   = res.get("hypatia",   {}) or {}
        p_metrics = p if p.get("success") is True and p.get("scientific_status") == "pass" else {}
        h_metrics = h if h.get("success") is True and h.get("scientific_status") == "pass" else {}
        pf  = p_metrics.get("extrap_r2_far")
        hf  = h_metrics.get("extrap_r2_far")
        pt  = p.get("total_time_s", 0) or 0
        ht  = h.get("total_time_s", 0) or 0
        print(
            f"{eq['name']:25s}  "
            f"{_f(p_metrics.get('extrap_r2_near'))} {_f(h_metrics.get('extrap_r2_near'))}  "
            f"{_f(p_metrics.get('extrap_r2_medium'))} {_f(h_metrics.get('extrap_r2_medium'))}  "
            f"{_f(pf)} {_f(hf)}  "
            f"{pt:>8.1f} {ht:>8.1f}"
        )
        if (p.get("success") is True and h.get("success") is True
                and p.get("scientific_status") == "pass"
                and h.get("scientific_status") == "pass"
                and pf is not None and hf is not None
                and np.isfinite(float(pf)) and np.isfinite(float(hf))):
            P_far_all.append(float(pf)); H_far_all.append(float(hf))
        if (p.get("success") is True and h.get("success") is True
                and pt and ht and not p.get("excluded_from_timing") and not h.get("excluded_from_timing")):
            speedups.append(pt / ht)

    if P_far_all:
        print("─" * 80)
        print(f"{'Mean (far OOD)':25s}  {'':>7} {'':>7}  {'':>7} {'':>7}  "
              f"{np.mean(P_far_all):7.4f} {np.mean(H_far_all):7.4f}")
    if speedups:
        print(f"\nSpeedup (PySR-time / HypatiaX-time):  "
              f"mean={np.mean(speedups):.2f}×  "
              f"median={np.median(speedups):.2f}×  n={len(speedups)}")

# =============================================================================
# §18 · RF-01 — Paired Wilcoxon + Mann-Whitney sensitivity (§10.6)
# =============================================================================

def _paired_rank_biserial(differences, tie_tolerance=0.0) -> float:
    """Matched-pairs rank-biserial correlation from signed Wilcoxon ranks."""
    from scipy.stats import rankdata
    delta = np.asarray(differences, dtype=float).reshape(-1)
    delta = delta[np.isfinite(delta)]
    delta = delta[np.abs(delta) > float(tie_tolerance)]
    if delta.size == 0:
        return 0.0
    ranks = rankdata(np.abs(delta), method="average")
    positive = float(np.sum(ranks[delta > 0]))
    negative = float(np.sum(ranks[delta < 0]))
    denominator = positive + negative
    return float((positive - negative) / denominator) if denominator else 0.0


def run_rf01(all_results: dict) -> None:
    from collections import defaultdict
    import textwrap
    from scipy import stats as scipy_stats

    ALPHA = 0.05

    H_far, P_far, pairs, skipped = [], [], [], []
    for eq_idx, eq in enumerate(CORE_15):
        res = all_results.get(str(eq_idx), {})
        p   = res.get("pysr_only", {}) or {}
        h   = res.get("hypatia",   {}) or {}
        pf  = p.get("extrap_r2_far")
        hf  = h.get("extrap_r2_far")
        if (p.get("success") is True and h.get("success") is True
                and pf is not None and hf is not None
                and np.isfinite(float(pf)) and np.isfinite(float(hf))):
            P_far.append(float(pf))
            H_far.append(float(hf))
            pairs.append((
                eq["name"], eq["domain"],
                p.get("extrap_r2_near"), h.get("extrap_r2_near"),
                p.get("extrap_r2_medium"), h.get("extrap_r2_medium"),
                pf, hf,
            ))
        else:
            reasons = []
            if p.get("success") is not True: reasons.append(f"P evaluation status={p.get('evaluation_status', 'legacy/failed')}")
            elif p.get("scientific_status") != "pass": reasons.append("P scientific validation did not pass")
            if h.get("success") is not True: reasons.append(f"H evaluation status={h.get('evaluation_status', 'legacy/failed')}")
            elif h.get("scientific_status") != "pass": reasons.append("H scientific validation did not pass")
            if pf is None or not np.isfinite(float(pf)): reasons.append(f"P far-R²={pf}")
            if hf is None or not np.isfinite(float(hf)): reasons.append(f"H far-R²={hf}")
            skipped.append((eq["name"], eq["domain"], "; ".join(reasons)))

    n_pairs = len(pairs)
    H_arr, P_arr = np.array(H_far), np.array(P_far)

    print(f"\nRF-01 pairs: {n_pairs}  skipped: {[s[0] for s in skipped] or 'none'}")
    if n_pairs < 3:
        print(f"⚠  Only {n_pairs} pair(s) — need ≥ 3 to compute statistics.")
        return

    U_gt,    p_gt    = scipy_stats.mannwhitneyu(H_far, P_far, alternative="greater")  # audit: ignore[S1] sensitivity check only; primary test is paired Wilcoxon + Holm
    U_two,   p_two   = scipy_stats.mannwhitneyu(H_far, P_far, alternative="two-sided")  # audit: ignore[S1] sensitivity check only; primary test is paired Wilcoxon + Holm
    try:
        if np.all(H_arr == P_arr):
            W_stat, p_wil, p_wil_gt = 0.0, 1.0, 1.0
        else:
            W_stat, p_wil = scipy_stats.wilcoxon(H_far, P_far, alternative="two-sided")
            _, p_wil_gt = scipy_stats.wilcoxon(H_far, P_far, alternative="greater")
            W_stat = float(W_stat)
    except Exception as e:
        W_stat = p_wil = p_wil_gt = None
        print(f"  Wilcoxon N/A: {e}")

    r_rb = _paired_rank_biserial(H_arr - P_arr)
    h_wins  = int(np.sum(H_arr > P_arr + 0.01))
    p_wins  = int(np.sum(P_arr > H_arr + 0.01))
    ties    = n_pairs - h_wins - p_wins
    # The design is paired (same equation, both arms): Wilcoxon signed-rank is
    # primary; Mann-Whitney is only an unpaired sensitivity check. If Wilcoxon
    # is unavailable, do not substitute the unpaired p-value as primary.
    P_PRIM   = float(p_wil_gt) if p_wil_gt is not None else None
    PRIM_TXT = (f"Wilcoxon signed-rank $W={W_stat:.0f}$, $p_{{H>P}}={p_wil_gt:.4f}$"
                if p_wil_gt is not None else "Wilcoxon unavailable; no primary p-value")
    IS_SIG  = bool(P_PRIM is not None and P_PRIM < ALPHA)

    print(f"\n{'═' * 72}")
    print("AGGREGATE STATISTICAL TESTS  (RF-01)")
    print(f"{'═' * 72}")
    print(f"  n (paired)                 : {n_pairs}")
    print(f"  H Far-R²  median/mean      : {np.median(H_arr):+.4f} / {np.mean(H_arr):+.4f}")
    print(f"  P Far-R²  median/mean      : {np.median(P_arr):+.4f} / {np.mean(P_arr):+.4f}")
    print(f"  H wins / ties / P wins     : {h_wins} / {ties} / {p_wins}")
    print(f"  PRIMARY: Wilcoxon p(H>P)   : {P_PRIM:.4f}" if P_PRIM is not None
          else "  PRIMARY: Wilcoxon p(H>P)   : N/A (Mann-Whitney remains sensitivity only)")
    print(f"  Mann-Whitney U (H > P)     : U={U_gt:.0f},  p={p_gt:.4f}")
    print(f"  Mann-Whitney U (two-sided) : U={U_two:.0f},  p={p_two:.4f}")
    if W_stat is not None:
        print(f"  Wilcoxon signed-rank       : W={W_stat:.0f}, p(2-sided)={p_wil:.4f},"
              f" p(H>P)={p_wil_gt:.4f}")
    print(f"  Paired rank-biserial r      : {r_rb:+.3f}")
    print(f"  Significant (α=0.05)       : {'YES ✅' if IS_SIG else 'NO ⚠'}")
    print(f"  Paper targets              : U=126, p=0.295 (Run A / seed=42 / pops=30)")

    # Sub-domain breakdown
    domain_data = defaultdict(lambda: {"h_wins": 0, "p_wins": 0, "ties": 0,
                                        "delta_sum": 0.0, "n": 0, "eqs": []})
    for (eq, dom, pn, hn, pm, hm, pf, hf) in pairs:
        delta = hf - pf
        d = domain_data[dom]
        d["n"] += 1; d["delta_sum"] += delta; d["eqs"].append(eq)
        if delta > 0.01:   d["h_wins"] += 1
        elif delta < -0.01: d["p_wins"] += 1
        else:               d["ties"] += 1

    driving_doms = [dom for dom, d in domain_data.items() if d["h_wins"] > d["p_wins"]]
    p_dom_doms   = [dom for dom, d in domain_data.items() if d["p_wins"] > d["h_wins"]]

    # Paper sentence
    if P_PRIM is None:
        sentence = (
            "The paired Wilcoxon primary test was unavailable for this comparison; "
            "no inferential significance conclusion is reported. Mann-Whitney is "
            "retained only as an unpaired sensitivity analysis."
        )
        verdict = "⚠️  PRIMARY TEST UNAVAILABLE"
    elif IS_SIG:
        sentence = (
            f"HypatiaX achieves significantly higher far-extrapolation $R^2$ than "
            f"PySR-only across the Core-15 benchmark "
            f"({PRIM_TXT}; Mann-Whitney sensitivity $U={U_gt:.0f}$, $p={p_gt:.4f}$, two-tailed $p={p_two:.4f}$, "
            f"$n={n_pairs}$; paired rank-biserial $r={r_rb:+.2f}$). "
            f"HypatiaX outperforms PySR-only on {h_wins}/{n_pairs} equations "
            f"({', '.join(driving_doms) if driving_doms else 'multiple'} domains), "
            f"with {ties} tie(s) and {p_wins} equation(s) where PySR-only is superior"
            + (f" ({', '.join(p_dom_doms)})." if p_dom_doms else ".")
        )
        verdict = "✅  SIGNIFICANT"
    else:
        if driving_doms:
            dom_detail = (
                f"The directional improvement is concentrated in "
                f"{len(driving_doms)} domain(s) — {', '.join(driving_doms)}"
            )
            if p_dom_doms:
                dom_detail += (
                    f"; PySR-only is superior in {', '.join(p_dom_doms)}, "
                    "indicating HypatiaX's benefit is domain-selective rather than universal."
                )
            else:
                dom_detail += ", suggesting benefit is domain-selective."
        else:
            dom_detail = "No single domain consistently drives the improvement."
        sentence = (
            f"Across Core-15, HypatiaX does not achieve statistically significant "
            f"higher far-extrapolation $R^2$ than PySR-only "
            f"({PRIM_TXT}; Mann-Whitney sensitivity $U={U_gt:.0f}$, $p={p_gt:.4f}$, $n={n_pairs}$; "
            f"paired rank-biserial $r={r_rb:+.2f}$). " + dom_detail
        )
        verdict = "⚠️  NOT SIGNIFICANT"

    print(f"\n  {verdict}\n")
    for line in textwrap.wrap(sentence, width=78, subsequent_indent="  "):
        print(f"  {line}")

    # Save JSON stat record
    stat_record = {
        "rf01_mann_whitney": {
            "n_pairs": n_pairs, "n_skipped": len(skipped),
            "skipped_equations": [s[0] for s in skipped],
            "U_greater": float(U_gt),     "p_greater": float(p_gt),
            "U_two_sided": float(U_two),  "p_two_sided": float(p_two),
            "wilcoxon_W": W_stat,
            "wilcoxon_p_two": float(p_wil)    if p_wil    is not None else None,
            "wilcoxon_p_greater": float(p_wil_gt) if p_wil_gt is not None else None,
            "rank_biserial_r": r_rb,
            "H_median_far_r2": float(np.median(H_arr)),
            "P_median_far_r2": float(np.median(P_arr)),
            "H_mean_far_r2":   float(np.mean(H_arr)),
            "P_mean_far_r2":   float(np.mean(P_arr)),
            "h_wins": h_wins, "p_wins": p_wins, "ties": ties,
            "primary_test": "wilcoxon_signed_rank" if p_wil_gt is not None else "wilcoxon_unavailable",
            "effect_size": "paired_rank_biserial",
            "rank_biserial_method": "paired_signed_rank",
            "primary_p_greater": P_PRIM,
            "significant_p05": IS_SIG,
            "significance_status": ("unavailable" if P_PRIM is None else
                                   "significant" if IS_SIG else "not_significant"),
            "paper_sentence":  sentence,
            "equations_included": [r[0] for r in pairs],
            "H_far_r2_vector": [float(v) for v in H_far],
            "P_far_r2_vector": [float(v) for v in P_far],
            "subdomain_breakdown": {
                dom: {
                    "n": d["n"], "h_wins": d["h_wins"],
                    "ties": d["ties"], "p_wins": d["p_wins"],
                    "mean_delta": float(d["delta_sum"] / d["n"]),
                    "equations": d["eqs"],
                }
                for dom, d in domain_data.items()
            },
            "driving_domains":   driving_doms,
            "p_dominant_domains": p_dom_doms,
        }
    }
    with open(RF01_JSON, "w") as f:
        json.dump(stat_record, f, indent=2)
    print(f"\n  📄  RF-01 JSON → {RF01_JSON}")

    # LaTeX significance table
    def _lv(v, d=3):
        if v is None or not np.isfinite(float(v) if v is not None else float("nan")):
            return r"\textemdash"
        return f"${float(v):+.{d}f}$"

    tex_sig = [
        r"\begin{table}[htbp]", r"\centering",
        r"\caption{RF-01: Far-extrapolation $R^2$ per equation. "
        + f"{PRIM_TXT} ($n={n_pairs}$); Mann-Whitney sensitivity $U={U_gt:.0f}$, $p_{{H>P}}={p_gt:.4f}$, "
        + f"rank-biserial $r={r_rb:+.2f}$: "
        + ("HypatiaX significantly outperforms ($p<0.05$).}"
           if IS_SIG else "difference not significant ($p\\geq0.05$).}"),
        r"\label{tab:rf01_significance}", r"\small",
        r"\begin{tabular}{llrrrrrrrr}", r"\toprule",
        r"\textbf{Equation} & \textbf{Domain} & "
        r"\textbf{P Near} & \textbf{H Near} & \textbf{P Med} & \textbf{H Med} & "
        r"\textbf{P Far} & \textbf{H Far} & $\boldsymbol{\Delta}$ & \textbf{Win} \\",
        r"\midrule",
    ]
    for (eq, dom, pn, hn, pm, hm, pf, hf) in pairs:
        delta = hf - pf
        win   = (r"\textbf{H}" if delta > 0.01 else
                 r"\textbf{P}" if delta < -0.01 else r"Tie")
        tex_sig.append(
            f"{eq.replace('_', r'_')} & {dom} & "
            f"{_lv(pn)} & {_lv(hn)} & {_lv(pm)} & {_lv(hm)} & "
            f"{_lv(pf)} & {_lv(hf)} & ${delta:+.3f}$ & {win} \\\\"
        )
    tex_sig += [
        r"\midrule",
        f"\\textbf{{Mean}} & & & & & & ${np.mean(P_arr):+.3f}$ & ${np.mean(H_arr):+.3f}$"
        f" & ${np.mean(H_arr)-np.mean(P_arr):+.3f}$ & \\\\",
        f"\\textbf{{Median}} & & & & & & ${np.median(P_arr):+.3f}$ & ${np.median(H_arr):+.3f}$"
        f" & ${np.median(H_arr)-np.median(P_arr):+.3f}$ & \\\\",
        r"\midrule",
        f"\\multicolumn{{10}}{{l}}{{\\textbf{{Mann-Whitney}} $U={U_gt:.0f}$, "
        f"$p_{{H>P}}={p_gt:.4f}$, two-sided $p={p_two:.4f}$, $n={n_pairs}$, "
        f"rank-biserial $r={r_rb:+.2f}$, "
        f"H/ties/P: {h_wins}/{ties}/{p_wins}}} \\\\",
    ]
    if W_stat is not None:
        tex_sig.append(
            f"\\multicolumn{{10}}{{l}}{{\\textbf{{Wilcoxon}} "
            f"$W={W_stat:.0f}$, $p_{{two}}={p_wil:.4f}$, "
            f"$p_{{H>P}}={p_wil_gt:.4f}$}} \\\\"
        )
    tex_sig += [
        r"\bottomrule", r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item P = PySR-only; H = HypatiaX. Near/far use 1.0–1.5×/4–6× upper-bound bands; medium uses equation-specific ranges. Portfolio correlation remains within [-0.99, 0.99].",
        r"\end{tablenotes}", r"\end{table}",
    ]
    with open(RF01_SIGTEX, "w") as f:
        f.write("\n".join(tex_sig))
    print(f"  📄  RF-01 significance LaTeX → {RF01_SIGTEX}")

    # Sub-domain LaTeX table
    def _dom_sort(item):
        d = item[1]
        return (-(d["h_wins"] - d["p_wins"]), -d["n"])

    tex_sub = [
        r"\begin{table}[htbp]", r"\centering",
        r"\caption{Sub-domain breakdown of HypatiaX vs PySR-only far-$R^2$ advantage. "
        + (r"Improvement is statistically significant overall; table shows which domains drive it.}"
           if IS_SIG else
           r"Overall result is not significant; table identifies where benefit is concentrated.}"),
        r"\label{tab:rf01_subdomain}", r"\small",
        r"\begin{tabular}{lrrrrl}", r"\toprule",
        r"\textbf{Domain} & $n$ & \textbf{H wins} & \textbf{Ties} & \textbf{P wins} & \textbf{Mean $\Delta$} \\",
        r"\midrule",
    ]
    for dom, d in sorted(domain_data.items(), key=_dom_sort):
        mean_d = d["delta_sum"] / d["n"]
        color  = (r"\cellcolor{green!15}" if d["h_wins"] > d["p_wins"]
                  else r"\cellcolor{red!10}" if d["p_wins"] > d["h_wins"] else "")
        tex_sub.append(
            f"{color}{dom} & {d['n']} & {d['h_wins']} & {d['ties']} & {d['p_wins']}"
            f" & ${mean_d:+.3f}$ \\\\"
        )
    tex_sub += [
        r"\midrule",
        f"\\textbf{{Total}} & {n_pairs} & {h_wins} & {ties} & {p_wins}"
        f" & ${float(np.mean(H_arr)-np.mean(P_arr)):+.3f}$ \\\\",
        r"\bottomrule", r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item \colorbox{green!15}{Green} = H dominant; \colorbox{red!10}{Red} = P dominant.",
        r"\item Driving domain(s): " + (", ".join(driving_doms) if driving_doms else "none") + ".",
        r"\end{tablenotes}", r"\end{table}",
    ]
    with open(RF01_SUBDTEX, "w") as f:
        f.write("\n".join(tex_sub))
    print(f"  📄  RF-01 sub-domain LaTeX → {RF01_SUBDTEX}")

# =============================================================================
# §19 · LaTeX Table 5 builder (resizebox-safe)
# =============================================================================

def _holm(pvals):
    """Holm-Bonferroni step-down adjusted p-values (same order as input; None stays None)."""
    idx = [i for i, p in enumerate(pvals) if p is not None]
    order = sorted(idx, key=lambda i: pvals[i])
    adj, run, m = [None] * len(pvals), 0.0, len(order)
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pvals[i]))
        adj[i] = run
    return adj


def run_llm_contribution(all_results: dict) -> None:
    """Pairwise far-R2 tests across PySR-only (P), Hybrid+LLM (H), Hybrid-no-LLM (N).
    H-P is the total Hybrid+LLM vs PySR contrast; N-P is Hybrid without LLM vs PySR;
    H-N estimates the incremental effect of enabling LLM inside Hybrid, not a
    standalone Pure-LLM effect. Active only when the no-LLM arm was run."""
    if "hypatia_nollm" not in ACTIVE_CONDITIONS:
        return
    from scipy import stats as scipy_stats

    TIE = 0.01  # same tolerance as run_rf01
    rows = []
    for eq_idx, eq in enumerate(CORE_15):
        res = all_results.get(str(eq_idx), {}) or {}
        v = {}
        for tag, cond in (("P", "pysr_only"), ("H", "hypatia"), ("N", "hypatia_nollm")):
            arm = res.get(cond) or {}
            x = arm.get("extrap_r2_far")
            v[tag] = (float(x) if arm.get("success") is True
                      and arm.get("scientific_status") == "pass"
                      and x is not None and np.isfinite(float(x)) else None)
        if all(val is not None for val in v.values()):
            rows.append((eq["name"], v))

    n = len(rows)
    # [AUDIT-S2/S5] failures per arm: equations whose far-R2 is missing/non-finite are excluded
    # from the paired tests, so report them instead of letting them vanish.
    _fail = {}
    for tag, cond in (("P", "pysr_only"), ("H", "hypatia"), ("N", "hypatia_nollm")):
        _fail[tag] = [eq["name"] for i, eq in enumerate(CORE_15)
                      if (lambda arm: arm.get("success") is not True
                          or arm.get("scientific_status") != "pass"
                          or (lambda x: x is None or not np.isfinite(float(x)))(arm.get("extrap_r2_far")))(
                          (all_results.get(str(i), {}) or {}).get(cond) or {})]
    print(f"\nLLM-CONTRIBUTION (3-arm far-R2): {n} equation(s) with all arms")
    print("  failures per arm (excluded from tests): "
          + ", ".join(f"{k}={len(v)}" for k, v in _fail.items()))
    if n < 3:
        print("  Need >= 3 complete equations - skipping.")
        return
    P = np.array([r[1]["P"] for r in rows])
    H = np.array([r[1]["H"] for r in rows])
    N = np.array([r[1]["N"] for r in rows])

    out = {"n": n, "equations": [r[0] for r in rows],
           "H_far": H.tolist(), "N_far": N.tolist(), "P_far": P.tolist(),
           "tests": {}, "failures_per_arm": _fail,
           "primary_test": "wilcoxon_signed_rank", "multiplicity": "holm_across_3_comparisons"}
    for label, a, b in (("H_vs_P", H, P), ("N_vs_P", N, P), ("H_vs_N", H, N)):
        d = a - b
        w, l = int((d > TIE).sum()), int((d < -TIE).sum())
        tied = np.abs(d) <= TIE                 # differences within tolerance = exact ties
        a_adj = np.where(tied, b, a)            # collapse tied pairs so float noise is not ranked
        d_adj = np.where(tied, 0.0, d)
        U, pg = scipy_stats.mannwhitneyu(a_adj, b, alternative="greater")  # audit: ignore[S1] sensitivity check only; primary test is paired Wilcoxon + Holm
        _, p2 = scipy_stats.mannwhitneyu(a_adj, b, alternative="two-sided")  # audit: ignore[S1] sensitivity check only; primary test is paired Wilcoxon + Holm
        rbc = _paired_rank_biserial(d_adj)
        t = {"median_a": float(np.median(a)), "median_b": float(np.median(b)),
             "wins": w, "ties": n - w - l, "losses": l,
             "U_greater": float(U), "p_greater": float(pg), "p_two_sided": float(p2),
             "rank_biserial_r": rbc, "rank_biserial_method": "paired_signed_rank", "n_tied": int(tied.sum()), "tie_tol": TIE}
        if np.all(d_adj == 0):
            t["wilcoxon_note"] = "all paired differences within tolerance (all ties)"
        else:
            try:
                W, pw = scipy_stats.wilcoxon(d_adj, alternative="greater", zero_method="wilcox")
                t["wilcoxon_W"], t["wilcoxon_p_greater"] = float(W), float(pw)
            except Exception as e:
                t["wilcoxon_note"] = str(e)
        out["tests"][label] = t
        print(f"  {label}: median {t['median_a']:+.4f} vs {t['median_b']:+.4f} | "
              f"W/T/L {w}/{n - w - l}/{l} | MWU p(>)={pg:.4f} p(2s)={p2:.4f} | "
              f"r_rb={rbc:+.3f}")

    _labs = list(out["tests"])
    _adj = _holm([out["tests"][l].get("wilcoxon_p_greater") for l in _labs])
    for l, ap in zip(_labs, _adj):
        out["tests"][l]["wilcoxon_p_greater_holm"] = ap
        print(f"  {l}: PRIMARY Wilcoxon p(>)={out['tests'][l].get('wilcoxon_p_greater')} "
              f"Holm-adjusted={ap}  (Mann-Whitney = sensitivity only)")

    path = OUTPUT_DIR / f"exp1_llm_contribution{_seed_suffix}.json"
    with open(path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"  📄  LLM-contribution JSON → {path}")


def make_latex_table(all_results: dict) -> str:
    def _fmt(v, d=4):
        if v is None: return "---"
        try:
            fv = float(v)
            return "---" if not np.isfinite(fv) else f"{fv:.{d}f}"
        except (TypeError, ValueError):
            return "---"

    lines = [
        r"\begin{table*}[htbp]",
        r"\centering",
        r"\caption{LLM Ablation: PySR Alone vs.\ HypatiaX (PySR + LLM Warm-Start) "
        r"on Core~15. Extrap columns show $R^2$ at near/medium/far OOD regimes. "
        r"$\dag$ = wall-clock-capped. $\ddag$ = Arrhenius failure mode.}",
        r"\label{tab:llm_ablation}",
        r"\resizebox{\linewidth}{!}{%",
        r"\begin{tabular}{llcccccccccc}",
        r"\toprule",
        r"\textbf{Equation} & \textbf{Domain} & "
        r"\multicolumn{2}{c}{\textbf{Train $R^2$}} & "
        r"\multicolumn{2}{c}{\textbf{Near $R^2$}} & "
        r"\multicolumn{2}{c}{\textbf{Med $R^2$}} & "
        r"\multicolumn{2}{c}{\textbf{Far $R^2$}} & "
        r"\multicolumn{2}{c}{\textbf{Time (s)}} \\",
        r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}"
        r"\cmidrule(lr){7-8}\cmidrule(lr){9-10}\cmidrule(lr){11-12}",
        r" & & P & H & P & H & P & H & P & H & P & H \\",
        r"\midrule",
    ]

    acc = {
        cond: {"train": [], "near": [], "medium": [], "far": [], "time": []}
        for cond in ("pysr_only", "hypatia")
    }

    for eq_idx, eq in enumerate(CORE_15):
        res = all_results.get(str(eq_idx), {})
        p   = res.get("pysr_only", {}) or {}
        h   = res.get("hypatia",   {}) or {}
        p_metrics = p if p.get("success") is True else {}
        h_metrics = h if h.get("success") is True else {}

        p_excl  = p.get("excluded_from_timing", False)
        h_excl  = h.get("excluded_from_timing", False)
        dag     = r"$^{\dag}$" if (p_excl or h_excl) else ""

        p_tr = p_metrics.get("train_r2"); h_tr = h_metrics.get("train_r2")
        regressed = (
            p_tr is not None and h_tr is not None
            and np.isfinite(float(p_tr)) and np.isfinite(float(h_tr))
            and float(p_tr) - float(h_tr) > 0.05
        )
        ddag = r"$^{\ddag}$" if regressed else ""

        lines.append(
            f"{eq['name']}{dag}{ddag} & {eq['domain']} & "
            f"{_fmt(p_metrics.get('train_r2'))} & {_fmt(h_metrics.get('train_r2'))} & "
            f"{_fmt(p_metrics.get('extrap_r2_near'))} & {_fmt(h_metrics.get('extrap_r2_near'))} & "
            f"{_fmt(p_metrics.get('extrap_r2_medium'))} & {_fmt(h_metrics.get('extrap_r2_medium'))} & "
            f"{_fmt(p_metrics.get('extrap_r2_far'))} & {_fmt(h_metrics.get('extrap_r2_far'))} & "
            f"{_fmt(p.get('total_time_s'), 0)} & {_fmt(h.get('total_time_s'), 0)} \\\\"
        )
        for ck, d, valid in (("pysr_only", p, bool(p_metrics)),
                             ("hypatia", h, bool(h_metrics))):
            for metric, key in [
                ("train", "train_r2"), ("near", "extrap_r2_near"),
                ("medium", "extrap_r2_medium"), ("far", "extrap_r2_far"),
                ("time", "total_time_s"),
            ]:
                if metric != "time" and not valid:
                    continue
                if metric == "time" and d.get("excluded_from_timing", False):
                    continue
                v = d.get(key)
                if v is not None and np.isfinite(float(v)):
                    acc[ck][metric].append(float(v))

    def _smean(lst, d=4):
        vals = [v for v in lst if np.isfinite(v)]
        return f"{np.mean(vals):.{d}f}" if vals else "---"

    p_acc, h_acc = acc["pysr_only"], acc["hypatia"]
    lines += [
        r"\midrule",
        r"\textbf{Mean} & & "
        f"{_smean(p_acc['train'])} & {_smean(h_acc['train'])} & "
        f"{_smean(p_acc['near'])} & {_smean(h_acc['near'])} & "
        f"{_smean(p_acc['medium'])} & {_smean(h_acc['medium'])} & "
        f"{_smean(p_acc['far'])} & {_smean(h_acc['far'])} & "
        f"{_smean(p_acc['time'], 0)} & {_smean(h_acc['time'], 0)} \\\\",
        r"\bottomrule",
        r"\end{tabular}%",
        r"}",  # close resizebox
        r"\begin{tablenotes}\small",
        r"\item P = PySR-only; H = HypatiaX. HypatiaX runtime includes all LLM + retry time.",
        r"\item Near/Med/Far $R^2$ at 1.2$\times$, canonical, and 5$\times$ training range.",
        r"\item[$\dag$] Wall-clock cap triggered; excluded from timing averages.",
        r"\item[$\ddag$] Arrhenius failure mode: correct LLM prior constrained PySR search "
        r"space → premature convergence. See \S\ref{sec:arrhenius}."
        f" All runs: populations={POPULATIONS}, seed={SEED}, engine v5.1.",
        r"\end{tablenotes}",
        r"\end{table*}",
    ]
    return "\n".join(lines)

# =============================================================================
# §20 · Instability stats & CSV (§10.9)
# =============================================================================

def run_instability_stats(all_results: dict) -> None:
    """
    Approximates per-equation instability index as |near_R2 − far_R2| (regime-range proxy).
    For the full 30-run stochastic instability index (ii = std R² across runs),
    see exp4_instability_rf02_04.ipynb.
    """
    instability_rows = []
    for eq_idx, eq in enumerate(CORE_15):
        res    = all_results.get(str(eq_idx), {})
        h      = res.get("hypatia", {}) or {}
        # failed / non-finite runs stay None (never 0.0): a missing R2 must not become a number
        def _fin(v):
            try:
                return v is not None and bool(np.isfinite(float(v)))
            except (TypeError, ValueError):
                return False
        _scientifically_eligible = (
            h.get("success") is True and h.get("scientific_status") == "pass"
        )
        r_near = h.get("extrap_r2_near") if _scientifically_eligible else None
        r_far  = h.get("extrap_r2_far") if _scientifically_eligible else None
        r_near = float(r_near) if _fin(r_near) else None
        r_far  = float(r_far)  if _fin(r_far)  else None
        ii     = abs(r_far - r_near) if (r_near is not None and r_far is not None) else None
        instability_rows.append({
            "equation":          eq["name"],
            "domain":            eq["domain"],
            "extrap_r2_near":    r_near,
            "extrap_r2_far":     r_far,
            "instability_index": ii,
        })

    with open(INSTAB_CSV, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["equation", "domain", "extrap_r2_near",
                           "extrap_r2_far", "instability_index"]
        )
        writer.writeheader()
        writer.writerows(instability_rows)

    with open(INSTAB_STATS, "w") as f:
        json.dump({
            "core15_instability": instability_rows,
            "engine_version":     HybridDiscoverySystem.VERSION,
            "note": (
                "instability_index = |near_R2 - far_R2| (regime-range proxy). "
                "For full 30-run stochastic sweep (Spearman ρ=−0.70 claim) "
                "see exp4_instability_rf02_04.ipynb."
            ),
        }, f, indent=2)

    print(f"✅ Instability stats → {INSTAB_STATS}")
    print(f"✅ Instability CSV   → {INSTAB_CSV}")


def run_portfolio_seed_sweep(n_iter=300, timeout_secs=90):
    """
    C4: 5-seed stability sweep for Portfolio Std Dev.
    Reports mean ± std to flag seed-sensitive results.
    """
    PV_EQ   = next(e for e in CORE_15 if e["name"] == "Portfolio Std Dev")
    SEEDS_5 = [42, 123, 777, 2024, 99]

    print(f"\nPortfolio Std Dev — 5-seed stability sweep")
    print(f"Seeds: {SEEDS_5}  |  iterations: {n_iter}  |  timeout: {timeout_secs}s")
    print("=" * 65)

    sweep = {}
    for s in SEEDS_5:
        print(f"\n── Seed {s} ──")
        for cond in ACTIVE_CONDITIONS:
            r = run_condition(
                PV_EQ, cond, seed=s,
                niterations=n_iter, timeout_secs=timeout_secs,
                populations=POPULATIONS,
            )
            sweep.setdefault(cond, []).append({
                "seed": s,
                "far_r2":  r.get("extrap_r2_far"),
                "near_r2": r.get("extrap_r2_near"),
            })
            fv = r.get("extrap_r2_far")
            print(f"  {cond}: far_R²="
                  f"{fv:.4f}" if (fv is not None and np.isfinite(fv)) else "N/A")

    print("\n" + "=" * 65)
    for cond, runs in sweep.items():
        vals = [r["far_r2"] for r in runs if r["far_r2"] is not None and np.isfinite(r["far_r2"])]
        if vals:
            mu, sigma = np.mean(vals), np.std(vals)
            flag = "⚠️  HIGH VARIANCE" if sigma > 0.5 else "✅ Stable"
            print(f"  {cond}: mean={mu:.4f}  std={sigma:.4f}  ({flag})")
            print(f"    → Report as {mu:.2f} ± {sigma:.2f}")

    pv_path = OUTPUT_DIR / f"portfolio_variance_seed_sweep{_seed_suffix}.json"
    with open(pv_path, "w") as f:
        json.dump(sweep, f, indent=2)
    print(f"\n✅ Seed sweep saved → {pv_path}")
    return sweep

# =============================================================================
# §21 · Provenance stamp
# =============================================================================

def write_provenance(all_results: dict) -> None:
    from hypatiax.core.flags import flag_state
    _script_file = Path(__file__).resolve()
    _script_hash = hashlib.sha256(_script_file.read_bytes()).hexdigest()
    _source_revision = None
    _git_dirty = None
    _git_dirty_files = None
    _script_tracked = False
    _git_dirty_scope = "unavailable"
    try:
        _git_root = Path(subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=_script_file.parent, check=True, capture_output=True, text=True
        ).stdout.strip())
        _source_revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=_git_root,
            check=True, capture_output=True, text=True
        ).stdout.strip()
        # Result files are outputs the run itself rewrites; only code/config
        # changes make a run non-reproducible from source_revision.
        _status_out = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all",
             "--", ".", ":(exclude)hypatiax/data/results"],
            cwd=_git_root, check=True, capture_output=True, text=True
        ).stdout.strip()
        _git_dirty = bool(_status_out)
        _git_dirty_files = _status_out.splitlines()[:20]
        _script_rel = _script_file.relative_to(_git_root).as_posix()
        _script_tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", _script_rel],
            cwd=_git_root, capture_output=True, text=True
        ).returncode == 0
        _git_dirty_scope = "tracked_and_untracked_worktree_excl_data_results"
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    _source_meta = {
        "source_revision": _source_revision,
        "benchmark_script_sha256": _script_hash,
        "benchmark_script_path": str(_script_file),
        "benchmark_script_tracked": _script_tracked,
        "git_dirty": _git_dirty,
        "git_dirty_scope": _git_dirty_scope,
        "git_dirty_files": _git_dirty_files,
    }
    provenance = {
        "family":                "ablation_exp1",
        "flags":                 flag_state(),
        "engine":                "hybrid_system_v50_2.py",
        "engine_version":        HybridDiscoverySystem.VERSION,
        "seed":                  SEED,
        "seed_is_paper_primary": SEED == 42,
        "checkpoint_protocol_signature": _checkpoint_protocol_signature(),
        "dataset_fingerprint_schema_version": 2,
        "split_method": EXP1_SPLIT_METHOD,
        "split_test_size": float(EXP1_TEST_SIZE),
        "split_label": EXP1_SPLIT_LABEL,
        "split_protocol_version": 1,
        "populations":           POPULATIONS,
        "niterations":           NITERATIONS,
        "pysr_timeout_s":        PYSR_TIMEOUT_SECS,
        "method_timeout_s":      TIMEOUT_SECS,
        "hypatia_max_retries":   _HYPATIA_MAX_RETRIES,
        "post_process_budget_s": _POST_PROC_BUDGET,
        "model_string":          MODEL_STRING,
        "search_profile":        SEARCH_PROFILE,
        "search_overrides":      {n: search_overrides_for(n) for n in (*_PHYSICS_BOOST_EQS, *_ARRHENIUS_SEARCH_EQS)},
        "github_run_id":         os.environ.get("GITHUB_RUN_ID"),
        "timestamp":             datetime.now().isoformat(),
        "outputs": {
            "results_json":      str(RESULTS_PATH),
            "checkpoint_json":   str(CKPT_PATH),
            "tex_table5":        str(TEX_PATH),
            "rf01_json":         str(RF01_JSON),
            "rf01_sig_tex":      str(RF01_SIGTEX),
            "rf01_sub_tex":      str(RF01_SUBDTEX),
            "instability_stats": str(INSTAB_STATS),
            "instability_csv":   str(INSTAB_CSV),
        },
        "paper_sections": ["§10.6", "§10.9"],
        "paper_targets": {
            "MW_run_a":      "U=126, p=0.295  [seed=42, pops=30 only]",
            "MW_run_b":      "U=101.5, p=0.683  [seed=42, pops=30 only]",
            "spearman_rho":  "-0.70 (p<0.001) — cross-ref instability_analysis.csv from exp4",
        },
        "fixes_applied": [
            "FIX-POP: populations=30 (was 2 — inflated apparent speedup)",
            "FIX-WIRE: hypatia → HybridDiscoverySystem v5.1 (was raw PySR + manual warm-start)",
            "FIX-KEY: checkpoint keyed on eq_id int (survives renames)",
            "FIX-APIKEY: Kaggle Secrets / env var (no hardcoded key)",
            "FIX-WALLCLOCK: per-condition wall-clocks (hypatia=3×1100+300, pysr_only=1100+300)",
            "FIX-A: RMSE in original units via discover()",
            "FIX-B: formula/expression/final_formula key aliases resolved",
            "FIX-C: deterministic PySR (allow_nondeterministic=False)",
            "FIX-D: extreme-scale log-transform active inside discover()",
            "FIX-POW: auto pow for non-negative X active inside discover()",
            "FIX-SEED: env-driven seed; output files namespaced per seed",
            "FIX-RESTORE: VariableNameSanitizer.restore() sorts keys longest-first",
            "AUDIT: protocol fingerprint prevents stale checkpoint reuse",
            "AUDIT: independent in-domain holdout is required for successful fit status",
            "AUDIT: paper comparisons require scientific validation eligibility",
            "AUDIT: metric shape/finite guards and atomic checkpoint writes",
        ],
    }
    provenance.update(_source_meta)
    _prov_path = Path(PROV_PATH)
    _prov_tmp = _prov_path.with_name(_prov_path.name + f".{os.getpid()}.tmp")
    with open(_prov_tmp, "w", encoding="utf-8") as f:
        json.dump(provenance, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(_prov_tmp, _prov_path)
    print(f"✅ Provenance → {PROV_PATH}")

# =============================================================================
# §22 · Submission readiness checklist
# =============================================================================

def _instability_readiness_ok(csv_path: Path, *, shard_mode: bool = False) -> bool:
    """Validate shard-local diagnostics without imposing the aggregate statistic on each shard.

    A domain shard can legitimately have zero |near R2 - far R2| for every
    completed equation. The non-zero instability requirement is therefore an
    aggregate-level contract; an individual shard must instead emit at least
    one finite near/far R2 measurement in its own CSV.
    """
    if not csv_path.exists():
        return False
    import pandas as _pd
    df = _pd.read_csv(csv_path)
    if shard_mode:
        metric_columns = [c for c in ("extrap_r2_near", "extrap_r2_far") if c in df.columns]
        if not metric_columns:
            return False
        metrics = df[metric_columns].apply(_pd.to_numeric, errors="coerce")
        return bool(np.isfinite(metrics.to_numpy(dtype=float)).any())
    if "instability_index" not in df.columns:
        return False
    instability = _pd.to_numeric(df["instability_index"], errors="coerce").fillna(0)
    return bool(instability.abs().sum() > 0)


def check_readiness() -> bool:
    checks = []

    c1_ok = SYMPY_AVAILABLE and all(callable(e.get("fn")) for e in CORE_15)
    checks.append(("C1 OOD predictor prerequisites", c1_ok,
                   "SymPy available and canonical target functions callable" if c1_ok
                   else "install sympy and verify each Core-15 equation has a callable fn"))

    shard_mode = int(os.environ.get("N_SHARDS", "1")) > 1
    c2_ok = _instability_readiness_ok(INSTAB_CSV, shard_mode=shard_mode)
    if shard_mode:
        c2_detail = ("shard-local near/far R2 diagnostics present; non-zero instability "
                     "is checked after all shards are merged" if c2_ok else
                     f"{INSTAB_CSV} missing or has no finite shard-local near/far R2")
    else:
        c2_detail = ("CSV exists + non-zero aggregate ii" if c2_ok else
                     f"{INSTAB_CSV} missing or all zeros — run §20")
    checks.append(("C2 instability CSV", c2_ok, c2_detail))

    flags_path = OUTPUT_DIR / "wall_clock_flags.json"
    c3_ok = flags_path.exists() and RESULTS_PATH.exists()
    checks.append(("C3 wall-clock dag tags", c3_ok,
                   "flags JSON and results JSON present" if c3_ok
                   else "run §23 (wall-clock flag audit) after §16"))

    # Successful model fits must carry finite scores on the untouched in-domain test split.
    c4_ok = False
    c4_detail = f"missing {RESULTS_PATH}"
    _successful_fits, _invalid_holdouts, _scientific_fit_rows = [], [], []
    _audit_summary = scientific_audit_readiness([])
    if RESULTS_PATH.exists():
        try:
            with open(RESULTS_PATH, encoding="utf-8") as _rf:
                _saved_results = json.load(_rf)
            _successful_fits, _invalid_holdouts, _scientific_fit_rows = [], [], []
            for _eq_key, _entry in _saved_results.items():
                if not isinstance(_entry, dict):
                    continue
                for _arm in ACTIVE_CONDITIONS:
                    _row = _entry.get(_arm)
                    if isinstance(_row, dict) and _row.get("fit_status") == "success":
                        _successful_fits.append((_eq_key, _arm))
                        _scientific_fit_rows.append(
                            (_eq_key, _arm, _row.get("scientific_status"))
                        )
                        _valid_holdout = (
                            _row.get("test_scope") == "untouched_outer_test"
                            and _row.get("test_r2") is not None
                            and _row.get("test_rmse") is not None
                            and np.isfinite(float(_row["test_r2"]))
                            and np.isfinite(float(_row["test_rmse"]))
                        )
                        if not _valid_holdout:
                            _invalid_holdouts.append((_eq_key, _arm))
            c4_ok = bool(_successful_fits) and not _invalid_holdouts
            c4_detail = (
                f"{len(_successful_fits)} successful fit(s) have finite untouched holdout metrics"
                if c4_ok else
                f"successful fits={len(_successful_fits)}; invalid holdouts={_invalid_holdouts}"
            )
            _audit_summary = scientific_audit_readiness(_scientific_fit_rows)
        except Exception as _holdout_exc:
            c4_detail = f"could not read/validate results: {_holdout_exc}"
    checks.append(("C4 independent holdout coverage", c4_ok, c4_detail))

    c5_ok = _audit_summary["complete"]
    _rate = _audit_summary["validity_rate"]
    _rate_text = f"{100.0 * _rate:.1f}%" if _rate is not None else "n/a"
    c5_detail = (
        f"audit complete: pass={len(_audit_summary['passed'])}, "
        f"rejected={len(_audit_summary['rejected'])}, "
        f"missing/unknown={len(_audit_summary['missing'])}; "
        f"physical-validity rate={_rate_text} "
        f"({len(_audit_summary['passed'])}/{_audit_summary['total']})"
        if c5_ok else
        f"audit incomplete: pass={len(_audit_summary['passed'])}, "
        f"rejected={len(_audit_summary['rejected'])}, "
        f"missing/unknown={len(_audit_summary['missing'])}; "
        f"physical-validity rate={_rate_text}"
    )
    checks.append(("C5 scientific validation coverage", c5_ok, c5_detail))

    pv_path = OUTPUT_DIR / f"portfolio_variance_seed_sweep{_seed_suffix}.json"
    c6_ok = pv_path.exists()
    print("  ℹ️  C6 Portfolio seed sweep: "
          + ("optional diagnostic JSON present" if c6_ok else
             "optional diagnostic not run; --seed-sweep performs 15 additional model fits"))

    print("\n" + "=" * 70)
    print("SUBMISSION READINESS — BLOCKER CHECKLIST")
    print("=" * 70)
    for name, ok, detail in checks:
        status = "✅" if ok else "❌"
        print(f"  {status}  {name:<35}  {detail}")
    print("=" * 70)
    all_clear = all(c[1] for c in checks)
    if all_clear:
        print("  🟢  All blockers resolved — proceed to submission.")
    else:
        n_open = sum(1 for c in checks if not c[1])
        print(f"  🔴  {n_open} blocker(s) still open — do not submit yet.")
    return all_clear

# =============================================================================
# §23 · Wall-clock flag audit (C3)
# =============================================================================

def audit_wall_clock_flags(all_results: dict) -> None:
    flags = {}
    any_flagged = False
    print(f"{'Equation':<28} {'Condition':<14} {'timed_out':>10} {'excl_timing':>12} {'wall_s':>8}")
    print("─" * 76)
    for eq_idx, eq in enumerate(CORE_15):
        eq_key = str(eq_idx)
        res    = all_results.get(eq_key, {})
        flags[eq_key] = {"name": eq["name"]}
        for cond in ACTIVE_CONDITIONS:
            d    = res.get(cond, {}) or {}
            to   = d.get("timed_out", False)
            excl = d.get("excluded_from_timing", False)
            ws   = d.get("timeout_wall_secs") or d.get("total_time_s", 0)
            flags[eq_key][cond] = {
                "timed_out": to, "excluded_from_timing": excl, "wall_secs": ws
            }
            marker = " ◀ FLAGGED $dag$" if (to or excl) else ""
            if to or excl:
                any_flagged = True
            print(f"  {eq['name']:<26} {cond:<14} "
                  f"{str(to):>10} {str(excl):>12} {ws:>8.1f}{marker}")

    flags_path = OUTPUT_DIR / "wall_clock_flags.json"
    with open(flags_path, "w") as f:
        json.dump(flags, f, indent=2)
    print(f"\n✅ C3: wall_clock_flags.json saved → {flags_path}")
    if not any_flagged:
        print("  ℹ️  No equations flagged — all completed within wall-clock cap.")

# =============================================================================
# §24 · Entry point
# =============================================================================

if __name__ == "__main__":
    from hypatiax.core.enforce_flags import enforce; enforce()  # fail-closed flag guard
    import argparse

    parser = argparse.ArgumentParser(description="Exp 1: LLM Ablation on Core-15")
    parser.add_argument("--skip-llm",        action="store_true")
    parser.add_argument("--fast",            action="store_true",
                        help="Low-resource preset: iterations=300, timeout=90s")
    parser.add_argument("--seed-sweep",      action="store_true",
                        help="Run Portfolio Std Dev 5-seed sweep (C4)")
    parser.add_argument("--check",           action="store_true",
                        help="Print submission readiness checklist and exit")
    parser.add_argument("--aggregate-only",  action="store_true",
                        help="Do not run experiments: load the merged checkpoint at CKPT_PATH, "
                             "require all Core-15 equations x all active arms, write the results "
                             "file, then run post-processing (RF-01, LLM-contribution, tables...). "
                             "Used by CI after the per-domain shards are merged.")
    parser.add_argument("--task-ids",        default="",
                        help="Comma- or space-separated shard slug filter "
                             "(e.g. 'amm risk_var'); overrides DOMAIN_FILTER env var")
    args = parser.parse_args()

    # --task-ids CLI flag takes priority over the environment variable
    if args.task_ids.strip():
        os.environ["DOMAIN_FILTER"] = args.task_ids.strip()

    if args.fast:
        NITERATIONS       = 300
        PYSR_TIMEOUT_SECS = 90
        TIMEOUT_SECS      = 90
        HYPATIA_WALL_CLOCK = _HYPATIA_MAX_RETRIES * PYSR_TIMEOUT_SECS + _POST_PROC_BUDGET
        PYSR_ONLY_WALL_CLOCK = PYSR_TIMEOUT_SECS + _POST_PROC_BUDGET
        EQUATION_WALL_CLOCK_TIMEOUT = HYPATIA_WALL_CLOCK
        print(
            "⚡ --fast preset: iterations=300, PySR timeout=90s, "
            f"wall clocks hypatia={HYPATIA_WALL_CLOCK}s / pysr_only={PYSR_ONLY_WALL_CLOCK}s"
        )

    if args.skip_llm:
        parser.error(
            "--skip-llm is not a supported way to relabel the primary hypatia arm. "
            "Use HYPATIAX_NOLLM_ARM=1 to add the separately named hypatia_nollm diagnostic arm."
        )

    if args.check:
        sys.exit(0 if check_readiness() else 2)

    # Run main experiment (or, in CI aggregation, load the merged shard checkpoint)
    if args.aggregate_only:
        all_results = load_checkpoint(CKPT_PATH)
        # Aggregation is a read-only operation over completed worker outputs. Validate
        # the archived manifest's own content hash instead of rebuilding a manifest
        # from this recovery host (whose packages/runtime may legitimately differ).
        _manifest_errors = validate_archived_core15_reproducibility_manifest(all_results)
        if _manifest_errors: raise RuntimeError("Core-15 archived aggregate checkpoint blocked: " + "; ".join(_manifest_errors))
        _archived_manifest = all_results["__reproducibility_manifest__"]
        _archived_fingerprint = _archived_manifest["fingerprint_sha256"]
        _missing = []
        for _eq in CORE_15:
            _e = all_results.get(str(EQ_ID[_eq["name"]]), {}) or {}
            _lack = [c for c in ACTIVE_CONDITIONS
                     if _e.get("_protocol_signature") != _archived_fingerprint
                     or not isinstance(_e.get(c), dict)
                     or _e[c].get("completed") is not True]
            _fingerprint = _e.get("dataset_fingerprint")
            if (not isinstance(_fingerprint, dict)
                    or not isinstance(_fingerprint.get("sha256"), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", _fingerprint["sha256"])):
                _lack.append("dataset_fingerprint")
            if _lack:
                _missing.append((_eq["name"], _lack))
        if _missing:
            for _n, _l in _missing:
                print(f"::error::aggregate-only: {_n} lacks arm(s) {_l}")
            sys.exit(2)
        with open(RESULTS_PATH, "w") as _f:
            json.dump(all_results, _f, indent=2)
        print(f"✅ aggregate-only: {len(CORE_15)} equations x {ACTIVE_CONDITIONS} -> {RESULTS_PATH}")
    else:
        all_results = run_experiment()

    # Matrix workers stop after the scientific checkpoint is complete. The
    # completion marker is written only after all 15 equation records have been
    # checked against this worker's arm and shared reproducibility fingerprint.
    if _CORE15_ARM_WORKER is not None:
        _split_protocol = os.environ.get("EXP1_SPLIT_PROTOCOL", "").strip()
        if not _split_protocol:
            raise RuntimeError("Core-15 matrix worker requires EXP1_SPLIT_PROTOCOL")
        _marker_path = OUTPUT_DIR / "core15_arm_worker_complete.json"
        write_worker_completion_marker(
            checkpoint_path=CKPT_PATH,
            marker_path=_marker_path,
            arm=_CORE15_ARM_WORKER,
            split_protocol=_split_protocol,
            seed=SEED,
        )
        print(f"Core-15 arm worker marker written: {_marker_path}")
        raise SystemExit(0)

    # Post-processing
    print_summary(all_results)
    run_rf01(all_results)
    run_llm_contribution(all_results)

    latex = make_latex_table(all_results)
    with open(TEX_PATH, "w") as f:
        f.write(latex)
    print(f"✅ Table 5 LaTeX → {TEX_PATH}")

    run_instability_stats(all_results)
    audit_wall_clock_flags(all_results)
    write_provenance(all_results)

    if args.seed_sweep:
        run_portfolio_seed_sweep()

    if not check_readiness():
        print("::error::Exp1 ablation outputs failed the required readiness checks.")
        sys.exit(2)
    print("\n✅ exp1_ablation.py complete — all outputs written.")
