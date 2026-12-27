"""Leakage-safe fold-local Hybrid/PySR search used by Exp2.

The adapter mirrors HybridDiscoverySystem's outer signed-log transform and
SymbolicEngine's fold-fitted X scaling plus GM/ratio feature engineering.
Each fold gets a fresh pure-PySR engine; LLM guidance is reserved for the
single final full-training discovery after a search configuration is chosen.
"""
from __future__ import annotations

import copy
import os
from typing import Any

import numpy as np

from .symbolic_engine import DiscoveryConfig, SymbolicEngine
from .training_validation import (
    FoldFeaturePreprocessor,
    evaluate_candidate_on_training_folds,
    make_symbolic_refit_predictor,
    make_training_folds,
)
from .pysr_training_search import evaluate_pysr_search_on_training_folds
from .structural_matching import match_fold_discovered_structures
from .pysr_strategy_selection import (
    TrainingOnlySearchSelection,
    select_pysr_search_strategy_on_training_folds,
)


def _signed_log10(values: np.ndarray) -> np.ndarray:
    return np.sign(values) * np.log10(np.abs(values) + 1.0)


def _outer_log_flags(X: np.ndarray, y: np.ndarray) -> tuple[list[bool], bool]:
    """Fit HybridDiscoverySystem's outer log flags on this fold's fit rows."""
    flags: list[bool] = []
    for column in range(X.shape[1]):
        values = np.abs(X[:, column])
        nonzero = values[np.isfinite(values) & (values != 0)]
        if nonzero.size < 2:
            flags.append(False)
            continue
        range_trigger = (
            np.log10(float(nonzero.max())) - np.log10(float(nonzero.min())) > 4
        )
        magnitude_trigger = float(np.median(nonzero)) > 1e5
        flags.append(bool(range_trigger or magnitude_trigger))
    y_abs = np.abs(y[np.isfinite(y) & (y != 0)])
    y_log = bool(
        y_abs.size >= 2
        and np.log10(float(y_abs.max())) - np.log10(float(y_abs.min())) > 4
    )
    return flags, y_log


