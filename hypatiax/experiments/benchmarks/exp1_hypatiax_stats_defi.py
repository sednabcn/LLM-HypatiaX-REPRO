#!/usr/bin/env python3
"""Matched three-arm DeFi PCA ablation (40/60 and 80/20).

This runner deliberately reuses the canonical 74-case DeFi catalogue and its
protocol data matcher, but does not reuse the PCA benchmark's NN/Hybrid arms or
its equation-specific candidate dispatcher. All three symbolic-regression arms
see identical generated arrays and identical PCA-directed row indices.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import random
import sys
import time
import traceback
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hypatiax.experiments.benchmarks.defi_stats_families import (
    FAMILIES, cases_for_family, manifest_sha256,
)

SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("pysr_only", "hypatia", "hypatia_nollm")
DEFAULT_NITERATIONS = int(os.getenv("N_ITERATIONS", "100"))
DEFAULT_POPULATIONS = int(os.getenv("POPULATIONS", "20"))
DEFAULT_TIMEOUT = int(os.getenv("PYSR_TIMEOUT", "300"))
# Keep module import safe for pytest collection and offline tooling. The actual
# experiment validates these protocol-exported values in run() before work starts.
LLM_MODEL = os.getenv("LLM_MODEL")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.25"))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {name} from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependencies():
    benchmark = _load_module(
        "hypatiax_defi_benchmark_v3c_catalogue_source",
        ROOT / "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py",
    )
    from hypatiax.protocols.experiment_protocol_defi import DeFiExperimentProtocol
    from pysr import PySRRegressor
    engine_path = ROOT / "hypatiax/tools/symbolic/hybrid_system_v50_2.py"
    engine = _load_module("hypatiax_stats_hybrid_engine", engine_path)
    from hypatiax.safe_formula import evaluate_expression
    return benchmark, DeFiExperimentProtocol, PySRRegressor, engine, evaluate_expression


def _sha_array(value: np.ndarray) -> str:
    arr = np.ascontiguousarray(np.asarray(value))
    h = hashlib.sha256()
    h.update(str(arr.dtype).encode())
    h.update(json.dumps(arr.shape).encode())
    h.update(arr.tobytes())
    return h.hexdigest()


def _sha_indices(value: np.ndarray) -> str:
    return _sha_array(np.asarray(value, dtype=np.int64))


def _safe_json(value):
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_json(v) for v in value]
    if isinstance(value, np.ndarray):
        return _safe_json(value.tolist())
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        x = float(value)
        return x if np.isfinite(x) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value



def _source_provenance():
    """Identify the exact code inputs that can affect a DeFi arm result."""
    import subprocess
    paths = {
        "runner": Path(__file__).resolve(),
        "hybrid_engine": ROOT / "hypatiax/tools/symbolic/hybrid_system_v50_2.py",
        "safe_formula": ROOT / "hypatiax/safe_formula.py",
        "catalogue": ROOT / "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py",
        "protocol": ROOT / "hypatiax/protocols/experiment_protocol_defi.py",
    }
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest()
              for name, path in paths.items()}
    revision = os.getenv("GITHUB_SHA")
    if not revision:
        try:
            revision = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                capture_output=True, text=True,
            ).stdout.strip()
        except Exception:
            revision = None
    identity = hashlib.sha256(
        json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "git_commit_sha": revision,
        "source_file_sha256": hashes,
        "source_identity_sha256": identity,
        "provenance_status": "verified_source_hashes",
    }


def _case_checkpoint_path(checkpoint_dir: Path, case_name: str) -> Path:
    digest = hashlib.sha256(str(case_name).encode("utf-8")).hexdigest()[:20]
    return checkpoint_dir / f"{digest}.json"


def _persist_case_checkpoint(checkpoint_dir: Path, case_name: str, seed: int,
                             split: str, family: str, family_hash: str,
                             run_config: dict, rows):
    """Atomically persist one completed case and push it to this seed's Git branch."""
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1, "case_name": str(case_name), "seed": int(seed),
        "split": str(split), "family": str(family),
        "family_manifest_sha256": str(family_hash),
        "source_provenance": _source_provenance(),
        "run_config": _safe_json(run_config), "records": _safe_json(rows),
    }
    path = _case_checkpoint_path(checkpoint_dir, case_name)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)
    if os.getenv("DEFI_STATS_GIT_CHECKPOINT", "0") != "1":
        return
    import subprocess
    branch = os.environ.get("DEFI_STATS_CHECKPOINT_BRANCH", "")
    if not branch:
        raise RuntimeError("DEFI_STATS_CHECKPOINT_BRANCH is required for Git case checkpointing")
    subprocess.run(["git", "add", str(path)], check=True)
    staged = subprocess.run(["git", "diff", "--cached", "--quiet"])
    if staged.returncode == 0:
        return
    subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
    subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
    subprocess.run(["git", "commit", "-m", f"checkpoint DeFi case {case_name} seed {seed}"], check=True)
    # Each seed has its own branch, so pushes are not contending across workers.
    for attempt in range(4):
        result = subprocess.run(
            ["git", "push", "origin", f"HEAD:refs/heads/{branch}"],
            text=True, capture_output=True,
        )
        if result.returncode == 0:
            return
        if attempt == 3:
            raise RuntimeError(f"failed to push case checkpoint after retries: {result.stderr[-2000:]}")
        subprocess.run(["git", "fetch", "origin", branch], check=True)
        subprocess.run(["git", "rebase", f"origin/{branch}"], check=True)


