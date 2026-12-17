from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "aggregate_exp2_feynman_extrap_shards.py"
SPEC = importlib.util.spec_from_file_location("exp2_extrap_aggregate", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _write_shard(root: Path, shard: int, domains: list[str], *, run_id: str = "900", run_attempt: str = "1", git_sha: str = "a" * 40) -> Path:
    path = root / f"results-exp2_feynman_extrap-shard{shard}"
    path.mkdir(parents=True)
    protocol_name = f"protocol_core_extrap_test_shard{shard}.json"
    protocol_path = path / protocol_name
    protocol_path.write_text(json.dumps({
        "total_tests": len(domains),
        "tests": [{"domain": domain} for domain in domains],
    }))
    rows = [
        {"domain": domain, "test": f"test-{domain}", "method": "m", "success": True}
        for domain in domains
    ]
    (path / "benchmark_results_extrap.json").write_text(json.dumps(rows))
    discovery_sidecar = path / "discovery_reports_extrap.json"
    discovery_sidecar.write_text(json.dumps({
        "schema_version": "exp2_discovery_report_artifact_v1",
        "report_count": 0,
        "records": [],
    }))
    diagnostics_sidecar = path / "exp2_gate_diagnostics.json"
    diagnostics_sidecar.write_text(json.dumps({
        "schema_version": "exp2_gate_diagnostics_v1",
        "report_count": 0,
    }))
    (path / "exp2_extrap_summary.json").write_text(json.dumps({
        "step": "exp2_feynman_extrap",
        "worker_outputs_complete": True,
        "status": "complete",
        "shard": str(shard),
        "run_id": run_id,
        "run_attempt": run_attempt,
        "git_sha": git_sha,
        "expected_domains": domains,
        "expected_method_equation_rows": len(rows),
        "benchmark_row_count": len(rows),
        "protocol_files": [{
            "file": protocol_name,
            "sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
            "bytes": protocol_path.stat().st_size,
            "domain": domains[0],
            "equations": len(domains),
        }],
        "discovery_report_artifact": {
            "file": "discovery_reports_extrap.json",
            "status": "present",
            "sha256": hashlib.sha256(discovery_sidecar.read_bytes()).hexdigest(),
            "bytes": discovery_sidecar.stat().st_size,
            "report_count": 0,
        },
        "gate_diagnostics_artifact": {
            "file": "exp2_gate_diagnostics.json",
            "status": "present",
            "sha256": hashlib.sha256(diagnostics_sidecar.read_bytes()).hexdigest(),
            "bytes": diagnostics_sidecar.stat().st_size,
            "report_count": 0,
        },
    }))
    return path

def test_aggregator_requires_exactly_three_worker_artifacts(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _write_shard(artifacts, 0, ["feynman_biology"])
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "exactly 3 worker artifacts" in str(exc)
    else:
        raise AssertionError("two missing workers must fail aggregation")


def test_aggregator_rejects_duplicate_domain_ownership(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _write_shard(artifacts, 0, ["feynman_biology"])
    _write_shard(artifacts, 1, ["feynman_biology"])
    _write_shard(artifacts, 2, ["feynman_chemistry"])
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "duplicate domain ownership" in str(exc)
    else:
        raise AssertionError("overlapping shard ownership must fail aggregation")


def test_aggregator_rejects_incomplete_domain_union(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _write_shard(artifacts, 0, ["feynman_biology"])
    _write_shard(artifacts, 1, ["feynman_chemistry"])
    _write_shard(artifacts, 2, ["feynman_optics"])
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "worker domain union mismatch" in str(exc)
    else:
        raise AssertionError("incomplete domain coverage must fail aggregation")



def test_aggregator_rejects_shards_from_different_actions_runs(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _write_shard(artifacts, 0, ["feynman_biology"])
    _write_shard(artifacts, 1, ["feynman_chemistry"], run_id="901")
    _write_shard(artifacts, 2, ["feynman_optics"])
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "same Actions run/attempt/commit" in str(exc)
    else:
        raise AssertionError("shards from different Actions runs must never be combined")


def test_aggregator_rejects_shard_identity_mismatch(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _write_shard(artifacts, 0, ["feynman_biology"])
    shard1 = _write_shard(artifacts, 1, ["feynman_chemistry"])
    summary_path = shard1 / "exp2_extrap_summary.json"
    summary = json.loads(summary_path.read_text())
    summary["shard"] = "0"
    summary_path.write_text(json.dumps(summary))
    _write_shard(artifacts, 2, ["feynman_optics"])
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "does not match artifact shard" in str(exc)
    else:
        raise AssertionError("mislabelled shard artifacts must fail closed")


def test_aggregator_rejects_protocol_manifest_tampering(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    shard0 = _write_shard(artifacts, 0, ["feynman_biology"])
    _write_shard(artifacts, 1, ["feynman_chemistry"])
    _write_shard(artifacts, 2, ["feynman_optics"])
    protocol = next(shard0.glob("protocol_core_extrap_*.json"))
    protocol.write_text('{"tests": []}')
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "protocol manifest integrity mismatch" in str(exc)
    else:
        raise AssertionError("modified protocol files must fail their recorded SHA-256")


def test_aggregator_rejects_benchmark_row_count_mismatch(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    shard0 = _write_shard(artifacts, 0, ["feynman_biology"])
    _write_shard(artifacts, 1, ["feynman_chemistry"])
    _write_shard(artifacts, 2, ["feynman_optics"])
    summary_path = shard0 / "exp2_extrap_summary.json"
    summary = json.loads(summary_path.read_text())
    summary["expected_method_equation_rows"] = 2
    summary_path.write_text(json.dumps(summary))
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "benchmark row count" in str(exc)
    else:
        raise AssertionError("truncated benchmark outputs must fail closed")



def test_strict_json_loader_rejects_nan_and_infinite_values(tmp_path: Path) -> None:
    for payload in ('{"score": NaN}', '{"score": Infinity}', '{"score": -Infinity}', '{"score": 1e999}'):
        source = tmp_path / "invalid.json"
        source.write_text(payload, encoding="utf-8")
        try:
            MODULE._load(source)
        except ValueError:
            pass
        else:
            raise AssertionError(f"non-standard/non-finite JSON must be rejected: {payload}")


def test_aggregator_rejects_duplicate_benchmark_identities(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    shard0 = _write_shard(artifacts, 0, ["feynman_biology"])
    _write_shard(artifacts, 1, ["feynman_chemistry"])
    _write_shard(artifacts, 2, ["feynman_optics"])
    benchmark = shard0 / "benchmark_results_extrap.json"
    rows = json.loads(benchmark.read_text())
    rows.append(dict(rows[0]))
    benchmark.write_text(json.dumps(rows))
    summary_path = shard0 / "exp2_extrap_summary.json"
    summary = json.loads(summary_path.read_text())
    summary["expected_method_equation_rows"] += 1
    summary["benchmark_row_count"] += 1
    summary_path.write_text(json.dumps(summary))
    try:
        MODULE.aggregate(artifacts, tmp_path / "out", tmp_path / "started")
    except ValueError as exc:
        assert "duplicate method/equation identities" in str(exc)
    else:
        raise AssertionError("duplicate benchmark identities must fail closed")


def test_aggregator_preflight_failure_does_not_delete_existing_aggregate(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _write_shard(artifacts, 0, ["feynman_biology"])
    _write_shard(artifacts, 1, ["feynman_chemistry"])
    _write_shard(artifacts, 2, ["feynman_optics"])
    output = tmp_path / "out"
    output.mkdir()
    sentinel = output / "benchmark_results_extrap.json"
    sentinel.write_text('{"preserve": true}', encoding="utf-8")
    try:
        MODULE.aggregate(artifacts, output, tmp_path / "started")
    except ValueError:
        pass
    else:
        raise AssertionError("incomplete domain coverage must fail")
    assert sentinel.read_text(encoding="utf-8") == '{"preserve": true}'
