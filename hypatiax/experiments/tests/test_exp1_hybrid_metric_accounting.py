"""Focused offline regressions for the Exp1 DeFi hybrid route."""

import json
import sys
from types import SimpleNamespace

import numpy as np

from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v3c as bench
from hypatiax.protocols.experiment_protocol_defi import DeFiExperimentProtocol


def _inputs():
    return (
        np.ones((20, 1), dtype=float),
        np.linspace(0.0, 1.0, 20),
        np.ones((10, 1), dtype=float),
        np.linspace(0.0, 1.0, 10),
    )


def _common(monkeypatch, route):
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {
            "python_code": "def formula(x):\n    return x",
            "llm_called": True, "bypass_kind": "live",
            "llm_source": "offline_fixture", "timeout_s": 10.0,
            "temperature_requested": 0.25, "temperature_sent": True,
        },
    )
    monkeypatch.setattr(bench, "_formula_has_pathological_behavior", lambda code: False)
    monkeypatch.setattr(bench, "_eval_formula_r2", lambda *a, **k: (0.8, True))
    monkeypatch.setattr(bench, "structural_risk_tokens", lambda code: [])
    monkeypatch.setattr(
        bench, "_extrapolation_probe",
        lambda *a, **k: {"status": "ok", "delta": None, "r2_train": 0.8, "r2_edge": 0.8},
    )
    monkeypatch.setattr(bench, "_routing_delta_tau", lambda: None)
    monkeypatch.setattr(
        bench, "kde_ood_probability",
        lambda xtr, xte: {"status": "ok", "p_ood_per_query": [0.5] * len(xte)},
    )
    monkeypatch.setattr(
        bench, "route_decision_from_diagnostics",
        lambda *a, **k: {"decision": route, "route_reason": "offline test route"},
    )
    monkeypatch.setattr(bench, "_execute_formula", lambda code, x, **k: np.full(len(x), 0.5))


def test_exp1_hybrid_forwards_explicit_nn_seed(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, yte = _inputs()
    captured = {}

    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": None, "llm_called": False},
    )

    def fake_nn(*args, **kwargs):
        captured["seed"] = kwargs.get("seed")
        return {
            "train_r2": 0.5, "test_r2": 0.25, "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": np.full(len(yte), 0.4),
        }

    monkeypatch.setattr(bench, "_train_and_eval_nn", fake_nn)
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {}, nn_seed=321
    )

    assert captured["seed"] == 321
    assert result["train_r2"] == bench._compute_metrics(ytr, np.full(len(ytr), 0.4))["r2"]
    assert result["test_r2"] == bench._compute_metrics(yte, np.full(len(yte), 0.4))["r2"]


def test_exp1_ensemble_training_metric_is_for_the_ensemble(monkeypatch):
    _common(monkeypatch, "ensemble")
    Xtr, ytr, Xte, yte = _inputs()
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: {
            "train_r2": 0.7, "test_r2": 0.2, "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": np.full(len(yte), 0.4),
        },
    )
    monkeypatch.setattr(
        bench, "_ensemble_llm_nn",
        lambda llm_pred_test, **k: np.full(len(llm_pred_test), 0.3),
    )
    monkeypatch.setattr(
        bench, "_compute_metrics",
        lambda y, pred: {"r2": 0.42 if len(y) == len(ytr) else 0.18},
    )

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {}
    )

    assert result["train_r2"] == 0.42
    assert result["train_r2_source"] == "ensemble_training_residual_blend"
    assert result["test_r2"] == 0.18
    assert result["ensemble_train_r2"] == 0.42
    assert result["ensemble_test_r2"] == 0.18
    assert result["selected_predictor_source"] == "ensemble_training_residual_blend"
    assert result["route_execution_status"] == "ensemble_executed"
    assert result["success"] is True
    assert result["ood_covariate_protocol"] == {
        "density_fit_rows": "X_train", "query_rows": "X_test",
        "query_labels_used": False, "access_mode": "query_time_covariate_access",
    }


def test_exp1_nn_fallback_reports_nn_training_metric(monkeypatch):
    _common(monkeypatch, "fitted_llm")
    Xtr, ytr, Xte, yte = _inputs()

    def eval_formula(code, X, y, constants=None):
        return (0.8, True) if len(y) == len(ytr) else (float("nan"), False)

    monkeypatch.setattr(bench, "_eval_formula_r2", eval_formula)
    # The held-out formula execution itself fails; a mocked metric helper
    # alone does not control the production prediction path.
    monkeypatch.setattr(bench, "_execute_formula", lambda *a, **k: None)
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: {
            "train_r2": 0.65, "test_r2": 0.25, "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": np.full(len(yte), 0.4),
        },
    )

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {}
    )

    assert result["train_r2"] == bench._compute_metrics(ytr, np.full(len(ytr), 0.4))["r2"]
    assert result["train_r2_source"] == "nn_fallback"
    assert result["test_r2"] == bench._compute_metrics(yte, np.full(len(yte), 0.4))["r2"]
    assert result["selected_predictor_source"] == "nn_fallback"
    assert result["success"] is True


