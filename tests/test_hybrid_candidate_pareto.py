"""Regression coverage for fold-local candidate evaluation before Pareto selection."""
import numpy as np
import pytest

from hypatiax.tools.symbolic.hybrid_fold_search import (
    evaluate_hybrid_candidate_on_training_folds,
)
from hypatiax.tools.symbolic.training_validation import make_training_folds


def test_candidate_coefficients_are_refit_with_training_fold_transforms():
    X = np.linspace(0.5, 8.0, 40).reshape(-1, 1)
    y = 3.25 * X[:, 0] - 0.75
    folds = make_training_folds(
        len(y), n_splits=3, n_repeats=1,
        validation_fraction=0.2, seed=19,
    )

    summary = evaluate_hybrid_candidate_on_training_folds(
        "1.0*x - 0.5",
        ["x"],
        ["x"],
        X,
        y,
        folds,
        minimum_valid_folds=3,
    )

    assert summary.valid_fold_count == 3
    assert summary.failed_fold_count == 0
    assert summary.mean_normalized_rmse is not None
    assert summary.mean_normalized_rmse < 1e-5
    assert all(item.fitted_expression for item in summary.fold_metrics)


def test_candidate_fold_preprocessing_learns_extreme_scale_log_from_fit_rows():
    X = np.geomspace(1e6, 1e10, 40).reshape(-1, 1)
    y = 2.0 * np.log10(X[:, 0] + 1.0)
    folds = make_training_folds(
        len(y), n_splits=2, n_repeats=1,
        validation_fraction=0.2, seed=23,
    )

    summary = evaluate_hybrid_candidate_on_training_folds(
        "1.0*x",
        ["x"],
        ["x"],
        X,
        y,
        folds,
        minimum_valid_folds=2,
    )

    assert summary.valid_fold_count == 2
    assert summary.failed_fold_count == 0
    assert summary.mean_normalized_rmse is not None
    assert summary.mean_normalized_rmse < 1e-5


def test_candidate_with_unrecognized_engineered_symbol_fails_closed():
    X = np.column_stack((np.linspace(1, 4, 20), np.linspace(2, 8, 20)))
    y = X[:, 0] + X[:, 1]
    folds = make_training_folds(
        len(y), n_splits=2, n_repeats=1,
        validation_fraction=0.2, seed=29,
    )

    with pytest.raises((ValueError, TypeError)):
        evaluate_hybrid_candidate_on_training_folds(
            "1.0*gm_x_z",
            ["x", "y", "gm_x_z"],
            ["x", "y"],
            X,
            y,
            folds,
            minimum_valid_folds=2,
        )



def test_candidate_with_geometric_mean_feature_is_refit_inside_each_fold():
    a = np.linspace(1.0, 5.0, 40)
    b = np.linspace(2.0, 8.0, 40)
    X = np.column_stack((a, b))
    y = 2.5 * np.sqrt(a * b)
    folds = make_training_folds(
        len(y), n_splits=3, n_repeats=1,
        validation_fraction=0.2, seed=31,
    )

    summary = evaluate_hybrid_candidate_on_training_folds(
        "1.0*gm_a_b",
        ["a", "b", "gm_a_b"],
        ["a", "b"],
        X,
        y,
        folds,
        minimum_valid_folds=3,
    )

    assert summary.valid_fold_count == 3
    assert summary.failed_fold_count == 0
    assert summary.mean_rmse < 1e-7


def test_candidate_with_directed_ratio_feature_is_refit_inside_each_fold():
    a = np.linspace(2.0, 9.0, 40)
    b = np.linspace(1.0, 3.0, 40)
    X = np.column_stack((a, b))
    y = 1.75 * (a / b)
    folds = make_training_folds(
        len(y), n_splits=3, n_repeats=1,
        validation_fraction=0.2, seed=37,
    )

    summary = evaluate_hybrid_candidate_on_training_folds(
        "1.0*ratio_a_b",
        ["a", "b", "ratio_a_b"],
        ["a", "b"],
        X,
        y,
        folds,
        minimum_valid_folds=3,
    )

    assert summary.valid_fold_count == 3
    assert summary.failed_fold_count == 0
    assert summary.mean_rmse < 1e-7


