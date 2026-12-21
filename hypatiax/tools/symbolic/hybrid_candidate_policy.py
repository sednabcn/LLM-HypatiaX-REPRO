"""Small, deterministic policy helpers for hybrid candidate routing."""

import math
from typing import Any


def llm_only_short_circuit_allowed(
    configured_mode: str, score: Any, threshold: float, structural_guard: bool
) -> bool:
    """Only non-hybrid modes may short-circuit before outer candidate validation.

    HybridDiscovery must compare LLM and PySR candidates on the same
    training-only folds. An in-sample LLM score is not that validation.
    """
    if str(configured_mode).strip().lower() == "hybrid" or structural_guard:
        return False
    try:
        value = float(score)
        limit = float(threshold)
    except (TypeError, ValueError):
        return False
    return math.isfinite(value) and value > limit
