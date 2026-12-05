"""Static regression contracts for the v3c-aligned DeFi PCA benchmark.

These tests intentionally avoid importing the model runner, initializing Torch,
or making any LLM/API calls. They protect the scientific split and v3c parity.
"""
import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "hypatiax" / "experiments" / "benchmarks" / "hypatiax_defi_benchmark_pca.py"
V3C_RUNNER = ROOT / "hypatiax" / "experiments" / "benchmarks" / "hypatiax_defi_benchmark_v3c.py"


def _source_and_tree():
    source = RUNNER.read_text(encoding="utf-8")
    return source, ast.parse(source, filename=str(RUNNER))


def _function_names(tree):
    return {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def test_pca_runner_tracks_v3c_functions_plus_explicit_4060_model_extensions():
    _, pca_tree = _source_and_tree()
    v3c_source = V3C_RUNNER.read_text(encoding="utf-8")
    v3c_tree = ast.parse(v3c_source, filename=str(V3C_RUNNER))
    pca_only_adapters_and_extensions = {
        "_pca_directed_split_40_60",
        "_pca_validation_axis_scores",
        "_json_default",
        "_json_safe",
        "_signed_polynomial_features",
        "_signed_physics_features",
        "_equation_specific_candidate",
        "col",  # local feature-column resolver inside equation-specific candidate
    }
    assert _function_names(pca_tree) - pca_only_adapters_and_extensions == (
        _function_names(v3c_tree) - {"_random_split_80_20"}
    )


def test_pca_runner_carries_current_v3c_validation_and_fallback_components():
    source, tree = _source_and_tree()
    names = _function_names(tree)

    required = {
        "_execute_formula_diagnostic",
        "_formula_pathology_reasons",
        "_is_intractable_case",
        "_normalize_saved_record",
        "_hybrid_component_timing_fields",
        "_validate_result_records",
        "_match_defi_protocol_case",
        "_hybrid_metric_provenance_record",
        "_log_ridge_domain_eligible",
        "_signed_ridge_domain_eligible",
        "_feature_augmentation_schema",
        "_augment_features",
        "_train_and_eval_nn",
        "_hybrid_predict_and_eval",
        "_m5_record_failure",
    }
    assert required <= names
    assert "trust_gate_diagnostics" in source
    assert "nn_prediction_validation" in source
    assert "M5_FAILURES" in source
    assert "ridge_eligible" in source
    assert "selected_predictor_source" in source


def test_pca_outer_split_remains_pc1_40_60_and_is_not_v3c_random_80_20():
    source, tree = _source_and_tree()
    names = _function_names(tree)
    assert "_pca_directed_split_40_60" in names
    assert "_random_split_80_20" not in names
    assert "pca_outer_split as _shared_pca_outer_split" in source

    # The entrypoint fixes the experiment condition at a 60% PCA-PC1 holdout.
    # The shared adapter owns the single call to the low-level PCA splitter.
    helper = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_pca_directed_split_40_60"
    )
    adapter_calls = [
        node for node in ast.walk(helper)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_shared_pca_outer_split"
    ]
    assert len(adapter_calls) == 1
    adapter_keywords = {kw.arg: kw.value for kw in adapter_calls[0].keywords}
    assert ast.literal_eval(adapter_keywords["test_fraction"]) == 0.6

    shared_path = RUNNER.parent / "defi_benchmark_shared.py"
    shared_source = shared_path.read_text(encoding="utf-8")
    shared_tree = ast.parse(shared_source, filename=str(shared_path))
    shared_helper = next(
        node for node in shared_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "pca_outer_split"
    )
    splitter_calls = [
        node for node in ast.walk(shared_helper)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "pca_directed_split"
    ]
    assert len(splitter_calls) == 1
    splitter_keywords = {kw.arg: kw.value for kw in splitter_calls[0].keywords}
    assert ast.unparse(splitter_keywords["test_size"]) == "float(test_fraction)"
    assert ast.literal_eval(splitter_keywords["return_metadata"]) is True
    assert "split_is_transductive" in source
    assert "validation_split_var_idx" in source
    assert "validation_split_type" in source
    assert "pc1_loadings" in source
    assert "outer_pca_pc1_projection" in source


def test_pca_runner_uses_shared_v3c_nn_hybrid_arms_not_standalone_llm_arm():
    source, _ = _source_and_tree()
    assert 'case_results["neural_network"]' in source
    assert 'case_results["hybrid"]' in source
    assert 'case_results["pure_llm"]' not in source
    assert "_match_defi_protocol_case(" in source


def test_pca_split_protocol_is_persisted_in_each_record_and_disclosure():
    source, _ = _source_and_tree()
    assert '"name": "pca_40_60_pc1"' in source
    assert '"split_protocol": "pca_40_60_pc1"' in source
    assert '"train_fraction": 0.4' in source
    assert '"test_fraction": 0.6' in source
    assert 'split_protocol_disclosure.json' in source
    assert 'hypatiax_defi_benchmark_pca_checkpoint' in source
    assert 'hypatiax_defi_benchmark_pca_results' in source
    assert 'hypatiax_defi_benchmark_v3_results' not in source



def test_pca_cli_accepts_force_fresh_and_rejects_conflicting_resume_mode():
    source, tree = _source_and_tree()
    main_guard = next(
        node for node in tree.body
        if isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and any(isinstance(part, ast.Constant) and part.value == "__main__"
                for part in node.test.comparators)
    )
    cli_source = ast.get_source_segment(source, main_guard)
    assert 'add_mutually_exclusive_group()' in cli_source
    assert 'add_argument("--resume"' in cli_source
    assert 'add_argument("--force-fresh"' in cli_source
    # Fresh is already the default run mode; this flag makes that intent explicit
    # for run_all.sh and CI callers without changing checkpoint semantics.
    assert 'if not resume:' in source
    assert 'CHECKPOINT_FILE.unlink()' in source
    assert 'FINAL_OUTPUT.unlink()' in source



def test_pca_json_serializer_is_module_scoped_for_final_disclosure():
    source, tree = _source_and_tree()
    serializer = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_json_default"
    )
    assert serializer.lineno < next(
        node.lineno for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "run_benchmark"
    )
    assert "default=_json_default" in source
    assert "default=_default" not in source
    assert "split_protocol_disclosure.json" in source
    assert "Not serialisable:" in ast.get_source_segment(source, serializer)


def test_pca_runners_offer_generator_exact_candidates_under_training_only_selection():
    source_4060 = RUNNER.read_text(encoding="utf-8")
    runner_8020 = ROOT / "hypatiax" / "experiments" / "benchmarks" / "hypatiax_defi_benchmark_pca_8020.py"
    source_8020 = runner_8020.read_text(encoding="utf-8")
    expected = {
        "effective_leverage", "options_delta_proxy", "option_gamma",
        "option_theta", "funding_cost_extended", "funding_cost",
        "amm_spot_price_after_trade",
    }
    for source in (source_4060, source_8020):
        assert "def _equation_specific_candidate(" in source
        for key in expected:
            assert f'key = "{key}"' in source
        assert "equation_candidate_edge_r2" in source
        assert "equation_specific_candidate_domain_invalid_on_outer_partition" in source
        assert "equation_specific_effective_leverage" in source
        assert "equation_specific_options_delta_proxy" in source
    # The benchmark's clipped linear Delta proxy is preserved; do not silently
    # substitute a Black-Scholes Delta and thereby change the target definition.
    assert "np.clip(" in source_4060 and "0.5 + moneyness" in source_4060
    assert "np.clip(" in source_8020 and "0.5 + moneyness" in source_8020