def test_candidate_target_signed_log_is_learned_and_inverted_per_fold():
    x = np.linspace(0.0, 20.0, 40)
    X = x.reshape(-1, 1)
    y = np.power(10.0, 0.2 * x) - 1.0
    folds = make_training_folds(
        len(y), n_splits=3, n_repeats=1,
        validation_fraction=0.2, seed=41,
    )

    summary = evaluate_hybrid_candidate_on_training_folds(
        "0.2*x",
        ["x"],
        ["x"],
        X,
        y,
        folds,
        minimum_valid_folds=3,
    )

    assert summary.valid_fold_count == 3
    assert summary.failed_fold_count == 0
    assert summary.mean_normalized_rmse < 1e-5


def test_candidate_inner_target_std_scaling_is_refit_and_inverted_per_fold():
    x = np.linspace(1.0, 10.0, 36)
    X = x.reshape(-1, 1)
    y = 3e-8 * x
    folds = make_training_folds(
        len(y), n_splits=3, n_repeats=1,
        validation_fraction=0.2, seed=47,
    )

    summary = evaluate_hybrid_candidate_on_training_folds(
        "1.0*x",
        ["x"],
        ["x"],
        X,
        y,
        folds,
        minimum_valid_folds=3,
    )

    assert summary.valid_fold_count == 3
    assert summary.failed_fold_count == 0
    assert summary.mean_rmse < 1e-12


def _pareto_candidate(nested_evidence=None):
    from hypatiax.tools.symbolic.discovery_contracts import CandidateRecord

    metrics = {
        "training_validation": {
            "fold_metrics": [
                {"normalized_rmse": 0.1},
                {"normalized_rmse": 0.12},
            ],
            "expression_stability": {"status": "measured", "expression_count": 2, "dominant_fraction": 1.0},
        }
    }
    if nested_evidence is not None:
        metrics["nested_structure_evidence"] = nested_evidence
    return CandidateRecord(
        expression="x + 1.0",
        source="pysr_search",
        search_strategy="test",
        seed=7,
        metrics=metrics,
        eligible=True,
    )


def test_pareto_can_require_candidate_specific_nested_structure_evidence():
    from hypatiax.tools.symbolic.pareto_discovery import select_pareto_discovery_report

    report = select_pareto_discovery_report(
        [_pareto_candidate()],
        variable_names=["x"],
        minimum_valid_folds=2,
        require_nested_structure_evidence=True,
    )

    assert report.selected_candidate_id is None
    assert report.status == "insufficient_validation_evidence"
    audit = report.candidates[0].metrics["pareto_selection"]
    assert audit["nested_structure_evidence_required"] is True
    assert audit["nested_structure_evidence_passed"] is False


def test_pareto_accepts_unique_recurrent_nested_structure_crosswalk():
    from hypatiax.tools.symbolic.pareto_discovery import select_pareto_discovery_report

    nested = {
        "status": "matched_candidate_structure",
        "candidate_specific_nested_evidence": True,
        "far_test_data_used": False,
        "structure_id": "abc123",
        "recurrence_count": 2,
        "recurrence_fraction": 1.0,
    }
    report = select_pareto_discovery_report(
        [_pareto_candidate(nested)],
        variable_names=["x"],
        minimum_valid_folds=2,
        require_nested_structure_evidence=True,
    )

    assert report.selected_candidate_id == report.candidates[0].candidate_id
    audit = report.candidates[0].metrics["pareto_selection"]
    assert audit["nested_structure_evidence_passed"] is True
    assert report.provenance["nested_structure_evidence_required"] is True



class _FakeDiscoveryDeadline:
    def __init__(self, expired=False):
        self.is_expired = expired

    def expired(self):
        return self.is_expired


def test_fixed_candidate_fold_validation_does_not_start_after_deadline():
    from hypatiax.tools.symbolic.training_validation import (
        evaluate_candidate_on_training_folds,
    )

    X = np.arange(40, dtype=float).reshape(20, 2)
    y = X[:, 0]
    folds = make_training_folds(
        len(y), n_splits=2, n_repeats=1, validation_fraction=0.2, seed=53
    )
    deadline = _FakeDiscoveryDeadline(expired=True)
    calls = []

    with pytest.raises(TimeoutError, match="expired before fixed-candidate"):
        evaluate_candidate_on_training_folds(
            "x", lambda X_fit, y_fit, X_valid: calls.append(True),
            X, y, folds, minimum_valid_folds=2, budget_runtime=deadline,
        )
    assert calls == []