def test_exp1_constant_test_target_is_explicitly_undefined(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, _ = _inputs()
    yte = np.ones(10, dtype=float)
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": None, "llm_called": False},
    )
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: {
            "train_r2": 0.9, "test_r2": float("nan"), "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": np.full(len(yte), 0.4),
        },
    )

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {}
    )

    assert result["test_r2_status"] == "constant_target"
    assert np.isnan(result["test_r2"])
    assert result["success"] is False
    # A degenerate held-out target makes R² undefined, but must not invalidate
    # finite NN predictions or change the route selected without test labels.
    assert result["route_execution_status"] == "nn_executed"
    assert result["nn_prediction_validation"]["prediction_valid"] is True
    assert result["nn_prediction_validation"]["test_metric_defined"] is False




def test_exp1_llm_route_is_not_replaced_when_test_r2_is_undefined(monkeypatch):
    _common(monkeypatch, "llm")
    Xtr, ytr, Xte, _ = _inputs()
    yte = np.ones(10, dtype=float)

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {}
    )

    assert result["decision"] == "llm"
    assert result["train_r2_source"] == "llm_formula"
    assert result["route_execution_status"] == "llm_executed_metrics_undefined"
    assert result["test_r2_status"] == "constant_target"
    assert np.isnan(result["test_r2"])


def test_exp1_ensemble_route_is_not_replaced_when_test_r2_is_undefined(monkeypatch):
    _common(monkeypatch, "ensemble")
    Xtr, ytr, Xte, _ = _inputs()
    yte = np.ones(10, dtype=float)
    nn_result = {
        "train_r2": 0.5, "test_r2": 0.25, "success": True,
        "y_pred_train": np.full(len(ytr), 0.4),
        "y_pred_test": np.full(len(yte), 0.4),
    }

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=nn_result,
    )

    assert result["decision"] == "ensemble"
    assert result["train_r2_source"] == "ensemble_training_residual_blend"
    assert result["route_execution_status"] == "ensemble_metrics_undefined"
    assert result["test_r2_status"] == "constant_target"
    assert np.isnan(result["test_r2"])
    assert result["nn_prediction_validation"]["prediction_valid"] is True


def test_exp1_option_protocol_exposes_stochastic_inputs_and_constants():
    cases = {
        row[0]: row for row in DeFiExperimentProtocol()._generate_derivatives_tests(200)
    }

    delta = cases[
        "Options Delta rate of change of option price relative to underlying"
    ]
    assert delta[3] == ["moneyness", "implied_volatility", "time_to_expiry"]
    assert delta[1].shape[1] == 3

    for name in (
        "Black-Scholes Call Price for European call option",
        "Black-Scholes Put Price for European put option",
    ):
        assert cases[name][3] == [
            "spot_price", "implied_volatility", "time_to_expiry"
        ]
        assert cases[name][1].shape[1] == 3
        assert cases[name][4]["constants"] == {
            "strike": 100.0, "risk_free_rate": 0.04
        }

    for name in (
        "Gamma of option rate of change of delta with respect to spot",
        "Vega of option sensitivity of price to implied volatility",
    ):
        assert cases[name][4]["constants"] == {
            "strike": 100.0, "risk_free_rate": 0.04
        }



def test_exp1_provider_failure_after_request_entry_keeps_attempt_provenance(monkeypatch):
    class FakeAnthropic:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    def fail_request(*args, **kwargs):
        raise RuntimeError("simulated provider timeout")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "offline-test-key")
    monkeypatch.setenv("LLM_METHOD_TIMEOUT", "17")
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic))
    monkeypatch.setitem(
        sys.modules,
        "hypatiax.core.llm_call",
        SimpleNamespace(
            create_message=fail_request,
            last_call_info=lambda: {
                "temperature_requested": 0.25, "temperature_sent": False
            },
        ),
    )

    result = bench._generate_llm_formula("fixture", "defi", ["x"], {})

    assert result["llm_called"] is True
    assert result["bypass_kind"] == "none"
    assert result["llm_source"] == "v3c_builtin_failed"
    assert result["timeout_s"] == 17.0
    assert result["temperature_requested"] == 0.25
    assert result["temperature_sent"] is False
    assert "simulated provider timeout" in result["error"]


def test_exp1_random_split_is_seeded_exact_80_20_and_audited():
    X = np.arange(500, dtype=float).reshape(100, 5)
    y = np.arange(100, dtype=float)

    first = bench._random_split_80_20(X, y, random_state=17, return_metadata=True)
    second = bench._random_split_80_20(X, y, random_state=17, return_metadata=True)
    different_seed = bench._random_split_80_20(X, y, random_state=18, return_metadata=True)

    X_train, y_train, X_test, y_test, audit = first
    np.testing.assert_array_equal(X_train, second[0])
    np.testing.assert_array_equal(X_test, second[2])
    np.testing.assert_array_equal(y_train, second[1])
    np.testing.assert_array_equal(y_test, second[3])
    assert not np.array_equal(X_test, different_seed[2])
    assert len(X_train) == 80
    assert len(X_test) == 20
    assert set(X_train[:, 0]).isdisjoint(set(X_test[:, 0]))
    assert set(X_train[:, 0]) | set(X_test[:, 0]) == set(X[:, 0])
    assert audit["requested_method"] == "random_permutation"
    assert audit["realized_method"] == "random_permutation"
    assert audit["random_state"] == 17
    assert audit["shuffle"] is True
    assert audit["test_fraction"] == 0.2
    assert audit["train_size"] == 80
    assert audit["test_size"] == 20



