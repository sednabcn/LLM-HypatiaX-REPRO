#!/usr/bin/env python3
"""Read-only audit of an existing v50.2 gap-verification artifact ZIP.

Never imports or invokes experiment runners. Recomputes far-region metrics and
target digests from protocol JSON already in the archive.
"""
from __future__ import annotations
import argparse, hashlib, json, math, tempfile, zipfile
from pathlib import Path
from typing import Any
import numpy as np

METHOD = "HybridDiscoverySystem v50_2 (tools)"

TARGET_REFERENCE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "ci" / "data" / "v502_stefan_target_reference_seed42.json"
TARGET_REFERENCE = json.loads(TARGET_REFERENCE_PATH.read_text(encoding="utf-8"))
TARGET_RTOL = 1e-14
TARGET_ATOL = 0.0
CASES = {
    "capacitor_energy_joint": {
        "domain": "feynman_electromagnetism", "equation_id": "II_11_28_capacitor", "direction": "joint",
        "baseline": {"far_r2": 0.32444672040181477, "far_y_true_sha256": "d1f52d0b5e3af615aeebda61c769359d94ccbdb1e7785b4a78cfcf94566e4bc6", "x_train_max": 0.6834170854271356, "far_ceiling": 1.9145728643216078}},
    "stefan_boltzmann_T": {
        "domain": "feynman_thermodynamics", "equation_id": "FEY_THERMO_SB", "direction": "T",
        "baseline": {"far_r2": 0.9043907637436875, "far_y_true_sha256": "5725f1df70c4f594ed22057e645ed7b783239b079dc7afe6290b8273d3a9ffca", "x_train_max": 4810.280052411516, "far_ceiling": 13722.953087952876}},
    "coulomb_q1": {
        "domain": "feynman_electrostatics", "equation_id": "I.12.2", "direction": "q1",
        "baseline": {"far_r2": 0.983736700771775, "far_y_true_sha256": "a8868da6b2b017193074c8261c2c820d800d374e0227878cf5aa09e0e18820dd", "x_train_max": 0.0008167298118398549, "far_ceiling": 0.0024469584888453227}},
}

def _sha256(values: Any) -> str:
    arr = np.asarray(values, dtype=np.float64).reshape(-1)
    if not np.isfinite(arr).all():
        raise ValueError("array contains non-finite values")
    return hashlib.sha256(arr.tobytes()).hexdigest()

