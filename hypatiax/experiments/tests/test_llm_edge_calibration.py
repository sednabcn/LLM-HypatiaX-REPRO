import pytest

from scripts.calibrate_llm_edge_degradation import _compare_llm_to_nn_edge


def test_llm_edge_noninferiority_passes_when_core_fit_and_edge_score_match_baseline():
    result = _compare_llm_to_nn_edge(
        llm_core_r2=0.99, llm_edge_r2=0.92,
        nn_core_r2=0.98, nn_edge_r2=0.90,
    )
    assert result["relative_noninferiority_pass"] is True
    assert result["edge_r2_llm_minus_nn"] == pytest.approx(0.02)
    assert result["delta_llm_minus_nn"] == pytest.approx(-0.01)


def test_llm_edge_noninferiority_fails_when_edge_score_is_worse_than_baseline():
    result = _compare_llm_to_nn_edge(
        llm_core_r2=0.99, llm_edge_r2=0.88,
        nn_core_r2=0.98, nn_edge_r2=0.90,
    )
    assert result["relative_noninferiority_pass"] is False
    assert result["edge_r2_llm_minus_nn"] == pytest.approx(-0.02)


def test_llm_edge_noninferiority_requires_existing_core_trust_threshold():
    result = _compare_llm_to_nn_edge(
        llm_core_r2=0.94, llm_edge_r2=0.92,
        nn_core_r2=0.98, nn_edge_r2=0.90,
    )
    assert result["relative_noninferiority_pass"] is False


def test_llm_edge_noninferiority_fails_closed_on_undefined_nn_edge_metric():
    result = _compare_llm_to_nn_edge(
        llm_core_r2=0.99, llm_edge_r2=0.92,
        nn_core_r2=0.98, nn_edge_r2=None,
    )
    assert result["relative_noninferiority_pass"] is None
    assert result["relative_comparison_status"] == "nn_or_llm_edge_metric_undefined"
