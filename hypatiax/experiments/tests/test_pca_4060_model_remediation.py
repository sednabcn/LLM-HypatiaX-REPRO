"""Regression tests for the PCA 40/60 model-remediation port."""

import numpy as np

from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_pca as bench


def test_signed_physics_and_polynomial_maps_accept_signed_inputs():
    X = np.array([[-2.0, 0.0], [1.5, -3.0]])
    poly = bench._signed_polynomial_features(X)
    physics = bench._signed_physics_features(X)

    assert poly.shape == (2, 5)
    assert physics.shape == (2, 12)
    assert np.isfinite(poly).all()
    assert np.isfinite(physics).all()


def test_equation_candidates_enforce_domains_and_preserve_signed_pnl():
    meta = {
        "equation_id": "Position margin ratio at mark price including unrealised PnL",
        "feature_names": ["collateral", "unrealised_pnl", "notional"],
        "constants": {},
    }
    X = np.array([[100.0, -10.0, 200.0], [120.0, 20.0, 240.0]])
    name, pred = bench._equation_specific_candidate(X, meta)

    assert name == "equation_specific_position_margin_ratio"
    np.testing.assert_allclose(pred, [0.45, 0.5833333333333334])

    invalid = X.copy()
    invalid[0, 2] = 0.0
    assert bench._equation_specific_candidate(invalid, meta) == (None, None)


def test_sharpe_candidate_is_selected_using_nested_training_edges_only(monkeypatch):
    class ConstantMLP(bench.nn.Module):
        def __init__(self, in_dim, hidden=None):
            super().__init__()
            self.bias = bench.nn.Parameter(bench.torch.tensor([0.0]))

        def forward(self, x):
            return self.bias.expand(x.shape[0], 1)

    monkeypatch.setattr(bench, "_MLP", ConstantMLP)
    returns = np.linspace(0.05, 0.30, 60)
    volatility = np.linspace(0.08, 0.35, 60)
    X_train = np.column_stack([returns, volatility])
    y_train = (returns - 0.04) / volatility
    X_test = np.column_stack([
        np.linspace(0.31, 0.40, 12),
        np.linspace(0.36, 0.45, 12),
    ])
    y_test = (X_test[:, 0] - 0.04) / X_test[:, 1]
    metadata = {
        "equation_id": "Portfolio Sharpe Ratio for risk-adjusted return",
        "feature_names": ["portfolio_return", "volatility"],
        "constants": {"risk_free_rate": 0.04},
        "validation_split_var_idx": 0,
        "validation_split_type": "high",
    }

    kwargs = dict(
        epochs=2, hidden=[8], seed=31, max_time_s=30, augment=False,
        patience=2, split_metadata=metadata,
    )
    first = bench._train_and_eval_nn(X_train, y_train, X_test, y_test, **kwargs)
    changed = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test + 100.0, **kwargs
    )

    assert first["selected_model"] == "equation_specific_portfolio_sharpe"
    assert first["selected_model"] == changed["selected_model"]
    assert first["equation_candidate_edge_r2"] > 0.999
    assert first["candidate_beats_train_mean_baseline"] is True
    assert set(first["validation_cutoff_metrics"]) == {"edge_10pct", "edge_20pct"}
    assert first["validation_cutoff_metrics"]["edge_10pct"]["n"] >= 3
    assert np.isfinite(first["y_pred_test"]).all()


def test_incremental_var_candidate_rejects_invalid_square_root_domain():
    meta = {
        "equation_id": "Incremental VaR from adding new position to portfolio",
        "feature_names": ["portfolio_var", "position_var", "correlation"],
        "constants": {},
    }
    X = np.array([[10.0, 4.0, -0.2], [10.0, 4.0, 0.4]])
    name, pred = bench._equation_specific_candidate(X, meta)
    assert name == "equation_specific_incremental_var"
    assert np.isfinite(pred).all()

    invalid = np.array([[1.0, 10.0, -6.0], [1.0, 10.0, -6.0]])
    assert bench._equation_specific_candidate(invalid, meta) == (None, None)



def test_result_validator_model_allowlist_covers_all_pca_fallback_candidates():
    expected = {
        "nn",
        "log_ridge",
        "signed_ridge",
        "signed_polynomial_ridge",
        "signed_physics_ridge",
        "lasso_linear",
        "lasso_polynomial",
        "elastic_net_linear",
        "elastic_net_polynomial",
        "equation_specific_position_margin_ratio",
        "equation_specific_portfolio_sharpe",
        "equation_specific_required_collateral",
        "equation_specific_liquidation_short",
        "equation_specific_incremental_var",
        "equation_specific_impermanent_loss",
        "equation_specific_impermanent_loss_pct",
        "equation_specific_information_ratio",
        "training_mean",
    }
    assert expected <= bench._ALLOWED_NN_MODELS
    assert "unknown_candidate" not in bench._ALLOWED_NN_MODELS



def test_inner_validation_axis_uses_outer_pc1_loadings_not_feature_zero():
    X = np.array([
        [0.0, 100.0],
        [1.0, 0.0],
        [2.0, -100.0],
    ])
    metadata = {
        "feature_names": ["strike", "spot_at_expiry"],
        "pc1_loadings": {"strike": 0.0, "spot_at_expiry": 1.0},
    }

    scores = bench._pca_validation_axis_scores(X, metadata)

    np.testing.assert_allclose(scores, [100.0, 0.0, -100.0])
    # The PC1 edge order is deliberately the reverse of feature-0 order.
    assert np.argsort(scores, kind="mergesort").tolist() == [2, 1, 0]
    assert np.argsort(X[:, 0], kind="mergesort").tolist() == [0, 1, 2]


def test_inner_validation_axis_fails_closed_on_stale_or_invalid_loadings():
    X = np.array([[1.0, 2.0], [3.0, 4.0]])
    assert bench._pca_validation_axis_scores(X, {"pc1_loadings": {}}) is None
    assert bench._pca_validation_axis_scores(
        X,
        {
            "feature_names": ["a", "b"],
            "pc1_loadings": {"a": float("nan"), "b": 1.0},
        },
    ) is None