def test_exp1_nn_validation_is_training_only_and_deterministic():
    rng = np.random.RandomState(19)
    X_train = np.linspace(-2.0, 2.0, 48).reshape(-1, 1)
    y_train = np.sin(X_train[:, 0]) + 0.05 * rng.normal(size=len(X_train))
    X_test_a = np.linspace(3.0, 4.0, 12).reshape(-1, 1)
    X_test_b = np.linspace(30.0, 40.0, 12).reshape(-1, 1)
    y_test = np.linspace(-1.0, 1.0, 12)

    first = bench._train_and_eval_nn(
        X_train, y_train, X_test_a, y_test,
        epochs=80, hidden=[16, 8], seed=123, max_time_s=30,
        augment=False, patience=8,
    )
    second = bench._train_and_eval_nn(
        X_train, y_train, X_test_b, y_test,
        epochs=80, hidden=[16, 8], seed=123, max_time_s=30,
        augment=False, patience=8,
    )

    assert first["success"] is True
    assert first["best_epoch"] is not None
    assert first["epochs_completed"] >= first["best_epoch"]
    assert first["validation_loss"] >= 0.0
    assert first["y_pred_train"].shape == y_train.shape
    assert first["y_pred_test"].shape == y_test.shape
    # Changing only the held-out extrapolation partition cannot change
    # validation-driven model selection or training predictions.
    assert first["best_epoch"] == second["best_epoch"]
    assert first["validation_loss"] == second["validation_loss"]
    np.testing.assert_allclose(first["y_pred_train"], second["y_pred_train"])


def test_exp1_nn_timeout_is_not_reported_as_success():
    X_train = np.linspace(0.0, 1.0, 24).reshape(-1, 1)
    y_train = X_train[:, 0] ** 2
    X_test = np.linspace(2.0, 3.0, 8).reshape(-1, 1)
    y_test = X_test[:, 0] ** 2

    result = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test,
        epochs=20, hidden=[8], seed=7, max_time_s=-1,
        augment=False,
    )

    assert result["timed_out"] is True
    assert result["success"] is False
    assert result["failure_reason"] == "training_wall_clock_timeout"
    assert result["y_pred_train"] is None
    assert result["y_pred_test"] is None


def test_exp1_hybrid_reuses_valid_standalone_nn_for_fallback(monkeypatch):
    _common(monkeypatch, "fitted_llm")
    Xtr, ytr, Xte, yte = _inputs()

    def eval_formula(code, X, y, constants=None):
        return (0.8, True) if len(y) == len(ytr) else (float("nan"), False)

    nn_result = {
        "train_r2": 0.65, "test_r2": 0.25, "success": True,
        "y_pred_train": np.full(len(ytr), 0.4),
        "y_pred_test": np.full(len(yte), 0.4),
    }
    monkeypatch.setattr(bench, "_eval_formula_r2", eval_formula)
    # Exercise the actual held-out execution failure that triggers fallback.
    monkeypatch.setattr(bench, "_execute_formula", lambda *a, **k: None)
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("unexpected NN retraining")),
    )

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=nn_result,
    )

    assert result["train_r2"] == bench._compute_metrics(ytr, np.full(len(ytr), 0.4))["r2"]
    assert result["test_r2"] == bench._compute_metrics(yte, np.full(len(yte), 0.4))["r2"]
    assert result["selected_predictor_test_r2"] == result["test_r2"]
    assert result["route_execution_status"] == "nn_fallback_executed"
    assert result["nn_rerun_time_s"] == 0.0


def test_exp1_hybrid_rejects_invalid_nn_fallback_predictions(monkeypatch):
    _common(monkeypatch, "fitted_llm")
    Xtr, ytr, Xte, yte = _inputs()

    def eval_formula(code, X, y, constants=None):
        return (0.8, True) if len(y) == len(ytr) else (float("nan"), False)

    invalid_nn = {
        "train_r2": 0.65, "test_r2": 0.25, "success": True,
        "y_pred_train": np.full(len(ytr) - 1, 0.4),
        "y_pred_test": np.full(len(yte), 0.4),
    }
    monkeypatch.setattr(bench, "_eval_formula_r2", eval_formula)
    # Force the formula's held-out execution to fail, reaching NN fallback.
    monkeypatch.setattr(bench, "_execute_formula", lambda *a, **k: None)
    monkeypatch.setattr(bench, "_train_and_eval_nn", lambda *a, **k: invalid_nn)

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=invalid_nn,
    )

    assert result["route_execution_status"] == "nn_fallback_failed"
    assert result["success"] is False
    assert np.isnan(result["train_r2"])
    assert np.isnan(result["test_r2"])



