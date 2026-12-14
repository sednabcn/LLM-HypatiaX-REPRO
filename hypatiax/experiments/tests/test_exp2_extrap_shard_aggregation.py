from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "aggregate_exp2_feynman_extrap_shards.py"
SPEC = importlib.util.spec_from_file_location("exp2_extrap_aggregate", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _write_shard(root: Path, shard: int, domains: list[str]) -> Path:
    path = root / f"results-exp2_feynman_extrap-shard{shard}"
    path.mkdir(parents=True)
    protocol_name = f"protocol_core_extrap_test_shard{shard}.json"
    (path / "exp2_extrap_summary.json").write_text(json.dumps({
        "worker_outputs_complete": True,
        "status": "complete",
        "expected_domains": domains,
        "protocol_files": [{"file": protocol_name}],
    }))
    (path / protocol_name).write_text(json.dumps({
        "tests": [{"domain": domain} for domain in domains],
    }))
    (path / "benchmark_results_extrap.json").write_text(json.dumps([
        {"domain": domain, "test": f"test-{domain}", "method": "m"}
        for domain in domains
    ]))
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
