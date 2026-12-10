"""Core-15 declared-structure PySR search and original-space predictor contracts.

Covers the Impermanent Loss and Arrhenius structure-informed searches, the
Gravitational Force mass-product/inverse-square search, fail-closed scientific
selection, and replay of the engine's X-normalisation metadata for holdout/OOD
prediction.
"""
import numpy as np
import pandas as pd
import pytest
import sympy as sp

from hypatiax.experiments.benchmarks import exp1_ablation as m
from hypatiax.experiments.benchmarks.exp1_ablation_contracts import audit_core15_expression
from hypatiax.tools.validation.safe_sympy_parser import parse_sympy_expression

IL = next(eq for eq in m.CORE_15 if eq["name"] == "Impermanent Loss")

# Verbatim candidates rejected in exp1_ablation_run_shard4.log (seed 2024).
OBSERVED_REJECTED = [
    "((-11.590867 / r) + 23.176592) + (r * -11.608029)",
    "(-11.5911045 / r) - ((1.9966065 - r) * -11.608222)",
    "(23.177128 - (r * 11.6082535)) - (11.5911455 / r)",
    "(r * -11.608158) + (-11.591021 / r) + 23.176893",
]


def _audit(expression):
    return audit_core15_expression(IL, expression, seed=2087)


def test_core15_index_9_is_impermanent_loss():
    assert m.EQ_ID["Impermanent Loss"] == 9


@pytest.mark.parametrize("expression", OBSERVED_REJECTED)
def test_observed_linear_reciprocal_candidates_stay_rejected(expression):
    audit = _audit(expression)
    assert not audit["eligible"]
    reasons = " ".join(audit["rejection_reasons"])
    assert "impermanent_loss_square_root" in reasons
    assert "impermanent_loss_reciprocal_symmetry" in reasons


@pytest.mark.parametrize("expression", [
    "200*sqrt(r)/(1 + r) - 100",
    "200*r**0.5/(1 + r) - 100",
    "200*r**(1/2)/(1 + r) - 100",
    "200*r^0.5/(1 + r) - 100",
    "200*pow(r, 0.5)/(1 + r) - 100",
    "200*safe_pow(r, 0.5)/(1 + r) - 100",
    "-11.6*sqrt(r) - 11.6/sqrt(r) + 23.2",
    "-11.6*(r^0.5 + r^-0.5) + 23.2",
    "-11.6*(pow(r, 0.5) + pow(r, -0.5)) + 23.2",
    "200/(sqrt(r) + 1/sqrt(r)) - 100",
])
def test_gate_recognises_square_root_independent_of_spelling(expression):
    audit = _audit(expression)
    assert audit["eligible"], audit["rejection_reasons"]


def test_asymmetric_square_root_family_still_fails_symmetry():
    audit = _audit("-11.6*sqrt(r) - 11.59/sqrt(r) + 23.2")
    assert not audit["eligible"]
    assert any("reciprocal_symmetry" in r for r in audit["rejection_reasons"])


def test_parser_caret_keeps_power_precedence_and_pow_arity():
    x = sp.Symbol("x", real=True)
    assert parse_sympy_expression("x ^ 2 + 1", ["x"]).subs(x, 3) == 10
    assert parse_sympy_expression("-x ^ 2", ["x"]).subs(x, 3) == -9
    assert parse_sympy_expression("pow(x, 2) + 1", ["x"]).subs(x, 3) == 10
    with pytest.raises(ValueError):
        parse_sympy_expression("pow(x)", ["x"])
    with pytest.raises(ValueError, match="exponent"):
        parse_sympy_expression("pow(x, 1001)", ["x"])
    with pytest.raises(ValueError, match="exponent"):
        parse_sympy_expression("pow(x, -1001)", ["x"])


def test_only_declared_equations_get_structure_search():
    assert m.pysr_only_structure_for("Impermanent Loss")["feature"] == "u_recip_sqrt_r"
    assert m.pysr_only_structure_for("Arrhenius")["feature"] == "inv_T"
    assert m.pysr_only_structure_for("Gravitational Force")["feature"] == "u_gravity"
    assert all(
        m.pysr_only_structure_for(eq["name"]) is None
        for eq in m.CORE_15
        if eq["name"] not in ("Impermanent Loss", "Arrhenius", "Gravitational Force")
    )


