#!/usr/bin/env python3
"""Independently recompute metrics from aligned, persisted prediction vectors.

Input schema: exp2_metric_audit_input_v1. Each record contains case_id,
method, y_true, y_pred, and optional reported_r2/reported_rmse. Missing vectors,
non-finite values, shape mismatches, or duplicate case/method pairs fail closed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def _load(path: Path) -> dict:
    def reject_constant(value: str):
        raise ValueError(f"non-standard JSON constant {value!r}")
    payload = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)
    if not isinstance(payload, dict) or payload.get("schema_version") != "exp2_metric_audit_input_v1":
        raise ValueError("input must use schema_version='exp2_metric_audit_input_v1'")
    records = payload.get("records")
    if not isinstance(records, list) or not records:
        raise ValueError("input records must be a non-empty list")
    return payload


def audit_record(record: dict) -> dict:
    if not isinstance(record, dict):
        raise ValueError("each record must be an object")
    for key in ("case_id", "method", "y_true", "y_pred"):
        if key not in record:
            raise ValueError(f"record missing required field {key!r}")
    y_true = np.asarray(record["y_true"], dtype=np.float64).reshape(-1)
    y_pred = np.asarray(record["y_pred"], dtype=np.float64).reshape(-1)
    if y_true.size < 2 or y_true.shape != y_pred.shape:
        raise ValueError("y_true/y_pred must have the same length >= 2")
    if not np.isfinite(y_true).all() or not np.isfinite(y_pred).all():
        raise ValueError("prediction vectors contain non-finite values")
    residual = y_true - y_pred
    rmse = float(np.sqrt(np.mean(np.square(residual))))
    denominator = float(np.sum(np.square(y_true - np.mean(y_true))))
    if denominator == 0.0:
        raise ValueError("R2 undefined: target vector has zero variance")
    r2 = float(1.0 - np.sum(np.square(residual)) / denominator)
    result = {
        "case_id": str(record["case_id"]),
        "method": str(record["method"]),
        "row_count": int(y_true.size),
        "recomputed_r2": r2,
        "recomputed_rmse": rmse,
    }
    for source, computed in (("reported_r2", r2), ("reported_rmse", rmse)):
        if record.get(source) is not None:
            reported = float(record[source])
            if not np.isfinite(reported):
                raise ValueError(f"{source} is non-finite")
            result[source] = reported
            result[source + "_abs_delta"] = abs(reported - computed)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--rtol", type=float, default=1e-7)
    parser.add_argument("--atol", type=float, default=1e-12)
    args = parser.parse_args()
    if args.rtol < 0 or args.atol < 0:
        raise SystemExit("tolerances must be non-negative")
    payload = _load(args.input)
    results = []
    seen = set()
    for record in payload["records"]:
        result = audit_record(record)
        key = (result["case_id"], result["method"])
        if key in seen:
            raise ValueError(f"duplicate case/method record: {key}")
        seen.add(key)
        for metric in ("r2", "rmse"):
            reported_key = "reported_" + metric
            if reported_key in result and not np.isclose(
                result[reported_key], result["recomputed_" + metric],
                rtol=args.rtol, atol=args.atol,
            ):
                raise ValueError(
                    f"{key}: {metric} mismatch; reported={result[reported_key]!r}, "
                    f"recomputed={result['recomputed_' + metric]!r}"
                )
        results.append(result)
    output = {
        "schema_version": "exp2_metric_audit_result_v1",
        "input": str(args.input),
        "record_count": len(results),
        "tolerances": {"rtol": args.rtol, "atol": args.atol},
        "results": results,
    }
    rendered = json.dumps(output, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
