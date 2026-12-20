"""Regression: typed candidate selection must not trust the compatibility winner."""
from types import SimpleNamespace

import numpy as np

from hypatiax.experiments.benchmarks.exp1_ablation_contracts import (
    build_core15_discovery_problem,
    build_integrated_protocol_events,
    validate_integrated_protocol_events,
)
from hypatiax.tools.symbolic.discovery_validation import CandidateValidator
from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
    HybridDiscoverySystem,
    _should_apply_extreme_log_transform,
)


class _FakeSymbolicEngine:
    def __init__(self):
        self.config = SimpleNamespace(
            use_transcendental_compositions=False,
            unary_operators=[],
        )
        self.llm_engine = None

    def discover(self, *args, **kwargs):
        raise AssertionError("test must install its candidate-envelope fixture")


def _system(problem):
    system = HybridDiscoverySystem.__new__(HybridDiscoverySystem)
    system.symbolic_engine = _FakeSymbolicEngine()
    system.max_retries = 1
    system._pysr_deterministic = False
    system.enable_physics_fallback = False
    system.physics_fallback_threshold = 0.85
    system._active_discovery_problem = problem
    system._candidate_validator = CandidateValidator()
    system.stats = {
        "symbolic_attempts": 0,
        "llm_skipped": 0,
        "llm_guided": 0,
        "symbolic_successes": 0,
        "symbolic_failures": 0,
        "physics_used": 0,
        "physics_successes": 0,
    }
    system._check_expression_quality = lambda expression, r2: {
        "is_overfit": False,
        "complexity": 3,
        "warnings": [],
    }
    system._detect_rational_pattern = lambda X, y: False
    return system


