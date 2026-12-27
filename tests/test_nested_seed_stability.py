import numpy as np
import pytest

from hypatiax.tools.symbolic import nested_seed_stability as stability


class FakeConfig:
    pass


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
                        "recurrence_fraction": 2 / 3,
                        "mean_normalized_rmse": 0.1,
                        "worst_normalized_rmse": 0.2,
                        "folds": [{"fold": 1}, {"fold": 2}],
                    },
                    {
                        "structure_id": f"B{seed}",
                        "canonical_structure": f"STRUCTURE_B{seed}",
                        "eligible": True,
                        "recurrence_count": 2,
                        "recurrence_fraction": 2 / 3,
                        "mean_normalized_rmse": 0.2,
                        "worst_normalized_rmse": 0.3,
                        "folds": [{"fold": 1}, {"fold": 2}],
                    },
                ],
            },
            "fold_searches": [{}, {}, {}],
            "validation": {"valid_fold_count": 3},
            "far_test_data_used": False,
            "llm_enabled_in_fold_search": False,
        }

    monkeypatch.setattr(
        stability,
        "evaluate_nested_hybrid_structure_search_on_training_folds",
        fake_nested,
    )
    report = stability.evaluate_nested_structure_seed_stability(
        np.zeros((8, 1)),
        np.zeros(8),
        ("fold-1", "fold-2", "fold-3"),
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
