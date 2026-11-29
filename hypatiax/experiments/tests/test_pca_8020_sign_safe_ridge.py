"""Offline regressions for the PCA 80/20 sign-safe Ridge fallback."""

import numpy as np

from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_pca_8020 as bench


def test_signed_polynomial_features_preserve_negative_and_zero_inputs():
    X = np.array([[-2.0, 0.0], [1.5, -3.0]])
    features = bench._signed_polynomial_features(X)

    assert features.shape == (2, 5)
    np.testing.assert_allclose(
        features,
        np.array([
            [-2.0, 0.0, 4.0, 0.0, 0.0],
            [1.5, -3.0, 2.25, -4.5, 9.0],
        ]),
    )


def test_signed_polynomial_ridge_is_selected_on_training_edge_only(monkeypatch):
    class ConstantMLP(bench.nn.Module):
        def __init__(self, in_dim, hidden=None):
            super().__init__()
            self.bias = bench.nn.Parameter(bench.torch.tensor([0.0]))

        def forward(self, x):
            return self.bias.expand(x.shape[0], 1)

    monkeypatch.setattr(bench, "_MLP", ConstantMLP)

    x0 = np.linspace(-1.0, 1.0, 60)
    x1 = 0.7 * np.sin(2.3 * x0) - 0.1
    X_train = np.column_stack([x0, x1])
    y_train = 10.0 + 2.0 * x0**2 + 0.5 * x0 * x1 + 1.5 * x1**2

    x0_test = np.linspace(1.05, 1.4, 16)
    x1_test = 0.7 * np.sin(2.3 * x0_test) - 0.1
    X_test = np.column_stack([x0_test, x1_test])
    y_test = 10.0 + 2.0 * x0_test**2 + 0.5 * x0_test * x1_test + 1.5 * x1_test**2

    result = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test,
        epochs=4, hidden=[8], seed=31, max_time_s=30,
        augment=False, patience=4,
        split_metadata={"validation_split_var_idx": 0, "validation_split_type": "high"},
    )

    assert result["success"] is True
    assert result["signed_polynomial_ridge_eligible"] is True
    assert result["signed_polynomial_ridge_edge_r2"] > 0.99
    assert result["selected_model"] == "signed_polynomial_ridge"
    assert result["abstained"] is True
    assert np.isfinite(result["y_pred_train"]).all()
    assert np.isfinite(result["y_pred_test"]).all()
    assert result["test_r2"] > 0.95


def test_polynomial_candidate_selection_does_not_depend_on_outer_test_labels(monkeypatch):
    class ConstantMLP(bench.nn.Module):
        def __init__(self, in_dim, hidden=None):
            super().__init__()
            self.bias = bench.nn.Parameter(bench.torch.tensor([0.0]))

        def forward(self, x):
            return self.bias.expand(x.shape[0], 1)

    monkeypatch.setattr(bench, "_MLP", ConstantMLP)
    x0 = np.linspace(-1.0, 1.0, 48)
    x1 = np.sin(2.0 * x0)
    X_train = np.column_stack([x0, x1])
    y_train = 5.0 + x0**2 + 0.4 * x0 * x1 + x1**2
    X_test = np.column_stack([np.linspace(1.1, 1.5, 12), np.linspace(-0.2, 0.2, 12)])
    y_test = 5.0 + X_test[:, 0]**2 + 0.4 * X_test[:, 0] * X_test[:, 1] + X_test[:, 1]**2

    kwargs = dict(
        epochs=3, hidden=[8], seed=19, max_time_s=30, augment=False, patience=3,
        split_metadata={"validation_split_var_idx": 0, "validation_split_type": "high"},
    )
    first = bench._train_and_eval_nn(X_train, y_train, X_test, y_test, **kwargs)
    changed = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test + np.linspace(100.0, 200.0, len(y_test)), **kwargs
    )

    assert first["selected_model"] == changed["selected_model"]
    assert first["signed_polynomial_ridge_edge_r2"] == changed["signed_polynomial_ridge_edge_r2"]
    assert first["signed_polynomial_ridge_edge_r2"] > 0.99
