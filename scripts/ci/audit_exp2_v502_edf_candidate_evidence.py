#!/usr/bin/env python3
"""Read-only EDF evidence extraction from an existing v50.2 artifact ZIP.

This tool inspects saved candidate metadata and predictions only. It never
imports experiment code, evaluates candidate expressions, or invokes workers.
"""
from __future__ import annotations

import argparse
import json
import math
import zipfile
from pathlib import PurePosixPath
from typing import Any

METHOD = "HybridDiscoverySystem v50_2 (tools)"
CASES = {
    "capacitor_energy_joint": ("feynman_electromagnetism", "joint"),
    "stefan_boltzmann_T": ("feynman_thermodynamics", "T"),
    "coulomb_q1": ("feynman_electrostatics", "q1"),
}


def _one_protocol(archive: zipfile.ZipFile, case_id: str) -> dict[str, Any]:
    matches = [
        name for name in archive.namelist()
        if name.startswith(case_id + "/") and
        PurePosixPath(name).name.startswith("protocol_core_extrap_") and
        name.endswith(".json")
    ]
    if len(matches) != 1:
        raise ValueError(f"{case_id}: expected one protocol JSON, found {len(matches)}")
    return json.loads(archive.read(matches[0]))


def _fold_summary(candidate: dict[str, Any]) -> dict[str, Any]:
    metrics = candidate.get("metrics") or {}
    validation = metrics.get("training_validation") or {}
    folds = validation.get("fold_metrics") or []
    values = [
        float(row["normalized_rmse"]) for row in folds
        if isinstance(row, dict) and isinstance(row.get("normalized_rmse"), (int, float))
        and math.isfinite(float(row["normalized_rmse"]))
    ]
    stability = validation.get("expression_stability")
    stability = stability if isinstance(stability, dict) else {}
    return {
        "mean_normalized_rmse": validation.get("mean_normalized_rmse"),
        "fold_normalized_rmse": values,
        "fold_count": len(folds),
        "fold_metric_count_finite": len(values),
        "expression_stability_status": stability.get("status"),
        "expression_count": stability.get("expression_count"),
        "unique_expression_count": stability.get("unique_expression_count"),
        "dominant_expression_fraction": stability.get("dominant_fraction"),
    }


def _audit_case(archive: zipfile.ZipFile, case_id: str) -> dict[str, Any]:
    domain, direction = CASES[case_id]
    protocol = _one_protocol(archive, case_id)
    tests = [
        row for row in protocol.get("tests", [])
        if isinstance(row, dict) and row.get("domain") == domain
        and str(row.get("description", "")).endswith(f"[extrap:{direction}]")
    ]
    if len(tests) != 1:
        raise ValueError(f"{case_id}: expected one matching protocol test, found {len(tests)}")
    test = tests[0]
    result = (test.get("results") or {}).get(METHOD)
    if not isinstance(result, dict):
        raise ValueError(f"{case_id}: method result missing")
    metadata = result.get("metadata") or {}
    report = metadata.get("discovery_report") or {}
    candidates = [c for c in report.get("candidates", []) if isinstance(c, dict)]
    selected_id = report.get("selected_candidate_id")
    selected = next((c for c in candidates if c.get("candidate_id") == selected_id), None)
    provenance = report.get("provenance") or {}
    pareto_ids = set(report.get("pareto_candidate_ids") or [])
    promotion_audit = provenance.get("fold_local_candidate_promotion") or {}
    promotion_outcomes = provenance.get("fold_local_candidate_outcomes") or []
    if selected is None:
        raise ValueError(f"{case_id}: selected candidate is absent from candidate list")

    source_counts: dict[str, int] = {}
    for candidate in candidates:
        source = str(candidate.get("source", "unknown"))
        source_counts[source] = source_counts.get(source, 0) + 1

    raw = metadata.get("raw_component_predictions") or {}
    raw_vectors = {
        name: {
            "available": value.get("available") is True,
            "row_count": len(value.get("values", [])) if isinstance(value.get("values"), list) else None,
            "finite": (
                all(isinstance(x, (int, float)) and math.isfinite(float(x)) for x in value["values"])
                if isinstance(value.get("values"), list) else None
            ),
        }
        for name, value in raw.items() if isinstance(value, dict)
    }
    far = (test.get("extrap_prediction_audit") or {}).get(METHOD)
    far = far if isinstance(far, dict) else {}
    x_data_keys = [
        key for key in ("x_train", "X_train", "x_test", "X_test", "x_far", "X_far")
        if key in test or key in far
    ]
    return {
        "case_id": case_id,
        "method_success": result.get("success") is True,
        "train_replay_r2": result.get("r2"),
        "far_r2_reported": (test.get("extrap_r2_far") or {}).get(METHOD),
        "far_prediction_rows": far.get("row_count"),
        "far_prediction_source": far.get("prediction_source"),
        "selected_candidate_id": selected_id,
        "selected_candidate_source": selected.get("source"),
        "selected_candidate_eligible": selected.get("eligible"),
        "selected_expression": selected.get("expression"),
        "selected_training_validation": _fold_summary(selected),
        "candidate_count": len(candidates),
        "candidate_source_counts": source_counts,
        "candidate_summaries": [
            {
                "candidate_id": c.get("candidate_id"),
                "source": c.get("source"),
                "eligible": c.get("eligible"),
                "expression": c.get("expression"),
                "training_validation": _fold_summary(c),
                "training_validation_error": (c.get("metrics") or {}).get("training_validation_error"),
                "source_provenance": (c.get("metrics") or {}).get("source_provenance", []),
                "fold_local_promotion": (c.get("metrics") or {}).get("fold_local_promotion"),
                "pareto_eligible": c.get("candidate_id") in pareto_ids,
                "selected": c.get("candidate_id") == selected_id,
            } for c in candidates
        ],
        "pareto_candidate_count": len(pareto_ids),
        "fold_local_candidate_promotion_audit": promotion_audit,
        "fold_local_candidate_outcomes": promotion_outcomes,
        "fold_local_candidate_quality_gate": provenance.get("fold_local_candidate_quality_gate")
        or provenance.get("candidate_quality_gate"),
        "discovery_report_status": report.get("status"),
        "raw_component_prediction_vectors": raw_vectors,
        "input_coordinate_arrays_present": bool(x_data_keys),
        "input_coordinate_array_keys": x_data_keys,
        "candidate_far_prediction_vectors_present": False,
        "candidate_far_disagreement_estimable": False,
    }


def audit_zip(path: str) -> dict[str, Any]:
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f"corrupt ZIP member: {bad}")
        cases = [_audit_case(archive, case_id) for case_id in CASES]
    return {
        "schema_version": "exp2_v502_edf_candidate_evidence_v1",
        "read_only": True,
        "experiment_workers_invoked": False,
        "candidate_expressions_evaluated": False,
        "cases": cases,
        "limitations": [
            "Saved artifact has no training/far input-coordinate arrays; normalized support distances cannot be recomputed.",
            "Saved artifact has no per-candidate far predictions; candidate disagreement cannot be estimated.",
            "Candidate fold metrics and expression-stability summaries are training-only selection evidence, not independent physical validation.",
            "Expression strings are inspected as recorded; no physical constraints or dimensional analysis are inferred.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, help="Existing artifact ZIP")
    parser.add_argument("--output", help="Optional JSON output path")
    args = parser.parse_args()
    payload = json.dumps(audit_zip(args.artifact), indent=2, allow_nan=False) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as stream:
            stream.write(payload)
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
