"""Explicit wall-clock budget calculation for Exp2 HybridDiscovery runs."""
from __future__ import annotations


def resolve_exp2_hybrid_timeout_budget(
    *,
    method_timeout_seconds: int,
    pysr_timeout_seconds: int,
    reserved_overhead_seconds: int = 300,
    fold_validation_reserve_seconds: int = 360,
    max_retries: int = 2,
) -> dict[str, int]:
    """Return the same bounded v50.2 search budget, with its constraints visible.

    The 60-second minimum is retained for compatibility with existing runs.
    Callers can inspect the returned per-attempt value rather than assuming the
    requested PySR ceiling is the amount actually granted.
    """
    values = {
        "method_timeout_seconds": method_timeout_seconds,
        "pysr_timeout_seconds": pysr_timeout_seconds,
        "reserved_overhead_seconds": reserved_overhead_seconds,
        "fold_validation_reserve_seconds": fold_validation_reserve_seconds,
        "max_retries": max_retries,
    }
    if any(isinstance(value, bool) or not isinstance(value, int) or value <= 0 for value in values.values()):
        raise ValueError("timeout budgets and retry count must be positive integers")

    available = max(120, method_timeout_seconds - reserved_overhead_seconds)
    per_attempt_budget = max(
        60,
        (available - fold_validation_reserve_seconds) // max_retries,
    )
    per_attempt_timeout = min(per_attempt_budget, pysr_timeout_seconds)
    subprocess_timeout = min(
        max(60, method_timeout_seconds - 100),
        (max_retries * per_attempt_timeout) + 280 + fold_validation_reserve_seconds,
    )
    return {
        **values,
        "available_after_overhead_seconds": available,
        "per_attempt_budget_seconds": per_attempt_budget,
        "per_attempt_timeout_seconds": per_attempt_timeout,
        "subprocess_timeout_seconds": subprocess_timeout,
    }
