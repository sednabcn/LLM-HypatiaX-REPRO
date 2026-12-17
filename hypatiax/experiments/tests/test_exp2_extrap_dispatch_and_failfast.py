from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dispatch = _load(ROOT / "scripts/ci/exp2_extrap_dispatch.py", "exp2_extrap_dispatch")
validator = _load(
    ROOT / "scripts/ci/validate_exp2_extrap_worker.py",
    "exp2_extrap_validator_failfast",
)


def test_runtime_dispatch_is_deterministic_disjoint_and_complete():
    domains = [
        "feynman_biology", "feynman_chemistry", "feynman_electrochemistry",
        "feynman_electromagnetism", "feynman_electrostatics",
        "feynman_magnetism", "feynman_mechanics", "feynman_optics",
        "feynman_probability", "feynman_quantum", "feynman_thermodynamics",
    ]
    shards, loads = dispatch.balance_domains(domains, 3)
    again, again_loads = dispatch.balance_domains(domains, 3)
    assert shards == again
    assert loads == again_loads
    flattened = [domain for shard in shards for domain in shard]
    assert len(flattened) == len(domains)
    assert set(flattened) == set(domains)
    assert all(shard == sorted(shard, key=domains.index) for shard in shards)
    assert max(loads) - min(loads) < 80


def test_runtime_dispatch_rejects_duplicate_domains_and_invalid_worker_count():
    try:
        dispatch.balance_domains(["feynman_quantum", "feynman_quantum"], 3)
    except ValueError as exc:
        assert "unique" in str(exc)
    else:
        raise AssertionError("duplicate domain IDs were accepted")
    try:
        dispatch.balance_domains(["feynman_quantum"], 0)
    except ValueError as exc:
        assert "positive" in str(exc)
    else:
        raise AssertionError("zero worker count was accepted")


def _failure_report():
    return {
        "schema_version": "discovery_contract_v1",
        "status": "no_credible_candidate",
        "candidates": [],
        "selected_candidate_id": None,
        "pareto_candidate_ids": [],
        "failure_reasons": ["No candidate passed the training-only gate."],
        "provenance": {"selection_data_scope": "training_region_only"},
        "far_evaluation": {},
        "far_evaluation_used_for_selection": False,
    }


def _write_domain_protocol(path: Path, *, include_report: bool):
    methods = [
        validator.REQUIRED_DISCOVERY_REPORT_METHOD,
        "method_2", "method_3", "method_4", "method_5", "method_6",
    ]
    results = {
        method: {"success": False, "error": "NO_CREDIBLE_CANDIDATE"}
        for method in methods
    }
    if include_report:
        results[validator.REQUIRED_DISCOVERY_REPORT_METHOD].update({
            "discovery_report": _failure_report(),
            "metadata": {"discovery_problem_contract": {"active": True}},
        })
    payload = {
        "methods": methods,
        "total_tests": 1,
        "tests": [{
            "domain": "feynman_quantum",
            "description": "Gaussian density",
            "results": results,
        }],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_domain_validator_accepts_a_structured_failure_report(tmp_path):
    protocol = tmp_path / "protocol_core_extrap_quantum.json"
    _write_domain_protocol(protocol, include_report=True)
    result = validator.validate_domain_discovery_contract(tmp_path, "feynman_quantum")
    assert result["equations_checked"] == 1
    assert result["domain"] == "feynman_quantum"


def test_domain_validator_fails_fast_when_report_is_missing(tmp_path):
    protocol = tmp_path / "protocol_core_extrap_quantum.json"
    _write_domain_protocol(protocol, include_report=False)
    try:
        validator.validate_domain_discovery_contract(tmp_path, "feynman_quantum")
    except ValueError as exc:
        assert "completed without the required DiscoveryReport" in str(exc)
    else:
        raise AssertionError("domain validator accepted a missing DiscoveryReport")


def test_v50_2_adapter_always_attaches_failure_report(monkeypatch):
    """A failed V50.2 result must carry a typed report so one bad equation
    cannot invalidate an entire multi-hour shard."""
    import numpy as np
    from hypatiax.experiments.benchmarks import run_comparative_suite_benchmark_v2 as suite

    method = suite.HybridSystemV50_2Method.__new__(suite.HybridSystemV50_2Method)
    method.name = "HybridDiscoverySystem v50_2 (tools)"

    def _boom(*args, **kwargs):
        raise RuntimeError("TRAINING_ACCEPTANCE_FAILED: synthetic")

    monkeypatch.setattr(method, "_run_unguarded", _boom, raising=False)
    result = method.run("d", np.zeros((3, 1)), np.zeros(3), ["x"], {})
    report = result.metadata["discovery_report"]
    assert result.success is False
    assert report["status"] == "no_credible_candidate"
    assert report["far_evaluation_used_for_selection"] is False
    assert report["candidates"] == [] and report["selected_candidate_id"] is None
    assert validator._discovery_report_from_result({"metadata": result.metadata}) is not None


def test_resume_checkpoint_writes_nonfinite_metrics_as_json_null(tmp_path, monkeypatch):
    """Every JSON export, including resume checkpoints, must remain strict JSON."""
    import numpy as np
    from hypatiax.experiments.benchmarks import run_comparative_suite_benchmark_v2 as suite

    monkeypatch.setattr(suite, "_FLAT_OUTPUT_DIR", tmp_path)
    suite_instance = suite.ProtocolBenchmarkSuite(method_indices=[], verbose=False)
    suite_instance.results = [{
        "r2": float("nan"),
        "rmse": float("-inf"),
        "numpy_r2": np.float64("nan"),
    }]

    suite_instance.save_checkpoint(
        total_tests=1,
        completed_keys=["test-1"],
        had_timeouts=False,
    )

    checkpoint = suite.ProtocolBenchmarkSuite._checkpoint_path()
    parsed = json.loads(
        checkpoint.read_text(encoding="utf-8"),
        parse_constant=lambda token: (_ for _ in ()).throw(
            AssertionError(f"bare non-finite token: {token}")
        ),
    )
    row = parsed["tests"][0]
    assert row["r2"] is None
    assert row["rmse"] is None
    assert row["numpy_r2"] is None