def test_training_only_pareto_selects_valid_llm_hypothesis_over_bad_compatibility_winner():
    variables = ["n", "T", "V"]
    equation = {
        "name": "Ideal Gas Law",
        "domain": "Physics",
        "vars": variables,
        "train_range": [(0.1, 5.0), (200.0, 500.0), (0.01, 1.0)],
    }
    problem = build_core15_discovery_problem(equation, variables, seed=42)
    system = _system(problem)

    rng = np.random.default_rng(42)
    X = np.column_stack((
        rng.uniform(0.1, 5.0, 60),
        rng.uniform(200.0, 500.0, 60),
        rng.uniform(0.01, 1.0, 60),
    ))
    y = X[:, 0] * X[:, 1] / X[:, 2]
    system._active_training_validation_settings = {
        "n_splits": 2,
        "validation_fraction": 0.2,
        "minimum_valid_folds": 2,
        "minimum_candidate_pool_size": 1,
        "coefficient_max_nfev": 500,
    }
    system._active_training_validation_seed = 42
    system._discover_X_orig = X
    system._discover_y_orig = y
    system.symbolic_engine._predict_from_equation = (
        lambda expression, values, names: (
            values[:, names.index("n")] * values[:, names.index("T")]
            / values[:, names.index("V")]
        )
    )
    identity = {
        "input_feature_count": 3,
        "x_scales": [1.0, 1.0, 1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "y_std": 1.0,
        "feature_names": variables,
        "transform_source": "test_identity",
    }
    system.symbolic_engine.discover = lambda *args, **kwargs: {
        # Deliberately invalid legacy compatibility winner.
        "expression": "sqrt(n*5.4327)",
        "r2_score": 0.999,
        "llm_mode": "hybrid_pysr_better",
        "discovery_candidates_schema": "discovery_candidates_v1",
        "discovery_candidates": [
            {
                "candidate_id": "ideal-gas-llm",
                "expression": "n*T/V",
                "fit_expression": "n*T/V",
                "fit_variable_names": variables,
                "fit_transform_state": identity,
                "source": "llm_proposal",
                "source_provenance": [{"source": "llm_proposal", "strategy": "llm_hypothesis"}],
                "search_strategy": "llm_hypothesis",
                "seed": 42,
            },
            {
                "candidate_id": "ideal-gas-pysr",
                "expression": "sqrt(n*5.4327)",
                "fit_expression": "sqrt(n*5.4327)",
                "fit_variable_names": variables,
                "fit_transform_state": identity,
                "source": "pysr_search",
                "source_provenance": [{"source": "pysr_search", "strategy": "pysr_refinement"}],
                "search_strategy": "pysr_refinement",
                "seed": 42,
            },
        ],
        "discovery_candidate_generation": {
            "llm_hypotheses_observed": 1,
            "pysr_search_generated_candidate": True,
            "pysr_skipped_by_llm_acceptance": False,
            "deduplicated_candidate_count": 2,
        },
    }

    result = system._discover_with_retry(
        X=X,
        y=y,
        variable_names=variables,
        variable_descriptions={name: name for name in variables},
        variable_units={},
        equation_name="Ideal Gas Law",
    )

    report = result["discovery_report"]
    assert report["status"] == "accepted"
    assert result["candidate_source"] == "llm_proposal"
    assert all(name in result["expression"] for name in variables)
    assert "sqrt" not in result["expression"].lower()
    candidates = {item["source"]: item for item in report["candidates"]}
    assert candidates["llm_proposal"]["eligible"] is True
    assert candidates["pysr_search"]["eligible"] is False
    assert "required input variable" in " ".join(
        candidates["pysr_search"]["rejection_reasons"]
    )



def test_core15_physics_contract_preserves_original_variable_space():
    physics_equation = {
        "name": "Gravitational Force",
        "domain": "Physics",
        "vars": ["m1", "m2", "r"],
        "train_range": [(1.0, 5.0), (2.0, 8.0), (3.0, 9.0)],
    }
    chemistry_equation = {
        "name": "Arrhenius",
        "domain": "Chemistry",
        "vars": ["A", "Ea", "R", "T"],
        "train_range": [(1.0, 5.0), (2.0, 8.0), (3.0, 9.0), (4.0, 10.0)],
    }

    physics_problem = build_core15_discovery_problem(
        physics_equation, physics_equation["vars"], seed=777
    )
    chemistry_problem = build_core15_discovery_problem(
        chemistry_equation, chemistry_equation["vars"], seed=777
    )

    assert physics_problem.metadata["preserve_original_variable_space"] is True
    assert _should_apply_extreme_log_transform(physics_problem) is False
    assert chemistry_problem.metadata["preserve_original_variable_space"] is False
    assert _should_apply_extreme_log_transform(chemistry_problem) is True


def test_physics_candidate_gate_reconstructs_linear_scales_without_log_terms():
    variables = ["m", "v"]
    equation = {
        "name": "Kinetic Energy",
        "domain": "Physics",
        "vars": variables,
        "train_range": [(1.0, 5.0), (2.0, 8.0)],
    }
    problem = build_core15_discovery_problem(equation, variables, seed=777)
    system = _system(problem)
    system._discover_x_log_flags = [False, False]
    system._discover_y_log = False

    system.symbolic_engine.discover = lambda *args, **kwargs: {
        "expression": "[X-normalised] 0.5*m*v**2",
        "fit_expression": "0.5*m*v**2",
        "fit_variable_names": variables,
        "fit_transform_state": {
            "input_feature_count": 2,
            "x_scales": [2.0, 3.0],
            "gm_pairs": [],
            "ratio_pairs": [],
            "y_std": 4.0,
            "feature_names": variables,
            "transform_source": "test_linear_scaling",
        },
        "r2_score": 0.999,
        "llm_mode": "none",
    }

    X = np.array([[1.0, 2.0], [2.0, 3.0], [3.0, 4.0], [4.0, 5.0]])
    y = 2.0 * X[:, 0] * X[:, 1] ** 2
    result = system._discover_with_retry(
        X=X,
        y=y,
        variable_names=variables,
        variable_descriptions={"m": "mass", "v": "velocity"},
        variable_units={},
        equation_name="Kinetic Energy",
    )

    assert result["candidate_validation_status"] == "eligible"
    assert result["candidate_validation"]["eligible"] is True
    physical_expression = result["candidate_validation"]["expression"]
    assert "log" not in physical_expression.lower()
    assert "m" in physical_expression and "v" in physical_expression


def test_extreme_scale_preprocessing_preserves_raw_space_for_all_core15_physics_laws():
    from hypatiax.tools.symbolic.extreme_scale_preprocessing import (
        apply_extreme_scale_preprocessing,
    )

    cases = [
        (
            {"name": "Kinetic Energy", "domain": "Physics", "vars": ["m", "v"],
             "train_range": [(1e10, 1e12), (1e2, 1e4)]},
            "0.5*m*v**2",
        ),
        (
            {"name": "Gravitational Force", "domain": "Physics", "vars": ["m1", "m2", "r"],
             "train_range": [(1e10, 1e12), (1e10, 1e12), (1e6, 1e8)]},
            "6.674e-11*m1*m2/r**2",
        ),
        (
            {"name": "Ideal Gas Law", "domain": "Physics", "vars": ["n", "T", "V"],
             "train_range": [(0.1, 5.0), (200.0, 500.0), (0.01, 1.0)]},
            "n*T/V",
        ),
    ]
    for equation, expression in cases:
        names = equation["vars"]
        problem = build_core15_discovery_problem(equation, names, seed=777)
        assert problem.metadata["preserve_original_variable_space"] is True
        X = np.array([
            [1e10 + i * 1e10 for i in range(len(names))],
            [1e12 + i * 1e11 for i in range(len(names))],
            [1e13 + i * 1e12 for i in range(len(names))],
        ], dtype=float)
        y = np.array([1e-12, 1e2, 1e14], dtype=float)
        X_fit, y_fit, x_flags, y_flag, applied = apply_extreme_scale_preprocessing(
            X, y, preserve_original_variable_space=True
        )
        np.testing.assert_array_equal(X_fit, X)
        np.testing.assert_array_equal(y_fit, y)
        assert x_flags == [False] * len(names)
        assert y_flag is False
        assert applied is False

        audit = CandidateValidator().validate(
            problem, expression, source="unknown",
            search_strategy="offline_regression", seed=777,
        ).to_dict()
        assert audit["eligible"] is True, (equation["name"], audit)


def test_non_physics_extreme_scale_preprocessing_retains_signed_log_behavior():
    from hypatiax.tools.symbolic.extreme_scale_preprocessing import (
        apply_extreme_scale_preprocessing,
    )

    X = np.array([[1.0, 1e2], [1e6, 1e8], [1e12, 1e14]], dtype=float)
    y = np.array([1.0, 1e6, 1e12], dtype=float)
    X_fit, y_fit, x_flags, y_flag, applied = apply_extreme_scale_preprocessing(
        X, y, preserve_original_variable_space=False
    )
    assert applied is True
    assert x_flags == [True, True]
    assert y_flag is True
    assert not np.array_equal(X_fit, X)
    assert not np.array_equal(y_fit, y)


def test_discover_passes_raw_arrays_to_engine_for_all_core15_physics_laws():
    """Exercise the real discover adapter, stopping before any search/provider call."""
    cases = [
        (
            {"name": "Kinetic Energy", "domain": "Physics", "vars": ["m", "v"],
             "train_range": [(1e10, 1e12), (1e2, 1e4)]},
            np.array([[1e10, 1e2], [1e11, 1e3], [1e12, 1e4]], dtype=float),
            np.array([5e13, 5e16, 5e19], dtype=float),
        ),
        (
            {"name": "Gravitational Force", "domain": "Physics", "vars": ["m1", "m2", "r"],
             "train_range": [(1e10, 1e12), (1e10, 1e12), (1e6, 1e8)]},
            np.array([[1e10, 2e10, 1e6], [1e11, 2e11, 1e7], [1e12, 2e12, 1e8]], dtype=float),
            np.array([1e-2, 1e-3, 1e-4], dtype=float),
        ),
        (
            {"name": "Ideal Gas Law", "domain": "Physics", "vars": ["n", "T", "V"],
             "train_range": [(0.1, 5.0), (200.0, 500.0), (0.01, 1.0)]},
            np.array([[0.1, 200.0, 0.01], [1.0, 300.0, 0.1], [5.0, 500.0, 1.0]], dtype=float),
            np.array([2000.0, 3000.0, 2500.0], dtype=float),
        ),
    ]

    for equation, X, y in cases:
        names = equation["vars"]
        problem = build_core15_discovery_problem(equation, names, seed=777)
        system = _system(problem)
        system.domain = "Physics"
        system.use_llm = False
        system.symbolic_engine.domain = "Physics"
        system.symbolic_engine.config.binary_operators = []
        system.symbolic_engine.config.parsimony = 0.0
        observed = {}

        def stop_before_discovery(**kwargs):
            observed["X"] = np.asarray(kwargs["X"]).copy()
            observed["y"] = np.asarray(kwargs["y"]).copy()
            raise RuntimeError("intentional offline stop before engine/provider work")

        system.discover_validate_interpret = stop_before_discovery
        result = system.discover(
            X=X,
            y=y,
            var_names=names,
            description=equation["name"],
            metadata={
                "discovery_problem": problem,
                "domain": "Physics",
                "equation_name": equation["name"],
                "use_llm": False,
            },
        )

        np.testing.assert_array_equal(observed["X"], X)
        np.testing.assert_array_equal(observed["y"], y)
        assert system._discover_scale_log is False
        assert system._discover_x_log_flags == [False] * len(names)
        assert system._discover_y_log is False
        assert result["success"] is False
        assert "intentional offline stop" in result["error"]

def test_core15_physics_candidate_reconstruction_restores_raw_equations():
    """Linear fit scaling must be fully undone before physics gates see a formula."""
    cases = [
        (
            {"name": "Kinetic Energy", "domain": "Physics", "vars": ["m", "v"],
             "train_range": [(1.0, 5.0), (2.0, 8.0)]},
            ["m", "v"],
            "0.5*m*v**2",
            "2.25*m*v**2",
            [2.0, 3.0],
            4.0,
        ),
        (
            {"name": "Gravitational Force", "domain": "Physics", "vars": ["m1", "m2", "r"],
             "train_range": [(1.0, 5.0), (2.0, 8.0), (3.0, 9.0)]},
            ["m1", "m2", "r"],
            "6.674e-11*m1*m2/r**2",
            "(6.674e-11*6/175)*m1*m2/r**2",
            [2.0, 3.0, 5.0],
            7.0,
        ),
        (
            {"name": "Ideal Gas Law", "domain": "Physics", "vars": ["n", "T", "V"],
             "train_range": [(0.1, 5.0), (200.0, 500.0), (0.01, 1.0)]},
            ["n", "T", "V"],
            "n*T/V",
            "(6/35)*n*T/V",
            [2.0, 3.0, 5.0],
            7.0,
        ),
    ]

    for equation, variables, raw_expression, fit_expression, scales, y_scale in cases:
        problem = build_core15_discovery_problem(equation, variables, seed=777)
        system = _system(problem)
        system._discover_x_log_flags = [False] * len(variables)
        system._discover_y_log = False
        system.symbolic_engine.discover = lambda *args, **kwargs: {
            "expression": "[linearly scaled fit expression]",
            "fit_expression": fit_expression,
            "fit_variable_names": variables,
            "fit_transform_state": {
                "input_feature_count": len(variables),
                "x_scales": scales,
                "gm_pairs": [],
                "ratio_pairs": [],
                "y_std": y_scale,
                "feature_names": variables,
                "transform_source": "test_linear_scaling",
            },
            "r2_score": 0.999,
            "llm_mode": "none",
        }

        X = np.ones((6, len(variables)), dtype=float)
        for index in range(len(variables)):
            X[:, index] = np.linspace(index + 1.0, index + 2.0, len(X))
        y = np.ones(len(X), dtype=float)
        result = system._discover_with_retry(
            X=X,
            y=y,
            variable_names=variables,
            variable_descriptions={name: name for name in variables},
            variable_units={},
            equation_name=equation["name"],
        )

        assert result["candidate_validation_status"] == "eligible", (
            equation["name"], result.get("candidate_validation")
        )
        reconstructed = result["candidate_validation"]["expression"]
        assert "log" not in reconstructed.lower()
        assert all(name in reconstructed for name in variables)
        # Compare numerically over positive in-domain points; decimal constants
        # can differ by harmless floating-point representation after reconstruction.
        import sympy as sp
        symbols = [sp.Symbol(name) for name in variables]
        reconstructed_fn = sp.lambdify(symbols, sp.sympify(reconstructed), "numpy")
        raw_fn = sp.lambdify(symbols, sp.sympify(raw_expression), "numpy")
        points = [np.full(4, 2.0 + index) for index in range(len(variables))]
        np.testing.assert_allclose(
            reconstructed_fn(*points), raw_fn(*points),
            rtol=1e-12, atol=1e-24,
            err_msg=f"{equation['name']}: {reconstructed}",
        )


def test_original_space_predictor_keeps_core15_physics_outputs_untransformed():
    import sympy as sp
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _make_original_space_predictor,
    )

    cases = [
        (["m", "v"], "0.5*m*v**2", np.array([[2.0, 3.0], [4.0, 5.0]])),
        (["m1", "m2", "r"], "6.674e-11*m1*m2/r**2",
         np.array([[2.0, 3.0, 4.0], [4.0, 5.0, 6.0]])),
        (["n", "T", "V"], "n*T/V", np.array([[1.0, 300.0, 0.5], [2.0, 400.0, 0.8]])),
    ]
    for names, expression, X in cases:
        predictor = _make_original_space_predictor(
            sp.sympify(expression),
            names,
            names,
            [False] * len(names),
            False,
            ["numpy"],
        )
        expected = np.asarray(
            sp.lambdify([sp.Symbol(name) for name in names], sp.sympify(expression), "numpy")(
                *[X[:, index] for index in range(len(names))]
            ),
            dtype=float,
        )
        np.testing.assert_allclose(predictor(X), expected, rtol=1e-12, atol=0.0)




