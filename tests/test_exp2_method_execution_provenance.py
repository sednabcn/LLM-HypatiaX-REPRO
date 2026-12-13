"""Regression guards for Exp2 method execution identity and LLM provenance."""
from __future__ import annotations

import ast
from pathlib import Path


RUNNER = Path(__file__).resolve().parents[1] / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"


def _runner_source():
    return RUNNER.read_text(encoding="utf-8")


def _class_source(tree, class_name):
    node = next(
        item for item in tree.body
        if isinstance(item, ast.ClassDef) and item.name == class_name
    )
    return ast.get_source_segment(_runner_source(), node)


def test_symbolic_engine_subprocess_enables_configured_llm_and_audits_actual_route():
    source = _runner_source()
    tree = ast.parse(source)
    worker_node = next(
        item for item in tree.body
        if isinstance(item, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "_SUBPROCESS_WORKER"
                for target in item.targets)
    )
    worker = ast.literal_eval(worker_node.value)
    ast.parse(worker)

    assert "LLMConfig(" in worker
    assert "enabled=_use_llm" in worker
    assert "llm_mode=_llm_mode_requested" in worker
    assert '"llm_called": _llm_called' in worker
    assert '"llm_proposal_generated": _llm_proposal_generated' in worker
    assert '"selected_route": _selected_route' in worker
    assert '"fit_predictor_source": "engine_fit_expression_and_frozen_transform"' in worker
    assert 'method in {"hybrid_v50_2", "symbolic_engine"}' in source

    symbolic = _class_source(tree, "SymbolicEngineMethod")
    assert 'HYPATIAX_SYMBOLIC_ENGINE_LLM_MODE", "hybrid"' in symbolic
    assert '"use_llm": _symbolic_use_llm' in symbolic
    assert '"llm_mode": _symbolic_llm_mode' in symbolic
    assert "_LLM_OVERHEAD = 120 if _symbolic_use_llm else 0" in symbolic
    assert "benchmark_provenance" in symbolic
    assert "frozen_fit_transform_replay" in symbolic


def test_enhanced_defi_records_delegated_formula_and_residual_nn_route():
    tree = ast.parse(_runner_source())
    defi = _class_source(tree, "HybridDeFiMethod")
    for field in (
        "llm_execution_path",
        "llm_formula_sha256",
        "residual_correction_attempted",
        "residual_correction_applied",
        "residual_correction_status",
        "final_predictor_source",
        "final_predictor_composition",
    ):
        assert f'"{field}"' in defi