def test_exp1_nn_reports_training_edge_ridge_and_abstention_diagnostics():
    X_train = np.geomspace(1.0, 4.0, 48).reshape(-1, 1)
    y_train = 3.0 * X_train[:, 0] ** 1.7
    X_test = np.geomspace(5.0, 8.0, 12).reshape(-1, 1)
    y_test = 3.0 * X_test[:, 0] ** 1.7

    result = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test,
        epochs=40, hidden=[8], seed=123, max_time_s=30,
        augment=False, patience=6,
    )

    assert result["success"] is True
    assert result["ridge_eligible"] is True
    assert np.isfinite(result["ridge_edge_r2"])
    assert np.isfinite(result["nn_edge_r2"])
    assert result["selected_model"] in {"nn", "log_ridge", "training_mean"}
    assert isinstance(result["abstained"], bool)
    assert np.isfinite(result["y_pred_test"]).all()


def test_exp1_signed_ridge_accepts_signed_features_and_uses_training_only_selection(monkeypatch):
    # A constant MLP deliberately has no extrapolation skill. The signed
    # linear relationship is recoverable by Ridge even though one feature
    # crosses zero and contains negative correlation-like values.
    class ConstantMLP(bench.nn.Module):
        def __init__(self, in_dim, hidden=None):
            super().__init__()
            self.bias = bench.nn.Parameter(bench.torch.tensor([0.0]))

        def forward(self, x):
            return self.bias.expand(x.shape[0], 1)

    real_scaler = bench.StandardScaler
    fit_row_counts = []

    class RecordingScaler(real_scaler):
        def fit(self, X, y=None, sample_weight=None):
            fit_row_counts.append(len(X))
            return super().fit(X, y=y, sample_weight=sample_weight)

    monkeypatch.setattr(bench, "_MLP", ConstantMLP)
    monkeypatch.setattr(bench, "StandardScaler", RecordingScaler)

    x0 = np.linspace(-1.0, 1.0, 48)
    x1 = 0.45 * np.sin(np.linspace(0.0, 3.0 * np.pi, 48)) - 0.15
    X_train = np.column_stack([x0, x1])
    y_train = 2.0 * x0 - 3.0 * x1 + 0.5
    X_test = np.column_stack([
        np.linspace(1.1, 1.5, 12),
        np.linspace(-0.4, 0.2, 12),
    ])
    y_test = 2.0 * X_test[:, 0] - 3.0 * X_test[:, 1] + 0.5

    assert bench._log_ridge_domain_eligible(X_train, y_train) is False
    assert bench._signed_ridge_domain_eligible(X_train, y_train) is True

    result = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test,
        epochs=3, hidden=[4], seed=31, max_time_s=30,
        augment=False, patience=3,
        split_metadata={"split_var_idx": 0, "split_type": "high"},
    )

    assert result["success"] is True
    assert result["signed_ridge_eligible"] is True
    assert result["selected_model"] == "signed_ridge"
    assert result["signed_ridge_edge_r2"] > 0.99
    assert np.isfinite(result["y_pred_test"]).all()
    # Candidate and MLP scalers fit only the fit subset (38 rows); the final
    # selected model scaler may refit on all 48 outer-training rows. No scaler
    # is ever fitted on the 12 held-out test rows.
    assert fit_row_counts == [38, 38, 38, 48]
    assert 12 not in fit_row_counts

    # Changing held-out labels cannot change candidate eligibility, edge score,
    # or model selection: all three are determined before test evaluation.
    changed_test = y_test + np.linspace(100.0, 200.0, len(y_test))
    second = bench._train_and_eval_nn(
        X_train, y_train, X_test, changed_test,
        epochs=3, hidden=[4], seed=31, max_time_s=30,
        augment=False, patience=3,
        split_metadata={"split_var_idx": 0, "split_type": "high"},
    )
    assert second["selected_model"] == result["selected_model"]
    assert second["signed_ridge_edge_r2"] == result["signed_ridge_edge_r2"]


def test_exp1_options_delta_predictions_are_clipped_to_semantic_bounds(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, yte = _inputs()
    ytr = np.linspace(0.1, 0.9, len(ytr))
    yte = np.linspace(0.1, 0.9, len(yte))
    nn_result = {
        "train_r2": -1.0, "test_r2": -1.0, "success": True,
        "y_pred_train": np.linspace(-2.0, 2.0, len(ytr)),
        "y_pred_test": np.linspace(-3.0, 3.0, len(yte)),
    }
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": None, "llm_called": False},
    )

    result = bench._hybrid_predict_and_eval(
        "Options Delta rate of change", "derivatives",
        Xtr, ytr, Xte, yte, ["moneyness"], {}, nn_result=nn_result,
    )

    assert nn_result["physical_bounds_applied"] == [0.0, 1.0]
    assert np.min(nn_result["y_pred_train"]) >= 0.0
    assert np.max(nn_result["y_pred_train"]) <= 1.0
    assert np.min(nn_result["y_pred_test"]) >= 0.0
    assert np.max(nn_result["y_pred_test"]) <= 1.0
    assert result["physical_bounds_applied"] == [0.0, 1.0]