def test_physics_fallback_disabled_is_explicitly_not_attempted():
    variables = ["x"]
    equation = {
        "name": "Linear",
        "domain": "Physics",
        "vars": variables,
        "train_range": [(0.1, 5.0)],
    }
    problem = build_core15_discovery_problem(equation, variables, seed=42)
    system = _system(problem)
    system._active_discovery_problem = None
    system.symbolic_engine.discover = lambda *args, **kwargs: {
        "expression": "2*x",
        "r2_score": 0.99,
        "llm_mode": "none",
    }
    result = system._discover_with_retry(
        X=np.array([[1.0], [2.0], [3.0], [4.0]]),
        y=np.array([2.0, 4.0, 6.0, 8.0]),
        variable_names=variables,
        variable_descriptions={"x": "x"},
        variable_units={},
        equation_name="Linear",
    )
    telemetry = result["physics_fallback_telemetry"]
    assert telemetry["enabled"] is False
    assert telemetry["attempted"] is False
    assert telemetry["success"] is None
    assert telemetry["trigger_reason"] == "disabled"
    assert result["timed_out"] is False
    # LLM is inactive and the selected candidate came from the recorded PySR
    # search. Preserve the explicit route instead of collapsing it to "symbolic".
    assert result["selected_route"] == "pysr_only_or_llm_unavailable"
    assert result["selected_candidate_source"] == "pysr_search"
    assert result["pysr_search_used"] is True
    assert len(result["selected_predictor_identity"]) == 64


