"""Cross-seed stability audit for HDS nested training-fold structure search.

This module wraps the existing Hybrid/PySR fold-search path. It is diagnostic
only: it does not alter candidate selection, promote candidates, or inspect
far-target labels.
"""
from __future__ import annotations

import hashlib
from typing import Any, Iterable

import numpy as np

from .hybrid_fold_search import evaluate_nested_hybrid_structure_search_on_training_folds


def _range_summary(values: np.ndarray) -> dict:
    array = np.asarray(values, dtype=float)
    if array.ndim == 1:
        array = array.reshape(-1, 1)
    return {
        "row_count": int(array.shape[0]),
        "minimum": [float(value) for value in np.min(array, axis=0)],
        "maximum": [float(value) for value in np.max(array, axis=0)],
        "median": [float(value) for value in np.median(array, axis=0)],
        "std": [float(value) for value in np.std(array, axis=0)],
    }


def _expression_complexity(expression: str, variable_names: list[str]) -> dict:
    """Return descriptive SymPy operation counts; never use them for selection."""
    from hypatiax.tools.validation.safe_sympy_parser import parse_sympy_expression
    import sympy as sp

    parsed = parse_sympy_expression(expression.replace("^", "**"), variable_names)
    operators: dict[str, int] = {}
    for node in sp.preorder_traversal(parsed):
        if isinstance(node, sp.Add):
            key = "Add"
        elif isinstance(node, sp.Mul):
            key = "Mul"
        elif isinstance(node, sp.Pow):
            key = "Pow"
        elif isinstance(node, sp.Function):
            key = node.func.__name__
        else:
            continue
        operators[key] = operators.get(key, 0) + 1
    return {
        "expression_length": len(expression),
        "sympy_operation_count": int(sp.count_ops(parsed)),
        "operator_node_counts": dict(sorted(operators.items())),
        "free_symbol_count": len(parsed.free_symbols),
    }


def _fold_diagnostics(
    X: np.ndarray,
    y: np.ndarray,
    folds: tuple,
    result: dict,
    variable_names: list[str],
) -> list[dict]:
    """Join training-only fold ranges, fitted transforms, expressions and scores."""
    searches = {
        (int(item["repeat"]), int(item["fold"])): item
        for item in (result.get("fold_searches") or [])
    }
    metrics = {
        (int(item["repeat"]), int(item["fold"])): item
        for item in ((result.get("validation") or {}).get("fold_metrics") or [])
    }
    diagnostics = []
    for fold in folds:
        key = (int(fold.repeat), int(fold.fold))
        fit_idx = np.asarray(fold.train_indices, dtype=int)
        validation_idx = np.asarray(fold.validation_indices, dtype=int)
        if (
            fit_idx.size == 0
            or validation_idx.size == 0
            or np.any(fit_idx < 0)
            or np.any(validation_idx < 0)
            or np.any(fit_idx >= X.shape[0])
            or np.any(validation_idx >= X.shape[0])
            or np.intersect1d(fit_idx, validation_idx).size
        ):
            raise ValueError("fold indices must be non-empty, in-range, and disjoint")
        search = searches.get(key, {})
        metric = metrics.get(key, {})
        expression = str(search.get("expression") or "")
        names = list(search.get("variable_names") or variable_names)
        complexity = None
        complexity_error = None
        if expression:
            try:
                complexity = _expression_complexity(expression, names)
            except Exception as exc:
                complexity_error = f"{type(exc).__name__}: {exc}"[:240]
        transform = search.get("fit_transform_state") or {}
        diagnostics.append({
            "repeat": key[0],
            "fold": key[1],
            "strategy": str(getattr(fold, "strategy", "unknown")),
            "fit_index_min": int(np.min(fit_idx)),
            "fit_index_max": int(np.max(fit_idx)),
            "validation_index_min": int(np.min(validation_idx)),
            "validation_index_max": int(np.max(validation_idx)),
            "fit_feature_ranges": _range_summary(X[fit_idx]),
            "validation_feature_ranges": _range_summary(X[validation_idx]),
            "fit_target_range": _range_summary(y[fit_idx]),
            "validation_target_range": _range_summary(y[validation_idx]),
            "outer_x_log_flags": list(search.get("outer_x_log_flags") or []),
            "outer_y_log": search.get("outer_y_log"),
            "x_scales": list(transform.get("x_scales") or []),
            "y_std": transform.get("y_std"),
            "engineered_feature_count": (
                len(transform.get("gm_pairs") or [])
                + len(transform.get("ratio_pairs") or [])
                + len(transform.get("reciprocal_indices") or [])
            ),
            "search_seed": search.get("seed"),
            "expression": expression or None,
            "search_telemetry": search.get("search_telemetry"),
            "expression_complexity": complexity,
            "expression_complexity_error": complexity_error,
            "rmse": metric.get("rmse"),
            "normalized_rmse": metric.get("normalized_rmse"),
            "validation_size": metric.get("validation_size"),
            "diagnostic_scope": "internal_training_region_only",
        })
    return diagnostics


