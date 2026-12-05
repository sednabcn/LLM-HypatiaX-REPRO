from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from hypatiax.experiments.benchmarks.defi_benchmark_shared import (
    compute_metrics,
    pca_outer_split,
    random_outer_split,
)


def test_random_split_contract_is_seeded_and_disjoint():
    X = np.arange(200, dtype=float).reshape(100, 2)
    y = np.arange(100, dtype=float)
    first = random_outer_split(
        X, y, test_fraction=0.6, random_state=42,
        return_metadata=True, include_indices=True,
    )
    second = random_outer_split(
        X, y, test_fraction=0.6, random_state=42,
        return_metadata=True, include_indices=True,
    )
    X_train, y_train, X_test, y_test, meta = first
    assert np.array_equal(X_train, second[0])
    assert np.array_equal(X_test, second[2])
    assert len(X_train) == 40
    assert len(X_test) == 60
    assert set(meta["train_indices"]).isdisjoint(meta["test_indices"])
    assert sorted(meta["train_indices"] + meta["test_indices"]) == list(range(100))
    assert meta["test_fraction"] == 0.6
    assert len(y_train) == len(X_train)
    assert len(y_test) == len(X_test)


@pytest.mark.parametrize("fraction,expected_train,expected_test", [
    (0.6, 40, 60),
    (0.2, 80, 20),
])
def test_pca_split_contract_preserves_fraction_and_metadata(
    fraction, expected_train, expected_test
):
    X = np.column_stack((np.linspace(1.0, 100.0, 100), np.linspace(2.0, 200.0, 100)))
    y = X[:, 0] * 2.0 + X[:, 1]
    realized_method = (
        "outer_pca_pc1_projection" if fraction == 0.6
        else "primary_feature_percentile"
    )
    result = pca_outer_split(
        X, y, test_fraction=fraction, random_state=42,
        feature_names=["x1", "x2"], return_metadata=True,
        validation_split_realized_method=realized_method,
        include_validation_axis=(fraction == 0.6),
        enforce_fraction=(fraction == 0.2),
    )
    X_train, y_train, X_test, y_test, metadata = result
    assert len(X_train) == expected_train
    assert len(X_test) == expected_test
    assert metadata["test_fraction"] == fraction
    assert metadata["split_protocol"] == ("pca_40_60_pc1" if fraction == 0.6 else "pca_80_20_pc1")
    assert metadata["validation_split_realized_method"] == realized_method
    assert metadata["split_is_transductive"] is True
    assert len(y_train) == expected_train
    assert len(y_test) == expected_test
    if fraction == 0.6:
        assert metadata["validation_split_axis"] == "outer_pca_pc1"
    else:
        assert "validation_split_axis" not in metadata


def test_shared_metrics_use_canonical_r2_callback():
    truth = np.array([1.0, 2.0, 3.0])
    pred = np.array([1.0, 2.0, 4.0])
    called = []

    def canonical_r2(y_true, y_pred):
        called.append((y_true.copy(), y_pred.copy()))
        return 0.75, "canonical"

    metrics = compute_metrics(truth, pred, canonical_r2)
    assert metrics == {
        "r2": 0.75,
        "mae": pytest.approx(1.0 / 3.0),
        "rmse": pytest.approx((1.0 / 3.0) ** 0.5),
        "mape": pytest.approx((1.0 / (3.0 + 1e-8)) / 3.0),
    }
    assert len(called) == 1


@pytest.mark.parametrize("filename", [
    "hypatiax_defi_benchmark_v3c.py",
    "hypatiax_defi_benchmark_v3c_4060.py",
    "hypatiax_defi_benchmark_pca.py",
    "hypatiax_defi_benchmark_pca_8020.py",
])
def test_exp1_entrypoints_delegate_shared_metric_and_split_contract(filename):
    root = Path(__file__).resolve().parents[3]
    path = root / "hypatiax" / "experiments" / "benchmarks" / filename
    tree = ast.parse(path.read_text(encoding="utf-8"))
    source = path.read_text(encoding="utf-8")
    assert "_shared_compute_metrics" in source
    if "pca" in filename:
        assert "_shared_pca_outer_split" in source
    else:
        assert "_shared_random_outer_split" in source
    # Ensure the benchmark remains syntactically valid without importing LLM/NN dependencies.
    compile(tree, str(path), "exec")