def test_physics_fallback_runtime_failure_is_retained(monkeypatch):
    variables = ["x"]
    equation = {
        "name": "Linear",
        "domain": "Physics",
        "vars": variables,
        "train_range": [(0.1, 5.0)],
    }
    problem = build_core15_discovery_problem(equation, variables, seed=42)
    system = _system(problem)
    system._active_discovery_problem = None
    system.enable_physics_fallback = True
    system.symbolic_engine.discover = lambda *args, **kwargs: {
        "expression": "x",
        "r2_score": 0.1,
        "llm_mode": "none",
    }

    class _FailingPhysicsRegressor:
        def fit_noise_aware(self, **kwargs):
            raise TimeoutError("physics fallback timed out")

    system._create_optimized_physics_regressor = lambda noise_level=None: _FailingPhysicsRegressor()
    try:
        system._discover_with_retry(
            X=np.array([[1.0], [2.0], [3.0], [4.0]]),
            y=np.array([1.0, 2.0, 3.0, 4.0]),
            variable_names=variables,
            variable_descriptions={"x": "x"},
            variable_units={},
            equation_name="Linear",
        )
    except ValueError:
        pass
    telemetry = system._physics_fallback_telemetry
    assert telemetry["attempted"] is True
    assert telemetry["fit_succeeded"] is False
    assert telemetry["success"] is False
    assert "TimeoutError" in telemetry["error"]



