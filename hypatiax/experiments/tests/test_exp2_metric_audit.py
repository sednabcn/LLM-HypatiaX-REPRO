import json
import subprocess
import sys

import numpy as np
import pytest

from scripts.ci.audit_exp2_prediction_metrics import audit_record


def test_recomputes_r2_and_rmse_from_aligned_vectors():
    result = audit_record({
        "case_id": "fixture",
        "method": "method_6",
        "y_true": [1.0, 2.0, 3.0],
        "y_pred": [1.0, 2.0, 2.0],
        "reported_rmse": (1.0 / 3.0) ** 0.5,
        "reported_r2": 0.5,
    })
    assert result["recomputed_rmse"] == pytest.approx((1.0 / 3.0) ** 0.5)
    assert result["recomputed_r2"] == pytest.approx(0.5)


@pytest.mark.parametrize("record", [
    {"case_id": "x", "method": "m", "y_true": [1.0], "y_pred": [1.0]},
    {"case_id": "x", "method": "m", "y_true": [1.0, 2.0], "y_pred": [1.0]},
    {"case_id": "x", "method": "m", "y_true": [1.0, float("nan")], "y_pred": [1.0, 2.0]},
    {"case_id": "x", "method": "m", "y_true": [2.0, 2.0], "y_pred": [2.0, 2.0]},
])
def test_rejects_invalid_metric_inputs(record):
    with pytest.raises(ValueError):
        audit_record(record)


def test_rejects_reported_metric_mismatch():
    with pytest.raises(ValueError, match="rmse mismatch"):
        audit_record({
            "case_id": "x", "method": "m",
            "y_true": [1.0, 2.0, 3.0], "y_pred": [1.0, 2.0, 2.0],
            "reported_rmse": 99.0,
        })