def test_fixed_candidate_fold_result_returned_after_deadline_is_rejected():
    from hypatiax.tools.symbolic.training_validation import (
        evaluate_candidate_on_training_folds,
    )

    X = np.arange(40, dtype=float).reshape(20, 2)
    y = X[:, 0]
    folds = make_training_folds(
        len(y), n_splits=2, n_repeats=1, validation_fraction=0.2, seed=59
    )
    deadline = _FakeDiscoveryDeadline()
    calls = []

    def late_predictor(X_fit, y_fit, X_valid):
        calls.append("predict")
        deadline.is_expired = True
        return np.zeros(len(X_valid), dtype=float)

    with pytest.raises(TimeoutError, match="returned after discovery"):
        evaluate_candidate_on_training_folds(
            "x", late_predictor, X, y, folds,
            minimum_valid_folds=2, budget_runtime=deadline,
        )
    assert calls == ["predict"]


def test_duplicate_candidate_attempts_coalesce_and_preserve_producer_lineage():
    from hypatiax.tools.symbolic.discovery_contracts import CandidateRecord
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _deduplicate_candidate_attempts,
    )

    first = CandidateRecord(
        expression="2*x",
        normalized_expression="2*x",
        source="pysr_search",
        search_strategy="adaptive",
        seed=42,
        eligible=True,
    )
    duplicate = CandidateRecord(
        expression="2*x",
        normalized_expression="2*x",
        source="pysr_search",
        search_strategy="adaptive",
        seed=42,
        eligible=True,
    )
    first_result = {
        "expression": "2*x",
        "fit_expression": "2*x",
        "inner_candidate_id": "native-a",
        "source_provenance": [{"source": "pysr_search", "search_strategy": "adaptive"}],
    }
    duplicate_result = {
        "expression": "2*x",
        "fit_expression": "2*x",
        "inner_candidate_id": "native-b",
        "source_provenance": [{"source": "llm_proposal", "search_strategy": "adaptive"}],
    }

    unique, duplicate_count = _deduplicate_candidate_attempts([
        (first, first_result),
        (duplicate, duplicate_result),
    ])

    assert duplicate_count == 1
    assert len(unique) == 1
    record, representative = unique[0]
    assert record.candidate_id == first.candidate_id
    assert record.eligible is True
    assert record.metrics["duplicate_proposal_count"] == 2
    assert [item["inner_candidate_id"] for item in record.metrics["proposal_lineage"]] == [
        "native-a", "native-b",
    ]
    assert {item["source"] for item in record.metrics["source_provenance"]} == {
        "pysr_search", "llm_proposal",
    }
    assert all(
        item["strategy"] == "adaptive"
        for item in record.metrics["source_provenance"]
    )
    assert representative is first_result


def test_duplicate_candidate_attempts_fail_closed_on_conflicting_gate_evidence():
    from hypatiax.tools.symbolic.discovery_contracts import (
        CandidateRecord,
        ConstraintOutcome,
    )
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _deduplicate_candidate_attempts,
    )

    passed = CandidateRecord(
        expression="2*x",
        normalized_expression="2*x",
        source="pysr_search",
        search_strategy="adaptive",
        seed=42,
        eligible=True,
    )
    rejected = CandidateRecord(
        expression="2*x",
        normalized_expression="2*x",
        source="pysr_search",
        search_strategy="adaptive",
        seed=42,
        eligible=False,
        rejection_reasons=("conflicting_domain_gate",),
        constraint_outcomes=(
            ConstraintOutcome("declared_domain", "fail", "hard", "conflicting evidence"),
        ),
    )

    unique, duplicate_count = _deduplicate_candidate_attempts([
        (passed, {"expression": "2*x"}),
        (rejected, {"expression": "2*x"}),
    ])

    assert duplicate_count == 1
    assert len(unique) == 1
    record, _ = unique[0]
    assert record.eligible is False
    assert "duplicate_candidate_identity_conflicting_gate_evidence" in record.rejection_reasons


