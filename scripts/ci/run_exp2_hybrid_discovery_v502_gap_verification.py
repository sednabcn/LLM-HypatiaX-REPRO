#!/usr/bin/env python3
"""Artifact-only, three-case HybridDiscovery Exp2 gap verification.

Uses the merged expanding-window validation implementation and compares the
same pre-registered equation/direction cases against run 50634657642. The
historical target-vector digest must match before a far-R2 delta is labelled
comparable. This is a diagnostic, not an official benchmark aggregate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
for entry in (str(REPO_ROOT), str(SCRIPT_DIR)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from hypatiax.protocols.experiment_protocol_benchmark_v2 import FEYNMAN_BY_ID
from hypatiax.core.r2_canonical import r2_scored
from run_exp2_hybrid_discovery_v502_closure import METHOD_NAME, run_case

CASES = (
    {
        "id": "capacitor_energy_joint",
        "expected_route_family": "not_predeclared",
        "domain": "feynman_electromagnetism",
        "match": "Energy stored in a capacitor",
        "equation_id": "II_11_28_capacitor",
        "feature_index": "joint",
        "expected_direction": "joint",
        "variable_names": ["C", "V"],
        "baseline": {
            "run_id": "50634657642",
            "git_sha": "698fb7c143262af5dc482c1740f10b3912f9ee40",
            "training_r2": 0.99786000068302,
            "training_replay_r2": 0.99786000068302,
            "training_replay_verified": True,
            "far_r2": 0.32444672040181477,
            "far_rmse": 20.26714374026198,
            "n_train": 160,
            "n_far": 40,
            "train_fraction": 0.8,
            "multiplier": 2.0,
            "x_train_max": 0.6834170854271356,
            "far_ceiling": 1.9145728643216078,
            "far_y_true_sha256": "d1f52d0b5e3af615aeebda61c769359d94ccbdb1e7785b4a78cfcf94566e4bc6",
        },
    },
    {
        "id": "stefan_boltzmann_T",
        "expected_route_family": "not_predeclared",
        "domain": "feynman_thermodynamics",
        "match": "Stefan-Boltzmann law: blackbody radiated power",
        "equation_id": "FEY_THERMO_SB",
        "feature_index": "1",
        "expected_direction": "T",
        "variable_names": ["A", "T"],
        "baseline": {
            "run_id": "50634657642",
            "git_sha": "698fb7c143262af5dc482c1740f10b3912f9ee40",
            "training_r2": 0.9973836039109732,
            "training_replay_r2": 0.9973836039109732,
            "training_replay_verified": True,
            "far_r2": 0.9043907637436875,
            "far_rmse": 43368667.700055145,
            "n_train": 160,
            "n_far": 40,
            "train_fraction": 0.8,
            "multiplier": 2.0,
            "x_train_max": 4810.280052411516,
            "far_ceiling": 13722.953087952876,
            "far_y_true_sha256": "5725f1df70c4f594ed22057e645ed7b783239b079dc7afe6290b8273d3a9ffca",
            # Retained baseline values permit a tightly bounded cross-platform
            # float64 equivalence check when exact bytes differ by a few ULPs.
            "far_y_true_values": [90920468.83552615,87423450.23095094,49093750.75549591,230018032.52943674,251455247.9747559,30706025.460398402,23008392.782343503,137536001.72930765,349501558.5129969,341316856.5978947,196316892.17596823,295322235.76630074,230515584.02812293,235578627.2700279,140607500.9435327,97775167.18198192,136722398.06840944,435791982.2122894,441517446.23970115,398486213.567945,414087124.0581161,407618659.0767207,102140936.6454926,357520147.0819197,200120282.2448902,439343659.0142666,76221349.62380648,398358931.40438455,344470787.9947404,83972315.00837424,218963800.82986972,540529342.0669959,314158362.2918758,297899619.75765103,452355210.1613432,367850814.8575633,236636111.53338507,396660392.99353254,104877952.71117866,124704061.35567348],
        },
    },
    {
        "id": "coulomb_q1",
        "expected_route_family": "not_predeclared",
        "domain": "feynman_electrostatics",
        "match": "Coulomb's law: electric force between charges",
        "equation_id": "I.12.2",
        "feature_index": "0",
        "expected_direction": "q1",
        "variable_names": ["q1", "q2", "r"],
        "baseline": {
            "run_id": "50634657642",
            "git_sha": "698fb7c143262af5dc482c1740f10b3912f9ee40",
            "training_r2": 0.9938200109655341,
            "training_replay_r2": 0.9938200109655341,
            "training_replay_verified": True,
            "far_r2": 0.983736700771775,
            "far_rmse": 32360.613379867445,
            "n_train": 160,
            "n_far": 40,
            "train_fraction": 0.8,
            "multiplier": 2.0,
            "x_train_max": 0.0008167298118398549,
            "far_ceiling": 0.0024469584888453227,
            "far_y_true_sha256": "a8868da6b2b017193074c8261c2c820d800d374e0227878cf5aa09e0e18820dd",
        },
    },
)

def _json_safe(value: Any) -> Any:
    """Recursively convert NumPy scalar values into JSON-native Python values."""
    if isinstance(value, np.generic):
        return _json_safe(value.item())
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _load_json(path: Path) -> Any:
    def reject_constant(value: str):
        raise ValueError(f"non-standard JSON constant {value!r} in {path}")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)

def _sha256_float64(values: Any) -> str:
    array = np.asarray(values, dtype=np.float64).reshape(-1)
    if not np.isfinite(array).all():
        raise ValueError("prediction audit arrays contain non-finite values")
    return hashlib.sha256(array.tobytes()).hexdigest()

def _target_vector_match(y_true: Any, baseline: dict) -> dict:
    """Distinguish byte identity from tightly bounded float64 equivalence."""
    actual = np.asarray(y_true, dtype=np.float64).reshape(-1)
    actual_hash = _sha256_float64(actual)
    expected_hash = baseline.get("far_y_true_sha256")
    if actual_hash == expected_hash:
        return {
            "matches": True,
            "status": "exact",
            "sha256": actual_hash,
            "max_abs_delta": 0.0,
            "max_relative_delta": 0.0,
            "rtol": 5e-16,
            "atol": 1e-8,
        }
    expected_values = baseline.get("far_y_true_values")
    if not isinstance(expected_values, list):
        return {
            "matches": False, "status": "mismatch", "sha256": actual_hash,
            "max_abs_delta": None, "max_relative_delta": None,
            "rtol": 5e-16, "atol": 1e-8,
        }
    expected = np.asarray(expected_values, dtype=np.float64).reshape(-1)
    if expected.shape != actual.shape or not np.isfinite(expected).all():
        return {
            "matches": False, "status": "mismatch", "sha256": actual_hash,
            "max_abs_delta": None, "max_relative_delta": None,
            "rtol": 5e-16, "atol": 1e-8,
        }
    delta = np.abs(actual - expected)
    relative = delta / np.maximum(np.abs(expected), np.finfo(np.float64).tiny)
    rtol, atol = 5e-16, 1e-8
    equivalent = bool(np.allclose(actual, expected, rtol=rtol, atol=atol))
    return {
        "matches": equivalent,
        "status": "numerically_equivalent" if equivalent else "mismatch",
        "sha256": actual_hash,
        "max_abs_delta": float(np.max(delta)) if delta.size else 0.0,
        "max_relative_delta": float(np.max(relative)) if relative.size else 0.0,
        "rtol": rtol,
        "atol": atol,
    }


def validate_manifest() -> None:
    expected = (
        "capacitor_energy_joint",
        "stefan_boltzmann_T",
        "coulomb_q1",
    )
    supplied = tuple(case["id"] for case in CASES)
    if supplied != expected:
        raise ValueError(f"fixed gap-verification manifest mismatch: {supplied!r}")
    for case in CASES:
        equation = FEYNMAN_BY_ID.get(case["equation_id"])
        if equation is None:
            raise ValueError(f"{case['id']}: unknown equation ID {case['equation_id']!r}")
        expected_domain = case["domain"].removeprefix("feynman_")
        if equation.domain != expected_domain:
            raise ValueError(
                f"{case['id']}: {case['equation_id']} belongs to {equation.domain!r}, "
                f"not {expected_domain!r}"
            )
        if case["match"].lower() not in equation.description.lower():
            raise ValueError(
                f"{case['id']}: equation title mismatch: {equation.description!r}"
            )
        if list(equation.variable_names) != case["variable_names"]:
            raise ValueError(
                f"{case['id']}: variable schema changed: {equation.variable_names!r}"
            )
        if case["expected_direction"] == "joint":
            if case["feature_index"] != "joint":
                raise ValueError(f"{case['id']}: joint direction selector mismatch")
        else:
            feature_index = int(case["feature_index"])
            if not 0 <= feature_index < len(equation.variable_names):
                raise ValueError(f"{case['id']}: feature index is out of range")
            if equation.variable_names[feature_index] != case["expected_direction"]:
                raise ValueError(
                    f"{case['id']}: direction maps to {equation.variable_names[feature_index]!r}"
                )
        baseline = case["baseline"]
        if (
            baseline["n_train"] != 160
            or baseline["n_far"] != 40
            or baseline["train_fraction"] != 0.8
            or baseline["multiplier"] != 2.0
        ):
            raise ValueError(f"{case['id']}: baseline split contract is not the agreed 80/20 x2 split")

def _find_test(protocol: dict, case: dict) -> dict:
    tests = protocol.get("tests")
    if not isinstance(tests, list):
        raise ValueError("protocol has no tests list")
    expected_suffix = f"[extrap:{case['expected_direction']}]"
    matches = [
        item for item in tests
        if isinstance(item, dict)
        and item.get("domain") == case["domain"]
        and case["match"].lower() in str(item.get("description", "")).lower()
        and str(item.get("description", "")).endswith(expected_suffix)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"{case['id']}: expected one test matching domain/title/direction, got {len(matches)}"
        )
    return matches[0]

def _forward_fold_audit(metadata: dict) -> dict:
    """Extract observable fold-window sizes from persisted search and candidate records."""
    selection = metadata.get("training_only_search_selection")
    selection = selection if isinstance(selection, dict) else {}
    ranked = selection.get("ranked_strategies")
    ranked = ranked if isinstance(ranked, list) else []
    strategy_folds = {}
    for strategy in ranked:
        if not isinstance(strategy, dict):
            continue
        name = strategy.get("strategy_name")
        validation = strategy.get("validation")
        validation = validation if isinstance(validation, dict) else {}
        fold_searches = validation.get("fold_searches")
        fold_searches = fold_searches if isinstance(fold_searches, list) else []
        ordered = sorted(
            (item for item in fold_searches if isinstance(item, dict)),
            key=lambda item: int(item.get("fold", -1)),
        )
        strategy_folds[str(name)] = [
            {
                "fold": item.get("fold"),
                "fit_rows": item.get("fit_rows"),
                "validation_rows": item.get("validation_rows"),
                "fit_scope": item.get("fit_scope"),
            }
            for item in ordered
        ]
    expected = [
        {"fold": 0, "fit_rows": 64, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"},
        {"fold": 1, "fit_rows": 96, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"},
        {"fold": 2, "fit_rows": 128, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"},
    ]
    selection_status = selection.get("status")
    selected_strategy = selection.get("selected_strategy")
    known_strategies = {"baseline", "lower_parsimony", "higher_parsimony"}
    strategy_contract = (
        selection_status == "selected"
        and selected_strategy in known_strategies
        and selected_strategy in strategy_folds
        and set(strategy_folds).issubset(known_strategies)
        and strategy_folds.get(selected_strategy) == expected
        and all(items == expected for items in strategy_folds.values())
    )

    report = metadata.get("discovery_report")
    report = report if isinstance(report, dict) else {}
    selected_id = report.get("selected_candidate_id")
    candidates = report.get("candidates")
    candidates = candidates if isinstance(candidates, list) else []
    selected = next(
        (item for item in candidates
         if isinstance(item, dict) and item.get("candidate_id") == selected_id),
        None,
    )
    metrics = selected.get("metrics") if isinstance(selected, dict) else {}
    metrics = metrics if isinstance(metrics, dict) else {}
    training_validation = metrics.get("training_validation")
    training_validation = (
        training_validation if isinstance(training_validation, dict) else {}
    )
    candidate_folds = training_validation.get("fold_metrics")
    candidate_folds = candidate_folds if isinstance(candidate_folds, list) else []
    candidate_fold_contract = (
        len(candidate_folds) == 3
        and [
            (item.get("fold"), item.get("validation_size"))
            for item in sorted(
                (entry for entry in candidate_folds if isinstance(entry, dict)),
                key=lambda entry: int(entry.get("fold", -1)),
            )
        ] == [(0, 32), (1, 32), (2, 32)]
    )
    return {
        "selected_candidate_id": selected_id,
        "selected_search_strategy": selected_strategy,
        "search_strategy_folds": strategy_folds,
        "candidate_training_fold_metrics": candidate_folds,
        "search_strategy_forward_fold_contract_verified": strategy_contract,
        "candidate_training_fold_contract_verified": candidate_fold_contract,
        "forward_fold_contract_verified": bool(strategy_contract and candidate_fold_contract),
        "selection_status": selection_status,
    }

def _split_contract_evidence(test: dict, baseline: dict) -> tuple[dict, bool | None]:
    """Evaluate split metadata independently of method success or far-score availability."""
    split_metadata = {
        "train_fraction": test.get("extrap_train_frac"),
        "multiplier": test.get("extrap_multiplier"),
        "n_train": test.get("extrap_n_train"),
        "n_far": test.get("extrap_n_test"),
        "x_train_max": test.get("extrap_x_train_max"),
        "far_ceiling": test.get("extrap_far_ceiling"),
    }
    # Missing fields mean the split contract was not assessable, not that it failed.
    if any(value is None for value in split_metadata.values()):
        return split_metadata, None
    try:
        matches = (
            split_metadata["train_fraction"] == baseline["train_fraction"]
            and split_metadata["multiplier"] == baseline["multiplier"]
            and split_metadata["n_train"] == baseline["n_train"]
            and split_metadata["n_far"] == baseline["n_far"]
            and np.isclose(float(split_metadata["x_train_max"]), float(baseline["x_train_max"]),
                           rtol=1e-12, atol=1e-15)
            and np.isclose(float(split_metadata["far_ceiling"]), float(baseline["far_ceiling"]),
                           rtol=1e-12, atol=1e-15)
        )
    except (TypeError, ValueError, OverflowError):
        matches = False
    return split_metadata, bool(matches)


def _non_comparable_case(
    case: dict,
    *,
    case_status: str,
    reason: str,
    training_r2: Any = None,
    forward_fold_audit: dict | None = None,
    target_vector_matches_baseline: bool | None = None,
    split_contract_matches: bool | None = None,
    split_metadata: dict | None = None,
    extra: dict | None = None,
) -> dict:
    """Preserve a failed or incomplete measurement without manufacturing comparison failures."""
    result = {
        "case_id": case["id"],
        "domain": case["domain"],
        "equation_id": case["equation_id"],
        "direction": case["expected_direction"],
        "method": METHOD_NAME,
        "case_status": case_status,
        "audit_reason": reason,
        "training_r2": training_r2,
        "baseline": case["baseline"],
        "forward_fold_audit": forward_fold_audit or {},
        "comparison": {
            "target_vector_matches_baseline": target_vector_matches_baseline,
            "split_contract_matches": split_contract_matches,
            "forward_fold_contract_verified": bool(
                (forward_fold_audit or {}).get("forward_fold_contract_verified")
            ),
            "comparable": False,
            "far_r2_delta_vs_baseline": None,
            "far_r2_improved": None,
        },
    }
    if split_metadata is not None:
        result["split_metadata"] = split_metadata
    if extra:
        result.update(extra)
    return result


def _training_replay_evidence(metadata: dict, reported_training_r2: Any) -> dict:
    """Validate supported predictor replay audit statuses and reported R2."""
    audit = metadata.get("symbolic_predictor_audit")
    replay_r2 = audit.get("training_replay_r2") if isinstance(audit, dict) else None
    try:
        replay_r2 = float(replay_r2)
        verified = bool(
            isinstance(audit, dict)
            and audit.get("training_replay_verified") is True
            and audit.get("status") in {
                "frozen_fit_transform_replay",
                "identity_raw_space_replay",
            }
            and np.isfinite(replay_r2)
        )
    except (TypeError, ValueError):
        replay_r2 = None
        verified = False
    try:
        reported_r2 = float(reported_training_r2)
        matches = bool(
            verified
            and np.isfinite(reported_r2)
            and np.isclose(reported_r2, replay_r2, rtol=1e-9, atol=1e-10)
        )
    except (TypeError, ValueError):
        matches = False
    return {
        "training_replay_r2": replay_r2,
        "training_replay_verified": verified,
        "training_r2_report_matches_replay": matches,
    }


def _audit_case(case: dict, args: argparse.Namespace, root: Path) -> dict:
    # run_case refuses to reuse a case directory and invokes method 6 only,
    # --no-checkpoint, one direction, seed 42, 200 samples, and the 80/20 x2 split.
    summary = run_case(case, args, root)
    case_dir = root / case["id"]
    protocol_path = case_dir / summary["protocol_file"]
    protocol = _load_json(protocol_path)
    test = _find_test(protocol, case)

    result = (test.get("results") or {}).get(METHOD_NAME)
    if not isinstance(result, dict):
        return _non_comparable_case(
            case, case_status="method_record_missing",
            reason="protocol did not contain a HybridDiscovery method record",
        )
    metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
    forward_fold_audit = _forward_fold_audit(metadata)
    training_r2 = result.get("r2")
    if result.get("success") is not True:
        split_metadata, split_matches = _split_contract_evidence(test, case["baseline"])
        return _non_comparable_case(
            case,
            case_status="method_failure",
            reason=str(result.get("error") or result.get("failure_reason") or "method returned success=false"),
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
            split_contract_matches=split_matches,
            split_metadata=split_metadata,
        )

    prediction_audit = (test.get("extrap_prediction_audit") or {}).get(METHOD_NAME)
    if not isinstance(prediction_audit, dict):
        return _non_comparable_case(
            case,
            case_status="audit_incomplete",
            reason="missing saved far-region target/prediction audit",
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
        )
    if prediction_audit.get("verification_status") != "recomputed_from_aligned_far_predictions":
        return _non_comparable_case(
            case,
            case_status="audit_inconsistent",
            reason=(
                "far prediction audit verification_status was "
                f"{prediction_audit.get('verification_status')!r}"
            ),
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
        )

    try:
        y_true = np.asarray(prediction_audit.get("y_true"), dtype=np.float64).reshape(-1)
        y_pred = np.asarray(prediction_audit.get("y_pred"), dtype=np.float64).reshape(-1)
    except (TypeError, ValueError) as exc:
        return _non_comparable_case(
            case,
            case_status="audit_inconsistent",
            reason=f"saved far prediction arrays could not be parsed: {type(exc).__name__}: {exc}",
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
        )
    if y_true.size != 40 or not np.isfinite(y_true).all():
        return _non_comparable_case(
            case,
            case_status="audit_inconsistent",
            reason=f"expected 40 finite far targets, received {y_true.size}",
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
        )
    if y_pred.shape != y_true.shape:
        return _non_comparable_case(
            case,
            case_status="audit_inconsistent",
            reason=f"far target/prediction alignment mismatch: {y_true.size} targets versus {y_pred.size} predictions",
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
        )

    baseline = case["baseline"]
    target_audit = _target_vector_match(y_true, baseline)
    target_hash = target_audit["sha256"]
    target_match = target_audit["matches"]
    prediction_finite = bool(np.isfinite(y_pred).all())
    prediction_hash = _sha256_float64(y_pred) if prediction_finite else None

    reported_far_r2 = (test.get("extrap_r2_far") or {}).get(METHOD_NAME)
    far_rmse = (test.get("extrap_rmse_far") or {}).get(METHOD_NAME)
    if not prediction_finite:
        return _non_comparable_case(
            case,
            case_status="score_unavailable",
            reason="far predictions contain non-finite values; no R2 comparison is valid",
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
            extra={
                "far_target_sha256": target_hash,
                "far_prediction_sha256": None,
                "far_row_count": int(y_true.size),
                "far_r2_reported": reported_far_r2,
                "far_rmse_reported": far_rmse,
                "target_vector_matches_baseline": target_match,
                "target_vector_match_status": target_audit["status"],
                "target_vector_max_abs_delta": target_audit["max_abs_delta"],
                "target_vector_max_relative_delta": target_audit["max_relative_delta"],
            },
        )

    recomputed_far_r2, recomputed_status = r2_scored(y_true, y_pred)
    if recomputed_status != "ok" or recomputed_far_r2 is None:
        return _non_comparable_case(
            case,
            case_status="score_unavailable",
            reason=f"canonical far R2 scorer returned status={recomputed_status!r}",
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
            extra={
                "far_target_sha256": target_hash,
                "far_prediction_sha256": prediction_hash,
                "far_row_count": int(y_true.size),
                "far_r2_reported": reported_far_r2,
                "far_rmse_reported": far_rmse,
                "target_vector_matches_baseline": target_match,
            },
        )

    if reported_far_r2 is None or not np.isclose(
        float(reported_far_r2), float(recomputed_far_r2), rtol=1e-9, atol=1e-10
    ):
        return _non_comparable_case(
            case,
            case_status="audit_inconsistent",
            reason="protocol far R2 does not match canonical recomputation from saved predictions",
            training_r2=training_r2,
            forward_fold_audit=forward_fold_audit,
            extra={
                "far_target_sha256": target_hash,
                "far_prediction_sha256": prediction_hash,
                "far_row_count": int(y_true.size),
                "far_r2_reported": reported_far_r2,
                "far_r2_recomputed": recomputed_far_r2,
                "target_vector_matches_baseline": target_match,
            },
        )

    split_metadata, split_matches = _split_contract_evidence(test, baseline)

    replay_evidence = _training_replay_evidence(metadata, training_r2)
    training_replay_r2 = replay_evidence["training_replay_r2"]
    training_replay_verified = replay_evidence["training_replay_verified"]
    training_r2_report_matches_replay = replay_evidence["training_r2_report_matches_replay"]
    baseline_training_replay_r2 = float(baseline["training_replay_r2"])
    baseline_training_far_gap = baseline_training_replay_r2 - float(baseline["far_r2"])
    training_far_gap = (
        training_replay_r2 - float(recomputed_far_r2)
        if training_replay_verified else None
    )
    forward_fold_verified = (
        forward_fold_audit.get("forward_fold_contract_verified") is True
    )
    comparable = bool(target_match and split_matches and forward_fold_verified)
    training_far_gap_comparable = bool(
        comparable
        and training_replay_verified
        and baseline.get("training_replay_verified") is True
    )
    training_far_gap_magnitude_delta = (
        abs(training_far_gap) - abs(baseline_training_far_gap)
        if training_far_gap_comparable and training_far_gap is not None
        else None
    )
    training_far_gap_closed = (
        training_far_gap_magnitude_delta < -1e-6
        if training_far_gap_magnitude_delta is not None else None
    )
    comparison_reasons = []
    if not target_match:
        comparison_reasons.append("far target vector differs from historical artifact")
    if not split_matches:
        comparison_reasons.append("train/far split boundary or row counts differ from historical artifact")
    if not forward_fold_verified:
        comparison_reasons.append("saved search-fold evidence does not verify the expected expanding windows")
    delta = (
        float(recomputed_far_r2) - float(baseline["far_r2"])
        if comparable else None
    )
    direction_summary = summary["directions"][0]
    return {
        "case_id": case["id"],
        "domain": case["domain"],
        "equation_id": case["equation_id"],
        "direction": case["expected_direction"],
        "method": METHOD_NAME,
        "case_status": "scored",
        "success": True,
        "method_error": result.get("error"),
        "method_path": direction_summary.get("method_path"),
        "selected_route": direction_summary.get("selected_route"),
        "selected_candidate_source": direction_summary.get("selected_candidate_source"),
        "raw_component_predictions": direction_summary.get("raw_component_predictions", {}),
        "forward_fold_audit": forward_fold_audit,
        "training_r2": training_r2,
        "training_replay_r2": training_replay_r2,
        "training_replay_verified": training_replay_verified,
        "training_r2_report_matches_replay": training_r2_report_matches_replay,
        "training_far_r2_gap": training_far_gap,
        "baseline_training_far_r2_gap": baseline_training_far_gap,
        "training_far_gap_comparable": training_far_gap_comparable,
        "training_far_gap_magnitude_delta": training_far_gap_magnitude_delta,
        "training_far_gap_closed": training_far_gap_closed,
        "far_r2_reported": reported_far_r2,
        "far_r2_recomputed": recomputed_far_r2,
        "far_rmse": far_rmse,
        "far_target_sha256": target_hash,
        "far_prediction_sha256": prediction_hash,
        "far_row_count": int(y_true.size),
        "split_metadata": split_metadata,
        "baseline": baseline,
        "comparison": {
            "target_vector_matches_baseline": target_match,
            "target_vector_match_status": target_audit["status"],
            "target_vector_max_abs_delta": target_audit["max_abs_delta"],
            "target_vector_max_relative_delta": target_audit["max_relative_delta"],
            "split_contract_matches": split_matches,
            "forward_fold_contract_verified": forward_fold_verified,
            "comparable": comparable,
            "comparability_reasons": comparison_reasons,
            "historical_source_sha": baseline["git_sha"],
            "current_source_sha": os.environ.get("GITHUB_SHA"),
            "source_revisions_match": os.environ.get("GITHUB_SHA") == baseline["git_sha"],
            "causal_attribution_to_expanding_window_alone": False,
            "far_r2_delta_vs_baseline": delta,
            "far_r2_improved": (delta > 1e-6) if delta is not None else None,
        },
        "output_dir": str(case_dir.relative_to(root)),
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--runner", default="hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py")
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pysr-timeout", type=int, default=1100)
    parser.add_argument("--method-timeout", type=int, default=900)
    parser.add_argument("--populations", type=int, default=30)
    args = parser.parse_args()

    if args.samples != 200 or args.seed != 42:
        raise SystemExit("gap verification is fixed to samples=200 and seed=42")
    validate_manifest()
    root = Path(args.output_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to reuse non-empty diagnostic output root: {root}")

    outcomes = []
    for case in CASES:
        try:
            outcomes.append(_audit_case(case, args, root))
        except Exception as exc:
            outcomes.append({
                "case_id": case["id"],
                "domain": case["domain"],
                "equation_id": case["equation_id"],
                "direction": case["expected_direction"],
                "case_status": "harness_error",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "comparison": {
                    "target_vector_matches_baseline": False,
                    "split_contract_matches": False,
                    "comparable": False,
                    "far_r2_delta_vs_baseline": None,
                    "far_r2_improved": None,
                },
            })

    comparable = [x for x in outcomes if x.get("comparison", {}).get("comparable") is True]
    payload = {
        "schema_version": "exp2_hybrid_discovery_v502_gap_verification_v1",
        "diagnostic_only": True,
        "official_benchmark": False,
        "manifest": [case["id"] for case in CASES],
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "git_sha": os.environ.get("GITHUB_SHA"),
        "workflow": os.environ.get("GITHUB_WORKFLOW"),
        "seed": args.seed,
        "samples": args.samples,
        "split": {"train_fraction": 0.8, "multiplier": 2.0, "train_rows": 160, "far_rows": 40},
        "method": METHOD_NAME,
        "validation_change": "expanding_window",
        "comparison_scope": (
            "same seed, sample count, far targets, and split boundaries as the historical artifact; "
            "intervening source changes mean score differences cannot be attributed solely to expanding-window validation"
        ),
        "historical_reference_run_id": "50634657642",
        "historical_reference_source_sha": "698fb7c143262af5dc482c1740f10b3912f9ee40",
        "cases": outcomes,
        "summary": {
            "case_count": len(outcomes),
            "harness_error_count": sum(x.get("case_status") == "harness_error" for x in outcomes),
            "method_failure_count": sum(x.get("case_status") == "method_failure" for x in outcomes),
            "audit_incomplete_count": sum(x.get("case_status") == "audit_incomplete" for x in outcomes),
            "audit_inconsistent_count": sum(x.get("case_status") == "audit_inconsistent" for x in outcomes),
            "score_unavailable_count": sum(x.get("case_status") == "score_unavailable" for x in outcomes),
            "scored_case_count": sum(x.get("case_status") == "scored" for x in outcomes),
            "training_far_gap_audited_count": sum(
                x.get("training_far_r2_gap") is not None for x in outcomes
            ),
            "training_far_gap_closed_count": sum(
                x.get("training_far_gap_closed") is True for x in outcomes
            ),
            "training_far_gap_widened_count": sum(
                x.get("training_far_gap_magnitude_delta") is not None
                and x.get("training_far_gap_magnitude_delta") > 1e-6
                for x in outcomes
            ),
            "comparable_case_count": len(comparable),
            "improved_case_count": sum(
                x["comparison"]["far_r2_improved"] is True for x in comparable
            ),
            "degraded_case_count": sum(
                x["comparison"]["far_r2_delta_vs_baseline"] < -1e-6 for x in comparable
            ),
            "non_comparable_case_count": len(outcomes) - len(comparable),
        },
    }
    (root / "gap_verification_summary.json").write_text(
        json.dumps(_json_safe(payload), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(_json_safe(payload["summary"]), sort_keys=True, allow_nan=False), flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
