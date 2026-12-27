"""A formula already in original units must not be log-inverted again."""
import numpy as np
import pytest

sp = pytest.importorskip("sympy")
hs = pytest.importorskip("hypatiax.tools.symbolic.hybrid_system_v50_2")


def test_identity_raw_candidate_reports_no_outer_log_transform(monkeypatch):
    system = hs.HybridDiscoverySystem(domain="test")
    monkeypatch.setattr(system, "_discover_with_retry", lambda *a, **k: {
        "expression": "x", "variable_names": ["x"], "r2_score": 1.0,
        "identity_raw_space": True,
    })
    X = np.logspace(0, 7, 50).reshape(-1, 1)
    y = X[:, 0].copy()

    result = system.discover(X, y, ["x"])

    assert result["y_log"] is False
    assert result["x_log_flags"] == [False]
    assert result["rmse"] == pytest.approx(0.0, abs=1e-6)
    predict = hs._make_original_space_predictor(
        sp.sympify(result["formula"]), ["x"], ["x"],
        result["x_log_flags"], result["y_log"], ["numpy"],
    )
    np.testing.assert_allclose(predict(X), y)


def test_reconstructed_formula_is_not_transformed_twice(monkeypatch):
    system = hs.HybridDiscoverySystem(domain="test")
    u = "(sign(x)*log(abs(x)+1)/log(10))"
    physical = f"(sign({u})*(10**abs({u})-1))"
    monkeypatch.setattr(system, "_discover_with_retry", lambda *a, **k: {
        "expression": physical, "raw_candidate_expression": physical,
        "fit_expression": "x", "fit_transform_state": {"x_scales": [1.0]},
        "variable_names": ["x"], "r2_score": 1.0,
    })
    X = np.logspace(0, 7, 50).reshape(-1, 1)
    y = X[:, 0].copy()

    result = system.discover(X, y, ["x"])

    assert result["scale_log"] is True
    assert result["y_log"] is False
    assert result["x_log_flags"] == [False]
    assert result["rmse"] < 1e-6 * y.std()
