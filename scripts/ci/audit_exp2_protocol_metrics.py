#!/usr/bin/env python3
"""Audit all method metrics in an Exp2 protocol artifact using aligned vectors."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.ci.audit_exp2_prediction_metrics import audit_record
from hypatiax.experiments.benchmarks.exp2_metric_audit import (
    float64_matrix_sha256,
    float64_vector_sha256,
)

def audit_protocol(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    tests = payload.get("tests")
    if not isinstance(tests, list) or not tests:
        raise ValueError("protocol must contain test records")
    audited = []
    for test_index, case in enumerate(tests):
        dataset = case.get("metric_audit_dataset")
        if not isinstance(dataset, dict) or dataset.get("schema_version") != "exp2_metric_audit_dataset_v1":
            raise ValueError(f"case {test_index}: missing aligned metric_audit_dataset")
        y_true = dataset.get("y_true")
        X = dataset.get("X")
        if not isinstance(y_true, list) or not isinstance(X, list):
            raise ValueError(f"case {test_index}: missing feature/target vectors")
        if dataset.get("row_count") != len(y_true) or dataset.get("row_count") != len(X):
            raise ValueError(f"case {test_index}: dataset row count mismatch")
        if dataset.get("row_ids") != list(range(len(y_true))):
            raise ValueError(f"case {test_index}: row IDs/order are not canonical")
        if float64_vector_sha256(y_true) != dataset.get("y_true_sha256"):
            raise ValueError(f"case {test_index}: target vector hash mismatch")
        if float64_matrix_sha256(X) != dataset.get("X_sha256"):
            raise ValueError(f"case {test_index}: feature matrix hash mismatch")

        results = case.get("results")
        if not isinstance(results, dict) or len(results) != 6:
            raise ValueError(f"case {test_index}: expected exactly six method records")
        for method, result in results.items():
            if not isinstance(result, dict) or result.get("success") is not True:
                raise ValueError(f"{method}: method result is not successful")
            metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
            raw = metadata.get("raw_component_predictions")
            if not isinstance(raw, dict):
                raise ValueError(f"{method}: raw component predictions missing")
            available = [
                (name, item) for name, item in raw.items()
                if isinstance(item, dict) and item.get("available") is True
                and isinstance(item.get("values"), list)
            ]
            if len(available) != 1:
                raise ValueError(
                    f"{method}: expected exactly one unambiguous available prediction vector; "
                    f"found {len(available)}"
                )
            component_name, component = available[0]
            y_pred = component["values"]
            if component.get("row_count") != len(y_pred):
                raise ValueError(f"{method}: prediction row_count mismatch")
            if float64_vector_sha256(y_pred) != component.get("sha256"):
                raise ValueError(f"{method}: prediction vector hash mismatch")
            if len(y_pred) != len(y_true):
                raise ValueError(f"{method}: prediction/target row alignment mismatch")
            item = audit_record({
                "case_id": str(case.get("description", test_index)),
                "method": method,
                "y_true": y_true,
                "y_pred": y_pred,
                "reported_r2": result.get("r2"),
                "reported_rmse": result.get("rmse"),
            }, rtol=1e-7, atol=0.0)
            item.update({
                "prediction_component": component_name,
                "prediction_sha256": component["sha256"],
                "target_sha256": dataset["y_true_sha256"],
                "feature_matrix_sha256": dataset["X_sha256"],
                "metric_scope": (
                    metadata.get("headline_r2_scope")
                    or metadata.get("benchmark_metric_row_scope")
                    or "full_input_rows; method-specific scope not separately labelled"
                ),
                "metric_verification_status_before_audit": metadata.get("metric_verification_status"),
            })
            audited.append(item)
    if len(audited) != 6 * len(tests):
        raise ValueError("audit record count does not equal six methods per case")
    return {
        "schema_version": "exp2_protocol_metric_audit_result_v1",
        "source_protocol": path.name,
        "git_sha": payload.get("run_metadata", {}).get("git_sha"),
        "case_count": len(tests),
        "method_metric_count": len(audited),
        "all_metrics_match": True,
        "results": audited,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("protocol", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit_protocol(args.protocol)
    rendered = json.dumps(result, indent=2, allow_nan=False) + "\n"
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