class _SelectedCandidateEquationEvaluator:
    @staticmethod
    def _predict_from_equation(expression, X, variable_names):
        namespace = {name: X[:, index] for index, name in enumerate(variable_names)}
        namespace.update({"sqrt": np.sqrt, "abs": np.abs, "sign": np.sign})
        return eval(expression, {"__builtins__": {}}, namespace)


def test_selected_candidate_replays_frozen_scales_and_engineered_features():
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _predict_selected_fit_space_candidate,
    )

    X = np.column_stack((np.linspace(2.0, 5.0, 12), np.linspace(4.0, 8.0, 12)))
    scales = np.array([2.0, 4.0])
    a, b = X[:, 0] / scales[0], X[:, 1] / scales[1]
    expected = 3.0 * (
        a + b + 1.0 / a + np.sqrt(a * b) + a / (b + 1e-300)
    )
    candidate = {
        "fit_expression": "a + b + inv_a + gm_a_b + ratio_a_b",
        "fit_variable_names": ["a", "b", "inv_a", "gm_a_b", "ratio_a_b"],
        "fit_transform_state": {
            "input_feature_count": 2,
            "x_scales": scales.tolist(),
            "reciprocal_indices": [0],
            "gm_pairs": [[0, 1]],
            "ratio_pairs": [[0, 1]],
            "y_std": 3.0,
            "feature_names": ["a", "b", "inv_a", "gm_a_b", "ratio_a_b"],
        },
    }

    prediction, audit = _predict_selected_fit_space_candidate(
        _SelectedCandidateEquationEvaluator(), candidate, X, ["a", "b"]
    )

    np.testing.assert_allclose(prediction, expected, rtol=1e-12, atol=1e-12)
    assert audit["status"] == "frozen_fit_transform_replay"
    assert audit["transformed_feature_count"] == 5
    assert audit["y_std"] == 3.0


def test_selected_candidate_replays_outer_signed_log_target_once():
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _predict_selected_fit_space_candidate,
    )

    X = np.linspace(0.0, 2.0, 9).reshape(-1, 1)
    candidate = {
        "fit_expression": "0.2*x",
        "fit_variable_names": ["x"],
        "fit_transform_state": {
            "input_feature_count": 1,
            "x_scales": [1.0],
            "reciprocal_indices": [],
            "gm_pairs": [],
            "ratio_pairs": [],
            "y_std": 1.0,
            "feature_names": ["x"],
        },
    }

    prediction, audit = _predict_selected_fit_space_candidate(
        _SelectedCandidateEquationEvaluator(), candidate, X, ["x"], y_log=True
    )

    expected = np.power(10.0, 0.2 * X[:, 0]) - 1.0
    np.testing.assert_allclose(prediction, expected, rtol=1e-12, atol=1e-12)
    assert audit["outer_y_signed_log"] is True


def test_unexpected_discover_exception_builds_typed_failure_report_without_candidate():
    from hypatiax.tools.symbolic.discovery_contracts import DiscoveryProblem
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _build_unexpected_discovery_failure_report,
    )

    problem = DiscoveryProblem(
        target_name="epsilon_r",
        variable_names=("N", "alpha"),
        domain="electromagnetism",
        metadata={"case": "clausius_mossotti"},
    )
    report = _build_unexpected_discovery_failure_report(
        ValueError("predictor handoff failed"),
        discovery_problem=problem,
        training_search_selection={"status": "selected", "far_test_data_used": False},
        candidate_selection_telemetry={"stage": "predictor_handoff"},
        llm_attempt_info=[{"llm_attempted": True, "llm_called": False}],
    )

    assert report["schema_version"] == "1.0"
    assert report["status"] == "no_credible_candidate"
    assert report["selected_candidate_id"] is None
    assert report["candidates"] == []
    assert report["failure_reasons"] == [
        "ValueError: predictor handoff failed"
    ]
    provenance = report["provenance"]
    assert provenance["failure_stage"] == "top_level_discover_exception"
    assert provenance["exception_type"] == "ValueError"
    assert provenance["exception_message"] == "predictor handoff failed"
    assert provenance["search_execution"] == "interrupted_or_unknown"
    assert provenance["far_test_data_used"] is False
    assert provenance["discovery_problem"]["metadata"]["case"] == "clausius_mossotti"
    assert provenance["training_only_search_selection"]["status"] == "selected"
    assert provenance["candidate_selection_telemetry"]["stage"] == "predictor_handoff"
    assert provenance["llm_attempt_info"][0]["llm_attempted"] is True