def _retry_case_system(discover, problem=None):
    system = _system(problem)
    system._active_discovery_problem = problem
    system.symbolic_engine.discover = discover
    return system


def _retry_case_inputs():
    return {
        "X": np.array([[1.0], [2.0], [3.0], [4.0]]),
        "y": np.array([2.0, 4.0, 6.0, 8.0]),
        "variable_names": ["x"],
        "variable_descriptions": {"x": "x"},
        "variable_units": {},
        "equation_name": "Linear",
    }


def test_candidate_selection_engine_telemetry_covers_success_and_adapter_projection():
    system = _retry_case_system(lambda *args, **kwargs: {
        "expression": "2*x",
        "r2_score": 0.99,
        "candidate_id": "candidate-success",
        "llm_mode": "none",
    })
    result = system._discover_with_retry(**_retry_case_inputs())
    telemetry = result["candidate_selection_telemetry"]

    assert telemetry["schema_version"] == "candidate_selection_engine_v1"
    assert telemetry["status"] == "selected"
    assert telemetry["selected_candidate_id"] == "candidate-success"
    assert telemetry["selected_candidate_source"] == "pysr_search"
    assert telemetry["attempt_count"] == 1
    assert telemetry["timed_out"] is False

    events = build_integrated_protocol_events({
        **result,
        "strategy": "symbolic",
        "generation_path": "symbolic+llm",
    })
    assert events["routing"]["selected_candidate_id"] == "candidate-success"
    assert events["routing"]["selected_route"] == "pysr_only_or_llm_unavailable"
    assert events["fallbacks"]["candidate_selection"]["engine_telemetry"] == telemetry
    assert validate_integrated_protocol_events(events) == []