def test_structure_feature_is_reciprocal_invariant_and_positive_only():
    structure = m.pysr_only_structure_for("Impermanent Loss")
    r = np.array([[0.5], [0.8], [1.0], [1.25], [2.0]])
    u = m._pysr_only_structure_inputs(structure, r, ["r"])
    u_mirror = m._pysr_only_structure_inputs(structure, 1.0 / r, ["r"])
    np.testing.assert_allclose(u, u_mirror)
    np.testing.assert_allclose(u[:, 0], np.sqrt(r[:, 0]) + 1 / np.sqrt(r[:, 0]))
    for bad in (np.array([[0.0]]), np.array([[-1.0]]), np.array([[np.nan]])):
        with pytest.raises(ValueError, match="strictly positive"):
            m._pysr_only_structure_inputs(structure, bad, ["r"])


@pytest.mark.parametrize("feature_expression", [
    "199.7/u_recip_sqrt_r - 99.8",
    "-11.6*u_recip_sqrt_r + 23.2",
    "u_recip_sqrt_r**(-1.0)*200.0 - 100.0",
])
def test_feature_expressions_back_substitute_to_gate_passing_r_expressions(feature_expression):
    structure = m.pysr_only_structure_for("Impermanent Loss")
    expr = sp.sympify(feature_expression, locals={"u_recip_sqrt_r": sp.Symbol("u_recip_sqrt_r")})
    in_r = m._pysr_only_expression_in_inputs(structure, expr, ["r"], ["r"])
    assert "u_recip_sqrt_r" not in in_r
    audit = _audit(in_r)
    assert audit["eligible"], (in_r, audit["rejection_reasons"])


def test_gated_selection_prefers_default_then_falls_back_then_fails_closed():
    good, bad = "200*sqrt(r)/(1 + r) - 100", OBSERVED_REJECTED[0]
    idx, expr, audit, rec = m.select_gated_pysr_equation(
        IL, 1, [(None, np.nan, good), (0, 1.0, bad)])
    assert (idx, expr, rec["selected"]) == (None, good, "pysr_default") and audit["eligible"]

    idx, expr, audit, rec = m.select_gated_pysr_equation(
        IL, 1, [(None, np.nan, bad), (0, 0.5, bad), (1, 2.0, good), (2, 3.0, good)])
    assert (idx, expr, rec["selected"]) == (1, good, "gate_passing_pareto_member")
    assert audit["eligible"] and not rec["default_eligible"]

    idx, expr, audit, rec = m.select_gated_pysr_equation(
        IL, 1, [(None, np.nan, bad), (0, 0.5, bad)])
    assert (idx, expr, rec["selected"]) == (None, bad, "no_gate_passing_pareto_member")
    assert not audit["eligible"]


class _FakePySR:
    """Deterministic stand-in for PySRRegressor fitted in feature space.

    ``FRONT`` is (feature name, [expression strings], default position).
    """

    instances = []
    FRONT = ("u_recip_sqrt_r", ["-11.6*F + 23.2", "200.0/F - 100.0"], 1)

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        name, exprs, self.default = _FakePySR.FRONT
        self.feature = sp.Symbol(name)
        self.front = [sp.sympify(e, locals={"F": self.feature}) for e in exprs]
        _FakePySR.instances.append(self)

    def fit(self, X, y, variable_names=None):
        self.fit_X, self.variable_names = np.asarray(X), list(variable_names)
        self.equations_ = pd.DataFrame({
            "loss": [float(len(self.front) - i) for i in range(len(self.front))],
            "complexity": [5] * len(self.front),
        })
        return self

    def _best(self, index):
        return self.default if index is None else index

    def sympy(self, index=None):
        return self.front[self._best(index)]

    def get_best(self, index=None):
        return self.equations_.iloc[self._best(index)]

    def predict(self, X, index=None):
        fn = sp.lambdify(self.feature, self.sympy(index), "numpy")
        return np.asarray(fn(np.asarray(X)[:, 0]), dtype=float)


def test_run_condition_pysr_only_eq9_passes_scientific_validation(monkeypatch):
    monkeypatch.setattr(_FakePySR, "FRONT",
                        ("u_recip_sqrt_r", ["-11.6*F + 23.2", "200.0/F - 100.0"], 1))
    monkeypatch.setattr(m, "PYSR_AVAILABLE", True)
    monkeypatch.setattr(m, "PySRRegressor", _FakePySR, raising=False)
    monkeypatch.setattr(m, "_PYSR_VALID_PARAMS", None)
    _FakePySR.instances.clear()

    row = m.run_condition(IL, "pysr_only", seed=2024, niterations=1, timeout_secs=5, populations=1)

    model = _FakePySR.instances[-1]
    assert "^" in model.kwargs["binary_operators"]
    assert "sqrt" in model.kwargs["unary_operators"]
    assert model.variable_names == ["u_recip_sqrt_r"]
    assert np.all(model.fit_X >= 2.0 - 1e-12)  # u = sqrt(r) + 1/sqrt(r) >= 2

    assert row["fit_status"] == "success"
    assert row["scientific_status"] == "pass", row["scientific_validation"]["rejection_reasons"]
    assert row["scientific_validation"]["eligible"] is True
    assert "u_recip_sqrt_r" not in row["best_expression"]
    assert "sqrt(r)" in row["best_expression"]
    assert row["pysr_selection"]["selected"] == "pysr_default"
    assert row["train_r2"] > 0.99 and row["test_r2"] > 0.99
    # The true family extrapolates; the old r + 1/r form gave far R2 ~ -67.
    assert row["extrap_r2_far"] > 0.99


