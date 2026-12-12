"""Regression tests for exp1_ablation's explicit multi-seed contract."""

from pathlib import Path
import subprocess

import yaml


def test_exp1_ablation_allows_requested_seed_without_weakening_other_protocols():
    repo_root = Path(__file__).resolve().parents[3]
    run_all = (repo_root / "run_all.sh").read_text(encoding="utf-8")
    workflow = (repo_root / ".github/workflows/ci_runner_repro.yml").read_text(
        encoding="utf-8"
    )

    # The runner marks exp1_ablation workers and supplies the selected seed.
    assert 'EXP1_ABLATION_SEED_IN_DIR: "1"' in workflow
    assert '[[ "${EXP1_ABLATION_SEED_IN_DIR:-0}" == "1" || -n "${ABLATION_SUBDIR:-}" ]]' in run_all

    # Only ablation runs bypass the fixed YAML default-seed check.
    assert 'check_protocol_override PYSR_SEED "$_CFG_PYSR_SEED"' in run_all
    assert 'check_protocol_override HYPATIAX_ENGINE_SEED "$_CFG_PYSR_SEED"' in run_all
    assert 'export HYPATIAX_ENGINE_SEED="$PYSR_SEED"' in run_all
    assert 'export PYSR_SEED="$_CFG_PYSR_SEED"' in run_all

    # Seed 42 remains the default; supplied numeric seeds are preserved and
    # malformed seeds or inconsistent engine seeds are rejected.
    assert 'export PYSR_SEED="${PYSR_SEED:-42}"' in run_all
    assert 'PYSR_SEED:-' in run_all
    assert 'must match exp1_ablation PYSR_SEED' in run_all

    checked = subprocess.run(
        ["bash", "-n", str(repo_root / "run_all.sh")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert checked.returncode == 0, checked.stderr



def test_seed_override_bypass_is_scoped_to_seeded_core15_experiments():
    repo_root = Path(__file__).resolve().parents[3]
    workflow = yaml.safe_load(
        (repo_root / ".github/workflows/ci_runner_repro.yml").read_text(encoding="utf-8")
    )
    worker_env = workflow["jobs"]["worker"]["env"]
    assert worker_env["EXP1_ABLATION_SEED_IN_DIR"] == (
        "${{ (needs.plan.outputs.exp_id == 'exp1_ablation' || "
        "needs.plan.outputs.exp_id == 'exp1_ablation_pca' || "
        "needs.plan.outputs.exp_id == 'exp1_ablation_seeds' || "
        "needs.plan.outputs.exp_id == 'exp1_five' || "
        "needs.plan.outputs.exp_id == 'exp1_ablation_matrix_pysr_only' || "
        "needs.plan.outputs.exp_id == 'exp1_ablation_matrix_hypatia_nollm' || "
        "needs.plan.outputs.exp_id == 'exp1_ablation_matrix_hypatia') && '1' || '0' }}"
    )

    run_all = (repo_root / "run_all.sh").read_text(encoding="utf-8")
    assert 'if [[ "${EXP1_ABLATION_SEED_IN_DIR:-0}" == "1" || -n "${ABLATION_SUBDIR:-}" ]]; then' in run_all

    # The workflow must populate ABLATION_SUBDIR only for seed-varying Core-15 runs.
    workflow_text = (repo_root / ".github/workflows/ci_runner_repro.yml").read_text(encoding="utf-8")
    assert "needs.plan.outputs.exp_id == 'exp1_ablation'" in workflow_text
    assert "needs.plan.outputs.exp_id == 'exp1_ablation_pca'" in workflow_text
    assert "needs.plan.outputs.exp_id == 'exp1_ablation_seeds'" in workflow_text
    assert "needs.plan.outputs.exp_id == 'exp1_five'" in workflow_text



def test_exp1_ablation_seeds_dispatches_five_isolated_single_seed_runs():
    repo_root = Path(__file__).resolve().parents[3]
    workflow = yaml.safe_load(
        (repo_root / ".github/workflows/ci_runner_repro.yml").read_text(encoding="utf-8")
    )
    dispatcher = workflow["jobs"]["dispatch_exp1_ablation_multi_seed"]
    script = next(
        step["run"] for step in dispatcher["steps"]
        if step.get("id") == "dispatch"
    )
    assert 'CANONICAL_SEEDS="42,99,123,777,2024"' in script
    assert 'for SEED in "${SEEDS[@]}"; do' in script
    assert "-f experiment=exp1_ablation" in script
    assert '-f seeds="${SEED}"' in script
    # Each dispatched seed is one worker running the complete Core-15 equation set.
    assert "-f n_shards=1" in script
    assert "-f resume=false" in script
    assert "gather-only recovery" in script