def _is_reusable_completed_arm_record(row, source_provenance=None):
    """Reuse only finite completed results produced by the exact current source."""
    if not isinstance(row, dict) or row.get("status") != "completed":
        return False
    if source_provenance is None or row.get("source_provenance") != source_provenance:
        return False
    return all(
        isinstance(row.get(key), (int, float, np.integer, np.floating))
        and not isinstance(row.get(key), (bool, np.bool_))
        and np.isfinite(float(row[key]))
        for key in ("test_r2", "test_mae", "test_rmse")
    )


def _load_case_checkpoint(checkpoint_dir: Path, case_name: str, seed: int,
                          split: str, family: str, family_hash: str,
                          run_config: dict):
    path = _case_checkpoint_path(checkpoint_dir, case_name)
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    expected = {
        "case_name": str(case_name), "seed": int(seed), "split": str(split),
        "family": str(family), "family_manifest_sha256": str(family_hash),
    }
    for key, value in expected.items():
        if payload.get(key) != value:
            raise ValueError(f"case checkpoint {path} has mismatched {key}")
    if payload.get("run_config") != _safe_json(run_config):
        raise ValueError(
            f"case checkpoint {path} has a model configuration mismatch; "
            "set force_rerun=true to discard stale family checkpoints"
        )
    rows = payload.get("records")
    if not isinstance(rows, list) or len(rows) != len(ARMS):
        raise ValueError(f"case checkpoint {path} must contain exactly {len(ARMS)} arm records")
    keys = {(str(row.get("equation_id")), str(row.get("arm"))) for row in rows}
    wanted = {(str(case_name), arm) for arm in ARMS}
    if keys != wanted:
        raise ValueError(f"case checkpoint {path} has missing or duplicate arm records")
    # Schema-v1 checkpoints have no source provenance: mark them unknown so no
    # completed arm can be reused. They remain readable for safe selective reruns.
    provenance = payload.get("source_provenance")
    for row in rows:
        if isinstance(row, dict) and "source_provenance" not in row:
            row["source_provenance"] = provenance
    return rows


