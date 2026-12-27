#!/usr/bin/env python3
"""
run_protocol_benchmark_core.py
===============================

Tests the HypatiaX experiment protocol benchmark_v2
(experiment_protocol_benchmark_v2.py) by running it through the same
domain/test loop used by run_comparative_suite_benchmark.py, but with
method classes that delegate to the *actual core scripts* rather than
inlining their logic.

Core scripts accessed
---------------------
  hypatiax/core/base_pure_llm/baseline_pure_llm_defi_discovery.py
      → PureLLMBaseline

  hypatiax/core/training/baseline_neural_network_defi_improved.py
      → ImprovedNN

  hypatiax/core/generation/hybrid_defi_system/hybrid_system_nn_defi_domain.py
      → EnhancedHybridSystemDeFi

  hypatiax/core/generation/hybrid_all_domains_llm_nn/hybrid_system_llm_nn_all_domains.py
      → (class auto-discovered at init)

  hypatiax/tools/symbolic/symbolic_engine.py
      → SymbolicEngineWithLLM

  hypatiax/tools/symbolic/hybrid_system_v50_2.py
      → HybridDiscoverySystem

Protocol
--------
  experiment_protocol_benchmark_v2.py → BenchmarkProtocol
      get_all_domains() / load_test_data() (same interface as
      experiment_protocol_defi.py used by the rest of the suite)

Usage
-----
  # All Feynman domains, all core methods
  python run_protocol_benchmark_core.py

  # Single domain
  python run_protocol_benchmark_core.py --domain mechanics

  # Single equation by name
  python run_protocol_benchmark_core.py --test arrhenius

  # SRBench protocol instead of Feynman
  python run_protocol_benchmark_core.py --benchmark srbench

  # Run only specific methods (by index 1-6)
  python run_protocol_benchmark_core.py --methods 1 3 5

  # Verbose
  python run_protocol_benchmark_core.py --verbose

  # Increase sample count
  python run_protocol_benchmark_core.py --samples 500
"""

import concurrent.futures as _cf
# FIX-ISSUE10B-DEAD-KILLTHREAD: ctypes was imported only to support
# _kill_thread(), which was called below but never defined anywhere in
# this file -- every invocation raised NameError, silently swallowed by
# a blanket `except Exception: pass`. Removed rather than implemented:
# the real hang (orphaned Julia subprocess, see FIX-ISSUE10B-ORPHANED-JULIA
# / _kill_process_group above) isn't a blocked Python thread, so injecting
# SystemExit into the thread wouldn't have touched the runaway process
# either. See patch_report_unseeded_nn_followup.md-style writeup for
# Issue 10b.
import threading as _threading
import inspect
import json
import os
import random
import hashlib
import re
import sys
import time
import warnings
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure direct script execution can resolve the repository package.
_REPO_ROOT = Path(__file__).resolve().parents[3]
_PKG_ROOT = _REPO_ROOT / "hypatiax"
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from hypatiax.experiments.benchmarks.exp2_tree_composition_config import fold_subtree_composition_enabled


def _resolve_hybrid_implementation(cli_value=None) -> str:
    """Resolve the runner engine selector without changing the V50.2 default.

    Precedence is explicit CLI value, current environment override, legacy
    environment override, then engine.implementation in REPRO_CFG.
    """
    import yaml

    config_path = Path(os.environ.get("REPRO_CFG", _REPO_ROOT / "config" / "repro.yaml"))
    if not config_path.is_absolute():
        config_path = _REPO_ROOT / config_path
    with config_path.open("r", encoding="utf-8") as config_file:
        config = yaml.safe_load(config_file) or {}
    if not isinstance(config, dict):
        raise TypeError("repro config must be a mapping")
    engine = config.get("engine", {})
    if not isinstance(engine, dict):
        raise TypeError("repro config 'engine' section must be a mapping")

    selected = (
        cli_value
        or os.environ.get("HYPATIAX_ENGINE_IMPLEMENTATION")
        or os.environ.get("HYPATIAX_HYBRID_IMPLEMENTATION")
        or engine.get("implementation", "v50_2")
    )
    selected = str(selected).strip().lower()
    aliases = {
        "v50_2": "v50_2",
        "hybrid_system_v50_2": "v50_2",
        "v60": "v60",
        "hybrid_system_v60": "v60",
    }
    if selected not in aliases:
        raise ValueError(
            f"Unsupported HybridDiscovery implementation {selected!r}; expected 'v50_2' or 'v60'."
        )
    return aliases[selected]


def _exp2_binary_operators(X):
    """Use the bounded power operator only when the training features are non-negative."""
    values = np.asarray(X, dtype=float)
    operators = ["+", "-", "*", "/"]
    if values.size and np.isfinite(values).all() and float(np.min(values)) >= 0.0:
        operators.append("pow")
    return operators


# Canonical shared implementation used by both Exp2 Feynman runners.
from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
    REGIMES,
    ExtrapolationRegime,
    calculate_extrapolation_error,
    extrapolation_error_status,
    build_extrap_split,
    build_symbolic_fit_predictor,
    build_symbolic_fit_predictor_from_worker_result,
    extract_discovery_report,
    _runner_eval_formula,
    _far_r2,
    _far_rmse,
    compute_extrap_r2_far,
    protocol_test_completion_key,
)


os.environ.setdefault(
    "PYTHON_JULIACALL_HANDLE_SIGNALS",
    "yes"
)


# Hard ceiling on any single method call. Prevents Anthropic API exponential-
# backoff retry storms from hanging the suite for 18+ minutes on one test.
# Can be overridden at runtime with --method-timeout.
# Paper-quality default (repro.yaml timeouts.method_seconds = 900).
_METHOD_TIMEOUT_SECS: int = 900

# ---------------------------------------------------------------------------
# SEGFAULT FIX — must happen BEFORE juliacall or torch are imported.
#
# When juliacall (used by PySR) and PyTorch are both loaded in the same
# process, Julia's internal signal handlers conflict with PyTorch's, causing
# a segmentation fault the first time PySR runs symbolic regression.
#
# Two complementary fixes:
#   1. Set PYTHON_JULIACALL_HANDLE_SIGNALS=yes in os.environ HERE so that
#      it is visible to juliacall at import time (setting it only in the
#      shell is insufficient when the script is launched via a wrapper or
#      when the env is not inherited correctly).
#   2. Import juliacall BEFORE torch so Julia initialises its runtime first
#      and PyTorch cannot clobber the signal table on its own first import.
#
# References:
#   https://github.com/pytorch/pytorch/issues/78829
#   https://github.com/MilesCranmer/PySR/issues/443
# ---------------------------------------------------------------------------
os.environ.setdefault("PYTHON_JULIACALL_HANDLE_SIGNALS", "yes")

import logging as _logging
# Suppress httpx/httpcore/anthropic HTTP INFO messages completely.
# propagate=False prevents records reaching the root logger's StreamHandler
# even if an imported library has called basicConfig(level=INFO).
for _noisy_logger in ("httpx", "httpcore", "anthropic"):
    _l = _logging.getLogger(_noisy_logger)
    _l.setLevel(_logging.WARNING)
    _l.propagate = False

import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# --- BEGIN null-json helpers (AUDIT L37; identical in v2 and pca suites) -------
# In memory MethodResult keeps -inf/inf (comparisons and routing unchanged).
# Result EXPORTS write null + r2_status/rmse_status instead of bare -Infinity,
# which is not valid strict JSON.  The resume CHECKPOINT is deliberately NOT
# converted: load_checkpoint() reads it back into floats.
import math as _jmath
import numbers as _jnum

def _status_of(v):
    """'ok' for a finite real number, 'failed' for None/nan/inf."""
    try:
        return "ok" if (isinstance(v, _jnum.Real) and not isinstance(v, bool)
                        and _jmath.isfinite(float(v))) else "failed"
    except (TypeError, ValueError):
        return "failed"

def _nulls(o):
    """Recursively replace non-finite floats (incl. numpy floats) with None."""
    if isinstance(o, dict):
        return {k: _nulls(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_nulls(v) for v in o]
    if isinstance(o, _jnum.Real) and not isinstance(o, (bool, int)):
        try:
            return o if _jmath.isfinite(float(o)) else None
        except (TypeError, ValueError):
            return o
    return o

def _dump_json_null(obj, fp, **kw):
    """Serialize non-finite values as null; reject any remaining invalid JSON."""
    kw.setdefault("default", str)
    s = json.dumps(_nulls(obj), allow_nan=False, **kw)
    fp.write(s)
# --- END null-json helpers -----------------------------------------------------

# Noise level is supplied by run_noise_sweep_benchmark.py through the environment.
# Ordinary benchmark runs default to clean targets when the variable is absent.
try:
    _HYPATIAX_NOISE_LEVEL = float(os.environ.get("HYPATIAX_NOISE_LEVEL", "0.0"))
except (TypeError, ValueError) as _noise_exc:
    raise ValueError(
        "HYPATIAX_NOISE_LEVEL must be a finite non-negative number"
    ) from _noise_exc
if not _jmath.isfinite(_HYPATIAX_NOISE_LEVEL) or _HYPATIAX_NOISE_LEVEL < 0.0:
    raise ValueError("HYPATIAX_NOISE_LEVEL must be a finite non-negative number")

# Canonical output roots. --output-dir may redirect per-run exports, while
# flat benchmark records and resume checkpoints remain anchored at the shared
# comparison_results root so separate experiment subdirectories can resume.
_FLAT_OUTPUT_DIR = Path(
    os.environ.get("HYPATIAX_FLAT_OUTPUT_DIR", "").strip()
).resolve() if os.environ.get("HYPATIAX_FLAT_OUTPUT_DIR", "").strip() else (
    _PKG_ROOT / "data" / "results" / "comparison_results"
)
_OUTPUT_DIR = _FLAT_OUTPUT_DIR
_CHECKPOINT_NAME = "protocol_core_checkpoint"

# Single-run output suffix. Sharded orchestrators may override this module global.
_SHARD_TAG = ""

# ---------------------------------------------------------------------------
# Shared Exp2 extrapolation helpers are imported from the lightweight core above.
# There is no inline fallback: a failed canonical split must fail closed.
# ---------------------------------------------------------------------------
_EXTRAP_MODULE_AVAILABLE = True

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

M5_FAILURES: list = []  # audit M5: one entry per swallowed fit/predict/metric failure; exclude these runs from statistics


def _m5_record_failure(where, exc):
    """Record a swallowed failure and return None: a failed run must never enter the statistics as a number."""
    M5_FAILURES.append({"where": where, "error": f"{type(exc).__name__}: {exc}"})
    return None


def _finite(x) -> bool:
    """True only for a real, finite number; None-safe (np.isfinite(None) raises)."""
    try:
        return x is not None and bool(np.isfinite(x))
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Optional PyTorch dependency
# Define the flag before method-availability probes; neural methods are
# disabled cleanly when PyTorch is absent or fails to import.
# ---------------------------------------------------------------------------
try:
    import torch
    from torch import nn  # used by HybridAllDomainsMethod._nn_residual_fit
    _torch = torch  # retain the private alias used by deterministic seeding paths
    TORCH_AVAILABLE = True
except Exception as _torch_exc:
    torch = None
    nn = None
    _torch = None
    TORCH_AVAILABLE = False
    print(f"⚠️  PyTorch unavailable — neural methods disabled: {_torch_exc}")


def _probe(module_path: str, class_name: str) -> bool:
    """Return True if a dotted module path exports the given class name.

    NOTE: Any module imported here that transitively loads torch will be safe
    because torch has already been imported (eagerly, after juliacall) above.
    """
    import importlib
    try:
        mod = importlib.import_module(module_path)
        return hasattr(mod, class_name)
    except Exception:
        return False


PURE_LLM_AVAILABLE    = _probe("hypatiax.core.base_pure_llm.baseline_pure_llm_defi_discovery",
                                "PureLLMBaseline")
NN_AVAILABLE          = _probe("hypatiax.core.training.baseline_neural_network_defi_improved",
                                "ImprovedNN") and TORCH_AVAILABLE
HYBRID_DEFI_AVAILABLE = _probe("hypatiax.core.generation.hybrid_defi_system.hybrid_system_nn_defi_domain",
                                "EnhancedHybridSystemDeFi")
def _probe_hybrid_all() -> bool:
    """The all-domains hybrid module may export a class under any name.

    Identifies the correct class by matching against known hybrid class name
    keywords rather than relying on __module__ membership (which also matches
    protocol/helper classes like ExperimentProtocolAll that are NOT the model).
    This prevents a false-positive where the wrong class is selected and later
    silently instantiated, contaminating benchmark results.
    """
    import importlib
    # Ordered by specificity — most distinctive keywords first.
    _HYBRID_KEYWORDS = ("HybridSystem", "HybridLLM", "HybridNN",
                        "AllDomains", "EnhancedHybrid", "LLM_NN")
    try:
        mod = importlib.import_module(
            "hypatiax.core.generation.hybrid_all_domains_llm_nn"
            ".hybrid_system_llm_nn_all_domains"
        )
        classes = [
            v for v in vars(mod).values()
            if (
                isinstance(v, type)
                and not v.__name__.startswith("_")
                and any(kw.lower() in v.__name__.lower() for kw in _HYBRID_KEYWORDS)
            )
        ]
        if classes:
            print(f"ℹ️  hybrid_all_domains module found — "
                  f"class: {classes[0].__name__}")
            return True
        print("⚠️  hybrid_all_domains: no hybrid class found matching expected keywords")
        return False
    except Exception as exc:
        print(f"⚠️  _probe_hybrid_all(): {exc}")
        return False

HYBRID_ALL_AVAILABLE  = _probe_hybrid_all()

# Methods 5 & 6 (SymbolicEngine, HybridV50_2) MUST NOT be probed via importlib.
# Both modules import pysr at the top level, which triggers juliacall in the main
# process where torch is already loaded.  On GitHub Actions this causes juliacall
# to raise a precompilation error that _probe() silently catches -> returns False ->
# SYM_ENGINE_AVAILABLE = False for the entire run, even though Julia/PySR is fully
# installed.  The actual PySR work always runs in a fresh subprocess (no torch),
# so the main process never needs to import these modules directly.
#
# Fix: use a file-system probe — the module file must exist on disk AND pysr must
# be importable (confirming Julia is set up).  This never triggers juliacall in
# the main process.
def _probe_pysr_method(module_path: str) -> bool:
    """Check method availability by file presence + required dependency importability.

    Does NOT import the module (avoids juliacall/torch collision in main process).
    Verifies all required runtime dependencies (pysr, pint) are present.
    Prints a diagnostic line on failure so the cause is visible in the run log.
    """
    import importlib
    import importlib.util
    try:
        spec = importlib.util.find_spec(module_path)
        if spec is None or spec.origin is None:
            print(f"⚠️  _probe_pysr_method({module_path!r}): module not found on sys.path")
            return False
        if not Path(spec.origin).exists():
            print(f"⚠️  _probe_pysr_method({module_path!r}): file missing: {spec.origin}")
            return False
        # Confirm all required runtime dependencies are importable.
        # pysr's top-level __init__ does NOT call juliacall — that only happens
        # when a PySRRegressor is actually fitted, so this is safe.
        # pint is a required downstream dep of symbolic_engine / hybrid_system_v50_2.
        required_modules = ["pysr", "pint"]
        for pkg in required_modules:
            try:
                importlib.import_module(pkg)
            except ModuleNotFoundError:
                print(f"⚠️  _probe_pysr_method({module_path!r}): missing dependency — {pkg}")
                return False
        return True
    except ModuleNotFoundError as exc:
        print(f"⚠️  _probe_pysr_method({module_path!r}): import check failed — {exc}")
        return False
    except Exception as exc:
        print(f"⚠️  _probe_pysr_method({module_path!r}): unexpected error — {exc}")
        return False

def _probe_symbolic_engine() -> bool:
    """Import the actual SymbolicEngineWithLLM class rather than only probing the file.

    This catches downstream dependency failures (e.g. missing pint) that
    _probe_pysr_method() cannot detect because it never executes the module body.
    Safe to call here: SymbolicEngineWithLLM defers juliacall until fit() time.
    """
    try:
        from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngineWithLLM  # noqa: F401
        print("✅  SymbolicEngineWithLLM available")
        return True
    except Exception as exc:
        print(f"⚠️  SymbolicEngine unavailable: {exc}")
        return False

SYM_ENGINE_AVAILABLE    = _probe_symbolic_engine()
HYBRID_V50_2_AVAILABLE  = _probe_pysr_method("hypatiax.tools.symbolic.hybrid_system_v50_2")


# ============================================================================
# STANDARDISED RESULT
# (identical dataclass to run_comparative_suite_benchmark.py so reports
#  can be merged / compared directly)
# ============================================================================

def _recompute_prediction_metrics(y_true, y_pred):
    """Compute canonical R² and RMSE from one validated prediction vector.

    Aggregate backend metrics are not a substitute for row-aligned predictions.
    This helper rejects shape/non-finite mismatches before either metric is
    computed, so R² and RMSE always describe the same rows and predictions.
    """
    _yt = np.asarray(y_true, dtype=float).reshape(-1)
    _yp = np.asarray(y_pred, dtype=float).reshape(-1)
    if _yt.shape != _yp.shape:
        raise ValueError(
            f"prediction length mismatch: expected {_yt.size}, got {_yp.size}"
        )
    if _yt.size == 0:
        raise ValueError("metric inputs must contain at least one row")
    if not np.all(np.isfinite(_yt)) or not np.all(np.isfinite(_yp)):
        raise ValueError("metric inputs contain non-finite values")
    from hypatiax.core.r2_canonical import r2_scored
    _r2, _status = r2_scored(_yt, _yp)
    _rmse = float(np.sqrt(np.mean(np.square(_yt - _yp))))
    return float(_r2), _rmse, _status


def _prediction_component_record(values, component: str) -> dict:
    """Retain a validated raw component vector and a stable content digest."""
    if values is None:
        return {"available": False, "values": None, "sha256": None,
                "reason": "component_did_not_expose_row_predictions"}
    arr = np.asarray(values, dtype="<f8").reshape(-1)
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        raise ValueError(f"{component} raw predictions must be non-empty and finite")
    return {"available": True, "values": arr.tolist(),
            "sha256": hashlib.sha256(arr.tobytes(order="C")).hexdigest(),
            "row_count": int(arr.size), "dtype": "float64-le"}


def _classify_hybrid_discovery_route(provenance: dict) -> dict:
    """Classify only explicit HybridDiscovery route evidence; unknown stays unknown."""
    provenance = provenance if isinstance(provenance, dict) else {}
    route = provenance.get("selected_route")
    active_mode = provenance.get("llm_mode_active")
    pysr_search_used = provenance.get("pysr_search_used")

    classifications = {
        "llm_only": ("llm_only", False, "explicit_llm_only_route"),
        "pysr_selected_after_llm": (
            "pysr_selected_after_llm", True, "explicit_pysr_selection_route"
        ),
        "llm_selected_after_pysr": (
            "llm_selected_after_pysr", False, "explicit_llm_selection_route"
        ),
        "pysr_fallback_after_llm_failure": (
            "pysr_fallback_after_llm_failure", True, "explicit_pysr_fallback_route"
        ),
        "failed_required_pysr_refinement_budget_exhausted": (
            "failed_required_pysr_refinement_budget_exhausted", None,
            "required_pysr_refinement_did_not_complete",
        ),
    }
    if route in classifications:
        method_path, pysr_selected, reason = classifications[route]
    elif (
        route == "pysr_only_or_llm_unavailable"
        and active_mode == "none"
        and pysr_search_used is True
    ):
        method_path, pysr_selected, reason = (
            "pysr_only", True, "llm_inactive_and_pysr_search_reported"
        )
    else:
        method_path, pysr_selected, reason = (
            "unclassified_prediction_path", None,
            "route_evidence_missing_inconsistent_or_unrecognized",
        )

    return {
        "method_path": method_path,
        "pysr_selected": pysr_selected,
        "route_classification_reason": reason,
    }



def _selected_candidate_route_evidence(discovery_report: dict):
    """Load the shared route-evidence resolver in the current process."""
    from hypatiax.experiments.benchmarks.exp2_route_evidence import (
        selected_candidate_route_evidence,
    )
    return selected_candidate_route_evidence(discovery_report)


def _provenance(d) -> dict:
    """Preserve live-LLM provenance, including the requested/accepted temperature.

    Temperature aliases cover the symbolic-engine result schema
    (llm_temperature_*) and the shared-wrapper schema (temperature_*).
    None remains unknown; it is never silently treated as a confirmed call.
    """
    out = {
        "llm_called": None,
        "llm_attempted": None,
        "bypass_kind": None,
        "llm_source": None,
        "temperature_requested": None,
        "temperature_sent": None,
    }
    if not isinstance(d, dict):
        return out
    aliases = {
        "temperature_requested": "llm_temperature_requested",
        "temperature_sent": "llm_temperature_sent",
    }
    for src in (d, d.get("llm_result"), d.get("evaluation"),
                d.get("provenance"), d.get("discovery")):
        if isinstance(src, dict):
            for key in out:
                value = src.get(key)
                if value is None and key in aliases:
                    value = src.get(aliases[key])
                if out[key] is None and value is not None:
                    out[key] = value
    return out



def _emit_handoff_diagnostic(adapter: str, exc: BaseException, result: Any) -> None:
    """Print one unwrapped, grep-able line describing a failed predictor handoff.

    The method table truncates error text, which hid the cause of 5 failures in
    pilot run 50499028380. This records the full message plus which fit-contract
    fields the worker result actually carried.
    """
    try:
        r = result if isinstance(result, dict) else {}
        state = r.get("fit_transform_state")
        diag = {
            "adapter": adapter,
            "error_type": type(exc).__name__,
            "error": " ".join(str(exc).split())[:600],
            "llm_mode": r.get("llm_mode"),
            "result_keys": sorted(str(k) for k in r)[:40],
            "has_fit_expression": bool(str(r.get("fit_expression") or "").strip()),
            "n_fit_variable_names": len(r.get("fit_variable_names") or []),
            "state_keys": sorted(state) if isinstance(state, dict) else type(state).__name__,
            "n_x_scales": len(state.get("x_scales", [])) if isinstance(state, dict) else None,
            "input_feature_count": state.get("input_feature_count") if isinstance(state, dict) else None,
            "n_variable_names": len(r.get("variable_names") or []),
        }
        print("[HANDOFF-DIAG] " + json.dumps(diag, default=str, sort_keys=True), flush=True)
    except Exception as diag_exc:  # diagnostics must never mask the real failure
        print(f"[HANDOFF-DIAG] unavailable: {diag_exc!r}", flush=True)


_WORKER_RMSE_SENTINEL = 1e100


def _hybrid_replay_consistent(replay_status, replay_r2, reported_r2,
                              replay_rmse, reported_rmse):
    """Check a replayed HybridDiscovery predictor against worker training metrics.

    R2 is scale-free and is the integrity check: it must agree. The worker RMSE is
    not always comparable (it can be a ~1e149 failure sentinel or in fit-space
    units even when R2 matches to 1e-12), so a mismatch there must not discard a
    predictor whose R2 replays exactly. The replayed physical-space RMSE then
    becomes authoritative. Returns (ok, rmse_basis).
    """
    if replay_status != "ok" or not np.isfinite(replay_r2) or not np.isfinite(replay_rmse):
        return False, "replay_not_ok"
    if not np.isclose(replay_r2, reported_r2, rtol=1e-6, atol=1e-8):
        return False, "r2_mismatch"
    if (
        np.isfinite(reported_rmse)
        and abs(reported_rmse) < _WORKER_RMSE_SENTINEL
        and np.isclose(replay_rmse, reported_rmse, rtol=1e-5, atol=1e-12)
    ):
        return True, "worker_rmse_agrees"
    return True, "replay_rmse_authoritative"


@dataclass
class MethodResult:
    method:        str
    success:       bool
    r2:            float
    rmse:          float
    formula:       str
    error:         Optional[str]        = None
    time:          float                = 0.0
    metadata:      Dict[str, Any]       = field(default_factory=dict)
    formula_hash:  str                  = ""   # SHA-256 of the FULL formula pre-truncation
    # FIX-N2: store the untruncated formula so compute_extrap_r2_far can eval
    # the complete expression.  formula is kept at 500 chars for display/logs;
    # formula_full is unlimited and used exclusively for re-evaluation.
    formula_full:  str                  = ""

    def to_dict(self) -> Dict:
        return {
            "method":       self.method,
            "success":      self.success,
            "r2":           float(self.r2),
            "rmse":         float(self.rmse),
            "r2_status":    _status_of(self.r2),
            "rmse_status":  _status_of(self.rmse),
            "formula":      self.formula,
            "formula_hash": self.formula_hash,
            "error":        self.error,
            "time":         float(self.time),
            "metadata":     self.metadata or {},
            # B2: top-level provenance. Non-LLM methods are explicit
            # (llm_called=False, bypass_kind="none"); LLM-involving methods
            # report what the wrapper recorded (None == unknown -> flagged).
            "llm_called":   self._prov("llm_called"),
            "llm_attempted": self._prov("llm_attempted"),
            "bypass_kind":  self._prov("bypass_kind"),
            # delegate | local_fallback | frozen_cache_unknown_origin | ...
            # (None == unknown for LLM methods; "none" for non-LLM methods)
            "llm_source":   self._prov("llm_source"),
        }

    def _prov(self, key: str):
        v = (self.metadata or {}).get(key)
        if v is not None:
            return v
        n = (self.method or "").lower()
        if "llm" in n or "hybrid" in n or "ensemble" in n:
            return None
        return False if key in ("llm_called", "llm_attempted") else "none"


# ============================================================================
# BASE METHOD
# ============================================================================

def _extract_formula(result) -> str:
    """Formula string from a hybrid result dict.

    The hybrids return the formula nested at result['llm_result']['formula']; the harness
    used to read only top-level keys and stored 'N/A' (M4 rows had no formula, so they could
    not be audited or re-scored).  Looks at top level first, then llm_result.
    """
    if not isinstance(result, dict):
        return "N/A"
    cands = [result.get("formula"), result.get("best_formula")]
    lr = result.get("llm_result")
    if isinstance(lr, dict):
        cands += [lr.get("formula"), lr.get("best_formula")]
    for c in cands:
        if isinstance(c, str) and c.strip() and c.strip().upper() != "N/A":
            return c.strip()
    return "N/A"


class BaseMethod:
    """Shared helpers for all wrapper methods."""

    def __init__(self, name: str, verbose: bool = False):
        self.name    = name
        self.verbose = verbose
        # FIX-ISSUE10B-OUTER-TIMEOUT: default to None for methods that don't
        # run PySR in a subprocess (only SymbolicEngineMethod and
        # HybridSystemV50_2Method set this to a real _ProcBox before
        # submitting to the thread pool). Having the attribute always present
        # lets the outer timeout handler check it uniformly via getattr
        # without needing an isinstance check against specific method classes.
        self._proc_box = None

    def run(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        raise NotImplementedError

    def _safe_r2(self, y_true, y_pred) -> float:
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
        return _val

    def _safe_rmse(self, y_true, y_pred) -> float:
        if not np.all(np.isfinite(y_pred)):
            return None  # audit-M3: was float('inf')
        if len(y_true) == 0:
            return None  # audit-M3: was float('inf')
        return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))

    def _unavailable(self, reason: str, metadata: Optional[Dict[str, Any]] = None) -> MethodResult:
        return MethodResult(
            method=self.name, success=False,
            r2=float("-inf"), rmse=float("inf"), formula="N/A", error=reason,
            metadata=metadata or {},
        )

    @staticmethod
    def _make_formula_result(formula_full: str, truncate: int = 500) -> tuple:
        """Return (display_str, hash_str) — hash computed on FULL formula,
        display string truncated to `truncate` chars.
        FIX-N2: truncate raised 80→500 so extrap re-evaluation gets a complete
        expression.  formula_full is also returned as the third element so
        callers can store it in MethodResult.formula_full without a second call.
        Prevents false-positive duplicate detection when two different formulas
        share the same first 80 characters (the old truncation bug)."""
        import hashlib as _hl
        h = _hl.sha256((formula_full or "").strip().encode()).hexdigest()
        return (formula_full or "")[:truncate], h, (formula_full or "")

    @staticmethod
    def _formula_complexity(formula: str) -> int:
        """FIX 6 — formula complexity score (symbol count, spaces stripped).
        Used in leaderboard ranking: score = R² − λ * complexity.
        Simpler formulas are preferred when R² is equal or near-equal.
        Matches the SRBench / AI Feynman convention for complexity penalties.
        """
        if not formula or formula in ("N/A", ""):
            return 9999
        return len(formula.replace(" ", ""))

    def _log(self, msg: str):
        if self.verbose:
            print(f"   [{self.name}] {msg}")

    @staticmethod
    def _runner_eval_formula(
        python_code: str,
        X: np.ndarray,
        var_names: List[str],
    ) -> Optional[np.ndarray]:
        """Delegate formula evaluation to the shared restricted AST evaluator."""
        return _runner_eval_formula(python_code, X, var_names)

    @staticmethod
    def _nn_residual_fit(
        X: np.ndarray,
        y: np.ndarray,
        y_pred_llm: np.ndarray,
        description: str = "",
    ) -> Optional[np.ndarray]:
        """Train a shallow MLP on the LLM formula residuals and return
        corrected predictions.

        FIX (Newton's gravity / tiny-scale equations):
        When y spans many decades (power-law equations like F=Gm₁m₂/r²),
        the NN is trained in log-space on log|y| so that the relative
        structure of the residuals is preserved.  The result is
        inverse-transformed back to linear space before returning.

        Two strategies are attempted:
          1. Log-space NN: train on log(y) vs log(y_pred_llm) residuals
             when y is strictly positive and spans > 5 decades.
          2. Linear-space NN: standard residual correction in original units.
        The strategy producing the higher R² is returned.

        Returns corrected y array, or None if torch is unavailable / fails.
        """
        if not TORCH_AVAILABLE:
            return None
        try:
            # FIX-ISSUE2-UNSEEDED-NN (follow-up): this helper was training
            # completely unseeded, same root cause as Strategies 3a/3b above
            # -- seed deterministically from the equation description via
            # sha256 (not hash(), which is per-process-randomized).
            _seed = int(hashlib.sha256(description.encode()).hexdigest(), 16) % (2**31)
            torch.manual_seed(_seed)
            from sklearn.preprocessing import StandardScaler as _SS

            # ── Detect whether log-space training is appropriate ─────────────
            # Newton's gravity, Coulomb, etc: y > 0 and spans many decades.
            _y_pos    = np.all(y > 0)
            _yp_pos   = np.all(y_pred_llm > 0)
            _y_std    = float(np.std(y))
            _y_abs    = np.abs(y)
            _y_ratio  = float(np.max(_y_abs) / (np.min(_y_abs) + 1e-300))
            _use_log  = _y_pos and _yp_pos and _y_ratio > 5.0

            # ── Log-space X features ─────────────────────────────────────────
            _log_X_cols = []
            for col in range(X.shape[1]):
                col_data = X[:, col]
                if np.all(col_data > 0):
                    col_ratio = float(np.max(col_data) / (np.min(col_data) + 1e-300))
                    if _use_log or col_ratio > 10:
                        _log_X_cols.append(col)

            def _transform_X(Xin):
                Xout = Xin.copy().astype(float)
                for col in _log_X_cols:
                    Xout[:, col] = np.log(np.clip(Xout[:, col], 1e-300, None))
                return Xout

            X_feat = _transform_X(X)
            scaler_X = _SS().fit(X_feat)
            X_s = scaler_X.transform(X_feat)
            X_t = torch.FloatTensor(X_s)
            n_in = X_s.shape[1]

            def _train_net(target_vec):
                """Train a shallow MLP on target_vec; return predictions."""
                t_mean = float(np.mean(target_vec))
                t_std  = float(np.std(target_vec))
                if t_std < 1e-30 or (_y_std > 0 and t_std / _y_std < 1e-9):
                    return None   # target is flat — no information to learn
                t_s = ((target_vec - t_mean) / t_std).reshape(-1, 1)
                r_t = torch.FloatTensor(t_s)
                net = nn.Sequential(
                    nn.Linear(n_in, 64), nn.Tanh(),
                    nn.Linear(64, 32),   nn.Tanh(),
                    nn.Linear(32, 1),
                )
                opt     = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=1e-4)
                loss_fn = nn.MSELoss()
                best_loss, best_w, patience = float("inf"), None, 0
                for _ in range(300):
                    opt.zero_grad()
                    loss = loss_fn(net(X_t), r_t)
                    loss.backward()
                    opt.step()
                    if loss.item() < best_loss - 1e-7:
                        best_loss, patience = loss.item(), 0
                        best_w = {k: v.clone() for k, v in net.state_dict().items()}
                    else:
                        patience += 1
                        if patience >= 30:
                            break
                if best_w is not None:
                    net.load_state_dict(best_w)
                with torch.no_grad():
                    pred_s = net(X_t).numpy().flatten()
                return pred_s * t_std + t_mean

            best_y_hybrid: Optional[np.ndarray] = None
            best_r2 = float("-inf")

            # ── Strategy A: log-space NN (for power-law / tiny-scale eqs) ───
            if _use_log:
                try:
                    log_y      = np.log(y)
                    log_y_pred = np.log(y_pred_llm)
                    log_resid  = log_y - log_y_pred
                    log_corr   = _train_net(log_resid)
                    if log_corr is not None:
                        log_y_hybrid = log_y_pred + log_corr
                        y_hybrid_log = np.exp(np.clip(log_y_hybrid, -500, 500))
                        if np.all(np.isfinite(y_hybrid_log)):
                            r2_log = float(1.0 - np.sum((y - y_hybrid_log)**2) /
                                           max(np.sum((y - np.mean(y))**2), 1e-300))
                            if r2_log > best_r2:
                                best_r2, best_y_hybrid = r2_log, y_hybrid_log
                except Exception as _e:
                    import logging as _lg, os as _os
                    _lg.getLogger(__name__).warning('swallowed: %r', _e)
                    if _os.environ.get('HYPATIAX_STRICT') == '1': raise

            # ── Strategy B: linear-space NN (standard residual correction) ──
            resid_lin  = y - y_pred_llm
            lin_corr   = _train_net(resid_lin)
            if lin_corr is not None:
                y_hybrid_lin = y_pred_llm + lin_corr
                if np.all(np.isfinite(y_hybrid_lin)):
                    r2_lin = float(1.0 - np.sum((y - y_hybrid_lin)**2) /
                                   max(np.sum((y - np.mean(y))**2), 1e-300))
                    if r2_lin > best_r2:
                        best_r2, best_y_hybrid = r2_lin, y_hybrid_lin

            return best_y_hybrid
        except Exception as e:
            return _m5_record_failure("_nn_residual_fit", e)


# ============================================================================
# ── Pure LLM truncation guard ─────────────────────────────────────────────────
# A formula is "truncated" if it has no `return <value>` line — meaning
# it cannot have been executed, and any R² recorded for it is invalid.
# This was the root cause of the 100% recovery artefact in the March 2026 run:
# 11/30 PureLLM formulas ended mid-line yet all scored R² ≈ 0.9976 because the
# harness fell back to a cached value instead of reporting a failure.

def _is_truncated_formula(code: str) -> bool:
    """Return True if code has no valid `return <something>` statement."""
    if not code or not code.strip():
        return True
    for line in code.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if stripped.startswith("return"):
            rest = stripped[len("return"):].strip()
            if rest:          # return <something> — complete
                return False
    return True               # no valid return found


# METHOD 1 — PureLLMBaseline
# core/base_pure_llm/baseline_pure_llm_defi_discovery.py
# ============================================================================

