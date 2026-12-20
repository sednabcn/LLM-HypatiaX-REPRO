import json
import math
from collections import defaultdict
from pathlib import Path

from hypatiax.analysis.training_only_selector import evaluate, select

# Frozen copy of run 50367383115 (the repo's results folder is overwritten by later runs).
RUN = Path(__file__).resolve().parent / "fixtures" / "exp2_run50367383115_selector_rows.json"


def _row(method, r2, far, success=True):
    return {"test": "e", "method": method, "success": success, "r2": r2, "extrap_r2_far": far}


def test_selector_never_reads_far_region_fields():
    base = [_row("PureLLM Baseline (core)", -3.0, 1.0), _row("SymbolicEngine+LLM (tools)", 1.0, -9.0)]
    flipped = [_row("PureLLM Baseline (core)", -3.0, -9.0), _row("SymbolicEngine+LLM (tools)", 1.0, 1.0)]
    assert select(base)["method"] == select(flipped)["method"] == "SymbolicEngine+LLM (tools)"


def test_ties_prefer_priority_and_trio_counts_as_one_family():
    rows = [_row("ImprovedNN (core)", 1.0, 1.0), _row("EnhancedHybridSystemDeFi (core)", 1.0, 1.0),
            _row("SymbolicEngine+LLM (tools)", 1.0, 1.0)]
    assert select(rows)["family"] == "PureLLM"


def test_fallback_when_nothing_meets_threshold():
    out = select([_row("PureLLM Baseline (core)", 0.5, 0.5), _row("ImprovedNN (core)", 0.8, 0.8)])
    assert out["reason"] == "fallback" and out["family"] == "ImprovedNN"
    assert select([_row("PureLLM Baseline (core)", 1.0, 1.0, success=False)])["method"] is None


def test_selector_on_saved_run_matches_oracle():
    rows = json.loads(RUN.read_text())
    out = evaluate(rows)

    # The checked-in benchmark file is the oracle source for this regression:
    # an equation is oracle-solvable when any successful method reaches the
    # far-region threshold. Keep the expected count tied to this same snapshot,
    # rather than a historical report generated from a different run/commit.
    by_equation = defaultdict(list)
    for row in rows:
        by_equation[str(row["test"])].append(row)
    oracle_solved = sum(
        any(
            row.get("success")
            and isinstance(row.get("extrap_r2_far"), (int, float))
            and math.isfinite(row["extrap_r2_far"])
            and row["extrap_r2_far"] >= 0.99
            for row in group
        )
        for group in by_equation.values()
    )

    assert out["equations"] == len(by_equation) == 98
    assert oracle_solved == 98
    assert out["solved"] == oracle_solved