def _split_indices(X: np.ndarray, test_size: float, seed: int):
    """Build a deterministic, target-free PCA split and return auditable row IDs."""
    X = np.asarray(X, dtype=float)
    if (
        X.ndim != 2 or X.shape[0] < 2 or X.shape[1] < 1
        or not np.isfinite(X).all()
    ):
        raise ValueError("invalid feature matrix for PCA split")
    if not np.isfinite(test_size) or not 0.0 < float(test_size) < 1.0:
        raise ValueError("test_size must be strictly between 0 and 1")
    if not isinstance(seed, (int, np.integer)):
        raise ValueError("seed must be an integer")
    if np.all(X == X[0]):
        raise ValueError("PCA split is undefined for a constant feature matrix")
    pca = PCA(n_components=1, random_state=seed)
    scores = pca.fit_transform(X).ravel()
    loadings = pca.components_[0].copy()
    anchor = int(np.argmax(np.abs(loadings)))
    if loadings[anchor] < 0:
        scores = -scores
        loadings = -loadings
    order = np.lexsort((np.arange(len(X)), scores))
    cut = max(1, min(int(len(X) * (1.0 - test_size)), len(X) - 1))
    return order[:cut].astype(np.int64), order[cut:].astype(np.int64), {
        "split_protocol": f"pca_{int(round((1-test_size)*100))}_{int(round(test_size*100))}_pc1",
        "split_method": "PCA(n_components=1) on raw, unstandardized features",
        "feature_scaling": "none",
        "n_samples": int(len(X)),
        "n_train": int(cut),
        "n_test": int(len(X)-cut),
        "test_size": float(test_size),
        "random_state": int(seed),
        "split_is_transductive": True,
        "pc1_loadings": {str(i): float(v) for i, v in enumerate(loadings)},
        "pc1_explained_variance_ratio": float(pca.explained_variance_ratio_[0]),
    }


def _validation_indices(X_train: np.ndarray, train_row_ids: np.ndarray, loadings: dict):
    weights = np.asarray([loadings[str(i)] for i in range(X_train.shape[1])], dtype=float)
    scores = X_train @ weights
    order = np.argsort(scores, kind="mergesort")
    n_val = max(5, int(np.ceil(len(X_train) * 0.20)))
    if len(X_train) - n_val < 8 or n_val >= len(X_train):
        raise ValueError("insufficient training rows for inner validation")
    fit_local = order[:-n_val]
    val_local = order[-n_val:]
    return train_row_ids[fit_local], train_row_ids[val_local]


def _sanitize_names(names):
    reserved = {"S", "N", "C", "D", "E", "I", "O"}
    mapping = {}
    safe = []
    for name in names:
        value = str(name)
        if value in reserved:
            replacement = "var_" + value
            suffix = 1
            while replacement in names or replacement in safe:
                replacement = f"var_{value}{suffix}"
                suffix += 1
            mapping[replacement] = value
            safe.append(replacement)
        else:
            safe.append(value)
    return safe, mapping


def _restore_expression(expression: str, reverse: dict[str, str]) -> str:
    result = str(expression)
    for safe in sorted(reverse, key=len, reverse=True):
        import re
        result = re.sub(r"\b" + re.escape(safe) + r"\b", reverse[safe], result)
    return result


def _predict_expression(expression, X, variable_names, evaluate_expression):
    safe_names, reverse = _sanitize_names(variable_names)
    # Engine expressions use the sanitized names supplied to discover().
    namespace = {
        "np": np, "pi": np.pi, "e": np.e,
        # Match the canonical safe-formula evaluator's bounded exponential.
        "exp": lambda x: np.exp(np.clip(x, -500.0, 500.0)),
        "log": np.log, "log10": np.log10,
        "sqrt": np.sqrt, "sin": np.sin, "cos": np.cos, "tan": np.tan,
        "abs": np.abs, "sign": np.sign, "minimum": np.minimum,
        "maximum": np.maximum, "clip": np.clip, "power": np.power,
    }
    namespace.update({name: X[:, i] for i, name in enumerate(safe_names)})
    pred = np.asarray(evaluate_expression(str(expression), namespace), dtype=float)
    if pred.ndim == 0:
        pred = np.full(len(X), float(pred))
    pred = pred.reshape(-1)
    if pred.shape != (len(X),) or not np.isfinite(pred).all():
        raise ValueError("candidate produced invalid/non-finite predictions")
    return pred


