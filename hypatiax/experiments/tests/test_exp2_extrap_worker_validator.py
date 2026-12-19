from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ci" / "validate_exp2_extrap_worker.py"
SPEC = importlib.util.spec_from_file_location("exp2_extrap_worker_validator", SCRIPT)
assert SPEC and SPEC.loader
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)

METHODS = [f"method_{i}" for i in range(1, 7)]


def _report():
    candidate = {
        "candidate_id": "candidate-1",
        "expression": "x",
        "normalized_expression": "x",
        "source": "pysr_search",
        "search_strategy": "offline-test",
        "seed": 42,
        "constraint_outcomes": [],
        "metrics": {"pareto_selection": {
            "eligible_for_pareto": False,
            "eligibility_reasons": ["insufficient_fold_evidence"],
        }},
        "rejection_reasons": ["insufficient_fold_evidence"],
        "eligible": False,
    }
    return {
        "schema_version": "discovery_contract_v1",
        "status": "no_credible_candidate",
        "selected_candidate_id": None,
        "pareto_candidate_ids": [],
        "candidates": [candidate],
        "failure_reasons": ["No eligible candidate."],
        "provenance": {"selection_data_scope": "training_region_only"},
        "far_evaluation": {},
        "far_evaluation_used_for_selection": False,
    }


def _fixture(output_dir: Path, *, include_report: bool = True):
    marker = output_dir / "run-start"
    marker.write_text("start", encoding="utf-8")
    os.utime(marker, (1, 1))
    results = {}
    flat = []
    for method in METHODS:
        result = {"success": True, "formula": "x"}
        if include_report and method == METHODS[0]:
            result["discovery_report"] = _report()
        results[method] = result
        flat.append({
            "domain": "feynman_mechanics",
            "test": "equation_1",
            "method": method,
            "success": True,
            "extrap_r2_far": 0.9,
            "extrap_rmse_far": 0.1,
        })
    protocol = {
        "methods": METHODS,
        "total_tests": 1,
        "tests": [{
            "domain": "feynman_mechanics",
            "description": "equation_1",
            "results": results,
            "extrap_r2_far": {method: 0.9 for method in METHODS},
            "extrap_rmse_far": {method: 0.1 for method in METHODS},
            "extrap_n_train": 20,
            "extrap_n_test": 5,
        }],
    }
    protocol_path = output_dir / "protocol_core_extrap_fixture.json"
    protocol_path.write_text(json.dumps(protocol), encoding="utf-8")
    os.utime(protocol_path, None)
    benchmark_path = output_dir / "benchmark_results_extrap.json"
    benchmark_path.write_text(json.dumps(flat), encoding="utf-8")
    os.utime(benchmark_path, None)
    return marker


def test_worker_persists_complete_discovery_report_and_hashes_sidecar(tmp_path):
    marker = _fixture(tmp_path)
    summary = validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    artifact = summary["discovery_report_artifact"]
    assert artifact["report_count"] == 1
    assert artifact["status"] == "present"
    sidecar = json.loads((tmp_path / artifact["file"]).read_text(encoding="utf-8"))
    assert sidecar["records"][0]["discovery_report"] == _report()
    assert sidecar["records"][0]["method"] == METHODS[0]
    assert sidecar["selection_boundary"]["far_evaluation_used_for_selection"] is False
    assert len(artifact["sha256"]) == 64


def test_worker_writes_explicit_empty_report_artifact_for_legacy_results(tmp_path):
    marker = _fixture(tmp_path, include_report=False)
    summary = validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    artifact = summary["discovery_report_artifact"]
    assert artifact["report_count"] == 0
    assert artifact["status"] == "no_typed_discovery_reports"
    sidecar = json.loads((tmp_path / artifact["file"]).read_text(encoding="utf-8"))
    assert sidecar["records"] == []


def test_worker_rejects_report_that_does_not_seal_far_evaluation(tmp_path):
    marker = _fixture(tmp_path)
    protocol_path = tmp_path / "protocol_core_extrap_fixture.json"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    protocol["tests"][0]["results"][METHODS[0]]["discovery_report"][
        "far_evaluation_used_for_selection"
    ] = True
    protocol_path.write_text(json.dumps(protocol), encoding="utf-8")
    os.utime(protocol_path, None)
    try:
        validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    except ValueError as exc:
        assert "far evaluation as unused" in str(exc)
    else:
        raise AssertionError("worker accepted a discovery report with a far-selection flag")


def _rewrite_flat(output_dir: Path, mutate):
    path = output_dir / "benchmark_results_extrap.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    mutate(rows)
    path.write_text(json.dumps(rows), encoding="utf-8")
    os.utime(path, None)


def test_worker_rejects_unexpected_flat_method_equation_rows(tmp_path):
    marker = _fixture(tmp_path)
    _rewrite_flat(tmp_path, lambda rows: rows.append({
        "domain": "unexpected_domain",
        "test": "equation_1",
        "method": METHODS[0],
        "success": True,
        "extrap_r2_far": 0.9,
        "extrap_rmse_far": 0.1,
    }))
    try:
        validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    except ValueError as exc:
        assert "unexpected method/equation identity" in str(exc)
    else:
        raise AssertionError("worker accepted an unexpected flat benchmark row")