def evaluate_nested_structure_seed_stability(
    X_train: np.ndarray,
    y_train: np.ndarray,
    folds,
    *,
    seeds: Iterable[int],
    variable_names: list[str],
    equation_name: str,
    domain: str,
    base_config: Any,
    parsimony: float | None = None,
    fold_iterations: int = 20,
    fold_timeout_seconds: int = 20,
    allow_pow: bool | None = None,
    minimum_valid_folds: int = 2,
    minimum_structure_recurrence: int = 2,
    minimum_structure_recurrence_fraction: float = 0.5,
    minimum_seed_recurrence: int = 2,
    minimum_seed_recurrence_fraction: float = 0.5,
    budget_runtime: Any | None = None,
) -> dict:
    """Repeat fresh pure-PySR fold searches across seeds and report stability.

    The within-seed fold recurrence gate is passed through unchanged. A
    cross-seed match is counted only when that structure passed the existing
    within-seed gate for that seed. Cross-seed results never affect HDS
    candidate selection.
    """
    seed_values = tuple(int(value) for value in seeds)
    if len(seed_values) < 2:
        raise ValueError("at least two distinct seeds are required")
    if len(set(seed_values)) != len(seed_values):
        raise ValueError("seeds must be unique")
    if not 2 <= minimum_seed_recurrence <= len(seed_values):
        raise ValueError("minimum_seed_recurrence must be within the seed count")
    if not 0.0 < minimum_seed_recurrence_fraction <= 1.0:
        raise ValueError("minimum_seed_recurrence_fraction must be in (0, 1]")

    folds = tuple(folds)
    if not folds:
        raise ValueError("at least one precomputed training-only fold is required")
    X = np.asarray(X_train, dtype=float)
    y = np.asarray(y_train, dtype=float).reshape(-1)
    if X.ndim != 2 or X.shape[0] != y.size or not np.isfinite(X).all() or not np.isfinite(y).all():
        raise ValueError("training arrays must be finite, 2D, and aligned")

    seed_runs: list[dict] = []
    occurrences_by_signature: dict[str, list[dict]] = {}
    for seed in seed_values:
        if budget_runtime is not None and budget_runtime.expired():
            raise TimeoutError("shared discovery budget expired before next seed run")
        result = evaluate_nested_hybrid_structure_search_on_training_folds(
            X,
            y,
            folds,
            variable_names=variable_names,
            equation_name=equation_name,
            domain=domain,
            base_config=base_config,
            parsimony=parsimony,
            seed=seed,
            fold_iterations=fold_iterations,
            fold_timeout_seconds=fold_timeout_seconds,
            allow_pow=allow_pow,
            minimum_valid_folds=minimum_valid_folds,
            minimum_structure_recurrence=minimum_structure_recurrence,
            minimum_structure_recurrence_fraction=minimum_structure_recurrence_fraction,
            budget_runtime=budget_runtime,
        )
        matching = result.get("structure_matching") or {}
        structures = matching.get("structures") or []
        seen: set[str] = set()
        for structure in structures:
            signature = structure.get("canonical_structure")
            if not isinstance(signature, str) or not signature or signature in seen:
                continue
            seen.add(signature)
            occurrences_by_signature.setdefault(signature, []).append({
                "seed": seed,
                "within_seed_eligible": structure.get("eligible") is True,
                "fold_recurrence_count": structure.get("recurrence_count"),
                "fold_recurrence_fraction": structure.get("recurrence_fraction"),
                "mean_normalized_rmse": structure.get("mean_normalized_rmse"),
                "worst_normalized_rmse": structure.get("worst_normalized_rmse"),
                "folds": structure.get("folds", []),
            })
        seed_runs.append({
            "seed": seed,
            "status": matching.get("status"),
            "fold_search_count": len(result.get("fold_searches") or []),
            "valid_fold_count": (result.get("validation") or {}).get("valid_fold_count"),
            "structures": structures,
            "fold_diagnostics": _fold_diagnostics(
                X, y, folds, result, variable_names
            ),
            "unmatched_folds": matching.get("unmatched_folds", []),
            "far_test_data_used": result.get("far_test_data_used") is True,
            "llm_enabled_in_fold_search": result.get("llm_enabled_in_fold_search") is True,
        })

    cross_seed_structures = []
    for signature, occurrences in occurrences_by_signature.items():
        eligible = [item for item in occurrences if item["within_seed_eligible"]]
        recurrence = len(eligible)
        fraction = recurrence / len(seed_values)
        cross_seed_structures.append({
            "structure_id": hashlib.sha256(signature.encode("utf-8")).hexdigest()[:16],
            "canonical_structure": signature,
            "seed_recurrence_count": recurrence,
            "seed_recurrence_fraction": fraction,
            "stable_across_seeds": bool(
                recurrence >= minimum_seed_recurrence
                and fraction >= minimum_seed_recurrence_fraction
            ),
            "seed_occurrences": occurrences,
            "selection_role": "diagnostic_only_not_candidate_promotion",
        })
    cross_seed_structures.sort(key=lambda item: (
        not item["stable_across_seeds"],
        -item["seed_recurrence_count"],
        item["structure_id"],
    ))
    stable_found = any(item["stable_across_seeds"] for item in cross_seed_structures)
    return {
        "schema": "hds_nested_structure_seed_stability_v1",
        "status": "stable_structure_observed" if stable_found else "NO_STABLE_STRUCTURE_ACROSS_SEEDS",
        "seeds": list(seed_values),
        "seed_count": len(seed_values),
        "minimum_seed_recurrence": minimum_seed_recurrence,
        "minimum_seed_recurrence_fraction": minimum_seed_recurrence_fraction,
        "within_seed_recurrence_policy": {
            "minimum_recurrence": minimum_structure_recurrence,
            "minimum_recurrence_fraction": minimum_structure_recurrence_fraction,
        },
        "seed_runs": seed_runs,
        "cross_seed_structures": cross_seed_structures,
        "cross_seed_evidence_changes_selection": False,
        "candidate_promotion_performed": False,
        "far_test_data_used": False,
        "llm_provider_called": False,
        "fold_search_engine": "pure_pysr",
        "interpretation": (
            "Cross-seed recurrence is a search-stability diagnostic only. It is "
            "not a candidate-specific validation score or a reason to relax the "
            "existing within-seed recurrence gate."
        ),
    }
