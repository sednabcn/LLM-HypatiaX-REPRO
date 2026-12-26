import json

import numpy as np
import pytest

from hypatiax.experiments.benchmarks.exp2_metric_audit import (
    build_metric_audit_dataset,
    float64_vector_sha256,
)
from scripts.ci.audit_exp2_protocol_metrics import audit_protocol


def _protocol(tmp_path):
    X = np.array([[1.0], [2.0], [3.0], [4.0]])
    y = np.array([2.0, 4.0, 6.0, 8.0])
    dataset = build_metric_audit_dataset(X, y, ["x"])
    predictions = (y + np.array([0.0, 0.1, -0.1, 0.0])).tolist()
    residual = y - np.asarray(predictions)
    rmse = float(np.sqrt(np.mean(residual ** 2)))
    r2 = float(1.0 - np.sum(residual ** 2) / np.sum((y - y.mean()) ** 2))
    methods = {}
    for index in range(6):
        method = f"method_{index + 1}"
        methods[method] = {
            "success": True,
            "r2": r2,
            "rmse": rmse,
            "metadata": {
                "raw_component_predictions": {
                    "selected": {
                        "available": True,
                        "values": predictions,
                        "row_count": len(predictions),
                        "sha256": float64_vector_sha256(predictions),
                    }
                }
            },
        }
    payload = {
        "run_metadata": {"git_sha": "test-sha"},
        "tests": [{
            "description": "fixture equation",
            "metric_audit_dataset": dataset,
            "results": methods,
        }],
    }
    path = tmp_path / "protocol.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path, payload


def test_audits_six_aligned_method_metrics(tmp_path):
    path, _ = _protocol(tmp_path)
    result = audit_protocol(path)
    assert result["all_metrics_match"] is True
    assert result["method_metric_count"] == 6
    assert {row["row_count"] for row in result["results"]} == {4}


def test_rejects_tampered_target_vector_hash(tmp_path):
    path, payload = _protocol(tmp_path)
    payload["tests"][0]["metric_audit_dataset"]["y_true"][0] = 99.0
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="target vector hash mismatch"):
        audit_protocol(path)


def test_rejects_ambiguous_prediction_components(tmp_path):
    path, payload = _protocol(tmp_path)
    first = next(iter(payload["tests"][0]["results"].values()))
    first["metadata"]["raw_component_predictions"]["second"] = dict(
        first["metadata"]["raw_component_predictions"]["selected"]
    )
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="unambiguous available prediction vector"):
        audit_protocol(path)
