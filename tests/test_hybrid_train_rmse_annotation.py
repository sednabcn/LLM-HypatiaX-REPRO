"""Training RMSE must be computed for formulas carrying an [X-normalised] label."""

from types import SimpleNamespace

import numpy as np
import pytest

from hypatiax.tools.symbolic import hybrid_system_v50_2 as hybrid

X_SCALE = 1.0e11
X = np.linspace(1.0, 5.0, 40).reshape(-1, 1) * X_SCALE
Y = 2.0 * X[:, 0] / X_SCALE


@pytest.mark.parametrize("cached_fit_matrix", [True, False])
def test_annotated_formula_reports_train_rmse(cached_fit_matrix, monkeypatch):
    # Core-15 contracts keep inputs in original units (no signed-log transform).
    monkeypatch.setattr(hybrid, "_should_apply_extreme_log_transform", lambda _: False)
    formula = "[X-normalised: x÷1.000e+11] 2.0*x"

    class Engine:
        config = SimpleNamespace(
            use_transcendental_compositions=False,
            unary_operators=[],
            binary_operators=["+", "*"],
            parsimony=0.01,
            niterations=1,
            populations=1,
            maxsize=10,
            timeout_in_seconds=1,
        )
        llm_engine = None
        _last_X_aug = X / X_SCALE if cached_fit_matrix else None
        _last_aug_names = ["x"] if cached_fit_matrix else None

        def discover(self, *args, **kwargs):
            return {
                "expression": formula,
                "variable_names": ["x"],
                "r2_score": 1.0,
                "llm_mode": "none",
            }

    system = hybrid.HybridDiscoverySystem(enable_auto_config=False)
    system.symbolic_engine = Engine()
    result = system.discover(X, Y, var_names=["x"], description="linear")

    assert result["formula"] == formula
    assert result["rmse"] == pytest.approx(0.0, abs=1e-9)
