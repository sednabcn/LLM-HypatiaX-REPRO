from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

CI_DIR = Path(__file__).resolve().parents[1] / "scripts" / "ci"
sys.path.insert(0, str(CI_DIR))
import audit_exp2_v502_gap_artifact as audit


def _protocol(case_id: str, y: list[float], pred: list[float]) -> dict:
    cfg = audit.CASES[case_id]
    folds = [{"fold": i, "fit_rows": 64 + 32*i, "validation_rows": 32,
              "fit_scope": "fold_fitting_rows_only"} for i in range(3)]
    candidate_folds = [{"fold": i, "validation_size": 32} for i in range(3)]
    yy, pp = np.asarray(y), np.asarray(pred)
    r2 = float(1 - np.sum((yy-pp)**2) / np.sum((yy-yy.mean())**2))
    return {
        "run_metadata": {"git_sha": "2dd5fd39c95fb5613facbf545f020bd025973e93"},
        "tests": [{
            "domain": cfg["domain"], "description": f"test [extrap:{cfg['direction']}]",
            "results": {audit.METHOD: {"success": True, "r2": 0.99, "metadata": {
                "training_only_search_selection": {"status": "selected", "selected_strategy": "lower_parsimony",
                    "ranked_strategies": [{"strategy_name": "lower_parsimony", "validation": {"fold_searches": folds}}]},
                "discovery_report": {"selected_candidate_id": "c", "candidates": [{"candidate_id": "c",
                    "metrics": {"training_validation": {"fold_metrics": candidate_folds}}}]}}}},
            "extrap_prediction_audit": {audit.METHOD: {"y_true": y, "y_pred": pred}},
            "extrap_r2_far": {audit.METHOD: r2}, "extrap_rmse_far": {audit.METHOD: 0.1},
            "extrap_train_frac": 0.8, "extrap_multiplier": 2.0, "extrap_n_train": 160, "extrap_n_test": 40,
            "extrap_x_train_max": cfg["baseline"]["x_train_max"],
            "extrap_far_ceiling": cfg["baseline"]["far_ceiling"]}]}


def test_audit_retains_score_but_withholds_delta_for_target_hash_mismatch(tmp_path: Path, monkeypatch) -> None:
    case_id = "capacitor_energy_joint"
    y = np.linspace(1.0, 40.0, 40).tolist()
    pred = (np.asarray(y) * 1.01).tolist()
    digest = hashlib.sha256(np.asarray(y, dtype=np.float64).tobytes()).hexdigest()
    monkeypatch.setitem(audit.CASES[case_id]["baseline"], "far_y_true_sha256", "0"*64)
    archive_path = tmp_path / "artifact.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(f"{case_id}/protocol_core_extrap_test.json",
                         json.dumps(_protocol(case_id, y, pred)))
    report = audit.audit_zip(archive_path)
    row = next(x for x in report["cases"] if x["case_id"] == case_id)
    assert row["far_r2_recomputed"] is not None
    assert row["far_target_sha256"] == digest
    assert row["target_vector_matches_baseline"] is False
    assert row["comparable"] is False
    assert row["far_r2_delta_vs_baseline"] is None
    assert report["summary"]["scored_case_count"] == 1
    assert report["summary"]["non_comparable_case_count"] == 3
    assert report["experiment_workers_invoked"] is False


def test_fold_audit_requires_expanding_windows_and_candidate_evidence() -> None:
    metadata = {"training_only_search_selection": {"status": "selected",
        "selected_strategy": "lower_parsimony", "ranked_strategies": [{
            "strategy_name": "lower_parsimony", "validation": {"fold_searches": [
                {"fold": 0, "fit_rows": 64, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"},
                {"fold": 1, "fit_rows": 96, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"},
                {"fold": 2, "fit_rows": 128, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"}]}}]},
        "discovery_report": {"selected_candidate_id": "c", "candidates": [{"candidate_id": "c",
            "metrics": {"training_validation": {"fold_metrics": [
                {"fold": i, "validation_size": 32} for i in range(3)]}}}]}}
    assert audit._fold_contract(metadata)[0]
    metadata["training_only_search_selection"]["ranked_strategies"][0]["validation"]["fold_searches"][0]["fit_rows"] = 65
    assert not audit._fold_contract(metadata)[0]


def test_stefan_target_two_ulp_drift_is_numerically_equivalent(tmp_path: Path) -> None:
    case_id = "stefan_boltzmann_T"
    y = np.asarray(audit.TARGET_REFERENCE["targets"][case_id], dtype=np.float64)
    # The saved cross-run artifact differs from the reference at one target
    # element by two representable float64 steps (relative error ~3e-16).
    y[10] = np.nextafter(np.nextafter(y[10], np.inf), np.inf)
    pred = (y * 0.99).tolist()
    archive_path = tmp_path / "stefan-ulp.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(
            f"{case_id}/protocol_core_extrap_test.json",
            json.dumps(_protocol(case_id, y.tolist(), pred)),
        )
    report = audit.audit_zip(archive_path)
    row = next(x for x in report["cases"] if x["case_id"] == case_id)
    assert row["target_vector_exact_hash_match"] is False
    assert row["target_vector_numeric_equivalence"] is True
    assert row["target_vector_match_kind"] == "numerically_equivalent"
    assert row["target_vector_max_relative_difference"] < 1e-14
    assert row["comparable"] is True
    assert row["far_r2_delta_vs_baseline"] is not None