class HybridFoldPySRSearcher:
    """Fresh, fold-fitted PySR adapter with a frozen prediction transform."""

    def __init__(
        self,
        *,
        config: DiscoveryConfig,
        domain: str,
        variable_names: list[str],
        equation_name: str,
        seed: int,
        parsimony: float,
        fold_iterations: int,
        fold_timeout_seconds: int,
        allow_pow: bool | None = None,
    ):
        self.config = copy.deepcopy(config)
        self.domain = str(domain)
        self.variable_names = list(variable_names)
        self.equation_name = str(equation_name)
        self.seed = int(seed)
        self.parsimony = float(parsimony)
        self.fold_iterations = max(5, int(fold_iterations))
        self.fold_timeout_seconds = max(1, int(fold_timeout_seconds))
        self.allow_pow = allow_pow
        self.engine: SymbolicEngine | None = None
        self.expression: str | None = None
        self.x_log_flags: list[bool] = []
        self.y_log = False
        self.fit_variable_names = list(self.variable_names)
        self.fit_expression: str | None = None
        self.fit_transform_state: dict[str, Any] | None = None
        self.search_telemetry: dict[str, Any] | None = None

    def fit(self, X: np.ndarray, y: np.ndarray):
        X_fit = np.asarray(X, dtype=float)
        y_fit = np.asarray(y, dtype=float).reshape(-1)
        if X_fit.ndim != 2 or X_fit.shape[1] != len(self.variable_names):
            raise ValueError("fold feature schema does not match variable_names")
        if X_fit.shape[0] != y_fit.size or X_fit.shape[0] < 4:
            raise ValueError("fold fitting arrays are misaligned or too small")
        if not np.isfinite(X_fit).all() or not np.isfinite(y_fit).all():
            raise ValueError("fold fitting arrays must be finite")

        self.x_log_flags, self.y_log = _outer_log_flags(X_fit, y_fit)
        if self.equation_name.strip().lower() == "arrhenius" and self.variable_names.count("T") == 1:
            self.x_log_flags[self.variable_names.index("T")] = False
        X_engine = X_fit.copy()
        for index, enabled in enumerate(self.x_log_flags):
            if enabled:
                X_engine[:, index] = _signed_log10(X_engine[:, index])
        y_engine = _signed_log10(y_fit) if self.y_log else y_fit.copy()

        cfg = copy.deepcopy(self.config)
        cfg.niterations = min(int(cfg.niterations), self.fold_iterations)
        cfg.populations = min(int(cfg.populations), 5)
        cfg.pysr_timeout = self.fold_timeout_seconds
        cfg.parsimony = self.parsimony
        allow_pow = self.allow_pow
        if allow_pow is None:
            allow_pow = bool(np.isfinite(X_engine).all() and np.min(X_engine) >= 0.0)
        binary = list(cfg.binary_operators or [])
        if allow_pow and "pow" not in binary:
            binary.append("pow")
        elif not allow_pow and "pow" in binary:
            binary.remove("pow")
        cfg.binary_operators = binary

        # PySR warns that an unconstrained power operator can create
        # arbitrarily complex exponent subtrees. Keep the base unrestricted
        # but cap exponent complexity at one node (constant or variable).
        # Preserve any caller-supplied power constraint.
        constraints = copy.deepcopy(getattr(cfg, "constraints", {}) or {})
        if "pow" in binary:
            # PySR keys constraints by the configured operator name. This
            # adapter registers the power operator as "pow", so "^" is only
            # accepted as a compatibility alias from callers and normalized.
            if "pow" not in constraints:
                if "^" in constraints:
                    constraints["pow"] = constraints.pop("^")
                else:
                    constraints["pow"] = (-1, 1)
        cfg.constraints = constraints

        self.engine = SymbolicEngine(config=cfg, domain=self.domain)
        env_keys = ("PYSR_TIMEOUT", "N_ITERATIONS", "POPULATIONS")
        old_env = {key: os.environ.get(key) for key in env_keys}
        os.environ["PYSR_TIMEOUT"] = str(self.fold_timeout_seconds)
        os.environ["N_ITERATIONS"] = str(cfg.niterations)
        os.environ["POPULATIONS"] = str(cfg.populations)
        try:
            result = self.engine.discover(
                X_engine,
                y_engine,
                variable_names=self.variable_names,
                equation_name=self.equation_name,
                random_state=self.seed,
                **(
                    {"reciprocal_feature_names": ["T"]}
                    if self.equation_name.strip().lower() == "arrhenius"
                    and self.variable_names.count("T") == 1
                    else {}
                ),
            )
        finally:
            for key, value in old_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        expression = str((result or {}).get("expression") or "").strip()
        if (
            not expression
            or expression in {"DISCOVERY_FAILED", "NO_VALID_EQUATIONS", "VALIDATION_FAILED"}
            or getattr(self.engine, "_last_fold_transform_state", None) is None
        ):
            raise RuntimeError("fold-local SymbolicEngine search produced no usable model")
        self.expression = expression
        _fit_state = getattr(self.engine, "_last_fold_transform_state", None) or {}
        self.fit_expression = str((result or {}).get("fit_expression") or "").strip() or None
        self.fit_transform_state = copy.deepcopy(_fit_state)
        _telemetry = getattr(self.engine, "_last_search_telemetry", None)
        self.search_telemetry = {
            "effective_pysr_config": copy.deepcopy(_telemetry) if isinstance(_telemetry, dict) else None,
            "engine_trace": [str(item) for item in (getattr(self.engine, "_last_trace", []) or [])],
            "fit_transform_state": copy.deepcopy(_fit_state),
            "outer_x_log_flags": list(self.x_log_flags),
            "outer_y_log": bool(self.y_log),
        }
        _feature_names = _fit_state.get("feature_names")
        if isinstance(_feature_names, (list, tuple)) and _feature_names:
            self.fit_variable_names = [str(name) for name in _feature_names]
        return self

    def get_best(self) -> dict[str, str]:
        if not self.expression:
            raise ValueError("fold search has not produced an equation")
        return {"equation": self.expression}

    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.engine is None:
            raise ValueError("fold searcher is not fitted")
        X_validation = np.asarray(X, dtype=float).copy()
        if X_validation.ndim != 2 or X_validation.shape[1] != len(self.x_log_flags):
            raise ValueError("validation feature schema differs from fold fit schema")
        for index, enabled in enumerate(self.x_log_flags):
            if enabled:
                X_validation[:, index] = _signed_log10(X_validation[:, index])
        prediction = np.asarray(
            self.engine.predict_fold_validation(X_validation), dtype=float
        ).reshape(-1)
        if self.y_log:
            exponent = np.clip(np.abs(prediction), 0.0, 308.0)
            prediction = np.sign(prediction) * (np.power(10.0, exponent) - 1.0)
        if prediction.shape != (X_validation.shape[0],) or not np.isfinite(prediction).all():
            raise FloatingPointError("fold-local Hybrid/PySR prediction is invalid")
        return prediction



