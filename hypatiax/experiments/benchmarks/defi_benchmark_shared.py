"""Shared, protocol-parameterized helpers for the Exp1 DeFi benchmarks.

The benchmark entrypoints intentionally select different outer split protocols.
This module centralizes the mechanics while keeping each protocol's parameters
explicit and preserving the historical return/metadata contracts.
"""
from __future__ import annotations

import math
from typing import Callable

import numpy as np
from hypatiax.tools.utils.pca_split_utils import pca_directed_split


def compute_metrics(y_true, y_pred, r2_checked: Callable) -> dict:
    """Return the canonical DeFi metric record using the shared R² policy."""
    truth = np.asarray(y_true)
    pred = np.asarray(y_pred)
    if truth.shape != pred.shape:
        raise ValueError(f"metric_shape_mismatch: y_true={truth.shape}, y_pred={pred.shape}")
    err = truth - pred
    r2 = float(r2_checked(truth, pred)[0])
    return {
        "r2": r2,
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "mape": float(np.mean(np.abs(err / (np.abs(truth) + 1e-8)))),
    }


def random_outer_split(
    X, y, *, test_fraction: float, random_state: int,
    return_metadata: bool = False, include_indices: bool = False,
):
    """Seeded random outer split shared by random 40/60 and 80/20 Exp1."""
    X = np.asarray(X)
    y = np.asarray(y)
    if X.ndim < 2 or len(X) != len(y):
        raise ValueError("random_split_requires_aligned_2d_features_and_targets")
    n_rows = len(X)
    if n_rows < 2:
        raise ValueError("random_split_requires_at_least_two_rows")
    fraction = float(test_fraction)
    if not 0.0 < fraction < 1.0:
        raise ValueError("test_fraction_must_be_between_zero_and_one")
    seed = int(random_state)
    permutation = np.random.RandomState(seed).permutation(n_rows)
    n_test = max(1, int(math.ceil(fraction * n_rows)))
    test_indices = permutation[:n_test]
    train_indices = permutation[n_test:]
    if not len(train_indices):
        raise ValueError("random_split_requires_nonempty_train_and_test")
    result = (X[train_indices], y[train_indices], X[test_indices], y[test_indices])
    if not return_metadata:
        return result
    metadata = {
        "requested_method": "random_permutation",
        "realized_method": "random_permutation",
        "random_state": seed,
        "shuffle": True,
        "test_fraction": fraction,
        "selection_rule": (
            f"seeded_random_permutation; first ceil({fraction:.1f}*n) rows held out"
        ),
        "validation_split_var_idx": 0,
        "validation_split_type": "high",
        "train_size": int(len(train_indices)),
        "test_size": int(len(test_indices)),
    }
    if include_indices:
        metadata["train_indices"] = train_indices.astype(int).tolist()
        metadata["test_indices"] = test_indices.astype(int).tolist()
    return (*result, metadata)


def pca_outer_split(
    X, y, *, test_fraction: float, random_state: int,
    feature_names=None, return_metadata: bool = False,
    validation_split_realized_method: str,
    include_validation_axis: bool = False,
    enforce_fraction: bool = False,
):
    """Shared PCA-PC1 outer split adapter preserving each variant's metadata."""
    seed = int(random_state)
    X_train, X_test, y_train, y_test, pca_metadata = pca_directed_split(
        X, y, test_size=float(test_fraction), random_state=seed,
        feature_names=feature_names, return_metadata=True,
    )
    n_train, n_test = len(X_train), len(X_test)
    realized_fraction = n_test / max(1, n_train + n_test)
    if enforce_fraction and abs(realized_fraction - float(test_fraction)) > 0.05:
        raise ValueError(
            f"PCA split realized test fraction {realized_fraction:.3f} "
            f"(train={n_train}, test={n_test}); expected ~{float(test_fraction):.2f}"
        )
    result = (X_train, y_train, X_test, y_test)
    if not return_metadata:
        return result
    train_fraction = 1.0 - float(test_fraction)
    # Set the canonical fraction label at the adapter boundary so legacy utility metadata cannot leak a stale label into new records.
    train_percent = int(round(train_fraction * 100))
    test_percent = int(round(float(test_fraction) * 100))
    metadata = {
        **pca_metadata,
        "split_protocol": f"pca_{train_percent}_{test_percent}_pc1",
        "requested_method": "pca_pc1_order",
        "realized_method": "pca_pc1_order",
        "random_state": seed,
        "shuffle": False,
        "test_fraction": float(test_fraction),
        "selection_rule": (
            "stable ascending oriented PC1; "
            f"lowest {train_fraction:.0%} train, highest {float(test_fraction):.0%} test"
        ),
        "validation_split_var_idx": 0,
        "validation_split_type": "high",
        "validation_split_realized_method": validation_split_realized_method,
        "train_size": int(n_train),
        "test_size": int(n_test),
    }
    if include_validation_axis:
        metadata["validation_split_axis"] = "outer_pca_pc1"
    return (*result, metadata)
