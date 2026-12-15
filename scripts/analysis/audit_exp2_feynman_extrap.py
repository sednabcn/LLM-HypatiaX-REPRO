#!/usr/bin/env python3
"""Create a provenance-aware audit of committed Exp2 Feynman extrapolation results.

This is a read-only analysis tool. It never modifies benchmark inputs, checkpoints,
or experiment outputs. Non-standard JSON numbers (NaN/Infinity) are retained as
invalid metric markers and are never treated as successful numeric scores.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def _parse_constant(token: str) -> str:
    return token


def _finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def audit_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("benchmark input must be a JSON array of objects")

    domains = sorted({str(row.get("domain", "UNKNOWN")) for row in rows})
    methods = sorted({str(row.get("method", "UNKNOWN")) for row in rows})
    by_method: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_method[str(row.get("method", "UNKNOWN"))].append(row)

    excluded = [row for row in rows if row.get("exclude_from_reported_results") is True]
    unverified = [
        row for row in rows
        if row.get("provenance_status") == "unverified_no_formula"
        or not isinstance(row.get("formula"), str)
        or not row.get("formula", "").strip()
        or row.get("formula") == "N/A"
    ]
    failed = [row for row in rows if row.get("success") is not True]
    far_missing = [
        row for row in rows
        if row.get("extrap_r2_far") is None or row.get("extrap_rmse_far") is None
    ]
    far_nonfinite = [
        row for row in rows
        if (
            ("extrap_r2_far" in row and not _finite_number(row.get("extrap_r2_far"))
             and row.get("extrap_r2_far") is not None)
            or ("extrap_rmse_far" in row and not _finite_number(row.get("extrap_rmse_far"))
                and row.get("extrap_rmse_far") is not None)
        )
    ]
    negative_far_r2 = [
        row for row in rows
        if _finite_number(row.get("extrap_r2_far")) and row["extrap_r2_far"] < 0
    ]

    def median(values: list[float]) -> float | None:
        ordered = sorted(values)
        if not ordered:
            return None
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2

    method_summary = []
    for method in methods:
        subset = by_method[method]
        valid_far = [
            row for row in subset
            if _finite_number(row.get("extrap_r2_far"))
            and _finite_number(row.get("extrap_rmse_far"))
            and row.get("exclude_from_reported_results") is not True
        ]
        r2_values = [float(row["extrap_r2_far"]) for row in valid_far]
        rmse_values = [float(row["extrap_rmse_far"]) for row in valid_far]
        method_summary.append({
            "method": method,
            "records": len(subset),
            "successful_records": sum(row.get("success") is True for row in subset),
            "failed_records": sum(row.get("success") is not True for row in subset),
            "excluded_records": sum(row.get("exclude_from_reported_results") is True for row in subset),
            "non_placeholder_formula_records": sum(
                isinstance(row.get("formula"), str)
                and bool(row.get("formula", "").strip())
                and row.get("formula") != "N/A"
                and row.get("provenance_status") != "unverified_no_formula"
                and row.get("exclude_from_reported_results") is not True
                for row in subset
            ),
            "valid_far_metric_records": len(valid_far),
            "median_far_r2": median(r2_values),
            "median_far_rmse": median(rmse_values),
            "negative_far_r2_records": sum(
                _finite_number(row.get("extrap_r2_far")) and row["extrap_r2_far"] < 0
                for row in subset
            ),
        })

    issues = []
    if failed:
        issues.append({"code": "failed_records", "count": len(failed)})
    if excluded:
        issues.append({"code": "explicitly_excluded_records", "count": len(excluded)})
    if unverified:
        issues.append({"code": "unverified_or_missing_formula_records", "count": len(unverified)})
    if far_missing:
        issues.append({"code": "missing_far_metrics", "count": len(far_missing)})
    if far_nonfinite:
        issues.append({"code": "nonfinite_far_metrics", "count": len(far_nonfinite)})
    if negative_far_r2:
        issues.append({"code": "negative_far_r2", "count": len(negative_far_r2)})

    return {
        "schema_version": "1.0",
        "record_count": len(rows),
        "domain_count": len(domains),
        "domains": domains,
        "method_count": len(methods),
        "methods": methods,
        "success_count": sum(row.get("success") is True for row in rows),
        "failed_count": len(failed),
        "excluded_count": len(excluded),
        "unverified_or_missing_formula_count": len(unverified),
        "missing_far_metric_count": len(far_missing),
        "nonfinite_far_metric_count": len(far_nonfinite),
        "negative_far_r2_count": len(negative_far_r2),
        "method_summary": method_summary,
        "issues": issues,
        "interpretation": (
            "Descriptive audit only. Do not interpret training success as far-extrapolation "
            "success. Excluded or unverified formula rows are not evidence of verified discovery. "
            "Missing/non-finite far metrics are not scored."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Exp2 Feynman extrapolation results audit",
        "",
        "> Descriptive audit of existing records; no experiment was run and no input was changed.",
        "",
        f"- Records: {report['record_count']}",
        f"- Domains: {report['domain_count']}",
        f"- Methods: {report['method_count']}",
        f"- Successful records (training/task success flag): {report['success_count']}",
        f"- Failed records: {report['failed_count']}",
        f"- Explicitly excluded records: {report['excluded_count']}",
        f"- Unverified/missing formula records: {report['unverified_or_missing_formula_count']}",
        f"- Missing far-metric records: {report['missing_far_metric_count']}",
        f"- Non-finite far-metric records: {report['nonfinite_far_metric_count']}",
        f"- Negative far-R² records: {report['negative_far_r2_count']}",
        "",
        "## Per-method summary",
        "",
        "| Method | Records | Excluded | Verified formulas | Valid far metrics | Median far R² | Median far RMSE | Negative far R² |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in report["method_summary"]:
        r2 = "n/a" if item["median_far_r2"] is None else f"{item['median_far_r2']:.8g}"
        rmse = "n/a" if item["median_far_rmse"] is None else f"{item['median_far_rmse']:.8g}"
        lines.append(
            f"| {item['method']} | {item['records']} | {item['excluded_records']} "
            f"| {item['non_placeholder_formula_records']} | {item['valid_far_metric_records']} "
            f"| {r2} | {rmse} | {item['negative_far_r2_records']} |"
        )
    lines.extend(["", "## Audit flags", ""])
    if report["issues"]:
        for issue in report["issues"]:
            lines.append(f"- `{issue['code']}`: {issue['count']}")
    else:
        lines.append("- No structural audit flags.")
    lines.extend(["", report["interpretation"], ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-md", type=Path)
    args = parser.parse_args()
    rows = json.loads(args.input.read_text(encoding="utf-8"), parse_constant=_parse_constant)
    report = audit_rows(rows)
    encoded = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(encoded, encoding="utf-8")
    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(render_markdown(report), encoding="utf-8")
    if not args.output_json and not args.output_md:
        print(render_markdown(report))


if __name__ == "__main__":
    main()