def extract_identity_safe_fold_promotions(
    fold_searches: list[dict], variable_names: list[str], *, audit: dict | None = None
) -> list[dict]:
    """Return unique fold winners provably expressed in raw input/output coordinates.

    Fail closed on every non-identity transform. Audit counts are per fold
    search, while the returned promotions are unique expressions. The optional
    audit also retains a compact, serializable record for every fold winner.
    """
    names = [str(name) for name in variable_names]
    by_expression = {}
    audit_counts = audit if audit is not None else {}
    audit_counts.setdefault("identity_safe_fold_searches", 0)
    audit_counts.setdefault("ineligible_transform_contract", 0)
    fold_audit = audit_counts.setdefault("fold_search_audit", [])

    def identity_safety_reason(item):
        if not isinstance(item, dict):
            return "invalid_fold_search_record"
        state = item.get("fit_transform_state")
        if not isinstance(state, dict):
            return "missing_fit_transform_state"
        flags = item.get("outer_x_log_flags")
        if not isinstance(flags, list) or len(flags) != len(names):
            return "missing_or_misaligned_input_log_flags"
        if any(flag is not False for flag in flags):
            return "nonidentity_input_log_transform"
        if item.get("outer_y_log") is not False:
            return "nonidentity_or_unknown_target_log_transform"
        scales = state.get("x_scales")
        if not isinstance(scales, list) or len(scales) != len(names):
            return "missing_or_misaligned_input_scales"
        try:
            if not all(float(value) == 1.0 for value in scales):
                return "nonidentity_input_scale"
            if float(state.get("y_std")) != 1.0:
                return "nonidentity_or_unknown_target_scale"
        except (TypeError, ValueError, OverflowError):
            return "invalid_scale_metadata"
        if state.get("gm_pairs") or state.get("ratio_pairs") or state.get("reciprocal_indices"):
            return "engineered_features_present"
        if state.get("input_feature_count") != len(names):
            return "raw_input_feature_count_mismatch"
        if list(state.get("feature_names") or []) != names:
            return "raw_feature_names_mismatch"
        if list(item.get("fit_variable_names") or []) != names:
            return "fit_variable_names_mismatch"
        expression = str(item.get("fit_expression") or "").strip()
        if not expression:
            return "missing_fit_expression"
        if expression.startswith("["):
            return "unsupported_expression_schema"
        return None

    for item in fold_searches or []:
        reason = identity_safety_reason(item)
        state = item.get("fit_transform_state") if isinstance(item, dict) else None
        expression = (
            str(item.get("fit_expression") or "").strip()
            if isinstance(item, dict) else ""
        )
        fold_record = {
            "repeat": item.get("repeat") if isinstance(item, dict) else None,
            "fold": item.get("fold") if isinstance(item, dict) else None,
            "seed": item.get("seed") if isinstance(item, dict) else None,
            "fit_rows": item.get("fit_rows") if isinstance(item, dict) else None,
            "validation_rows": item.get("validation_rows") if isinstance(item, dict) else None,
            "expression": expression or None,
            "fit_variable_names": (
                list(item.get("fit_variable_names") or [])
                if isinstance(item, dict) else []
            ),
            "raw_space_eligible": reason is None,
            "eligibility_reason": reason or "identity_raw_space_contract_passed",
            "transform_contract": {
                "outer_x_log_flags": (
                    list(item.get("outer_x_log_flags") or [])
                    if isinstance(item, dict) else []
                ),
                "outer_y_log": item.get("outer_y_log") if isinstance(item, dict) else None,
                "x_scales": list(state.get("x_scales") or []) if isinstance(state, dict) else [],
                "y_std": state.get("y_std") if isinstance(state, dict) else None,
                "gm_pairs": list(state.get("gm_pairs") or []) if isinstance(state, dict) else [],
                "ratio_pairs": list(state.get("ratio_pairs") or []) if isinstance(state, dict) else [],
                "reciprocal_indices": list(state.get("reciprocal_indices") or []) if isinstance(state, dict) else [],
                "feature_names": list(state.get("feature_names") or []) if isinstance(state, dict) else [],
            },
        }
        fold_audit.append(fold_record)
        if reason is not None:
            audit_counts["ineligible_transform_contract"] += 1
            continue
        audit_counts["identity_safe_fold_searches"] += 1
        entry = by_expression.setdefault(expression, {
            "expression": expression,
            "fit_expression": expression,
            "variable_names": names,
            "fit_variable_names": list(item.get("fit_variable_names") or names),
            # The raw-space eligibility check above proves this is an identity
            # contract. Preserve the exact fitted state nevertheless: downstream
            # predictor reconstruction requires an explicit frozen mapping.
            "fit_transform_state": copy.deepcopy(state),
            "outer_x_log_flags": list(item.get("outer_x_log_flags") or []),
            "outer_y_log": False,
            "seed": item.get("seed"),
            "promotion_contract": "identity_raw_space_v1",
            "far_test_data_used": False,
            "fold_origins": [],
        })
        entry["fold_origins"].append({
            "repeat": item.get("repeat"),
            "fold": item.get("fold"),
            "seed": item.get("seed"),
            "fit_rows": item.get("fit_rows"),
            "validation_rows": item.get("validation_rows"),
        })
    promotions = list(by_expression.values())
    for promotion in promotions:
        promotion["recurrence_count"] = len(promotion["fold_origins"])
    return promotions


