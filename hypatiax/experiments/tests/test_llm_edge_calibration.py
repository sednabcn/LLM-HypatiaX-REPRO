import numpy as np
import pytest

from scripts import calibrate_llm_edge_degradation as calibration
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


def test_case_nn_seed_is_deterministic():
    assert calibration._case_nn_seed("Loan-to-Value") == calibration._case_nn_seed("Loan-to-Value")
    assert calibration._case_nn_seed("Loan-to-Value") != calibration._case_nn_seed("Health factor")


def test_matched_nn_probe_restores_global_rng_states(monkeypatch):
    torch = calibration.benchmark.torch
    np.random.seed(1234)
    torch.manual_seed(5678)
    numpy_before = np.random.get_state()
    torch_before = torch.random.get_rng_state().clone()

    def fake_probe(X_core, y_core, X_edge, y_edge, seed):
        np.random.seed(seed)
        torch.manual_seed(seed)
        return {
            "train_r2": 0.99, "test_r2": 0.95,
            "selected_model": "nn", "abstained": False,
            "failure_reason": None,
        }

    monkeypatch.setattr(calibration.benchmark, "_train_and_eval_nn", fake_probe)
    result = calibration._run_matched_nn_edge_probe(
        np.ones((12, 2)), np.ones(12),
        np.ones((4, 2)), np.ones(4),
        "Loan-to-Value",
    )

    numpy_after = np.random.get_state()
    assert numpy_before[0] == numpy_after[0]
    assert np.array_equal(numpy_before[1], numpy_after[1])
    assert numpy_before[2:] == numpy_after[2:]
    assert torch.equal(torch_before, torch.random.get_rng_state())
    assert result["status"] == "scored"
    assert result["r2_core"] == pytest.approx(0.99)
    assert result["r2_edge"] == pytest.approx(0.95)


def test_family_manifest_requires_explicit_evidence_for_every_case():
    cases = [
        {"name": "A", "difficulty": "easy"},
        {"name": "B", "difficulty": "easy"},
    ]
    pending = {
        "schema_version": 1,
        "cases": [
            {"equation_id": "A", "family_id": None,
             "adjudication_status": "pending", "evidence": ""},
            {"equation_id": "B", "family_id": "family-b",
             "adjudication_status": "adjudicated", "evidence": "Distinct derivation and generator."},
        ],
    }
    with pytest.raises(RuntimeError, match="Family adjudication incomplete"):
        calibration._validate_family_manifest(cases, pending)


def test_family_cohort_assignment_keeps_related_equations_together():
    cases = [
        {"name": "A1", "difficulty": "easy"},
        {"name": "A2", "difficulty": "medium"},
        {"name": "B1", "difficulty": "easy"},
        {"name": "C1", "difficulty": "hard"},
    ]
    entries = {
        "A1": {"family_id": "family-a"},
        "A2": {"family_id": "family-a"},
        "B1": {"family_id": "family-b"},
        "C1": {"family_id": "family-c"},
    }
    assigned = calibration._cohort_assignment(cases, entries)
    assert assigned["A1"] == assigned["A2"]
    assert set(assigned.values()) == {"calibration", "evaluation"}


def test_formula_pair_rejects_any_repaired_nonfinite_predictions(monkeypatch):
    def fake_execute(formula, X, constants=None):
        return {
            "ok": True,
            "predictions": np.asarray(X[:, 0], dtype=float),
            "execution_mode": "vectorized",
            "nonfinite_fraction": 0.01,
        }

    monkeypatch.setattr(calibration.benchmark, "_execute_formula_diagnostic", fake_execute)
    X = np.arange(10, dtype=float).reshape(-1, 1) + 1
    y = np.arange(10, dtype=float) + 1
    result = calibration._evaluate_formula_pair(
        "def formula(x): return x", X[:6], y[:6], X[6:], y[6:]
    )
    assert result["ok"] is False
    assert result["core"]["failure_reason"] == "nonfinite_predictions_repaired"
    assert result["edge"]["failure_reason"] == "nonfinite_predictions_repaired"


def test_family_integrity_rejects_cross_cohort_family():
    records = [
        {"equation_id": "A1", "family_id": "same-family", "cohort": "calibration"},
        {"equation_id": "A2", "family_id": "same-family", "cohort": "evaluation"},
    ]
    with pytest.raises(RuntimeError, match="cross calibration/evaluation"):
        calibration._assert_family_cohort_integrity(records)


def test_family_integrity_accepts_complete_family_in_one_cohort():
    records = [
        {"equation_id": "A1", "family_id": "same-family", "cohort": "evaluation"},
        {"equation_id": "A2", "family_id": "same-family", "cohort": "evaluation"},
        {"equation_id": "B1", "family_id": "other-family", "cohort": "calibration"},
    ]
    calibration._assert_family_cohort_integrity(records)
