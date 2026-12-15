from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "analysis" / "audit_exp2_feynman_extrap.py"
SPEC = importlib.util.spec_from_file_location("exp2_feynman_audit", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_audit_separates_success_exclusion_and_far_metric_validity():
    rows = [
        {
            "domain": "feynman_biology", "method": "symbolic", "success": True,
            "formula": "x + 1", "extrap_r2_far": 0.99, "extrap_rmse_far": 0.01,
        },
        {
            "domain": "feynman_biology", "method": "symbolic", "success": True,
            "formula": "N/A", "provenance_status": "unverified_no_formula",
            "exclude_from_reported_results": True,
            "extrap_r2_far": None, "extrap_rmse_far": None,
        },
        {
            "domain": "feynman_magnetism", "method": "baseline", "success": False,
            "formula": "x", "extrap_r2_far": "-Infinity", "extrap_rmse_far": 1e40,
        },
        {
            "domain": "feynman_magnetism", "method": "baseline", "success": True,
            "formula": "x", "extrap_r2_far": -0.5, "extrap_rmse_far": 2.0,
        },
    ]
    report = MODULE.audit_rows(rows)

    assert report["record_count"] == 4
    assert report["domain_count"] == 2
    assert report["method_count"] == 2
    assert report["success_count"] == 3
    assert report["failed_count"] == 1
    assert report["excluded_count"] == 1
    assert report["unverified_or_missing_formula_count"] == 1
    assert report["missing_far_metric_count"] == 1
    assert report["nonfinite_far_metric_count"] == 1
    assert report["negative_far_r2_count"] == 1


def test_excluded_rows_do_not_contribute_to_method_far_medians():
    report = MODULE.audit_rows([
        {
            "domain": "d", "method": "m", "success": True, "formula": "x",
            "extrap_r2_far": 0.8, "extrap_rmse_far": 0.2,
        },
        {
            "domain": "d", "method": "m", "success": True, "formula": "N/A",
            "exclude_from_reported_results": True,
            "extrap_r2_far": 1.0, "extrap_rmse_far": 0.0,
        },
    ])
    item = report["method_summary"][0]
    assert item["valid_far_metric_records"] == 1
    assert item["median_far_r2"] == 0.8
    assert item["median_far_rmse"] == 0.2


def test_markdown_calls_out_nonpublication_status():
    report = MODULE.audit_rows([])
    rendered = MODULE.render_markdown(report)
    assert "Descriptive audit" in rendered
    assert "do not interpret training success" in rendered.lower()