def build_fold_promotion_candidate_result(
    promotion: dict, *, seed: int, search_strategy: str
) -> dict:
    """Package a fold promotion for the v50.2 candidate pool.

    Keep the fitted expression schema and its frozen transform state together;
    downstream candidate replay must never receive a partial fit contract.
    """
    expression = str(promotion["expression"])
    variable_names = list(
        promotion.get("fit_variable_names") or promotion["variable_names"]
    )
    return {
        "expression": expression,
        "fit_expression": str(promotion.get("fit_expression") or expression),
        "fit_variable_names": variable_names,
        "fit_transform_state": copy.deepcopy(
            promotion.get("fit_transform_state")
        ),
        "outer_x_log_flags": list(promotion.get("outer_x_log_flags") or []),
        "outer_y_log": bool(promotion.get("outer_y_log", False)),
        "fold_local_promotion": dict(promotion),
        "source_provenance": [{
            "source": "pysr_search",
            "search_strategy": str(search_strategy),
            "seed": int(seed),
            "fold_origins": list(promotion.get("fold_origins") or []),
        }],
    }

def select_hybrid_search_configuration(
    X_train: np.ndarray,
    y_train: np.ndarray,
    *,
    variable_names: list[str],
    equation_name: str,
    domain: str,
    base_config: DiscoveryConfig,
    seed: int = 42,
    n_splits: int = 2,
    validation_fraction: float = 0.2,
    fold_iterations: int = 20,
    fold_timeout_seconds: int = 20,
    allow_pow: bool | None = None,
    max_mean_normalized_rmse: float | None = None,
    budget_runtime: Any | None = None,
    fold_strategy: str = "repeated_random",
) -> tuple[TrainingOnlySearchSelection, dict[str, float]]:
    """Choose a PySR parsimony configuration using only internal training folds."""
    X = np.asarray(X_train, dtype=float)
    y = np.asarray(y_train, dtype=float).reshape(-1)
    folds = make_training_folds(
        X.shape[0],
        n_splits=int(n_splits),
        n_repeats=1,
        validation_fraction=float(validation_fraction),
        seed=int(seed),
        strategy=str(fold_strategy),
    )

    base = float(base_config.parsimony)
    parsimony_by_strategy = {
        "baseline": base,
        "lower_parsimony": max(base * 0.5, 1e-6),
        "higher_parsimony": min(base * 2.0, 1.0),
    }
    factories: dict[str, Any] = {}
    for strategy_name, parsimony in parsimony_by_strategy.items():
        factories[strategy_name] = (
            lambda fold_seed, p=parsimony: HybridFoldPySRSearcher(
                config=base_config,
                domain=domain,
                variable_names=variable_names,
                equation_name=equation_name,
                seed=fold_seed,
                parsimony=p,
                fold_iterations=fold_iterations,
                fold_timeout_seconds=fold_timeout_seconds,
                allow_pow=allow_pow,
            )
        )

    selection = select_pysr_search_strategy_on_training_folds(
        factories,
        X,
        y,
        folds,
        seed=int(seed),
        minimum_valid_folds=len(folds),
        max_mean_normalized_rmse=max_mean_normalized_rmse,
        budget_runtime=budget_runtime,
    )
    return selection, parsimony_by_strategy


def evaluate_hybrid_candidate_on_training_folds(
    expression: str,
    candidate_variable_names: list[str],
    raw_feature_names: list[str],
    X_train: np.ndarray,
    y_train: np.ndarray,
    folds,
    *,
    minimum_valid_folds: int = 2,
    max_nfev: int = 500,
    budget_runtime: Any | None = None,
    identity_raw_space: bool = False,
):
    """Evaluate an engine-space candidate with all transforms learned per fold.

    Supports candidate schemas containing raw, geometric-mean, and directed
    ratio symbols. Feature pairs are reconstructed from the candidate schema;
    signed-log/scaling and target transforms are learned from each fit partition.
    """
    from .training_validation import evaluate_engine_candidate_on_training_folds

    return evaluate_engine_candidate_on_training_folds(
        expression,
        candidate_variable_names,
        raw_feature_names,
        X_train,
        y_train,
        tuple(folds),
        minimum_valid_folds=minimum_valid_folds,
        max_nfev=max_nfev,
        budget_runtime=budget_runtime,
        identity_raw_space=identity_raw_space,
    )



