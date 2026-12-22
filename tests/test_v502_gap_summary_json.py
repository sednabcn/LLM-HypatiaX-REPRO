"""Regression tests for v50.2 gap-verification summary serialization."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

CI_DIR = Path(__file__).resolve().parents[1] / "scripts" / "ci"
if str(CI_DIR) not in sys.path:
    sys.path.insert(0, str(CI_DIR))

from run_exp2_hybrid_discovery_v502_gap_verification import _json_safe


def test_json_safe_normalizes_nested_numpy_scalars() -> None:
    payload = {
        "case": {
            "verified": np.bool_(True),
            "count": np.int64(3),
            "score": np.float64(0.875),
            "folds": [np.bool_(False), (np.int32(2), np.float32(0.5))],
        },
        "native": {"ok": True, "missing": None},
    }

    normalized = _json_safe(payload)
    encoded = json.dumps(normalized, allow_nan=False)
    decoded = json.loads(encoded)

    assert decoded == {
        "case": {
            "verified": True,
            "count": 3,
            "score": 0.875,
            "folds": [False, [2, 0.5]],
        },
        "native": {"ok": True, "missing": None},
    }
    assert type(normalized["case"]["verified"]) is bool
    assert type(normalized["case"]["count"]) is int
    assert type(normalized["case"]["score"]) is float


def test_json_safe_keeps_non_finite_values_for_strict_json_rejection() -> None:
    normalized = _json_safe({"score": np.float64(float("nan"))})

    try:
        json.dumps(normalized, allow_nan=False)
    except ValueError as exc:
        assert "Out of range float values" in str(exc)
    else:
        raise AssertionError("strict JSON serialization must reject NaN")
