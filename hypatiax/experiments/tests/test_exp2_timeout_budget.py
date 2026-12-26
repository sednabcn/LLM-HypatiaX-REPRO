"""Regression tests for the Exp2 HybridDiscovery wall-clock budget."""
import pytest

from hypatiax.experiments.benchmarks.exp2_timeout_budget import (
    resolve_exp2_hybrid_timeout_budget,
)


def test_180_second_method_deadline_explains_observed_80_second_subprocess_cap():
    budget = resolve_exp2_hybrid_timeout_budget(
        method_timeout_seconds=180,
        pysr_timeout_seconds=180,
    )
    assert budget["per_attempt_budget_seconds"] == 60
    assert budget["per_attempt_timeout_seconds"] == 60
    assert budget["subprocess_timeout_seconds"] == 80


def test_pilot_deadline_grants_full_180_second_pysr_attempt_budget():
    budget = resolve_exp2_hybrid_timeout_budget(
        method_timeout_seconds=1020,
        pysr_timeout_seconds=180,
    )
    assert budget["available_after_overhead_seconds"] == 720
    assert budget["per_attempt_budget_seconds"] == 180
    assert budget["per_attempt_timeout_seconds"] == 180
    assert budget["subprocess_timeout_seconds"] == 920
    assert budget["subprocess_timeout_seconds"] < budget["method_timeout_seconds"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"method_timeout_seconds": 0, "pysr_timeout_seconds": 180},
        {"method_timeout_seconds": 180, "pysr_timeout_seconds": -1},
        {"method_timeout_seconds": True, "pysr_timeout_seconds": 180},
        {"method_timeout_seconds": 1020, "pysr_timeout_seconds": 180, "max_retries": 0},
    ],
)
def test_timeout_budget_rejects_invalid_inputs(kwargs):
    with pytest.raises(ValueError, match="positive integers"):
        resolve_exp2_hybrid_timeout_budget(**kwargs)
