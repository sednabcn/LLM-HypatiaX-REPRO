"""Row-aligned metric audit dataset serialization for Exp2 protocol artifacts."""
from __future__ import annotations

import hashlib
from typing import Sequence

import numpy as np


def float64_vector_sha256(values) -> str:
    array = np.ascontiguousarray(np.asarray(values, dtype="<f8").reshape(-1))
    return hashlib.sha256(array.tobytes(order="C")).hexdigest()


def float64_matrix_sha256(values) -> str:
    array = np.ascontiguousarray(np.asarray(values, dtype="<f8"))
    if array.ndim != 2:
        raise ValueError("feature matrix must be two-dimensional")
    return hashlib.sha256(array.tobytes(order="C")).hexdigest()


def build_metric_audit_dataset(X, y, feature_names: Sequence[str]) -> dict:
    """Persist exact row order, features, targets, and integrity hashes.

    This is opt-in at the benchmark runner boundary. It deliberately rejects
    malformed/non-finite arrays rather than emitting an incomplete audit record.
    """
    features = np.asarray(X, dtype=np.float64)
    targets = np.asarray(y, dtype=np.float64).reshape(-1)
    names = [str(name) for name in feature_names]
    if features.ndim != 2 or features.shape[0] != targets.size:
        raise ValueError("feature/target row alignment mismatch")
    if features.shape[1] != len(names):
        raise ValueError("feature_names length does not match feature columns")
    if targets.size < 2:
        raise ValueError("metric audit dataset requires at least two rows")
    if not np.isfinite(features).all() or not np.isfinite(targets).all():
        raise ValueError("metric audit dataset contains non-finite values")
    if float(np.var(targets)) == 0.0:
        raise ValueError("metric audit target vector has zero variance")
    return {
        "schema_version": "exp2_metric_audit_dataset_v1",
        "row_count": int(targets.size),
        "row_ids": list(range(int(targets.size))),
        "feature_names": names,
        "X": features.tolist(),
        "X_sha256": float64_matrix_sha256(features),
        "y_true": targets.tolist(),
        "y_true_sha256": float64_vector_sha256(targets),
        "dtype": "float64-le",
        "row_order": "protocol_input_order",
    }
