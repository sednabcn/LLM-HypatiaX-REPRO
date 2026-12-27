"""Regression source for the fold-local Hybrid/PySR adapter (not executed here)."""
import numpy as np

from hypatiax.tools.symbolic import hybrid_fold_search as fold_search


class FakeConfig:
    def __init__(self):
        self.niterations = 100
        self.pysr_timeout = 900
        self.parsimony = 0.01
        self.binary_operators = ["+", "-", "*", "/"]
        self.populations = 5


class FakeEngine:
    instances = []

    def __init__(self, config, domain):
        self.config = config
        self.domain = domain
        self._last_fold_transform_state = None
        self._last_search_telemetry = {"unary_operators": ["sqrt", "exp"], "binary_operators": ["+", "*"], "niterations": 10}
        self._last_trace = ["domain=general", "explog=exp,log"]
        self.fit_X = None
        self.fit_y = None
        self.validation_X = None
        FakeEngine.instances.append(self)

    def discover(self, X, y, variable_names, equation_name, random_state):
        self.fit_X = np.asarray(X).copy()
        self.fit_y = np.asarray(y).copy()
        self._last_fold_transform_state = {"fake": True}
        return {"expression": "x0"}

    def predict_fold_validation(self, X):
        self.validation_X = np.asarray(X).copy()
        return np.ones(X.shape[0], dtype=float)


def _searcher(monkeypatch, X_fit, y_fit):
    monkeypatch.setattr(fold_search, "SymbolicEngine", FakeEngine)
    FakeEngine.instances.clear()
    model = fold_search.HybridFoldPySRSearcher(
        config=FakeConfig(),
        domain="general",
        variable_names=["x0"],
        equation_name="fold test",
        seed=7,
        parsimony=0.01,
        fold_iterations=10,
        fold_timeout_seconds=5,
    )
    model.fit(X_fit, y_fit)
    return model, FakeEngine.instances[-1]


def test_outer_log_transforms_are_fit_only_and_reused_for_validation(monkeypatch):
    X_fit = np.array([[1.0], [10.0], [1e4], [1e6]])
    y_fit = np.array([1.0, 10.0, 1e4, 1e6])
    model, engine = _searcher(monkeypatch, X_fit, y_fit)

    expected_fit = np.sign(X_fit) * np.log10(np.abs(X_fit) + 1.0)
    np.testing.assert_allclose(engine.fit_X, expected_fit)
    np.testing.assert_allclose(
        engine.fit_y, np.sign(y_fit) * np.log10(np.abs(y_fit) + 1.0)
    )

    X_validation = np.array([[1e7], [2e7]])
    prediction = model.predict(X_validation)
    expected_validation = np.sign(X_validation) * np.log10(
        np.abs(X_validation) + 1.0
    )
    np.testing.assert_allclose(engine.validation_X, expected_validation)
    np.testing.assert_allclose(prediction, np.array([9.0, 9.0]))
    assert model.get_best()["equation"] == "x0"


def test_validation_range_does_not_change_fit_learned_log_flags(monkeypatch):
    X_fit = np.array([[1.0], [2.0], [3.0], [4.0]])
    y_fit = np.array([2.0, 3.0, 4.0, 5.0])
    model, engine = _searcher(monkeypatch, X_fit, y_fit)

    X_validation = np.array([[1e12]])
    model.predict(X_validation)
    np.testing.assert_allclose(engine.validation_X, X_validation)
    assert model.x_log_flags == [False]
    assert model.y_log is False


def test_fold_search_bounds_power_exponent_complexity_by_default(monkeypatch):
    X_fit = np.array([[1.0], [10.0], [1e4], [1e6]])
    y_fit = np.array([1.0, 10.0, 1e4, 1e6])
    _, engine = _searcher(monkeypatch, X_fit, y_fit)

    assert "pow" in engine.config.binary_operators
    assert engine.config.constraints["pow"] == (-1, 1)
    assert "^" not in engine.config.constraints



def test_fold_search_can_disable_power_operator_for_ablation(monkeypatch):
    monkeypatch.setattr(fold_search, "SymbolicEngine", FakeEngine)
    FakeEngine.instances.clear()
    model = fold_search.HybridFoldPySRSearcher(
        config=FakeConfig(),
        domain="general",
        variable_names=["x0"],
        equation_name="fold test",
        seed=7,
        parsimony=0.01,
        fold_iterations=10,
        fold_timeout_seconds=5,
        allow_pow=False,
    )
    model.fit(
        np.array([[1.0], [2.0], [3.0], [4.0]]),
        np.array([1.0, 2.0, 3.0, 4.0]),
    )
    engine_config = FakeEngine.instances[-1].config
    assert "pow" not in engine_config.binary_operators
    assert "pow" not in engine_config.constraints