def test_exp1_nn_default_augmentation_reuses_transformed_validation_features():
    # Exercise the production default (augment=True) with two input columns,
    # including the ratio features. The edge-validation matrix must be
    # transformed exactly once and retain the scaler's fitted feature width.
    x0 = np.geomspace(1.0, 4.0, 48)
    x1 = np.geomspace(2.0, 5.0, 48)
    X_train = np.column_stack([x0, x1])
    y_train = 2.0 * x0 ** 1.3 * x1 ** 0.7
    xt0 = np.geomspace(5.0, 8.0, 12)
    xt1 = np.geomspace(6.0, 9.0, 12)
    X_test = np.column_stack([xt0, xt1])
    y_test = 2.0 * xt0 ** 1.3 * xt1 ** 0.7

    result = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test,
        epochs=30, hidden=[8], seed=123, max_time_s=30,
        patience=6,
    )

    assert result["success"] is True, result["failure_reason"]
    assert result["failure_reason"] is None
    assert np.isfinite(result["nn_edge_r2"])
    assert result["y_pred_train"].shape == y_train.shape
    assert result["y_pred_test"].shape == y_test.shape
    assert np.isfinite(result["y_pred_train"]).all()
    assert np.isfinite(result["y_pred_test"]).all()


def test_exp1_directional_validation_matches_benchmark_split_direction():
    X = np.column_stack([np.arange(50, dtype=float), np.arange(50, dtype=float)[::-1]])
    y = X[:, 0] ** 2
    high = bench._train_and_eval_nn(
        X, y, X[:10], y[:10], epochs=2, hidden=[4], seed=9,
        max_time_s=30, augment=False, patience=2,
        split_metadata={"split_var_idx": 0, "split_type": "high"},
    )
    low = bench._train_and_eval_nn(
        X, y, X[:10], y[:10], epochs=2, hidden=[4], seed=9,
        max_time_s=30, augment=False, patience=2,
        split_metadata={"split_var_idx": 0, "split_type": "low"},
    )
    # Different one-sided validation tails must produce distinct checkpoints
    # or validation losses; held-out X/y are not involved in either split.
    assert high["best_epoch"] is not None
    assert low["best_epoch"] is not None
    assert high["validation_loss"] != low["validation_loss"]


def test_exp1_hybrid_abstention_bypasses_ensemble_and_records_zero_nn_weight(monkeypatch):
    _common(monkeypatch, "ensemble")
    Xtr, ytr, Xte, yte = _inputs()
    nn_result = {
        "train_r2": 0.25, "test_r2": 0.15, "success": True,
        "y_pred_train": np.full(len(ytr), 0.4),
        "y_pred_test": np.full(len(yte), 0.4),
        "abstained": True, "selected_model": "log_ridge",
        "nn_edge_r2": -0.2, "ridge_edge_r2": 0.3,
    }
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("unexpected retraining")),
    )
    monkeypatch.setattr(
        bench, "_ensemble_llm_nn",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("abstained predictor must not be blended")),
    )
    # Preserve the deliberately stale cache values before the route
    # mutates the supplied component result with recomputed prediction scores.
    cached_train_r2 = nn_result["train_r2"]
    cached_test_r2 = nn_result["test_r2"]
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=nn_result,
    )
    # Cached component metrics are intentionally ignored: the selected
    # replacement predictions must be scored against the actual split targets.
    expected_replacement_train_r2 = bench._compute_metrics(
        ytr, nn_result["y_pred_train"]
    )["r2"]
    expected_replacement_test_r2 = bench._compute_metrics(
        yte, nn_result["y_pred_test"]
    )["r2"]
    assert result["train_r2"] == expected_replacement_train_r2
    assert result["test_r2"] == expected_replacement_test_r2
    assert result["train_r2"] != cached_train_r2
    assert result["test_r2"] != cached_test_r2
    assert result["train_r2_source"] == "nn_abstention_log_ridge"
    assert result["route_execution_status"] == "nn_abstention_fallback_executed"
    assert result["decision"] == "nn_abstention_fallback"
    # The generated formula's score is diagnostic only; the selected
    # replacement predictor retains its own independent test_r2.
    expected_formula_r2 = bench._compute_metrics(
        yte, np.full(len(yte), 0.5)
    )["r2"]
    assert result["llm_test_r2"] == expected_formula_r2
    assert result["blend_weights"]["nn"] == [0.0] * len(yte)
    assert result["blend_weights"]["llm"] == [0.0] * len(yte)
    assert result["blend_weights"]["replacement"] == [1.0] * len(yte)
    assert result["nn_selected_model"] == "log_ridge"


def test_exp1_llm_route_reuses_one_held_out_formula_execution(monkeypatch):
    _common(monkeypatch, "fitted_llm")
    Xtr, ytr, Xte, yte = _inputs()
    calls = []

    def execute_formula(code, X, **kwargs):
        calls.append(len(X))
        return np.full(len(X), 0.5)

    monkeypatch.setattr(bench, "_execute_formula", execute_formula)
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
    )

    assert calls == [len(Xte)]
    assert result["test_r2"] == result["llm_test_r2"]