def _fold_contract(metadata: dict) -> tuple[bool, dict]:
    selection = metadata.get("training_only_search_selection")
    selection = selection if isinstance(selection, dict) else {}
    chosen = selection.get("selected_strategy")
    ranked = selection.get("ranked_strategies")
    ranked = ranked if isinstance(ranked, list) else []
    observed = {}
    for strategy in ranked:
        if not isinstance(strategy, dict):
            continue
        validation = strategy.get("validation")
        validation = validation if isinstance(validation, dict) else {}
        searches = validation.get("fold_searches", [])
        observed[str(strategy.get("strategy_name"))] = [
            {k: row.get(k) for k in ("fold", "fit_rows", "validation_rows", "fit_scope")}
            for row in sorted((x for x in searches if isinstance(x, dict)), key=lambda x: int(x.get("fold", -1)))
        ]
    expected = [
        {"fold": 0, "fit_rows": 64, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"},
        {"fold": 1, "fit_rows": 96, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"},
        {"fold": 2, "fit_rows": 128, "validation_rows": 32, "fit_scope": "fold_fitting_rows_only"}]
    allowed = {"baseline", "lower_parsimony", "higher_parsimony"}
    search_ok = (selection.get("status") == "selected" and chosen in allowed and chosen in observed
                 and set(observed).issubset(allowed) and observed[chosen] == expected
                 and all(rows == expected for rows in observed.values()))
    report = metadata.get("discovery_report")
    report = report if isinstance(report, dict) else {}
    selected_id = report.get("selected_candidate_id")
    candidates = report.get("candidates")
    candidates = candidates if isinstance(candidates, list) else []
    candidate = next((x for x in candidates if isinstance(x, dict) and x.get("candidate_id") == selected_id), {})
    metrics = candidate.get("metrics") if isinstance(candidate, dict) else {}
    tv = metrics.get("training_validation") if isinstance(metrics, dict) else {}
    fold_metrics = tv.get("fold_metrics") if isinstance(tv, dict) else []
    fold_metrics = fold_metrics if isinstance(fold_metrics, list) else []
    candidate_ok = len(fold_metrics) == 3 and sorted(
        (x.get("fold"), x.get("validation_size")) for x in fold_metrics if isinstance(x, dict)
    ) == [(0, 32), (1, 32), (2, 32)]
    return bool(search_ok and candidate_ok), {
        "selected_strategy": chosen, "search_strategy_folds": observed,
        "candidate_training_fold_metrics": fold_metrics,
        "search_strategy_contract_verified": bool(search_ok),
        "candidate_fold_contract_verified": bool(candidate_ok)}

def _audit_case(case_id: str, case_dir: Path) -> dict:
    cfg = CASES[case_id]
    base = {"case_id": case_id, "domain": cfg["domain"], "equation_id": cfg["equation_id"],
            "direction": cfg["direction"], "baseline": cfg["baseline"]}
    protocols = sorted(case_dir.glob("protocol_core_extrap_*.json"))
    if len(protocols) != 1:
        return {**base, "case_status": "protocol_missing_or_ambiguous",
                "reason": f"expected one protocol JSON, found {len(protocols)}", "comparable": False}
    protocol = json.loads(protocols[0].read_text(encoding="utf-8"))
    matches = [t for t in protocol.get("tests", []) if isinstance(t, dict)
               and t.get("domain") == cfg["domain"]
               and str(t.get("description", "")).endswith(f"[extrap:{cfg['direction']}]")]
    if len(matches) != 1:
        return {**base, "case_status": "test_missing_or_ambiguous",
                "reason": f"expected one matching test, found {len(matches)}", "comparable": False}
    test = matches[0]
    result = (test.get("results") or {}).get(METHOD)
    if not isinstance(result, dict):
        return {**base, "case_status": "method_record_missing", "comparable": False}
    metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
    fold_ok, folds = _fold_contract(metadata)
    audit = (test.get("extrap_prediction_audit") or {}).get(METHOD)
    reasons, target_hash, prediction_hash, recomputed_r2, row_count = [], None, None, None, None
    if not isinstance(audit, dict):
        reasons.append("far prediction audit missing")
    else:
        try:
            y = np.asarray(audit.get("y_true"), dtype=np.float64).reshape(-1)
            pred = np.asarray(audit.get("y_pred"), dtype=np.float64).reshape(-1)
            row_count = int(y.size)
            if y.size != 40 or pred.shape != y.shape or not np.isfinite(y).all() or not np.isfinite(pred).all():
                reasons.append("far target/prediction arrays are not 40 aligned finite rows")
            else:
                target_hash, prediction_hash = _sha256(y), _sha256(pred)
                denom = float(np.sum((y - np.mean(y)) ** 2))
                if denom <= 0:
                    reasons.append("far target variance is zero; R2 undefined")
                else:
                    recomputed_r2 = float(1 - np.sum((y - pred) ** 2) / denom)
                    reported = (test.get("extrap_r2_far") or {}).get(METHOD)
                    if reported is None or not math.isclose(float(reported), recomputed_r2, rel_tol=1e-9, abs_tol=1e-10):
                        reasons.append("reported far R2 does not match recomputation")
        except (TypeError, ValueError, OverflowError) as exc:
            reasons.append(f"prediction audit parse failure: {type(exc).__name__}: {exc}")
    baseline = cfg["baseline"]
    exact_target_hash_match = bool(target_hash and target_hash == baseline["far_y_true_sha256"])
    reference_values = TARGET_REFERENCE.get("targets", {}).get(case_id)
    target_max_abs_diff = target_max_rel_diff = None
    numeric_target_match = False
    reference_integrity_verified = False
    if target_hash and isinstance(reference_values, list):
        reference = np.asarray(reference_values, dtype=np.float64).reshape(-1)
        reference_integrity_verified = (
            _sha256(reference) == baseline["far_y_true_sha256"]
        )
        if reference_integrity_verified and y.shape == reference.shape and np.isfinite(reference).all():
            differences = np.abs(y - reference)
            target_max_abs_diff = float(np.max(differences)) if differences.size else 0.0
            denominators = np.maximum(np.abs(reference), np.finfo(np.float64).tiny)
            target_max_rel_diff = float(np.max(differences / denominators)) if differences.size else 0.0
            numeric_target_match = bool(np.allclose(y, reference, rtol=TARGET_RTOL, atol=TARGET_ATOL))
    target_match = bool(exact_target_hash_match or numeric_target_match)
    target_match_kind = ("exact_sha256" if exact_target_hash_match else
                         "numerically_equivalent" if numeric_target_match else
                         "mismatch" if target_hash else "unavailable")
    if not target_match:
        reasons.append("far target-vector SHA-256 differs and values are not within the locked numeric-equivalence tolerance")
    split = {k: test.get(k) for k in ("extrap_train_frac", "extrap_multiplier", "extrap_n_train",
             "extrap_n_test", "extrap_x_train_max", "extrap_far_ceiling")}
    try:
        split_ok = (split["extrap_train_frac"] == 0.8 and split["extrap_multiplier"] == 2.0
                    and split["extrap_n_train"] == 160 and split["extrap_n_test"] == 40
                    and math.isclose(float(split["extrap_x_train_max"]), baseline["x_train_max"], rel_tol=1e-12, abs_tol=1e-15)
                    and math.isclose(float(split["extrap_far_ceiling"]), baseline["far_ceiling"], rel_tol=1e-12, abs_tol=1e-15))
    except (TypeError, ValueError):
        split_ok = False
    if not split_ok:
        reasons.append("split boundary or row-count metadata differs/missing")
    if not fold_ok:
        reasons.append("expanding-window fold contract not fully verified")
    if result.get("success") is not True:
        reasons.append("method result is not marked successful")
    comparable = bool(result.get("success") is True and target_match and split_ok and fold_ok
                      and recomputed_r2 is not None
                      and not any("reported far R2" in x for x in reasons))
    delta = recomputed_r2 - baseline["far_r2"] if comparable else None
    return {**base, "case_status": "scored" if recomputed_r2 is not None else "score_unavailable",
        "source_sha": (protocol.get("run_metadata") or {}).get("git_sha"),
        "method_success": result.get("success"), "training_r2": result.get("r2"),
        "far_r2_reported": (test.get("extrap_r2_far") or {}).get(METHOD),
        "far_r2_recomputed": recomputed_r2, "far_rmse_reported": (test.get("extrap_rmse_far") or {}).get(METHOD),
        "far_row_count": row_count, "far_target_sha256": target_hash, "far_prediction_sha256": prediction_hash,
        "target_vector_matches_baseline": target_match, "target_vector_match_kind": target_match_kind,
        "target_vector_exact_hash_match": exact_target_hash_match,
        "target_vector_reference_integrity_verified": reference_integrity_verified,
        "target_vector_numeric_equivalence": numeric_target_match,
        "target_vector_max_abs_difference": target_max_abs_diff,
        "target_vector_max_relative_difference": target_max_rel_diff,
        "target_vector_numeric_tolerance": {"rtol": TARGET_RTOL, "atol": TARGET_ATOL},
        "split_metadata": split,
        "split_contract_matches": bool(split_ok), "forward_fold_contract_verified": bool(fold_ok),
        "forward_fold_audit": folds, "comparable": comparable, "far_r2_delta_vs_baseline": delta,
        "comparability_reasons": reasons,
        "source_revisions_match": (protocol.get("run_metadata") or {}).get("git_sha") == "698fb7c143262af5dc482c1740f10b3912f9ee40",
        "causal_attribution_to_expanding_window_alone": False}

def audit_zip(artifact: Path) -> dict:
    if not zipfile.is_zipfile(artifact):
        raise ValueError(f"not a ZIP archive: {artifact}")
    with tempfile.TemporaryDirectory(prefix="v502-gap-audit-") as tmp:
        with zipfile.ZipFile(artifact) as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError(f"corrupt ZIP member: {bad}")
            archive.extractall(tmp)
        root, outcomes = Path(tmp), []
        for case_id in CASES:
            dirs = [p for p in root.rglob(case_id) if p.is_dir()]
            outcomes.append(_audit_case(case_id, dirs[0]) if len(dirs) == 1 else
                {"case_id": case_id, "case_status": "case_directory_missing_or_ambiguous",
                 "comparable": False, "reason": f"expected one case directory, found {len(dirs)}"})
        comparable = [x for x in outcomes if x.get("comparable") is True]
        return {"schema_version": "exp2_v502_gap_artifact_audit_v1", "read_only": True,
            "experiment_workers_invoked": False, "artifact": artifact.name,
            "historical_reference_run_id": "50634657642",
            "historical_reference_source_sha": "698fb7c143262af5dc482c1740f10b3912f9ee40",
            "cases": outcomes, "summary": {
                "case_count": len(outcomes), "scored_case_count": sum(x.get("far_r2_recomputed") is not None for x in outcomes),
                "comparable_case_count": len(comparable), "non_comparable_case_count": len(outcomes)-len(comparable),
                "target_hash_match_count": sum(x.get("target_vector_matches_baseline") is True for x in outcomes),
                "exact_target_hash_match_count": sum(x.get("target_vector_exact_hash_match") is True for x in outcomes),
                "numerically_equivalent_target_count": sum(x.get("target_vector_numeric_equivalence") is True for x in outcomes),
                "split_contract_match_count": sum(x.get("split_contract_matches") is True for x in outcomes),
                "forward_fold_verified_count": sum(x.get("forward_fold_contract_verified") is True for x in outcomes)}}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=Path, help="Existing workflow artifact ZIP; no workers are run")
    parser.add_argument("--output", type=Path, help="Optional JSON report path; defaults to stdout")
    args = parser.parse_args()
    report = audit_zip(args.artifact)
    encoded = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
