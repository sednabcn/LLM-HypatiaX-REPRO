import json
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


def test_selector_on_saved_run_matches_oracle_except_one_equation():
    rows = json.loads(RUN.read_text())
    out = evaluate(rows)
    assert out["equations"] == 98 and out["solved"] == 97