def test_exp1_llm_failure_abstention_fallback_records_zero_nn_weight(monkeypatch):
    _common(monkeypatch, "fitted_llm")
    monkeypatch.setattr(
        bench, "_eval_formula_r2",
        lambda *a, **k: (float("nan"), False),
    )
    # The fitted route's held-out formula execution fails, so NN abstention
    # must remain the selected replacement predictor.
    monkeypatch.setattr(bench, "_execute_formula", lambda *a, **k: None)
    Xtr, ytr, Xte, yte = _inputs()
    nn_result = {
        "train_r2": 0.25, "test_r2": 0.15, "success": True,
        "y_pred_train": np.full(len(ytr), 0.4),
        "y_pred_test": np.full(len(yte), 0.4),
        "abstained": True, "selected_model": "log_ridge",
        "nn_edge_r2": -0.2, "ridge_edge_r2": 0.3,
    }

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=nn_result,
    )

    assert result["route_execution_status"] == "nn_abstention_fallback_executed"
    assert result["nn_abstained"] is True
    assert result["nn_selected_model"] == "log_ridge"
    assert result["blend_weights"]["nn"] == [0.0] * len(yte)
    assert result["blend_weights"]["llm"] == [0.0] * len(yte)
    assert result["blend_weights"]["replacement"] == [1.0] * len(yte)



def test_exp1_nn_route_records_abstention_replacement_status(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, yte = _inputs()
    nn_result = {
        "train_r2": 0.25, "test_r2": 0.15, "success": True,
        "y_pred_train": np.full(len(ytr), 0.4),
        "y_pred_test": np.full(len(yte), 0.4),
        "abstained": True, "selected_model": "training_mean",
        "nn_edge_r2": -0.2, "ridge_edge_r2": float("nan"),
    }
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": None, "llm_called": False},
    )
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=nn_result,
    )
    assert result["nn_abstained"] is True
    assert result["nn_selected_model"] == "training_mean"
    assert result["train_r2_source"] == "nn_abstention_training_mean"
    assert result["route_execution_status"] == "nn_abstention_fallback_executed"
    assert result["decision"] == "nn_abstention_fallback"
    assert result["blend_weights"]["nn"] == [0.0] * len(yte)
    assert result["blend_weights"]["llm"] == [0.0] * len(yte)
    assert result["blend_weights"]["replacement"] == [1.0] * len(yte)



def test_exp1_nn_invalid_validation_feature_index_uses_audited_row_fallback():
    # A stale protocol feature index must not discard the whole NN arm.
    # The fallback uses only training-row order and is recorded explicitly.
    X_train = np.linspace(0.0, 1.0, 48).reshape(-1, 1)
    y_train = 2.0 * X_train[:, 0] + 1.0
    X_test = np.linspace(1.1, 2.0, 12).reshape(-1, 1)
    y_test = 2.0 * X_test[:, 0] + 1.0

    result = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test,
        epochs=8, hidden=[8], seed=17, max_time_s=30,
        augment=False, patience=4,
        split_metadata={"split_var_idx": 3, "split_type": "high"},
    )

    assert result["validation_split_realized_method"] == "row_index_fallback"
    assert result["validation_split_fallback_reason"] == (
        "feature_index_out_of_range:3:n_features=1"
    )
    assert result["failure_reason"] is None
    assert result["success"] is True


def test_exp1_nn_constant_test_target_records_undefined_r2_status():
    X_train = np.linspace(0.0, 1.0, 32).reshape(-1, 1)
    y_train = X_train[:, 0] ** 2
    X_test = np.linspace(1.1, 2.0, 8).reshape(-1, 1)
    y_test = np.ones(8, dtype=float)

    result = bench._train_and_eval_nn(
        X_train, y_train, X_test, y_test,
        epochs=8, hidden=[8], seed=23, max_time_s=30,
        augment=False, patience=4,
    )

    assert result["test_r2_status"] == "degenerate_target"
    assert np.isnan(result["test_r2"])
    assert result["success"] is False



def test_exp1_nn_probe_never_drives_the_llm_degradation_gate(monkeypatch):
    _common(monkeypatch, "ensemble")
    Xtr, ytr, Xte, yte = _inputs()
    nn_probe = {
        "status": "ok", "delta": 0.0,
        "r2_train": 0.99, "r2_edge": 0.99,
    }
    monkeypatch.setattr(bench, "_extrapolation_probe", lambda *a, **k: nn_probe)
    # Even a configured tau cannot make an NN statistic an LLM statistic.
    monkeypatch.setattr(bench, "_routing_delta_tau", lambda: 0.1)
    captured = {}

    def capture_route(
        trust_gate_passed, fitted_train_r2, structural_tokens,
        degradation_delta=None, degradation_tau=None,
    ):
        captured["delta"] = degradation_delta
        captured["tau"] = degradation_tau
        return {"decision": "ensemble", "route_reason": "offline test route"}

    monkeypatch.setattr(bench, "route_decision_from_diagnostics", capture_route)
    nn_result = {
        "train_r2": 0.7, "test_r2": 0.2, "success": True,
        "y_pred_train": np.full(len(ytr), 0.4),
        "y_pred_test": np.full(len(yte), 0.4),
    }

    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=nn_result,
    )

    assert captured == {"delta": None, "tau": 0.1}
    assert result["nn_degradation_probe"] == nn_probe
    assert result["degradation_probe"] == nn_probe  # legacy alias
    assert result["llm_degradation_delta"] is None
    assert result["llm_degradation_status"] == "not_calibrated"
    assert result["decision"] == "ensemble"