__all__ = [
    "HybridFoldPySRSearcher",
    "select_hybrid_search_configuration",
    "evaluate_hybrid_candidate_on_training_folds",
    "evaluate_nested_hybrid_structure_search_on_training_folds",
    "extract_identity_safe_fold_promotions",
    "build_fold_promotion_candidate_result",
]



def evaluate_nested_hybrid_structure_search_on_training_folds(
    X_train: np.ndarray,
    y_train: np.ndarray,
    folds,
    *,
    variable_names: list[str],
    equation_name: str,
    domain: str,
    base_config: DiscoveryConfig,
    parsimony: float | None = None,
    seed: int = 42,
    fold_iterations: int = 20,
    fold_timeout_seconds: int = 20,
    allow_pow: bool | None = None,
    minimum_valid_folds: int = 2,
    minimum_structure_recurrence: int = 2,
    minimum_structure_recurrence_fraction: float = 0.5,
    budget_runtime: Any | None = None,
) -> dict:
    """Run a fresh Hybrid/PySR structural search inside every training fold.

    Unlike fixed-expression coefficient refitting, each fold independently
    discovers its own symbolic structure using only that fold's fitting rows.
    The held-out partition is passed only to the fitted fold searcher's
    predict() method. This produces procedure-level nested validation evidence;
    it is not a candidate-specific score for an equation discovered later on
    the complete training region.
    """
    X = np.asarray(X_train, dtype=float)
    y = np.asarray(y_train, dtype=float).reshape(-1)
    fold_tuple = tuple(folds)
    if X.ndim != 2 or X.shape[0] != y.size:
        raise ValueError("X_train must be 2D and aligned with y_train")
    if X.shape[1] != len(variable_names):
        raise ValueError("variable_names do not match X_train columns")
    if not fold_tuple:
        raise ValueError("at least one training fold is required")
    if not np.isfinite(X).all() or not np.isfinite(y).all():
        raise ValueError("training arrays must contain only finite values")
    if minimum_valid_folds < 1 or minimum_valid_folds > len(fold_tuple):
        raise ValueError("minimum_valid_folds must be within the supplied fold count")

    selected_parsimony = (
        float(base_config.parsimony) if parsimony is None else float(parsimony)
    )

    def make_searcher(fold_seed: int):
        return HybridFoldPySRSearcher(
            config=base_config,
            domain=domain,
            variable_names=list(variable_names),
            equation_name=equation_name,
            seed=fold_seed,
            parsimony=selected_parsimony,
            fold_iterations=fold_iterations,
            fold_timeout_seconds=fold_timeout_seconds,
            allow_pow=allow_pow,
        )

    if budget_runtime is not None and budget_runtime.expired():
        raise TimeoutError("discovery wall-time budget expired before nested structure search")
    summary = evaluate_pysr_search_on_training_folds(
        make_searcher,
        X,
        y,
        fold_tuple,
        seed=int(seed),
        minimum_valid_folds=minimum_valid_folds,
        budget_runtime=budget_runtime,
    )
    if budget_runtime is not None and budget_runtime.expired():
        raise TimeoutError("nested fold searches returned after discovery wall-time deadline")
    result = summary.to_dict()
    structure_matching = match_fold_discovered_structures(
        result.get("fold_searches", []),
        (result.get("validation") or {}).get("fold_metrics", []),
        variable_names,
        minimum_recurrence=minimum_structure_recurrence,
        minimum_recurrence_fraction=minimum_structure_recurrence_fraction,
        total_fold_count=len(fold_tuple),
    )
    if budget_runtime is not None and budget_runtime.expired():
        raise TimeoutError("nested structure matching returned after discovery wall-time deadline")
    result.update({
        "structure_matching": structure_matching,
        "candidate_structures": structure_matching["structures"],
        "validation_design": "nested_fresh_symbolic_search_per_training_fold",
        "selection_role": "discovery_procedure_validation_only",
        "candidate_specific_score": False,
        "fold_structures_are_not_averaged": True,
        "structure_stability_is_diagnostic_only": True,
        "far_test_data_used": False,
        "llm_enabled_in_fold_search": False,
        "final_full_training_discovery_required": True,
    })
    return result