def test_candidate_selection_engine_telemetry_preserves_provider_unavailable_fallback():
    report = {
        "status": "llm_unavailable_fallback_used",
        "selected_candidate_id": "fallback-candidate",
        "candidates": [{
            "candidate_id": "fallback-candidate",
            "source": "pysr_search",
            "eligible": True,
            "rejection_reasons": [],
        }],
    }
    system = _retry_case_system(lambda *args, **kwargs: {
        "expression": "2*x",
        "r2_score": 0.99,
        "candidate_id": "fallback-candidate",
        "llm_mode": "fallback_pysr_only",
        "llm_response_source": "live_api_error",
        # Synthetic provider failure must carry the same auditable request
        # evidence as the real SDK exception path.
        "llm_provider_request_count": 1,
        "llm_sdk_max_retries": 0,
        "llm_sdk_retries_disabled": True,
        "llm_prompt_sha256": "a" * 64,
        "discovery_report": report,
    })
    result = system._discover_with_retry(**_retry_case_inputs())
    telemetry = result["candidate_selection_telemetry"]

    assert telemetry["status"] == "selected"
    assert telemetry["provider_unavailable"] is True
    assert telemetry["provider_unavailable_fallback_used"] is True
    assert telemetry["selected_candidate_id"] == "fallback-candidate"

    events = build_integrated_protocol_events({
        **result,
        "strategy": "symbolic",
        "generation_path": "symbolic+llm",
    })
    candidate_fallback = events["fallbacks"]["candidate_selection"]
    assert candidate_fallback["status"] == "llm_unavailable_fallback_used"
    assert candidate_fallback["llm_unavailable_fallback_used"] is True
    assert events["routing"]["selected_candidate_id"] == "fallback-candidate"
    assert validate_integrated_protocol_events(events) == []