def test_exp1_log_ridge_domain_gate_rejects_signed_or_zero_features():
    # This pure eligibility check does not fit a model. Correlation-like
    # signed features must not enter a log transform, while positive inputs
    # retain the existing candidate domain.
    positive_X = np.array([[0.1, 1.0], [0.5, 2.0], [0.9, 3.0]])
    positive_y = np.array([1.0, 2.0, 3.0])
    signed_correlation_X = np.array([[0.1, -0.5], [0.5, 0.0], [0.9, 0.4]])

    assert bench._log_ridge_domain_eligible(positive_X, positive_y) is True
    assert bench._log_ridge_domain_eligible(signed_correlation_X, positive_y) is False
    assert bench._log_ridge_domain_eligible(positive_X, np.array([1.0, 0.0, 3.0])) is False
    assert bench._log_ridge_domain_eligible(positive_X, np.array([-1.0, 2.0, 3.0])) is False


def test_exp1_tiny_scale_varying_test_target_uses_canonical_r2_policy(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, _ = _inputs()
    yte = np.linspace(1.0e-19, 2.0e-19, 10)
    centered = yte - yte.mean()
    y_pred_test = yte.mean() + centered / np.sqrt(2.0)
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": None, "llm_called": False},
    )
    monkeypatch.setattr(
        bench, "_train_and_eval_nn",
        lambda *a, **k: {
            "train_r2": 0.8, "test_r2": 0.5, "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": y_pred_test,
        },
    )

    result = bench._hybrid_predict_and_eval(
        "tiny-scale fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {}
    )

    # With predictions mean + centered/sqrt(2), residuals are
    # centered*(1 - 1/sqrt(2)); the mathematically correct R² is ~0.9142,
    # not 0.5. Compare to the canonical scorer to guard tiny-scale handling.
    expected_test_r2, expected_status = bench._r2_checked(yte, y_pred_test)
    assert np.isclose(result["test_r2"], expected_test_r2)
    assert expected_status == "ok"
    assert result["test_r2_status"] == "defined"
    assert result["success"] is True


def test_exp1_abstention_fallback_and_formula_metrics_remain_separate(monkeypatch):
    _common(monkeypatch, "ensemble")
    Xtr, ytr, Xte, yte = _inputs()
    replacement_train = np.full(len(ytr), 0.4)
    replacement_test = np.full(len(yte), 0.4)
    nn_result = {
        "train_r2": 999.0, "test_r2": 999.0, "success": True,
        "abstained": True, "selected_model": "training_mean",
        "y_pred_train": replacement_train,
        "y_pred_test": replacement_test,
    }

    monkeypatch.setattr(bench, "_train_and_eval_nn", lambda *a, **k: nn_result)
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=nn_result,
    )

    expected_replacement_r2 = bench._compute_metrics(yte, replacement_test)["r2"]
    expected_formula_r2 = bench._compute_metrics(yte, np.full(len(yte), 0.5))["r2"]
    assert result["decision"] == "nn_abstention_fallback"
    assert result["train_r2_source"] == "nn_abstention_training_mean"
    assert result["selected_predictor_source"] == "nn_abstention_training_mean"
    assert result["test_r2"] == expected_replacement_r2
    assert result["selected_predictor_test_r2"] == expected_replacement_r2
    assert result["llm_test_r2"] == expected_formula_r2
    assert result["test_r2"] != result["llm_test_r2"]
    assert result["blend_weights"]["replacement"] == [1.0] * len(yte)


def test_exp1_case_serialization_preserves_formula_and_selected_metrics():
    hybrid_metrics = {
        "llm_train_r2": 0.91,
        "llm_test_r2": 0.88,
        "ensemble_train_r2": 0.72,
        "ensemble_test_r2": 0.64,
        "selected_predictor_train_r2": 0.72,
        "selected_predictor_test_r2": 0.64,
        "selected_predictor_source": "ensemble_training_residual_blend",
        "trust_gate_diagnostics": {
            "schema_version": 1, "passed": False,
            "rejection_reasons": ["training_r2_below_0_5"],
        },
        "nn_prediction_validation": {
            "schema_version": 1, "status": "valid_predictions_metrics_recomputed",
            "reported_success": False, "metrics_recomputed": True,
        },
    }

    case_record = bench._hybrid_metric_provenance_record(hybrid_metrics)
    serialized = json.dumps(case_record)
    restored = json.loads(serialized)

    assert restored == hybrid_metrics
    assert restored["llm_test_r2"] != restored["selected_predictor_test_r2"]
    assert restored["selected_predictor_source"] == "ensemble_training_residual_blend"

    # Missing provenance stays explicitly unavailable rather than borrowing
    # another component's score.
    unavailable = bench._hybrid_metric_provenance_record({})
    assert unavailable == {
        "llm_train_r2": None,
        "llm_test_r2": None,
        "ensemble_train_r2": None,
        "ensemble_test_r2": None,
        "selected_predictor_train_r2": None,
        "selected_predictor_test_r2": None,
        "selected_predictor_source": None,
        "trust_gate_diagnostics": None,
        "nn_prediction_validation": None,
    }


