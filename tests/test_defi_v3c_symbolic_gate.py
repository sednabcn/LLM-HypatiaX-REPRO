"""Offline regression tests for the canonical DeFi v3c symbolic gate."""

import ast
from pathlib import Path

from hypatiax.experiments.audit.formula_validation import validate_generated_formula


ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = ROOT / "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py"


def _function(module, name):
    return next(
        node for node in module.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_validator_remains_fail_closed_for_missing_or_unsupported_inputs():
    missing_formula = validate_generated_formula(None, "x", ["x"])
    assert missing_formula["status"] == "no_llm_formula"
    assert missing_formula["eligible_for_exact_match"] is False

    missing_truth = validate_generated_formula(
        "def formula(x):\n    return x", None, ["x"]
    )
    assert missing_truth["status"] == "ground_truth_missing"
    assert missing_truth["eligible_for_exact_match"] is False

    unsupported = validate_generated_formula(
        "def formula(x):\n    return eval('x')", "x", ["x"]
    )
    assert unsupported["symbolically_equivalent"] is None
    assert unsupported["eligible_for_exact_match"] is False


def test_canonical_v3c_gate_uses_source_truth_and_precedes_numeric_evaluation():
    module = ast.parse(RUNNER_PATH.read_text(encoding="utf-8"))
    hybrid = _function(module, "_hybrid_predict_and_eval")
    calls = [
        node for node in ast.walk(hybrid)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_generated_formula"
    ]
    assert len(calls) == 1
    gate = calls[0]
    # The runner uses explicit keyword arguments so the validator contract is
    # resilient to parameter reordering and self-documenting at the call site.
    assert not gate.args
    gate_keywords = {keyword.arg: keyword.value for keyword in gate.keywords}
    formula_source = gate_keywords["formula_source"]
    assert isinstance(formula_source, ast.IfExp)
    assert isinstance(formula_source.body, ast.Name)
    assert formula_source.body.id == "llm_code"
    assert isinstance(formula_source.orelse, ast.Constant)
    assert formula_source.orelse.value is None
    assert ast.unparse(gate_keywords["ground_truth"]) == "metadata.get('ground_truth')"
    assert ast.unparse(gate_keywords["variable_names"]) == "var_names"
    assert isinstance(gate_keywords["constants"], ast.IfExp)
    assert ast.unparse(gate_keywords["constants"].body) == "constants"
    assert gate.lineno < min(
        node.lineno for node in ast.walk(hybrid)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"_eval_formula_r2", "_execute_formula"}
    )

    numerical_lines = [
        node.lineno for node in ast.walk(hybrid)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"_eval_formula_r2", "_execute_formula"}
    ]
    assert numerical_lines and gate.lineno < min(numerical_lines)


def test_canonical_v3c_persists_symbolic_validation_on_success_and_failure():
    module = ast.parse(RUNNER_PATH.read_text(encoding="utf-8"))
    hybrid = _function(module, "_hybrid_predict_and_eval")
    state_writes = [
        node for node in ast.walk(hybrid)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Subscript)
            and isinstance(target.value, ast.Name)
            and target.value.id == "llm_attempt_state"
            and isinstance(target.slice, ast.Constant)
            and target.slice.value == "symbolic_validation"
            for target in node.targets
        )
    ]
    assert len(state_writes) == 1
    assert isinstance(state_writes[0].value, ast.Name)
    assert state_writes[0].value.id == "symbolic_validation"

    returned = {
        key.value
        for node in ast.walk(hybrid)
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
        for key in node.value.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" in returned

    provenance = _function(module, "_hybrid_metric_provenance_record")
    provenance_keys = {
        key.value
        for node in ast.walk(provenance)
        if isinstance(node, ast.Dict)
        for key in node.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" not in provenance_keys  # Added conditionally below.
    conditional_writes = [
        node for node in ast.walk(provenance)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Subscript)
            and isinstance(target.value, ast.Name)
            and target.value.id == "record"
            and isinstance(target.slice, ast.Constant)
            and target.slice.value == "symbolic_validation"
            for target in node.targets
        )
        and isinstance(node.value, ast.Subscript)
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "hy_m"
        and isinstance(node.value.slice, ast.Constant)
        and node.value.slice.value == "symbolic_validation"
    ]
    assert len(conditional_writes) == 1
    conditional_guards = [
        node for node in ast.walk(provenance)
        if isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Constant)
        and node.test.left.value == "symbolic_validation"
        and any(
            isinstance(comparator, ast.Name) and comparator.id == "hy_m"
            for comparator in node.test.comparators
        )
        and conditional_writes[0] in ast.walk(node)
    ]
    assert len(conditional_guards) == 1

    run_benchmark = _function(module, "run_benchmark")
    fallback_values = [
        value
        for node in ast.walk(run_benchmark)
        if isinstance(node, ast.Dict)
        for key, value in zip(node.keys, node.values)
        if isinstance(key, ast.Constant)
        and key.value == "symbolic_validation"
    ]
    fallback_calls = [
        value for value in fallback_values
        if isinstance(value, ast.Call)
        and isinstance(value.func, ast.Attribute)
        and value.func.attr == "get"
        and isinstance(value.func.value, ast.Name)
        and value.func.value.id == "hybrid_llm_state"
        and value.args
        and isinstance(value.args[0], ast.Constant)
        and value.args[0].value == "symbolic_validation"
    ]
    assert len(fallback_calls) == 1
    assert len(fallback_calls[0].args) == 2
    default = fallback_calls[0].args[1]
    assert isinstance(default, ast.Dict)
    fields = {
        key.value: value
        for key, value in zip(default.keys, default.values)
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert isinstance(fields["status"], ast.Constant)
    assert fields["status"].value == "not_assessed_after_exception"
    assert isinstance(fields["eligible_for_exact_match"], ast.Constant)
    assert fields["eligible_for_exact_match"].value is False