def _predict_discovered_candidate(result, X, variable_names, hybrid, engine,
                                 evaluate_expression):
    """Replay a discovery result with the engine's frozen fit-space contract.

    The engine may append reciprocal/GM/ratio features and scale the inputs
    before fitting. Reconstructing predictions from the display formula and
    raw columns silently loses that schema. Prefer the canonical replay helper
    whenever the discovery result carries its fit metadata.
    """
    state = result.get("fit_transform_state")
    if isinstance(state, dict) and state:
        symbolic_engine = getattr(hybrid, "symbolic_engine", None)
        replay = getattr(engine, "_predict_selected_fit_space_candidate", None)
        if symbolic_engine is None or not callable(replay):
            raise RuntimeError(
                "discovery returned fit-space metadata but canonical replay is unavailable"
            )
        safe_names, _ = _sanitize_names(variable_names)
        prediction, _audit = replay(
            symbolic_engine,
            result,
            np.asarray(X, dtype=float),
            safe_names,
            x_log_flags=getattr(symbolic_engine, "_discover_x_log_flags", None),
            y_log=bool(getattr(symbolic_engine, "_discover_y_log", False)),
        )
        return np.asarray(prediction, dtype=float).reshape(-1)

    expression = (
        result.get("fit_expression")
        or result.get("formula")
        or result.get("expression")
    )
    fit_names = result.get("fit_variable_names") or variable_names
    expression = str(expression or "").replace("^", "**")
    return _predict_expression(expression, X, fit_names, evaluate_expression)


def _metrics(y_true, y_pred):
    return {
        "test_r2": float(r2_score(y_true, y_pred)),
        "test_mae": float(mean_absolute_error(y_true, y_pred)),
        "test_rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
    }


def _run_arm(arm, X_fit, y_fit, X_val, y_val, X_test, y_test, variable_names,
             equation_name, domain, seed, evaluate_expression, engine, PySRRegressor,
             niterations, populations, timeout):
    started = time.perf_counter()
    record = {
        "arm": arm, "status": "failed", "failure_category": None,
        "llm_enabled": arm == "hypatia", "llm_called": None,
        "equation_specific_candidate_shortcut": False,
        "llm_attempted": False,
        "train_r2": None, "validation_r2": None, "test_r2": None, "test_mae": None, "test_rmse": None,
        "elapsed_seconds": None, "expression": None, "selected_predictor": None,
    }
    safe_names, reverse = _sanitize_names(variable_names)
    try:
        if arm == "pysr_only":
            model = PySRRegressor(
                niterations=niterations, populations=populations,
                population_size=50, maxsize=15, parsimony=0.02,
                binary_operators=["+", "-", "*", "/"],
                unary_operators=["exp", "log", "sin", "cos", "sqrt"],
                random_state=int(seed), verbosity=0, progress=False,
                parallelism="serial", timeout_in_seconds=timeout,
            )
            model.fit(X_fit, y_fit, variable_names=safe_names)
            record["train_r2"] = float(r2_score(y_fit, model.predict(X_fit)))
            val_pred = np.asarray(model.predict(X_val), dtype=float).reshape(-1)
            pred_candidate = np.asarray(model.predict(X_test), dtype=float).reshape(-1)
            expr = str(model.sympy())
            record["llm_called"] = False
        else:
            api_key = os.getenv("ANTHROPIC_API_KEY", "")
            if arm == "hypatia" and not api_key.startswith("sk-"):
                raise RuntimeError("missing_valid_anthropic_api_key")
            config = engine.DiscoveryConfig(
                niterations=niterations,
                enable_auto_configuration=True,
                pysr_timeout=timeout,
            )
            hybrid = engine.HybridDiscoverySystem(
                domain=str(domain).lower().replace(" ", "_"),
                discovery_config=config,
                max_retries=int(os.getenv("HYPATIA_MAX_RETRIES", "2")),
                use_llm=(arm == "hypatia"),
                llm_mode=("hybrid" if arm == "hypatia" else "none"),
                llm_n_candidates=int(os.getenv("LLM_N_CANDIDATES", "3")),
                llm_temperature=LLM_TEMPERATURE,
                enable_physics_fallback=False,
                allow_nondeterministic=False,
            )
            prior = os.environ.get("HYPATIAX_ENGINE_SEED")
            os.environ["HYPATIAX_ENGINE_SEED"] = str(seed)
            try:
                result = hybrid.discover(
                    X_fit, y_fit, var_names=safe_names,
                    description=equation_name,
                    metadata={
                        "equation_name": equation_name,
                        "random_seed": int(seed),
                        "variable_descriptions": {s: str(v) for s, v in zip(safe_names, variable_names)},
                        "variable_units": {s: "" for s in safe_names},
                        "domain": str(domain),
                        "training_only_search_validation": {
                            "n_splits": 2, "validation_fraction": 0.2,
                            "minimum_valid_folds": 2,
                            "minimum_candidate_pool_size": 1,
                            "coefficient_max_nfev": 500,
                            "fold_strategy": "repeated_random",
                            "select_search_configuration": False,
                        },
                        "split_protocol": "matched_defi_pca",
                        "held_out_targets_available_to_selector": False,
                    },
                )
            finally:
                if prior is None:
                    os.environ.pop("HYPATIAX_ENGINE_SEED", None)
                else:
                    os.environ["HYPATIAX_ENGINE_SEED"] = prior
            expr = str(result.get("formula") or result.get("expression") or "")
            attempts = result.get("llm_attempt_info") or []
            record["llm_called"] = bool(
                result.get("llm_called") is True
                or any(isinstance(item, dict) and item.get("llm_called") is True for item in attempts)
            ) if arm == "hypatia" else False
            record["llm_attempted"] = bool(
                result.get("llm_attempted") is True
                or any(isinstance(item, dict) and item.get("llm_attempted") is True for item in attempts)
            ) if arm == "hypatia" else False
            record["llm_source"] = result.get("llm_source")
            record["llm_input_tokens"] = result.get("llm_input_tokens")
            record["llm_output_tokens"] = result.get("llm_output_tokens")
            if not expr or expr in {"N/A", "None"}:
                raise RuntimeError("hybrid_discovery_returned_no_formula")
            val_pred = _predict_discovered_candidate(
                result, X_val, variable_names, hybrid, engine, evaluate_expression
            )
            pred_candidate = _predict_discovered_candidate(
                result, X_test, variable_names, hybrid, engine, evaluate_expression
            )
            record["train_r2"] = result.get("r2")
        if val_pred.shape != y_val.shape or not np.isfinite(val_pred).all():
            raise ValueError("invalid training-only validation predictions")
        validation_r2 = float(r2_score(y_val, val_pred))
        baseline_pred = np.full(len(y_val), float(np.mean(y_fit)))
        baseline_r2 = float(r2_score(y_val, baseline_pred))
        if validation_r2 >= baseline_r2:
            pred = pred_candidate
            record["selected_predictor"] = "discovered_expression"
        else:
            pred = np.full(len(y_test), float(np.mean(y_fit)))
            record["selected_predictor"] = "training_mean_fallback"
        record["validation_r2"] = validation_r2
        if pred.shape != y_test.shape or not np.isfinite(pred).all():
            raise ValueError("invalid outer-test predictions")
        record.update(_metrics(y_test, pred))
        record["test_predictions"] = np.asarray(pred, dtype=float).tolist()
        record["validation_predictions"] = np.asarray(val_pred, dtype=float).tolist()
        record["expression"] = _restore_expression(expr, reverse)
        record["status"] = "completed"
    except Exception as exc:
        record["failure_category"] = f"{type(exc).__name__}:{exc}"
        record["traceback"] = traceback.format_exc(limit=8)
    record["elapsed_seconds"] = float(time.perf_counter() - started)
    return _safe_json(record)


