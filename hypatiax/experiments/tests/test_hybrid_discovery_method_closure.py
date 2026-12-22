import numpy as np

from hypatiax.core.constants import PHYSICAL_CONSTANTS
from hypatiax.safe_formula import parse_formula
from hypatiax.tools.symbolic.training_validation import make_symbolic_refit_predictor
from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
    BaseMethod,
    HybridSystemV50_2Method,
)
from hypatiax.tools.symbolic.hybrid_candidate_policy import (
    llm_only_short_circuit_allowed,
)


def test_hybrid_mode_does_not_skip_pysr_before_outer_fold_validation():
    assert not llm_only_short_circuit_allowed(
        "hybrid", score=0.999, threshold=0.95, structural_guard=False
    )


def test_non_hybrid_mode_preserves_existing_llm_short_circuit():
    assert llm_only_short_circuit_allowed(
        "seed", score=0.999, threshold=0.95, structural_guard=False
    )


def test_structural_risk_and_nonfinite_scores_never_short_circuit():
    assert not llm_only_short_circuit_allowed(
        "seed", score=0.999, threshold=0.95, structural_guard=True
    )
    assert not llm_only_short_circuit_allowed(
        "seed", score=float("nan"), threshold=0.95, structural_guard=False
    )


def test_hybrid_llm_high_training_score_does_not_short_circuit_pysr():
    # The hybrid candidate pool must reach outer fold validation before either
    # source is selected, even when the LLM's in-sample score is excellent.
    assert not llm_only_short_circuit_allowed(
        "hybrid", score=0.9999, threshold=0.95, structural_guard=False
    )


def test_fold_refit_parser_accepts_declared_physical_constants():
    predictor = make_symbolic_refit_predictor("h * x", ["x"])
    X_fit = np.array([[1.0], [2.0]])
    y_fit = 2.0 * PHYSICAL_CONSTANTS["h"] * X_fit[:, 0]
    X_validation = np.array([[3.0], [4.0]])
    prediction, _ = predictor(X_fit, y_fit, X_validation)
    # The declared h value is fixed, not a coefficient the fold refitter may alter.
    np.testing.assert_allclose(
        prediction, PHYSICAL_CONSTANTS["h"] * X_validation[:, 0]
    )


def test_adapter_does_not_label_subprocess_failure_as_no_credible_candidate():
    method = HybridSystemV50_2Method.__new__(HybridSystemV50_2Method)
    BaseMethod.__init__(method, "HybridDiscoverySystem v50_2 (tools)", False)
    failed = method._unavailable(
        "subprocess exit 1: Julia worker failed",
        metadata={
            "failure_stage": "pysr_subprocess_exit",
            "subprocess_returncode": 1,
            "subprocess_stderr_tail": "Julia worker failed",
        },
    )
    method._run_unguarded = lambda *args, **kwargs: failed

    result = method.run("test equation", np.array([[1.0]]), np.array([1.0]), ["x"], {})
    report = result.metadata["discovery_report"]
    assert report["status"] == "execution_failed"
    assert report["provenance"]["search_execution"] == "failed"
    assert report["provenance"]["failure_stage"] == "pysr_subprocess_exit"
    assert result.metadata["subprocess_returncode"] == 1


def test_safe_formula_function_parser_accepts_bare_asin():
    formula = parse_formula("def formula(x):\n    return asin(x)")
    values = np.array([0.2, -0.4], dtype=float)
    np.testing.assert_allclose(formula(values), np.arcsin(values))
