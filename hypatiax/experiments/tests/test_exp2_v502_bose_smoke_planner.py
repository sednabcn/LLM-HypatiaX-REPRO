"""Planner contracts for the fixed single-case Bose-Einstein diagnostic."""
from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
PLANNER = ROOT / ".github" / "scripts" / "compute_pending_task_matrix.py"

def _run(tmp_path: Path, override: str = "") -> subprocess.CompletedProcess[str]:
    output = tmp_path / "github_output.txt"
    env = os.environ.copy()
    env.update({"EXP": "exp2_v502_bose_smoke", "N_SHARDS": "1", "OVERRIDE": override,
                "EFFECTIVE_SEEDS": "42", "NOISE_LEVELS": "", "GITHUB_OUTPUT": str(output)})
    return subprocess.run([sys.executable, str(PLANNER)], cwd=tmp_path, env=env,
                          text=True, capture_output=True, check=False)

def test_bose_smoke_planner_emits_only_fixed_bose_frequency_case(tmp_path):
    result = _run(tmp_path)
    assert result.returncode == 0, result.stderr
    fields = dict(line.split("=", 1) for line in (tmp_path / "github_output.txt").read_text().splitlines())
    assert json.loads(fields["all_pending"]) == ["bose_einstein_f"]
    matrix = json.loads(fields["shard_matrix"])
    assert len(matrix) == 1
    assert json.loads(matrix[0]["ids"]) == ["bose_einstein_f"]
    assert json.loads(matrix[0]["run_ids"]) == ["exp2_v502_bose_smoke-0"]

def test_bose_smoke_planner_rejects_task_override(tmp_path):
    result = _run(tmp_path, override="bose_einstein_f photon_energy_f")
    assert result.returncode != 0
    assert "task_ids_override is not allowed" in result.stderr
    assert not (tmp_path / "github_output.txt").exists()
