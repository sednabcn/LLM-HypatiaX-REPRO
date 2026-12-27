import numpy as np
import pytest

from hypatiax.tools.symbolic import nested_seed_stability as stability
from hypatiax.tools.symbolic.training_validation import TrainingFold


class FakeConfig:
    pass


def _folds():
    return (
        TrainingFold(0, 0, (0, 1), (2, 3), strategy="expanding_window"),
        TrainingFold(0, 1, (0, 1, 2, 3), (4, 5), strategy="expanding_window"),
    )


def test_cross_seed_report_counts_only_within_seed_eligible_structures(monkeypatch):
    calls = []

    def fake_nested(X, y, folds, **kwargs):
        seed = kwargs["seed"]
        calls.append(seed)
        return {
            "structure_matching": {
                "status": "matched_structures",
                "unmatched_folds": [],
                "structures": [
                    {
                        "structure_id": "A",
                        "canonical_structure": "STRUCTURE_A",
                        "eligible": seed in {7, 19},
                        "recurrence_count": 2,
                        "recurrence_fraction": 1.0,
                        "mean_normalized_rmse": 0.1,
                        "worst_normalized_rmse": 0.2,
                        "folds": [{"fold": 0}, {"fold": 1}],
                    },
                    {
                        "structure_id": f"B{seed}",
                        "canonical_structure": f"STRUCTURE_B{seed}",
                        "eligible": True,
                        "recurrence_count": 2,
                        "recurrence_fraction": 1.0,
                        "mean_normalized_rmse": 0.2,
                        "worst_normalized_rmse": 0.3,
                        "folds": [{"fold": 0}, {"fold": 1}],
                    },
                ],
            },
            "fold_searches": [],
            "validation": {"valid_fold_count": 2},
            "far_test_data_used": False,
            "llm_enabled_in_fold_search": False,
        }

    monkeypatch.setattr(
        stability,
        "evaluate_nested_hybrid_structure_search_on_training_folds",
        fake_nested,
    )
    report = stability.evaluate_nested_structure_seed_stability(
        np.zeros((6, 1)),
        np.zeros(6),
        _folds(),
        seeds=(7, 13, 19),
        variable_names=["f"],
        equation_name="I.34.27",
        domain="feynman_quantum",
        base_config=FakeConfig(),
        minimum_structure_recurrence=2,
        minimum_structure_recurrence_fraction=0.5,
    )

    assert calls == [7, 13, 19]
    assert report["status"] == "stable_structure_observed"
    stable = next(
        item for item in report["cross_seed_structures"]
        if item["canonical_structure"] == "STRUCTURE_A"
    )
    assert stable["seed_recurrence_count"] == 2
    assert stable["seed_recurrence_fraction"] == pytest.approx(2 / 3)
    assert stable["stable_across_seeds"] is True
    assert report["cross_seed_evidence_changes_selection"] is False
    assert report["candidate_promotion_performed"] is False
    assert report["far_test_data_used"] is False
    assert report["llm_provider_called"] is False


def test_fold_diagnostics_join_ranges_transforms_expression_and_validation(monkeypatch):
    def fake_nested(X, y, folds, **kwargs):
        return {
            "structure_matching": {"status": "NO_RECURRENT_CANDIDATE", "structures": []},
            "fold_searches": [
                {
                    "repeat": 0, "fold": 0, "seed": 11,
                    "expression": "sin(f) + 2*f",
                    "variable_names": ["f"],
                    "outer_x_log_flags": [False], "outer_y_log": False,
                    "fit_transform_state": {"x_scales": [1.0], "y_std": 1.0},
                },
                {
                    "repeat": 0, "fold": 1, "seed": 12,
                    "expression": "f**2",
                    "variable_names": ["f"],
                    "outer_x_log_flags": [True], "outer_y_log": False,
                    "fit_transform_state": {"x_scales": [1.0], "y_std": 1.0},
                },
            ],
            "validation": {
                "valid_fold_count": 2,
                "fold_metrics": [
                    {"repeat": 0, "fold": 0, "rmse": 0.2, "normalized_rmse": 0.1, "validation_size": 2},
                    {"repeat": 0, "fold": 1, "rmse": 0.8, "normalized_rmse": 0.4, "validation_size": 2},
                ],
            },
            "far_test_data_used": False,
            "llm_enabled_in_fold_search": False,
        }

    monkeypatch.setattr(
        stability,
        "evaluate_nested_hybrid_structure_search_on_training_folds",
        fake_nested,
    )
    X = np.arange(6, dtype=float).reshape(-1, 1)
    y = np.asarray([0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
    report = stability.evaluate_nested_structure_seed_stability(
        X, y, _folds(), seeds=(11, 12),
        variable_names=["f"], equation_name="I.34.27",
        domain="feynman_quantum", base_config=FakeConfig(),
    )

    rows = report["seed_runs"][0]["fold_diagnostics"]
    assert len(rows) == 2
    assert rows[0]["fit_feature_ranges"]["minimum"] == [0.0]
    assert rows[0]["fit_feature_ranges"]["maximum"] == [1.0]
    assert rows[0]["validation_feature_ranges"]["minimum"] == [2.0]
    assert rows[0]["validation_feature_ranges"]["maximum"] == [3.0]
    assert rows[0]["normalized_rmse"] == pytest.approx(0.1)
    assert rows[0]["expression_complexity"]["sympy_operation_count"] == 3
    assert rows[0]["expression_complexity"]["operator_node_counts"] == {
        "Add": 1, "Mul": 1, "sin": 1,
    }
    assert rows[1]["normalized_rmse"] == pytest.approx(0.4)
    assert rows[1]["outer_x_log_flags"] == [True]
    assert rows[0]["diagnostic_scope"] == "internal_training_region_only"


@pytest.mark.parametrize("seeds, message", [
    ((42,), "at least two distinct seeds"),
    ((42, 42), "seeds must be unique"),
])
def test_seed_stability_rejects_invalid_seed_sets(monkeypatch, seeds, message):
    def unexpected_call(*args, **kwargs):
        raise AssertionError("nested PySR search must not start for invalid seeds")

    monkeypatch.setattr(
        stability,
        "evaluate_nested_hybrid_structure_search_on_training_folds",
        unexpected_call,
    )
    with pytest.raises(ValueError, match=message):
        stability.evaluate_nested_structure_seed_stability(
            np.zeros((8, 1)),
            np.zeros(8),
            (),
            seeds=seeds,
            variable_names=["f"],
            equation_name="invalid seeds",
            domain="general",
            base_config=FakeConfig(),
        )