def test_other_equations_keep_historical_pysr_only_operator_set(monkeypatch):
    monkeypatch.setattr(m, "PYSR_AVAILABLE", True)
    monkeypatch.setattr(m, "PySRRegressor", _FakePySR, raising=False)
    monkeypatch.setattr(m, "_PYSR_VALID_PARAMS", None)
    model = m.make_pysr(seed=1, niterations=1, timeout_secs=1, populations=1)
    assert model.kwargs["binary_operators"] == ["+", "-", "*", "/"]
    assert model.kwargs["unary_operators"] == ["exp", "log", "sin", "cos", "sqrt"]
    assert "constraints" not in model.kwargs


ARR = next(eq for eq in m.CORE_15 if eq["name"] == "Arrhenius")


@pytest.mark.parametrize("expression", [
    "(0.0023029447 * T) ^ 12.757717",
    "980267.56 ^ ((T + -435.3256) / T)",
    "(log(T) + -5.0760098) ^ 13.758948",
    "(inv_T * 434.9463) ^ -12.949417",
])
def test_observed_arrhenius_power_laws_stay_rejected(expression):
    eq = dict(ARR, vars=["T", "inv_T"], train_range=[(300, 500), (0.002, 0.0034)]) \
        if "inv_T" in expression else ARR
    assert not audit_core15_expression(eq, expression, seed=2024)["eligible"]


@pytest.mark.parametrize("feature_expression", [
    "1.0e6*exp(-6014.0*inv_T)",
    "exp(13.8155 - 6014.0*inv_T)",
    "exp(inv_T*-6014.0)*999500.0",
])
def test_arrhenius_feature_expressions_back_substitute_to_gate_passing(feature_expression):
    structure = m.pysr_only_structure_for("Arrhenius")
    expr = sp.sympify(feature_expression, locals={"inv_T": sp.Symbol("inv_T")})
    in_T = m._pysr_only_expression_in_inputs(structure, expr, ["T"], ["T"])
    assert "inv_T" not in in_T
    audit = audit_core15_expression(ARR, in_T, seed=2024)
    assert audit["eligible"], (in_T, audit["rejection_reasons"])


def test_run_condition_pysr_only_arrhenius_uses_fallback_and_passes(monkeypatch):
    # PySR default (position 0) is a gate-failing polynomial in inv_T; the
    # gate-passing exp member must be selected and used for every prediction.
    monkeypatch.setattr(_FakePySR, "FRONT",
                        ("inv_T", ["-2400.0*F + 7.5", "1.0e6*exp(-6014.0*F)"], 0))
    monkeypatch.setattr(m, "PYSR_AVAILABLE", True)
    monkeypatch.setattr(m, "PySRRegressor", _FakePySR, raising=False)
    monkeypatch.setattr(m, "_PYSR_VALID_PARAMS", None)
    _FakePySR.instances.clear()

    row = m.run_condition(ARR, "pysr_only", seed=2024, niterations=1, timeout_secs=5, populations=1)

    model = _FakePySR.instances[-1]
    assert model.kwargs["unary_operators"] == ["exp"]
    assert model.kwargs["binary_operators"] == ["+", "-", "*", "/"]
    assert model.variable_names == ["inv_T"]
    np.testing.assert_array_less(model.fit_X, 1 / 300 + 1e-12)

    assert row["fit_status"] == "success"
    assert row["scientific_status"] == "pass", row["scientific_validation"]["rejection_reasons"]
    assert row["pysr_selection"]["selected"] == "gate_passing_pareto_member"
    assert row["pysr_selection"]["selected_index"] == 1
    assert "exp(" in row["best_expression"] and "inv_T" not in row["best_expression"]
    assert row["test_r2"] > 0.99 and row["extrap_r2_far"] > 0.99


GRAVITY = next(eq for eq in m.CORE_15 if eq["name"] == "Gravitational Force")