def _split_checkpoint_dir(base_dir: Path, split: str) -> Path:
    """Keep resumable case checkpoints isolated between PCA split protocols."""
    if split not in {"4060", "8020"}:
        raise ValueError("split must be 4060 or 8020")
    return Path(base_dir) / split


def run(split: str, seed: int, output_dir: Path, cases_filter=None,
        niterations=DEFAULT_NITERATIONS, populations=DEFAULT_POPULATIONS,
        timeout=DEFAULT_TIMEOUT, family="all"):
    # Run both pre-registered PCA splits with identical seed/configuration.
    if split == "both":
        checkpoint_base = os.getenv("DEFI_STATS_CASE_CHECKPOINT_DIR", "")
        original_checkpoint_dir = checkpoint_base
        results = []
        try:
            for protocol in ("4060", "8020"):
                if checkpoint_base:
                    os.environ["DEFI_STATS_CASE_CHECKPOINT_DIR"] = str(
                        _split_checkpoint_dir(Path(checkpoint_base), protocol)
                    )
                results.append(run(
                    protocol, seed,
                    output_dir.parent / f"exp1_hypatiax_stats_{protocol}_seeds" / output_dir.name,
                    cases_filter, niterations, populations, timeout, family,
                ))
        finally:
            if original_checkpoint_dir:
                os.environ["DEFI_STATS_CASE_CHECKPOINT_DIR"] = original_checkpoint_dir
            else:
                os.environ.pop("DEFI_STATS_CASE_CHECKPOINT_DIR", None)
        return results
    if split not in {"4060", "8020"}:
        raise ValueError("split must be 4060 or 8020")
    if seed not in SEEDS:
        raise ValueError(f"seed must be one of {SEEDS}")
    if not LLM_MODEL:
        raise RuntimeError(
            "LLM_MODEL is required to run this experiment; invoke it through "
            "run_all.sh so config/repro.yaml supplies the protocol-owned value"
        )
    if not 0.0 <= LLM_TEMPERATURE <= 1.0:
        raise ValueError("LLM_TEMPERATURE must be between 0 and 1")
    benchmark, Protocol, PySRRegressor, engine, evaluate_expression = _load_dependencies()
    protocol = Protocol()
    all_cases = benchmark._get_test_cases()
    family = str(family).upper() if str(family).lower() != "all" else "all"
    if family != "all":
        if family not in FAMILIES:
            raise ValueError(f"family must be all or one of {FAMILIES}")
        cases = cases_for_family(all_cases, family)
    else:
        cases = all_cases
    family_hash = manifest_sha256(all_cases)
    canonical_ordinals = {str(case["name"]): index + 1 for index, case in enumerate(all_cases)}
    if cases_filter:
        wanted = {str(x).lower() for x in cases_filter}
        cases = [c for c in cases if c["name"].lower() in wanted]
        if not cases:
            raise ValueError(f"no DeFi cases matched {sorted(wanted)}")
    test_size = 0.6 if split == "4060" else 0.2
    split_name = f"pca_{split}_pc1"
    output_dir.mkdir(parents=True, exist_ok=True)
    records = []
    source_provenance = _source_provenance()
    run_config = {
        "niterations": int(niterations),
        "populations": int(populations),
        "pysr_timeout_seconds": int(timeout),
        "llm_model": LLM_MODEL,
        "llm_temperature": float(LLM_TEMPERATURE),
        "hypatia_max_retries": int(os.getenv("HYPATIA_MAX_RETRIES", "2")),
        "llm_n_candidates": int(os.getenv("LLM_N_CANDIDATES", "3")),
        "equation_specific_candidate_shortcut": False,
    }
    checkpoint_dir_value = os.getenv("DEFI_STATS_CASE_CHECKPOINT_DIR", "")
    checkpoint_dir = Path(checkpoint_dir_value) if checkpoint_dir_value else None
    if checkpoint_dir is not None and family != "all" and os.getenv("DEFI_STATS_FORCE_RERUN", "false").lower() == "true":
        import subprocess
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        family_index = FAMILIES.index(family)
        removed = []
        for saved_path in checkpoint_dir.glob("*.json"):
            saved = json.loads(saved_path.read_text(encoding="utf-8"))
            saved_family = saved.get("family")
            if saved_family in FAMILIES and FAMILIES.index(saved_family) >= family_index:
                saved_path.unlink()
                removed.append(saved_path)
        if removed and os.getenv("DEFI_STATS_GIT_CHECKPOINT", "0") == "1":
            subprocess.run(["git", "add", "-A", str(checkpoint_dir)], check=True)
            staged = subprocess.run(["git", "diff", "--cached", "--quiet"])
            if staged.returncode != 0:
                subprocess.run(["git", "commit", "-m", f"invalidate DeFi {family}-and-later case checkpoints seed {seed}"], check=True)
                branch = os.environ["DEFI_STATS_CHECKPOINT_BRANCH"]
                subprocess.run(["git", "push", "origin", f"HEAD:refs/heads/{branch}"], check=True)
    for position, tc in enumerate(cases, 1):
        cached = None
        cached_by_arm = {}
        if checkpoint_dir is not None:
            cached = _load_case_checkpoint(
                checkpoint_dir, tc["name"], seed, split, family, family_hash,
                run_config,
            )
            if cached is not None:
                cached_by_arm = {str(row["arm"]): row for row in cached}
                if all(_is_reusable_completed_arm_record(cached_by_arm.get(arm), source_provenance) for arm in ARMS):
                    records.extend(cached_by_arm[arm] for arm in ARMS)
                    print(f"[{position}/{len(cases)}] {tc['name']} restored: all arm records are complete", flush=True)
                    continue
                print(
                    f"[{position}/{len(cases)}] {tc['name']} checkpoint has failed/incomplete arms; "
                    "recomputing only those arms",
                    flush=True,
                )
        case_record_start = len(records)
        preserve_cached_completed = True
        # Keep per-case random seeds identical to an uninterrupted 74-case run.
        ordinal = canonical_ordinals[str(tc["name"])]
        case_start = time.perf_counter()
        try:
            protocol_cases = protocol.load_test_data(tc["domain"], num_samples=tc["num_samples"])
            description, X, y, variable_names, metadata = benchmark._match_defi_protocol_case(tc["name"], protocol_cases)
            X = np.asarray(X, dtype=float)
            y = np.asarray(y, dtype=float).reshape(-1)
            if X.ndim != 2 or len(X) != len(y) or not np.isfinite(X).all() or not np.isfinite(y).all():
                raise ValueError("invalid generated DeFi dataset")
            train_idx, test_idx, split_meta = _split_indices(X, test_size, seed)
            val_fit_idx, val_idx = _validation_indices(
                X[train_idx], train_idx, split_meta["pc1_loadings"]
            )
            hashes = {
                "dataset_hash": _sha_array(np.column_stack([X, y])),
                "feature_hash": _sha_array(X),
                "target_hash": _sha_array(y),
                "train_index_hash": _sha_indices(train_idx),
                "validation_fit_index_hash": _sha_indices(val_fit_idx),
                "validation_index_hash": _sha_indices(val_idx),
                "test_index_hash": _sha_indices(test_idx),
            }
            # A failed arm can be retried only against the exact same generated
            # data and row partition. If regeneration differs, stop rather than
            # silently mixing observations from different datasets.
            for cached_row in cached_by_arm.values():
                for field, value in hashes.items():
                    previous = cached_row.get(field)
                    if previous is not None and previous != value:
                        preserve_cached_completed = False
                        raise ValueError(
                            f"cached DeFi case {tc['name']} {cached_row.get('arm')} "
                            f"has changed {field}; refusing partial recovery"
                        )
            X_train, y_train = X[train_idx], y[train_idx]
            X_test, y_test = X[test_idx], y[test_idx]
            fit_mask = np.isin(train_idx, val_fit_idx)
            val_mask = np.isin(train_idx, val_idx)
            X_fit, y_fit = X_train[fit_mask], y_train[fit_mask]
            X_val, y_val = X_train[val_mask], y_train[val_mask]
            safe_names, _ = _sanitize_names(variable_names)
            for arm in ARMS:
                cached_row = cached_by_arm.get(arm)
                if _is_reusable_completed_arm_record(cached_row, source_provenance):
                    records.append(cached_row)
                    print(
                        f"[reuse] {tc['name']} {arm}: preserving completed checkpoint result",
                        flush=True,
                    )
                    continue
                arm_seed = int(seed + ordinal * 1009)
                random.seed(arm_seed)
                np.random.seed(arm_seed % (2**32))
                record = _run_arm(
                    arm, X_fit.copy(), y_fit.copy(), X_val.copy(), y_val.copy(), X_test.copy(), y_test.copy(),
                    variable_names, tc["name"], tc["domain"], arm_seed,
                    evaluate_expression, engine, PySRRegressor,
                    niterations, populations, timeout,
                )
                records.append({
                    "experiment_id": f"exp1_hypatiax_stats_{split}_seeds",
                    "split_protocol": split_name,
                    "equation_id": tc["name"],
                    "equation_name": tc["name"],
                    "domain": tc["domain"],
                    "seed": int(seed),
                    "arm": arm,
                    "n_samples": int(len(X)),
                    "n_train": int(len(train_idx)),
                    "n_test": int(len(test_idx)),
                    "n_validation_fit": int(len(val_fit_idx)),
                    "n_validation": int(len(val_idx)),
                    "feature_names": list(variable_names),
                    "model_config": dict(run_config),
                    "source_provenance": source_provenance,
                    "pca_metadata": split_meta,
                    **hashes,
                    **record,
                })
            print(f"[{position}/{len(cases)}] {tc['name']} complete in {time.perf_counter()-case_start:.1f}s", flush=True)
        except Exception as exc:
            # Retain a terminal failure record for each arm; never silently omit a case.
            failure = f"{type(exc).__name__}:{exc}"
            for arm in ARMS:
                cached_row = cached_by_arm.get(arm)
                if preserve_cached_completed and _is_reusable_completed_arm_record(cached_row, source_provenance):
                    records.append(cached_row)
                    continue
                records.append({
                    "experiment_id": f"exp1_hypatiax_stats_{split}_seeds",
                    "split_protocol": split_name, "equation_id": tc["name"],
                    "equation_name": tc["name"], "domain": tc["domain"],
                    "source_provenance": source_provenance,
                    "seed": int(seed), "arm": arm, "status": "failed",
                    "failure_category": "dataset_or_split:" + failure,
                    "llm_enabled": arm == "hypatia",
                    "llm_called": False if arm != "hypatia" else None,
                    "equation_specific_candidate_shortcut": False,
                    "elapsed_seconds": float(time.perf_counter()-case_start),
                })
        if checkpoint_dir is not None:
            _persist_case_checkpoint(
                checkpoint_dir, tc["name"], seed, split, family, family_hash,
                run_config, records[case_record_start:],
            )
            print(f"[checkpoint] {tc['name']} persisted to Git", flush=True)
    import importlib.metadata
    import platform
    import pysr
    engine_file = ROOT / "hypatiax/tools/symbolic/hybrid_system_v50_2.py"
    payload = {
        "schema_version": 1,
        "experiment_id": f"exp1_hypatiax_stats_{split}_seeds",
        "split_protocol": split_name,
        "seed": int(seed),
        "expected_seeds": list(SEEDS),
        "arms": list(ARMS),
        "equation_count": len(cases),
        "record_count": len(records),
        "family": family,
        "family_case_names": [str(case["name"]) for case in cases],
        "family_manifest_sha256": family_hash,
        "source_provenance": source_provenance,
        "run_config": run_config,
        "environment": {
            "catalogue_source": "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py",
            "catalogue_sha256": hashlib.sha256(
                (ROOT / "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py").read_bytes()
            ).hexdigest(),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scikit_learn": __import__("sklearn").__version__,
            "pysr": getattr(pysr, "__version__", importlib.metadata.version("pysr")),
            "hybrid_engine_sha256": hashlib.sha256(engine_file.read_bytes()).hexdigest(),
            "llm_model": LLM_MODEL,
            "llm_temperature": float(LLM_TEMPERATURE),
            "dataset_generation": "canonical DeFiExperimentProtocol catalogue; generated once per equation and seed; shared across arms",
        },
        "records": records,
    }
    path = output_dir / f"exp1_hypatiax_stats_{split}_seed{seed}.json"
    path.write_text(json.dumps(_safe_json(payload), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(records)} arm records)", flush=True)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("4060", "8020", "both"), required=True,
                        help="Run PCA-directed 40/60, PCA-directed 80/20, or both protocols.")
    parser.add_argument("--seed", type=int, choices=SEEDS, required=True)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--case", action="append", dest="cases")
    parser.add_argument("--family", choices=("all", *FAMILIES), default="all",
                        help="Run all cases or one deterministic DeFi-74 family A-D.")
    parser.add_argument("--niterations", type=int, default=DEFAULT_NITERATIONS)
    parser.add_argument("--populations", type=int, default=DEFAULT_POPULATIONS)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    args = parser.parse_args()
    if args.split == "both":
        default_root = ROOT / "hypatiax/data/results/ablation" / f"seed{args.seed}"
    else:
        default_root = ROOT / "hypatiax/data/results/ablation" / f"exp1_hypatiax_stats_{args.split}_seeds" / f"seed{args.seed}"
    run(args.split, args.seed, args.output_dir or default_root, args.cases,
        args.niterations, args.populations, args.timeout, args.family)


if __name__ == "__main__":
    main()