def test_unexpected_discover_exception_report_supports_missing_problem_snapshot():
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _build_unexpected_discovery_failure_report,
    )

    report = _build_unexpected_discovery_failure_report(RuntimeError("handoff interrupted"))

    assert report["status"] == "no_credible_candidate"
    assert report["candidates"] == []
    assert report["selected_candidate_id"] is None
    assert report["provenance"]["discovery_problem"] is None
    assert report["provenance"]["exception_type"] == "RuntimeError"




def test_fit_space_replay_uses_safe_fallback_without_engine_predict_method():
    from types import SimpleNamespace
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _predict_selected_fit_space_candidate,
    )

    X = np.column_stack((np.linspace(1.0, 4.0, 8), np.linspace(2.0, 5.0, 8)))
    candidate = {
        "fit_expression": "a**2 + 2*b - 3",
        "fit_variable_names": ["a", "b"],
        "fit_transform_state": {
            "input_feature_count": 2,
            "feature_names": ["a", "b"],
            "x_scales": [1.0, 1.0],
            "reciprocal_indices": [],
            "gm_pairs": [],
            "ratio_pairs": [],
            "y_std": 1.0,
        },
    }

    # This mirrors worker environments where the imported engine object does
    # not expose the convenience replay method. The restricted AST fallback
    # must still evaluate ordinary arithmetic deterministically.
    prediction, audit = _predict_selected_fit_space_candidate(
        SimpleNamespace(), candidate, X, ["a", "b"]
    )
    np.testing.assert_allclose(prediction, X[:, 0] ** 2 + 2 * X[:, 1] - 3)
    assert audit["status"] == "frozen_fit_transform_replay"


def test_fit_space_replay_rejects_nonfinite_candidate_predictions():
    from types import SimpleNamespace
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _predict_selected_fit_space_candidate,
    )

    X = np.array([[1.0], [2.0], [3.0]])
    candidate = {
        "fit_expression": "1 / (a - 2)",
        "fit_variable_names": ["a"],
        "fit_transform_state": {
            "input_feature_count": 1,
            "feature_names": ["a"],
            "x_scales": [1.0],
            "reciprocal_indices": [],
            "gm_pairs": [],
            "ratio_pairs": [],
            "y_std": 1.0,
        },
    }

    with pytest.raises(FloatingPointError, match="predictions are invalid"):
        _predict_selected_fit_space_candidate(
            SimpleNamespace(), candidate, X, ["a"]
        )


def test_fit_space_replay_preserves_frozen_scaling_and_engineered_features():
    from types import SimpleNamespace
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _predict_selected_fit_space_candidate,
    )

    X = np.array([[4.0, 8.0], [8.0, 16.0], [12.0, 24.0]])
    scaled_a = X[:, 0] / 2.0
    scaled_b = X[:, 1] / 4.0
    gm = np.sqrt(scaled_a * scaled_b)
    ratio = scaled_a / (scaled_b + 1e-300)
    expected = 2.5 * (scaled_a + scaled_b + gm + ratio)
    candidate = {
        "fit_expression": "a + b + gm_a_b + ratio_a_b",
        "fit_variable_names": ["a", "b", "gm_a_b", "ratio_a_b"],
        "fit_transform_state": {
            "input_feature_count": 2,
            "feature_names": ["a", "b", "gm_a_b", "ratio_a_b"],
            "x_scales": [2.0, 4.0],
            "reciprocal_indices": [],
            "gm_pairs": [[0, 1]],
            "ratio_pairs": [[0, 1]],
            "y_std": 2.5,
        },
    }

    prediction, _ = _predict_selected_fit_space_candidate(
        SimpleNamespace(), candidate, X, ["a", "b"]
    )
    np.testing.assert_allclose(prediction, expected)
