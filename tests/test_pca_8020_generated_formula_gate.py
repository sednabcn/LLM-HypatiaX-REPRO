"""Offline regression contracts for PCA-directed 80/20 symbolic validation."""

import ast
from pathlib import Path

from hypatiax.experiments.audit import validate_generated_formula


def test_pca_8020_symbolic_gate_rejects_wrong_liquidation_margin_factor():
    result = validate_generated_formula(
        "def formula(entry_price, leverage):\n"
        "    return entry_price * (1 - 1 / leverage)",
        "entry_price * (1 - 1/(leverage * 0.8))",
        ["entry_price", "leverage"],
    )
    assert result["status"] == "not_symbolically_equivalent"
    assert result["symbolically_equivalent"] is False
    assert result["eligible_for_exact_match"] is False


def test_pca_8020_runner_validates_before_numeric_evaluation_and_persists_result():
    root = Path(__file__).resolve().parents[1]
    source = (
        root / "hypatiax/experiments/benchmarks/"
        "hypatiax_defi_benchmark_pca_8020.py"
    ).read_text(encoding="utf-8")
    module = ast.parse(source)

    imports_validator = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "hypatiax.experiments.audit"
        and any(alias.name == "validate_generated_formula" for alias in node.names)
        for node in module.body
    )
    assert imports_validator

    hybrid = next(
        node for node in module.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_hybrid_predict_and_eval"
    )
    calls = [
        node for node in ast.walk(hybrid)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_generated_formula"
    ]
    assert len(calls) == 1
    gate = calls[0]
    numeric_lines = [
        node.lineno for node in ast.walk(hybrid)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_eval_formula_r2"
    ]
    assert numeric_lines and gate.lineno < min(numeric_lines)

    keywords = {kw.arg: kw.value for kw in gate.keywords}
    assert isinstance(keywords["ground_truth"], ast.Call)
    assert isinstance(keywords["variable_names"], ast.Name)
    assert keywords["variable_names"].id == "var_names"
    assert "ground_truth_aliases" in keywords
    assert "constants" in keywords

    returned_keys = {
        key.value
        for node in ast.walk(hybrid)
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
        for key in node.value.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" in returned_keys

    provenance = next(
        node for node in module.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_hybrid_metric_provenance_record"
    )
    provenance_keys = {
        key.value
        for node in ast.walk(provenance)
        if isinstance(node, ast.Dict)
        for key in node.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" in provenance_keys
