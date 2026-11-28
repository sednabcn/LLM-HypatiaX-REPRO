"""Offline integration contracts for the PCA 40/60 symbolic validation gate."""

import ast
from pathlib import Path

from hypatiax.experiments.audit import validate_generated_formula


def test_pca_gate_is_fail_closed_for_missing_formula_and_ground_truth():
    missing_formula = validate_generated_formula(None, "x", ["x"])
    assert missing_formula["status"] == "no_llm_formula"
    assert missing_formula["eligible_for_exact_match"] is False

    missing_ground_truth = validate_generated_formula(
        "def formula(x):\n    return x", None, ["x"]
    )
    assert missing_ground_truth["status"] == "ground_truth_missing"
    assert missing_ground_truth["eligible_for_exact_match"] is False


def test_pca_4060_path_validates_source_metadata_before_numeric_evaluation():
    root = Path(__file__).resolve().parents[1]
    source = (
        root / "hypatiax/experiments/benchmarks/"
        "hypatiax_defi_benchmark_pca.py"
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

    keyword_values = {kw.arg: kw.value for kw in gate.keywords}
    ground_truth_arg = keyword_values["ground_truth"]
    assert isinstance(ground_truth_arg, ast.Call)
    assert isinstance(ground_truth_arg.func, ast.Attribute)
    assert ground_truth_arg.func.attr == "get"
    assert any(
        isinstance(arg, ast.Constant) and arg.value == "ground_truth"
        for arg in ground_truth_arg.args
    )
    assert isinstance(keyword_values["variable_names"], ast.Name)
    assert keyword_values["variable_names"].id == "var_names"
    assert "ground_truth_aliases" in keyword_values
    assert "constants" in keyword_values

    returned_keys = {
        key.value
        for node in ast.walk(hybrid)
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
        for key in node.value.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" in returned_keys


def test_pca_case_provenance_serializes_symbolic_validation():
    root = Path(__file__).resolve().parents[1]
    source = (
        root / "hypatiax/experiments/benchmarks/"
        "hypatiax_defi_benchmark_pca.py"
    ).read_text(encoding="utf-8")
    module = ast.parse(source)
    provenance = next(
        node for node in module.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_hybrid_metric_provenance_record"
    )
    keys = {
        key.value
        for node in ast.walk(provenance)
        if isinstance(node, ast.Dict)
        for key in node.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert "symbolic_validation" in keys


def test_failure_record_preserves_symbolic_validation_provenance():
    root = Path(__file__).resolve().parents[1]
    runner = root / "hypatiax/experiments/benchmarks/" / "hypatiax_defi_benchmark_pca.py"
    module = ast.parse(runner.read_text(encoding="utf-8"))
    hybrid = next(
        node for node in module.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_hybrid_predict_and_eval"
    )
    state_assignments = [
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
    assert len(state_assignments) == 1
    assert isinstance(state_assignments[0].value, ast.Name)
    assert state_assignments[0].value.id == "symbolic_validation"

    run_benchmark = next(
        node for node in module.body
        if isinstance(node, ast.FunctionDef) and node.name == "run_benchmark"
    )
    fallback_values = [
        value
        for node in ast.walk(run_benchmark)
        if isinstance(node, ast.Dict)
        for key, value in zip(node.keys, node.values)
        if isinstance(key, ast.Constant)
        and key.value == "symbolic_validation"
    ]
    fallback_calls = [
        value
        for value in fallback_values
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
    default_record = fallback_calls[0].args[1]
    assert isinstance(default_record, ast.Dict)
    default_fields = {
        key.value: value
        for key, value in zip(default_record.keys, default_record.values)
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert isinstance(default_fields.get("status"), ast.Constant)
    assert default_fields["status"].value == "not_assessed_after_exception"
    assert isinstance(default_fields.get("eligible_for_exact_match"), ast.Constant)
    assert default_fields["eligible_for_exact_match"].value is False
