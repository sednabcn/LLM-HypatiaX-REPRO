from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PLANNER = ROOT / ".github" / "scripts" / "compute_pending_task_matrix.py"


def test_coulomb_diagnostic_planner_is_one_fixed_task(tmp_path):
    output = tmp_path / "github_output.txt"
    env = os.environ.copy()
    env.update({
        "EXP": "exp2_v502_coulomb_diagnostic",
        "N_SHARDS": "1",
        "OVERRIDE": "",
        "EFFECTIVE_SEEDS": "42",
        "NOISE_LEVELS": "",
        "GITHUB_OUTPUT": str(output),
    })
    result = subprocess.run(
        [sys.executable, str(PLANNER)],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    emitted = output.read_text(encoding="utf-8")
    assert "coulomb_q1" in emitted


def test_coulomb_diagnostic_rejects_task_override(tmp_path):
    output = tmp_path / "github_output.txt"
    env = os.environ.copy()
    env.update({
        "EXP": "exp2_v502_coulomb_diagnostic",
        "N_SHARDS": "1",
        "OVERRIDE": "capacitor_energy_joint",
        "EFFECTIVE_SEEDS": "42",
        "NOISE_LEVELS": "",
        "GITHUB_OUTPUT": str(output),
    })
    result = subprocess.run(
        [sys.executable, str(PLANNER)],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert "task_ids_override is not allowed" in result.stderr


def test_coulomb_candidate_trace_preserves_training_fold_evidence():
    sys.path.insert(0, str(ROOT / "scripts" / "ci"))
    from run_exp2_hybrid_discovery_v502_coulomb_diagnostic import _candidate_trace

    metadata = {
        "discovery_report": {
            "status": "provisional",
            "selected_candidate_id": "candidate-1",
            "pareto_candidate_ids": ["candidate-1"],
            "provenance": {
                "candidate_quality_gate": {"passed": False},
                "far_test_data_used_for_selection": False,
            },
            "candidates": [{
                "candidate_id": "candidate-1",
                "expression": "q1*q2/r**2",
                "source": "pysr",
                "eligible": True,
                "rejection_reasons": [],
                "metrics": {
                    "training_validation": {
                        "fold_metrics": [
                            {"fold": 0, "normalized_rmse": 0.8},
                            {"fold": 1, "normalized_rmse": 0.9},
                            {"fold": 2, "normalized_rmse": 1.1},
                        ],
                        "mean_normalized_rmse": 0.9333333333,
                        "worst_normalized_rmse": 1.1,
                    }
                },
            }],
        },
        "discovery_candidate_generation": {"generated": 4},
        "candidate_source_counts": {"pysr": 1},
        "training_only_search_selection": {
            "status": "selected",
            "selected_strategy": "baseline",
            "ranked_strategies": [{
                "strategy_name": "baseline",
                "score": 0.9,
                "validation": {"fold_searches": [{"fold": 0, "score": 0.9}]},
            }],
        },
    }
    trace = _candidate_trace(metadata)
    assert trace["candidate_count"] == 1
    assert trace["selected_candidate_id"] == "candidate-1"
    assert trace["candidates"][0]["expression"] == "q1*q2/r**2"
    assert len(trace["candidates"][0]["fold_metrics"]) == 3
    assert trace["far_test_data_used_for_selection"] is False