def test_fold_search_preserves_explicit_power_constraint(monkeypatch):
    monkeypatch.setattr(fold_search, "SymbolicEngine", FakeEngine)
    FakeEngine.instances.clear()
    config = FakeConfig()
    config.constraints = {"^": (2, 1)}
    model = fold_search.HybridFoldPySRSearcher(
        config=config,
        domain="general",
        variable_names=["x0"],
        equation_name="fold test",
        seed=7,
        parsimony=0.01,
        fold_iterations=10,
        fold_timeout_seconds=5,
        allow_pow=True,
    )
    model.fit(np.array([[1.0], [2.0], [3.0], [4.0]]), np.array([1.0, 2.0, 3.0, 4.0]))
    assert FakeEngine.instances[-1].config.constraints["pow"] == (2, 1)
    assert "^" not in FakeEngine.instances[-1].config.constraints


class FakeParetoModel:
    def __init__(self):
        self.received_X = None
        self.received_index = None

    def predict(self, X, index=None):
        self.received_X = np.asarray(X).copy()
        self.received_index = index
        return np.ones(X.shape[0], dtype=float)


def test_engine_reuses_fold_fitted_scale_gm_and_ratio_plan():
    from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngine

    engine = SymbolicEngine.__new__(SymbolicEngine)
    engine.model = FakeParetoModel()
    engine._last_fold_transform_state = {
        "input_feature_count": 2,
        "x_scales": [2.0, 1.0],
        "gm_pairs": [[0, 1]],
        "ratio_pairs": [[2, 1]],
        "y_std": 3.0,
        "best_index": 4,
        "feature_names": ["a", "b", "gm_a_b", "ratio_gm_a_b_b"],
    }
    X_validation = np.array([[8.0, 2.0], [18.0, 8.0]])
    prediction = engine.predict_fold_validation(X_validation)

    scaled = X_validation / np.array([2.0, 1.0])
    gm = np.sqrt(scaled[:, 0] * scaled[:, 1])
    with_gm = np.column_stack((scaled, gm))
    ratio = with_gm[:, 2] / (with_gm[:, 1] + 1e-300)
    expected = np.column_stack((with_gm, ratio))
    np.testing.assert_allclose(engine.model.received_X, expected)
    np.testing.assert_allclose(prediction, np.full(2, 3.0))
    assert engine.model.received_index == 4


def test_engine_rejects_validation_outside_fit_selected_positive_domain():
    from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngine

    engine = SymbolicEngine.__new__(SymbolicEngine)
    engine.model = FakeParetoModel()
    engine._last_fold_transform_state = {
        "input_feature_count": 2,
        "x_scales": [1.0, 1.0],
        "gm_pairs": [[0, 1]],
        "ratio_pairs": [],
        "y_std": 1.0,
        "best_index": 0,
        "feature_names": ["a", "b", "gm_a_b"],
    }
    try:
        engine.predict_fold_validation(np.array([[1.0, -1.0]]))
    except ValueError as exc:
        assert "positive GM feature domain" in str(exc)
    else:
        raise AssertionError("positive-domain violation must fail closed")



def test_search_configuration_selection_uses_requested_expanding_window_strategy(monkeypatch):
    captured = {}

    def fake_make_folds(n_samples, **kwargs):
        captured["n_samples"] = n_samples
        captured["fold_kwargs"] = kwargs
        return ("fold-a", "fold-b", "fold-c")

    def fake_select(factories, X, y, folds, **kwargs):
        captured["folds"] = folds
        captured["factory_count"] = len(factories)
        return "selection"

    monkeypatch.setattr(fold_search, "make_training_folds", fake_make_folds)
    monkeypatch.setattr(
        fold_search, "select_pysr_search_strategy_on_training_folds", fake_select
    )
    selection, parsimony = fold_search.select_hybrid_search_configuration(
        np.arange(160, dtype=float).reshape(-1, 1),
        np.arange(160, dtype=float),
        variable_names=["x0"],
        equation_name="ordered extrapolation test",
        domain="general",
        base_config=FakeConfig(),
        n_splits=3,
        validation_fraction=0.2,
        fold_strategy="expanding_window",
    )

    assert selection == "selection"
    assert captured["fold_kwargs"]["strategy"] == "expanding_window"
    assert captured["folds"] == ("fold-a", "fold-b", "fold-c")
    assert captured["factory_count"] == 3
    assert set(parsimony) == {"baseline", "lower_parsimony", "higher_parsimony"}