def test_worker_rejects_duplicate_expected_flat_rows(tmp_path):
    marker = _fixture(tmp_path)
    _rewrite_flat(tmp_path, lambda rows: rows.append(dict(rows[0])))
    try:
        validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    except ValueError as exc:
        assert "duplicates" in str(exc)
    else:
        raise AssertionError("worker accepted a duplicate flat benchmark row")


def test_worker_rejects_flat_metrics_that_disagree_with_protocol(tmp_path):
    marker = _fixture(tmp_path)
    _rewrite_flat(tmp_path, lambda rows: rows[0].update(extrap_rmse_far=9.9))
    try:
        validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    except ValueError as exc:
        assert "differs from its protocol record" in str(exc)
    else:
        raise AssertionError("worker accepted flat metrics that disagree with protocol output")


def test_nonfinite_error_names_file_and_sanitizer_fixes_it(tmp_path):
    import pytest
    import importlib.util, pathlib
    root = pathlib.Path(__file__).resolve().parents[3] / "scripts" / "ci"
    spec = importlib.util.spec_from_file_location("sanitize_nonfinite_json", root / "sanitize_nonfinite_json.py")
    san = importlib.util.module_from_spec(spec); spec.loader.exec_module(san)
    f = tmp_path / "protocol_core_extrap_1.json"
    f.write_text('{"tests": [{"r2": NaN}]}')
    with pytest.raises(ValueError, match="protocol_core_extrap_1.json"):
        validator._load_strict_json(f)
    assert san.sanitize(tmp_path) == 1
    assert validator._load_strict_json(f) == {"tests": [{"r2": None}]}


def test_worker_ignores_protocol_files_for_unassigned_domains(tmp_path):
    """Stale committed/imported files for other domains must not count."""
    marker = _fixture(tmp_path)
    foreign = json.loads((tmp_path / "protocol_core_extrap_fixture.json").read_text())
    for test in foreign["tests"]:
        test["domain"] = "feynman_optics"
    (tmp_path / "protocol_core_extrap_20261215_old.json").write_text(
        json.dumps(foreign), encoding="utf-8"
    )
    summary = validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    assert summary["ignored_foreign_protocol_files"] == ["protocol_core_extrap_20261215_old.json"]
    assert summary["expected_domains"] == ["feynman_mechanics"]


def test_worker_drops_flat_rows_for_unassigned_domains(tmp_path):
    marker = _fixture(tmp_path)
    bench = tmp_path / "benchmark_results_extrap.json"
    rows = json.loads(bench.read_text())
    stale = dict(rows[0], domain="feynman_probability", test="old_equation")
    bench.write_text(json.dumps(rows + [stale]), encoding="utf-8")
    shard = tmp_path / "benchmark_results_extrap_shard2.json"
    shard.write_text(json.dumps(rows + [stale]), encoding="utf-8")
    summary = validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    assert summary["ignored_foreign_benchmark_rows"] == 1
    for path in (bench, shard):
        assert {r["domain"] for r in json.loads(path.read_text())} == {"feynman_mechanics"}


def test_worker_ignores_stale_foreign_protocol_file_with_nan(tmp_path):
    marker = _fixture(tmp_path)
    (tmp_path / "protocol_core_extrap_20260812_old.json").write_text(
        '{"tests": [{"domain": "feynman_optics", "r2": NaN}]}', encoding="utf-8"
    )
    summary = validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])
    assert "protocol_core_extrap_20260812_old.json" in summary["ignored_foreign_protocol_files"]


def test_worker_still_rejects_nan_in_assigned_domain_file(tmp_path):
    import pytest
    marker = _fixture(tmp_path)
    (tmp_path / "protocol_core_extrap_20260812_bad.json").write_text(
        '{"tests": [{"domain": "feynman_mechanics", "r2": NaN}]}', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="non-standard JSON numeric token"):
        validator.validate_worker_outputs(tmp_path, marker, ["feynman_mechanics"])


def _validator_module():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "validate_exp2_extrap_worker.py"
    spec = importlib.util.spec_from_file_location("_v_equiv", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_method_equivalence_flags_identical_methods_and_inert_residual():
    mod = _validator_module()
    rows = []
    for t, far in (("e1", 1.0), ("e2", -5.0)):
        rows.append({"method": "PureLLM Baseline (core)", "test": t, "extrap_r2_far": far})
        rows.append({"method": "EnhancedHybrid", "test": t, "extrap_r2_far": far,
                     "residual_correction_applied": t == "e1"})
        rows.append({"method": "ImprovedNN", "test": t, "extrap_r2_far": 0.9})
    out = mod._method_equivalence(rows)
    assert "EnhancedHybrid == PureLLM Baseline (core)" in out["fully_identical_pairs"]
    assert not any("ImprovedNN" in p for p in out["fully_identical_pairs"])
    assert out["residual_correction"]["EnhancedHybrid"] == {
        "applied_equations": 1, "max_abs_far_r2_change_vs_pure_llm": 0.0}


def test_run_metadata_collected_and_validated():
    from hypatiax.core.run_metadata import collect_run_metadata, missing_required
    meta = collect_run_metadata()
    assert missing_required(meta) == []
    assert meta["llm"]["model"] and meta["prompt_source_sha256"]
    assert "git_sha" in missing_required({})
