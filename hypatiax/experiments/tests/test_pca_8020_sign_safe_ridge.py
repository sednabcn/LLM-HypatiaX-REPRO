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


def test_signed_physics_features_cover_ratios_and_negative_inputs():
    X = np.array([[4.0, 2.0], [-6.0, -3.0], [2.0, 0.0]])
    features = bench._signed_physics_features(X)

    assert features.shape == (3, 12)
    assert np.isfinite(features).all()
    # Feature order is X, signed-log, signed-sqrt, then per-column
    # reciprocal/product/ratio blocks. For two inputs, x0/x1 is column 9.
    np.testing.assert_allclose(features[:2, 9], [2.0, 2.0])
    assert features[2, 9] > 1e7  # zero denominator is safely bounded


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
    assert result["selected_model"] in {
        "signed_polynomial_ridge", "signed_physics_ridge"
    }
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
    assert first["physics_candidate_edge_r2"] == changed["physics_candidate_edge_r2"]
    assert first["physics_candidate_eligible"] == changed["physics_candidate_eligible"]
    assert first["lasso_edge_r2"] == changed["lasso_edge_r2"]
    assert first["elastic_net_edge_r2"] == changed["elastic_net_edge_r2"]
    assert first["sparse_candidate_selected"] == changed["sparse_candidate_selected"]
    assert first["signed_polynomial_ridge_edge_r2"] > 0.99


def test_constant_test_target_keeps_finite_predictions_and_error_metrics(monkeypatch):
    X_train = np.ones((20, 1), dtype=float)
    y_train = np.linspace(0.0, 1.0, 20)
    X_test = np.ones((10, 1), dtype=float)
    y_test = np.full(10, 3.0)
    predictions_train = np.linspace(0.1, 0.9, 20)
    predictions_test = np.full(10, 2.5)

    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": None, "llm_called": False},
    )
    monkeypatch.setattr(
        bench, "kde_ood_probability",
        lambda xtr, xte: {"status": "ok", "p_ood_per_query": [0.0] * len(xte)},
    )
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: {
            "train_r2": 0.9, "test_r2": float("nan"), "success": False,
            "y_pred_train": predictions_train.copy(),
            "y_pred_test": predictions_test.copy(),
            "abstained": False, "selected_model": "nn",
        },
    )

    result = bench._hybrid_predict_and_eval(
        "constant-target fixture", "defi",
        X_train, y_train, X_test, y_test, ["x"], {},
    )

    assert result["test_r2_status"] == "constant_target"
    assert np.isnan(result["test_r2"])
    assert result["success"] is False
    assert result["test_mae"] == 0.5
    assert result["test_rmse"] == 0.5
    assert result["test_target_std"] == 0.0
    assert result["test_prediction_std"] == 0.0
    assert result["test_residual_bias"] == 0.5


def test_constant_test_target_does_not_force_valid_llm_route_to_nn(monkeypatch):
    X_train = np.linspace(0.0, 1.0, 20).reshape(-1, 1)
    y_train = np.linspace(0.0, 1.0, 20)
    X_test = np.linspace(2.0, 3.0, 10).reshape(-1, 1)
    y_test = np.full(10, 3.0)

    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {
            "python_code": "def formula(x):\\n    return x",
            "llm_called": True,
        },
    )
    monkeypatch.setattr(bench, "_eval_formula_r2", lambda *a, **k: (0.8, True))
    monkeypatch.setattr(bench, "_extrapolation_probe", lambda *a, **k: {
        "status": "ok", "delta": None, "r2_train": 0.8, "r2_edge": 0.8,
    })
    monkeypatch.setattr(
        bench, "kde_ood_probability",
        lambda xtr, xte: {"status": "ok", "p_ood_per_query": [0.0] * len(xte)},
    )
    monkeypatch.setattr(
        bench, "route_decision_from_diagnostics",
        lambda *a, **k: {"decision": "fitted_llm", "route_reason": "offline fixture"},
    )
    monkeypatch.setattr(
        bench, "_execute_formula",
        lambda code, X, **kwargs: np.full(len(X), 2.5),
    )
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("constant target must not force NN fallback")),
    )

    result = bench._hybrid_predict_and_eval(
        "constant-target fixture", "defi",
        X_train, y_train, X_test, y_test, ["x"], {},
    )

    assert result["decision"] == "llm"
    assert result["route_execution_status"] == "llm_executed_metrics_undefined_constant_target"
    assert result["test_r2_status"] == "constant_target"
    assert np.isnan(result["test_r2"])
    assert result["test_mae"] == 0.5
    assert result["test_rmse"] == 0.5
