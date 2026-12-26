import numpy as np
import pytest

from hypatiax.experiments.benchmarks.exp2_metric_audit import (
    build_metric_audit_dataset,
    float64_matrix_sha256,
    float64_vector_sha256,
)


def test_builds_row_aligned_audit_dataset_with_stable_hashes():
    X = np.array([[1.0], [2.0], [3.0]])
    y = np.array([2.0, 4.0, 6.0])
    result = build_metric_audit_dataset(X, y, ["f"])
    assert result["row_ids"] == [0, 1, 2]
    assert result["row_count"] == 3
    assert result["y_true"] == [2.0, 4.0, 6.0]
    assert result["X_sha256"] == float64_matrix_sha256(X)
    assert result["y_true_sha256"] == float64_vector_sha256(y)


@pytest.mark.parametrize("X,y,names", [
    ([[1.0], [2.0]], [1.0], ["x"]),
    ([[1.0, 2.0], [2.0, 3.0]], [1.0, 2.0], ["x"]),
    ([[1.0], [float("nan")]], [1.0, 2.0], ["x"]),
    ([[1.0], [2.0]], [3.0, 3.0], ["x"]),
])
def test_rejects_invalid_audit_dataset(X, y, names):
    with pytest.raises(ValueError):
        build_metric_audit_dataset(X, y, names)