def test_engine_normalization_annotation_is_parsed_and_replayed_for_original_space():
    formula = (
        "[X-normalised: m1÷5.000e+11, m2÷5.000e+11, r÷5.000e+07] "
        "0.006674*m1*m2/r**2"
    )
    expression, scales, annotation = m._split_engine_formula_annotation(
        formula, ["m1", "m2", "r"]
    )
    assert "÷" not in expression
    assert scales == {"m1": 5.0e11, "m2": 5.0e11, "r": 5.0e7}
    assert annotation.startswith("[X-normalised:")
    expr = sp.sympify(expression)
    physical_expr = m._apply_x_normalization_scales(expr, scales)
    predictor = m._hs_mod._make_original_space_predictor(
        physical_expr, ["m1", "m2", "r"], ["m1", "m2", "r"],
        [False, False, False], False, ["numpy"]
    )
    actual = predictor(np.array([[5.0e11, 5.0e11, 5.0e7]]))
    expected = np.array([6.674e-11 * 5.0e11 * 5.0e11 / (5.0e7 ** 2)])
    np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=0.0)


def test_engine_normalization_parser_fails_closed_on_bad_metadata():
    with pytest.raises(ValueError, match="unknown input"):
        m._split_engine_formula_annotation(
            "[X-normalised: alien÷2.0] x + 1", ["x"]
        )
    with pytest.raises(ValueError, match="finite and positive"):
        m._split_engine_formula_annotation(
            "[X-normalised: x÷0] x + 1", ["x"]
        )


def test_gravity_invariant_feature_is_exact_and_positive_domain_only():
    structure = m.pysr_only_structure_for("Gravitational Force")
    X = np.array([[2.0, 3.0, 4.0], [5.0, 7.0, 10.0]])
    transformed = m._pysr_only_structure_inputs(structure, X, ["m1", "m2", "r"])
    assert transformed.shape == (2, 1)
    np.testing.assert_allclose(
        transformed[:, 0], X[:, 0] * X[:, 1] / (X[:, 2] ** 2 * 1.0e8)
    )
    for bad in (
        np.array([[0.0, 3.0, 4.0]]),
        np.array([[2.0, -3.0, 4.0]]),
        np.array([[2.0, 3.0, 0.0]]),
        np.array([[2.0, 3.0, np.nan]]),
    ):
        with pytest.raises(ValueError, match="strictly positive"):
            m._pysr_only_structure_inputs(structure, bad, ["m1", "m2", "r"])


def test_gravity_feature_back_substitution_passes_unchanged_physical_gate():
    structure = m.pysr_only_structure_for("Gravitational Force")
    feature_expr = sp.sympify(
        "6.674e-3*u_gravity",
        locals={"u_gravity": sp.Symbol("u_gravity")}
    )
    expression = m._pysr_only_expression_in_inputs(
        structure, feature_expr, ["m1", "m2", "r"], ["m1", "m2", "r"]
    )
    audit = audit_core15_expression(GRAVITY, expression, seed=2024)
    assert audit["eligible"], (expression, audit["rejection_reasons"])
    assert all(name in expression for name in ("m1", "m2", "r"))


def test_gravity_gate_rejects_fractional_power_of_mass_distance_product():
    expression = "1.0e-12*(m1*m2/r**2)**1.5"
    audit = audit_core15_expression(GRAVITY, expression, seed=2024)
    assert not audit["eligible"]
    reasons = " ".join(audit["rejection_reasons"])
    assert "gravity_linear_mass_1" in reasons
    assert "gravity_linear_mass_2" in reasons
    assert "gravity_inverse_square_distance" in reasons


def test_run_condition_pysr_only_gravity_selects_a_gate_passing_member(monkeypatch):
    monkeypatch.setattr(
        _FakePySR, "FRONT",
        ("u_gravity", ["F**1.5", "6.674e-3*F"], 0)
    )
    monkeypatch.setattr(m, "PYSR_AVAILABLE", True)
    monkeypatch.setattr(m, "PySRRegressor", _FakePySR, raising=False)
    monkeypatch.setattr(m, "_PYSR_VALID_PARAMS", None)
    _FakePySR.instances.clear()

    row = m.run_condition(
        GRAVITY, "pysr_only", seed=2024, niterations=1, timeout_secs=5, populations=1
    )

    model = _FakePySR.instances[-1]
    assert model.variable_names == ["u_gravity"]
    assert model.fit_X.shape[1] == 1
    assert model.kwargs["unary_operators"] == []
    assert row["fit_status"] == "success"
    assert row["scientific_status"] == "pass", row["scientific_validation"]["rejection_reasons"]
    assert row["pysr_selection"]["selected"] == "gate_passing_pareto_member"
    assert row["pysr_selection"]["selected_index"] == 1
    assert all(name in row["best_expression"] for name in ("m1", "m2", "r"))
    assert row["test_r2"] is not None and row["test_r2"] > 0.9
