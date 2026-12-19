"""Training-only selector over per-method predictors (task 7).

For each equation, choose ONE method's predictor using only quantities computed
on the training data: the method's training R2 (row field ``r2``) and success
flag. Far-region metrics (``extrap_*_far``) are never read by ``select``; they
are used only by ``evaluate`` to score the choice afterwards.

Rule (fixed before relaunch, to be validated on a fresh run):
  1. Eligible: success, finite training R2 >= ``min_train_r2`` (default 0.99).
  2. Pick the highest training R2; methods within ``tie_tol`` of the best are
     tied (compared on a 1 - R2 floor so 0.9999999 ~ 1.0).
  3. Break ties by fixed priority (cheapest and most interpretable first).
  4. If nothing is eligible, fall back to the highest training R2 among
     successful methods, flagged ``fallback``.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Iterable, Mapping, Sequence

PRIORITY = ("PureLLM", "SymbolicEngine", "HybridDiscovery", "ImprovedNN")
_TRIO_ALIASES = ("EnhancedHybrid", "HybridSystemLLMNN")  # identical to PureLLM on exp2


def _family(method: str) -> str:
    for alias in _TRIO_ALIASES:
        if method.startswith(alias):
            return "PureLLM"
    for name in PRIORITY:
        if method.startswith(name):
            return name
    return method


def _train_r2(row: Mapping[str, Any]) -> float | None:
    v = row.get("r2")
    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None


def select(rows_for_equation: Sequence[Mapping[str, Any]], *, min_train_r2: float = 0.99,
           tie_tol: float = 1e-6) -> dict[str, Any]:
    """Choose a method for one equation from training-side fields only."""
    cands = []
    for row in rows_for_equation:
        r2 = _train_r2(row)
        if row.get("success") and r2 is not None:
            fam = _family(str(row["method"]))
            cands.append((fam, r2, row))
    if not cands:
        return {"method": None, "reason": "no_successful_method"}
    eligible = [c for c in cands if c[1] >= min_train_r2]
    pool, reason = (eligible, "eligible") if eligible else (cands, "fallback")
    best = max(c[1] for c in pool)
    tied = [c for c in pool if best - c[1] <= tie_tol]
    tied.sort(key=lambda c: PRIORITY.index(c[0]) if c[0] in PRIORITY else len(PRIORITY))
    fam, r2, row = tied[0]
    return {"method": row["method"], "family": fam, "train_r2": r2, "reason": reason,
            "tied": [c[2]["method"] for c in tied]}


def evaluate(rows: Iterable[Mapping[str, Any]], *, threshold: float = 0.99, **kw) -> dict[str, Any]:
    """Score the selector on far-region R2 (post hoc; never used for selection)."""
    by_eq: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        by_eq[str(r["test"])].append(r)
    solved, picks, choices = 0, defaultdict(int), {}
    for test, group in sorted(by_eq.items()):
        choice = select(group, **kw)
        choices[test] = choice
        if choice["method"] is None:
            continue
        picked = next(r for r in group if r["method"] == choice["method"])
        far = picked.get("extrap_r2_far")
        ok = isinstance(far, (int, float)) and math.isfinite(far) and far >= threshold
        solved += bool(ok)
        picks[choice["family"]] += 1
        choice["far_r2"] = far
        choice["solved"] = bool(ok)
    return {"equations": len(by_eq), "solved": solved, "picks": dict(picks), "choices": choices}
