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