def test_nested_structure_search_fits_a_fresh_engine_inside_each_fold(monkeypatch):
    from hypatiax.tools.symbolic.training_validation import make_training_folds

    monkeypatch.setattr(fold_search, "SymbolicEngine", FakeEngine)
    FakeEngine.instances.clear()
    X = np.arange(40, dtype=float).reshape(-1, 1)
    y = np.linspace(1.0, 3.0, 40)
    folds = make_training_folds(
        len(y), n_splits=2, n_repeats=1,
        validation_fraction=0.2, seed=73,
    )

    result = fold_search.evaluate_nested_hybrid_structure_search_on_training_folds(
        X,
        y,
        folds,
        variable_names=["x0"],
        equation_name="nested structure test",
        domain="general",
        base_config=FakeConfig(),
        fold_iterations=10,
        fold_timeout_seconds=5,
        minimum_valid_folds=2,
    )

    assert result["validation_design"] == "nested_fresh_symbolic_search_per_training_fold"
    assert result["candidate_specific_score"] is False
    assert result["far_test_data_used"] is False
    assert result["llm_enabled_in_fold_search"] is False
    assert result["structure_matching"]["status"] == "matched_structures"
    assert result["candidate_structures"][0]["eligible"] is True
    assert result["candidate_structures"][0]["recurrence_count"] == len(folds)
    assert len(result["fold_searches"]) == len(folds)
    assert len(FakeEngine.instances) == len(folds)
    assert result["fold_searches"][0]["search_telemetry"]["effective_pysr_config"]["unary_operators"] == ["sqrt", "exp"]
    assert result["fold_searches"][0]["search_telemetry"]["engine_trace"] == ["domain=general", "explog=exp,log"]
    for engine, fold in zip(FakeEngine.instances, folds):
        assert engine.fit_X.shape[0] == len(fold.train_indices)
        assert engine.fit_y.shape[0] == len(fold.train_indices)



def test_fold_local_promotion_requires_exact_identity_raw_space_contract():
    state = {
        "input_feature_count": 2,
        "x_scales": [1.0, 1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 1.0,
        "feature_names": ["x0", "x1"],
    }
    item = {
        "fit_expression": "x0 * x1",
        "fit_variable_names": ["x0", "x1"],
        "fit_transform_state": state,
        "outer_x_log_flags": [False, False],
        "outer_y_log": False,
        "seed": 17,
        "repeat": 0,
        "fold": 1,
        "fit_rows": 64,
        "validation_rows": 16,
    }

    promoted = fold_search.extract_identity_safe_fold_promotions(
        [item], ["x0", "x1"]
    )
    assert len(promoted) == 1
    assert promoted[0]["expression"] == "x0 * x1"
    assert promoted[0]["fit_expression"] == "x0 * x1"
    assert promoted[0]["fit_variable_names"] == ["x0", "x1"]
    assert promoted[0]["fit_transform_state"] == state
    assert promoted[0]["fit_transform_state"] is not state
    assert promoted[0]["promotion_contract"] == "identity_raw_space_v1"
    assert promoted[0]["far_test_data_used"] is False


def test_fold_local_promotion_fails_closed_for_nonidentity_transforms():
    base_state = {
        "input_feature_count": 2,
        "x_scales": [1.0, 1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 1.0,
        "feature_names": ["x0", "x1"],
    }
    base = {
        "fit_expression": "x0 * x1",
        "fit_variable_names": ["x0", "x1"],
        "fit_transform_state": base_state,
        "outer_x_log_flags": [False, False],
        "outer_y_log": False,
    }
    cases = []
    scaled = {**base, "fit_transform_state": {**base_state, "x_scales": [2.0, 1.0]}}
    logged_x = {**base, "outer_x_log_flags": [True, False]}
    logged_y = {**base, "outer_y_log": True}
    scaled_y = {**base, "fit_transform_state": {**base_state, "y_std": 3.0}}
    engineered = {**base, "fit_transform_state": {**base_state, "gm_pairs": [[0, 1]]}}
    renamed = {**base, "fit_variable_names": ["safe_x0", "x1"]}
    cases.extend([scaled, logged_x, logged_y, scaled_y, engineered, renamed])

    assert fold_search.extract_identity_safe_fold_promotions(
        cases, ["x0", "x1"]
    ) == []


def test_fold_promotion_audit_counts_searches_not_unique_expressions():
    state = {
        "input_feature_count": 1,
        "x_scales": [1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 1.0,
        "feature_names": ["x0"],
    }
    valid = {
        "fit_expression": "x0**2",
        "fit_variable_names": ["x0"],
        "fit_transform_state": state,
        "outer_x_log_flags": [False],
        "outer_y_log": False,
        "seed": 5,
    }
    invalid = {
        **valid,
        "fit_transform_state": {**state, "x_scales": [2.0]},
    }
    audit = {}
    promoted = fold_search.extract_identity_safe_fold_promotions(
        [valid, {**valid, "fold": 2}, invalid], ["x0"], audit=audit
    )
    assert len(promoted) == 1
    assert len(promoted[0]["fold_origins"]) == 2
    assert audit["identity_safe_fold_searches"] == 2
    assert audit["ineligible_transform_contract"] == 1
    assert len(audit["fold_search_audit"]) == 3
    assert audit["fold_search_audit"][0]["raw_space_eligible"] is True
    assert audit["fold_search_audit"][2]["raw_space_eligible"] is False
    assert audit["fold_search_audit"][2]["eligibility_reason"] == "nonidentity_input_scale"
    assert promoted[0]["recurrence_count"] == 2
