"""Workflow and protocol contracts for the PCA-only Core-15 ablation ID."""

from pathlib import Path
import subprocess

import yaml


ROOT = Path(__file__).resolve().parents[3]


def test_exp1_ablation_pca_is_a_registered_single_seed_experiment():
    workflow_path = ROOT / ".github/workflows/ci_runner_repro.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)

    assert "- exp1_ablation_pca" in workflow_text
    assert "exp1_ablation_pca" in workflow["jobs"]["plan"]["steps"][0].get("run", "") or (
        "exp1_ablation_pca" in workflow_text
    )
    assert '"exp1_ablation_pca":  1' in workflow_text
    assert '"exp1_ablation_pca": ABLATION_DOMAINS' in workflow_text

    # The PCA variant reuses the audited Core-15 benchmark implementation,
    # but is rejected unless an explicit PCA protocol was selected.
    assert "exp1_ablation_pca)" in workflow_text
    assert 'SCRIPT="hypatiax/experiments/benchmarks/exp1_ablation.py"' in workflow_text
    assert "exp1_ablation_pca is PCA-only" in workflow_text
    assert "pca_8020|pca_4060" in workflow_text

    # It must preserve the configured search/time parameters rather than inherit
    # the old shortened random-run profile.
    worker_env = workflow["jobs"]["worker"]["env"]
    assert worker_env["PYSR_TIMEOUT"] == (
        "${{ needs.plan.outputs.exp_id == 'exp1_ablation' && '300' || '1100' }}"
    )
    assert worker_env["METHOD_TIMEOUT"] == (
        "${{ needs.plan.outputs.exp_id == 'exp1_ablation' && '300' || '900' }}"
    )
    assert worker_env["HYPATIA_MAX_RETRIES"] == (
        "${{ needs.plan.outputs.exp_id == 'exp1_ablation' && '1' || '3' }}"
    )
    assert worker_env["PYSR_POST_PROC_BUDGET"] == (
        "${{ needs.plan.outputs.exp_id == 'exp1_ablation' && '60' || '300' }}"
    )
    assert "needs.plan.outputs.exp_id == 'exp1_ablation_pca' && 'pca'" in (
        worker_env["EXP1_SPLIT_METHOD"]
    )
    assert "needs.plan.outputs.exp_id == 'exp1_ablation_pca'" in (
        worker_env["ABLATION_SUBDIR"]
    )
    assert "needs.plan.outputs.exp_id == 'exp1_ablation_pca'" in (
        worker_env["EXP1_ABLATION_SEED_IN_DIR"]
    )


def test_exp1_ablation_pca_uses_pca_split_implementation_and_isolated_outputs():
    benchmark = (
        ROOT / "hypatiax/experiments/benchmarks/exp1_ablation.py"
    ).read_text(encoding="utf-8")
    runner = (ROOT / "run_all.sh").read_text(encoding="utf-8")
    result_map = (ROOT / ".github/scripts/result_subdir_map.py").read_text(
        encoding="utf-8"
    )

    assert "pca_directed_split" in benchmark
    assert 'EXP1_SPLIT_METHOD = os.environ.get("EXP1_SPLIT_METHOD", "random")' in benchmark
    assert "def _exp1_ablation_pca_step() {" in runner
    assert "requires EXP1_SPLIT_METHOD=pca" in runner
    assert 'run exp1_ablation_pca "' in runner
    assert '"exp1_ablation_pca":   "ablation/exp1_ablation_pca"' in result_map

    checked = subprocess.run(
        ["bash", "-n", str(ROOT / "run_all.sh")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert checked.returncode == 0, checked.stderr
