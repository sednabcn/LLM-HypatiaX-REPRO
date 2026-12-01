"""Tests for strict three-arm DeFi aggregation contracts."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PATH = ROOT / "scripts/ci/aggregate_exp1_hypatiax_stats_defi.py"
SPEC = importlib.util.spec_from_file_location("defi_stats_aggregate", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def _row(equation, arm, seed=42):
    return {
        "equation_id": equation, "arm": arm, "seed": seed,
        "status": "completed", "test_r2": 0.9,
        "llm_enabled": arm == "hypatia",
        "llm_called": arm == "hypatia",
        "equation_specific_candidate_shortcut": False,
        "dataset_hash": "data", "feature_hash": "x", "target_hash": "y",
        "train_index_hash": "tr", "validation_fit_index_hash": "fit",
        "validation_index_hash": "val", "test_index_hash": "te",
    }


def test_validator_accepts_complete_matched_arm_unit():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    errors, accepted = MODULE.validate(
        [{"seed": 42, "records": rows}], ["eq1"]
    )
    assert errors == []
    assert len(accepted) == 3


def test_validator_rejects_cross_arm_data_mismatch():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    rows[-1]["dataset_hash"] = "different"
    errors, _ = MODULE.validate([{"seed": 42, "records": rows}], ["eq1"])
    assert any("dataset_hash" in error for error in errors)


def test_validator_rejects_missing_arm_and_enabled_flag_drift():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS[:-1]]
    errors, _ = MODULE.validate([{"seed": 42, "records": rows}], ["eq1"])
    assert any("missing=" in error for error in errors)

    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    rows[0]["llm_enabled"] = True
    errors, _ = MODULE.validate([{"seed": 42, "records": rows}], ["eq1"])
    assert any("llm_enabled mismatch" in error for error in errors)


def test_cluster_inference_is_deterministic_and_uses_equation_families():
    groups = {
        "eq1": __import__("numpy").array([0.1, 0.2, 0.3]),
        "eq2": __import__("numpy").array([-0.1, 0.0, 0.1]),
        "eq3": __import__("numpy").array([0.2, 0.1, 0.2]),
    }
    a = MODULE.infer(groups, 17, 500, 1000)
    b = MODULE.infer(groups, 17, 500, 1000)
    assert a == b
    assert a["n_equation_families"] == 3
    assert a["n_pairs"] == 9
