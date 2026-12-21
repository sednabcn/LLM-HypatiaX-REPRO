"""Fixed-manifest, baseline-comparability, and planner tests for the Exp2 gap diagnostic."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
PLANNER = ROOT / ".github" / "scripts" / "compute_pending_task_matrix.py"
RUNNER = ROOT / "scripts" / "ci" / "run_exp2_hybrid_discovery_v502_gap_verification.py"


def _load_gap_module():
    script_dir = str(RUNNER.parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    spec = importlib.util.spec_from_file_location("exp2_v502_gap_verification", RUNNER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_planner(tmp_path: Path, override: str = "") -> subprocess.CompletedProcess[str]:
    output = tmp_path / "github_output.txt"
    env = os.environ.copy()
    env.update({
        "EXP": "exp2_v502_gap_verify",
        "N_SHARDS": "1",
        "OVERRIDE": override,
        "EFFECTIVE_SEEDS": "42",
        "NOISE_LEVELS": "",
        "GITHUB_OUTPUT": str(output),
    })
    return subprocess.run(
        [sys.executable, str(PLANNER)],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_gap_manifest_matches_exact_three_historical_equation_directions():
    module = _load_gap_module()
    module.validate_manifest()
    assert [case["id"] for case in module.CASES] == [
        "capacitor_energy_joint",
        "stefan_boltzmann_T",
        "coulomb_q1",
    ]
    assert [case["equation_id"] for case in module.CASES] == [
        "II_11_28_capacitor",
        "FEY_THERMO_SB",
        "I.12.2",
    ]
    assert [case["feature_index"] for case in module.CASES] == [
        "joint", "1", "0"
    ]


def test_gap_manifest_contains_baseline_far_target_fingerprints():
    module = _load_gap_module()
    for case in module.CASES:
        baseline = case["baseline"]
        assert baseline["run_id"] == "50634657642"
        assert baseline["n_train"] == 160
        assert baseline["n_far"] == 40
        assert len(baseline["far_y_true_sha256"]) == 64
        assert baseline["train_fraction"] == 0.8
        assert baseline["multiplier"] == 2.0
        assert np.isfinite(baseline["x_train_max"])
        assert np.isfinite(baseline["far_ceiling"])


def test_gap_float64_digest_is_deterministic_and_rejects_nonfinite_values():
    module = _load_gap_module()
    values = np.array([1.0, 2.5, -3.0], dtype=np.float64)
    assert module._sha256_float64(values) == module._sha256_float64(values.tolist())
    with pytest.raises(ValueError, match="non-finite"):
        module._sha256_float64([1.0, float("nan")])


def test_gap_runner_rejects_unregistered_seed_before_creating_output(tmp_path):
    output = tmp_path / "out"
    result = subprocess.run(
        [sys.executable, str(RUNNER), "--output-root", str(output), "--seed", "43"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert "fixed to samples=200 and seed=42" in result.stderr
    assert not output.exists()


def test_gap_runner_rejects_nonregistered_sample_count_before_creating_output(tmp_path):
    output = tmp_path / "out"
    result = subprocess.run(
        [sys.executable, str(RUNNER), "--output-root", str(output), "--samples", "199"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert "fixed to samples=200 and seed=42" in result.stderr
    assert not output.exists()


def test_gap_planner_emits_exact_three_tasks_in_one_shard(tmp_path):
    result = _run_planner(tmp_path)
    assert result.returncode == 0, result.stderr
    fields = dict(
        line.split("=", 1)
        for line in (tmp_path / "github_output.txt").read_text().splitlines()
    )
    expected = ["capacitor_energy_joint", "stefan_boltzmann_T", "coulomb_q1"]
    assert json.loads(fields["all_pending"]) == expected
    matrix = json.loads(fields["shard_matrix"])
    assert len(matrix) == 1
    assert json.loads(matrix[0]["ids"]) == expected
    assert json.loads(matrix[0]["run_ids"]) == [
        "exp2_v502_gap_verify-0",
        "exp2_v502_gap_verify-1",
        "exp2_v502_gap_verify-2",
    ]


def test_gap_planner_rejects_task_override_expansion(tmp_path):
    result = _run_planner(tmp_path, override="capacitor_energy_joint extra_case")
    assert result.returncode != 0
    assert "task_ids_override is not allowed" in result.stderr
    assert not (tmp_path / "github_output.txt").exists()
