"""Regression tests for the matched DeFi PCA ablation split contract."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py"
SPEC = importlib.util.spec_from_file_location("exp1_hypatiax_stats_defi", RUNNER)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def test_pca_split_rejects_invalid_inputs():
    X = np.arange(20, dtype=float).reshape(10, 2)
    for invalid in (0.0, 1.0, -0.1, 1.1, float("nan")):
        try:
            MODULE._split_indices(X, invalid, 42)
        except ValueError as exc:
            assert "test_size" in str(exc)
        else:
            raise AssertionError(f"invalid test_size accepted: {invalid}")
    try:
        MODULE._split_indices(np.ones((10, 2)), 0.6, 42)
    except ValueError as exc:
        assert "constant" in str(exc)
    else:
        raise AssertionError("constant feature matrix accepted")



def test_both_split_checkpoints_are_isolated():
    base = Path("tmp/defi-stats-checkpoints")
    path_4060 = MODULE._split_checkpoint_dir(base, "4060")
    path_8020 = MODULE._split_checkpoint_dir(base, "8020")
    assert path_4060 == base / "4060"
    assert path_8020 == base / "8020"
    assert path_4060 != path_8020


def test_public_runner_exposes_both_split_mode_and_preserves_split_roots():
    source = (ROOT / "hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py").read_text(encoding="utf-8")
    assert 'if split == "both":' in source
    assert 'for protocol in ("4060", "8020")' in source
    assert 'choices=("4060", "8020", "both")' in source
    assert 'if args.split == "both":' in source
    assert 'f"exp1_hypatiax_stats_{protocol}_seeds"' in source

def test_pca_split_contract_4060_and_8020_uses_only_features():
    rng = np.random.default_rng(13)
    X = rng.normal(size=(200, 4))
    y_a = rng.normal(size=200)
    y_b = rng.normal(size=200)

    train_a, test_a, meta_a = MODULE._split_indices(X, 0.6, 42)
    train_b, test_b, meta_b = MODULE._split_indices(X, 0.6, 42)
    train_80, test_20, meta_80 = MODULE._split_indices(X, 0.2, 42)

    assert np.array_equal(train_a, train_b)
    assert np.array_equal(test_a, test_b)
    assert len(train_a) == 80 and len(test_a) == 120
    assert len(train_80) == 160 and len(test_20) == 40
    assert meta_a["split_protocol"] == "pca_40_60_pc1"
    assert meta_80["split_protocol"] == "pca_80_20_pc1"
    assert meta_a["split_is_transductive"] is True
    # Targets are deliberately not an input to split construction.
    assert np.array_equal(train_a, MODULE._split_indices(X, 0.6, 42)[0])
    assert np.array_equal(test_a, MODULE._split_indices(X, 0.6, 42)[1])


def test_shared_validation_rows_are_nested_inside_training_rows():
    rng = np.random.default_rng(7)
    X = rng.normal(size=(200, 3))
    train_idx, test_idx, metadata = MODULE._split_indices(X, 0.6, 99)
    fit_idx, val_idx = MODULE._validation_indices(
        X[train_idx], train_idx, metadata["pc1_loadings"]
    )

    assert set(fit_idx).isdisjoint(set(val_idx))
    assert set(fit_idx).isdisjoint(set(test_idx))
    assert set(val_idx).isdisjoint(set(test_idx))
    assert set(fit_idx) | set(val_idx) == set(train_idx)


def test_hashes_are_stable_and_index_order_sensitive():
    x = np.arange(20, dtype=float).reshape(10, 2)
    assert MODULE._sha_array(x) == MODULE._sha_array(x.copy())
    assert MODULE._sha_indices(np.array([1, 2, 3])) != MODULE._sha_indices(
        np.array([3, 2, 1])
    )


def test_arm_registry_is_exact_and_shortcut_is_not_an_arm():
    assert MODULE.ARMS == ("pysr_only", "hypatia", "hypatia_nollm")
    assert "equation_specific_candidate" not in MODULE.ARMS
    assert MODULE.SEEDS == (42, 99, 123, 777, 2024)


def test_dedicated_defi_workers_follow_the_exp1_ablation_seed_runtime_contract():
    import yaml

    workflow_path = ROOT / ".github/workflows/ci_runner_repro.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    worker = workflow["jobs"]["defi_stats_worker"]

    assert worker["strategy"]["fail-fast"] is False
    seed_matrix = worker["strategy"]["matrix"]["seed"]
    assert seed_matrix == [42, 99, 123, 777, 2024] or (
        isinstance(seed_matrix, str)
        and "fromJSON(inputs.experiments).retry_seeds" in seed_matrix
        and "fromJSON('[42,99,123,777,2024]')" in seed_matrix
    )
    assert worker["env"]["JULIA_NUM_THREADS"] == "4"
    assert worker["env"]["EXP1_ABLATION_SEED_IN_DIR"] == "1"
    assert worker["env"]["PYSR_SEED"] == "${{ matrix.seed }}"
    assert worker["env"]["EXPERIMENT_SEED"] == "${{ matrix.seed }}"
    assert worker["env"]["HYPATIAX_ENGINE_SEED"] == "${{ matrix.seed }}"
    install_step = next(step for step in worker["steps"] if step.get("name") == "Install Python dependencies")
    assert 'python3 -m pip install "pandas==2.2.3"' in install_step["run"]
    verify_step = next(step for step in worker["steps"] if step.get("name") == "Verify Python, JuliaCall and PySR")
    assert "import pandas as pd" in verify_step["run"]
    assert "pd.__version__" in verify_step["run"]

    run_all = (ROOT / "run_all.sh").read_text(encoding="utf-8")
    assert 'if [[ "${EXP1_ABLATION_SEED_IN_DIR:-0}" == "1" || -n "${ABLATION_SUBDIR:-}" ]]; then' in run_all
    assert 'bash ./run_all.sh --step exp1_hypatiax_stats_defi' in workflow_path.read_text(encoding="utf-8")



def test_four_family_partition_is_complete_disjoint_and_balanced():
    from hypatiax.experiments.benchmarks.defi_stats_families import (
        FAMILIES, cases_for_family,
    )

    cases = [{"name": f"case-{index}"} for index in range(74)]
    groups = {family: cases_for_family(cases, family) for family in FAMILIES}
    flattened = [case["name"] for family in FAMILIES for case in groups[family]]
    assert sorted(flattened) == sorted(case["name"] for case in cases)
    assert len(flattened) == len(set(flattened)) == 74
    assert sorted(len(group) for group in groups.values()) == [18, 18, 19, 19]


def test_workflow_exposes_sequential_four_family_checkpoint_inputs():
    import yaml

    workflow_path = ROOT / ".github/workflows/ci_runner_repro.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    trigger = workflow.get("on", workflow.get(True, {}))
    inputs = trigger["workflow_dispatch"]["inputs"]
    assert "[:family]" in inputs["defi_stats_config"]["description"]
    assert "DeFi A-D campaigns" in inputs["aggregate_run_id"]["description"]
    assert len(inputs) <= 25
    worker = workflow["jobs"]["defi_stats_worker"]
    assert "!(startsWith(inputs.experiments" in worker["if"]
    assert any(step.get("name") == "Checkout cumulative DeFi checkpoint code" for step in worker["steps"])
    aggregate = workflow["jobs"]["defi_stats_aggregate"]
    aggregate_if = aggregate["if"]
    assert "inputs.defi_stats_full_run ||" in aggregate_if
    assert "fromJSON(inputs.experiments).aggregate_only == true" in aggregate_if
    assert "aggregate_only == true" in aggregate["if"]
    validation = next(step for step in aggregate["steps"] if step.get("name") == "Validate aggregate-only recovery request")
    validation_run = validation["run"]
    assert "46926075873" in validation_run
    assert "46923992011" in validation_run
    assert "47109179612" in validation_run
    assert "47108905654" in validation_run
    assert "defi74-auto-8020-46926042467" in validation_run
    assert "defi74-auto-4060-46923978994" in validation_run
    assert 'FAMILY}" == "A"' in validation_run
    assert 'FAMILY}" == "B"' in validation_run
    assert 'FAMILY}" == "C"' in validation_run
    assert "Archived artifact recovery supports Family A-D only" in validation_run
    assert 'C|D) EXPECTED_SOURCE_RUN=""' in validation_run
    source_verify = next(step for step in aggregate["steps"] if step.get("name") == "Verify archived DeFi source run and five seed artifacts")
    assert "fromJSON(inputs.experiments || '{}').source_run_id" in source_verify["env"]["SOURCE_RUN_ID"]
    assert "listWorkflowRunArtifacts" in source_verify["with"]["script"]
    assert "listJobsForWorkflowRun" in source_verify["with"]["script"]
    assert 'workerSeeds.get(seed) !== "success"' in source_verify["with"]["script"]
    assert "[42, 99, 123, 777, 2024]" in source_verify["with"]["script"]
    assert source_verify.get("id") == "verify-source"
    assert "listWorkflowRuns" in source_verify["with"]["script"]
    assert "matchesTaggedFamily" in source_verify["with"]["script"]
    assert 'core.setOutput("source_run_id"' in source_verify["with"]["script"]
    assert "steps.verify-source.outputs.source_run_id" in workflow_path.read_text(encoding="utf-8")
    assert "optional for auto-discovered C/D" in validation_run
    assert "family=D" in workflow_path.read_text(encoding="utf-8")
    assert 'test("^[0-9]+$")' in validation_run
    assert ".aggregate_only == true" in validation_run
    retry_download = next(step for step in aggregate["steps"] if step.get("name") == "Download retried seed artifacts from this run")
    assert "retry_seeds[0] != null" in retry_download["if"]
    next_family = next(step for step in aggregate["steps"] if step.get("name") == "Dispatch next family in automatic A-D campaign")
    assert "!(startsWith(inputs.experiments" in next_family["if"]
    verify_family = next(step for step in aggregate["steps"] if step.get("name") == "Verify completed DeFi family checkpoint before advancing")
    verify_family_if = verify_family["if"]
    assert "inputs.aggregate_run_id != ''" in verify_family_if
    assert "checkpoint_only == true" in verify_family_if
    checkpoint_commit = next(step for step in aggregate["steps"] if step.get("name") == "Validate and commit cumulative family checkpoint")
    assert "if git diff --cached --quiet; then" in checkpoint_commit["run"]
    assert "already committed; continuing without an empty commit" in checkpoint_commit["run"]
    assert 'git commit -m "chore: checkpoint DeFi' in checkpoint_commit["run"]
    assert "checkpoint_manifest_" in verify_family["run"]
    assert "expected_pairs" in verify_family["run"]
    assert "families_completed" in verify_family["run"]
    assert aggregate["steps"].index(verify_family) < aggregate["steps"].index(next_family)


def test_case_checkpoints_round_trip_and_reject_wrong_family(tmp_path, monkeypatch):
    monkeypatch.setenv("DEFI_STATS_GIT_CHECKPOINT", "0")
    rows = [
        {"equation_id": "case-1", "arm": arm, "seed": 42}
        for arm in MODULE.ARMS
    ]
    run_config = {
        "niterations": 100, "populations": 20,
        "pysr_timeout_seconds": 300,
    }
    MODULE._persist_case_checkpoint(
        tmp_path, "case-1", 42, "4060", "A", "manifest-sha",
        run_config, rows,
    )
    restored = MODULE._load_case_checkpoint(
        tmp_path, "case-1", 42, "4060", "A", "manifest-sha",
        run_config,
    )
    assert len(restored) == len(rows)
    assert all(row["source_provenance"] == MODULE._source_provenance() for row in restored)
    with __import__("pytest").raises(ValueError, match="model configuration mismatch"):
        MODULE._load_case_checkpoint(
            tmp_path, "case-1", 42, "4060", "A", "manifest-sha",
            {"niterations": 200, "populations": 100, "pysr_timeout_seconds": 300},
        )
    try:
        MODULE._load_case_checkpoint(
            tmp_path, "case-1", 42, "4060", "B", "manifest-sha",
            run_config,
        )
    except ValueError as exc:
        assert "family" in str(exc)
    else:
        raise AssertionError("checkpoint family mismatch was accepted")



def test_expg_general_experiment_namespace_is_registered_without_replacing_legacy_ids():
    run_all = (ROOT / "run_all.sh").read_text(encoding="utf-8")
    for experiment_id in (
        "exp1_five", "expg_five",
        "exp1_hypatiax_stats_4060_seeds", "exp1_hypatiax_stats_8020_seeds",
        "expg_stats_4060_seeds", "expg_stats_8020_seeds",
    ):
        assert experiment_id in run_all
    five_block = run_all[run_all.index('run expg_five "'):run_all.index('run exp1_pca "')]
    assert "comparison_results/five/expg_five" in five_block
    assert "EXPERIMENT_LABEL='expg_five'" in five_block
    assert "comparison_results/stats" not in five_block


def test_five_system_output_label_defaults_to_legacy_and_supports_expg():
    source = (ROOT / "hypatiax/experiments/benchmarks/exp1_five_system.py").read_text(encoding="utf-8")
    assert 'os.environ.get("EXPERIMENT_LABEL", "exp1_five")' in source
    assert 'f"{_EXPERIMENT_LABEL}_results.json"' in source
    assert 'f"provenance_map_{_EXPERIMENT_LABEL}.json"' in source



def test_expg_stats_workflow_routes_to_comparison_results_stats_without_touching_legacy_root():
    import yaml

    workflow_path = ROOT / ".github/workflows/ci_runner_repro.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    trigger = workflow.get("on", workflow.get(True, {}))
    options = trigger["workflow_dispatch"]["inputs"]["experiment"]["options"]
    assert "expg_five" in options
    assert "expg_stats_4060_seeds" in options
    assert "expg_stats_8020_seeds" in options
    source = workflow_path.read_text(encoding="utf-8")
    assert "hypatiax/data/results/comparison_results/stats/${EXPERIMENT}" in source
    assert "expg_stats_4060_seeds" in source and "expg_stats_8020_seeds" in source
    assert '--experiment-id "${EXPERIMENT}"' in source


def test_stats_aggregate_accepts_namespace_id_but_keeps_legacy_default():
    source = (ROOT / "scripts/ci/aggregate_exp1_hypatiax_stats_defi.py").read_text(encoding="utf-8")
    assert 'ap.add_argument("--experiment-id",default=None' in source
    assert 'experiment_id = experiment_id or f"exp1_hypatiax_stats_{split}_seeds"' in source
    assert 'else f"{experiment_id}_manifest.json"' in source


def test_exp1_stats_use_v3c_catalogue_and_keep_matched_pca_split_logic():
    runner = (ROOT / "hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py").read_text(encoding="utf-8")
    aggregator = (ROOT / "scripts/ci/aggregate_exp1_hypatiax_stats_defi.py").read_text(encoding="utf-8")
    family_merger = (ROOT / "scripts/ci/merge_exp1_hypatiax_stats_defi_families.py").read_text(encoding="utf-8")
    canonical = "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py"

    assert canonical in runner
    assert canonical in aggregator
    assert canonical in family_merger
    assert "hypatiax_defi_benchmark_pca.py" not in runner
    assert "hypatiax_defi_benchmark_pca.py" not in aggregator
    assert "hypatiax_defi_benchmark_pca.py" not in family_merger

    # v3c supplies the catalogue and protocol matcher only. The matched runner
    # continues to own target-free PCA row splitting for both protocols.
    assert 'test_size = 0.6 if split == "4060" else 0.2' in runner
    assert "PCA(n_components=1, random_state=seed)" in runner
    assert "scores = pca.fit_transform(X).ravel()" in runner
    assert "def _split_indices(" in runner
    assert '"catalogue_source": "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py"' in runner
    assert '"catalogue_sha256":catalogue_sha256' in aggregator

    # Keep the canonical catalogue pinned to the full 74-case EXP1 registry.
    import ast
    catalogue_path = ROOT / canonical
    tree = ast.parse(catalogue_path.read_text(encoding="utf-8"))
    catalogue_fn = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_get_test_cases"
    )
    return_node = next(node for node in catalogue_fn.body if isinstance(node, ast.Return))
    catalogue_cases = ast.literal_eval(return_node.value)
    assert len(catalogue_cases) == 74
    assert len({case["name"] for case in catalogue_cases}) == 74
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "_match_defi_protocol_case"
        for node in tree.body
    )

def test_predict_expression_uses_bounded_exponential():
    from hypatiax.safe_formula import evaluate_expression

    predictions = MODULE._predict_expression(
        "exp(x)",
        np.asarray([[1000.0], [-1000.0]]),
        ["x"],
        evaluate_expression,
    )
    assert np.isfinite(predictions).all()
    assert predictions[0] == np.exp(500.0)


def test_discovered_candidate_uses_canonical_fit_space_replay():
    from types import SimpleNamespace

    seen = {}

    def replay(symbolic_engine, result, X, raw_feature_names, **kwargs):
        seen["symbolic_engine"] = symbolic_engine
        seen["raw_feature_names"] = raw_feature_names
        seen["kwargs"] = kwargs
        return np.asarray(X[:, 0] / X[:, 1]), {"status": "frozen_fit_transform_replay"}

    engine = SimpleNamespace(_predict_selected_fit_space_candidate=replay)
    symbolic_engine = object()
    hybrid = SimpleNamespace(symbolic_engine=symbolic_engine)
    result = {"fit_transform_state": {"ratio_pairs": [[0, 1]]}}
    X = np.asarray([[6.0, 2.0], [8.0, 4.0]])

    predictions = MODULE._predict_discovered_candidate(
        result, X, ["numerator", "denominator"], hybrid, engine, None
    )

    assert np.array_equal(predictions, np.asarray([3.0, 2.0]))
    assert seen["symbolic_engine"] is symbolic_engine
    assert seen["raw_feature_names"] == ["numerator", "denominator"]


def test_defi_stats_workflow_defaults_to_full_catalogue():
    import yaml

    workflow_path = ROOT / ".github/workflows/ci_runner_repro.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    trigger = workflow.get("on", workflow.get(True, {}))
    assert trigger["workflow_dispatch"]["inputs"]["defi_stats_full_run"]["default"] is True

def test_fit_space_replay_uses_safe_fallback_when_engine_method_is_missing():
    import importlib.util

    engine_path = ROOT / "hypatiax/tools/symbolic/hybrid_system_v50_2.py"
    spec = importlib.util.spec_from_file_location("defi_replay_test_engine", engine_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    candidate = {
        "fit_expression": "x^2 + 2*x + 1",
        "fit_variable_names": ["x"],
        "fit_transform_state": {
            "input_feature_count": 1,
            "x_scales": [2.0],
            "reciprocal_indices": [],
            "gm_pairs": [],
            "ratio_pairs": [],
            "feature_names": ["x"],
            "y_std": 3.0,
        },
    }
    raw = np.array([[2.0], [4.0], [6.0]])
    prediction, audit = module._predict_selected_fit_space_candidate(
        object(), candidate, raw, ["x"]
    )

    # x is divided by the frozen scale, the formula is evaluated safely,
    # and the frozen target scale is restored.
    assert np.allclose(prediction, [12.0, 27.0, 48.0])
    assert audit["status"] == "frozen_fit_transform_replay"


def test_fit_space_replay_keeps_nonfinite_predictions_as_failures():
    import importlib.util
    import pytest

    engine_path = ROOT / "hypatiax/tools/symbolic/hybrid_system_v50_2.py"
    spec = importlib.util.spec_from_file_location("defi_replay_nonfinite_test_engine", engine_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    candidate = {
        "fit_expression": "1 / (x - x)",
        "fit_variable_names": ["x"],
        "fit_transform_state": {
            "input_feature_count": 1,
            "x_scales": [1.0],
            "reciprocal_indices": [],
            "gm_pairs": [],
            "ratio_pairs": [],
            "feature_names": ["x"],
            "y_std": 1.0,
        },
    }
    with pytest.raises(FloatingPointError, match="predictions are invalid"):
        module._predict_selected_fit_space_candidate(
            object(), candidate, np.array([[1.0], [2.0]]), ["x"]
        )



def test_failed_case_checkpoint_recovery_preserves_only_finite_completed_arms():
    provenance = MODULE._source_provenance()
    good = {
        "status": "completed",
        "test_r2": 0.9,
        "test_mae": 0.1,
        "test_rmse": 0.2,
        "source_provenance": provenance,
    }
    failed = {
        "status": "failed",
        "test_r2": None,
        "test_mae": None,
        "test_rmse": None,
    }
    incomplete = {
        "status": "completed",
        "test_r2": 0.9,
        "test_mae": None,
        "test_rmse": 0.2,
    }
    assert MODULE._is_reusable_completed_arm_record(good, provenance)
    assert not MODULE._is_reusable_completed_arm_record(good)
    assert not MODULE._is_reusable_completed_arm_record(
        {**good, "source_provenance": {"source_identity_sha256": "stale"}},
        provenance,
    )
    assert not MODULE._is_reusable_completed_arm_record(
        {key: value for key, value in good.items() if key != "source_provenance"},
        provenance,
    )
    assert not MODULE._is_reusable_completed_arm_record(failed, provenance)
    assert not MODULE._is_reusable_completed_arm_record(incomplete, provenance)


def test_case_runner_retries_failed_arms_without_discarding_completed_results():
    source = RUNNER.read_text(encoding="utf-8")
    assert "all(_is_reusable_completed_arm_record(cached_by_arm.get(arm), source_provenance) for arm in ARMS)" in source
    assert "preserving completed checkpoint result" in source
    assert "recomputing only those arms" in source
    assert "refusing partial recovery" in source
    assert '"source_provenance": source_provenance' in source
    assert 'row.get("source_provenance") != source_provenance' in source
    assert '"source_file_sha256": hashes' in source
    assert "for field, value in hashes.items()" in source
