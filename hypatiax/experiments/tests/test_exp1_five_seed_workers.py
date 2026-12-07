"""Regression tests for isolated five-seed Core-15 workers."""
from __future__ import annotations

from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[3]


def test_exp1_five_is_planned_as_one_full_suite_worker_per_seed():
    workflow_path = ROOT / ".github/workflows/ci_runner_repro.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    planner = next(
        step["run"] for step in workflow["jobs"]["plan"]["steps"]
        if step.get("id") == "split"
    )
    assert '"exp1_five":          5' in planner
    assert '"exp1_five":         [f"seed{s}" for s in SEEDS]' in planner
    assert 'if EXP in ("exp1-provenance", "exp1_ablation_seeds", "exp1_five")' in planner
    assert 'required_seeds = ["42", "99", "123", "777", "2024"]' in planner

    meta = next(
        step["run"] for step in workflow["jobs"]["plan"]["steps"]
        if step.get("id") == "meta"
    )
    assert 'DEFAULT_SEEDS="${SEEDS_IN:-42,99,123,777,2024}"' in meta


def test_exp1_five_workers_set_seed_and_isolate_all_outputs():
    workflow_path = ROOT / ".github/workflows/ci_runner_repro.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    worker = workflow["jobs"]["worker"]
    assert worker["strategy"]["fail-fast"] is False
    assert "matrix.seed || needs.plan.outputs.ablation_seed" in worker["env"]["PYSR_SEED"]

    run_step = next(
        step for step in worker["steps"]
        if step.get("name") == "Run experiment tasks"
    )["run"]
    assert 'EXP1_FIVE_SEED_SUBDIR="${_SEED_OUT}"' in run_step
    assert 'EXPERIMENT_LABEL="exp1_five_seed${SHARD_SEEDS}"' in run_step
    assert 'N_SHARDS="1"' in run_step
    assert 'NN_SEED="${SHARD_SEEDS}"' in run_step
    assert 'run-${GITHUB_RUN_ID}-attempt-${GITHUB_RUN_ATTEMPT}/seed${SHARD_SEEDS}' in run_step

    verify = next(
        step for step in worker["steps"]
        if step.get("name") == "Verify exp1_five seed output and provenance"
    )
    assert "15 Core-15 equations" in verify["run"]
    assert "workflow_run_id" in verify["run"]
    assert "output_sha256" in verify["run"]

    commit_step = next(
        step for step in worker["steps"]
        if step.get("name") == "Commit and push shard results to repo"
    )
    assert "run-${GITHUB_RUN_ID}-attempt-${GITHUB_RUN_ATTEMPT}/seed${PYSR_SEED}" in commit_step["run"]


def test_exp1_five_script_normalizes_arrays_and_records_provenance_hashes():
    source = (
        ROOT / "hypatiax/experiments/benchmarks/exp1_five_system.py"
    ).read_text(encoding="utf-8")
    assert "X_test = np.asarray(X_test, dtype=np.float64)" in source
    assert "y_test = np.asarray(y_test, dtype=np.float64).reshape(-1)" in source
    assert '"random_seed":   task_seed' in source
    assert '"workflow_run_id": os.environ.get("GITHUB_RUN_ID")' in source
    assert '"output_sha256": _output_hashes' in source


def test_hybrid_all_domains_residual_network_has_nn_alias_in_runner_scope():
    source = (
        ROOT / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    ).read_text(encoding="utf-8")
    assert "from torch import nn  # used by HybridAllDomainsMethod._nn_residual_fit" in source
    assert "nn = None" in source


def test_run_all_routes_seed_label_and_directory_without_touching_legacy_default():
    source = (ROOT / "run_all.sh").read_text(encoding="utf-8")
    block = source[source.index('run exp1_five "'):source.index('run expg_five "')]
    assert "${EXP1_FIVE_SEED_SUBDIR:-five_systems/exp1_five}" in block
    assert "${EXPERIMENT_LABEL:-exp1_five}" in block
    assert "five_systems/exp1_five" in block


def test_exp1_five_provenance_ignores_only_generated_worker_checkpoints():
    import ast

    source_path = ROOT / "hypatiax/experiments/benchmarks/exp1_five_system.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    helper = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_is_worker_checkpoint_status"
    )
    namespace = {}
    exec(compile(ast.Module(body=[helper], type_ignores=[]), str(source_path), "exec"), namespace)
    is_worker_checkpoint = namespace["_is_worker_checkpoint_status"]

    assert is_worker_checkpoint("?? checkpoint_worker_shard0.json")
    assert is_worker_checkpoint("?? checkpoint_worker_shard12.json")
    assert not is_worker_checkpoint("?? checkpoint_worker_shardX.json")
    assert not is_worker_checkpoint("?? checkpoint_worker_shard0.py")
    assert not is_worker_checkpoint(" M checkpoint_worker_shard0.json")
    assert not is_worker_checkpoint("?? hypatiax/new_source.py")