def test_candidate_selection_engine_telemetry_preserves_all_candidate_rejections():
    equation = {
        "name": "Linear",
        "domain": "Physics",
        "vars": ["x"],
        "train_range": [(0.1, 5.0)],
    }
    problem = build_core15_discovery_problem(equation, ["x"], seed=42)
    system = _retry_case_system(lambda *args, **kwargs: {
        "expression": "2",
        "r2_score": 0.99,
        "llm_mode": "none",
    }, problem=problem)
    try:
        system._discover_with_retry(**_retry_case_inputs())
    except ValueError as exc:
        assert "All 1 discovery attempts failed" in str(exc)
    else:
        raise AssertionError("a candidate missing the required input variable must be rejected")

    telemetry = system._last_candidate_selection_telemetry
    assert telemetry["status"] == "rejected"
    assert telemetry["candidate_count"] == 1
    assert telemetry["rejected_candidate_count"] == 1
    assert telemetry["selected_candidate_id"] is None

    events = build_integrated_protocol_events({
        "strategy": "error",
        "generation_path": "symbolic+llm",
        "success": False,
        "candidate_selection_telemetry": telemetry,
    })
    assert events["routing"]["selected_route"] is None
    assert events["routing"]["selected_candidate_id"] is None
    assert events["routing"]["selection_status"] == "rejected"
    assert validate_integrated_protocol_events(events) == []


def test_candidate_selection_engine_telemetry_preserves_timeout_and_exception_without_route():
    for error, expected_status in (
        (TimeoutError("symbolic search timed out"), "timed_out"),
        (RuntimeError("symbolic search crashed"), "exception"),
    ):
        def fail(*args, _error=error, **kwargs):
            raise _error

        system = _retry_case_system(fail)
        try:
            system._discover_with_retry(**_retry_case_inputs())
        except ValueError:
            pass
        else:
            raise AssertionError("failed discovery must not return a selected candidate")

        telemetry = system._last_candidate_selection_telemetry
        assert telemetry["status"] == expected_status
        assert telemetry["timed_out"] is (expected_status == "timed_out")
        assert telemetry["selected_candidate_id"] is None
        assert telemetry["error"]

        events = build_integrated_protocol_events({
            "strategy": "error",
            "generation_path": "symbolic+llm",
            "success": False,
            "timed_out": telemetry["timed_out"],
            "candidate_selection_telemetry": telemetry,
        })
        assert events["routing"]["selected_route"] is None
        assert events["routing"]["selected_candidate_id"] is None
        assert events["routing"]["selection_status"] == expected_status
        assert events["fallbacks"]["failure_evidence"]["timed_out"] is (
            expected_status == "timed_out"
        )
        assert validate_integrated_protocol_events(events) == []



def test_missing_or_non_finite_discovery_r2_is_recorded_and_fails_acceptance():
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import DiscoveryMode

    for missing_score in (None, float("nan"), float("inf")):
        system = HybridDiscoverySystem.__new__(HybridDiscoverySystem)
        system.use_llm = False
        system.llm_mode = "none"
        system.domain = "Chemistry"
        system.discovery_mode = DiscoveryMode.STRICT
        system.max_retries = 1
        system.stats = {"discoveries": 0, "validations": 0}
        system.results = []
        system._discover_with_retry = lambda *args, _score=missing_score, **kwargs: {
            "expression": "2*x",
            "r2_score": _score,
            "discovery_engine": "pysr_only",
        }
        system._safe_validate = lambda **kwargs: {
            "valid": True,
            "total_score": 100.0,
            "errors": [],
            "warnings": [],
        }

        result = system.discover_validate_interpret(
            X=np.array([[1.0], [2.0], [3.0], [4.0]]),
            y=np.array([2.0, 4.0, 6.0, 8.0]),
            variable_names=["x"],
            variable_descriptions={"x": "input"},
            variable_units={},
            description="linear smoke fixture",
            show_formatted=False,
        )

        assert result["validation"]["fit_metric_validation"]["status"] == "failed"
        assert (
            result["validation"]["fit_metric_validation"]["reason"]
            == "missing_or_non_finite_r2"
        )
        assert result["acceptance"]["accepted"] is False
        assert result["acceptance"]["reason"] == "missing_or_non_finite_r2"