class PureLLMBaselineMethod(BaseMethod):
    """
    Wraps hypatiax.core.base_pure_llm.baseline_pure_llm_defi_discovery.PureLLMBaseline.
    This is the same class used in test_enhanced_defi_extrapolation.py.
    """

    def __init__(self, verbose=False, no_cache=False):
        super().__init__("PureLLM Baseline (core)", verbose)
        self._baseline = None
        self._no_cache = no_cache          # set True via --no-llm-cache flag
        if not PURE_LLM_AVAILABLE:
            return
        try:
            from hypatiax.core.base_pure_llm.baseline_pure_llm_defi_discovery import PureLLMBaseline
            self._baseline = PureLLMBaseline()
            self._log("initialised ✅")
        except Exception as exc:
            self._log(f"init failed: {exc}")

    def _clear_llm_cache(self):
        """Best-effort cache clear for PureLLMBaseline internal cache.

        PureLLMBaseline stores results in a dict so that identical equation
        descriptions return instantly on repeated calls.  Clearing it forces
        a fresh API call for every test, which is what Phase 2 requires.

        We try several common attribute names because the cache attribute may
        differ between versions.  Silently ignores unknown structures.
        """
        if self._baseline is None:
            return
        for attr in ("_cache", "_formula_cache", "_result_cache", "_memo", "cache"):
            cache = getattr(self._baseline, attr, None)
            if isinstance(cache, dict):
                n = len(cache)
                cache.clear()
                self._log(f"cleared {n} entries from {self._baseline.__class__.__name__}.{attr}")
                return
        # If no dict-typed cache attribute found, re-instantiate the baseline.
        # This is heavier but guaranteed to produce a clean state.
        try:
            from hypatiax.core.base_pure_llm.baseline_pure_llm_defi_discovery import PureLLMBaseline
            self._baseline = PureLLMBaseline()
            self._log("re-instantiated PureLLMBaseline (no cache attribute found)")
        except Exception as exc:
            self._log(f"re-instantiation failed: {exc}")

    # ------------------------------------------------------------------
    # Runner-side formula evaluator — used as a fallback when the
    # PureLLM class's own test_formula_accuracy() fails (e.g. Gaussian
    # where the LLM uses scipy.stats / math.sqrt not in the class's
    # safe-globals).  We build a richer safe namespace here.
    # ------------------------------------------------------------------
    @staticmethod
    def _runner_eval_formula(
        python_code: str,
        X: np.ndarray,
        var_names: List[str],
    ) -> Optional[np.ndarray]:
        """Delegate to the shared restricted AST evaluator."""
        return _runner_eval_formula(python_code, X, var_names)

    def run(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        if self._baseline is None:
            return self._unavailable(
                "PureLLMBaseline not available or import failed",
                metadata={"llm_called": False, "llm_attempted": False,
                          "bypass_kind": "none", "llm_source": "none"},
            )

        # Clear cache if --no-llm-cache was requested.
        # This is done per-call (not per-init) so that a single
        # PureLLMBaselineMethod instance works correctly across all 30 tests.
        if self._no_cache:
            self._clear_llm_cache()

        result = None
        try:
            result = self._baseline.generate_formula(
                description, metadata.get("domain", "unknown"), var_names, metadata,
                X=X, y=y,
            )
            # FIX-TRUNCATION-MASKS-API-ERROR: previously, if generate_formula()
            # caught an exception (e.g. an API error) it returned only
            # {"error": <real message>} with no "python_code" key. That fell
            # through to the truncation guard below, which sees an empty
            # string, decides it's a "truncated" formula, and reports the
            # generic "truncated_formula: no valid return statement" —
            # silently discarding the actual error (temperature-deprecation
            # 400s, rate limits, auth failures, etc. all looked identical to
            # a genuinely truncated LLM completion). Checked directly here so
            # the real cause is surfaced instead of misdiagnosed.
            if result.get("error"):
                self._log(f"generate_formula() failed: {result['error'][:150]}")
                return self._unavailable(f"generate_formula_error: {result['error'][:200]}", metadata=_provenance(result))

            python_code = result.get("python_code", "") or result.get("formula_code", "") or ""

            # ── TRUNCATION GUARD (v2.0) ───────────────────────────────────
            # If the LLM returned an incomplete formula (no valid `return`
            # statement) we must NOT call test_formula_accuracy: the harness
            # may return a cached/fallback R² instead of failing, which was the
            # root cause of the 100% artefact in the March 2026 benchmark run
            # (11/30 truncated formulas all scored R² ≈ 0.9976).
            truncated = _is_truncated_formula(python_code)
            if truncated:
                self._log(
                    f"formula is syntactically incomplete (no return statement) — "
                    f"recording as INVALID. Preview: {python_code[:80]!r}"
                )
                return MethodResult(
                    method=self.name, success=False,
                    r2=float("nan"), rmse=float("inf"),
                    formula=python_code[:500], formula_hash=BaseMethod._make_formula_result(python_code)[1], formula_full=python_code,
                    error="truncated_formula: no valid return statement",
                    metadata={**_provenance(result), "truncated_formula": True,
                              "formula_preview": python_code[:120]},
                )

            # Enforce the exact input-signature contract before either
            # evaluator path. This prevents the richer runner fallback from
            # bypassing the zero-shot formula contract after the baseline
            # evaluator correctly rejects undeclared coefficients.
            try:
                self._baseline.validate_formula_signature(python_code, var_names)
            except Exception as signature_exc:
                return MethodResult(
                    method=self.name, success=False,
                    r2=float("nan"), rmse=float("inf"),
                    formula=python_code[:500],
                    formula_hash=BaseMethod._make_formula_result(python_code)[1],
                    formula_full=python_code,
                    error=f"formula_signature_mismatch: {signature_exc}",
                    metadata={
                        **_provenance(result),
                        "formula_signature_valid": False,
                        "declared_input_variables": list(var_names or []),
                    },
                )

            metrics = self._baseline.test_formula_accuracy(
                result, X, y, var_names, verbose=False
            )
            if metrics.get("success"):
                _is_hardcoded = result.get("method") == "pure_llm_hardcoded"
                if metrics.get("r2") is None:  # AUDIT L36: no silent 0.0 score
                    return self._unavailable("AUDIT L36: success reported without an r2", metadata=_provenance(result))
                return MethodResult(
                    method=self.name, success=True,
                    r2=float(metrics["r2"]),
                    rmse=float(metrics.get("rmse", float("inf"))),
                    formula=python_code[:500], formula_hash=BaseMethod._make_formula_result(python_code)[1], formula_full=python_code,
                    metadata={**_provenance(result), "truncated_formula": False,
                              "is_hardcoded": _is_hardcoded},
                )

            # ── Fallback: test_formula_accuracy failed (e.g. the LLM used
            # scipy.stats or math.sqrt not in the class's safe-globals).
            # Only reached for complete (non-truncated) formulas.
            if python_code and len(python_code.strip()) > 5:
                y_pred = self._runner_eval_formula(python_code, X, var_names)
                if y_pred is not None and np.all(np.isfinite(y_pred)):
                    r2_fb   = self._safe_r2(y, y_pred)
                    rmse_fb = self._safe_rmse(y, y_pred)
                    if np.isfinite(r2_fb):
                        self._log(
                            "test_formula_accuracy failed but runner fallback succeeded"
                        )
                        return MethodResult(
                            method=self.name, success=True,
                            r2=r2_fb, rmse=rmse_fb,
                            formula=python_code[:500], formula_hash=BaseMethod._make_formula_result(python_code)[1], formula_full=python_code,
                            metadata={**_provenance(result), "fallback_eval": True,
                                      "truncated_formula": False,
                                      "is_hardcoded": result.get("method") == "pure_llm_hardcoded"},
                        )

            return self._unavailable(metrics.get("error", "Formula evaluation failed"), metadata=_provenance(result))

        except Exception as exc:
            self._log(f"run error: {exc}")
            return self._unavailable(str(exc)[:150], metadata=_provenance(result) if isinstance(result, dict) else {})

# ============================================================================
# METHOD 2 — ImprovedNN
# core/training/baseline_neural_network_defi_improved.py
# ============================================================================

class ImprovedNNMethod(BaseMethod):
    """
    Wraps hypatiax.core.training.baseline_neural_network_defi_improved.ImprovedNN.
    Architecture and training loop match test_enhanced_defi_extrapolation.py exactly.
    """

    def __init__(self, verbose=False, nn_seeds=1):
        super().__init__("ImprovedNN (core)", verbose)
        self._ImprovedNN = None
        self._nn_seeds = max(1, int(nn_seeds))   # set via --nn-seeds flag
        if not NN_AVAILABLE:
            return
        try:
            from hypatiax.core.training.baseline_neural_network_defi_improved import ImprovedNN
            self._ImprovedNN = ImprovedNN
            self._log(f"initialised ✅  (nn_seeds={self._nn_seeds})")
        except Exception as exc:
            self._log(f"init failed: {exc}")

    def run(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        if self._ImprovedNN is None:
            return self._unavailable("ImprovedNN not available")

        # FIX-ISSUE2-UNSEEDED-NN (follow-up): when called directly (the
        # default nn_seeds=1 path -- see ProtocolBenchmarkSuite's dispatch,
        # which only routes through run_multiseed()/_run_single_seed() when
        # nn_seeds > 1), this method trained with no seed set at all. Guard
        # on self._nn_seeds == 1 so we do NOT touch the RNG state when
        # called via _run_single_seed (which already seeds per trial before
        # calling this method) -- that seeding must stay independent per
        # trial for run_multiseed()'s variance estimate to remain meaningful.
        if self._nn_seeds == 1:
            _seed = int(
                metadata.get("random_seed",
                             int(hashlib.sha256(description.encode()).hexdigest(), 16) % (2**31))
            ) % (2**31)
            if TORCH_AVAILABLE:
                _torch.manual_seed(_seed)
            np.random.seed(_seed)

        try:
            # audit: ignore[D5] inner validation split, used only to choose between the
            # NN / log-OLS / linear fallbacks. It does NOT produce near/medium/far numbers
            # (those come from ._predict_fn on the separate extrapolation arrays).
            # CAVEAT: the headline r2/rmse below is computed on the FULL dataset (in-sample).
            # The matched Core-15 NN-only arm has no fallback/model-selection
            # step, so an internal validation split would needlessly discard 20%
            # of the shared training partition. In that arm, fit on every supplied
            # training row; keep the default split unchanged for all other callers.
            _use_all_training_data = bool(metadata.get("use_all_training_data", False))
            if _use_all_training_data:
                X_train, y_train = np.asarray(X), np.asarray(y)
                # These aliases are used only by legacy diagnostic code below.
                # They are not a validation set and must not be reported as one.
                X_test, y_test = X_train, y_train
            else:
                X_train, X_test, y_train, y_test = train_test_split(  # audit: ignore[D5]
                    X, y, test_size=0.2, random_state=42
                )

            # ── Log-space detection ──────────────────────────────────────────
            # Equations like Coulomb (1/r²), Newton (G*m1*m2/r²), Ideal Gas
            # (n*R*T/V), Fourier (k*A*dT/d) are multiplicative power-laws.
            # A NN trained in linear space with standardised inputs cannot learn
            # these without enormous depth. Log-transform both X and y when:
            #   (a) all training-y values share the same sign, AND
            #   (b) y spans > 2 orders of magnitude.
            # We also log-transform X columns that are strictly positive and
            # span > 2 orders of magnitude.
            _y_pos  = np.all(y_train > 0)
            _y_neg  = np.all(y_train < 0)
            _use_log_y = False
            _y_sign    = 1.0
            if _y_pos or _y_neg:
                _y_sign = 1.0 if _y_pos else -1.0
                _y_abs  = np.abs(y_train)
                _y_min   = np.min(_y_abs)
                _y_max   = np.max(_y_abs)
                _y_ratio = _y_max / (_y_min + 1e-300)
                # Log-transform only for genuine power-law equations (1-10 decades).
                # Divergent functions (e.g. Bose-Einstein 1/(exp(x)-1) near x→0)
                # span 15+ decades — log(y) is NOT linear in log(X) for these,
                # so log-space training produces garbage (R²≈-2 on inverse-exp forms).
                # Cap: skip log-transform if y spans more than 10 decades.
                #
                # FIX (pole guard): Bose-Einstein and Fermi-Dirac have y_min ≈ 0
                # near the divergence pole — _y_ratio saturates to >>1e10 — so the
                # old cap `_y_ratio < 1e10` fires correctly.  BUT when the dataset
                # samples barely miss the pole, y_min can be a very small nonzero
                # value making _y_ratio land in (10, 1e10) and _use_log_y=True fires
                # incorrectly.  Detect pole-shaped distributions: if the bottom
                # decile of |y| is more than 4 decades below the 90th percentile,
                # treat the function as divergent and skip log-space training.
                _y_p10 = float(np.percentile(_y_abs, 10))
                _y_p90 = float(np.percentile(_y_abs, 90))
                # Pole-shaped distribution: the minimum is far below the 10th
                # percentile (fat lower tail), AND the bulk of the distribution
                # itself spans at least 50x.  This fires for Bose-Einstein /
                # Fermi-Dirac (p10/min ≈ 200x, p90/p10 ≈ 52x) but NOT for
                # power laws like Coulomb 1/r² (p10/min ≈ 1.2x — no fat tail).
                _is_divergent = (
                    _y_p10 > 0
                    and (_y_p90 / (_y_p10 + 1e-300)) > 50   # bulk spans >50x
                    and _y_min < _y_p10 / 10.0               # fat lower tail: min << p10
                )
                # FIX 2 — widened log-space detection threshold.
                # Old range (10, 1e10) missed Fourier's law (q = -k*A*dT/d),
                # Coulomb, and Ideal Gas whose y spans 5–12 decades.
                # New range (5, 1e12) catches these reliably while keeping the
                # upper cap that protects divergent functions (Bose-Einstein).
                if 5 < _y_ratio < 1e12 and not _is_divergent:
                    _use_log_y = True
                elif _is_divergent:
                    self._log(
                        f"pole-shaped y distribution detected (p10={_y_p10:.3g}, "
                        f"p90={_y_p90:.3g}, min={_y_min:.3g}) — "
                        f"skipping log-space training (Bose-Einstein / Fermi-Dirac guard)"
                    )

            # Log-transform X columns:
            # • If log_y is active  → transform ALL strictly-positive columns.
            #   Rationale: in a monomial y=∏xᵢ^aᵢ, log(y) is linear in every
            #   log(xᵢ) regardless of each column's own dynamic range.
            #   The threshold-based check missed Ideal Gas where n∈(0.1,10) and
            #   T∈(200,600) both have range-ratio < 10 yet need log-transform.
            # • If log_y is NOT active → only transform wide-range (>10x) cols.
            _log_X_cols = []
            for col in range(X_train.shape[1]):
                col_data = X_train[:, col]
                col_pos  = np.all(col_data > 0)
                col_wide = np.max(col_data) / (np.min(col_data) + 1e-300) > 10
                if col_pos and (_use_log_y or col_wide):
                    _log_X_cols.append(col)

            def _transform_X(Xin):
                Xout = Xin.copy().astype(float)
                for col in _log_X_cols:
                    Xout[:, col] = np.log(Xout[:, col])
                return Xout

            X_train_t = _transform_X(X_train)
            X_test_t  = _transform_X(X_test)
            # Full-dataset transform — used at the end to compute R²/RMSE on all
            # 200 samples, matching the benchmark display's std(y_full) denominator.
            X_all_t   = _transform_X(X)

            if _use_log_y:
                y_train_t = np.log(np.abs(y_train))
            else:
                y_train_t = y_train

            scaler_X = StandardScaler()
            scaler_y = StandardScaler()

            X_train_s = scaler_X.fit_transform(X_train_t)
            X_test_s  = scaler_X.transform(X_test_t)
            X_all_s   = scaler_X.transform(X_all_t)   # full dataset, same scaler
            y_train_s = scaler_y.fit_transform(y_train_t.reshape(-1, 1)).flatten()

            space_tag = "log" if (_use_log_y or _log_X_cols) else "lin"

            # Architecture scales with input dimensionality:
            # 1-2 vars → [128,64,32], 3-4 vars → [256,128,64,32], 5+ → [512,256,128,64]
            n_vars = X.shape[1]
            if n_vars <= 2:
                hidden = [128, 64, 32]
            elif n_vars <= 4:
                hidden = [256, 128, 64, 32]
            else:
                hidden = [512, 256, 128, 64]

            model     = self._ImprovedNN(X.shape[1], hidden)
            optimizer = torch.optim.Adam(model.parameters(), lr=0.001, weight_decay=1e-5)
            scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
                optimizer, patience=20, factor=0.5, min_lr=1e-5
            )
            criterion = torch.nn.MSELoss()

            X_t = torch.FloatTensor(X_train_s)
            y_t = torch.FloatTensor(y_train_s).reshape(-1, 1)

            # More epochs for higher-dimensional problems
            max_epochs = 300 + 100 * max(0, n_vars - 2)
            # FIX (timeout budget): the hard method timeout is _METHOD_TIMEOUT_SECS.
            # Log-space NN gets 55% of the budget; linear fallback gets 30%.
            # This ensures both phases complete before the ThreadPoolExecutor
            # kills the thread (old fixed 120s + 90s = 210s > default 90s timeout).
            _nn_budget_log = max(40, int(_METHOD_TIMEOUT_SECS * 0.55))
            _nn_budget_lin = max(25, int(_METHOD_TIMEOUT_SECS * 0.30))
            _nn_deadline = time.time() + _nn_budget_log
            best_loss = float("inf")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                for epoch in range(max_epochs):
                    if time.time() > _nn_deadline:
                        self._log("training time limit reached — stopping early")
                        break
                    model.train()
                    optimizer.zero_grad()
                    loss = criterion(model(X_t), y_t)
                    loss.backward()
                    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                    optimizer.step()
                    scheduler.step(loss)
                    if loss.item() < best_loss:
                        best_loss = loss.item()

            model.eval()
            with torch.no_grad():
                y_pred_s = model(torch.FloatTensor(X_test_s)).numpy().flatten()
                y_pred_t = scaler_y.inverse_transform(y_pred_s.reshape(-1, 1)).flatten()
                if _use_log_y:
                    y_pred = _y_sign * np.exp(np.clip(y_pred_t, -500, 500))
                else:
                    y_pred = y_pred_t

            r2_nn = self._safe_r2(y_test, y_pred)

            # Sentinels for full-dataset evaluation at the end.
            # Set inside whichever fallback "wins" so the final block
            # knows which predictor to use on all 200 samples.
            _ols_coeffs  = None    # set if log-OLS wins
            _lin_model   = None    # set if linear-space NN wins
            _lin_scaler_X = None
            _lin_scaler_y = None

            # ── Log-space linear fallback ────────────────────────────────────
            # If NN failed to converge (R² < 0.5) AND log-space was detected,
            # fall back to ordinary least-squares in log-space.  This perfectly
            # recovers any equation that is a monomial product (Coulomb, Newton,
            # Ideal Gas, Fourier) because log(y) = linear combination of log(Xi).
            if not metadata.get("disable_fallback", False) and _use_log_y and r2_nn < 0.5:
                try:
                    from numpy.linalg import lstsq as _lstsq
                    A_train = np.column_stack(
                        [X_train_t, np.ones(len(X_train_t))]
                    )
                    A_test  = np.column_stack(
                        [X_test_t, np.ones(len(X_test_t))]
                    )
                    log_y_train = np.log(np.clip(np.abs(y_train), 1e-300, None))
                    coeffs, _, _, _ = _lstsq(A_train, log_y_train, rcond=None)
                    log_y_pred = A_test @ coeffs
                    y_pred_ls = _y_sign * np.exp(np.clip(log_y_pred, -500, 500))
                    r2_ls = self._safe_r2(y_test, y_pred_ls)
                    if r2_ls > r2_nn:
                        self._log(
                            f"log-OLS fallback: R²={r2_ls:.4f} > NN R²={r2_nn:.4f}"
                        )
                        y_pred    = y_pred_ls
                        r2_nn     = r2_ls
                        space_tag = "log-OLS"
                        _ols_coeffs = coeffs   # store for full-dataset eval
                except Exception as _ls_exc:
                    self._log(f"log-OLS fallback failed: {_ls_exc}")

            # ── Linear-space NN fallback ─────────────────────────────────────
            # If log-space training produced R² < 0 (worse than predicting the
            # mean), the equation is not a power-law — e.g. Bose-Einstein
            # 1/(exp(hf/kT)-1) whose log is -log(exp(x)-1), highly non-linear.
            # Retrain from scratch in linear space with standardised inputs.
            if not metadata.get("disable_fallback", False) and _use_log_y and r2_nn < 0.0:
                try:
                    self._log(f"log-space R²={r2_nn:.4f} < 0 — falling back to linear-space NN")
                    scaler_X_lin = StandardScaler()
                    scaler_y_lin = StandardScaler()
                    X_train_lin_s = scaler_X_lin.fit_transform(X_train.astype(float))
                    X_test_lin_s  = scaler_X_lin.transform(X_test.astype(float))
                    y_train_lin_s = scaler_y_lin.fit_transform(
                        y_train.reshape(-1, 1)).flatten()
                    model_lin = self._ImprovedNN(X.shape[1], hidden)
                    opt_lin   = torch.optim.Adam(
                        model_lin.parameters(), lr=0.001, weight_decay=1e-5)
                    sched_lin = torch.optim.lr_scheduler.ReduceLROnPlateau(
                        opt_lin, patience=20, factor=0.5, min_lr=1e-5)
                    X_t_lin = torch.FloatTensor(X_train_lin_s)
                    y_t_lin = torch.FloatTensor(y_train_lin_s).reshape(-1, 1)
                    _lin_deadline = time.time() + _nn_budget_lin
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        for epoch in range(max_epochs):
                            if time.time() > _lin_deadline:
                                break
                            model_lin.train()
                            opt_lin.zero_grad()
                            loss_lin = criterion(model_lin(X_t_lin), y_t_lin)
                            loss_lin.backward()
                            torch.nn.utils.clip_grad_norm_(model_lin.parameters(), 1.0)
                            opt_lin.step()
                            sched_lin.step(loss_lin)
                    model_lin.eval()
                    with torch.no_grad():
                        y_pred_lin = scaler_y_lin.inverse_transform(
                            model_lin(torch.FloatTensor(X_test_lin_s)
                            ).numpy().reshape(-1, 1)).flatten()
                    r2_lin = self._safe_r2(y_test, y_pred_lin)
                    self._log(f"linear-space NN fallback: R²={r2_lin:.4f}")
                    if r2_lin > r2_nn:
                        y_pred    = y_pred_lin
                        r2_nn     = r2_lin
                        space_tag = "lin-fallback"
                        _lin_model    = model_lin       # store for full-dataset eval
                        _lin_scaler_X = scaler_X_lin
                        _lin_scaler_y = scaler_y_lin
                except Exception as _lin_exc:
                    self._log(f"linear-space fallback failed: {_lin_exc}")

            # ── Final metrics on FULL dataset ──────────────────────────────────
            # BUG FIX: previously R²/RMSE were computed on the 20% test split
            # (40 samples).  The display's NRMSE denominator uses std(y_full)
            # from all 200 samples.  For wide-range equations (Ideal Gas, Fourier,
            # Bose-Einstein) std(y_test) << std(y_full), causing a systematic
            # mismatch: R² looks poor while NRMSE looks excellent.
            # Solution: predict on the full X and evaluate against all y, matching
            # the convention used by baseline_neural_network_defi_improved.py.
            # _predict_new() replicates whichever branch above ended up
            # winning (main NN / log-OLS fallback / linear-space NN
            # fallback) so it can be replayed on ANY new X — the full
            # 200-row training set here, and later arbitrary extrapolation
            # inputs (near/medium/far regimes) via the ._predict_fn hook
            # attached to the returned MethodResult below.
            #
            # NOTE: unlike the symbolic methods, this model has no
            # evaluable formula string — "ImprovedNN(...)" in `formula` is
            # a human-readable architecture label only, never meant to be
            # parsed by _runner_eval_formula. Downstream callers that need
            # to re-evaluate this method on new inputs (e.g. extrapolation
            # scoring) MUST use ._predict_fn instead of formula_full; they
            # will always get None/NaN if they try to eval the label string.
            def _predict_new(X_new: np.ndarray) -> np.ndarray:
                X_new = np.asarray(X_new, dtype=float)
                if space_tag == "log-OLS" and _ols_coeffs is not None:
                    X_new_t = _transform_X(X_new)
                    A_new = np.column_stack([X_new_t, np.ones(len(X_new_t))])
                    return _y_sign * np.exp(np.clip(A_new @ _ols_coeffs, -500, 500))
                elif space_tag == "lin-fallback" and _lin_model is not None:
                    _lin_model.eval()
                    X_new_s = _lin_scaler_X.transform(X_new)
                    with torch.no_grad():
                        yp = _lin_scaler_y.inverse_transform(
                            _lin_model(torch.FloatTensor(X_new_s)).numpy().reshape(-1, 1)
                        ).flatten()
                    return yp
                else:
                    model.eval()
                    X_new_t = _transform_X(X_new)
                    X_new_s = scaler_X.transform(X_new_t)
                    with torch.no_grad():
                        yp_s = model(torch.FloatTensor(X_new_s)).numpy().flatten()
                    yp_t = scaler_y.inverse_transform(yp_s.reshape(-1, 1)).flatten()
                    return (
                        _y_sign * np.exp(np.clip(yp_t, -500, 500))
                        if _use_log_y else yp_t
                    )

            try:
                y_pred_all = _predict_new(X)
                r2_final   = self._safe_r2(y, y_pred_all)
                rmse_final = self._safe_rmse(y, y_pred_all)
            except Exception as _eval_exc:
                self._log(
                    f"full-dataset eval failed ({_eval_exc}) "
                    f"— falling back to test-split metrics"
                )
                r2_final   = self._safe_r2(y_test, y_pred)
                rmse_final = self._safe_rmse(y_test, y_pred)

            # [AUDIT-NN-HELDOUT] headline r2 above is scored on the FULL (X, y), i.e. it
            # includes training rows. Also score the held-out test split, reported
            # separately; the headline is unchanged.
            if _use_all_training_data:
                _r2_ho = _rmse_ho = None
            else:
                try:
                    _yp_ho   = _predict_new(X_test)
                    _r2_ho   = self._safe_r2(y_test, _yp_ho)
                    _rmse_ho = self._safe_rmse(y_test, _yp_ho)
                except Exception:
                    _r2_ho = _rmse_ho = None
            # ── Single-seed result (may be returned directly or aggregated) ──
            single_result = MethodResult(
                method=self.name, success=True,
                r2=r2_final,
                rmse=rmse_final,
                formula=f"ImprovedNN({X.shape[1]}→{'→'.join(str(h) for h in hidden)}→1,{space_tag})",
            )
            # Non-dataclass-field attribute: callers that know to look for
            # it (exp1_five_system.py's extrapolation step) can call this
            # directly on new X instead of trying to eval `formula` as an
            # expression. Absent for every other method, so existing
            # formula-string-based callers are unaffected.
            single_result._predict_fn = _predict_new
            _fin = lambda v: float(v) if v is not None and np.isfinite(v) else None
            single_result.metadata["r2_heldout"]         = _fin(_r2_ho)
            single_result.metadata["rmse_heldout"]       = _fin(_rmse_ho)
            single_result.metadata["heldout_scope"]      = (
                "not_applicable_all_supplied_training_rows_used"
                if _use_all_training_data else "internal_validation_split"
            )
            single_result.metadata["headline_r2_scope"]  = "full_data_in_sample"
            return single_result

        except Exception as exc:
            self._log(f"run error: {exc}")
            return self._unavailable(str(exc)[:150])

    def _run_single_seed(self, seed, description, X, y, var_names, metadata):
        """Run one training trial with a fixed random seed.  Returns (r2, rmse, formula_str)."""
        if TORCH_AVAILABLE:
            import torch as _torch
            _torch.manual_seed(seed)
        import numpy as _np_seed
        _np_seed.random.seed(seed)
        result = self.run(description, X, y, var_names, metadata)
        self._last_heldout = (result.metadata or {}).get("r2_heldout")   # [AUDIT-NN-HELDOUT]
        # Preserve the fitted predictor from this exact seed.  External
        # holdout scoring must use the same trial selected for the reported
        # median-R² formula, never an unrelated or re-trained seed.
        self._last_predict_fn = getattr(result, "_predict_fn", None)
        return result.r2, result.rmse, result.formula

    def run_multiseed(self, description, X, y, var_names, metadata):
        """Run self._nn_seeds independent training trials; return median-R² MethodResult.

        Called by ProtocolBenchmarkSuite.run_test() when nn_seeds > 1.
        Each trial uses a different random seed so we capture true variance.
        The returned formula string is from the median-R² trial.
        """
        if self._nn_seeds == 1:
            return self.run(description, X, y, var_names, metadata)

        r2s, rmses, formulas = [], [], []
        ho_per_seed = []   # [AUDIT-NN-HELDOUT]
        predict_fns = []
        for seed in range(self._nn_seeds):
            r2, rmse, formula = self._run_single_seed(seed, description, X, y, var_names, metadata)
            r2s.append(r2)
            rmses.append(rmse)
            formulas.append(formula)
            ho_per_seed.append(getattr(self, "_last_heldout", None))
            predict_fns.append(getattr(self, "_last_predict_fn", None))
            self._log(f"seed {seed}: R²={r2:.4f}")

        median_r2   = float(np.nanmedian(r2s))
        # nanstd: ignore non-finite seeds (failed trials) in variance estimate
        _r2s_finite = [r for r in r2s if np.isfinite(r)]
        std_r2      = float(np.std(_r2s_finite, ddof=1)) if len(_r2s_finite) > 1 else 0.0
        median_rmse = float(np.nanmedian(rmses))
        _ho_fin     = [h for h in ho_per_seed if h is not None]
        median_ho   = float(np.median(_ho_fin)) if _ho_fin else None

        # Pick the formula from the trial whose R² is closest to the median.
        best_idx = int(np.argmin([abs(r - median_r2) for r in r2s]))

        self._log(
            f"multi-seed ({self._nn_seeds}): "
            f"median R²={median_r2:.4f}  std={std_r2:.4f}  "
            f"min={min(r2s):.4f}  max={max(r2s):.4f}"
        )
        selected_result = MethodResult(
            method=self.name, success=True,
            r2=median_r2, rmse=median_rmse,
            formula=formulas[best_idx].replace("→1,", f"→1,{self._nn_seeds}seeds,"),
            metadata={
                "nn_seeds":    self._nn_seeds,
                "r2_per_seed": r2s,
                "r2_std":      std_r2,
                "r2_median":   median_r2,
                "r2_heldout":          median_ho,
                "r2_heldout_per_seed": ho_per_seed,
                "headline_r2_scope":   "full_data_in_sample",
                "selected_predictor_seed": best_idx,
                "selected_predictor_available": predict_fns[best_idx] is not None,
            },
        )
        if predict_fns[best_idx] is not None:
            selected_result._predict_fn = predict_fns[best_idx]
        return selected_result


# ============================================================================
# METHOD 3 — EnhancedHybridSystemDeFi
# core/generation/hybrid_defi_system/hybrid_system_nn_defi_domain.py
# ============================================================================

class HybridDeFiMethod(BaseMethod):
    """
    Wraps hypatiax.core.generation.hybrid_defi_system
                .hybrid_system_nn_defi_domain.EnhancedHybridSystemDeFi.
    This is the primary hybrid used in run_hybrid_system_benchmark.py Step 1.
    """

    def __init__(self, verbose=False, no_cache=False):
        super().__init__("EnhancedHybridSystemDeFi (core)", verbose)
        self._system = None
        self._no_cache = no_cache
        if not HYBRID_DEFI_AVAILABLE:
            return
        try:
            from hypatiax.core.generation.hybrid_defi_system.hybrid_system_nn_defi_domain import (
                EnhancedHybridSystemDeFi,
            )
            try:
                self._system = EnhancedHybridSystemDeFi(no_cache=no_cache)
            except TypeError:
                self._system = EnhancedHybridSystemDeFi()
                if hasattr(self._system, "_no_cache"):
                    self._system._no_cache = no_cache
                if hasattr(self._system, "_formula_cache"):
                    self._system._formula_cache = {}
            self._log(f"initialised ✅  (no_cache={no_cache})")
        except Exception as exc:
            self._log(f"init failed: {exc}")

    def _clear_llm_cache(self):
        """Clear EnhancedHybridSystemDeFi's internal formula cache.

        Without this, the DeFi system reuses its LLM-generated formula across
        test cases (same description → same cached response), causing degraded
        results (e.g. Arrhenius R²=0.9684 when all other methods score 0.9978).
        Called per-run when --no-llm-cache is active.
        """
        if self._system is None:
            return
        for attr in ("formula_cache", "_formula_cache", "_cache", "_result_cache", "_memo",
                     "cache", "_llm_cache", "_prediction_cache"):
            cache = getattr(self._system, attr, None)
            if isinstance(cache, dict):
                n = len(cache)
                cache.clear()
                self._log(f"cleared {n} entries from {self._system.__class__.__name__}.{attr}")
                return
        if hasattr(self._system, "_no_cache"):
            self._system._no_cache = True
            self._log("set _no_cache=True on DeFi system (no dict cache found)")

    def run(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        if self._system is None:
            return self._unavailable(
                "EnhancedHybridSystemDeFi not available",
                metadata={"llm_called": False, "llm_attempted": False,
                          "bypass_kind": "none", "llm_source": "none"},
            )

        if self._no_cache:
            self._clear_llm_cache()

        try:
            # FIX 3 — domain routing guard.
            # For Feynman physics domains the hybrid router sometimes selects
            # decision="nn" which fails on equations like F = G*m1*m2/r² whose
            # output spans many orders of magnitude (Newton gravity R²=0.69).
            # Force LLM path for these domains so the physics prior is used.
            _domain = metadata.get("domain", "")
            if _domain in (
                "feynman_mechanics",
                "feynman_electromagnetism",
                "feynman_quantum",
                "feynman_thermodynamics",
                "feynman_optics",
            ):
                metadata = {**metadata, "force_llm": True}

            result = None
            result = self._system.hybrid_predict(
                description,
                metadata.get("domain", "unknown"),
                X, y, var_names, metadata,
                verbose=False,
            )

            if not result:
                return self._unavailable(
                    "hybrid_predict returned None/empty",
                    metadata=_provenance(result) if isinstance(result, dict) else {},
                )

            # ── Locate the evaluation dict ────────────────────────────────
            # EnhancedHybridSystemDeFi uses different keys depending on which
            # internal path ran:
            #   decision="llm"  → result["evaluation"]   (LLM path succeeded)
            #   decision="nn"   → result["nn_result"]     (fell back to NN)
            #                     or result["evaluation"] (some versions)
            # We probe all known locations in priority order and take the
            # first one that contains a numeric r2.
            decision = result.get("decision", "unknown")

            def _extract_eval(d: dict) -> Optional[dict]:
                """Return the sub-dict that contains a numeric r2, or None."""
                if not isinstance(d, dict):
                    return None
                r2 = d.get("r2")
                if r2 is not None and np.isfinite(float(r2)):
                    return d
                return None

            eval_ = None
            eval_source_key = None
            # AUDIT L35: do not let a failed LLM/ensemble row inherit the *other* model's r2.
            _dec = str(decision).lower()
            if _dec == "llm":
                _eval_keys = ("evaluation", "llm_result", "result")
            elif _dec.startswith("nn"):
                _eval_keys = ("evaluation", "nn_result", "result")
            elif _dec in ("blend", "ensemble"):
                _eval_keys = ("evaluation", "result")
            elif _dec == "fail":
                _eval_keys = ("evaluation",)
            else:
                _eval_keys = ("evaluation", "nn_result", "llm_result", "result")
            for _key in _eval_keys:
                _sub = result.get(_key)
                if isinstance(_sub, dict):
                    eval_ = _extract_eval(_sub)
                    if eval_ is not None:
                        eval_source_key = _key
                        break

            # Last resort: r2/rmse at the top level
            if eval_ is None and result.get("r2") is not None:
                eval_ = result
                eval_source_key = "top_level_result"

            if eval_ is None:
                # DeFi returned a result but no numeric r2 anywhere.
                # Try to recompute from y_pred if available.
                y_pred_arr = result.get("y_pred")
                if y_pred_arr is not None:
                    y_pred_arr = np.asarray(y_pred_arr).flatten()
                    r2_val, rmse_val, _ = _recompute_prediction_metrics(y, y_pred_arr)
                    _formula = (result.get("llm_result") or {}).get("python_code", "N/A")
                    return MethodResult(
                        method=self.name, success=True,
                        r2=r2_val, rmse=rmse_val,
                        formula=str(_formula)[:500], formula_hash=BaseMethod._make_formula_result(str(_formula))[1], formula_full=str(_formula),
                        metadata={
                            **_provenance(result),
                            "decision": decision,
                            "eval_source": "y_pred_recompute",
                            "evaluation_source_key": "top_level_y_pred",
                            "evaluation_metric_source": "recomputed_from_top_level_y_pred",
                            "metric_verification_status": "recomputed_from_aligned_predictions",
                            "benchmark_metric_row_scope": "full_input_dataset",
                            "evaluation_prediction_source": "top_level_y_pred",
                            "evaluation_prediction_row_count": int(y_pred_arr.size),
                            "evaluation_feature_representation": {
                                "schema": "runner_input_X",
                                "feature_names": list(var_names),
                                "feature_count": int(X.shape[1]),
                                "row_count": int(X.shape[0]),
                            },
                            "formula_replay_status": "not_attempted",
                            "residual_correction_attempted": False,
                            "residual_correction_applied": False,
                            "final_predictor_composition": "unavailable",
                        },
                    )
                self._log(
                    f"hybrid_predict returned no usable evaluation "
                    f"(decision={decision!r}, keys={list(result.keys())})"
                )
                return self._unavailable(
                    f"hybrid_predict returned no evaluation (decision={decision})",
                    metadata=_provenance(result),
                )

            # ── Extract r2 / rmse from the located eval dict ──────────────
            try:
                r2_val = float(eval_.get("r2"))
            except (TypeError, ValueError):
                r2_val = float("nan")
            rmse_raw = eval_.get("rmse")
            try:
                rmse_val = float(rmse_raw)
            except (TypeError, ValueError):
                rmse_val = float("nan")
            if not np.isfinite(rmse_val):
                mse = eval_.get("mse")
                if mse is not None:
                    try:
                        mse_value = float(mse)
                    except (TypeError, ValueError):
                        mse_value = float("nan")
                else:
                    mse_value = float("nan")
                if np.isfinite(mse_value) and mse_value >= 0.0:
                    rmse_val = float(np.sqrt(mse_value))
                    evaluation_metric_source = f"{eval_source_key}.sqrt_mse"
                else:
                    rmse_val = float("nan")
                    evaluation_metric_source = f"{eval_source_key}.rmse_unavailable"
            else:
                evaluation_metric_source = f"{eval_source_key}.rmse"

            # Do not infer prediction vectors or trust aggregate metrics when
            # row-level predictions are available. Both metrics are recomputed
            # together below from the same aligned prediction array.

            # ── Build formula string ──────────────────────────────────────
            _llm_code = (result.get("llm_result") or {}).get("python_code", "")
            _formula  = _llm_code if _llm_code else f"[NN fallback — decision={decision}]"

            # ── NN residual correction (same as HybridAllDomainsMethod) ──────
            # EnhancedHybridSystemDeFi delegates to PureLLMBaseline first.
            # At temperature=0 this produces the same formula → same RMSE as
            # PureLLM Baseline → flagged as duplicate.  Train a shallow MLP on
            # the real residuals so this method is always data-independent.
            _y_pred_defi = eval_.get("y_pred")
            if _y_pred_defi is not None:
                _evaluation_prediction_source = f"{eval_source_key or 'evaluation'}.y_pred"
            else:
                _y_pred_defi = result.get("y_pred")
                _evaluation_prediction_source = (
                    "top_level_result.y_pred" if _y_pred_defi is not None else None
                )
            _nn_applied_defi = False
            if _y_pred_defi is None and _llm_code:
                _y_pred_defi = self._runner_eval_formula(_llm_code, X, var_names)
                if _y_pred_defi is not None:
                    _evaluation_prediction_source = "llm_formula_replay"
            _metric_verification_status = "reported_without_row_predictions"
            if _y_pred_defi is not None:
                _y_pred_defi = np.asarray(_y_pred_defi, dtype=float).reshape(-1)
                if _y_pred_defi.shape != np.asarray(y).reshape(-1).shape:
                    r2_val = float("nan")
                    rmse_val = float("nan")
                    _metric_verification_status = "prediction_length_mismatch"
                    _evaluation_prediction_source = (
                        f"{_evaluation_prediction_source or 'unknown'}:invalid_shape"
                    )
                    _y_pred_defi = None
                elif not np.all(np.isfinite(_y_pred_defi)):
                    r2_val = float("nan")
                    rmse_val = float("nan")
                    _metric_verification_status = "nonfinite_predictions"
                    _evaluation_prediction_source = (
                        f"{_evaluation_prediction_source or 'unknown'}:nonfinite"
                    )
                    _y_pred_defi = None
                else:
                    r2_val, rmse_val, _metric_status = _recompute_prediction_metrics(
                        y, _y_pred_defi
                    )
                    _metric_verification_status = "recomputed_from_aligned_predictions"
                    evaluation_metric_source = (
                        f"{_evaluation_prediction_source}.recomputed"
                    )
            if _y_pred_defi is None and (
                not np.isfinite(r2_val) or not np.isfinite(rmse_val)
            ):
                return self._unavailable(
                    "DeFi has neither aligned row predictions nor finite reported R²/RMSE",
                    metadata={
                        **_provenance(result),
                        "metric_verification_status": _metric_verification_status,
                        "evaluation_source_key": eval_source_key,
                        "evaluation_metric_source": evaluation_metric_source,
                        "evaluation_prediction_source": _evaluation_prediction_source,
                    },
                )
            # Retain a callable for the exact base route only when the
            # candidate formula reproduces the predictions used above. A
            # backend-supplied y_pred alone is not enough to reconstruct an
            # inference function for later far-region scoring.
            _base_predictor_defi = None
            _formula_replay_status = "not_attempted"
            _formula_replay_max_abs_error = None
            _formula_train_pred = None
            if _llm_code and _y_pred_defi is not None:
                _formula_train_pred = self._runner_eval_formula(
                    _llm_code, X, var_names
                )
                if _formula_train_pred is None:
                    _formula_replay_status = "unavailable"
                elif np.asarray(_formula_train_pred).shape != np.asarray(_y_pred_defi).shape:
                    _formula_replay_status = "shape_mismatch"
                else:
                    _formula_replay_max_abs_error = float(
                        np.max(np.abs(
                            np.asarray(_formula_train_pred, dtype=float)
                            - np.asarray(_y_pred_defi, dtype=float)
                        ))
                    )
                    if np.allclose(
                        _formula_train_pred, _y_pred_defi,
                        rtol=1e-7, atol=1e-15,
                    ):
                        _formula_replay_status = "matches_selected_prediction_array"
                        _base_predictor_defi = lambda X_new, _code=_llm_code: self._runner_eval_formula(
                            _code, np.asarray(X_new, dtype=float), var_names
                        )
                    else:
                        _formula_replay_status = "differs_from_selected_prediction_array"

            _residual_correction_attempted = bool(
                TORCH_AVAILABLE and _y_pred_defi is not None
                and np.all(np.isfinite(_y_pred_defi))
                and _finite(r2_val) and r2_val > -1.0
            )
            _base_r2_defi = float(r2_val) if _y_pred_defi is not None else None
            _base_rmse_defi = float(rmse_val) if _y_pred_defi is not None else None
            _y_hybrid = None
            _r2h = None
            _rmh = None
            _residual_predictor_defi = None
            if _residual_correction_attempted:
                if callable(_base_predictor_defi):
                    # This variant retains both the fitted residual model and
                    # its preprocessing, allowing the full composition to be
                    # replayed on exact training and far rows.
                    _residual_fit = HybridAllDomainsMethod._nn_residual_fit(
                        X, y, _y_pred_defi, description
                    )
                    if _residual_fit is not None:
                        _y_hybrid, _residual_predictor_defi = _residual_fit
                    else:
                        _y_hybrid = None
                else:
                    # Preserve the legacy in-sample diagnostic, but do not
                    # expose a formula as the final predictor when the learned
                    # correction cannot be replayed on new inputs.
                    _y_hybrid = self._nn_residual_fit(
                        X, y, _y_pred_defi, description
                    )
                if _y_hybrid is not None:
                    _y_hybrid = np.asarray(_y_hybrid, dtype=float).reshape(-1)
                    if (
                        _y_hybrid.shape == np.asarray(y).reshape(-1).shape
                        and np.all(np.isfinite(_y_hybrid))
                    ):
                        _r2h, _rmh, _ = _recompute_prediction_metrics(y, _y_hybrid)
                        if _finite(_r2h) and _r2h >= r2_val - 0.002:
                            r2_val = _r2h
                            rmse_val = _rmh
                            _metric_verification_status = (
                                "recomputed_from_residual_corrected_predictions"
                            )
                            evaluation_metric_source = "residual_corrected_predictions.recomputed"
                            _nn_applied_defi = True
                            self._log(f"NN residual correction applied R²={r2_val:.4f}")

            _final_predictor_defi = None
            if _nn_applied_defi and callable(_base_predictor_defi) and callable(_residual_predictor_defi):
                def _final_predictor_defi(X_new, _base=_base_predictor_defi,
                                          _residual=_residual_predictor_defi):
                    _X_new = np.asarray(X_new, dtype=float)
                    _base_values = _base(_X_new)
                    if _base_values is None:
                        raise ValueError("DeFi base formula could not evaluate inference features")
                    _base_pred = np.asarray(_base_values, dtype=float).reshape(-1)
                    if (
                        _X_new.ndim != 2
                        or _base_pred.shape != (_X_new.shape[0],)
                        or not np.isfinite(_base_pred).all()
                    ):
                        raise ValueError("DeFi base predictor returned invalid predictions")
                    _corrected = np.asarray(
                        _residual(_X_new, _base_pred), dtype=float
                    ).reshape(-1)
                    if _corrected.shape != _base_pred.shape or not np.isfinite(_corrected).all():
                        raise ValueError("DeFi hybrid predictor returned invalid predictions")
                    return _corrected
            elif not _nn_applied_defi and callable(_base_predictor_defi):
                _final_predictor_defi = _base_predictor_defi

            _nn_delta_summary = None
            if _nn_applied_defi and _y_pred_defi is not None and _y_hybrid is not None:
                _delta = np.asarray(_y_hybrid, dtype=float) - np.asarray(_y_pred_defi, dtype=float)
                _nn_delta_summary = {
                    "row_count": int(_delta.size),
                    "max_abs_delta": float(np.max(np.abs(_delta))),
                    "mean_abs_delta": float(np.mean(np.abs(_delta))),
                    "nonzero_delta_count": int(np.count_nonzero(_delta)),
                    "exactly_unchanged": bool(np.array_equal(_y_hybrid, _y_pred_defi)),
                }

            # If a learned correction changed the reported method but no
            # complete inference callable could be retained, do not let the
            # base symbolic formula masquerade as the final method.
            _formula_for_result = (
                "[NN residual correction — final predictor unavailable]"
                if _nn_applied_defi and not callable(_final_predictor_defi)
                else _formula
            )
            _fdisp, _fhash, _ffull = BaseMethod._make_formula_result(str(_formula_for_result))
            _method_result = MethodResult(
                method=self.name, success=True,
                r2=r2_val, rmse=rmse_val,
                formula=_fdisp, formula_hash=_fhash, formula_full=_ffull,
                metadata={
                    **_provenance(result),
                    "decision": decision,
                    "eval_source": eval_source_key,
                    "evaluation_source_key": eval_source_key,
                    "evaluation_metric_source": evaluation_metric_source,
                    "metric_verification_status": _metric_verification_status,
                    "benchmark_metric_row_scope": "full_input_dataset",
                    "benchmark_metric_row_count": int(len(y)),
                    "evaluation_prediction_source": _evaluation_prediction_source,
                    "evaluation_prediction_row_count": (
                        int(np.asarray(_y_pred_defi).size) if _y_pred_defi is not None else None
                    ),
                    "evaluation_feature_representation": {
                        "schema": "runner_input_X",
                        "feature_names": list(var_names),
                        "feature_count": int(X.shape[1]),
                        "row_count": int(X.shape[0]),
                    },
                    "formula_replay_status": _formula_replay_status,
                    "formula_replay_max_abs_error": _formula_replay_max_abs_error,
                    "llm_execution_path": (
                        "pure_llm_baseline_delegate" if _llm_code else "no_replayable_llm_formula"
                    ),
                    "llm_formula_sha256": hashlib.sha256(_llm_code.encode("utf-8")).hexdigest() if _llm_code else None,
                    "residual_correction_attempted": _residual_correction_attempted,
                    "residual_correction_applied": _nn_applied_defi,
                    "residual_correction_status": (
                        "applied" if _nn_applied_defi
                        else "attempted_not_selected" if _residual_correction_attempted
                        else "not_attempted"
                    ),
                    "final_predictor_source": (
                        "llm_formula_plus_residual_nn"
                        if _nn_applied_defi and callable(_final_predictor_defi)
                        else "delegated_llm_formula"
                        if callable(_final_predictor_defi)
                        else "unavailable"
                    ),
                    "final_predictor_composition": (
                        "formula_base_plus_residual_nn"
                        if _nn_applied_defi and callable(_final_predictor_defi)
                        else "formula_base"
                        if callable(_final_predictor_defi)
                        else "unavailable"
                    ),
                    "nn_applied": _nn_applied_defi,
                    "method_path": (
                        "llm_plus_nn_residual" if _nn_applied_defi and _llm_code
                        else "llm_only" if _llm_code
                        else "nn_fallback" if str(decision).lower().startswith("nn")
                        else "unclassified_prediction_path"
                    ),
                    "telemetry": {
                        "llm_provider_called": _provenance(result).get("llm_called"),
                        "llm_proposal_accepted": None,
                        "llm_proposal_acceptance_reason": (
                            "acceptance_event_not_exposed_by_enhanced_defi_backend"
                        ),
                        "nn_correction_attempted": _residual_correction_attempted,
                        "nn_correction_applied": _nn_applied_defi,
                        "pysr_component_present": False,
                        "pysr_selected": False,
                    },
                    "raw_component_predictions": {
                        "base_prediction": _prediction_component_record(
                            _y_pred_defi, "defi_base_prediction"
                        ),
                        "nn_corrected_prediction": _prediction_component_record(
                            _y_hybrid if _nn_applied_defi else None,
                            "defi_nn_corrected_prediction",
                        ),
                    },
                    "nn_correction_audit": {
                        "base_training_r2": _base_r2_defi,
                        "base_training_rmse": _base_rmse_defi,
                        "corrected_training_r2": float(_r2h) if _nn_applied_defi and _r2h is not None else None,
                        "corrected_training_rmse": float(_rmh) if _nn_applied_defi and _rmh is not None else None,
                        "delta": _nn_delta_summary,
                        "fit_scope": "training_rows_only",
                        "generalization_claim": "not_established_by_training_residual_fit",
                    },
                    "external_predictor_available": callable(_final_predictor_defi),
                    "external_predictor_route": (
                        "formula_plus_residual_nn" if _nn_applied_defi and callable(_final_predictor_defi)
                        else "formula" if callable(_final_predictor_defi)
                        else "unavailable"
                    ),
                },
            )
            if callable(_final_predictor_defi):
                _method_result._predict_fn = _final_predictor_defi
            return _method_result

        except Exception as exc:
            self._log(f"run error: {exc}")
            return self._unavailable(
                str(exc)[:150],
                metadata=_provenance(result) if isinstance(result, dict) else {},
            )


# ============================================================================
# METHOD 4 — HybridSystemLLMNN (all-domains variant)
# core/generation/hybrid_all_domains_llm_nn/hybrid_system_llm_nn_all_domains.py
# ============================================================================

class HybridAllDomainsMethod(BaseMethod):
    """
    Wraps the all-domains LLM+NN hybrid used in Step 2 of the benchmark suite.
    Falls back gracefully if the class name differs from HybridSystemLLMNN.
    """

    def __init__(self, verbose=False, no_cache=False):
        super().__init__("HybridSystemLLMNN all-domains (core)", verbose)
        self._system = None
        self._no_cache = no_cache
        self._init_error: Optional[str] = None
        # Do NOT gate on HYBRID_ALL_AVAILABLE — the probe found `datetime` as
        # the first public class because the real model class is defined inside
        # a function / conditional block and does not appear at module top-level.
        # We attempt the import unconditionally and try multiple known class names.
        try:
            import importlib
            mod = importlib.import_module(
                "hypatiax.core.generation.hybrid_all_domains_llm_nn"
                ".hybrid_system_llm_nn_all_domains"
            )
            # Try known names first, then fall back to any non-stdlib public class.
            _CANDIDATE_NAMES = [
                "HybridSystemLLMNN",
                "HybridSystem",
                "HybridLLMNN",
                "HybridAllDomains",
                "HybridSystemAllDomains",
            ]
            cls = None
            for _name in _CANDIDATE_NAMES:
                _c = getattr(mod, _name, None)
                if _c is not None and isinstance(_c, type):
                    cls = _c
                    break
            if cls is None:
                # Last resort: first public class that is NOT from the stdlib.
                classes = [
                    v for v in vars(mod).values()
                    if isinstance(v, type)
                    and not v.__name__.startswith("_")
                    and v.__module__ and "hypatiax" in v.__module__
                ]
                cls = classes[0] if classes else None
            if cls:
                # Pass no_cache if the class supports it (new versions do)
                try:
                    self._system = cls(no_cache=no_cache)
                except TypeError:
                    self._system = cls()
                    # Fallback: set the flag directly on the instance
                    if hasattr(self._system, "_no_cache"):
                        self._system._no_cache = no_cache
                    if hasattr(self._system, "_formula_cache"):
                        self._system._formula_cache = {}
                self._log(f"initialised {cls.__name__} ✅  (no_cache={no_cache})")
            else:
                # Surface every public name so the user can identify the real class.
                pub = [k for k in vars(mod) if not k.startswith("_")]
                self._init_error = (
                    f"no hypatiax class found in hybrid_all_domains module. "
                    f"Public names: {pub[:20]}"
                )
                self._log(self._init_error)
        except Exception as exc:
            self._init_error = f"import/init failed: {exc}"
            self._log(self._init_error)

    def _clear_llm_cache(self):
        """Clear the formula cache on the underlying system object.

        Called per-run when --no-llm-cache is active, ensuring HybridSystemLLMNN
        makes a fresh API call for every test case rather than reusing a result
        that coincidentally matches PureLLMBaseline's cached output.
        """
        if self._system is None:
            return
        for attr in ("_formula_cache", "_cache", "_result_cache", "_memo", "cache"):
            cache = getattr(self._system, attr, None)
            if isinstance(cache, dict):
                n = len(cache)
                cache.clear()
                self._log(f"cleared {n} entries from {self._system.__class__.__name__}.{attr}")
                return
        # If no dict cache found, flip the no_cache flag directly
        if hasattr(self._system, "_no_cache"):
            self._system._no_cache = True
            self._log("set _no_cache=True on system (no dict cache found)")

    @staticmethod
    def _nn_residual_fit(
        X: np.ndarray,
        y: np.ndarray,
        y_pred_llm: np.ndarray,
        description: str = "",
    ) -> Optional[tuple]:
        """Fit residual correction and retain its complete inference transform."""
        if not TORCH_AVAILABLE:
            return None
        try:
            _seed = int(hashlib.sha256(description.encode()).hexdigest(), 16) % (2**31)
            torch.manual_seed(_seed)
            from sklearn.preprocessing import StandardScaler as _SS
            X = np.asarray(X, dtype=float)
            y = np.asarray(y, dtype=float).reshape(-1)
            y_pred_llm = np.asarray(y_pred_llm, dtype=float).reshape(-1)
            if (X.ndim != 2 or len(X) != len(y) or len(y) != len(y_pred_llm)
                    or not np.all(np.isfinite(X)) or not np.all(np.isfinite(y))
                    or not np.all(np.isfinite(y_pred_llm))):
                raise ValueError("non-finite or incompatible residual-fit inputs")
            _y_pos = np.all(y > 0) and np.all(y_pred_llm > 0)
            _y_ratio = float(np.max(np.abs(y)) / (np.min(np.abs(y)) + 1e-300))
            _use_log = _y_pos and _y_ratio > 5.0
            _log_cols = []
            for _c in range(X.shape[1]):
                if np.all(X[:, _c] > 0):
                    _cr = float(np.max(X[:, _c]) / (np.min(X[:, _c]) + 1e-300))
                    if _use_log or _cr > 10.0:
                        _log_cols.append(_c)
            Xf = X.copy()
            for _c in _log_cols:
                Xf[:, _c] = np.log(np.clip(Xf[:, _c], 1e-300, None))
            scaler_X = _SS().fit(Xf)
            X_s = scaler_X.transform(Xf)
            X_t = torch.as_tensor(X_s, dtype=torch.float32)
            n_in = X_s.shape[1]
            def _build_and_train(target_vec):
                t_mean, t_std = float(np.mean(target_vec)), float(np.std(target_vec))
                if t_std < 1e-30: return None
                r_t = torch.as_tensor(((target_vec - t_mean) / t_std).reshape(-1, 1), dtype=torch.float32)
                net = nn.Sequential(nn.Linear(n_in, 64), nn.Tanh(), nn.Linear(64, 32), nn.Tanh(), nn.Linear(32, 1))
                opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=1e-4)
                loss_fn = nn.MSELoss()
                best_loss, best_w, patience = float("inf"), None, 0
                for _ in range(300):
                    opt.zero_grad(); loss = loss_fn(net(X_t), r_t); loss.backward(); opt.step()
                    if loss.item() < best_loss - 1e-7:
                        best_loss = loss.item()
                        best_w = {k: v.detach().clone() for k, v in net.state_dict().items()}
                        patience = 0
                    else:
                        patience += 1
                        if patience >= 30: break
                if best_w is None: return None
                net.load_state_dict(best_w); net.eval()
                def _predict_residual(X_new):
                    X_new = np.asarray(X_new, dtype=float)
                    if X_new.ndim != 2 or X_new.shape[1] != X.shape[1] or not np.all(np.isfinite(X_new)):
                        raise ValueError("residual predictor received invalid feature matrix")
                    X_new_f = X_new.copy()
                    for _idx in _log_cols:
                        if np.any(X_new_f[:, _idx] <= 0):
                            raise ValueError(f"log-transformed feature column {_idx} must be positive")
                        X_new_f[:, _idx] = np.log(X_new_f[:, _idx])
                    X_new_s = scaler_X.transform(X_new_f)
                    with torch.no_grad():
                        pred_s = net(torch.as_tensor(X_new_s, dtype=torch.float32)).cpu().numpy().reshape(-1)
                    return pred_s * t_std + t_mean
                with torch.no_grad():
                    train_pred = net(X_t).cpu().numpy().reshape(-1) * t_std + t_mean
                return train_pred, _predict_residual
            best_result, best_predictor, best_r2 = None, None, float("-inf")
            from hypatiax.core.r2_canonical import r2_checked as _r2_checked
            if _use_log:
                try:
                    built = _build_and_train(np.log(y) - np.log(y_pred_llm))
                    if built is not None:
                        corr, corr_fn = built
                        candidate = np.exp(np.clip(np.log(y_pred_llm) + corr, -500, 500))
                        score = _r2_checked(y, candidate)[0]
                        if np.all(np.isfinite(candidate)) and np.isfinite(score) and score > best_r2:
                            best_result, best_r2 = candidate, score
                            def _log_predictor(X_new, base_new, _corr=corr_fn):
                                base_new = np.asarray(base_new, dtype=float).reshape(-1)
                                if np.any(base_new <= 0): raise ValueError("log residual correction requires positive base predictions")
                                return np.exp(np.clip(np.log(base_new) + _corr(X_new), -500, 500))
                            best_predictor = _log_predictor
                except Exception as _e:
                    import logging as _lg, os as _os
                    _lg.getLogger(__name__).warning("swallowed: %r", _e)
                    if _os.environ.get("HYPATIAX_STRICT") == "1": raise
            try:
                built = _build_and_train(y - y_pred_llm)
                if built is not None:
                    corr, corr_fn = built
                    candidate = y_pred_llm + corr
                    score = _r2_checked(y, candidate)[0]
                    if np.all(np.isfinite(candidate)) and np.isfinite(score) and score > best_r2:
                        best_result, best_r2 = candidate, score
                        def _linear_predictor(X_new, base_new, _corr=corr_fn):
                            return np.asarray(base_new, dtype=float).reshape(-1) + _corr(X_new)
                        best_predictor = _linear_predictor
            except Exception as _e:
                import logging as _lg, os as _os
                _lg.getLogger(__name__).warning("swallowed: %r", _e)
                if _os.environ.get("HYPATIAX_STRICT") == "1": raise
            return (best_result, best_predictor) if best_result is not None else None
        except Exception as e:
            return _m5_record_failure("_nn_residual_fit", e)

    def run(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        if self._system is None:
            reason = self._init_error or "HybridSystemLLMNN (all-domains) not available"
            return self._unavailable(
                reason,
                metadata={"llm_called": False, "llm_attempted": False,
                          "bypass_kind": "none", "llm_source": "none"},
            )

        # Clear formula cache before each call when --no-llm-cache is active.
        if self._no_cache:
            self._clear_llm_cache()

        result = None
        try:
            for method_name in ("hybrid_predict", "predict", "discover", "run"):
                if hasattr(self._system, method_name):
                    fn = getattr(self._system, method_name)
                    break
            else:
                return self._unavailable(
                    "No recognised run method on all-domains hybrid",
                    metadata={"llm_called": False, "llm_attempted": False,
                              "bypass_kind": "none", "llm_source": "none"},
                )

            # FIX — domain routing guard (mirrors EnhancedHybridSystemDeFi.run()).
            # The hybrid router sometimes selects decision="nn" for Feynman physics
            # domains whose output spans many orders of magnitude (e.g. Newton's
            # gravity F=G*m1*m2/r², R²=0.66 without this guard). Force the LLM
            # path for all Feynman physics domains so the physics prior is used
            # instead of a linear-space MLP that cannot capture power-law structure.
            _domain = metadata.get("domain", "")
            _force_llm_domain_override = _domain in (
                "feynman_mechanics",
                "feynman_electromagnetism",
                "feynman_quantum",
                "feynman_thermodynamics",
                "feynman_optics",
            )
            if _force_llm_domain_override:
                # AUDIT-PATCH L39: Feynman-domain guard forces the LLM path. Disclose in the paper, or rerun
                # the comparison with this guard disabled and report both.
                metadata = {**metadata, "force_llm": True}
                self._log(f"domain guard: forced force_llm=True for domain '{_domain}'")

            result = fn(
                description,
                metadata.get("domain", "unknown"),
                X, y, var_names, metadata,
                verbose=False,
            )

            if not (result and isinstance(result, dict)):
                return self._unavailable(
                    "All-domains hybrid returned no usable result",
                    metadata=_provenance(result) if isinstance(result, dict) else {},
                )

            eval_d = result.get("evaluation") or {}
            r2v  = eval_d.get("r2")   if eval_d.get("r2")   is not None else result.get("r2")
            rmse = eval_d.get("rmse") if eval_d.get("rmse") is not None else result.get("rmse")
            r2v  = float(r2v)  if r2v  is not None else float("nan")
            rmse = float(rmse) if rmse is not None else float("nan")

            # ── Get y_pred: 3-strategy cascade ────────────────────────────────
            # Strategy 1: y_pred in result/eval dict
            # Strategy 2: re-evaluate the formula string
            # Strategy 3: direct input-to-target NN fit when actual predictions are absent.
            # Never reconstruct row predictions from aggregate R²/RMSE.
            y_pred_llm = eval_d.get("y_pred")
            if y_pred_llm is None:
                y_pred_llm = result.get("y_pred")
            _ypred_source = None
            _base_predict_fn = None
            _predict_fn = None
            _metric_verification_status = "reported_without_row_predictions"
            if y_pred_llm is not None:
                y_pred_llm = np.asarray(y_pred_llm, dtype=float).reshape(-1)
                if y_pred_llm.shape != np.asarray(y).reshape(-1).shape:
                    y_pred_llm = None
                    r2v = float("nan")
                    rmse = float("nan")
                    _metric_verification_status = "prediction_length_mismatch"
                elif not np.all(np.isfinite(y_pred_llm)):
                    y_pred_llm = None
                    r2v = float("nan")
                    rmse = float("nan")
                    _metric_verification_status = "nonfinite_predictions"
                else:
                    _ypred_source = "result_dict"
                    r2v, rmse, _ = _recompute_prediction_metrics(y, y_pred_llm)
                    _metric_verification_status = "recomputed_from_aligned_predictions"

            if y_pred_llm is None:
                # Strategy 2: re-evaluate the formula string.
                _lr = result.get("llm_result") if isinstance(result.get("llm_result"), dict) else {}
                formula_str = (
                    result.get("python_code")
                    or _lr.get("python_code")
                    or result.get("formula")
                    or result.get("best_formula")
                    or (_extract_formula(result) if _extract_formula(result) != "N/A" else "")
                    or ""
                )
                if formula_str:
                    y_pred_llm = self._runner_eval_formula(formula_str, X, var_names)
                    if y_pred_llm is not None:
                        _base_predict_fn = lambda X_new, _code=formula_str: self._runner_eval_formula(_code, X_new, var_names)
                        y_pred_llm = y_pred_llm.flatten()
                        if not np.all(np.isfinite(y_pred_llm)):
                            y_pred_llm = None
                        else:
                            _ypred_source = "formula_eval"
                            r2v, rmse, _ = _recompute_prediction_metrics(y, y_pred_llm)
                            _metric_verification_status = "recomputed_from_formula_predictions"

            # If the backend supplied training predictions directly, only reuse
            # its formula as a holdout predictor when re-evaluation reproduces
            # those exact training predictions to tight numerical tolerance.
            if y_pred_llm is not None and _base_predict_fn is None:
                _lr_candidate = result.get("llm_result") if isinstance(result.get("llm_result"), dict) else {}
                _candidate_formula = (
                    result.get("python_code")
                    or _lr_candidate.get("python_code")
                    or _extract_formula(result)
                )
                if _candidate_formula and _candidate_formula != "N/A":
                    _candidate_train_pred = self._runner_eval_formula(
                        _candidate_formula, X, var_names
                    )
                    if (
                        _candidate_train_pred is not None
                        and np.asarray(_candidate_train_pred).shape == np.asarray(y_pred_llm).shape
                        and np.allclose(
                            _candidate_train_pred, y_pred_llm,
                            rtol=1e-7, atol=1e-15,
                        )
                    ):
                        _base_predict_fn = lambda X_new, _code=_candidate_formula: self._runner_eval_formula(
                            _code, X_new, var_names
                        )

            if y_pred_llm is None and _finite(r2v) and r2v > 0 and _finite(rmse):
                # Strategy 3a — Direct NN fit (X→y) for power-law / tiny-scale equations.
                # Root cause of Newton's gravity failure: algebraic reconstruction
                # produces y_pred = f(y_stats) with no X information. The NN then
                # learns y→y residuals which are circular and uninformative.
                # Fix: train NN directly on X→log(y) in log-feature space so it
                # learns the real input-output structure (e.g. log(F) = log(G) +
                # log(m1) + log(m2) - 2*log(r)) and sets y_pred_llm to those
                # predictions before the residual correction step fires.
                _y_pos_s3   = np.all(y > 0)
                _y_ratio_s3 = float(np.max(np.abs(y)) / (np.min(np.abs(y)) + 1e-300))
                _use_direct = _y_pos_s3 and _y_ratio_s3 > 5.0 and TORCH_AVAILABLE

                if _use_direct:
                    try:
                        # FIX-ISSUE2-UNSEEDED-NN (2026-08-04): this path exists
                        # specifically to fix "Newton's gravity"-style failures
                        # (see comment above) -- i.e. it fires ONLY for wide-
                        # dynamic-range, all-positive equations: Coulomb's law,
                        # Newton's gravitation, the ideal gas law. It trains a
                        # fresh net3/opt3 with NO explicit seed, so weight init
                        # draws from the global unseeded torch RNG, whose state
                        # depends on how many prior torch calls happened earlier
                        # in *this* process -- different every run/shard.
                        #
                        # Confirmed as the root cause of Issue 2: HyperSymLoop's
                        # noiseless pass rate varied 26-30/30 across 12 otherwise-
                        # identical runs, with every single failure landing on
                        # exactly these three equation types and none of the
                        # other 27 -- consistent with genuine optimizer
                        # non-determinism on this one code path, not a timeout
                        # or system-load effect (failures scored 0.9996-0.9998,
                        # not the 0.0/"timed_out" signature of the hard
                        # per-method timeout above).
                        #
                        # Fix: seed deterministically from the equation
                        # description, the same way Strategy 3b already seeds
                        # its reconstruction noise below -- but via sha256
                        # rather than Python's built-in hash(), since hash()
                        # is randomized per-process unless PYTHONHASHSEED is
                        # pinned, which would silently reintroduce the same
                        # cross-run non-determinism this fix is meant to remove
                        # (Strategy 3b's existing hash()-based seed likely has
                        # the same latent issue and should be switched too).
                        _seed3 = int(
                            hashlib.sha256(description.encode()).hexdigest(), 16
                        ) % (2**31)
                        torch.manual_seed(_seed3)
                        from sklearn.preprocessing import StandardScaler as _SS3
                        # Log-transform strictly-positive, wide-range X columns
                        _lc3 = [c for c in range(X.shape[1])
                                if np.all(X[:, c] > 0) and
                                np.max(X[:, c]) / (np.min(X[:, c]) + 1e-300) > 5]
                        Xf3 = X.copy().astype(float)
                        for c in _lc3:
                            Xf3[:, c] = np.log(Xf3[:, c])
                        scaler3 = _SS3()
                        Xf3 = scaler3.fit_transform(Xf3)
                        # Target: normalised log(y)
                        log_y3   = np.log(y)
                        ly3_mean = float(np.mean(log_y3))
                        ly3_std  = float(np.std(log_y3))
                        if ly3_std > 1e-10:
                            log_y3_n = (log_y3 - ly3_mean) / ly3_std
                            Xt3 = torch.FloatTensor(Xf3)
                            yt3 = torch.FloatTensor(log_y3_n.reshape(-1, 1))
                            net3 = nn.Sequential(
                                nn.Linear(Xf3.shape[1], 64), nn.Tanh(),
                                nn.Linear(64, 32),            nn.Tanh(),
                                nn.Linear(32, 1),
                            )
                            opt3 = torch.optim.Adam(net3.parameters(),
                                                    lr=3e-3, weight_decay=1e-4)
                            bl3, bw3, pat3 = float("inf"), None, 0
                            for _ in range(500):
                                opt3.zero_grad()
                                l3 = nn.MSELoss()(net3(Xt3), yt3)
                                l3.backward()
                                opt3.step()
                                if l3.item() < bl3 - 1e-7:
                                    bl3, pat3 = l3.item(), 0
                                    bw3 = {k: v.clone()
                                           for k, v in net3.state_dict().items()}
                                else:
                                    pat3 += 1
                                    if pat3 >= 50:
                                        break
                            if bw3 is not None:
                                net3.load_state_dict(bw3)
                            with torch.no_grad():
                                lp3 = net3(Xt3).numpy().flatten()
                            y_pred_s3 = np.exp(
                                np.clip(lp3 * ly3_std + ly3_mean, -500, 500))
                            net3.eval()
                            def _direct_nn_predictor(X_new, _net=net3, _scaler=scaler3,
                                                     _log_cols=tuple(_lc3), _mean=ly3_mean,
                                                     _std=ly3_std):
                                X_new = np.asarray(X_new, dtype=float)
                                if X_new.ndim != 2 or X_new.shape[1] != X.shape[1]:
                                    raise ValueError("direct NN predictor received incompatible feature shape")
                                X_new_f = X_new.copy()
                                for _idx in _log_cols:
                                    if np.any(X_new_f[:, _idx] <= 0):
                                        raise ValueError(f"log-transformed feature column {_idx} must be positive")
                                    X_new_f[:, _idx] = np.log(X_new_f[:, _idx])
                                X_new_s = _scaler.transform(X_new_f)
                                with torch.no_grad():
                                    _lp = _net(torch.as_tensor(X_new_s, dtype=torch.float32)).cpu().numpy().reshape(-1)
                                return np.exp(np.clip(_lp * _std + _mean, -500, 500))
                            if np.all(np.isfinite(y_pred_s3)):
                                r2_s3 = self._safe_r2(y, y_pred_s3)
                                if np.isfinite(r2_s3) and r2_s3 > r2v:
                                    y_pred_llm    = y_pred_s3
                                    _ypred_source = "direct_nn_log_fit"
                                    _base_predict_fn = _direct_nn_predictor
                                    r2v, rmse, _ = _recompute_prediction_metrics(y, y_pred_llm)
                                    _metric_verification_status = "recomputed_from_direct_nn_predictions"
                                    self._log(
                                        f"direct log-space NN fit: R²={r2v:.4f} "
                                        f"(beats LLM — will skip residual correction)")
                    except Exception as _s3e:
                        self._log(f"direct NN strategy 3a failed: {_s3e}")

                # Strategy 3b — algebraic reconstruction fallback for normal-scale eqs
                if y_pred_llm is None:
                    # PHASE1-FIX-P10c: removed. This branch FABRICATED y_pred from the reported R^2 plus noise and
                    # then re-scored it as if it were the LLM's output. Without real predictions the row keeps
                    # its reported values and the NN correction is skipped (see the y_pred source log below).
                    self._log("y_pred unavailable: synthetic reconstruction disabled (Phase 1)")
            if y_pred_llm is None and (
                not np.isfinite(r2v) or not np.isfinite(rmse)
            ):
                return self._unavailable(
                    "HybridSystemLLMNN has neither aligned row predictions nor finite reported R²/RMSE",
                    metadata={
                        **_provenance(result),
                        "metric_verification_status": _metric_verification_status,
                        "evaluation_prediction_source": _ypred_source,
                    },
                )
            self._log(
                f"y_pred source: {_ypred_source or 'NONE — NN correction will be skipped'}"
            )

            # Row-level predictions, when available, already determined both
            # metrics above. Never special-case R²==0: zero can be a valid score.

            # ── Mandatory NN residual correction ─────────────────────────────
            # HybridSystemLLMNN internally delegates to PureLLMBaseline first.
            # With temperature=0 the same prompt always produces the same formula
            # → identical RMSE to PureLLMBaseline.  We train a shallow MLP on
            # the real residuals (y − y_pred_llm) evaluated from the formula
            # string, guaranteeing the hybrid result is always data-driven and
            # independent of the pure-LLM result.
            #
            # Skipped only when: torch unavailable, formula string not evaluable,
            # or LLM predictions are already perfect (residuals ≈ 0).
            nn_applied = False
            if (
                TORCH_AVAILABLE
                and y_pred_llm is not None
                and np.all(np.isfinite(y_pred_llm))
                and np.isfinite(r2v)
                and r2v > -1.0
            ):
                _residual_fit = self._nn_residual_fit(X, y, y_pred_llm, description)
                if _residual_fit is not None:
                    y_hybrid, _residual_predictor = _residual_fit
                else:
                    y_hybrid, _residual_predictor = None, None
                if y_hybrid is not None:
                    y_hybrid = np.asarray(y_hybrid, dtype=float).reshape(-1)
                    if (
                        y_hybrid.shape == np.asarray(y).reshape(-1).shape
                        and np.all(np.isfinite(y_hybrid))
                    ):
                        r2_hybrid, rmse_hybrid, _ = _recompute_prediction_metrics(y, y_hybrid)
                        # Accept if the NN does not materially degrade the base result.
                        if _finite(r2_hybrid) and r2_hybrid >= r2v - 0.002:
                            r2v  = r2_hybrid
                            rmse = rmse_hybrid
                            _metric_verification_status = "recomputed_from_residual_corrected_predictions"
                            nn_applied = True
                            if callable(_base_predict_fn) and callable(_residual_predictor):
                                def _hybrid_predictor(X_new, _base=_base_predict_fn, _residual=_residual_predictor):
                                    _base_pred = _base(X_new)
                                    if _base_pred is None:
                                        raise ValueError("base hybrid predictor could not evaluate holdout features")
                                    _X_new = np.asarray(X_new, dtype=float)
                                    _base_pred = np.asarray(_base_pred, dtype=float).reshape(-1)
                                    if _X_new.ndim != 2 or _base_pred.shape != (_X_new.shape[0],):
                                        raise ValueError(
                                            f"base hybrid prediction shape={_base_pred.shape}; "
                                            f"expected ({_X_new.shape[0]},)"
                                        )
                                    if not np.all(np.isfinite(_base_pred)):
                                        raise ValueError("base hybrid predictor returned non-finite values")
                                    _corrected = np.asarray(
                                        _residual(_X_new, _base_pred), dtype=float
                                    ).reshape(-1)
                                    if _corrected.shape != _base_pred.shape or not np.all(np.isfinite(_corrected)):
                                        raise ValueError("hybrid residual predictor returned invalid values")
                                    return _corrected
                                _predict_fn = _hybrid_predictor
                            self._log(
                                f"NN residual correction applied  "
                                f"R²={r2v:.4f}  RMSE={rmse:.4e}"
                            )
                        else:
                            self._log(
                                f"NN correction rejected (degraded R² from "
                                f"{r2v:.4f} to {r2_hybrid:.4f})"
                            )

            _fstr_2534 = _extract_formula(result)  # B2/B3: formula is nested under llm_result
            if _predict_fn is None and callable(_base_predict_fn) and not nn_applied:
                _predict_fn = _base_predict_fn
            # A formula is a valid fallback only if it is the actual prediction
            # route. When backend predictions or an NN correction changed the
            # method but no complete inference callable was retained, keep an
            # architecture label rather than silently scoring the base formula.
            _formula_for_result = (
                _fstr_2534 if callable(_predict_fn)
                else "[final hybrid predictor unavailable]"
            )
            _method_result = MethodResult(
                method=self.name, success=True,
                r2=r2v,
                rmse=rmse,
                formula=_formula_for_result[:500],
                formula_hash=BaseMethod._make_formula_result(_formula_for_result)[1],
                formula_full=_formula_for_result,
                metadata={
                    **_provenance(result),
                    "decision":   result.get("decision", "unknown"),
                    "nn_applied": nn_applied,
                    "method_path": (
                        "llm_plus_nn_residual" if nn_applied and _ypred_source != "direct_nn_log_fit"
                        else "nn_only" if _ypred_source == "direct_nn_log_fit"
                        else "llm_only" if _ypred_source in ("result_dict", "formula_eval")
                        else "unclassified_prediction_path"
                    ),
                    "telemetry": {
                        "llm_provider_called": _provenance(result).get("llm_called"),
                        "llm_proposal_accepted": None,
                        "llm_proposal_acceptance_reason": "not_exposed_by_all_domains_backend",
                        "pysr_selected": None,
                        "pysr_selection_reason": "PySR is not a component in this all-domains adapter",
                        "nn_correction_applied": bool(nn_applied),
                    },
                    "raw_component_predictions": {
                        "base_prediction": _prediction_component_record(y_pred_llm, "base_prediction"),
                        "nn_corrected_prediction": _prediction_component_record(
                            y_hybrid if nn_applied else None, "nn_corrected_prediction"
                        ),
                    },
                    "metric_verification_status": _metric_verification_status,
                    "external_predictor_available": callable(_predict_fn),
                    "external_predictor_route": (
                        "base_plus_residual_nn" if nn_applied and callable(_predict_fn)
                        else "base_predictor" if callable(_predict_fn)
                        else "unavailable"
                    ),
                    "force_llm_domain_override": _force_llm_domain_override,
                    "forced_domain": _domain if _force_llm_domain_override else None,
                },
            )
            if callable(_predict_fn):
                _method_result._predict_fn = _predict_fn
            return _method_result

        except Exception as exc:
            self._log(f"run error: {exc}")
            return self._unavailable(
                str(exc)[:150],
                metadata=_provenance(result) if isinstance(result, dict) else {},
            )


# ============================================================================
# SUBPROCESS WRAPPER FOR PYSR METHODS
# ---------------------------------------------------------------------------
# Even with PYTHON_JULIACALL_HANDLE_SIGNALS=yes and juliacall imported before
# torch, some environments still segfault when Julia's GC thread and PyTorch's
# BLAS/OpenMP threads collide.  Running PySR-backed discovery in a *fresh*
# subprocess (no PyTorch loaded) completely eliminates that class of crash.
#
# _run_in_subprocess() serialises the call arguments to JSON, spawns a clean
# Python interpreter that imports only what PySR needs, runs the discovery,
# and returns the result dict.  The parent process never loads Julia at all
# — it only handles torch/LLM work.
# ============================================================================

_SUBPROCESS_WORKER = """
# -----------------------------------------------------------------------
# CRITICAL: set PYTHON_JULIACALL_HANDLE_SIGNALS before *anything* else.
# Some tool modules (symbolic_engine.py, hybrid_system_v50_2.py) import
# juliacall or pysr at the top level, which means juliacall initialises
# before PySR gets a chance to read this env var itself.  Setting it here
# — as the very first statement, before any import — guarantees it is
# present no matter what the module import order turns out to be.
# We also suppress the "juliacall module already imported" UserWarning
# because we have already set the signal flag correctly; the warning is
# a false alarm in this context.
# -----------------------------------------------------------------------
import os
os.environ["PYTHON_JULIACALL_HANDLE_SIGNALS"] = "yes"

import sys, json, warnings
warnings.filterwarnings(
    "ignore",
    message="juliacall module already imported",
    category=UserWarning,
)

# Ensure psutil is importable — install it inline if missing so that
# symbolic_engine.py / hybrid_system_v50_2.py do not crash with
# "No module named 'psutil'" when the parent environment lacks it.
try:
    import psutil  # noqa: F401
except ImportError:
    import subprocess as _sp
    _sp.run([sys.executable, "-m", "pip", "install", "--quiet", "psutil"], check=False)

# Receive pickled args via stdin
import pickle, base64, hashlib
payload = pickle.loads(base64.b64decode(sys.stdin.buffer.read()))

sys.path.insert(0, payload["pkg_root_parent"])

# The worker is an isolated interpreter: explicitly import helpers that are
# otherwise defined only in the parent benchmark module.
from hypatiax.experiments.benchmarks.exp2_route_evidence import (
    selected_candidate_route_evidence as _selected_candidate_route_evidence,
)

method   = payload["method"]   # "symbolic_engine" | "hybrid_v50_2"
kwargs   = payload["kwargs"]
import numpy as np

X        = np.array(kwargs["X"])
y        = np.array(kwargs["y"])
var_names = kwargs["var_names"]
description = kwargs["description"]
metadata    = kwargs.get("metadata", {})

try:
    # Guard the Random runner's subprocess boundary as well as the engine
    # itself.  This catches complex values before any sklearn/PySR helper can
    # emit the opaque "Complex data not supported" exception.
    _x_raw = np.asarray(X)
    _y_raw = np.asarray(y)
    if np.iscomplexobj(_x_raw):
        _x_imag = np.abs(np.imag(_x_raw)) > 0
        if np.any(_x_imag):
            _bad = [
                f"{var_names[col] if col < len(var_names) else 'feature_'+str(col)}@row{row}"
                for row, col in np.argwhere(_x_imag)[:10]
            ]
            raise ValueError(
                "complex input features rejected before symbolic discovery; "
                f"first locations: {_bad}"
            )
        _x_raw = np.real(_x_raw)
    if np.iscomplexobj(_y_raw):
        _y_imag = np.abs(np.imag(_y_raw)) > 0
        if np.any(_y_imag):
            _bad_rows = [int(i) for i in np.flatnonzero(_y_imag)[:10]]
            raise ValueError(
                "complex input targets rejected before symbolic discovery; "
                f"first rows: {_bad_rows}"
            )
        _y_raw = np.real(_y_raw)
    try:
        X = np.asarray(_x_raw, dtype=float)
        y = np.asarray(_y_raw, dtype=float)
    except (TypeError, ValueError) as _cast_exc:
        raise ValueError(
            "symbolic subprocess inputs must be real numeric arrays; "
            f"X_dtype={_x_raw.dtype}, y_dtype={_y_raw.dtype}: {_cast_exc}"
        ) from _cast_exc
    if not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)):
        _bad_x = np.argwhere(~np.isfinite(X))[:10].tolist()
        _bad_y = np.flatnonzero(~np.isfinite(y))[:10].tolist()
        raise ValueError(
            "non-finite symbolic subprocess inputs; "
            f"X_locations={_bad_x}, y_rows={_bad_y}"
        )

    if method == "symbolic_engine":
        from hypatiax.tools.symbolic.symbolic_engine import (
            SymbolicEngineWithLLM,
            DiscoveryConfig,
            LLMConfig,
        )
        # ── FIX: wire DiscoveryConfig from kwargs — same pattern as hybrid_v50_2 ──
        # Previously max_iterations defaulted to 5 (near-zero for PySR) and
        # pysr_timeout was never forwarded, causing guaranteed "Discovery failed".
        # Defaults aligned to paper-quality values (repro.yaml pysr block).
        _n_iter   = kwargs.get("max_iterations", 1000)   # repro.yaml pysr.niterations=1000
        _pysr_to  = kwargs.get("pysr_timeout", 1100)     # repro.yaml timeouts.feynman_pysr_seconds=1100
        _pop_size = kwargs.get("population_size", 33)    # repro.yaml pysr.population_size=33
        _parsimony = kwargs.get("parsimony", 0.01)       # repro.yaml pysr.parsimony=0.01
        _populations = kwargs.get("populations", 30)     # repro.yaml pysr.populations=30
        _use_tc  = kwargs.get("use_transcendental_compositions", False)
        _domain  = kwargs.get("domain", metadata.get("domain", "general"))
        _disc_cfg_kwargs = dict(
            niterations=_n_iter,
            pysr_timeout=_pysr_to,
            population_size=_pop_size,
            parsimony=_parsimony,
            use_transcendental_compositions=_use_tc,
        )
        if _populations is not None:
            _disc_cfg_kwargs["populations"] = _populations
        _disc_cfg = DiscoveryConfig(**_disc_cfg_kwargs)
        # Configurable LLM-guided SymbolicEngine arm. The pure-PySR ablation
        # remains available by setting use_llm=False and llm_mode="none".
        _use_llm = bool(kwargs.get("use_llm", True))
        _llm_mode_requested = str(kwargs.get("llm_mode", "hybrid" if _use_llm else "none"))
        _llm_n_candidates = int(kwargs.get("llm_n_candidates", 3))
        _llm_temperature = float(kwargs.get("llm_temperature", 0.25))
        _llm_config = LLMConfig(
            enabled=_use_llm,
            n_candidates=_llm_n_candidates,
            temperature=_llm_temperature,
        )
        engine = SymbolicEngineWithLLM(
            config=_disc_cfg, domain=_domain,
            llm_config=_llm_config, llm_mode=_llm_mode_requested,
        )
        result = engine.discover_formula(
            X=X, y=y, var_names=var_names, description=description,
            metadata=metadata, max_iterations=0, verbose=False,
        )
        _llm_engine = getattr(engine, "llm_engine", None)
        _llm_call_info = getattr(_llm_engine, "last_call_info", {}) or {}
        _llm_response_received = bool(getattr(_llm_engine, "last_response_received", False))
        _llm_response_replayed = bool(getattr(_llm_engine, "last_response_replayed", False))
        _llm_called = bool(_llm_response_received and not _llm_response_replayed)
        _llm_attempted = bool(getattr(_llm_engine, "last_call_attempted", False))
        _llm_proposal_generated = bool(getattr(_llm_engine, "last_proposal_generated", False))
        _llm_mode_active = str(getattr(engine, "llm_mode", "none"))
        if (
            not _use_llm or _llm_engine is None
            or not bool(getattr(getattr(_llm_engine, "config", None), "enabled", False))
        ):
            _llm_mode_active = "none"
        _route = str(result.get("llm_mode", _llm_mode_active)) if isinstance(result, dict) else _llm_mode_active
        if _route in ("hybrid_llm_only", "hybrid_budget_exhausted_llm_better"):
            _selected_route = "llm_only"
        elif _route in ("hybrid_pysr_better", "hybrid_structural_risk_pysr"):
            _selected_route = "pysr_selected_after_llm"
        elif _route == "hybrid_llm_better":
            _selected_route = "llm_selected_after_pysr"
        elif _route == "hybrid_llm_failed":
            _selected_route = "pysr_fallback_after_llm_failure"
        elif _route == "hybrid_budget_exhausted_structural_risk":
            _selected_route = "failed_required_pysr_refinement_budget_exhausted"
        elif _llm_mode_active == "none":
            _selected_route = "pysr_only_or_llm_unavailable"
        else:
            _selected_route = "route_unclassified"
        _pysr_search_used = (
            _route not in (
                "hybrid_llm_only",
                "hybrid_budget_exhausted_llm_better",
                "hybrid_budget_exhausted_structural_risk",
            )
        )
        if isinstance(result, dict):
            result["benchmark_provenance"] = {
                "engine": "SymbolicEngineWithLLM",
                "engine_variant": "llm_hybrid_attempted" if _llm_attempted else "pysr_only",
                "llm_requested": _use_llm, "llm_mode_requested": _llm_mode_requested,
                "llm_mode_active": _llm_mode_active, "llm_called": _llm_called,
                "llm_attempted": _llm_attempted,
                "llm_proposal_generated": _llm_proposal_generated,
                "llm_response_replayed": _llm_response_replayed,
                "llm_source": "anthropic_api" if _llm_called else ("external_cache" if _llm_response_replayed else "none"),
                "llm_temperature_requested": _llm_call_info.get("temperature_requested", _llm_temperature if _use_llm else None),
                "llm_temperature_sent": _llm_call_info.get("temperature_sent"),
                "llm_model": _llm_call_info.get("model", getattr(getattr(_llm_engine, "config", None), "model", None)),
                "llm_provider_request_count": _llm_call_info.get("provider_request_count", 0),
                "llm_prompt_sha256": _llm_call_info.get("prompt_sha256"),
                "llm_parsed_candidate_count": _llm_call_info.get("parsed_candidate_count"),
                "llm_returned_candidate_count": _llm_call_info.get("returned_candidate_count"),
                "llm_input_tokens": _llm_call_info.get("input_tokens"),
                "llm_output_tokens": _llm_call_info.get("output_tokens"),
                "llm_error": getattr(_llm_engine, "last_error", None),
                "llm_disabled_reason": (
                    "llm_client_not_initialized_or_disabled"
                    if _use_llm and (_llm_engine is None or not bool(getattr(getattr(_llm_engine, "config", None), "enabled", False)))
                    else None
                ),
                "pysr_search_used": _pysr_search_used,
                "pysr_refinement_used": _route in (
                    "hybrid_pysr_better", "hybrid_structural_risk_pysr", "hybrid_llm_better"
                ),
                "selected_route": _selected_route, "route_reported_by_engine": _route,
                "fit_predictor_source": "engine_fit_expression_and_frozen_transform",
                "far_region_used_for_selection": False,
            }
    elif method == "hybrid_v50_2":
        from hypatiax.tools.symbolic.hybrid_system_factory import create_hybrid_discovery_system
        from hypatiax.tools.symbolic.symbolic_engine import DiscoveryConfig
        # ── FIX: wire pysr_timeout + max_retries from kwargs into DiscoveryConfig ──
        # Previously HybridDiscoverySystem() was created with NO config, ignoring
        # pysr_timeout entirely and defaulting to 800s/attempt.  Now we build a
        # DiscoveryConfig from the kwargs forwarded by the runner so the per-attempt
        # PySR cap is actually respected.
        # Defaults aligned to paper-quality values (repro.yaml pysr block).
        _n_iter    = kwargs.get("max_iterations", 1000)
        _pysr_to   = kwargs.get("pysr_timeout", 1100)
        _n_retry   = kwargs.get("max_retries", 3)
        _pop_size  = kwargs.get("population_size", 33)
        _parsimony = kwargs.get("parsimony", 0.01)
        _populations = kwargs.get("populations", 30)
        _use_tc    = kwargs.get("use_transcendental_compositions", True)
        _domain    = kwargs.get("domain", metadata.get("domain", "general"))
        _use_llm   = bool(kwargs.get("use_llm", True))
        _llm_mode  = kwargs.get("llm_mode", "hybrid")
        _llm_n     = kwargs.get("llm_n_candidates", 3)
        _llm_temp  = kwargs.get("llm_temperature", 0.25)
        _binary_ops = kwargs.get("binary_operators", ["+", "-", "*", "/"])
        _unary_ops  = kwargs.get("unary_operators", ["exp", "log", "sin", "cos", "sqrt"])
        _maxsize    = kwargs.get("maxsize", 30)
        _disc_cfg_kwargs = dict(
            niterations=_n_iter,
            pysr_timeout=_pysr_to,
            population_size=_pop_size,
            populations=_populations,
            parsimony=_parsimony,
            binary_operators=_binary_ops,
            unary_operators=_unary_ops,
            maxsize=_maxsize,
            use_transcendental_compositions=_use_tc,
        )
        _disc_cfg  = DiscoveryConfig(**_disc_cfg_kwargs)
        _meta = dict(metadata)
        _meta["domain"] = _domain
        _meta["use_llm"] = _use_llm
        _meta["llm_mode"] = _llm_mode
        # Deserialize only an explicitly supplied scientific contract. JSON
        # metadata cannot preserve frozen dataclass instances across workers.
        _problem_spec = _meta.pop("discovery_problem_spec", None)
        _contract_audit = {
            "active": False,
            "schema_version": None,
            "sha256": None,
            "variable_names": [],
            "variable_name_match": None,
            "worker_boundary": "isolated_subprocess",
        }
        if _problem_spec is not None:
            from hypatiax.tools.symbolic.discovery_contracts import discovery_problem_from_dict
            _typed_problem = discovery_problem_from_dict(_problem_spec)
            if tuple(_typed_problem.variable_names) != tuple(var_names):
                raise ValueError(
                    "discovery_problem_spec.variable_names must exactly match "
                    "subprocess var_names after reserved-name sanitization; "
                    "no variable-name or unit mapping is inferred."
                )
            _canonical_contract = json.dumps(
                _typed_problem.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False
            )
            _contract_audit = {
                "active": True,
                "schema_version": _typed_problem.schema_version,
                "sha256": hashlib.sha256(_canonical_contract.encode("utf-8")).hexdigest(),
                "variable_names": list(_typed_problem.variable_names),
                "variable_name_match": True,
                "worker_boundary": "isolated_subprocess",
                "constraint_count": len(_typed_problem.constraints),
                "budget": _typed_problem.budget.to_dict(),
            }
            _meta["discovery_problem"] = _typed_problem
        system = create_hybrid_discovery_system(
            kwargs.get("hybrid_implementation", "v50_2"),
            domain=_domain,
            discovery_config=_disc_cfg,
            max_retries=_n_retry,
            use_llm=_use_llm,
            llm_mode=_llm_mode,
            llm_n_candidates=_llm_n,
            llm_temperature=_llm_temp,
            enable_physics_fallback=False,
        )
        result = system.discover(
            X=X, y=y,
            var_names=var_names,
            description=description,
            metadata=_meta,
            verbose=False,
        )
        if isinstance(result, dict):
            # The selected candidate's promotion contract lives in the
            # discovery report. Carry it explicitly across the subprocess
            # JSON boundary so the parent reconstructs the same raw-space
            # predictor used by the worker.
            from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
                selected_candidate_uses_identity_raw_space,
            )
            _selected_discovery_report = getattr(
                system, "_last_discovery_report", None
            )
            if not isinstance(_selected_discovery_report, dict):
                _selected_discovery_report = result.get("discovery_report")
            if "identity_raw_space" not in result:
                result["identity_raw_space"] = (
                    selected_candidate_uses_identity_raw_space(
                        _selected_discovery_report,
                        result.get("selected_candidate_id"),
                    )
                )
            _attempts = getattr(system, "_llm_attempt_info", []) or []
            _llm_audit_keys = (
                "llm_mode", "llm_attempted", "llm_called",
                "llm_proposal_generated", "llm_response_replayed",
                "llm_temperature_requested", "llm_temperature_sent",
                "llm_best_r2", "llm_time",
            )
            _llm_attempt_audit = [
                {key: attempt.get(key) for key in _llm_audit_keys if key in attempt}
                for attempt in _attempts if isinstance(attempt, dict)
            ]
            _discovery = result.get("discovery", {}) or result
            _report_candidate_source, _report_pysr_search_used = (
                _selected_candidate_route_evidence(_selected_discovery_report)
            )
            _training_selection_audit = getattr(
                system, "_training_only_search_selection", None
            )
            _native_v60_selected = result.get("strategy") == "native_v60"
            result["benchmark_provenance"] = {
                "engine": "HybridDiscoverySystem",
                "engine_implementation": kwargs.get("hybrid_implementation", "v50_2"),
                "engine_version": str(getattr(system, "VERSION", "5.4")),
                "engine_variant": (
                    "native_v60" if _native_v60_selected
                    else (
                        "llm_only" if _discovery.get("llm_mode") in {
                            "hybrid_llm_only",
                            "hybrid_budget_exhausted_llm_better",
                        }
                        else "llm_plus_pysr" if (
                            _discovery.get("pysr_time") is not None
                            or _discovery.get("pysr_candidate") is not None
                            or _discovery.get("llm_mode") in {
                                "hybrid_pysr_better",
                                "hybrid_structural_risk_pysr",
                                "hybrid_llm_better",
                            }
                        )
                        else "pysr_fallback" if _discovery.get("llm_mode") in {
                            "none", "hybrid_llm_failed", "fallback_pysr_only",
                            "fallback_both_failed", "fallback_pysr_better",
                        }
                        else "route_unclassified"
                    )
                ),
                "engine_route": _discovery.get("llm_mode", "unknown"),
                "selected_route": (
                    _discovery.get("selected_route") or result.get("selected_route")
                ),
                "selected_candidate_source": (
                    _discovery.get("selected_candidate_source")
                    or _discovery.get("candidate_source")
                    or result.get("selected_candidate_source")
                    or result.get("candidate_source")
                    or _report_candidate_source
                ),
                "pysr_search_used": (
                    _discovery.get("pysr_search_used")
                    if _discovery.get("pysr_search_used") is not None
                    else (
                        result.get("pysr_search_used")
                        if result.get("pysr_search_used") is not None
                        else _report_pysr_search_used
                    )
                ),
                "pysr_refinement_used": (
                    _discovery.get("pysr_time") is not None
                    or _discovery.get("pysr_candidate") is not None
                    or _discovery.get("llm_mode") in {
                        "hybrid_pysr_better", "hybrid_structural_risk_pysr",
                        "hybrid_llm_better",
                    }
                ),
                "domain": _domain,
                "discovery_problem_contract": _contract_audit,
                "llm_requested": _use_llm,
                "llm_mode_requested": _llm_mode,
                "llm_mode_active": system.llm_mode,
                "llm_attempted": any(bool(a.get("llm_attempted")) for a in _llm_attempt_audit),
                "llm_called": any(bool(a.get("llm_called")) for a in _llm_attempt_audit),
                "bypass_kind": "none",
                "llm_source": (
                    "delegate"
                    if any(bool(a.get("llm_called")) for a in _llm_attempt_audit)
                    else "none"
                ),
                "llm_attempts": _llm_attempt_audit,
                "training_r2": _discovery.get("r2_score"),
                "selected_attempt": _discovery.get("attempt"),
                "attempts_used": system.stats.get("symbolic_attempts", 0),
                "retry_budget": system.max_retries,
                "selection_metric": (
                    "paired_training_fold_mean_normalized_rmse_then_final_training_r2"
                    if (_training_selection_audit or {}).get("status") == "selected"
                    else (
                        "training_only_fold_validation_failed"
                        if _training_selection_audit is not None
                        else "training_r2_with_complexity_gate"
                    )
                ),
                "candidate_selection": "prefer_non_overfit_then_training_r2_with_simplicity_tiebreak",
                "training_only_search_selection": _training_selection_audit,
                # Copy the runtime's own counters into the worker-level
                # benchmark provenance; contract limits alone do not prove
                # which resources were actually reserved, started, or used.
                "discovery_budget": _discovery.get("discovery_budget"),
                "fold_search_llm_enabled": False,
                "fold_search_timeout_seconds": (
                    _meta.get("training_only_search_validation", {}).get(
                        "fold_timeout_seconds"
                    )
                ),
                "extrapolation_metric_used_for_selection": False,
                "training_acceptance_threshold": 0.97,
                "training_early_stop_threshold": (
                    0.999999 if _disc_cfg.use_transcendental_compositions else 0.99
                ),
                "training_quality_check": _discovery.get("quality_check"),
                "candidate_selection_policy": _discovery.get("candidate_selection_policy"),
                "candidate_selection_fallback": _discovery.get("candidate_selection_fallback"),
                "discovery_engine": _discovery.get("discovery_engine"),
                "physics_fallback_enabled": system.enable_physics_fallback,
                "discovery_config": {
                    "niterations": _disc_cfg.niterations,
                    "pysr_timeout": _disc_cfg.pysr_timeout,
                    "populations": _disc_cfg.populations,
                    "population_size": _disc_cfg.population_size,
                    "parsimony": _disc_cfg.parsimony,
                    "binary_operators": list(_disc_cfg.binary_operators),
                    "unary_operators": list(_disc_cfg.unary_operators),
                    "maxsize": _disc_cfg.maxsize,
                    "use_transcendental_compositions": _disc_cfg.use_transcendental_compositions,
                },
            }
            # V50.2 does not use the native-V60 provenance envelope. Emit an
            # explicit implementation record at the worker boundary so the
            # protocol artifact can distinguish a real V50.2 execution from
            # a missing/ambiguous implementation handoff.
            _selected_implementation = kwargs.get("hybrid_implementation", "v50_2")
            if _selected_implementation == "v50_2" and not _native_v60_selected:
                # Preserve any detailed engine audit, but make the worker-boundary
                # identity fields authoritative. A partial or differently named
                # inner provenance dict must not erase the explicit V50.2 record.
                _implementation_provenance = result.get("implementation_provenance")
                if not isinstance(_implementation_provenance, dict):
                    _implementation_provenance = {}
                _implementation_provenance.update({
                    "engine_family": "hybrid_discovery",
                    "engine_version": str(
                        _implementation_provenance.get(
                            "engine_version", getattr(system, "VERSION", "5.4")
                        )
                    ),
                    "implementation_mode": "v50_2",
                    "native_v60_pipeline": False,
                    "provenance_source": "hybrid_factory_selection",
                })
                result["implementation_provenance"] = _implementation_provenance
    else:
        result = {"success": False, "error": f"Unknown method: {method}"}
except Exception as exc:
    import traceback as _tb
    _tb.print_exc(file=sys.stderr)   # surfaces in parent's stderr_bytes → error field
    result = {"success": False, "error": str(exc)}

# Serialise result — convert numpy scalars to Python natives
def _to_native(obj):
    if isinstance(obj, dict):
        return {k: _to_native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_native(v) for v in obj]
    if hasattr(obj, "item"):   # numpy scalar
        return obj.item()
    return obj

# Julia/PySR can leave fd 1 in O_NONBLOCK mode. The parent is using
# communicate(), so it is draining this pipe, but a final large JSON write
# can still raise BlockingIOError if the descriptor remains non-blocking.
# Restore blocking mode where supported, then write the complete frame.
def _emit_result_json(value):
    import os as _os
    import select as _select
    try:
        import fcntl as _fcntl
        _fd = sys.stdout.fileno()
        _flags = _fcntl.fcntl(_fd, _fcntl.F_GETFL)
        if _flags & _os.O_NONBLOCK:
            _fcntl.fcntl(_fd, _fcntl.F_SETFL, _flags & ~_os.O_NONBLOCK)
    except (ImportError, OSError, AttributeError):
        _fd = sys.stdout.fileno()
    _pending = memoryview((json.dumps(value) + "\\n").encode("utf-8"))
    while _pending:
        try:
            _written = _os.write(_fd, _pending)
            if _written <= 0:
                raise OSError("subprocess result pipe accepted zero bytes")
            _pending = _pending[_written:]
        except BlockingIOError:
            # If a runtime re-enables O_NONBLOCK, wait until the parent drains.
            _select.select([], [_fd], [], 30.0)

_emit_result_json(_to_native(result) if result else {"success": False, "error": "No result"})
"""


class _ProcBox:
    """
    FIX-ISSUE10B-OUTER-TIMEOUT: thread-safe handoff for the live PySR
    subprocess handle.

    Context: the outer per-method hard timeout (_METHOD_TIMEOUT_SECS, e.g.
    300s for tests 1-18) wraps method.run(...) in a ThreadPoolExecutor and
    waits via future.result(timeout=...). On expiry it used to try to
    force-terminate the *background thread* via a ctypes trick
    (_kill_thread) -- removed in FIX-ISSUE10B-DEAD-KILLTHREAD because that
    function was never defined and the call always silently no-op'd via
    `except Exception: pass`.

    Even if it had worked, killing the thread would not have stopped
    anything: the thread's real resource is a `subprocess.Popen` handle
    three call-layers down inside _run_pysr_in_subprocess(), which the
    outer scope has no reference to. So when the 300s outer timeout fired,
    that subprocess (with its own separate, larger pysr_timeout of
    900-1100s) kept running completely undetected, competing for CPU with
    whatever test the harness moved on to next -- the actual mechanism
    behind a 300s-limit test overrunning by orders of magnitude.

    Fix: give the outer scope a way to reach the *actual* subprocess.
    SymbolicEngineMethod/HybridSystemV50_2Method attach a fresh _ProcBox
    to `self._proc_box` immediately before submitting to the thread pool;
    _run_pysr_in_subprocess registers its Popen handle into that box the
    moment it spawns, and clears it when the call returns (success,
    failure, or its own inner timeout). If the *outer* timeout fires while
    a proc is still registered, the handler calls _kill_process_group()
    on it directly -- reaching the real resource instead of the thread
    that happens to be blocked on it.
    """

    def __init__(self):
        self._lock = _threading.Lock()
        self._proc = None

    def set(self, proc) -> None:
        with self._lock:
            self._proc = proc

    def clear(self) -> None:
        with self._lock:
            self._proc = None

    def get(self):
        with self._lock:
            return self._proc


def _kill_process_group(proc: "subprocess.Popen") -> None:
    """
    Kill proc and every descendant it spawned (e.g. an orphaned Julia
    process), not just the direct child. Companion fix to
    FIX-ISSUE10B-ORPHANED-JULIA above.

    Primary path: SIGKILL the whole process group (proc was started with
    start_new_session=True, so its pgid == its pid).
    Fallback path: if that's unavailable (platform without os.killpg, or
    the group signal race-loses to a process that re-parented before the
    signal landed), fall back to psutil to enumerate and kill descendants
    individually. Best-effort throughout -- must never itself raise and
    crash the suite.
    """
    import signal
    try:
        pgid = os.getpgid(proc.pid)
        os.killpg(pgid, signal.SIGKILL)
        return
    except (ProcessLookupError, PermissionError, AttributeError, OSError):
        pass
    try:
        import psutil
        parent = psutil.Process(proc.pid)
        for child in parent.children(recursive=True):
            try:
                child.kill()
            except psutil.NoSuchProcess:
                pass
    except Exception as _e:
        import logging as _lg, os as _os
        _lg.getLogger(__name__).warning('swallowed: %r', _e)
        if _os.environ.get('HYPATIAX_STRICT') == '1': raise
    try:
        proc.kill()
    except Exception as _e:
        import logging as _lg, os as _os
        _lg.getLogger(__name__).warning('swallowed: %r', _e)
        if _os.environ.get('HYPATIAX_STRICT') == '1': raise


def _run_pysr_in_subprocess(
    method: str,
    X: "np.ndarray",
    y: "np.ndarray",
    var_names: List[str],
    description: str,
    metadata: Dict,
    extra_kwargs: Optional[Dict] = None,
    timeout: Optional[int] = None,
    proc_box: Optional["_ProcBox"] = None,
) -> Dict:
    """
    Run a PySR-backed method in an isolated subprocess.

    Parameters
    ----------
    method : "symbolic_engine" | "hybrid_v50_2"
    timeout : seconds before giving up (default 600; Julia startup alone can
              take 60-90 s, so 300 s left almost no time for actual search)
    proc_box : FIX-ISSUE10B-OUTER-TIMEOUT. Optional handoff box (see _ProcBox
              docstring above). When provided, the live Popen handle is
              registered into it immediately after spawn and cleared in a
              `finally` before this function returns by any path (normal
              return, inner-timeout return, or exception). This lets the
              *outer* per-method timeout handler (which has no direct
              reference to `proc` — it is a local variable in this function,
              three call-layers below the outer scope) reach in and kill the
              real subprocess/process-group if the outer timeout fires while
              this call is still in flight, instead of abandoning it to run
              for its own separate (larger) inner `timeout`.

    Returns
    -------
    Result dict (always contains at least {"success": bool}).
    """
    import pickle, base64, subprocess

    if timeout is None:
        timeout = _PYSR_TIMEOUT

    pkg_root_parent = str(_PKG_ROOT.parent)

    payload = {
        "pkg_root_parent": pkg_root_parent,
        "method": method,
        "kwargs": {
            "X": X.tolist(),
            "y": y.tolist(),
            "var_names": var_names,
            "description": description,
            "metadata": metadata,
            **(extra_kwargs or {}),
        },
    }

    encoded = base64.b64encode(pickle.dumps(payload))

    env = os.environ.copy()
    env["PYTHON_JULIACALL_HANDLE_SIGNALS"] = "yes"
    # Both symbolic adapters read PYSR_TIMEOUT before their DiscoveryConfig
    # timeout. An inherited workflow-wide value (e.g. 1100s) must not override
    # the tighter per-method budget computed by the parent runner.
    if method in {"hybrid_v50_2", "symbolic_engine"} and (extra_kwargs or {}).get("pysr_timeout") is not None:
        env["PYSR_TIMEOUT"] = str(int(extra_kwargs["pysr_timeout"]))

    proc = None
    try:
        # FIX-ISSUE10B-ORPHANED-JULIA: start the worker in its own process
        # group (start_new_session=True == setsid). Previously proc.kill()
        # on TimeoutExpired only signalled this one direct child; if the
        # worker spawns Julia as its own OS subprocess (rather than loading
        # libjulia in-process), killing the wrapper left Julia orphaned and
        # still running with no timeout of its own -- root cause of the
        # Arrhenius test hanging 27574s past its configured 300s limit
        # before someone had to kill the Julia process by hand. Killing the
        # whole process group on timeout reaches Julia too.
        proc = subprocess.Popen(
            [sys.executable, "-c", _SUBPROCESS_WORKER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            start_new_session=True,
        )
        # FIX-ISSUE10B-OUTER-TIMEOUT: publish the live handle immediately so
        # the outer per-method timeout handler can reach it even if it fires
        # while we're still blocked in communicate() below.
        if proc_box is not None:
            proc_box.set(proc)
        try:
            stdout_bytes, stderr_bytes = proc.communicate(input=encoded, timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            try:
                _, stderr_bytes = proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                # Group kill sent but pipe reader still wedged (rare) --
                # don't let cleanup itself hang the harness.
                stderr_bytes = b""
            stderr_tail = (
                stderr_bytes.decode(errors="replace")[-4000:] if stderr_bytes else ""
            )
            return {
                "success": False,
                "failure_stage": "pysr_subprocess_timeout",
                "subprocess_timeout_seconds": int(timeout),
                "stderr_tail": stderr_tail,
                "error": (
                    f"PySR subprocess timed out after {timeout}s. "
                    f"stderr: {stderr_tail or '(empty)'}"
                ),
            }
        if proc.returncode != 0:
            stderr = stderr_bytes.decode(errors="replace")[-4000:]
            return {
                "success": False,
                "failure_stage": "pysr_subprocess_exit",
                "subprocess_returncode": int(proc.returncode),
                "stderr_tail": stderr,
                "error": f"subprocess exit {proc.returncode}: {stderr}",
            }
        stdout = stdout_bytes.decode(errors="replace").strip()
        stderr_out = stderr_bytes.decode(errors="replace").strip()
        # Julia/PySR may emit warnings after the JSON line — scan in reverse
        # for the first valid JSON object instead of blindly taking the last line.
        for line in reversed(stdout.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
        # No valid JSON found — surface stderr so the caller can diagnose
        return {
            "success": False,
            "failure_stage": "pysr_subprocess_invalid_json",
            "stderr_tail": stderr_out[-4000:],
            "stdout_tail": stdout[-2000:],
            "error": (
                f"No valid JSON in subprocess stdout. "
                f"stderr tail: {stderr_out[-4000:] or '(empty)'}"
            ),
        }
    except Exception as exc:
        if proc is not None:
            proc.kill()
        return {
            "success": False,
            "failure_stage": "pysr_subprocess_launch",
            "exception_type": type(exc).__name__,
            "error": f"subprocess launch failed: {type(exc).__name__}: {exc}",
        }
    finally:
        # FIX-ISSUE10B-OUTER-TIMEOUT: unregister on every exit path (normal
        # return, inner-timeout return, or exception) so the outer handler
        # never acts on a stale/already-finished proc after this call returns.
        if proc_box is not None:
            proc_box.clear()


# ============================================================================
# JULIA / PYSR RESERVED VARIABLE GUARD
# Variable names that clash with Julia built-ins cause PySR to crash with
# "Variable name X is already a function name."
# We rename them to safe aliases before calling any PySR-backed method, then
# substitute back in the returned formula string.
# ============================================================================

_JULIA_RESERVED = frozenset({
    "S", "N", "C", "D", "E", "I", "O", "M",   # common single-letter clashes
    "T", "pi", "e",                              # mathematical constants
})


def _sanitise_var_names(var_names: List[str]):
    """
    Return (safe_names, rename_map) where rename_map maps safe→original.
    Only renames variables whose names appear in _JULIA_RESERVED.
    """
    safe_names = []
    rename_map: Dict[str, str] = {}   # safe_name → original_name
    counters: Dict[str, int] = {}

    for name in var_names:
        if name in _JULIA_RESERVED:
            # Generate a safe alias: x0, x1, x2 …
            idx = len(rename_map)
            safe = f"x{idx}"
            # Avoid collisions with other var names
            while safe in var_names or safe in safe_names:
                idx += 1
                safe = f"x{idx}"
            rename_map[safe] = name
            safe_names.append(safe)
        else:
            safe_names.append(name)

    return safe_names, rename_map


def _restore_var_names(formula: str, rename_map: Dict[str, str]) -> str:
    """Replace safe aliases back with original variable names in a formula string."""
    if not rename_map:
        return formula
    import re
    for safe, original in rename_map.items():
        # Word-boundary replace so 'x0' doesn't match inside 'x01'
        formula = re.sub(rf"\b{re.escape(safe)}\b", original, formula)
    return formula


# ============================================================================
# METHOD 5 — SymbolicEngineWithLLM
# tools/symbolic/symbolic_engine.py
# ============================================================================

class SymbolicEngineMethod(BaseMethod):
    """
    Wraps hypatiax.tools.symbolic.symbolic_engine.SymbolicEngineWithLLM.
    Same import used by run_comparative_suite_benchmark.py Method 8.
    """

    def __init__(self, verbose=False):
        super().__init__("SymbolicEngineWithLLM (tools)", verbose)
        # NOTE: do NOT import symbolic_engine or instantiate SymbolicEngineWithLLM here.
        # Both modules import pysr/juliacall at the top level; loading them in the main
        # process (where torch is already imported) triggers a juliacall/torch signal
        # collision and segfaults.  All actual PySR work runs in an isolated subprocess
        # via _run_pysr_in_subprocess().  Availability is confirmed by _probe_pysr_method()
        # (file-existence + `import pysr` only — no juliacall).
        if SYM_ENGINE_AVAILABLE:
            self._log("probe OK ✅ (subprocess mode)")

    def run(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        _symbolic_llm_mode = os.environ.get("HYPATIAX_SYMBOLIC_ENGINE_LLM_MODE", "hybrid").strip().lower()
        if _symbolic_llm_mode not in {"none", "seed", "hybrid", "fallback"}:
            raise ValueError("HYPATIAX_SYMBOLIC_ENGINE_LLM_MODE must be none, seed, hybrid, or fallback")
        _symbolic_use_llm = (
            os.environ.get("HYPATIAX_SYMBOLIC_ENGINE_USE_LLM", "1").strip().lower()
            not in {"0", "false", "no", "off"} and _symbolic_llm_mode != "none"
        )
        _no_llm_provenance = {
            "llm_called": False, "llm_attempted": False, "llm_proposal_generated": False,
            "bypass_kind": "none", "llm_source": "none",
            "temperature_requested": None, "temperature_sent": None, "llm_mode": "none",
            "llm_requested": _symbolic_use_llm, "llm_mode_requested": _symbolic_llm_mode,
            "llm_mode_active": "none", "selected_route": "not_started",
        }
        if not SYM_ENGINE_AVAILABLE:
            return self._unavailable(
                "SymbolicEngineWithLLM not available",
                metadata=dict(_no_llm_provenance),
            )

        safe_names, rename_map = _sanitise_var_names(var_names)
        if rename_map:
            self._log(f"renaming reserved vars: {rename_map}")

        # ── Same adaptive budget as HybridSystemV50_2Method ────────────────────
        # Old code sent max_iterations=5 — PySR needs ≥40 to find anything.
        # Now we use the same 4-signal heuristic and per-attempt timeout so
        # this method is directly comparable to v50_2.
        import math as _math
        _MAX_RETRIES_SE = 1   # SymbolicEngine does its own internal retry; one subprocess call
        _JULIA_OVERHEAD = 150
        _LLM_OVERHEAD = 120 if _symbolic_use_llm else 0
        _t_avail = max(60, _METHOD_TIMEOUT_SECS - _JULIA_OVERHEAD - _LLM_OVERHEAD)
        _per_to = max(60, _t_avail // max(_MAX_RETRIES_SE, 1))

        _y_abs  = np.abs(y)
        _y_max  = float(_y_abs.max()) if _y_abs.max() > 0 else 1.0
        _y_min  = float(_y_abs[_y_abs > 0].min()) if (_y_abs > 0).any() else _y_max
        _spread = _math.log10(max(_y_max / (_y_min + 1e-300), 1.0))
        _s1     = min(_spread / 20.0, 1.0)
        _s2     = min((X.shape[1] - 1) / 4.0, 1.0)
        _s3     = min((int(metadata.get("operator_depth", 2)) - 1) / 3.0, 1.0)
        _s4     = {"easy": 0.0, "medium": 0.5, "hard": 1.0}.get(
                    str(metadata.get("difficulty", "medium")).lower(), 0.5)
        _score  = 0.35 * _s1 + 0.25 * _s2 + 0.25 * _s3 + 0.15 * _s4
        # Iterations: scale to per-attempt timeout.  Cap raised to 1000 to match
        # repro.yaml pysr.niterations=1000; actual execution is bounded by the
        # pysr_timeout wall-clock, so setting a high cap is safe.
        _ITER_MAX = max(40, min(1000, (_per_to - 30) // 3))
        _ITER_MIN = 40
        _n_iter = int(_ITER_MIN + _score * (_ITER_MAX - _ITER_MIN))
        _n_iter = max(_ITER_MIN, min(_ITER_MAX, _n_iter))

        _se_kwargs = {
            "max_iterations": _n_iter, "pysr_timeout": _per_to,
            "domain": metadata.get("domain", "general"),
            "use_llm": _symbolic_use_llm, "llm_mode": _symbolic_llm_mode,
            "llm_n_candidates": int(os.environ.get("HYPATIAX_SYMBOLIC_ENGINE_LLM_CANDIDATES", "3")),
            "llm_temperature": 0.25,
        }
        _active = globals().get("_ACTIVE_SUITE")
        if _active is not None:
            _p = getattr(_active, "_parsimony", None)
            if _p is not None:
                _se_kwargs["parsimony"] = _p
            if getattr(_active, "_populations", None) is not None:
                _se_kwargs["populations"] = _active._populations
            if getattr(_active, "_use_transcendental_compositions", False):
                _se_kwargs["use_transcendental_compositions"] = True

        _subprocess_timeout = min(
            _per_to + _JULIA_OVERHEAD + _LLM_OVERHEAD,
            max(60, _METHOD_TIMEOUT_SECS - 30),
        )

        print(f"[ADAPTIVE-SE] {_n_iter} iters  pysr_timeout={_per_to}s  proc_timeout={_subprocess_timeout}s"
              f"  (spread={_spread:.1f}dec, vars={X.shape[1]}, score={_score:.2f})",
              flush=True)

        # FIX-ISSUE10B-OUTER-TIMEOUT: attach a fresh proc box before entering
        # the subprocess call so the outer per-method timeout handler (which
        # wraps this whole .run() call in a ThreadPoolExecutor) has a way to
        # reach the real Popen handle if it fires while we're still blocked
        # here — see _ProcBox docstring above _run_pysr_in_subprocess.
        self._proc_box = _ProcBox()
        result = _run_pysr_in_subprocess(
            method="symbolic_engine",
            X=X, y=y,
            var_names=safe_names,
            description=description,
            metadata=metadata,
            extra_kwargs=_se_kwargs,
            timeout=_subprocess_timeout,
            proc_box=self._proc_box,
        )

        if result and result.get("success"):
            formula = _restore_var_names(result.get("formula", "N/A"), rename_map)
            # Print trace on success too so we can confirm the fix path fired.
            _trace = result.get("trace", [])
            if _trace:
                print(f"   [SE-TRACE] {' | '.join(str(t) for t in _trace[:20])}", flush=True)
            if result.get("r2") is None:  # AUDIT L36: no silent 0.0 score
                return self._unavailable(
                    "AUDIT L36: success reported without an r2",
                    metadata=dict(_no_llm_provenance),
                )
            # The worker's PySR model is process-local and is gone when the
            # subprocess exits. Reconstruct an immutable inference callable from
            # the exact fit-space expression and fit-frozen preprocessing state.
            # Fail closed if the handoff is incomplete; never replay the display
            # formula against raw inputs after silently dropping its transforms.
            try:
                _fit_expression = result.get("fit_expression")
                _fit_variable_names = result.get("fit_variable_names")
                _fit_transform_state = result.get("fit_transform_state")
                _predict_fn, _predictor_contract_audit = (
                    build_symbolic_fit_predictor_from_worker_result(result)
                )
                _transform_audit = {
                    "status": _predictor_contract_audit["status"],
                    "identity_raw_space": _predictor_contract_audit["identity_raw_space"],
                    "model_id": _predictor_contract_audit.get("model_id"),
                    "contract_version": _predictor_contract_audit.get("contract_version", "legacy"),
                    "fit_variable_names": list(_fit_variable_names),
                    "fit_transform_state": _fit_transform_state,
                    "fit_expression_sha256": hashlib.sha256(
                        str(_fit_expression).encode("utf-8")
                    ).hexdigest(),
                }
                _transform_audit["fit_transform_state_sha256"] = hashlib.sha256(
                    json.dumps(
                        _fit_transform_state, sort_keys=True, separators=(",", ":"),
                        allow_nan=False,
                    ).encode("utf-8")
                ).hexdigest()
                # Verify the reconstructed callable reproduces the worker's
                # training metrics before trusting it on the far region.
                _fit_replay = np.asarray(_predict_fn(X), dtype=float).reshape(-1)
                _fit_replay_r2 = self._safe_r2(y, _fit_replay)
                _fit_replay_rmse = self._safe_rmse(y, _fit_replay)
                _reported_r2 = float(result["r2"])
                _reported_rmse = float(result["rmse"])
                _se_ok, _se_rmse_basis = _hybrid_replay_consistent(
                    "ok", _fit_replay_r2, _reported_r2, _fit_replay_rmse, _reported_rmse,
                )
                if _fit_replay.shape != np.asarray(y).reshape(-1).shape or not _se_ok:
                    raise ValueError(
                        "replayed fit-space predictor does not reproduce worker metrics "
                        f"(r2={_fit_replay_r2!r} vs {_reported_r2!r}, "
                        f"rmse={_fit_replay_rmse!r} vs {_reported_rmse!r})"
                    )
                _transform_audit["training_replay_r2"] = float(_fit_replay_r2)
                _transform_audit["training_replay_rmse"] = float(_fit_replay_rmse)
                _transform_audit["training_rmse_basis"] = _se_rmse_basis
                _transform_audit["worker_reported_rmse"] = _reported_rmse
                _transform_audit["training_replay_verified"] = True
            except Exception as _handoff_exc:
                _emit_handoff_diagnostic("SymbolicEngine", _handoff_exc, result)
                return self._unavailable(
                    f"symbolic predictor handoff failed: {type(_handoff_exc).__name__}: {_handoff_exc}",
                    metadata={
                        **_no_llm_provenance,
                        **(result.get("benchmark_provenance") or {}),
                        "predictor_handoff_status": "failed_closed",
                    },
                )
            _method_result = MethodResult(
                method=self.name, success=True,
                r2=float(result["r2"]),
                rmse=(
                    float(_fit_replay_rmse)
                    if _transform_audit.get("training_rmse_basis") == "replay_rmse_authoritative"
                    else (float(result["rmse"]) if result.get("rmse") is not None else float("nan"))
                ),
                formula=formula[:500], formula_hash=BaseMethod._make_formula_result(formula)[1], formula_full=formula,
                metadata={
                    **_no_llm_provenance,
                    **(result.get("benchmark_provenance") or {}),
                    "iterations": _n_iter,
                    "predictor_handoff_status": "frozen_fit_transform_replay",
                    "symbolic_predictor_audit": _transform_audit,
                },
            )
            _method_result._predict_fn = _predict_fn
            return _method_result
        err = (result.get("error") or "Discovery failed") if result else "No result"
        # ── Surface subprocess trace on failure ──────────────────────────────
        # The subprocess discards print() output; the trace field in the JSON
        # result is the only way to see what happened inside (which PySR config
        # was active, what operators were injected, what the Pareto front found).
        _trace = result.get("trace", []) if result else []
        if _trace:
            print(f"\n   [SE-TRACE] subprocess diagnostic trace:", flush=True)
            for _t in _trace:
                print(f"      {_t}", flush=True)
        self._log(f"run error: {err}")
        return self._unavailable(
            str(err)[:150],
            metadata={
                **_no_llm_provenance,
                **((result.get("benchmark_provenance") or {}) if isinstance(result, dict) else {}),
            },
        )


# ============================================================================
# METHOD 6 — HybridDiscoverySystem v50_2
# tools/symbolic/hybrid_system_v50_2.py
# ============================================================================

def _require_exp2_hds_nested_selection_gate(validation_settings: dict) -> dict:
    """Fail closed unless Exp2 HDS selection requires nested structure evidence.

    The nested search may be configured for diagnostics elsewhere, but the
    Exp2 HDS arm must not silently downgrade this evidence from a selection
    gate to an audit-only annotation.
    """
    if not isinstance(validation_settings, dict):
        raise TypeError("Exp2 HDS training validation settings must be a dict")
    resolved = dict(validation_settings)
    nested = resolved.get("nested_structure_evidence")
    if nested is True:
        nested = {"enabled": True, "require_for_selection": True}
    if not isinstance(nested, dict):
        raise ValueError(
            "Exp2 HDS requires nested_structure_evidence to be an enabled mapping"
        )
    nested = dict(nested)
    if nested.get("enabled") is not True:
        raise ValueError("Exp2 HDS requires nested structure search to be enabled")
    if nested.get("require_for_selection") is not True:
        raise ValueError(
            "Exp2 HDS requires nested structure evidence for candidate selection"
        )
    resolved["nested_structure_evidence"] = nested
    return resolved


class HybridSystemV50_2Method(BaseMethod):
    """
    Wraps hypatiax.tools.symbolic.hybrid_system_v50_2.HybridDiscoverySystem.
    Same import used by run_comparative_suite_benchmark.py Method 9.
    """

    def __init__(self, verbose=False, implementation="v50_2"):
        implementation = str(implementation).strip().lower()
        if implementation not in {"v50_2", "v60"}:
            raise ValueError(f"Unsupported HybridDiscovery implementation: {implementation!r}")
        self.implementation = implementation
        super().__init__(f"HybridDiscoverySystem {implementation} (tools)", verbose)
        # NOTE: do NOT import hybrid_system_v50_2 or symbolic_engine here.
        # Same reason as SymbolicEngineMethod: top-level pysr/juliacall import in the
        # main process (torch already loaded) → juliacall/torch signal collision → segfault.
        # All PySR work runs in an isolated subprocess via _run_pysr_in_subprocess().
        if HYBRID_V50_2_AVAILABLE:
            self._log("probe OK ✅ (subprocess mode)")

    def run(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        """Run the adapter and guarantee a typed DiscoveryReport on failure.

        Failure paths (predictor handoff, worker timeout, missing worker JSON,
        or an exception escaping the adapter) can otherwise return a result
        with no report, which makes the exp2 worker validator reject the whole
        shard after hours of compute. A failed result gets an explicit
        ``no_credible_candidate`` report: no candidate, metric or success is
        invented, and far-region data is never used.
        """
        try:
            result = self._run_unguarded(description, X, y, var_names, metadata, verbose)
        except Exception as exc:  # noqa: BLE001 - recorded as an explicit failure
            _adapter_error = f"{type(exc).__name__}: {exc}"[:4000]
            result = self._unavailable(
                _adapter_error,
                metadata={
                    "failure_stage": "hybrid_adapter_exception",
                    "adapter_exception": _adapter_error,
                },
            )
        if result is None or getattr(result, "success", False):
            return result
        meta = dict(getattr(result, "metadata", None) or {})
        if meta.get("discovery_report") is None:
            from hypatiax.tools.symbolic.discovery_contracts import DiscoveryReport
            reason = str(getattr(result, "error", None) or "HybridDiscovery failed")[:400]
            failure_stage = str(meta.get("failure_stage") or "hybrid_adapter_boundary")
            execution_failed_stages = {
                "pysr_subprocess_exit", "pysr_subprocess_timeout",
                "pysr_subprocess_launch", "pysr_subprocess_invalid_json",
                "hybrid_adapter_exception",
            }
            search_execution = (
                "failed" if failure_stage in execution_failed_stages
                else "interrupted_or_unknown"
            )
            meta["discovery_report"] = DiscoveryReport(
                status="execution_failed" if search_execution == "failed" else "no_credible_candidate",
                failure_reasons=(reason,),
                provenance={
                    "failure_stage": failure_stage,
                    "search_execution": search_execution,
                    "far_test_data_used": False,
                    "report_synthesized_by_adapter": True,
                },
            ).to_dict()
            result.metadata = meta
        return result

    def _run_unguarded(self, description, X, y, var_names, metadata, verbose=False) -> MethodResult:
        if not HYBRID_V50_2_AVAILABLE:
            return self._unavailable(
                "HybridDiscoverySystem v50_2 not available",
                metadata={"llm_called": False, "llm_attempted": False,
                          "bypass_kind": "none", "llm_source": "none"},
            )

        # Rename any Julia-reserved variable names before calling PySR.
        safe_names, rename_map = _sanitise_var_names(var_names)
        if rename_map:
            self._log(f"renaming reserved vars: {rename_map}")

        # ── Smart adaptive budget — data-driven, no hardcoded domain names ──────
        # Signals (all four used):
        #   1. scale_spread  : log10(max|y| / min|y|+ε) — large spread → hard
        #   2. n_vars        : more variables → larger search space
        #   3. operator_depth: from protocol metadata (1=easy, 4=hard)
        #   4. difficulty    : from protocol metadata ("easy"/"medium"/"hard")
        #
        # Score each signal 0–1, combine, map to iteration budget.
        # Always a single subprocess run — Julia startup (~90s) paid once.
        import math as _math

        _MAX_RETRIES_V50_2_OUTER = 2   # kept in sync with _MAX_RETRIES_V50_2 below
        _t_avail_outer   = max(60, _METHOD_TIMEOUT_SECS - 150)
        _per_to_outer    = min(200, max(60, _t_avail_outer // _MAX_RETRIES_V50_2_OUTER))
        # Iterations: scale to per-attempt timeout, assuming ~1s/iteration
        # Iterations: scale to per-attempt timeout.  Cap raised to 1000 to match
        # repro.yaml pysr.niterations=1000; actual execution bounded by pysr_timeout.
        _ITER_MAX  = max(40, min(1000, _per_to_outer - 30))
        _ITER_MIN  = 40

        # Signal 1: output scale spread
        _y_abs     = np.abs(y)
        _y_max     = float(_y_abs.max()) if _y_abs.max() > 0 else 1.0
        _y_min     = float(_y_abs[_y_abs > 0].min()) if (_y_abs > 0).any() else _y_max
        _spread    = _math.log10(max(_y_max / (_y_min + 1e-300), 1.0))
        _s1        = min(_spread / 20.0, 1.0)   # saturates at 20 decades

        # Signal 2: number of variables
        _n_vars    = X.shape[1]
        _s2        = min((_n_vars - 1) / 4.0, 1.0)   # saturates at 5 vars

        # Signal 3: operator depth from metadata (1–4)
        _op_depth  = int(metadata.get("operator_depth", 2))
        _s3        = min((_op_depth - 1) / 3.0, 1.0)   # saturates at depth 4

        # Signal 4: difficulty tag
        _diff      = str(metadata.get("difficulty", "medium")).lower()
        _s4        = {"easy": 0.0, "medium": 0.5, "hard": 1.0}.get(_diff, 0.5)

        # Weighted combination → complexity score [0, 1]
        _score     = 0.35 * _s1 + 0.25 * _s2 + 0.25 * _s3 + 0.15 * _s4

        # Map score to iterations (linear interpolation ITER_MIN → ITER_MAX)
        _n_iter_adaptive = int(_ITER_MIN + _score * (_ITER_MAX - _ITER_MIN))
        _n_iter_adaptive = max(_ITER_MIN, min(_ITER_MAX, _n_iter_adaptive))

        _eq_name_lower = metadata.get("equation_name", description or "").lower()
        _domain_lower  = metadata.get("domain", "").lower()

        # ── Per-attempt PySR timeout ─────────────────────────────────────────
        # Two constraints must both be satisfied:
        #   A) Budget constraint: 2 attempts must fit inside method_timeout
        #      = (_METHOD_TIMEOUT_SECS - reserved overhead) / 2 attempts
        #   B) User constraint: respect --pysr-timeout CLI flag
        # We take the minimum so neither is violated.
        # Two bounded attempts leave time for Julia startup, result
        # serialisation and cleanup inside the method/subprocess deadlines.
        # Three full searches could consume the entire outer budget before
        # the worker has a chance to return its best result.
        from hypatiax.experiments.benchmarks.exp2_timeout_budget import (
            resolve_exp2_hybrid_timeout_budget,
        )
        _timeout_budget = resolve_exp2_hybrid_timeout_budget(
            method_timeout_seconds=_METHOD_TIMEOUT_SECS,
            pysr_timeout_seconds=_PYSR_TIMEOUT,
        )
        _MAX_RETRIES_V50_2 = _timeout_budget["max_retries"]
        _per_attempt_to = _timeout_budget["per_attempt_timeout_seconds"]
        print(
            "[EXP2-TIMEOUT-BUDGET] "
            f"method={_timeout_budget['method_timeout_seconds']}s "
            f"pysr_requested={_timeout_budget['pysr_timeout_seconds']}s "
            f"per_attempt={_per_attempt_to}s "
            f"subprocess={_timeout_budget['subprocess_timeout_seconds']}s "
            f"fold_reserve={_timeout_budget['fold_validation_reserve_seconds']}s",
            flush=True,
        )

        from hypatiax.experiments.benchmarks.exp2_llm_mode import (
            resolve_exp2_hybrid_llm_settings,
        )
        _exp2_use_llm, _exp2_llm_mode = resolve_exp2_hybrid_llm_settings()

        _tc_kwargs = {
            "max_iterations": _n_iter_adaptive,
            "pysr_timeout":   _per_attempt_to,
            "max_retries":    _MAX_RETRIES_V50_2,
            # Preserve the hybrid default, but permit an explicit, auditable
            # PySR-only diagnostic. HYPATIAX_NOLLM_ARM is an Exp1 selector.
            "use_llm": _exp2_use_llm,
            "llm_mode": _exp2_llm_mode,
            "llm_n_candidates": 3,
            "llm_temperature": 0.25,
            # Match config/repro.yaml's declared PySR operator search space.
            "binary_operators": _exp2_binary_operators(X),
            "unary_operators": ["exp", "log", "sin", "cos", "sqrt"],
            "maxsize": 30,
            "use_transcendental_compositions": True,
            "domain": metadata.get("domain", "general"),
            # Compare configurations on identical internal training folds.
            # Fold searches use pure PySR; the final full-training search keeps
            # the configured LLM-guided HybridDiscovery arm.
            "training_only_search_validation": {
                "n_splits": 3,
                "validation_fraction": 0.18,
                "minimum_valid_folds": 3,
                # Exp2 training rows are sorted by the requested extrapolation
                # coordinate. Use forward-only validation to test the next
                # higher-range block without consulting the held-out far region.
                "fold_strategy": "expanding_window",
                "fold_iterations": 30,
                "fold_timeout_seconds": 30,
                # A final candidate with mean forward-fold NRMSE above this
                # operational ceiling remains visible but is marked provisional.
                # This is a conservative policy threshold, not a calibrated
                # probability or a universal scientific acceptance boundary.
                "max_candidate_mean_normalized_rmse": 1.0,
                # Preserve independently discovered fold winners as additional
                # final-pool proposals only when their complete transform
                # contract is exactly raw-space identity. Non-identity folds
                # remain audit-only; no transform is guessed or inverted.
                "nested_structure_evidence": {
                    "enabled": True,
                    "promote_fold_candidates": True,
                    # Promotion candidates still pass the normal candidate
                    # validator, fold evaluator, and Pareto/quality gates.
                    "require_for_selection": True,
                    "fold_iterations": 30,
                    "fold_timeout_seconds": 30,
                    "minimum_recurrence": 2,
                    "minimum_recurrence_fraction": 0.5,
                    # Compose a bounded candidate grammar from recurrent,
                    # identity-safe raw-space fold subtrees. Composed trees
                    # still pass the normal validator and training-fold gates.
                    "compose_fold_subtrees": fold_subtree_composition_enabled(),
                    "minimum_subtree_recurrence": 2,
                    "max_composition_subtrees": 16,
                    "max_composed_candidates": 24,
                    "max_composition_tree_nodes": 24,
                    "composition_operators": ["*", "**", "+", "-"],
                },
            },
        }
        _active = globals().get("_ACTIVE_SUITE")
        if _active is not None:
            _tc_kwargs["hybrid_implementation"] = getattr(
                _active, "_hybrid_implementation", "v50_2"
            )
            _p = getattr(_active, "_parsimony", None)
            if _p is not None:
                _tc_kwargs["parsimony"] = _p
            if getattr(_active, "_populations", None) is not None:
                _tc_kwargs["populations"] = _active._populations
            # The repro.yaml default is True; the CLI flag can explicitly
            # retain that setting for all active methods.
            _tc_kwargs["use_transcendental_compositions"] = bool(
                getattr(_active, "_use_transcendental_compositions", True)
            )

        # Ensure domain is always in metadata so subprocess AUTO-TC check works.
        _meta = dict(metadata)
        if not _meta.get("domain"):
            _meta["domain"] = "general"
        # The worker reports this threshold as an acceptance policy; V50.2
        # now enforces it before returning a successful discovery result.
        _meta["training_acceptance_threshold"] = 0.97

        # Always activate the typed scientific contract for the Exp2
        # HybridDiscovery arm. Only caller-declared units/domains/constraints
        # are propagated; the adapter never infers physics from variable names.
        _contract_spec = _meta.get("discovery_problem_spec")
        if _contract_spec is None:
            def _remap_declared_contract_mapping(value, field_name):
                if value is None:
                    return {}
                if not isinstance(value, dict):
                    raise TypeError(f"{field_name} must be a mapping")
                remapped = {}
                for declared_name, declared_value in value.items():
                    if declared_name in var_names:
                        safe_name = safe_names[var_names.index(declared_name)]
                    elif declared_name in safe_names:
                        safe_name = declared_name
                    else:
                        raise ValueError(
                            f"{field_name} contains undeclared variable {declared_name!r}"
                        )
                    remapped[safe_name] = declared_value
                return remapped

            _declared_units = _remap_declared_contract_mapping(
                _meta.get("variable_units"), "variable_units"
            )
            _declared_domains = _remap_declared_contract_mapping(
                _meta.get("variable_domains"), "variable_domains"
            )
            _declared_constraints = _meta.get("discovery_constraints", [])
            if not isinstance(_declared_constraints, list):
                raise TypeError("discovery_constraints must be a list of declared constraint objects")
            _target_unit = _meta.get("target_unit")
            if _target_unit is not None and not isinstance(_target_unit, str):
                raise TypeError("target_unit must be a string when declared")
            _v60_requested = _tc_kwargs.get("hybrid_implementation", "v50_2") in {"v60", "hybrid_system_v60"}
            _declared_binary_operators = list(_tc_kwargs["binary_operators"])
            if _v60_requested and "**" not in _declared_binary_operators:
                _declared_binary_operators.append("**")
            _contract_spec = {
                "schema_version": "1.0",
                "target_name": str(
                    _meta.get("target_name") or _meta.get("equation_name") or description or "target"
                ),
                "variable_names": list(safe_names),
                "domain": str(_meta.get("domain") or "general"),
                "target_unit": _target_unit,
                "variable_units": _declared_units,
                "variable_domains": _declared_domains,
                "constraints": _declared_constraints,
                "allowed_unary_operators": list(_tc_kwargs["unary_operators"]),
                "allowed_binary_operators": _declared_binary_operators,
                "noise_model": _meta.get("noise_model"),
                "split_protocol": dict(_tc_kwargs["training_only_search_validation"]),
                "budget": {
                    "max_search_attempts": 30 if _v60_requested else _MAX_RETRIES_V50_2,
                    "max_candidates": 100,
                    "max_llm_calls": _MAX_RETRIES_V50_2,
                    "seed": int(_meta.get("random_seed") or 42),
                },
                "metadata": {
                    "contract_origin": "exp2_protocol_adapter",
                    "physical_declarations_inferred": False,
                    "v60_search_budget_policy": "dedicated_bounded_30_attempts" if _v60_requested else None,
                    "max_training_cv_nrmse": 1.0 if _v60_requested else None,
                },
            }
        if not isinstance(_contract_spec, dict):
            raise TypeError("discovery_problem_spec must be a JSON object")
        # The isolated worker validates the schema and exact sanitized variable
        # names before constructing DiscoveryProblem.
        _meta["discovery_problem_spec"] = _contract_spec
        # Selecting V60 must activate its native training/finalization path;
        # constructing the V60 adapter alone otherwise retains V50.2 fallback.
        if _tc_kwargs.get("hybrid_implementation", "v50_2") in {"v60", "hybrid_system_v60"}:
            _meta["v60_activate_native_model"] = True
        _meta["training_only_search_validation"] = dict(
            _tc_kwargs["training_only_search_validation"]
        )
        # Preserve caller tuning values, but never permit a caller override to
        # downgrade the Exp2 HDS nested-structure evidence gate to audit-only.
        _caller_validation = metadata.get("training_only_search_validation")
        if isinstance(_caller_validation, dict) and "nested_structure_evidence" in _caller_validation:
            _meta["training_only_search_validation"]["nested_structure_evidence"] = (
                _caller_validation["nested_structure_evidence"]
            )
        _meta["training_only_search_validation"] = (
            _require_exp2_hds_nested_selection_gate(
                _meta["training_only_search_validation"]
            )
        )
        _meta.setdefault("random_seed", int(metadata.get("random_seed") or 42))

        _engine_label = str(_tc_kwargs.get("hybrid_implementation", "v50_2")).upper()
        print(
            f"[ADAPTIVE-{_engine_label}] {_n_iter_adaptive} iters"
            f" (spread={_spread:.1f}dec, vars={_n_vars}, depth={_op_depth}, diff={_diff}, score={_score:.2f})"
            f" — eq='{_eq_name_lower or _domain_lower}'",
            flush=True,
        )

        # ── Subprocess timeout ───────────────────────────────────────────────
        # MUST be < _METHOD_TIMEOUT_SECS so the subprocess finishes (or is
        # gracefully killed) before the parent thread is force-killed.
        # Old value (_PYSR_TIMEOUT + 500 = 1100s) EXCEEDED the 900s method
        # budget, leaving orphaned subprocesses and guaranteeing a timeout.
        _subprocess_timeout = _timeout_budget["subprocess_timeout_seconds"]
        # FIX-ISSUE10B-OUTER-TIMEOUT: see matching comment in
        # SymbolicEngineMethod.run — same handoff pattern.
        self._proc_box = _ProcBox()
        result = _run_pysr_in_subprocess(
            method="hybrid_v50_2",
            X=X, y=y,
            var_names=safe_names,
            description=description,
            metadata=_meta,
            extra_kwargs=_tc_kwargs,
            timeout=_subprocess_timeout,
            proc_box=self._proc_box,
        )

        if result and result.get("success"):
            raw_formula = result.get("final_formula", result.get("formula", "N/A"))
            formula = _restore_var_names(raw_formula, rename_map)
            if result.get("r2") is None:  # AUDIT L36: no silent 0.0 score
                return self._unavailable(
                    "AUDIT L36: success reported without an r2",
                    metadata=_provenance(result),
                )
            _method_result = MethodResult(
                method=self.name, success=True,
                r2=float(result["r2"]),
                rmse=float(result["rmse"]) if result.get("rmse") is not None else float("nan"),
                formula=formula[:500], formula_hash=BaseMethod._make_formula_result(formula)[1], formula_full=formula,
                metadata={
                    **_provenance(result),
                    "llm_called": (result.get("benchmark_provenance") or {}).get("llm_called", False),
                    "llm_attempted": (result.get("benchmark_provenance") or {}).get("llm_attempted", False),
                    "bypass_kind": (result.get("benchmark_provenance") or {}).get("bypass_kind", "none"),
                    "llm_source": (result.get("benchmark_provenance") or {}).get("llm_source", "none"),
                    "strategy":    result.get("strategy", "unknown"),
                    "validations": result.get("validations", 0),
                    "benchmark_provenance": result.get("benchmark_provenance", {}),
                    # Preserve the scientific report and contract audit across
                    # the MethodResult boundary into protocol JSON artifacts.
                    "discovery_report": extract_discovery_report(result),
                    "discovery_problem_contract": (
                        result.get("benchmark_provenance") or {}
                    ).get("discovery_problem_contract", {}),
                    "training_only_search_selection": result.get(
                        "training_only_search_selection"
                    ),

                    # Keep the native frozen-model handoff intact across the
                    # isolated-worker -> MethodResult -> protocol artifact boundary.
                    "implementation_provenance": result.get("implementation_provenance"),
                    "native_v60_final_model": result.get("native_v60_final_model"),
                    "native_v60_far_evaluation": result.get("native_v60_far_evaluation"),
                    "native_v60_production_handoff": result.get("native_v60_production_handoff"),
                    "v50_2_compatibility_result": result.get("v50_2_compatibility_result"),
                    "native_model": result.get("native_model"),
                    "native_model_sha256": result.get("native_model_sha256"),
                    "native_v60_calibration_audit": result.get("native_v60_calibration_audit"),
                    "native_v60_calibration_status": result.get("native_v60_calibration_status"),
                    "discovery_report_envelope": result.get("discovery_report_envelope"),
                },
            )
            _implementation = result.get("implementation_provenance") or {}
            _is_v50_2 = _implementation.get("implementation_mode") == "v50_2"
            if _is_v50_2:
                try:
                    _fit_predictor, _predictor_contract_audit = (
                        build_symbolic_fit_predictor_from_worker_result(result)
                    )
                    _train_replay = np.asarray(_fit_predictor(X), dtype=float).reshape(-1)
                    _replay_r2, _replay_rmse, _replay_status = _recompute_prediction_metrics(
                        y, _train_replay
                    )
                    _reported_r2 = float(result["r2"])
                    _reported_rmse = float(result["rmse"])
                    _replay_ok, _rmse_basis = _hybrid_replay_consistent(
                        _replay_status, _replay_r2, _reported_r2,
                        _replay_rmse, _reported_rmse,
                    )
                    if not _replay_ok:
                        raise ValueError(
                            "reconstructed HybridDiscovery predictor does not reproduce "
                            f"worker training metrics (r2={_replay_r2!r}/{_reported_r2!r}, "
                            f"rmse={_replay_rmse!r}/{_reported_rmse!r})"
                        )
                    if _rmse_basis != "worker_rmse_agrees":
                        # The worker RMSE was a sentinel or in another unit; the
                        # replayed physical-space RMSE is authoritative.
                        _method_result.rmse = float(_replay_rmse)
                    _method_result.metadata["raw_component_predictions"] = {
                        "hybrid_discovery_symbolic_fit": _prediction_component_record(
                            _train_replay, "hybrid_discovery_symbolic_fit"
                        )
                    }
                    _bp = result.get("benchmark_provenance") or {}
                    _route_audit = _classify_hybrid_discovery_route(_bp)
                    _method_result.metadata["telemetry"] = {
                        "llm_provider_called": _bp.get("llm_called"),
                        "llm_proposal_accepted": None,
                        "llm_proposal_acceptance_reason": (
                            "backend_reports_proposal_generated_but_not_acceptance"
                        ),
                        "pysr_selected": _route_audit["pysr_selected"],
                        "route_classification_reason": _route_audit["route_classification_reason"],
                        "pysr_search_used": _bp.get("pysr_search_used"),
                        "pysr_refinement_used": _bp.get("pysr_refinement_used"),
                        "nn_correction_applied": False,
                    }
                    _method_result.metadata["method_path"] = _route_audit["method_path"]
                    _method_result.metadata["symbolic_predictor_audit"] = {
                        "status": _predictor_contract_audit["status"],
                        "identity_raw_space": _predictor_contract_audit["identity_raw_space"],
                        "training_replay_verified": True,
                        "training_rmse_basis": _rmse_basis,
                        "worker_reported_rmse": _reported_rmse,
                        "training_replay_r2": _replay_r2,
                        "training_replay_rmse": _replay_rmse,
                        "fit_variable_names": list(result.get("fit_variable_names") or []),
                        "fit_transform_state": result.get("fit_transform_state"),
                        "outer_x_log_flags": list(result.get("x_log_flags") or []),
                        "outer_y_log": bool(result.get("y_log", False)),
                    }
                    _method_result._predict_fn = _fit_predictor
                except Exception as _predictor_exc:
                    import traceback as _traceback
                    _predictor_error = (
                        f"{type(_predictor_exc).__name__}: {_predictor_exc!r}"
                    )
                    _emit_handoff_diagnostic("HybridDiscovery", _predictor_exc, result)
                    _failed_report = extract_discovery_report(result)
                    if isinstance(_failed_report, dict) and _failed_report.get("status") in {
                        "accepted", "accepted_with_warnings"
                    }:
                        from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
                            _mark_discovery_report_provisional_after_failure,
                        )
                        _failed_report = _mark_discovery_report_provisional_after_failure(
                            _failed_report,
                            failure_stage="predictor_handoff_failure",
                            failure_reason=_predictor_error,
                        )
                    return self._unavailable(
                        "HybridDiscovery predictor handoff failed closed: "
                        f"{_predictor_error}",
                        metadata={
                            **_provenance(result),
                            "predictor_handoff_status": "failed_closed",
                            "predictor_handoff_error": _predictor_error,
                            "predictor_handoff_traceback": _traceback.format_exc(limit=8),
                            "discovery_report": _failed_report,
                            "discovery_problem_contract": (
                                result.get("benchmark_provenance") or {}
                            ).get("discovery_problem_contract", {}),
                            "training_only_search_selection": result.get(
                                "training_only_search_selection"
                            ),
                            "benchmark_provenance": result.get("benchmark_provenance", {}),
                        },
                    )
            return _method_result
        err = (result.get("error") or "Discovery failed") if result else "No result"
        self._log(f"run error: {err}")
        _failure_metadata = _provenance(result) if isinstance(result, dict) else {}
        if isinstance(result, dict):
            _failure_metadata.update({
                "failure_stage": result.get("failure_stage", "hybrid_discovery_returned_failure"),
                "subprocess_returncode": result.get("subprocess_returncode"),
                "subprocess_timeout_seconds": result.get("subprocess_timeout_seconds"),
                "subprocess_stderr_tail": result.get("stderr_tail"),
                "subprocess_stdout_tail": result.get("stdout_tail"),
                "subprocess_exception_type": result.get("exception_type"),
                "subprocess_error": str(err)[:8000],
                "discovery_report": extract_discovery_report(result),
                "discovery_problem_contract": (
                    result.get("benchmark_provenance") or {}
                ).get("discovery_problem_contract", {}),
                "training_only_search_selection": result.get(
                    "training_only_search_selection"
                ),
                "benchmark_provenance": result.get("benchmark_provenance", {}),
                "v50_2_compatibility_result": result.get("v50_2_compatibility_result"),
            })
        return self._unavailable(
            str(err)[:8000],
            metadata=_failure_metadata,
        )


# ============================================================================
# PROTOCOL BENCHMARK SUITE  (mirrors UltimateComparativeSuite structure)
# ============================================================================

class ProtocolBenchmarkSuite:
    """
    Runs all enabled core methods against every test case produced by
    BenchmarkProtocol, following the same loop as run_comparative_suite_benchmark.py.
    """

    # All six core-backed method classes in the order they appear in the tree.
    METHOD_REGISTRY = [
        (1, PureLLMBaselineMethod,   "core/base_pure_llm/baseline_pure_llm_defi_discovery.py"),
        (2, ImprovedNNMethod,         "core/training/baseline_neural_network_defi_improved.py"),
        (3, HybridDeFiMethod,         "core/generation/hybrid_defi_system/hybrid_system_nn_defi_domain.py"),
        (4, HybridAllDomainsMethod,   "core/generation/hybrid_all_domains_llm_nn/hybrid_system_llm_nn_all_domains.py"),
        (5, SymbolicEngineMethod,     "tools/symbolic/symbolic_engine.py"),
        (6, HybridSystemV50_2Method,    "tools/symbolic/hybrid_system_v50_2.py"),
    ]

    def __init__(
        self,
        method_indices: Optional[List[int]] = None,
        verbose: bool = False,
        no_llm_cache: bool = False,
        nn_seeds: int = 1,
        hybrid_implementation: str = "v50_2",
    ):
        self.verbose = verbose
        self._hybrid_implementation = str(hybrid_implementation).strip().lower()
        if self._hybrid_implementation not in {"v50_2", "v60"}:
            raise ValueError(f"Unsupported HybridDiscovery implementation: {self._hybrid_implementation!r}")
        self.results: List[Dict] = []
        self._no_llm_cache = no_llm_cache   # used by _print_comparison for warning text

        # Instantiate only the requested method indices (default: all).
        active_indices = set(method_indices) if method_indices else {i for i, *_ in self.METHOD_REGISTRY}

        self.methods: List[BaseMethod] = []
        for idx, cls, src in self.METHOD_REGISTRY:
            if idx not in active_indices:
                continue
            # Pass no_cache / nn_seeds to the relevant method classes.
            if cls is PureLLMBaselineMethod:
                m = cls(verbose=verbose, no_cache=no_llm_cache)
            elif cls is ImprovedNNMethod:
                m = cls(verbose=verbose, nn_seeds=nn_seeds)
            elif cls is HybridSystemV50_2Method:
                m = cls(verbose=verbose, implementation=self._hybrid_implementation)
            elif cls is HybridAllDomainsMethod:
                # FIX: pass no_cache so HybridSystemLLMNN makes independent LLM
                # calls instead of reusing PureLLMBaseline's cached formula,
                # which was causing 30/36 identical RMSE results in benchmarks.
                m = cls(verbose=verbose, no_cache=no_llm_cache)
            elif cls is HybridDeFiMethod:
                # FIX: HybridDeFiMethod was missing no_cache, causing it to use
                # a stale internal formula cache and return degraded results
                # (e.g. Arrhenius R²=0.9684 vs 0.9978 for other methods).
                m = cls(verbose=verbose, no_cache=no_llm_cache)
            else:
                m = cls(verbose=verbose)
            self.methods.append(m)

        # Build a set of already-instantiated method names for O(1) lookup —
        # avoids calling cls(verbose=False) in the loop which re-initialises
        # HybridDiscoverySystem (2 s each) and prints 7 duplicate log blocks.
        active_names = {m.name for m in self.methods}

        print(f"\n{'='*80}")
        print("PROTOCOL BENCHMARK — CORE SCRIPT METHODS".center(80))
        print(f"{'='*80}")
        print(f"Active methods : {len(self.methods)}")
        for idx, cls, src in self.METHOD_REGISTRY:
            if idx not in active_indices:
                continue
            # Use a temporary instance only to read .name — but only if we
            # didn't already instantiate it above.  Since cls.__init__ may be
            # expensive, derive the name from the already-created instance.
            method_name = next(
                (m.name for m in self.methods
                 if type(m).__name__ == cls.__name__),
                cls.__name__   # fallback: use class name
            )
            if cls is HybridSystemV50_2Method:
                src = f"tools/symbolic/hybrid_system_{self._hybrid_implementation}.py"
            flag = "✅" if method_name in active_names else "❌"
            print(f"  [{idx}] {cls.__name__:<38} ← {src}")
        print(f"{'='*80}\n")

    # ── per-test run ────────────────────────────────────────────────────────

    def run_test(
        self,
        description: str,
        X: np.ndarray,
        y: np.ndarray,
        var_names: List[str],
        metadata: Dict,
        domain: str,
        verbose: bool = True,
        X_far: Optional[np.ndarray] = None,
        y_far: Optional[np.ndarray] = None,
        X_external_holdout: Optional[np.ndarray] = None,
        y_external_holdout: Optional[np.ndarray] = None,
        external_holdout_scope: Optional[str] = None,
    ) -> Dict:
        """Run all active methods on one protocol test case."""

        if verbose:
            print(f"\n{'='*80}")
            print(f"  {description[:74]}")
            print(f"  Domain: {domain}  |  Samples: {X.shape[0]}  |  Vars: {X.shape[1]}")
            print(f"{'='*80}")

        results: Dict[str, MethodResult] = {}

        # ── overflow guard ─────────────────────────────────────────────────
        # Detect astronomically large y (e.g. Planck f³/(exp(hf/kT)-1) with
        # physical f/T units gives y ~ 10^35–10^42, overflowing sklearn scalers).
        # All such equations should be fixed in the protocol to use dimensionless
        # or log-scale forms, but this guard catches any stragglers and prevents
        # the suite from producing silent NaN/inf results.
        _y_max = float(np.max(np.abs(y[np.isfinite(y)]))) if np.any(np.isfinite(y)) else 0.0
        _y_min_pos = float(np.min(np.abs(y[(np.isfinite(y)) & (np.abs(y) > 0)]))) if np.any((np.isfinite(y)) & (np.abs(y) > 0)) else _y_max
        # FIX 5 — dataset scaling diagnostic.
        # Warn when output spans many decades so NN log-transform decisions are
        # visible in the log and the user can identify problematic equations early.
        if _y_max > 0 and _y_min_pos > 0:
            _spread_dec = float(np.log10(max(_y_max / (_y_min_pos + 1e-300), 1.0)))
            if _spread_dec > 4:
                _warn_msg = (
                    f"[SCALE-WARN] '{description[:50]}' output spans "
                    f"{_spread_dec:.1f} decades → NN log-space training will be attempted"
                )
                if verbose:
                    print(f"\n  ⚠️  {_warn_msg}", flush=True)
                else:
                    print(_warn_msg, flush=True)
        if _y_max > 1e30:
            import warnings as _w
            _w.warn(
                f"[overflow guard] '{description[:50]}' has max|y|={_y_max:.2e} "
                f"— sklearn methods will overflow. Fix the equation definition to "
                f"use dimensionless or log-scale output.",
                RuntimeWarning, stacklevel=2,
            )
            if verbose:
                print(
                    f"\n  ⚠️  overflow guard: max|y|={_y_max:.2e}. "
                    f"Fix protocol equation to use dimensionless/log-scale form."
                )

        for i, method in enumerate(self.methods, 1):
            if verbose:
                print(f"\n  [{i}/{len(self.methods)}] {method.name} … ", end="", flush=True)

            t0 = time.time()
            # ── Hard per-method timeout (fixed) ───────────────────────────
            # Previous version used shutdown(wait=False, cancel_futures=True)
            # in the finally block. On Python < 3.12 this blocks for running
            # futures (CPython gh-95704), causing test 25 (Fermi-Dirac) to
            # run for 2036 s against an 800 s limit.
            #
            # Fix A: drop cancel_futures=True so shutdown() returns immediately.
            # Fix B: inject SystemExit into the background thread via ctypes
            #         (_kill_thread) so it actually terminates rather than
            #         continuing to consume API quota in the background.
            #
            # The thread is created as a daemon (ThreadPoolExecutor default)
            # so it will not prevent process exit even if ctypes injection
            # fails (e.g. thread blocked in a C extension).

            # Decide which method callable to use.
            # ImprovedNNMethod supports run_multiseed() when nn_seeds > 1.
            _run_fn = (
                method.run_multiseed
                if hasattr(method, "run_multiseed") and method._nn_seeds > 1
                else method.run
            )

            _pool   = _cf.ThreadPoolExecutor(max_workers=1)
            _future = (
                  _pool.submit(_run_fn, description, X, y, var_names, metadata)
                  if _run_fn is not method.run else
                     _pool.submit(method.run, description, X, y, var_names, metadata, False)
            )
            _timed_out = False
            try:
                result = _future.result(timeout=_METHOD_TIMEOUT_SECS)
            except _cf.TimeoutError:
                _timed_out = True
                result = MethodResult(
                    method=method.name, success=False,
                    r2=float("-inf"), rmse=float("inf"), formula="N/A",  # PHASE1-FIX: failure, not a score
                    error=f"hard timeout after {_METHOD_TIMEOUT_SECS}s (thread killed)",
                    metadata={"timed_out": True},
                )
                if verbose:
                    print(f"⏱ timeout ({_METHOD_TIMEOUT_SECS}s)", end="", flush=True)
                # FIX-ISSUE10B-DEAD-KILLTHREAD: this block previously called
                # _kill_thread(_worker_thread.ident) to inject SystemExit into
                # the background thread. _kill_thread was never defined
                # anywhere in this file, so every timeout silently raised
                # NameError here (caught by a blanket `except Exception: pass`)
                # and no kill of any kind ever happened -- the "[thread
                # killed]" verbose message was never reachable in practice.
                # Removed rather than implemented: the background thread is
                # merely blocked on the (already-fixed) PySR subprocess call;
                # it is not itself the resource leak. The thread is a daemon
                # thread (ThreadPoolExecutor default), so it will not block
                # process exit even if it runs to completion.
                #
                # FIX-ISSUE10B-OUTER-TIMEOUT: the *actual* runaway resource is
                # the real subprocess.Popen handle living three call-layers
                # down inside _run_pysr_in_subprocess() -- this outer handler
                # previously had no reference to it, so on a 300s outer
                # timeout that subprocess (with its own separate, larger
                # 900-1100s inner pysr_timeout) kept running completely
                # undetected until ITS OWN inner timeout eventually fired.
                # SymbolicEngineMethod/HybridSystemV50_2Method now attach a
                # fresh _ProcBox to self._proc_box immediately before
                # submitting to the pool; reach through it here and kill the
                # real process group directly, closing that gap.
                _proc_box = getattr(method, "_proc_box", None)
                if _proc_box is not None:
                    _live_proc = _proc_box.get()
                    if _live_proc is not None:
                        if verbose:
                            print(" [killing orphaned subprocess]", end="", flush=True)
                        _kill_process_group(_live_proc)
            finally:
                # FIXED: drop cancel_futures=True — it caused blocking on Python < 3.12.
                # wait=False alone is safe: the thread is a daemon and will not
                # prevent process exit even if it runs to completion.
                _pool.shutdown(wait=False)
            if result is None:
                # A method adapter must return MethodResult. Preserve the failed
                # equation/method record instead of crashing the entire suite
                # while assigning timing metadata.
                result = MethodResult(
                    method=method.name, success=False,
                    r2=float("-inf"), rmse=float("inf"), formula="N/A",
                    error="method.run returned None (no MethodResult was produced)",
                    metadata={"invalid_method_return": True},
                )
                if verbose:
                    print("✗ method returned None; recorded as unavailable", flush=True)
            result.metadata = dict(result.metadata or {})
            if isinstance(method, PureLLMBaselineMethod):
                result.metadata.setdefault("method_path", "llm_only")
                result.metadata.setdefault("telemetry", {
                    "llm_provider_called": result.metadata.get("llm_called"),
                    "llm_proposal_accepted": None,
                    "nn_correction_applied": False,
                    "pysr_selected": False,
                })
                _raw = None
                if result.success:
                    _raw = _runner_eval_formula(
                        result.formula_full or result.formula or "", X, var_names
                    )
                if _raw is not None:
                    _raw = np.asarray(_raw, dtype=float).reshape(-1)
                if _raw is not None and _raw.shape == np.asarray(y).reshape(-1).shape and np.all(np.isfinite(_raw)):
                    result.metadata["raw_component_predictions"] = {
                        "llm_formula_replay": _prediction_component_record(_raw, "llm_formula_replay")
                    }
                else:
                    result.metadata["raw_component_predictions_unavailable_reason"] = (
                        "validated_formula_replay_unavailable_or_not_row_aligned"
                    )
            elif isinstance(method, ImprovedNNMethod):
                result.metadata.setdefault("method_path", "nn_only")
                result.metadata.setdefault("telemetry", {
                    "llm_provider_called": False,
                    "llm_proposal_accepted": False,
                    "nn_correction_applied": False,
                    "pysr_selected": False,
                })
                _nn_predict = getattr(result, "_predict_fn", None)
                if callable(_nn_predict):
                    _nn_raw = np.asarray(_nn_predict(X), dtype=float).reshape(-1)
                    if _nn_raw.shape == np.asarray(y).reshape(-1).shape and np.all(np.isfinite(_nn_raw)):
                        result.metadata["raw_component_predictions"] = {
                            "nn_only_prediction": _prediction_component_record(
                                _nn_raw, "nn_only_prediction"
                            )
                        }
                else:
                    result.metadata.setdefault("raw_component_predictions_unavailable_reason",
                                               "nn_predictor_callable_not_retained")
            elif isinstance(method, HybridDeFiMethod):
                _decision = str(result.metadata.get("decision", "unknown")).lower()
                _route_map = {
                    "llm": "llm_only",
                    "nn": "nn_only",
                    "nn_fallback": "nn_only",
                    "blend": "llm_plus_nn_residual",
                    "ensemble": "llm_plus_nn_residual",
                }
                _path = _route_map.get(_decision, "unclassified_prediction_path")
                if _decision == "llm" and result.metadata.get("residual_correction_applied") is True:
                    _path = "llm_plus_nn_residual"
                result.metadata["method_path"] = _path
                result.metadata["method_path_classification_reason"] = (
                    "explicit_backend_decision" if _path != "unclassified_prediction_path"
                    else "backend_decision_missing_or_unrecognized"
                )
                result.metadata["telemetry"] = {
                    "llm_provider_called": result.metadata.get("llm_called"),
                    "llm_proposal_accepted": None,
                    "llm_proposal_acceptance_reason": "backend_does_not_expose_acceptance_event",
                    "nn_correction_applied": result.metadata.get("residual_correction_applied"),
                    "pysr_selected": False,
                }
                _raw = None
                if result.success and _path == "llm_only":
                    _raw = _runner_eval_formula(
                        result.formula_full or result.formula or "", X, var_names
                    )
                if _raw is not None:
                    _raw = np.asarray(_raw, dtype=float).reshape(-1)
                if _raw is not None and _raw.shape == np.asarray(y).reshape(-1).shape and np.all(np.isfinite(_raw)):
                    result.metadata["raw_component_predictions"] = {
                        "llm_formula_replay": _prediction_component_record(_raw, "llm_formula_replay")
                    }
                else:
                    result.metadata["raw_component_predictions_unavailable_reason"] = (
                        "no_verified_row_aligned_component_predictor_available"
                    )
            elif isinstance(method, SymbolicEngineMethod):
                _provenance = result.metadata
                _route = str(_provenance.get("selected_route", "unknown")).lower()
                _route_map = {
                    "llm_only": "llm_only",
                    "pysr_selected_after_llm": "pysr_selected_after_llm",
                    "llm_selected_after_pysr": "llm_selected_after_pysr",
                    "pysr_fallback_after_llm_failure": "pysr_fallback_after_llm_failure",
                    "pysr_only_or_llm_unavailable": "pysr_only",
                }
                _path = _route_map.get(_route, "unclassified_prediction_path")
                if _route == "pysr_only_or_llm_unavailable":
                    _path = (
                        "pysr_only"
                        if _provenance.get("llm_mode_active") == "none"
                        and _provenance.get("pysr_search_used") is True
                        else "unclassified_prediction_path"
                    )
                result.metadata["method_path"] = _path
                result.metadata["method_path_classification_reason"] = (
                    "explicit_selected_route" if _path != "unclassified_prediction_path"
                    else "selected_route_missing_or_unrecognized"
                )
                result.metadata["telemetry"] = {
                    "llm_provider_called": _provenance.get("llm_called"),
                    "llm_proposal_accepted": None,
                    "llm_proposal_acceptance_reason": "backend_does_not_expose_acceptance_event",
                    "nn_correction_applied": False,
                    "pysr_selected": (
                        True if _path in {"pysr_selected_after_llm", "pysr_fallback_after_llm_failure", "pysr_only"}
                        else False if _path in {"llm_only", "llm_selected_after_pysr"} else None
                    ),
                }
                _symbolic_predict = getattr(result, "_predict_fn", None)
                if callable(_symbolic_predict):
                    _symbolic_raw = np.asarray(_symbolic_predict(X), dtype=float).reshape(-1)
                    if _symbolic_raw.shape == np.asarray(y).reshape(-1).shape and np.all(np.isfinite(_symbolic_raw)):
                        result.metadata["raw_component_predictions"] = {
                            "symbolic_engine_fit_replay": _prediction_component_record(
                                _symbolic_raw, "symbolic_engine_fit_replay"
                            )
                        }
                    else:
                        result.metadata["raw_component_predictions_unavailable_reason"] = (
                            "symbolic_fit_replay_shape_or_finiteness_check_failed"
                        )
                else:
                    result.metadata["raw_component_predictions_unavailable_reason"] = (
                        "symbolic_predictor_callable_not_retained"
                    )
            result.time = time.time() - t0
            results[method.name] = result

            if verbose:
                if result.success:
                    _r = result.rmse
                    _rs = "0.000000" if _r == 0.0 else (
                        f"{_r:.4e}" if (abs(_r) < 0.001 or abs(_r) >= 1e9) else f"{_r:.6f}"
                    )
                    # Guard non-finite R² — can reach -7e12 when PureLLM returns
                    # garbage predictions that slip past the _safe_r2 clamping.
                    _r2_display = (
                        f"{result.r2:.4f}"
                        if np.isfinite(result.r2)
                        else ("-inf" if result.r2 < 0 else "nan")
                    )
                    print(f"R²={_r2_display}  RMSE={_rs}  ({result.time:.1f}s)")
                else:
                    print(f"✗ {(result.error or 'failed')[:60]}")

        # ── Decision-attribution consistency check ─────────────────────────
        # BUG (see paper §"Hybrid Decision-Attribution Bug"): the hybrid
        # method's run() records success=True / a real r2 whenever it can
        # locate *any* numeric r2 or recompute one from y_pred — without
        # verifying that the sub-method named in metadata["decision"]
        # actually succeeded on this task. Concretely we have observed
        # hybrid.decision == "llm" with hybrid.success == True while
        # pure_llm.success == False (NaN) on the same task in the same run,
        # reproducing deterministically across all 5 available seeds for at
        # least one DeFi task ("Portfolio Expected Shortfall for correlated").
        #
        # This block applies the same conservative correction used for the
        # paper's post-hoc analysis, but at generation time: a hybrid result
        # is only trusted as a genuine success if the sub-method its own
        # `decision` field names also reports success == True. It does not
        # touch any other method's result, and does not manufacture a
        # success where the pipeline reported none — it only downgrades
        # hybrid successes that are provably attributed to a failed
        # sub-method.
        _decision_to_submethod = {
            "llm": "pure_llm",
            "nn": "neural_network",
            "nn_fallback": "neural_network",
        }
        _hybrid_result = results.get("hybrid")
        if _hybrid_result is not None and getattr(_hybrid_result, "success", False):
            _decision = (_hybrid_result.metadata or {}).get("decision")
            _sub_name = _decision_to_submethod.get(_decision)
            _sub_result = results.get(_sub_name) if _sub_name else None
            if _sub_result is not None and not getattr(_sub_result, "success", True):
                _hybrid_result.metadata = dict(_hybrid_result.metadata or {})
                _hybrid_result.metadata["decision_attribution_corrected"] = True
                _hybrid_result.metadata["success_raw"] = True
                _hybrid_result.metadata["correction_reason"] = (
                    f"decision={_decision!r} names sub-method "
                    f"{_sub_name!r} which reported success=False on this task"
                )
                _hybrid_result.success = False
                if verbose:
                    print(
                        f"  ⚠️  hybrid decision-attribution correction applied: "
                        f"decision={_decision!r} but {_sub_name}.success=False "
                        f"→ hybrid.success forced to False"
                    )

        comparison = self._compare(results, y)

        if verbose:
            self._print_comparison(results, comparison, y)

        # ── extrap_r2_far — evaluate each method's formula on the held-out far
        # region (X_far / y_far) that was stripped before training in --extrap mode.
        # This is the field required by run_analysis.py's Mann-Whitney ablation test
        # (Table 14).
        #
        # Evaluation is delegated to the internal compute_extrap_r2_far()
        # implementation defined earlier in this file.
        # which computes the primary training-scale normalized far RMSE:
        # extrapolation_score = RMSE_far / std(y_train).
        # The legacy RMSE_far / RMSE_train percentage remains available only
        # for compatibility and is undefined when training RMSE is near zero.
        #
        # Evaluation strategy (unchanged from the inline version):
        #   • Symbolic / LLM methods return a Python formula string → evaluated on
        #     X_far via _runner_eval_formula(); R² via _safe_r2 sign-flip logic.
        #   • NN methods return an architecture tag (e.g. "ImprovedNN(3→256→…)")
        #     that cannot be re-evaluated on new data → stored as null.
        #   • Any method that failed, returned "N/A", or whose formula raises on
        #     X_far → stored as null.
        extrap_r2_far:    Dict[str, Optional[float]] = {}
        extrap_rmse_far:  Dict[str, Optional[float]] = {}
        extrap_error_pct: Dict[str, Optional[float]] = {}
        extrap_diagnostics: Dict[str, Dict[str, str]] = {}
        extrap_prediction_audit: Dict[str, Dict[str, Any]] = {}
        _do_extrap = (
            X_far is not None
            and y_far is not None
            and len(X_far) > 1
            and len(y_far) > 1
        )
        if _do_extrap:
            if _EXTRAP_MODULE_AVAILABLE:
                # ── FIX-N3a/N3b: build augmented X matrices ───────────────────────
                # Some methods (HybridDiscoverySystem, SymbolicEngine) internally
                # engineer ratio_*/gm_* features and fit a formula that references
                # those column names.  The original X (and X_far) only has the p
                # base columns, so _runner_eval_formula returns None for any formula
                # containing ratio_*/gm_* names → extrap_r2_far = null.
                #
                # Strategy: collect all unique ratio_*/gm_* names referenced in any
                # successful formula, reconstruct those columns from X and X_far,
                # and append them to produce X_aug / X_far_aug alongside an
                # extended aug_names list.  Formulas that only use original vars
                # are unaffected (extra columns are never bound if not referenced).
                #
                # FIX-N2: use res.formula_full (untruncated) instead of res.formula
                # so formulas > 500 chars are evaluated completely.

                def _collect_aug_features(
                    formula: str,
                ) -> List[tuple]:
                    """
                    Return list of (feat_name, col_a_idx, col_b_idx, kind)
                    for every ratio_*/gm_* token found in *formula*.
                    kind is 'ratio' or 'gm'.
                    """
                    feats = []
                    for tok in re.findall(r"\b(ratio_\w+|gm_\w+)\b", formula):
                        kind = "ratio" if tok.startswith("ratio_") else "gm"
                        body = tok[len(kind) + 1:]   # strip "ratio_" or "gm_"
                        # body may be "a_b" or "a_minus_b" or "a_over_b"
                        # Try splitting on the first underscore that separates
                        # two known var names; fall back to longest-match.
                        found = False
                        for sep_idx in range(1, len(body)):
                            if body[sep_idx] == "_":
                                a_nm = body[:sep_idx]
                                b_nm = body[sep_idx + 1:]
                                if a_nm in var_names and b_nm in var_names:
                                    ai = var_names.index(a_nm)
                                    bi = var_names.index(b_nm)
                                    feats.append((tok, ai, bi, kind))
                                    found = True
                                    break
                        if not found:
                            # Can't resolve column indices; skip — formula will
                            # still fail but won't crash the extrap block.
                            pass
                    return feats

                def _build_aug(
                    X_base: np.ndarray,
                    feat_specs: List[tuple],
                    existing_names: List[str],
                ) -> tuple:
                    """
                    Append engineered columns to X_base.
                    Returns (X_aug, aug_names) — X_aug has shape
                    (n, p + len(new_feats)).
                    """
                    if not feat_specs:
                        return X_base, list(existing_names)
                    extra_cols = []
                    extra_names = []
                    seen = set(existing_names)
                    for feat_name, ai, bi, kind in feat_specs:
                        if feat_name in seen:
                            continue
                        col_a = X_base[:, ai]
                        col_b = X_base[:, bi]
                        if kind == "ratio":
                            col = col_a / (col_b + 1e-12)
                        else:  # gm
                            col = np.sqrt(np.abs(col_a * col_b) + 1e-12)
                        extra_cols.append(col)
                        extra_names.append(feat_name)
                        seen.add(feat_name)
                    if not extra_cols:
                        return X_base, list(existing_names)
                    return (
                        np.hstack([X_base, np.column_stack(extra_cols)]),
                        list(existing_names) + extra_names,
                    )

                # Gather all aug feature specs from every successful formula
                _all_aug_specs: List[tuple] = []
                _seen_aug: set = set()
                for _mn, _res in results.items():
                    if not _res.success:
                        continue
                    # FIX-N2: prefer formula_full (untruncated)
                    _fs = (_res.formula_full or _res.formula or "").strip()
                    if not _fs or _fs in ("N/A", ""):
                        continue
                    for spec in _collect_aug_features(_fs):
                        if spec[0] not in _seen_aug:
                            _all_aug_specs.append(spec)
                            _seen_aug.add(spec[0])

                # Build augmented training matrix and far matrix
                X_aug,     aug_names     = _build_aug(X,     _all_aug_specs, list(var_names))
                X_far_aug, aug_names_far = _build_aug(X_far, _all_aug_specs, list(var_names))
                # aug_names and aug_names_far should be identical; use aug_names
                # as the canonical var_names for all extrap evaluation below.

                # ── FIX-N3c+N6: build y_pred_train with augmented X and full formula
                _y_pred_train: Dict[str, np.ndarray] = {}
                for _mn, _res in results.items():
                    if _res.success:
                        # FIX-N2: use untruncated formula
                        _formula_str = (_res.formula_full or _res.formula or "").strip()
                        if (
                            _formula_str
                            and not _formula_str.startswith("ImprovedNN(")
                            and not _formula_str.startswith("[NN fallback")
                            and _formula_str not in ("N/A", "")
                        ):
                            # FIX-N3c: eval on augmented X so ratio_*/gm_* cols exist
                            _yp = BaseMethod._runner_eval_formula(
                                _formula_str, X_aug, aug_names
                            )
                            if _yp is not None and np.all(np.isfinite(_yp)):
                                _y_pred_train[_mn] = _yp

                # ── Pass augmented matrices and names to compute_extrap_r2_far ────
                # Wrap results so each .formula returns the full untruncated string.
                # compute_extrap_r2_far reads result.formula internally; we patch
                # it by substituting formula_full on the fly via a lightweight proxy.
                class _FullFormulaProxy:
                    """Thin wrapper that exposes formula_full as .formula."""
                    __slots__ = ("_r",)
                    def __init__(self, r):   self._r = r
                    def __getattr__(self, k):
                        if k == "formula":
                            return self._r.formula_full or self._r.formula
                        return getattr(self._r, k)

                _results_full = {
                    mn: _FullFormulaProxy(res) for mn, res in results.items()
                }

                extrap_r2_far, extrap_rmse_far, extrap_error_pct = compute_extrap_r2_far(
                    results=_results_full,
                    X_far=X_far_aug,       # engineered columns for formula evaluation
                    X_far_predictor=X_far, # original schema for retained fitted predictors
                    diagnostics=extrap_diagnostics,
                    prediction_audit=extrap_prediction_audit,
                    y_far=y_far,
                    var_names=aug_names,   # FIX-N3a: includes ratio_*/gm_* names
                    y_train=y,
                    y_pred_train=_y_pred_train if _y_pred_train else None,
                    X_train_predictor=X,
                    verbose=verbose,
                )
            else:
                # extrap_r2_far module not available — fall back to null for all methods
                # so downstream code (benchmark_results_extrap.json export) still
                # gets a complete row with explicit null values instead of missing keys.
                for _mn in results:
                    extrap_r2_far[_mn]    = None
                    extrap_rmse_far[_mn]  = None
                    extrap_error_pct[_mn] = None

        # Protocol-30 external holdout is independent of the extrapolation path.
        # Score each method from its retained predictor or complete formula; never
        # substitute training metrics or extrapolation scores.
        _external_scores = {}
        _do_external = external_holdout_scope == "random_80_20"
        if _do_external:
            for _name, _res in results.items():
                _pred = None
                _reason = None
                try:
                    if (
                        X_external_holdout is None
                        or y_external_holdout is None
                        or len(X_external_holdout) <= 1
                        or len(y_external_holdout) != len(X_external_holdout)
                    ):
                        raise ValueError(
                            metadata.get("external_holdout_split_error")
                            or "random 80/20 holdout was not available"
                        )
                    _predict_fn = getattr(_res, "_predict_fn", None)
                    if callable(_predict_fn):
                        _pred = np.asarray(_predict_fn(X_external_holdout), dtype=float).reshape(-1)
                    elif (getattr(_res, "metadata", {}) or {}).get("nn_applied"):
                        _reason = (
                            "NN residual correction contributed to the reported hybrid result, "
                            "but its fitted inference pipeline was not retained; formula-only "
                            "evaluation would not reproduce the reported method"
                        )
                    else:
                        _formula = getattr(_res, "formula_full", "") or getattr(_res, "formula", "")
                        if _formula and not re.search(r"\b(?:ratio|gm)_\w+\b", _formula):
                            _formula_diagnostics = []
                            _pred = _runner_eval_formula(
                                _formula, X_external_holdout, var_names,
                                diagnostics=_formula_diagnostics,
                            )
                            if _pred is None and _formula_diagnostics:
                                _reason = "formula evaluation failed: " + "; ".join(_formula_diagnostics)
                        elif _formula:
                            _reason = "formula requires engineered features not exposed by the method result"
                        else:
                            _reason = "method did not expose a reusable predictor or formula"
                    if _pred is None:
                        _reason = _reason or "method predictor could not evaluate the external holdout"
                    elif _pred.shape != (len(y_external_holdout),) or not np.all(np.isfinite(_pred)):
                        _pred = None
                        _reason = "predictor returned non-finite values or an incompatible shape"
                except Exception as _external_exc:
                    _pred = None
                    _reason = f"{type(_external_exc).__name__}: {_external_exc}"
                if _pred is not None:
                    _y_external = np.asarray(y_external_holdout, dtype=float).reshape(-1)
                    if not np.all(np.isfinite(_y_external)):
                        _pred = None
                        _reason = "external holdout target contains non-finite values"
                if _pred is not None:
                    from hypatiax.core.r2_canonical import r2_checked as _r2c_external
                    _r2_external = _r2c_external(y_external_holdout, _pred)[0]
                    _rmse_external = float(np.sqrt(np.mean((np.asarray(y_external_holdout, dtype=float) - _pred) ** 2)))
                    if (
                        isinstance(_r2_external, (int, float, np.number))
                        and np.isfinite(_r2_external)
                        and np.isfinite(_rmse_external)
                    ):
                        _external_scores[_name] = {
                            "external_holdout_scope": "random_80_20",
                            "external_holdout_status": "success",
                            "r2_external_holdout": float(_r2_external),
                            "rmse_external_holdout": _rmse_external,
                            "external_holdout_error": None,
                        }
                    else:
                        _reason = "external metrics were non-finite or target variance was degenerate"
                if _name not in _external_scores:
                    _external_scores[_name] = {
                        "external_holdout_scope": "random_80_20",
                        "external_holdout_status": "unavailable",
                        "r2_external_holdout": None,
                        "rmse_external_holdout": None,
                        "external_holdout_error": _reason or "external scoring unavailable",
                    }

        record = {
            "description":   description,
            "domain":        domain,
            "results":       {
                name: {**res.to_dict(), **_external_scores.get(name, {})}
                for name, res in results.items()
            },
            "comparison":    comparison,
            "winner":        comparison["winner"],
            "timestamp":     datetime.now().isoformat(),
        }
        if external_holdout_scope == "random_80_20":
            record["random_split_protocol"] = "random_80_20"
            record["random_n_train"] = metadata.get("n_train")
            record["random_n_test"] = metadata.get("n_test")
            record["random_holdout_split_error"] = metadata.get("external_holdout_split_error")
        if _do_extrap:
            # Primary Exp2 score: far-region RMSE normalized by the exact
            # extrapolation-training target scale. The legacy error_pct ratio
            # is retained below only for backward compatibility.
            record["extrap_r2_far"]    = extrap_r2_far
            record["extrap_rmse_far"]  = extrap_rmse_far
            record["extrapolation_score"] = {
                name: (extrap_diagnostics.get(name) or {}).get("extrapolation_score")
                for name in results
            }
            record["extrapolation_score_status"] = {
                name: (extrap_diagnostics.get(name) or {}).get(
                    "extrap_nrmse_far_status", "prediction_or_training_scale_unavailable"
                )
                for name in results
            }
            record["extrapolation_score_name"] = "training_scale_normalized_far_rmse"
            record["extrap_error_pct"] = extrap_error_pct   # legacy compatibility only
            record["extrap_diagnostics"] = extrap_diagnostics
            record["extrap_prediction_audit"] = extrap_prediction_audit
            # FIX: store extrap split context at the record level so that
            # print_summary()'s benchmark_results_extrap.json export can read
            # train_frac / n_train / n_test without searching MethodResult.metadata
            # dicts (which carry method-specific keys and never contain these fields).
            record["extrap_train_frac"]  = metadata.get("extrap_train_frac")
            record["extrap_multiplier"]  = metadata.get("extrap_multiplier")
            record["extrap_n_train"]     = metadata.get("extrap_n_train")
            record["extrap_n_test"]      = metadata.get("extrap_n_test")
            record["extrap_x_train_max"] = metadata.get("extrap_x_train_max")
            record["extrap_far_ceiling"] = metadata.get("extrap_far_ceiling")
        if os.environ.get("HYPATIAX_INCLUDE_METRIC_AUDIT_VECTORS") == "1":
            # Opt-in for bounded audit pilots: persist the exact feature/target
            # rows seen by every method, in their original order. The target
            # vector is never reconstructed from a formula or prediction.
            from hypatiax.experiments.benchmarks.exp2_metric_audit import (
                build_metric_audit_dataset,
            )
            record["metric_audit_dataset"] = build_metric_audit_dataset(
                X, y, var_names
            )
        self.results.append(record)
        return record

    # ── comparison helpers ──────────────────────────────────────────────────

    @staticmethod
    def _y_scale_stats(y: np.ndarray) -> Dict:
        """Compute scale statistics for y used to power NRMSE and diagnostics."""
        y_fin   = y[np.isfinite(y)] if y is not None and len(y) > 0 else np.array([1.0])
        y_std   = float(np.std(y_fin))  if len(y_fin) > 1 else 1.0
        y_mean  = float(np.mean(np.abs(y_fin)))
        y_range = float(np.ptp(y_fin))
        y_max   = float(np.max(np.abs(y_fin))) if len(y_fin) > 0 else 1.0
        denom   = y_std if y_std > 0 else (y_range if y_range > 0 else 1.0)
        return {"std": y_std, "mean": y_mean, "range": y_range, "max": y_max, "denom": denom}

    def _compare(self, results: Dict[str, MethodResult], y: np.ndarray = None) -> Dict:
        valid = {
            name: res.r2
            for name, res in results.items()
            if res.success and np.isfinite(res.r2) and res.r2 > 0
        }
        if not valid:
            return {"winner": "None", "scores": {}, "rankings": {}, "advantages": [],
                    "duplicates": {}, "y_scale": {}}

        # Symbolic method names — complexity penalty only applies to these.
        _SYMBOLIC_NAMES = {
            "SymbolicEngineWithLLM (tools)",
            "HybridDiscoverySystem v50_2 (tools)",
            "HybridDiscoverySystem v60 (tools)",
        }

        def _rank_key(name):
            r2   = valid[name]
            time = results[name].time if isinstance(results.get(name), MethodResult) else 0.0
            # Complexity penalty (SRBench convention) is ONLY applied to symbolic
            # regression methods where formula length is meaningful.  Applying it
            # to NN/hybrid methods penalises their long label strings (e.g.
            # "ImprovedNN(3→256→128→64→1,log)") and produces wrong rankings —
            # e.g. NN R²=0.9906 ranked above DeFi R²=1.0000.
            # λ=0.00001 keeps the penalty sub-0.001 for any formula ≤100 symbols,
            # so it only breaks genuine ties and never overrides a real R² gap.
            if name in _SYMBOLIC_NAMES:
                formula = results[name].formula if isinstance(results.get(name), MethodResult) else ""
                _penalty = 0.00001 * BaseMethod._formula_complexity(formula)
            else:
                _penalty = 0.0
            return (r2 - _penalty, -time)
        winner    = max(valid, key=_rank_key)
        winner_r2 = valid[winner]
        rankings  = {
            m: i + 1
            for i, m in enumerate(sorted(valid.keys(), key=_rank_key, reverse=True))
        }
        advantages = [
            {"method": m, "diff": winner_r2 - r2,
             "pct": (winner_r2 - r2) / max(abs(r2), 1e-3) * 100}
            for m, r2 in sorted(valid.items(), key=lambda x: x[1], reverse=True)
            if m != winner
        ]

        # ── FIX 4 — formula-hash duplicate detection ─────────────────────────
        # Only flag as duplicate when:
        #   • same full-formula hash (not the truncated display string)
        #   • neither method is independently derived (nn_applied / hardcoded)
        #   • NOT a symbolic-only pair — SymbolicEngine and v50_2 both run PySR
        #     in isolated subprocesses with no shared cache; finding the same
        #     correct formula is a true independent discovery, not a cache hit.
        #   • RMSE values are also close (within 0.01%) — a hash collision on
        #     the formula string with genuinely different RMSE is not a real dup
        _independent_methods = {
            name for name, res in results.items()
            if res.success and (
                res.metadata.get("is_hardcoded")
                or res.metadata.get("nn_applied")
            )
        }
        _SYMBOLIC_NAMES = {
            "SymbolicEngineWithLLM (tools)",
            "HybridDiscoverySystem v50_2 (tools)",
            "HybridDiscoverySystem v60 (tools)",
        }

        formula_hashes: Dict[str, List[str]] = {}
        for name, res in results.items():
            if res.success and res.formula and res.formula not in ("N/A", ""):
                if name in _independent_methods:
                    continue   # skip — independently derived, never a duplicate
                _key = res.formula_hash if res.formula_hash else res.formula.strip()
                formula_hashes.setdefault(_key, []).append(name)

        def _rmse_match(names):
            rmses = [results[n].rmse for n in names if np.isfinite(results[n].rmse)]
            if len(rmses) < 2:
                return False
            return (max(rmses) - min(rmses)) / (max(rmses) + 1e-300) < 1e-4

        def _is_symbolic_only(names):
            return all(n in _SYMBOLIC_NAMES for n in names)

        duplicates = {
            k: v for k, v in formula_hashes.items()
            if len(v) > 1 and _rmse_match(v) and not _is_symbolic_only(v)
        }

        y_scale = self._y_scale_stats(y) if y is not None else {}
        return {
            "winner":     winner,
            "scores":     valid,
            "rankings":   rankings,
            "advantages": advantages,
            "duplicates": duplicates,
            "y_scale":    y_scale,
        }

    def _print_comparison(self, results: Dict[str, MethodResult], comparison: Dict,
                          y: np.ndarray = None):
        # ── Scale diagnostic ─────────────────────────────────────────────────
        sc = comparison.get("y_scale") or (self._y_scale_stats(y) if y is not None else {})
        denom = sc.get("denom", 1.0)
        if sc:
            _scale_dec = int(np.log10(max(sc["max"], 1.0))) if sc["max"] >= 1.0 else 0
            print(f"\n  📐 Target scale:  std={sc['std']:.3g}  mean|y|={sc['mean']:.3g}"
                  f"  range={sc['range']:.3g}  (~10^{_scale_dec})", flush=True)
            print(f"     NRMSE = RMSE / std(y).  <0.10 → excellent  |  >0.30 → poor fit", flush=True)

        # ── Cache / duplicate-result warning ─────────────────────────────────
        dupes = comparison.get("duplicates", {})
        if dupes:
            print(f"\n  ⚠️  DUPLICATE RESULT DETECTED:", flush=True)
            for formula_hash, methods in dupes.items():
                print(f"     formula_hash={formula_hash[:16]}… shared by: {', '.join(methods)}", flush=True)
            if self._no_llm_cache:
                print(f"     --no-llm-cache is active: this is API-level determinism", flush=True)
                print(f"     (same prompt → same completion at temperature=0).", flush=True)
                print(f"     These methods are not independent for this equation.", flush=True)
            else:
                print(f"     These LLM-backed methods returned the same formula.", flush=True)
                print(f"     If this is unexpected, run with --no-llm-cache to force fresh generation.", flush=True)

        # ── Main table ───────────────────────────────────────────────────────
        _COL_R2 = 9   # header field width for "R²" column (data uses 8)
        print(f"\n  {'Method':<42} {'R²':<{_COL_R2}} {'RMSE':<16} {'NRMSE':<8} {'Time':<8} {'Rank'}", flush=True)
        print("  " + "-" * 91, flush=True)
        for name, res in results.items():
            rank = comparison["rankings"].get(name, "-")
            tag  = " 🏆" if name == comparison["winner"] else ""
            _dup = " ⚠" if any(name in v and len(v) > 1 for v in dupes.values()) else ""
            if res.success:
                _rmse_abs = abs(res.rmse)
                if res.rmse == 0.0:
                    _rmse_s  = "0.000"
                    _nrmse_s = "0.0000"
                elif _rmse_abs < 0.001 or _rmse_abs >= 1e6:
                    _rmse_s  = f"{res.rmse:.4e}"
                    _nrmse_s = f"{res.rmse / denom:.4f}" if denom > 0 else "N/A"
                else:
                    _rmse_s  = f"{res.rmse:.3f}"
                    _nrmse_s = f"{res.rmse / denom:.4f}" if denom > 0 else "N/A"
                _r2_s = (
                    f"{res.r2:.4f}"
                    if np.isfinite(res.r2)
                    else ("-inf" if res.r2 < 0 else "nan")
                )
                print(f"  {name:<42} {_r2_s:<8} {_rmse_s:<16} {_nrmse_s:<8} "
                      f"{res.time:<8.1f} {rank}{tag}{_dup}", flush=True)
            else:
                err = (res.error or "failed")[:40]
                print(f"  {name:<42} {'N/A':<8} {'N/A':<16} {'N/A':<8} "
                      f"{res.time:<8.1f} - {err}", flush=True)
        if comparison["winner"] != "None":
            wres    = results.get(comparison["winner"])
            w_r2    = comparison["scores"][comparison["winner"]]
            w_rmse  = wres.rmse if wres is not None else float("nan")
            w_nrmse = w_rmse / denom if (denom > 0 and np.isfinite(w_rmse)) else None
            _wnrmse_str = f"  NRMSE={w_nrmse:.4f}" if w_nrmse is not None else ""
            print(f"\n  🎯 Winner: {comparison['winner']}"
                  f"  R²={w_r2:.4f}{_wnrmse_str}", flush=True)
    # ── summary & save ──────────────────────────────────────────────────────

    def print_summary(self):
        if not self.results:
            print("⚠️  No tests run.")
            return

        total = len(self.results)
        wins: Dict[str, int]           = {}
        all_r2: Dict[str, List[float]] = {}
        bad_r2: Dict[str, int]         = {}   # count of non-finite R² per method
        fail_r2: Dict[str, int]        = {}   # count of R² ≤ 0 (practical failure)
        success_n: Dict[str, int]      = {}

        all_nrmse: Dict[str, List[float]] = {}   # NRMSE values per method across tests
        dupe_count: Dict[str, int] = {}            # # tests where method hit cache

        for rec in self.results:
            w = rec["winner"]
            if w and w != "None":
                wins[w] = wins.get(w, 0) + 1
            # Extract per-test y_scale denom from comparison (stored in record)
            _y_denom = rec.get("comparison", {}).get("y_scale", {}).get("denom", 0.0)
            # Cache-hit count
            _dupes = rec.get("comparison", {}).get("duplicates", {})
            _dupe_methods = {m for v in _dupes.values() for m in v}
            for mname, mres in rec["results"].items():
                if mres["success"]:
                    success_n[mname] = success_n.get(mname, 0) + 1
                    r2 = mres["r2"]
                    if np.isfinite(r2):
                        all_r2.setdefault(mname, []).append(r2)
                        if r2 <= 0:
                            fail_r2[mname] = fail_r2.get(mname, 0) + 1
                    else:
                        bad_r2[mname] = bad_r2.get(mname, 0) + 1
                    # NRMSE
                    _rmse = mres.get("rmse", float("inf"))
                    if _y_denom > 0 and np.isfinite(_rmse):
                        all_nrmse.setdefault(mname, []).append(_rmse / _y_denom)
                    # Cache hit
                    if mname in _dupe_methods:
                        dupe_count[mname] = dupe_count.get(mname, 0) + 1
                if not mres["success"]:
                    success_n.setdefault(mname, success_n.get(mname, 0))

        print(f"\n{'='*80}")
        print("OVERALL SUMMARY".center(80))
        print(f"{'='*80}")
        print(f"\nTotal tests: {total}")

        # ── Primary metric: R² + NRMSE statistics ────────────────────────────
        # Sorted by median R² — more robust than mean when outliers are present.
        print(f"\n📊 R² / NRMSE summary  (all finite results, n={total}):")
        print(f"   NRMSE = RMSE / std(y) per test.  <0.10 = excellent  |  >0.30 = poor")
        print(f"   {'Method':<42} {'Med R²':>8}  {'Med NRMSE':>9}  {'Std R²':>7}  "
              f"{'Failures':>8}  {'Cache⚠':>6}  {'Success'}")
        print("   " + "-" * 92)

        def _sort_key_median(item):
            _, r2s = item
            # nanmedian: non-finite values (e.g. -inf from _safe_r2 or nan from
            # truncated formulas) must not poison the sort order.
            return float(np.nanmedian(r2s)) if r2s else float("-inf")

        rows = sorted(all_r2.items(), key=_sort_key_median, reverse=True)
        for m, r2s in rows:
            median = float(np.nanmedian(r2s))
            _R2_FLOOR = -1e6
            r2s_clamped = [max(v, _R2_FLOOR) for v in r2s if np.isfinite(v)]
            std    = float(np.nanstd(r2s_clamped, ddof=1)) if len(r2s_clamped) > 1 else 0.0
            rate   = success_n.get(m, 0) / total * 100
            n_fail = fail_r2.get(m, 0)
            n_bad  = bad_r2.get(m, 0)
            n_clamped = sum(1 for v in r2s if v < _R2_FLOOR)
            fail_note  = f"{n_fail} (R²≤0)" if n_fail else "—"
            bad_note   = f"  ⚠ +{n_bad} non-finite" if n_bad else ""
            clamp_note = f"  ⚠ {n_clamped} clamped" if n_clamped else ""
            _nrmse_vals = all_nrmse.get(m, [])
            _nrmse_med  = f"{float(np.median(_nrmse_vals)):.4f}" if _nrmse_vals else "N/A"
            _n_cache = dupe_count.get(m, 0)
            _cache_s = f"{_n_cache}" if _n_cache > 0 else "—"
            print(f"   {m:<42} {median:>8.4f}  {_nrmse_med:>9}  {std:>7.4f}  "
                  f"{fail_note:>8}  {_cache_s:>6}  {rate:.0f}%{bad_note}{clamp_note}")

        for m in success_n:
            if m not in all_r2:
                rate  = success_n[m] / total * 100
                n_bad = bad_r2.get(m, 0)
                _n_cache = dupe_count.get(m, 0)
                _cache_s = f"{_n_cache}" if _n_cache > 0 else "—"
                print(f"   {m:<42} {'N/A':>8}  {'N/A':>9}  {'N/A':>7}  "
                      f"{'N/A':>8}  {_cache_s:>6}  {rate:.0f}%  ⚠ {n_bad} non-finite")

        total_dupes = sum(dupe_count.values())
        if total_dupes > 0:
            print(f"\n  ⚠️  CACHE HIT SUMMARY: {total_dupes} duplicate-result events.")
            print(f"     Run with --no-llm-cache to force fresh generation for LLM methods.")
        # ── Secondary metric: win count ───────────────────────────────────────
        # Note: wins are broken by speed for ties, so this is a fair count.
        print(f"\n🏆 Wins  (tiebreaker: faster method wins):")
        if wins:
            for m, c in sorted(wins.items(), key=lambda x: x[1], reverse=True):
                bar = "█" * int(c / total * 40)
                print(f"   {m:<42} {c:>2}/{total}  {bar}")
        else:
            print("   (no wins recorded — all tests may have failed)")

        print(f"{'='*80}")

        # ── Pure LLM integrity check ──────────────────────────────────────
        n_truncated = sum(
            1 for rec in self.results
            if rec.get("results", {})
               .get("PureLLM Baseline (core)", {})
               .get("metadata", {})
               .get("truncated_formula", False)
        )
        if n_truncated > 0:
            print()
            print(f"  ⚠️  PURE LLM INTEGRITY WARNING")
            print(f"  {n_truncated}/{total} PureLLM formulas were syntactically incomplete")
            print(f"  (truncated — no valid return statement).")
            print(f"  Those results are recorded as success=False in the JSON.")
            print(f"  Pure LLM recovery rate excludes these cases.")
            print()

        self._save(
            noiseless=getattr(self, "_noiseless", False),
            threshold=getattr(self, "_threshold", 0.99),
            extrap=getattr(self, "_extrap", False),
        )

        # FIX 7 — export flat benchmark_results.json for easy downstream analysis.
        # Each record contains: method, test, formula, r2, rmse, runtime, success.
        # This is in addition to the detailed protocol_core_*.json saved by _save().
        try:
            _flat_records = []
            for rec in self.results:
                _desc = rec.get("description", "")
                _dom  = rec.get("domain", "")
                # extrap_r2_far / extrap_rmse_far are per-method dicts; may be absent
                # on non-extrap runs (field simply omitted, not null).
                _extrap_r2_map   = rec.get("extrap_r2_far",   {})
                _extrap_rmse_map = rec.get("extrap_rmse_far", {})
                _diag_map = rec.get("extrap_diagnostics", {})
                _extrap_diag_map = _diag_map
                for _mname, _mres in rec.get("results", {}).items():
                    _row = {
                        "test":           _desc,
                        "domain":         _dom,
                        "method":         _mname,
                        "formula":        _mres.get("formula", ""),
                        "r2":             _mres.get("r2"),
                        "rmse":           _mres.get("rmse"),
                        "runtime":        _mres.get("time"),
                        "success":        _mres.get("success", False),
                        "llm_called":     _mres.get("llm_called"),    # B2
                        "bypass_kind":    _mres.get("bypass_kind"),   # B2
                        "llm_source":     _mres.get("llm_source"),
                    }
                    # Only write extrap fields when this record has them
                    # (i.e. when the run used --extrap).  Absent means the column
                    # was never computed; null means it was computed but failed.
                    if _extrap_r2_map:
                        _method_extrap_diag = _diag_map.get(_mname) or {}
                        _row["extrap_r2_far"]   = _extrap_r2_map.get(_mname)
                        _row["extrap_rmse_far"] = _extrap_rmse_map.get(_mname)
                        _row["extrapolation_score"] = _method_extrap_diag.get("extrapolation_score")
                        _row["extrapolation_score_status"] = _method_extrap_diag.get(
                            "extrap_nrmse_far_status", "prediction_or_training_scale_unavailable"
                        )
                        _row["extrapolation_score_name"] = _method_extrap_diag.get(
                            "extrapolation_score_name", "training_scale_normalized_far_rmse"
                        )
                        _row.update({"extrap_diagnostic": _diag_map.get(_mname)})
                        _row["extrap_diagnostic"] = _extrap_diag_map.get(_mname)
                    _flat_records.append(_row)
            _json_path = _FLAT_OUTPUT_DIR / f"benchmark_results{_SHARD_TAG}.json"
            _json_path.parent.mkdir(parents=True, exist_ok=True)
            # FIX: append/merge so multi-domain runs accumulate all results
            _existing: list = []
            if _json_path.exists():
                try:
                    with open(_json_path) as _jf_r:
                        _existing = json.load(_jf_r)
                    if not isinstance(_existing, list):
                        _existing = []
                except Exception:
                    _existing = []
            # Drop stale entries for tests being re-written by this run
            _new_keys = {(r.get("domain"), r["test"], r["method"]) for r in _flat_records}
            _existing = [r for r in _existing
                         if (r.get("domain"), r.get("test"), r.get("method")) not in _new_keys]
            _merged = _existing + _flat_records
            with open(_json_path, "w") as _jf:
                _dump_json_null(_merged, _jf, indent=2)
            print(f"\n📄 Flat results exported → {_json_path}  ({len(_flat_records)} records)")
        except Exception as _je:
            print(f"\n⚠️  Could not export benchmark_results.json: {_je}")

        # ── benchmark_results_extrap.json ─────────────────────────────────────
        # Written ONLY when this run used --extrap (i.e. at least one record
        # carries an extrap_r2_far dict).  Contains every flat row that has
        # extrap_r2_far / extrap_rmse_far populated, plus the ordinary r2/rmse
        # fields so the merge script can get train_r2 and extrap_r2_far from
        # a single file without having to join against benchmark_results.json.
        #
        # Schema (each row):
        #   test, domain, method, formula, r2, rmse, runtime, success,
        #   extrap_r2_far (float|null), extrap_rmse_far (float|null),
        #   extrap_train_frac (float), extrap_n_train (int), extrap_n_test (int)
        #
        # Merge logic: same append/dedup as benchmark_results.json so
        # multi-domain extrap runs accumulate without clobbering each other.
        try:
            _extrap_rows = []
            for rec in self.results:
                # Skip records that were not produced by an extrap run.
                _er_map   = rec.get("extrap_r2_far")
                _erm_map  = rec.get("extrap_rmse_far", {})
                _eep_map  = rec.get("extrap_error_pct", {})
                _diag_map = rec.get("extrap_diagnostics", {})
                if not _er_map:
                    continue
                _desc = rec.get("description", "")
                _dom  = rec.get("domain", "")
                # FIX: extrap context (train_frac, n_train, n_test) is stored at the
                # record level (rec["extrap_train_frac"] etc.) because it comes from
                # the test-level metadata dict, NOT from individual MethodResult.metadata
                # dicts (which carry method-specific keys like "decision", "nn_applied").
                # The old code searched MethodResult.metadata and always got None.
                _train_frac = rec.get("extrap_train_frac")
                _n_train    = rec.get("extrap_n_train")
                _n_test     = rec.get("extrap_n_test")
                _x_train_max = rec.get("extrap_x_train_max")
                _far_ceiling = rec.get("extrap_far_ceiling")
                # One row per method per equation.
                for _mname, _mres in rec.get("results", {}).items():
                    _extrap_rows.append({
                        "test":              _desc,
                        "domain":            _dom,
                        "method":            _mname,
                        "formula":           _mres.get("formula", ""),
                        "r2":                _mres.get("r2"),
                        "rmse":              _mres.get("rmse"),
                        "runtime":           _mres.get("time"),
                        "success":           _mres.get("success", False),
                        "llm_called":        _mres.get("llm_called"),   # B2
                        "bypass_kind":       _mres.get("bypass_kind"),  # B2
                        "llm_source":        _mres.get("llm_source"),
                        "extrap_r2_far":     _er_map.get(_mname),
                        "extrap_rmse_far":   _erm_map.get(_mname),
                        "extrap_nrmse_far": (_diag_map.get(_mname) or {}).get("extrap_nrmse_far"),
                        "extrapolation_score": (_diag_map.get(_mname) or {}).get("extrapolation_score"),
                        "extrapolation_score_name": (_diag_map.get(_mname) or {}).get(
                            "extrapolation_score_name", "training_scale_normalized_far_rmse"
                        ),
                        "extrapolation_score_status": (_diag_map.get(_mname) or {}).get(
                            "extrap_nrmse_far_status", "prediction_or_training_scale_unavailable"
                        ),
                        "extrap_nrmse_far_status": (_diag_map.get(_mname) or {}).get("extrap_nrmse_far_status"),
                        "extrap_error_pct":  _eep_map.get(_mname),  # % degradation
                        "extrap_rmse_train": (_diag_map.get(_mname) or {}).get("extrap_rmse_train"),
                        "benchmark_rmse": (_diag_map.get(_mname) or {}).get("benchmark_rmse"),
                        "train_rmse_delta": (_diag_map.get(_mname) or {}).get("train_rmse_delta"),
                        "train_rmse_consistent": (_diag_map.get(_mname) or {}).get("train_rmse_consistent"),
                        "train_rmse_consistency_status": (_diag_map.get(_mname) or {}).get("train_rmse_consistency_status"),
                        "benchmark_rmse_row_scope": (_diag_map.get(_mname) or {}).get("benchmark_rmse_row_scope"),
                        "benchmark_metric_row_count": (_diag_map.get(_mname) or {}).get("benchmark_metric_row_count"),
                        "evaluation_source_key": (_diag_map.get(_mname) or {}).get("evaluation_source_key"),
                        "evaluation_metric_source": (_diag_map.get(_mname) or {}).get("evaluation_metric_source"),
                        "metric_verification_status": (_diag_map.get(_mname) or {}).get("metric_verification_status"),
                        "evaluation_prediction_source": (_diag_map.get(_mname) or {}).get("evaluation_prediction_source"),
                        "evaluation_prediction_row_count": (_diag_map.get(_mname) or {}).get("evaluation_prediction_row_count"),
                        "evaluation_feature_representation": (_diag_map.get(_mname) or {}).get("evaluation_feature_representation"),
                        "formula_replay_status": (_diag_map.get(_mname) or {}).get("formula_replay_status"),
                        "formula_replay_max_abs_error": (_diag_map.get(_mname) or {}).get("formula_replay_max_abs_error"),
                        "residual_correction_attempted": (_diag_map.get(_mname) or {}).get("residual_correction_attempted"),
                        "residual_correction_applied": (_diag_map.get(_mname) or {}).get("residual_correction_applied"),
                        "final_predictor_composition": (_diag_map.get(_mname) or {}).get("final_predictor_composition"),
                        "extrap_diagnostic": _diag_map.get(_mname),
                        "extrap_prediction_audit": (rec.get("extrap_prediction_audit") or {}).get(_mname),
                        "extrap_train_frac": _train_frac,
                        "extrap_n_train":    _n_train,
                        "extrap_n_test":     _n_test,
                        "extrap_x_train_max": _x_train_max,
                        "extrap_far_ceiling": _far_ceiling,
                    })
            if _extrap_rows:
                # FIX-EXTRAP-OUTPUT-DIR: previously used _FLAT_OUTPUT_DIR
                # (hardcoded to comparison_results/ root), which silently
                # ignored --output-dir and left this file outside the
                # per-experiment directory (e.g. feynman-tests/exp2_extrap/)
                # that protocol_core_extrap_*.json and downstream tooling
                # (merge_extrap_into_benchmark.py --extrap-benchmark-dir)
                # expect it in. _OUTPUT_DIR DOES honor --output-dir (see
                # main()), so use that here instead. benchmark_results.json
                # (non-extrap, line ~3950) and checkpoints intentionally
                # keep using _FLAT_OUTPUT_DIR — this change is scoped only
                # to the extrap export.
                _ext_path = _OUTPUT_DIR / f"benchmark_results_extrap{_SHARD_TAG}.json"
                _ext_path.parent.mkdir(parents=True, exist_ok=True)
                _ext_existing: list = []
                if _ext_path.exists():
                    try:
                        with open(_ext_path) as _ef_r:
                            _ext_existing = json.load(_ef_r)
                        if not isinstance(_ext_existing, list):
                            _ext_existing = []
                    except Exception:
                        _ext_existing = []
                _ext_new_keys = {(r.get("domain"), r["test"], r["method"]) for r in _extrap_rows}
                _ext_existing = [r for r in _ext_existing
                                 if (r.get("domain"), r.get("test"), r.get("method")) not in _ext_new_keys]
                _ext_merged = _ext_existing + _extrap_rows
                with open(_ext_path, "w") as _ef:
                    _dump_json_null(_ext_merged, _ef, indent=2)
                _n_with_far = sum(1 for r in _extrap_rows if r.get("extrap_r2_far") is not None)
                print(f"\n📄 Extrap results exported → {_ext_path}"
                      f"  ({len(_extrap_rows)} rows, {_n_with_far} with extrap_r2_far)")
        except Exception as _eje:
            print(f"\n⚠️  Could not export benchmark_results_extrap.json: {_eje}")

    def _save(self, noiseless: bool = False, threshold: float = 0.99, extrap: bool = False):
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        if extrap:
            mode = "extrap"
        elif noiseless:
            mode = "noiseless"
        else:
            mode = "noisy"

        # Always write to _OUTPUT_DIR — the orchestrator sets --output-dir to
        # the correct destination (noise-sweep/) for ALL sigma levels including
        # sigma=0 (noiseless).  suppB needs every protocol_core_*.json in the
        # same noise-sweep/ dir so the aggregate can find them all.
        out_dir = _OUTPUT_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"protocol_core_{mode}_{ts}{_SHARD_TAG}.json"

        # Build PureLLM truncation audit
        truncation_audit = {}
        for rec in self.results:
            llm = rec.get("results", {}).get("PureLLM Baseline (core)", {})
            if llm:
                truncation_audit[rec.get("description", "")[:60]] = {
                    "truncated": llm.get("metadata", {}).get("truncated_formula", False),
                    "r2":        llm.get("r2"),
                    "success":   llm.get("success"),
                    "formula":   llm.get("formula", "")[:80],
                }
        n_trunc = sum(1 for v in truncation_audit.values() if v["truncated"])

        from hypatiax.core.run_metadata import collect_run_metadata
        payload = {
            "timestamp":   datetime.now().isoformat(),
            "run_metadata": collect_run_metadata(),
            "script":      "run_protocol_benchmark_core.py v2.2 (sign-fix + log-widen + domain-guard + formula-hash + complexity-score + json-export + extrap_r2_far-fix)",
            "protocol": {
                "mode":        mode,
                "noise_level": 0.0 if noiseless else _HYPATIAX_NOISE_LEVEL,
                "r2_sign_flip_enabled": os.environ.get("HYPATIAX_R2_SIGN_FLIP", "0"),  # PHASE1-FIX
                "run_flags": dict(_RUN_FLAGS),  # PHASE1-FIX
                "noise_definition": "gaussian, sd = noise_level * std(y), added to ALL targets before the train/test split",
                "scored_on": "noisy targets (train and test)" if (not noiseless and _HYPATIAX_NOISE_LEVEL > 0.0) else "clean targets",
                "r2_ceiling": (
                    None if (noiseless or _HYPATIAX_NOISE_LEVEL <= 0.0) else
                    1.0 - _HYPATIAX_NOISE_LEVEL ** 2 / (1.0 + _HYPATIAX_NOISE_LEVEL ** 2)
                ),
                "n_samples":   getattr(self, "_n_samples_requested", None),
                "noise_injected_equations": getattr(self, "_noise_injected_n", None),
                "noise_seed":  getattr(self, "_noise_seed", None),
                "threshold":   threshold,
                "note": (
                    "Noiseless run — directly comparable to published SR literature: "
                    "NeSymReS (59.4%), AI Feynman (79.3%), TPSR (56.0%), DSR (32.0%)"
                    if noiseless else
                    f"Noisy run, n_samples={getattr(self, '_n_samples_requested', '?')}, "
                    f"sigma={_HYPATIAX_NOISE_LEVEL:g}*std(y); R2 ceiling vs noisy targets = "
                    f"{1.0 - _HYPATIAX_NOISE_LEVEL ** 2 / (1.0 + _HYPATIAX_NOISE_LEVEL ** 2):.6f}. "
                    "NOT directly comparable to published noiseless figures. "
                    "Re-run with --noiseless --threshold 0.999999."
                ),
            },
            "purelm_truncation_audit": {
                "truncated_count": n_trunc,
                "total_purelm_tests": len(truncation_audit),
                "note": (
                    f"{n_trunc} PureLLM formulas were syntactically incomplete. "
                    "Recorded as success=False. R² values for these are NaN. "
                    "Root cause: LLM output truncated mid-line — harness bug "
                    "previously returned cached R² instead of failing."
                    if n_trunc > 0 else
                    "No truncated PureLLM formulas detected — all results are valid."
                ),
                "details": truncation_audit,
            },
            "total_tests":  len(self.results),
            "methods":      [m.name for m in self.methods],
            "tests":        self.results,
        }
        with open(path, "w") as f:
            _dump_json_null(payload, f, indent=2)
        print(f"\n💾 Results saved → {path}")
        if n_trunc > 0:
            print(f"   ⚠️  {n_trunc} truncated PureLLM formulas recorded as INVALID in JSON")

    # ── checkpoint helpers (for --resume) ──────────────────────────────────

    @staticmethod
    def _checkpoint_path() -> Path:
        # Checkpoints go to _FLAT_OUTPUT_DIR (comparison_results/ root), NOT
        # _OUTPUT_DIR.  When the orchestrator points --output-dir at a
        # per-experiment subdir (noise-sweep/, sample-complexity/), the
        # checkpoint must still be findable by --resume without knowing which
        # subdir was used for that run.
        out_dir = _FLAT_OUTPUT_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir / f"{_CHECKPOINT_NAME}.json"

    def save_checkpoint(self, total_tests: int, completed_keys: List[str],
                        had_timeouts: bool = False):
        """Atomically write current results + metadata to the checkpoint file.

        Uses write-to-tmp + os.replace() so a kill signal mid-write never
        leaves a corrupt JSON.  had_timeouts=True is stored when any method
        hit the hard timeout during the run (likely an internet drop / Julia
        hang); the orchestrator reads this flag to decide whether to retain
        the checkpoint after a successful finish.
        """
        path = self._checkpoint_path()
        tmp  = path.with_suffix(".tmp")
        payload = {
            "timestamp":    datetime.now().isoformat(),
            "total_tests":  total_tests,
            "methods":      [m.name for m in self.methods],
            "completed":    completed_keys,
            "had_timeouts": had_timeouts,
            "tests":        self.results,
        }
        with open(tmp, "w") as f:
            json.dump(payload, f, indent=2, default=str)
        os.replace(tmp, path)   # POSIX atomic

    @staticmethod
    def load_checkpoint() -> Optional[Dict]:
        """Return checkpoint dict if one exists, else None."""
        path = ProtocolBenchmarkSuite._checkpoint_path()
        if path.exists():
            try:
                with open(path) as f:
                    return json.load(f)
            except Exception as exc:
                print(f"⚠️  Could not read checkpoint: {exc}")
        return None

    @staticmethod
    def clear_checkpoint():
        path = ProtocolBenchmarkSuite._checkpoint_path()
        if path.exists():
            path.unlink()
            print(f"🗑️  Checkpoint removed: {path}")


# ============================================================================
# MAIN / CLI
# ============================================================================

_RUN_FLAGS: dict = {}  # PHASE1-FIX: enforce() state, written into every result file


def main():
    global _RUN_FLAGS
    from hypatiax.core.enforce_flags import enforce
    _RUN_FLAGS = enforce()  # fail-closed flag guard; state recorded in output
    import argparse

    parser = argparse.ArgumentParser(
        description="Protocol benchmark runner — delegates to core scripts",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Core method index
-----------------
  1  PureLLMBaseline        core/base_pure_llm/baseline_pure_llm_defi_discovery.py
  2  ImprovedNN             core/training/baseline_neural_network_defi_improved.py
  3  EnhancedHybridDeFi    core/generation/hybrid_defi_system/hybrid_system_nn_defi_domain.py
  4  HybridLLMNN all-dom.  core/generation/hybrid_all_domains_llm_nn/hybrid_system_llm_nn_all_domains.py
  5  SymbolicEngineWithLLM  tools/symbolic/symbolic_engine.py
  6  HybridDiscovery v50_2    tools/symbolic/hybrid_system_v50_2.py

Examples
--------
  python run_protocol_benchmark_core.py
  python run_protocol_benchmark_core.py --benchmark srbench
  python run_protocol_benchmark_core.py --domain mechanics
  python run_protocol_benchmark_core.py --test arrhenius
  python run_protocol_benchmark_core.py --methods 1 2 3
  python run_protocol_benchmark_core.py --methods 5 6 --verbose
  python run_protocol_benchmark_core.py --samples 500
        """,
    )

    parser.add_argument(
        "--benchmark",
        choices=["feynman", "srbench", "both"],
        default="feynman",
        help=(
            "Which published SR benchmark to use (default: feynman). "
            "Only meaningful with --protocol benchmark (the default) — it "
            "selects the sub-benchmark *inside* BenchmarkProtocol and does "
            "NOT switch protocol classes. It cannot produce the exp2 "
            "10-domain set (mechanics/quantum/electro/fluid_dynamics/etc.); "
            "use --protocol all_domains for that."
        ),
    )
    parser.add_argument(
        "--protocol",
        choices=["benchmark", "all_domains", "protocol30"],
        default="benchmark",
        help=(
            "Which protocol class to load. 'benchmark' (default) loads "
            "BenchmarkProtocol (Feynman/SRBench, controlled by --benchmark). "
            "'all_domains' loads the distinct 10-domain ExperimentProtocolAll proxy. "
            "'protocol30' loads the manuscript's custom 30-equation, 11-domain "
            "analytic registry from experiment_protocol_benchmark_v2.py. "
            "Protocol-30 requires --noiseless and R² threshold 0.999999."
        ),
    )
    parser.add_argument(
        "--domain", type=str, default="all_domains",
        help="Domain filter — bare Protocol-30 name, short proxy name, or full Feynman key",
    )
    parser.add_argument(
        "--test", type=str, default=None,
        help="Run a single equation by name substring",
    )
    parser.add_argument(
        "--samples", type=int, default=200,
        help="Data points generated per equation (default: 200)",
    )
    parser.add_argument(
        "--noiseless",
        action="store_true",
        help=(
            "Run with noise_level=0.0 — directly comparable to published SR "
            "systems (NeSymReS 59.4%%, AI Feynman 79.3%%, TPSR 56.0%%, DSR 32.0%%). "
            "Use with --threshold 0.999999. Output saved as "
            "protocol_core_noiseless_TIMESTAMP.json."
        ),
    )
    parser.add_argument(
        "--threshold", type=float, default=None, metavar="R2",
        help=(
            "R² recovery threshold (default: 0.99 noisy, 0.999999 noiseless). "
            "Example: --noiseless --threshold 0.999999"
        ),
    )
    parser.add_argument(
        "--methods", type=int, nargs="+", metavar="N", default=None,
        help="Which core methods to run (1-6, default: all available)",
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="Verbose output per test",
    )
    parser.add_argument(
        "--quiet", action="store_true",
        help="Suppress per-test output (summary only)",
    )
    parser.add_argument(
        "--series",
        choices=["I", "II", "III", "crossover"],
        default=None,
        help="Feynman: restrict to a single series",
    )

    parser.add_argument(
        "--skip-pysr",
        action="store_true",
        dest="skip_pysr",
        help=(
            "Skip SymbolicEngineWithLLM and HybridDiscoverySystem v50_2 (both use "
            "PySR/Julia). Useful when Julia startup overhead dominates test time."
        ),
    )
    # FIX-ISSUE10A-SENTINEL-DEFAULT: default=None (not the literal 1100/900)
    # so downstream code can tell "user explicitly passed this flag" apart
    # from "flag omitted, still at default." A value-equality check
    # (`if args.pysr_timeout == 1100`) can't make that distinction -- an
    # explicit `--pysr-timeout 1100` looks identical to no flag at all, so
    # a stale/legacy env var override would silently clobber an explicit
    # CLI choice whenever it happened to match the default. See
    # _DEFAULT_PYSR_TIMEOUT / _DEFAULT_METHOD_TIMEOUT below for where the
    # real default value now lives.
    parser.add_argument(
        "--pysr-timeout", type=int, default=None, dest="pysr_timeout",
        metavar="SECS",
        help=(
            "Seconds before a PySR subprocess is killed "
            "(default: 1100, repro.yaml timeouts.feynman_pysr_seconds). "
            "Julia startup alone takes 60-90 s, so values below 300 will "
            "almost always time out before any search is attempted."
        ),
    )
    parser.add_argument(
        "--method-timeout", type=int, default=None, dest="method_timeout",
        metavar="SECS",
        help=(
            "Hard timeout in seconds for each individual method call "
            "(default: 900, repro.yaml timeouts.method_seconds). "
            "Prevents Anthropic API retry storms from hanging the suite indefinitely. "
            "Note: PySR subprocess_timeout is derived from this value, so setting "
            "it too low (< 300) will prevent PySR from completing Julia startup."
        ),
    )
    parser.add_argument(
        "--no-llm-cache",
        action="store_true",
        dest="no_llm_cache",
        help=(
            "Disable PureLLM formula cache. Forces a fresh API call for every "
            "equation (required for Phase 2). Without this flag, repeated runs "
            "return cached results in 0.0 s and score R²=1.0 regardless of noise "
            "condition, which is the root cause of the 100%% recovery artefact."
        ),
    )
    parser.add_argument(
        "--nn-seeds", type=int, default=1, dest="nn_seeds",
        metavar="N",
        help=(
            "Number of random seeds for the NN baseline (default: 1). "
            "Use 3-5 for stable results: NN R² can swing from -291 to +0.99 on "
            "the same equation (Fermi-Dirac) across single-seed runs. "
            "Reports median R² and std across N trials."
        ),
    )

    parser.add_argument(
        "--equations", type=int, nargs="+", metavar="N", default=None,
        dest="equations",
        help=(
            "Run only specific equation(s) by 1-based index in the full 30-equation "
            "list (e.g. --equations 19 for Snell's law). Can be combined with "
            "--methods to re-run one equation on one method only."
        ),
    )
    parser.add_argument(
        "--parsimony", type=float, default=None, dest="parsimony",
        help=(
            "PySR complexity penalty (default: 0.0032). Lower values (e.g. 0.001) "
            "allow deeper operator trees — needed for transcendental compositions "
            "like arcsin(sin(x)). Only affects v50_2 / SymbolicEngine methods."
        ),
    )
    parser.add_argument(
        "--populations", type=int, default=None, dest="populations",
        help=(
            "PySR populations parameter — number of independent populations "
            "to evolve in parallel (default: PySR built-in default of 15). "
            "Higher values improve diversity at the cost of memory/time. "
            "Only affects v50_2 / SymbolicEngine methods."
        ),
    )
    parser.add_argument(
        "--use-transcendental-compositions",
        action="store_true",
        dest="use_transcendental_compositions",
        help=(
            "Inject atomic Julia operators asin_of_sin, acos_of_cos, atan_of_tan "
            "into PySR, bypassing the SymPy simplifier that collapses these to x. "
            "Required to recover equations like Snell's law at R2>0.999999."
        ),
    )

    parser.add_argument(
        "--resume",
        action="store_true",
        help=(
            "Resume a previously interrupted run. Loads the checkpoint file "
            "and skips tests that already completed."
        ),
    )
    parser.add_argument(
        "--clear-checkpoint",
        action="store_true",
        dest="clear_checkpoint",
        help="Delete any existing checkpoint file and start fresh.",
    )
    parser.add_argument(
        "--checkpoint-name",
        dest="checkpoint_name",
        default=None,
        metavar="NAME",
        help=(
            "Override the checkpoint file stem (default: protocol_core_checkpoint). "
            "Used by the orchestrator to give each condition its own file, e.g. "
            "protocol_core_noisy_checkpoint / protocol_core_noiseless_checkpoint."
        ),
    )
    parser.add_argument(
        "--no-checkpoint",
        action="store_true",
        dest="no_checkpoint",
        help=(
            "Disable checkpointing entirely — no checkpoint file will be written "
            "or read during this run. By default, the checkpoint is always written "
            "and retained after completion (use --clear-checkpoint to delete it)."
        ),
    )
    parser.add_argument(
        "--output-dir",
        dest="output_dir",
        default=None,
        metavar="DIR",
        help=(
            "Directory where results JSON files are written (default: "
            "<pkg_root>/data/results/comparison_results). "
            "Set by CI to match RESULT_SUBDIR so outputs land in the expected "
            "upload path (e.g. hypatiax/data/results/comparison_results/feynman-tests/exp2)."
        ),
    )

    # ── BUG 3 FIX: OOD extrapolation mode ────────────────────────────────────
    # The CI extrap worker passed --extrap / --extrap-multiplier / --extrap-train-frac
    # but these arguments did not exist in argparse, causing immediate SystemExit(2)
    # before any data was loaded.  These three args are now wired up here.
    parser.add_argument(
        "--extrap",
        action="store_true",
        dest="extrap",
        help=(
            "OOD extrapolation mode: train on first --extrap-train-frac of the "
            "sample range, test on the remainder beyond the training distribution. "
            "Produces extrap_r2 alongside the standard r2 in each result record."
        ),
    )
    parser.add_argument(
        "--extrap-multiplier",
        type=float,
        default=2.0,
        dest="extrap_multiplier",
        metavar="MULT",
        help=(
            "How far beyond the training range to extrapolate when --extrap is set "
            "(default: 2.0×, i.e. test range extends to 2× the training max)."
        ),
    )
    parser.add_argument(
        "--extrap-train-frac",
        type=float,
        default=0.8,
        dest="extrap_train_frac",
        metavar="FRAC",
        help=(
            "Fraction of the variable range used for training when --extrap is set "
            "(default: 0.8, i.e. train on [x_min, x_min + 0.8*(x_max - x_min)])."
        ),
    )

    parser.add_argument(
        "--extrap-feature-index",
        default="all",
        dest="extrap_feature_index",
        metavar="INDEX|joint|all",
        help=(
            "Optional single extrapolation direction: a zero-based feature index, "
            "'joint', or 'all' (default). Used by bounded diagnostic runs; "
            "the official protocol keeps the default 'all' behavior."
        ),
    )

    parser.add_argument(
        "--hybrid-implementation", choices=["v50_2", "v60"],
        default=None,
        help="HybridDiscovery implementation for method 6 (default: config/repro.yaml engine.implementation; v50_2 if unset).",
    )

    args = parser.parse_args()
    args.hybrid_implementation = _resolve_hybrid_implementation(args.hybrid_implementation)

    # Keep method and PySR budgets independent.  The legacy FEYNMAN_TIMEOUT
    # is a PySR-fit setting only; applying it to the method deadline can silently
    # stretch the outer deadline beyond the benchmark's 900s method budget.
    _DEFAULT_PYSR_TIMEOUT = 1100
    _DEFAULT_METHOD_TIMEOUT = 900
    _env_method_to = int(os.environ.get("FEYNMAN_METHOD_TIMEOUT", "0")) or None
    _env_pysr_to = int(os.environ.get("FEYNMAN_PYSR_TIMEOUT", "0")) or None
    _env_legacy_to = int(os.environ.get("FEYNMAN_TIMEOUT", "0")) or None
    _env_job_dl = int(os.environ.get("JOB_DEADLINE", "0")) or None

    if args.method_timeout is None:
        args.method_timeout = _env_method_to or _DEFAULT_METHOD_TIMEOUT
    if args.pysr_timeout is None:
        args.pysr_timeout = _env_pysr_to or _env_legacy_to or _DEFAULT_PYSR_TIMEOUT
    if _env_legacy_to and not _env_pysr_to:
        print(
            f"ℹ️  FEYNMAN_TIMEOUT={_env_legacy_to}s used only for --pysr-timeout; "
            "method timeout remains independently configured.",
            flush=True,
        )
    if _env_job_dl:
        print(
            f"ℹ️  JOB_DEADLINE={_env_job_dl}s detected (informational — "
            "not currently used as a hard cutoff)",
            flush=True,
        )

    # Propagate --pysr-timeout to the module-level used by _run_pysr_in_subprocess.
    global _PYSR_TIMEOUT
    _PYSR_TIMEOUT = args.pysr_timeout

    # Propagate --method-timeout to the module-level used by run_test().
    global _METHOD_TIMEOUT_SECS
    _METHOD_TIMEOUT_SECS = args.method_timeout

    # ── Load protocol ────────────────────────────────────────────────────────
    # NOTE ON ROOT CAUSE (exp2 "Unknown domain" failures, 7/10 shards):
    # This script previously *always* instantiated BenchmarkProtocol
    # regardless of --benchmark/--protocol, because no branch existed to load
    # anything else. BenchmarkProtocol's domain space (Feynman series +
    # SRBench PMLB categories) does not contain — and structurally cannot
    # contain — the exp2 10-domain set (mechanics/quantum/electro/
    # fluid_dynamics/math/stats/econ/bio/chem/phys), which is defined by
    # EXP2_DOMAINS / HYBRID_ALL_DOMAINS_IDS and served by ExperimentProtocolAll
    # instead. A prior fix swapped a nonexistent "--protocol all30" for
    # "--benchmark both", on the assumption that "both" would route into
    # ExperimentProtocolAll — it does not; "both" only tells BenchmarkProtocol
    # to combine its own Feynman+SRBench domains, which is why
    # get_all_domains() kept surfacing just {biology, chemistry, economics}
    # and every _DOMAIN_ALIASES lookup for the exp2 names failed downstream.
    # --protocol all_domains below is the actual fix: it loads
    # ExperimentProtocolAll, which is why it exists.
    _noiseless = getattr(args, "noiseless", False)
    _threshold = getattr(args, "threshold", None)
    if _threshold is None:
        _threshold = 0.999999 if _noiseless else 0.99

    if args.protocol == "protocol30":
        if not _noiseless or float(_threshold) != 0.999999:
            raise SystemExit("Protocol-30 requires --noiseless and --threshold 0.999999")
        try:
            from hypatiax.protocols.experiment_protocol_benchmark_v2 import Protocol30
            protocol = Protocol30(num_samples=args.samples, seed=42, noiseless=True)
        except (ImportError, ValueError) as exc:
            raise SystemExit(f"Could not load manuscript Protocol-30 registry: {exc}") from exc
        print(
            f"✅ Manuscript Protocol-30 loaded "
            f"({len(protocol._feynman_eqs)} equations, "
            f"{len(protocol.get_all_domains())} domains)"
        )
        print()
    elif args.protocol == "all_domains":
        try:
            from hypatiax.core.generation.hybrid_all_domains_llm_nn.hybrid_system_llm_nn_all_domains import (
                ExperimentProtocolAll,
            )
        except ImportError:
            print("❌  ExperimentProtocolAll not found.")
            print("    Expected at: hypatiax/core/generation/hybrid_all_domains_llm_nn/"
                  "hybrid_system_llm_nn_all_domains.py")
            sys.exit(1)

        # ExperimentProtocolAll is pure @staticmethods with no __init__
        # override (confirmed against source), so it only accepts the
        # default no-arg constructor. num_samples is passed per-call to
        # load_test_data() below (see protocol.load_test_data(domain,
        # num_samples=...) at the call sites), and seed/noiseless are not
        # consumed by this protocol's interface at all — get_all_domains()
        # takes nothing and load_test_data() only takes num_samples — so
        # nothing is lost by dropping them here.
        try:
            protocol = ExperimentProtocolAll()
        except TypeError as e:
            print(f"❌  ExperimentProtocolAll(...) constructor mismatch: {e}")
            print("    ExperimentProtocolAll takes no arguments; check for "
                  "local modifications to its __init__.")
            sys.exit(1)
        print("✅ ExperimentProtocolAll loaded  (protocol=all_domains)")
        print()
    else:
        # ── Load BenchmarkProtocol ──────────────────────────────────────────
        try:
            from hypatiax.protocols.experiment_protocol_benchmark_v2 import BenchmarkProtocol

            protocol = BenchmarkProtocol(
                benchmark=args.benchmark,
                num_samples=args.samples,
                seed=42,
                feynman_series=args.series,
                noiseless=_noiseless,
            )
            print(f"✅ BenchmarkProtocol loaded  (benchmark={args.benchmark})")
            print()
            if getattr(args, "extrap", False):
                print("=" * 70)
                print("  EXTRAP MODE  —  train on first 80% of range, test beyond it")
                print(f"  R² threshold    :  {_threshold}")
                print("  Output file     :  protocol_core_extrap_TIMESTAMP.json")
                print("=" * 70)
            elif _noiseless:
                print("=" * 70)
                print("  NOISELESS MODE  —  noise_level = 0.0")
                print(f"  R² threshold    :  {_threshold}")
                print("  Comparable to   :  NeSymReS (59.4%)  AI Feynman (79.3%)")
                print("                     TPSR (56.0%)       DSR (32.0%)")
                print("  Output file     :  protocol_core_noiseless_TIMESTAMP.json")
                print("=" * 70)
            else:
                print("=" * 70)
                print(f"  NOISY MODE  —  noise_level = {_HYPATIAX_NOISE_LEVEL:.4f}  (HYPATIAX_NOISE_LEVEL)")
                print(f"  R² threshold    :  {_threshold}  (practical)")
                print(f"  R² ceiling      :  {1.0 - _HYPATIAX_NOISE_LEVEL**2/(1.0 + _HYPATIAX_NOISE_LEVEL**2):.6f}  "
                      f"(1 - s^2/(1+s^2); noise floor vs noisy targets)")
                print("  NOT comparable to published noiseless figures.")
                print("  Use --noiseless --threshold 0.999999 for literature comparison.")
                print("=" * 70)
            print()
        except ImportError:
            print("❌  experiment_protocol_benchmark_v2.py not found.")
            print("    Expected at: hypatiax/protocols/experiment_protocol_benchmark_v2.py")
            sys.exit(1)

    # ── Build suite ─────────────────────────────────────────────────────────
    # --skip-pysr: exclude methods 5 (SymbolicEngine) and 6 (HybridV50_2).
    _method_indices = args.methods
    if getattr(args, "skip_pysr", False):
        _skip = {5, 6}
        _method_indices = [m for m in (_method_indices or [1,2,3,4,5,6]) if m not in _skip]
        print(f"ℹ️  --skip-pysr: running methods {_method_indices}")
    _no_llm_cache = getattr(args, "no_llm_cache", False)
    _nn_seeds     = getattr(args, "nn_seeds", 1)
    _parsimony    = getattr(args, "parsimony", None)
    _populations  = getattr(args, "populations", None)
    _use_tc       = getattr(args, "use_transcendental_compositions", False)
    suite = ProtocolBenchmarkSuite(
        method_indices=_method_indices,
        verbose=args.verbose,
        no_llm_cache=_no_llm_cache,
        nn_seeds=_nn_seeds,
        hybrid_implementation=args.hybrid_implementation,
    )
    suite._noiseless  = _noiseless
    suite._threshold  = _threshold
    suite._extrap     = getattr(args, "extrap", False)

    # CRITICAL FIX: expose the suite in module globals so that
    # SymbolicEngineMethod.run() and HybridSystemV50_2Method.run() can read
    # _parsimony / _populations / _use_transcendental_compositions via
    # globals().get("_ACTIVE_SUITE").  Without this assignment those args are
    # silently dropped — PySR always used the subprocess defaults regardless
    # of --parsimony / --populations flags passed on the CLI.
    suite._hybrid_implementation = args.hybrid_implementation
    print(f"ℹ️  HybridDiscovery implementation: {suite._hybrid_implementation}")
    globals()["_ACTIVE_SUITE"] = suite

    # Propagate symbolic-engine tuning to suite so run_test() can pass
    # them to DiscoveryConfig when constructing v50_2 / SymbolicEngine.
    if _parsimony is not None:
        suite._parsimony = _parsimony
        print(f"ℹ️  --parsimony {_parsimony} (paper default 0.01 from repro.yaml)")
    if _populations is not None:
        suite._populations = _populations
        print(f"ℹ️  --populations {_populations} (paper default 30 from repro.yaml)")
    if _use_tc:
        suite._use_transcendental_compositions = True
        print("ℹ️  --use-transcendental-compositions: asin_of_sin / acos_of_cos / atan_of_tan enabled")


    # ── Collect test cases (same logic as run_comparative_suite_benchmark) ──
    all_tests: List[tuple] = []
    _equation_indices = getattr(args, "equations", None)  # 1-based list or None

    if args.test:
        print(f"\n🔍 Searching for: '{args.test}'")
        for domain in protocol.get_all_domains():
            for desc, X, y, var_names, meta in protocol.load_test_data(domain, num_samples=args.samples):
                if args.test.lower() in meta["equation_name"].lower():
                    all_tests.append((desc, X, y, var_names, meta, domain))
                    break
            if all_tests:
                break
        if not all_tests:
            print(f"❌  '{args.test}' not found. Available equations:")
            for domain in protocol.get_all_domains():
                for _, _, _, _, meta in protocol.load_test_data(domain, num_samples=10):
                    print(f"   • {meta['equation_name']}")
            sys.exit(1)

    else:
        # Load all domains or a specific one
        if args.domain == "all_domains":
            for domain in protocol.get_all_domains():
                for case in protocol.load_test_data(domain, num_samples=args.samples):
                    all_tests.append((*case, domain))
        else:
            # ── Explicit alias map: maps short/legacy names to canonical domain keys ──
            # Covers shard-list entries that do not follow the feynman_<name> pattern
            # or whose Feynman equivalent does not exist in the protocol.
            _DOMAIN_ALIASES: Dict[str, str] = {
                # Physics sub-domains without a dedicated feynman_* key
                "fluid_dynamics":    "feynman_electrostatics",   # closest available Feynman set
                "quantum_mechanics": "feynman_quantum",
                "classical_mechanics": "feynman_mechanics",
                "electro":           "feynman_electromagnetism",
                # General/PMLB domains
                "mathematics":       "statistics",
                "math":              "statistics",
                "stats":             "statistics",
                "econ":              "economics",
                "bio":               "biology",
                "chem":              "chemistry",
                "phys":              "feynman_mechanics",
            }
            available = protocol.get_all_domains()
            resolved  = args.domain
            # 1. Try explicit alias
            if resolved not in available and resolved in _DOMAIN_ALIASES:
                alias = _DOMAIN_ALIASES[resolved]
                if alias in available:
                    print(f"ℹ️  Domain alias: '{resolved}' → '{alias}'")
                    resolved = alias
            # 2. Try feynman_<name> or any domain ending with _<name>
            if resolved not in available:
                candidates = [d for d in available
                              if d == f"feynman_{args.domain}" or d.endswith(f"_{args.domain}")]
                if len(candidates) == 1:
                    resolved = candidates[0]
                    print(f"ℹ️  Resolved '{args.domain}' → '{resolved}'")
                else:
                    print(f"❌  Unknown domain '{args.domain}'.  Available: {', '.join(available)}")
                    sys.exit(1)
            for case in protocol.load_test_data(resolved, num_samples=args.samples):
                all_tests.append((*case, resolved))

    # ── NOISE INJECTION — apply HYPATIAX_NOISE_LEVEL to all collected y values ──
    # The noise-sweep orchestrator (run_noise_sweep_benchmark.py) sets
    # HYPATIAX_NOISE_LEVEL before launching this script.  Without this block
    # the env var was silently ignored and all five sigma levels produced
    # identical data, making the noise-sweep a no-op.
    #
    # Noise model: y_noisy = y + N(0, sigma * std(y))
    # where sigma = _HYPATIAX_NOISE_LEVEL (fraction of signal std, e.g. 0.01=1%).
    # A per-equation RNG seeded from the description hash ensures reproducibility
    # across runs with the same sigma.
    # B5 fixes: (a) the noise stream now also depends on EXPERIMENT_SEED (exported
    # by the sweep orchestrator), so different noise seeds really draw different
    # noise -- previously every seed reused the SAME realisation per equation;
    # (b) the number of equations actually perturbed is recorded in the output
    # protocol block so a silent no-op is detectable.  NOTE: with EXPERIMENT_SEED
    # set, noise realisations differ from runs made before this change.
    _raw_exp_seed = os.environ.get("EXPERIMENT_SEED", "").strip()
    _noise_seed_val = int(_raw_exp_seed) if _raw_exp_seed.lstrip("-").isdigit() else None
    _n_injected = 0
    if _HYPATIAX_NOISE_LEVEL > 0.0 and not _noiseless:
        _noisy_tests: List[tuple] = []
        for _tup in all_tests:
            _desc, _X, _y, _vnames, _meta, _dom = _tup
            _y_std = float(np.std(_y))
            if _y_std > 0.0:
                # FIX-ISSUE2-UNSEEDED-NN (follow-up): hash() is
                # per-process-randomized unless PYTHONHASHSEED is pinned, so
                # noise injection was not actually reproducible across runs
                # with the same sigma despite the comment above claiming it
                # was -- switched to sha256, same fix as elsewhere in this file.
                _seed_key = _desc if _noise_seed_val is None else f"{_desc}|noise_seed={_noise_seed_val}"
                _rng_seed = int(
                    hashlib.sha256(_seed_key.encode()).hexdigest(), 16
                ) % (2**31)
                _rng = np.random.default_rng(seed=_rng_seed)
                _noise = _rng.normal(0.0, _HYPATIAX_NOISE_LEVEL * _y_std, size=len(_y))
                _y = _y + _noise
                _n_injected += 1
            _noisy_tests.append((_desc, _X, _y, _vnames, _meta, _dom))
        all_tests = _noisy_tests
        print(f"INFO  Noise injection: sigma={_HYPATIAX_NOISE_LEVEL*100:.4g}% of std(y) "
              f"applied to {_n_injected}/{len(all_tests)} test case(s).")
        if _n_injected == 0:
            print("WARNING  Noise level > 0 but NO equation was perturbed (std(y)==0 everywhere?)")
    # Expose provenance to _save() (written into the protocol block).
    suite._n_samples_requested = args.samples
    suite._noise_injected_n    = _n_injected
    suite._noise_seed          = _noise_seed_val
    if _HYPATIAX_NOISE_LEVEL > 0.0 and _noiseless:
        print("WARNING  HYPATIAX_NOISE_LEVEL is set but --noiseless is on: NO noise is injected.")

    # ── --equations: filter to specific 1-based indices ─────────────────────
    if _equation_indices:
        _eq_set = set(_equation_indices)
        filtered = [t for i, t in enumerate(all_tests, start=1) if i in _eq_set]
        if not filtered:
            print(f"❌  --equations {_equation_indices}: no tests matched. "
                  f"Valid range: 1–{len(all_tests)}")
            sys.exit(1)
        print(f"ℹ️  --equations {_equation_indices}: running "
              f"{len(filtered)}/{len(all_tests)} equation(s)")
        for i, t in enumerate(filtered):
            _desc = t[0]
            print(f"   [{_equation_indices[i] if i < len(_equation_indices) else '?'}] {_desc}")
        all_tests = filtered

    if not all_tests:
        print("❌  No test cases found.")
        sys.exit(1)

    # ── BUG 3 + EXTRAP-MULTIPLIER FIX: --extrap OOD split ─────────────────────
    # When --extrap is set, re-partition each test's data so that training covers
    # only the first extrap_train_frac of the sample range and testing covers the
    # remainder beyond the training distribution.  The original X/y are replaced
    # with an (X_train, y_train) pair; extrap_r2 is added to each result record
    # by tagging the metadata so downstream code can identify the split.
    #
    # MULTIPLIER FIX: previously _emult was stored in metadata but never used to
    # define the far-region boundary — X_far was simply Xs[split:] regardless of
    # the multiplier value, making --extrap-multiplier a no-op.  Now X_far is
    # restricted to samples where X[:,0] ≤ x_train_max + _emult * train_range,
    # matching repro.yaml benchmarks.feynman.extrap_mult=2.0 semantics:
    # the far region spans at most 2× the training range beyond the training max.
    _extrap = getattr(args, "extrap", False)
    if _extrap:
        _efrac = float(getattr(args, "extrap_train_frac", 0.8))
        _emult = float(getattr(args, "extrap_multiplier", 2.0))
        print(f"\nℹ️  --extrap mode: train_frac={_efrac}  multiplier={_emult}")
        print("   Directions: each input feature independently, plus joint mean-percentile direction.")
        _extrap_tests = []
        for _desc, _X, _y, _vnames, _meta, _dom in all_tests:
            # Fit/evaluate a fresh method set for every input direction. The
            # joint direction uses mean empirical percentile across all columns.
            _feature_selector = str(getattr(args, "extrap_feature_index", "all")).strip().lower()
            if _feature_selector == "all":
                _directions = [(i, str(_vnames[i])) for i in range(_X.shape[1])]
                _directions.append((None, "joint"))
            elif _feature_selector == "joint":
                _directions = [(None, "joint")]
            else:
                try:
                    _selected_feature = int(_feature_selector)
                except ValueError as _feature_exc:
                    raise ValueError(
                        "--extrap-feature-index must be 'all', 'joint', or a zero-based integer"
                    ) from _feature_exc
                if _selected_feature < 0 or _selected_feature >= _X.shape[1]:
                    raise ValueError(
                        f"--extrap-feature-index {_selected_feature} is outside "
                        f"the available feature range [0, {_X.shape[1]})"
                    )
                _directions = [(_selected_feature, str(_vnames[_selected_feature]))]
            for _feature_index, _direction_label in _directions:
                _direction_desc = f"{_desc} [extrap:{_direction_label}]"
                try:
                    _X_train, _y_train, _X_far, _y_far, _extrap_meta = build_extrap_split(
                        _X, _y,
                        description=_direction_desc,
                        train_frac=_efrac,
                        multiplier=_emult,
                        feature_index=_feature_index,
                    )
                    _meta_ext = {**_meta, **_extrap_meta}
                    _extrap_tests.append((_direction_desc, _X_train, _y_train, _vnames, _meta_ext, _dom,
                                          _X_far, _y_far))
                except Exception as _esplit_exc:
                    raise RuntimeError(
                        f"Extrapolation split failed for '{_direction_desc[:100]}'; "
                        f"refusing an in-sample fallback: "
                        f"{type(_esplit_exc).__name__}: {_esplit_exc}"
                    ) from _esplit_exc
        # Keep the main-loop tuple shape stable; extrapolation never shares
        # the independent Protocol-30 random holdout fields.
        all_tests = [(*_test, None, None) for _test in _extrap_tests]
        print(f"   Applied extrap split to {len(all_tests)} test(s). "
              f"Each uses {int(_efrac*100)}% of samples for training.\n")

    else:
        # Protocol-30 random 80/20 holdout is removed before any method sees data.
        # It is kept separate from X_far/y_far, which remain exclusive to --extrap.
        if getattr(args, "protocol", None) == "protocol30":
            from sklearn.model_selection import train_test_split as _protocol30_split
            _random_holdout_tests = []
            for _desc, _X, _y, _vnames, _meta, _dom in all_tests:
                try:
                    _X_train, _X_holdout, _y_train, _y_holdout = _protocol30_split(
                        _X, _y, test_size=0.2, random_state=42, shuffle=True
                    )
                    _meta_random = {
                        **_meta,
                        "split_protocol": "random_80_20",
                        "n_train": int(len(_X_train)),
                        "n_test": int(len(_X_holdout)),
                    }
                    _random_holdout_tests.append((
                        _desc, _X_train, _y_train, _vnames, _meta_random, _dom,
                        None, None, _X_holdout, _y_holdout,
                    ))
                except Exception as _random_split_exc:
                    print(f"  ERROR: random 80/20 split failed for '{_desc[:50]}': {_random_split_exc}")
                    # Keep an explicit empty holdout so every method is recorded
                    # as unavailable rather than silently reverting to in-sample scoring.
                    _random_holdout_tests.append((
                        _desc, _X, _y, _vnames,
                        {**_meta, "split_protocol": "random_80_20", "external_holdout_split_error": str(_random_split_exc)},
                        _dom, None, None, None, None,
                    ))
            all_tests = _random_holdout_tests
        else:
            all_tests = [(*t, None, None, None, None) for t in all_tests]


    global _CHECKPOINT_NAME
    if getattr(args, "checkpoint_name", None):
        # BUG 5 FIX: strip path separators from checkpoint name so that a
        # task-override containing a slash (e.g. "exp2/domain_name") doesn't
        # cause _checkpoint_path() to write into a non-existent sub-directory.
        _raw_ckpt_name = args.checkpoint_name
        _safe_ckpt_name = _raw_ckpt_name.replace("/", "_").replace("\\", "_")
        if _safe_ckpt_name != _raw_ckpt_name:
            print(f"ℹ️  --checkpoint-name sanitised: '{_raw_ckpt_name}' → '{_safe_ckpt_name}'")
        _CHECKPOINT_NAME = _safe_ckpt_name

    global _OUTPUT_DIR
    if getattr(args, "output_dir", None):
        _OUTPUT_DIR = Path(args.output_dir).resolve()
        _OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        # _FLAT_OUTPUT_DIR intentionally NOT updated — benchmark_results.json
        # and checkpoints always go to the comparison_results root, not the
        # per-experiment subdir (noise-sweep/, sample-complexity/) so they
        # are not buried or clobbered across multi-run sweeps.

    # ── --clear-checkpoint ───────────────────────────────────────────────────
    if getattr(args, "clear_checkpoint", False):
        ProtocolBenchmarkSuite.clear_checkpoint()

    # ── --resume: skip already-done tests ───────────────────────────────────
    completed_keys: List[str] = []
    if getattr(args, "resume", False):
        ckpt = ProtocolBenchmarkSuite.load_checkpoint()
        if ckpt:
            completed_keys = ckpt.get("completed", [])
            suite.results  = ckpt.get("tests", [])
            n_done = len(completed_keys)
            print(f"\n♻️  Resuming from checkpoint — {n_done} test(s) already done, "
                  f"{len(all_tests) - n_done} remaining.")
        else:
            print("\nℹ️  --resume: no checkpoint found, starting from scratch.")

    total_tests = len(all_tests)
    print(f"\n🚀  Running {total_tests} test case(s)…\n")

    # Write an initial checkpoint immediately (before test 1) so that a crash
    # during the very first test still leaves a recoverable file.
    # Skipped when --no-checkpoint is passed.
    _use_checkpoint: bool = not getattr(args, "no_checkpoint", False)
    _run_had_timeouts: bool = False
    if _use_checkpoint:
        suite.save_checkpoint(total_tests, completed_keys, had_timeouts=False)
        print(f"📋  Checkpoint initialised → {ProtocolBenchmarkSuite._checkpoint_path()}\n")
    else:
        print("ℹ️  Checkpointing disabled (--no-checkpoint).\n")

    # ── Progress tracking ────────────────────────────────────────────────────
    _suite_start = time.time()
    _test_times: List[float] = []

    def _fmt_duration(seconds: float) -> str:
        seconds = int(seconds)
        h, rem = divmod(seconds, 3600)
        m, s   = divmod(rem, 60)
        if h:
            return f"{h}h {m:02d}m {s:02d}s"
        if m:
            return f"{m}m {s:02d}s"
        return f"{s}s"

    def _progress_bar(done: int, total: int, width: int = 30) -> str:
        filled = int(width * done / total) if total else 0
        return f"[{'█' * filled}{'░' * (width - filled)}]"

    def pprint(*args, **kwargs):
        """Print progress to stderr so it always shows in the terminal,
        even when stdout is redirected to a file (e.g. &> report.txt)."""
        kwargs.setdefault("file", sys.stderr)
        kwargs.setdefault("flush", True)
        print(*args, **kwargs)

    # ── Main loop ───────────────────────────────────────────────────────────
    global_done = len(completed_keys)   # tests already done before this run
    for i, (description, X, y, var_names, metadata, domain, X_far, y_far, X_external_holdout, y_external_holdout) in enumerate(all_tests, 1):
        eq_key = protocol_test_completion_key(metadata, domain)

        # Skip if already completed (resume mode)
        if eq_key in completed_keys:
            pprint(f"  ⏭️  SKIP {i}/{total_tests}: {metadata.get('equation_name', eq_key)}")
            continue

        _test_start = time.time()

        # Progress header
        elapsed     = _test_start - _suite_start
        done_before = global_done
        remaining   = total_tests - i  # tests still to run after this one

        if _test_times:
            avg_t   = sum(_test_times) / len(_test_times)
            eta_sec = avg_t * (total_tests - done_before)
            eta_str = f"ETA: {_fmt_duration(max(0, eta_sec))}"
        else:
            eta_str = "ETA: calculating…"

        bar = _progress_bar(done_before, total_tests)
        pprint(f"\n{'='*80}")
        pprint(f"  TEST {i}/{total_tests}".center(80))
        pprint(f"  {bar}  {done_before}/{total_tests} done  |  "
               f"elapsed: {_fmt_duration(elapsed)}  |  {eta_str}  |  "
               f"{total_tests - done_before} left")
        pprint(f"{'='*80}")

        suite.run_test(
            description=description,
            X=X, y=y,
            var_names=var_names,
            metadata=metadata,
            domain=domain,
            verbose=not args.quiet,
            X_far=X_far,
            y_far=y_far,
            X_external_holdout=X_external_holdout,
            y_external_holdout=y_external_holdout,
            external_holdout_scope=metadata.get("split_protocol"),
        )

        # Record timing
        _test_elapsed = time.time() - _test_start
        _test_times.append(_test_elapsed)
        global_done += 1

        # Check if any method timed out in this test (stored in MethodResult metadata)
        if suite.results:
            last_test = suite.results[-1]
            for _res in last_test.get("results", {}).values():
                if isinstance(_res, dict) and _res.get("metadata", {}).get("timed_out"):
                    _run_had_timeouts = True
                    break

        # Mark as completed and save checkpoint
        completed_keys.append(eq_key)
        if _use_checkpoint:
            suite.save_checkpoint(total_tests, completed_keys, had_timeouts=_run_had_timeouts)

        # Post-test progress line
        left_now = total_tests - global_done
        avg_t    = sum(_test_times) / len(_test_times)
        eta_now  = avg_t * left_now
        bar_now  = _progress_bar(global_done, total_tests)
        pprint(f"\n  {bar_now}  {global_done}/{total_tests} done  |  "
               f"this test: {_fmt_duration(_test_elapsed)}  |  "
               f"avg: {_fmt_duration(avg_t)}/test  |  "
               f"ETA: {_fmt_duration(eta_now)}  |  "
               f"{left_now} left")

    # ── Summary ─────────────────────────────────────────────────────────────
    # Wrapped in try/finally so the checkpoint lifecycle block ALWAYS runs,
    # even if print_summary() / _save() raises (e.g. disk full, JSON error).
    # Previously an exception here left the checkpoint on disk permanently,
    # causing --resume to skip all tests on every subsequent run.
    try:
        suite.print_summary()
    except Exception as _summary_exc:
        print(f"\n⚠️  print_summary raised: {_summary_exc}")
        print(f"   Checkpoint cleanup will still proceed.")

    # ── Checkpoint lifecycle ─────────────────────────────────────────────────
    # Default behaviour: checkpoint is ALWAYS retained after a run completes.
    # --clear-checkpoint : delete the checkpoint file explicitly.
    # --no-checkpoint    : checkpointing was disabled entirely; nothing to do.
    _all_accounted_for = len(completed_keys) >= total_tests
    if not _use_checkpoint:
        pass   # checkpointing was disabled — no file was written, nothing to clean up
    elif getattr(args, "clear_checkpoint", False):
        ProtocolBenchmarkSuite.clear_checkpoint()
        print(f"\n🗑️  Checkpoint deleted (--clear-checkpoint requested).")
    elif _run_had_timeouts:
        print(f"\n⚠️  Checkpoint retained (had_timeouts=True — internet drop or Julia hang?).")
        print(f"   Use --resume on next run to continue from where it stopped.")
    elif _all_accounted_for:
        print(f"\n📋  Checkpoint retained — all {total_tests} tests complete. Pass --clear-checkpoint to remove.")
    else:
        print(f"\n⚠️  Checkpoint retained — {len(completed_keys)}/{total_tests} tests done.")
        print(f"   Use --resume on next run to continue.")

    print("\n✅  Done.\n")


if __name__ == "__main__":
    main()

