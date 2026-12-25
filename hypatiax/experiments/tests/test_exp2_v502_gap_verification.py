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
    for entry in (str(ROOT), str(RUNNER.parent)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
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
    assert all(case["expected_route_family"] == "not_predeclared" for case in module.CASES)


def test_gap_manifest_contains_baseline_far_target_fingerprints():
    module = _load_gap_module()
    expected_far_r2 = {
        "capacitor_energy_joint": 0.32444672040181477,
        "stefan_boltzmann_T": 0.9043907637436875,
        "coulomb_q1": 0.983736700771775,
    }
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
        assert baseline["training_replay_verified"] is True
        assert baseline["training_replay_r2"] == pytest.approx(baseline["training_r2"])
        expected_gap = {
            "capacitor_energy_joint": 0.6734132802812052,
            "stefan_boltzmann_T": 0.0929928401672857,
            "coulomb_q1": 0.0100833101937591,
        }[case["id"]]
        assert baseline["training_replay_r2"] - baseline["far_r2"] == pytest.approx(expected_gap)
        assert baseline["far_r2"] == pytest.approx(expected_far_r2[case["id"]])



def _forward_fold_metadata():
    strategy_names = ("baseline", "lower_parsimony", "higher_parsimony")
    ranked = []
    for name in strategy_names:
        ranked.append({
            "strategy_name": name,
            "validation": {
                "fold_searches": [
                    {
                        "fold": fold,
                        "fit_rows": fit_rows,
                        "validation_rows": 32,
                        "fit_scope": "fold_fitting_rows_only",
                    }
                    for fold, fit_rows in enumerate((64, 96, 128))
                ]
            },
        })
    return {
        "training_only_search_selection": {
            "status": "selected",
            "selected_strategy": "baseline",
            "ranked_strategies": ranked,
        },
        "discovery_report": {
            "selected_candidate_id": "candidate-1",
            "candidates": [{
                "candidate_id": "candidate-1",
                "metrics": {
                    "training_validation": {
                        "fold_metrics": [
                            {"fold": 0, "validation_size": 32},
                            {"fold": 1, "validation_size": 32},
                            {"fold": 2, "validation_size": 32},
                        ]
                    }
                },
            }],
        },
    }


def test_forward_fold_audit_requires_prefix_search_and_candidate_windows():
    module = _load_gap_module()
    audit = module._forward_fold_audit(_forward_fold_metadata())
    assert audit["forward_fold_contract_verified"] is True
    assert audit["search_strategy_forward_fold_contract_verified"] is True
    assert audit["candidate_training_fold_contract_verified"] is True
    assert audit["selected_search_strategy"] == "baseline"


def test_forward_fold_audit_can_verify_selected_strategy_when_alternatives_are_rejected():
    module = _load_gap_module()
    metadata = _forward_fold_metadata()
    ranked = metadata["training_only_search_selection"]["ranked_strategies"]
    metadata["training_only_search_selection"]["ranked_strategies"] = [
        item for item in ranked if item["strategy_name"] == "baseline"
    ]
    audit = module._forward_fold_audit(metadata)
    assert audit["selected_search_strategy"] == "baseline"
    assert audit["search_strategy_forward_fold_contract_verified"] is True
    assert audit["candidate_training_fold_contract_verified"] is True
    assert audit["forward_fold_contract_verified"] is True


def test_forward_fold_audit_rejects_randomized_fit_rows_or_missing_candidate_fold():
    module = _load_gap_module()
    metadata = _forward_fold_metadata()
    metadata["training_only_search_selection"]["ranked_strategies"][0]["validation"]["fold_searches"][0]["fit_rows"] = 128
    audit = module._forward_fold_audit(metadata)
    assert audit["search_strategy_forward_fold_contract_verified"] is False
    assert audit["forward_fold_contract_verified"] is False

    metadata = _forward_fold_metadata()
    metadata["discovery_report"]["candidates"][0]["metrics"]["training_validation"]["fold_metrics"].pop()
    audit = module._forward_fold_audit(metadata)
    assert audit["candidate_training_fold_contract_verified"] is False
    assert audit["forward_fold_contract_verified"] is False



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



def test_gap_workflow_is_artifact_only_and_disables_checkpoint_reuse():
    workflow = (ROOT / ".github" / "workflows" / "ci_runner_repro.yml").read_text()
    assert "exp2_v502_gap_verify" in workflow
    assert "run_exp2_hybrid_discovery_v502_gap_verification.py" in workflow
    assert "actions/upload-artifact@v4.3.6" in workflow

    lines = workflow.splitlines()
    commit_line = next(i for i, line in enumerate(lines) if "- name: Commit and push shard results to repo" in line)
    commit_if = lines[commit_line + 1]
    verify_line = next(i for i, line in enumerate(lines) if "- name: Verify results committed to repo" in line)
    verify_if = lines[verify_line + 1]
    assert "needs.plan.outputs.exp_id != 'exp2_v502_gap_verify'" in commit_if
    assert "needs.plan.outputs.exp_id != 'exp2_v502_gap_verify'" in verify_if

    restore_plan = next(i for i, line in enumerate(lines) if "- name: Restore shared checkpoint (plan)" in line)
    restore_worker = next(i for i, line in enumerate(lines) if "- name: Restore shard checkpoint" in line)
    assert "github.event.inputs.experiment != 'exp2_v502_gap_verify'" in lines[restore_plan + 2]
    assert "github.event.inputs.experiment != 'exp2_v502_gap_verify'" in lines[restore_worker + 2]

    save_plan = next(i for i, line in enumerate(lines) if "- name: Save plan checkpoint cache" in line)
    save_worker = next(i for i, line in enumerate(lines) if "- name: Persist shard checkpoint to cache" in line)
    assert "github.event.inputs.experiment != 'exp2_v502_gap_verify'" in lines[save_plan + 1]
    assert "github.event.inputs.experiment != 'exp2_v502_gap_verify'" in lines[save_worker + 1]




def test_method_failure_is_preserved_without_a_far_r2_delta(tmp_path, monkeypatch):
    from types import SimpleNamespace

    module = _load_gap_module()
    case = module.CASES[0]
    case_dir = tmp_path / case["id"]
    case_dir.mkdir()
    protocol = {
        "tests": [{
            "domain": case["domain"],
            "description": f"{case['match']} [extrap:{case['expected_direction']}]",
            "results": {
                module.METHOD_NAME: {
                    "success": False,
                    "error": "TRAINING_ACCEPTANCE_FAILED",
                    "r2": None,
                    "metadata": {},
                }
            },
            "extrap_train_frac": 0.8,
            "extrap_multiplier": 2.0,
            "extrap_n_train": 160,
            "extrap_n_test": 40,
            "extrap_x_train_max": case["baseline"]["x_train_max"],
            "extrap_far_ceiling": case["baseline"]["far_ceiling"],
        }]
    }
    (case_dir / "protocol.json").write_text(json.dumps(protocol))
    monkeypatch.setattr(
        module, "run_case",
        lambda case, args, root: {"protocol_file": "protocol.json"},
    )

    outcome = module._audit_case(case, SimpleNamespace(), tmp_path)
    assert outcome["case_status"] == "method_failure"
    assert outcome["comparison"]["comparable"] is False
    assert outcome["comparison"]["target_vector_matches_baseline"] is None
    assert outcome["comparison"]["split_contract_matches"] is True
    assert outcome["split_metadata"]["n_train"] == 160
    assert outcome["split_metadata"]["n_far"] == 40
    assert outcome["comparison"]["far_r2_delta_vs_baseline"] is None


def test_nonfinite_far_predictions_are_score_unavailable_not_harness_errors(tmp_path, monkeypatch):
    from types import SimpleNamespace

    module = _load_gap_module()
    case = module.CASES[0]
    case_dir = tmp_path / case["id"]
    case_dir.mkdir()
    y_true = np.linspace(1.0, 2.0, 40).tolist()
    y_pred = y_true.copy()
    y_pred[0] = None
    protocol = {
        "tests": [{
            "domain": case["domain"],
            "description": f"{case['match']} [extrap:{case['expected_direction']}]",
            "results": {
                module.METHOD_NAME: {
                    "success": True,
                    "r2": 0.99,
                    "metadata": {},
                }
            },
            "extrap_prediction_audit": {
                module.METHOD_NAME: {
                    "verification_status": "recomputed_from_aligned_far_predictions",
                    "y_true": y_true,
                    "y_pred": y_pred,
                }
            },
        }]
    }
    (case_dir / "protocol.json").write_text(json.dumps(protocol))
    monkeypatch.setattr(
        module, "run_case",
        lambda case, args, root: {"protocol_file": "protocol.json"},
    )

    outcome = module._audit_case(case, SimpleNamespace(), tmp_path)
    assert outcome["case_status"] == "score_unavailable"
    assert "non-finite" in outcome["audit_reason"]
    assert outcome["comparison"]["far_r2_delta_vs_baseline"] is None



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


def test_capacitor_tree_smoke_planner_is_exactly_one_fixed_case(tmp_path):
    output = tmp_path / "github_output.txt"
    env = os.environ.copy()
    env.update({
        "EXP": "exp2_v502_capacitor_tree_smoke",
        "N_SHARDS": "1",
        "OVERRIDE": "",
        "EFFECTIVE_SEEDS": "42",
        "NOISE_LEVELS": "",
        "GITHUB_OUTPUT": str(output),
    })
    result = subprocess.run(
        [sys.executable, str(PLANNER)],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    fields = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert json.loads(fields["all_pending"]) == ["capacitor_energy_joint"]
    matrix = json.loads(fields["shard_matrix"])
    assert len(matrix) == 1
    assert json.loads(matrix[0]["ids"]) == ["capacitor_energy_joint"]


def test_capacitor_tree_smoke_planner_rejects_task_override(tmp_path):
    output = tmp_path / "github_output.txt"
    env = os.environ.copy()
    env.update({
        "EXP": "exp2_v502_capacitor_tree_smoke",
        "N_SHARDS": "1",
        "OVERRIDE": "capacitor_energy_joint extra_case",
        "EFFECTIVE_SEEDS": "42",
        "NOISE_LEVELS": "",
        "GITHUB_OUTPUT": str(output),
    })
    result = subprocess.run(
        [sys.executable, str(PLANNER)],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert "task_ids_override is not allowed" in result.stderr
    assert not output.exists()


def test_capacitor_tree_smoke_is_artifact_only_and_scopes_composition():
    workflow = (ROOT / ".github" / "workflows" / "ci_runner_repro.yml").read_text()
    benchmark = (ROOT / "hypatiax" / "experiments" / "benchmarks" / "run_comparative_suite_benchmark_v2.py").read_text()
    assert "exp2_v502_capacitor_tree_smoke" in workflow
    assert "run_exp2_hybrid_discovery_v502_capacitor_tree_smoke.py" in workflow
    assert "github.event.inputs.experiment != 'exp2_v502_capacitor_tree_smoke'" in workflow
    assert "needs.plan.outputs.exp_id != 'exp2_v502_capacitor_tree_smoke'" in workflow
    assert "from hypatiax.experiments.benchmarks.exp2_tree_composition_config import fold_subtree_composition_enabled" in benchmark
    assert '"compose_fold_subtrees": fold_subtree_composition_enabled()' in benchmark
    assert "HYPATIAX_ENABLE_FOLD_SUBTREE_COMPOSITION" in workflow
    assert "github.event.inputs.experiment == 'exp2_v502_capacitor_tree_smoke'" in workflow
    assert '"minimum_subtree_recurrence": 2' in benchmark
    assert '"max_composed_candidates": 24' in benchmark



def test_json_safe_converts_numpy_boolean_scalars_for_console_summary():
    module = _load_gap_module()
    payload = {
        "closed": np.bool_(True),
        "nested": [np.bool_(False), np.int64(3), np.float64(1.25)],
    }
    safe = module._json_safe(payload)
    assert safe == {"closed": True, "nested": [False, 3, 1.25]}
    assert json.loads(json.dumps(safe, allow_nan=False)) == safe



@pytest.mark.parametrize(
    "status",
    ["frozen_fit_transform_replay", "identity_raw_space_replay"],
)
def test_training_replay_evidence_accepts_supported_predictor_contracts(status):
    module = _load_gap_module()
    evidence = module._training_replay_evidence(
        {
            "symbolic_predictor_audit": {
                "status": status,
                "training_replay_verified": True,
                "training_replay_r2": 1.0,
            }
        },
        1.0,
    )
    assert evidence["training_replay_verified"] is True
    assert evidence["training_r2_report_matches_replay"] is True
    assert evidence["training_replay_r2"] == pytest.approx(1.0)


def test_training_replay_evidence_rejects_unclassified_or_unverified_contract():
    module = _load_gap_module()
    evidence = module._training_replay_evidence(
        {
            "symbolic_predictor_audit": {
                "status": "route_unclassified",
                "training_replay_verified": True,
                "training_replay_r2": 1.0,
            }
        },
        1.0,
    )
    assert evidence["training_replay_verified"] is False

    evidence = module._training_replay_evidence(
        {
            "symbolic_predictor_audit": {
                "status": "identity_raw_space_replay",
                "training_replay_verified": False,
                "training_replay_r2": 1.0,
            }
        },
        1.0,
    )
    assert evidence["training_replay_verified"] is False

