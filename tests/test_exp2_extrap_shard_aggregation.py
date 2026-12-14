from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CI_SCRIPTS = ROOT / "scripts" / "ci"
sys.path.insert(0, str(CI_SCRIPTS))
SPEC = importlib.util.spec_from_file_location(
    "aggregate_exp2_extrap_shards", CI_SCRIPTS / "aggregate_exp2_extrap_shards.py"
)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

DOMAINS = [
    "feynman_biology", "feynman_chemistry", "feynman_electrochemistry",
    "feynman_electromagnetism", "feynman_electrostatics", "feynman_magnetism",
    "feynman_mechanics", "feynman_optics", "feynman_probability",
    "feynman_quantum", "feynman_thermodynamics",
]


def test_aggregate_requires_the_complete_domain_registry(tmp_path):
    with pytest.raises(ValueError, match="11 unique Feynman domains"):
        module.aggregate(tmp_path / "shards", tmp_path / "out", DOMAINS[:-1])


def test_aggregate_rejects_missing_domain_shard_artifacts(tmp_path):
    shards = tmp_path / "shards"
    shards.mkdir()
    for shard in range(10):
        (shards / f"results-exp2_feynman_extrap-shard{shard}").mkdir()
    with pytest.raises(ValueError, match="expected artifacts or committed checkpoints"):
        module.aggregate(shards, tmp_path / "out", DOMAINS)


def test_aggregate_rejects_shard_domain_identity_mismatch_before_merge(tmp_path):
    shards = tmp_path / "shards"
    shards.mkdir()
    for shard, domain in enumerate(DOMAINS):
        artifact = shards / f"results-exp2_feynman_extrap-shard{shard}"
        artifact.mkdir()
        benchmark_path = artifact / "benchmark_results_extrap.json"
        protocol_path = artifact / f"protocol_core_extrap_{shard}.json"
        benchmark_path.write_text('[{"domain": "wrong_domain"}]')
        protocol_path.write_text("{}")
        (artifact / "exp2_extrap_summary.json").write_text(
            json.dumps({
                "worker_outputs_complete": True,
                "status": "complete",
                "expected_domains": ["wrong_domain"],
                "protocol_files": [{
                    "file": protocol_path.name,
                    "sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
                }],
                "benchmark_file": {
                    "sha256": hashlib.sha256(benchmark_path.read_bytes()).hexdigest(),
                },
            })
        )
    with pytest.raises(ValueError, match="summary reports"):
        module.aggregate(shards, tmp_path / "out", DOMAINS)
