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
