"""Offline regression tests for the shared DeFi hybrid engine symbolic gate."""

import ast
from pathlib import Path

from hypatiax.experiments.audit import validate_generated_formula


ROOT = Path(__file__).resolve().parents[1]
ENGINE_PATH = (
    ROOT / "hypatiax/core/generation/hybrid_defi_system/"
    "hybrid_system_nn_defi_domain.py"
)


def _function(module, name):
    return next(
        node for node in ast.walk(module)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == name
    )


def test_shared_engine_validator_fails_closed_for_missing_and_unsupported_inputs():
    missing_formula = validate_generated_formula(None, "x", ["x"])
    assert missing_formula["status"] == "no_llm_formula"
    assert missing_formula["eligible_for_exact_match"] is False

    missing_truth = validate_generated_formula(
        "def formula(x):\\n    return x", None, ["x"]
    )
    assert missing_truth["status"] == "ground_truth_missing"
    assert missing_truth["eligible_for_exact_match"] is False

    unsupported = validate_generated_formula(
        "def formula(x):\\n    return eval('x')", "x", ["x"]
    )
    assert unsupported["symbolically_equivalent"] is None
    assert unsupported["eligible_for_exact_match"] is False


def test_shared_engine_validates_raw_formula_before_execution_and_fitting():
    module = ast.parse(ENGINE_PATH.read_text(encoding="utf-8"))
    hybrid = _function(module, "hybrid_predict")
    calls = [
        node for node in ast.walk(hybrid)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_generated_formula"
    ]
    assert len(calls) == 1
    gate = calls[0]

    keyword_values = {
        keyword.arg: keyword.value for keyword in gate.keywords
    }
    assert ast.unparse(keyword_values["ground_truth"]) == "metadata.get('ground_truth')"
    assert isinstance(keyword_values["variable_names"], ast.Name)
    assert keyword_values["variable_names"].id == "variable_names"
    assert "ground_truth_aliases" in keyword_values
    assert "constants" in keyword_values

    formula_source = keyword_values["formula_source"]
    assert isinstance(formula_source, ast.IfExp)
    assert isinstance(formula_source.body, ast.Call)
    assert ast.unparse(formula_source.body) == "llm_result.get('python_code')"

    execution_lines = [
        node.lineno for node in ast.walk(hybrid)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"_safe_exec_formula", "fit_formula_params"}
    ]
    assert execution_lines and gate.lineno < min(execution_lines)

    returned = {
        key.value
        for node in ast.walk(hybrid)
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
        for key in node.value.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" in returned


def test_shared_engine_batch_persists_symbolic_validation():
    module = ast.parse(ENGINE_PATH.read_text(encoding="utf-8"))
    run_batch = _function(module, "run_batch")
    entry_keys = {
        key.value
        for node in ast.walk(run_batch)
        if isinstance(node, ast.Dict)
        for key in node.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" in entry_keys