def test_exp1_trust_gate_persists_specific_rejection_reasons(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, yte = _inputs()
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": "def formula(x):\\n    return x", "llm_called": True},
    )
    monkeypatch.setattr(bench, "_eval_formula_r2", lambda *a, **k: (0.2, True))
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result={
            "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": np.full(len(yte), 0.4),
        },
    )
    audit = result["trust_gate_diagnostics"]
    assert audit["schema_version"] == 1
    assert audit["passed"] is False
    assert audit["formula_present"] is True
    assert audit["training_evaluation_ok"] is True
    assert audit["training_r2"] == 0.2
    assert audit["rejection_reasons"] == ["training_r2_below_0_5"]


def test_exp1_trust_gate_records_missing_formula_and_pathology(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, yte = _inputs()
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": None, "llm_called": False},
    )
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result={
            "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": np.full(len(yte), 0.4),
        },
    )
    assert result["trust_gate_diagnostics"]["rejection_reasons"] == [
        "formula_missing", "training_r2_nonfinite"
    ]


def test_exp1_valid_nn_predictions_are_recomputed_even_when_success_flag_false(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, yte = _inputs()
    pred_train = np.full(len(ytr), 0.4)
    pred_test = np.full(len(yte), 0.4)
    candidate = {
        "success": False,
        "failure_reason": "upstream_metric_flag_false",
        "y_pred_train": pred_train.copy(),
        "y_pred_test": pred_test.copy(),
    }
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result=candidate,
    )
    validation = result["nn_prediction_validation"]
    assert validation["status"] == "valid_predictions_metrics_recomputed"
    assert validation["reported_success"] is False
    assert validation["metrics_recomputed"] is True
    assert validation["recomputed_train_r2"] == bench._compute_metrics(ytr, pred_train)["r2"]
    assert validation["recomputed_test_r2"] == bench._compute_metrics(yte, pred_test)["r2"]
    # A valid prediction payload is audited independently of the upstream
    # success flag; route selection may still identify an explicit abstention.
    assert result["route_execution_status"] in {
        "nn_executed", "nn_abstention_fallback_executed"
    }
    assert result["success"] is True
    assert np.isfinite(result["train_r2"])
    assert np.isfinite(result["test_r2"])


def test_exp1_trust_gate_separates_formula_eval_failure_from_pathology(monkeypatch):
    _common(monkeypatch, "nn")
    Xtr, ytr, Xte, yte = _inputs()
    monkeypatch.setattr(
        bench, "_generate_llm_formula",
        lambda *a, **k: {"python_code": "def formula(x):\\n    return nan", "llm_called": True},
    )
    monkeypatch.setattr(bench, "_eval_formula_r2", lambda *a, **k: (0.8, False))
    result = bench._hybrid_predict_and_eval(
        "fixture", "defi", Xtr, ytr, Xte, yte, ["x"], {},
        nn_result={
            "success": True,
            "y_pred_train": np.full(len(ytr), 0.4),
            "y_pred_test": np.full(len(yte), 0.4),
        },
    )
    assert result["trust_gate_diagnostics"]["rejection_reasons"] == [
        "formula_training_evaluation_failed", "pathological_formula:bare_nan_token"
    ]
    assert result["trust_gate_diagnostics"]["pathology_reasons"] == ["bare_nan_token"]


def test_exp1_defi_protocol_matching_selects_canonical_base_cases():
    descriptions = [
        "Constant product formula: reserve Y given reserve X and invariant k",
        "Constant product formula (multivariate) for three-token pool reserve z given k and x and y",
        "Spot price from AMM ratio (token A / token B)",
        "Spot price from AMM reserve adjusted for pending trade size (price impact)",
        "Funding rate cost for long position over funding periods",
        "Funding rate cost (extended) from mark-index premium over funding periods",
        "Concentrated liquidity position width from upper and lower price bounds",
        "Concentrated liquidity position width (v2) using square-root price bounds",
    ]
    cases = [(description, index, None, None, {}) for index, description in enumerate(descriptions)]

    expected = {
        "Constant product formula": descriptions[0],
        "Spot price from AMM": descriptions[2],
        "Funding rate cost": descriptions[4],
        "Concentrated liquidity position width": descriptions[6],
    }
    for case_name, description in expected.items():
        assert bench._match_defi_protocol_case(case_name, cases)[0] == description


def test_exp1_defi_protocol_matching_keeps_unique_fallback_and_rejects_ambiguity():
    unique = [("Reserve ratio from token balances", None, None, None, {})]
    assert bench._match_defi_protocol_case("Reserve ratio", unique) is unique[0]

    ambiguous = [
        ("Example equation base", None, None, None, {}),
        ("Example equation base (extended)", None, None, None, {}),
    ]
    try:
        bench._match_defi_protocol_case("Example equation base", ambiguous)
    except ValueError as exc:
        assert "found 2" in str(exc)
        assert "extended" in str(exc)
    else:
        raise AssertionError("ambiguous protocol descriptions must fail explicitly")
