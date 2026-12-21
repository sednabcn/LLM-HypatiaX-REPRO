"""Contract tests for the bounded HybridDiscovery v50.2 closure diagnostic."""
from __future__ import annotations

import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "run_exp2_hybrid_discovery_v502_closure.py"
SPEC = importlib.util.spec_from_file_location("v502_closure", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_v502_closure_manifest_is_exactly_six_fixed_directions():
    assert [case["id"] for case in MODULE.CASES] == [
        "photon_energy_f",
        "photon_energy_joint",
        "rabi_frequency_B",
        "rabi_frequency_joint",
        "bose_einstein_f",
        "snell_law_n2",
    ]
    assert len({case["equation_id"] for case in MODULE.CASES}) == 4
    assert MODULE.CASES[0]["feature_index"] == "0"
    assert MODULE.CASES[1]["feature_index"] == "joint"
    assert MODULE.CASES[2]["expected_direction"] == "B"
    assert MODULE.CASES[3]["feature_index"] == "joint"
    assert MODULE.CASES[4]["expected_direction"] == "f"
    assert MODULE.CASES[5]["feature_index"] == "2"
    MODULE.validate_case_manifest()


def test_v502_closure_rejects_manifest_expansion_or_selector_drift():
    altered = list(MODULE.CASES) + [dict(MODULE.CASES[0], id="extra")]
    try:
        MODULE.validate_case_manifest(altered)
    except ValueError:
        pass
    else:
        raise AssertionError("manifest validator must reject unknown/expanded selector sets")
