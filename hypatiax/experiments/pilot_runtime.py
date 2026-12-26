"""Runtime boundary for query-aware pilot arms.

Arm callbacks receive training arrays and unlabeled query coordinates only.
Query targets are held by this coordinator and released to the scorer only
after every arm's prediction artifact has been frozen successfully.
"""
from __future__ import annotations

import hashlib
import json
from types import MappingProxyType
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ArmInputs:
    train_x: np.ndarray
    train_y: np.ndarray
    query_x: np.ndarray


def _readonly_copy(values):
    result = np.array(values, copy=True)
    result.setflags(write=False)
    return result


def _canonical_prediction_digest(predictions):
    payload = {
        key: np.asarray(value, dtype=float).reshape(-1).tolist()
        for key, value in sorted(predictions.items())
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def run_matched_arms(*, train_x, train_y, query_x, query_y, arms,
                     freeze_predictions, score_predictions):
    """Run arms without exposing query_y; freeze all predictions before scoring.

    freeze_predictions(predictions, digest) must durably persist the prediction
    bundle and return truthy. score_predictions(predictions, query_y) is called
    only after that acknowledgement. Exceptions fail closed before target release.
    """
    tx = _readonly_copy(train_x)
    ty = _readonly_copy(train_y)
    qx = _readonly_copy(query_x)
    sealed_y = _readonly_copy(query_y)
    if len(tx) != len(ty) or len(qx) != len(sealed_y):
        raise ValueError("train/query feature and target row counts do not match")
    if not arms or set(arms) != {"P", "N", "H"}:
        raise ValueError("exactly the P, N, and H arm callbacks are required")

    predictions = {}
    for name in ("P", "N", "H"):
        # Fresh read-only copies prevent one arm mutating another arm's inputs.
        inputs = ArmInputs(_readonly_copy(tx), _readonly_copy(ty), _readonly_copy(qx))
        pred = np.asarray(arms[name](inputs), dtype=float).reshape(-1)
        if len(pred) != len(qx) or not np.isfinite(pred).all():
            raise ValueError(f"arm {name} returned invalid or non-finite query predictions")
        predictions[name] = pred.copy()

    for value in predictions.values():
        value.setflags(write=False)
    frozen_predictions = MappingProxyType(predictions)
    digest = _canonical_prediction_digest(frozen_predictions)
    if not freeze_predictions(frozen_predictions, digest):
        raise RuntimeError("prediction bundle was not durably frozen; query targets remain sealed")
    # The only target-bearing call occurs after the immutable prediction digest
    # has been acknowledged by the persistence layer.
    return score_predictions(frozen_predictions, sealed_y.copy()), digest
