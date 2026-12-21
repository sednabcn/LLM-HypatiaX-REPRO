"""End-to-end planner contracts for the fixed v50.2 closure task set."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PLANNER = ROOT / ".github" / "scripts" / "compute_pending_task_matrix.py"
EXPECTED = [
    "photon_energy_f",
    "photon_energy_joint",
    "rabi_frequency_B",
    "rabi_frequency_joint",
    "bose_einstein_f",
    "snell_law_n2",
]


def _run_planner(tmp_path: Path, override: str = "") -> subprocess.CompletedProcess[str]:
    output = tmp_path / "github_output.txt"
    env = os.environ.copy()
    env.update(
        {
            "EXP": "exp2_v502_closure",
            "N_SHARDS": "1",
            "OVERRIDE": override,
            "EFFECTIVE_SEEDS": "42",
            "NOISE_LEVELS": "",
            "GITHUB_OUTPUT": str(output),
        }
    )
    return subprocess.run(
        [sys.executable, str(PLANNER)],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_v502_closure_planner_emits_exact_six_tasks_in_one_shard(tmp_path):
    result = _run_planner(tmp_path)
    assert result.returncode == 0, result.stderr
    output = (tmp_path / "github_output.txt").read_text()
    fields = dict(line.split("=", 1) for line in output.splitlines())
    assert json.loads(fields["all_pending"]) == EXPECTED
    matrix = json.loads(fields["shard_matrix"])
    assert len(matrix) == 1
    assert json.loads(matrix[0]["ids"]) == EXPECTED
    assert json.loads(matrix[0]["run_ids"]) == [
        f"exp2_v502_closure-{i}" for i in range(6)
    ]


def test_v502_closure_planner_rejects_task_override_expansion(tmp_path):
    result = _run_planner(tmp_path, override="photon_energy_f extra_case")
    assert result.returncode != 0
    assert "task_ids_override is not allowed" in result.stderr
    assert not (tmp_path / "github_output.txt").exists()
