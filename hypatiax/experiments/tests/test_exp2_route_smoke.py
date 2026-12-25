import json
import os
import subprocess
import sys
from pathlib import Path

from scripts.ci.run_exp2_hybrid_discovery_route_smoke import (
    CASES,
    METHOD_NAME,
    validate_case_manifest,
    summarize_protocol,
    validate_no_llm_contract,
    validate_route_evidence,
)


def test_route_smoke_manifest_is_exactly_three_fixed_cases():
    assert [case["id"] for case in CASES] == [
        "snell_law", "nernst_equation", "double_slit"
    ]
    assert len({case["id"] for case in CASES}) == 3
    assert all(case["domain"].startswith("feynman_") for case in CASES)
    assert [case["feature_index"] for case in CASES] == ["0", "0", "joint"]
    assert [case["equation_id"] for case in CASES] == ["I.26.2", "FEY_CHEM_NERNST", "I.37.4"]
    validate_case_manifest()
    assert [case["expected_direction"] for case in CASES] == ["n1", "T", "joint"]


def test_protocol_summary_preserves_unknown_route_and_component_hash(tmp_path: Path):
    case = CASES[0]
    protocol = {
        "tests": [{
            "domain": case["domain"],
            "description": "Snell law [extrap:n1]",
            "extrap_r2_far": 0.91,
            "results": {
                METHOD_NAME: {
                    "success": True,
                    "r2": 0.99,
                    "metadata": {
                        "method_path": "unclassified_prediction_path",
                        "discovery_report": {
                            "selected_route": "pysr_selected_after_llm",
                            "selected_candidate_source": "pysr_search",
                        },
                        "telemetry": {
                            "llm_provider_called": True,
                            "llm_proposal_accepted": None,
                            "pysr_selected": None,
                            "pysr_search_used": None,
                            "nn_correction_applied": False,
                            "route_classification_reason": "evidence_missing",
                        },
                        "raw_component_predictions": {
                            "hybrid_discovery_symbolic_fit": {
                                "available": True,
                                "sha256": "a" * 64,
                                "row_count": 10,
                            }
                        },
                    },
                }
            },
        }]
    }
    path = tmp_path / "protocol_core_extrap_test.json"
    path.write_text(json.dumps(protocol), encoding="utf-8")

    result = summarize_protocol(path, case)
    assert result["direction_count"] == 1
    direction = result["directions"][0]
    assert direction["method_path"] == "unclassified_prediction_path"
    assert direction["selected_route"] == "pysr_selected_after_llm"
    assert direction["selected_candidate_source"] == "pysr_search"
    assert direction["llm_proposal_accepted"] is None
    assert direction["raw_component_predictions"]["hybrid_discovery_symbolic_fit"]["sha256"] == "a" * 64
    assert result["classified_direction_count"] == 0


def test_protocol_summary_records_method_failure_without_aborting_diagnostic(tmp_path: Path):
    case = CASES[1]
    protocol = {
        "tests": [{
            "domain": case["domain"],
            "description": "Nernst equation [extrap:T]",
            "results": {METHOD_NAME: {
                "success": False,
                "r2": None,
                "error": "TRAINING_ACCEPTANCE_FAILED: below threshold",
                "metadata": {
                    "method_path": "unclassified_prediction_path",
                    "telemetry": {"llm_provider_called": True, "llm_proposal_accepted": None},
                },
            }},
        }],
    }
    path = tmp_path / "nernst_protocol.json"
    path.write_text(json.dumps(protocol), encoding="utf-8")
    result = summarize_protocol(path, case)
    direction = result["directions"][0]
    assert direction["success"] is False
    assert direction["method_outcome"] == "failed_or_unavailable"
    assert direction["error"] == "TRAINING_ACCEPTANCE_FAILED: below threshold"
    assert result["classified_direction_count"] == 0

def test_route_smoke_cli_imports_from_outside_repository(tmp_path: Path):
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "scripts" / "ci" / "run_exp2_hybrid_discovery_route_smoke.py"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)

    completed = subprocess.run(
        [sys.executable, str(script), "--help"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "--output-root" in completed.stdout


def test_no_llm_route_smoke_requires_explicit_pysr_only_attribution():
    direction = {
        "llm_provider_called": False,
        "llm_mode_active": "none",
        "method_path": "pysr_only",
        "selected_candidate_source": "pysr_search",
    }
    validate_no_llm_contract([direction])
    validate_route_evidence([direction], llm_mode="none")


def test_no_llm_route_smoke_rejects_unclassified_or_non_pysr_routes():
    import pytest

    unclassified = {
        "llm_provider_called": False,
        "llm_mode_active": "none",
        "method_path": "unclassified_prediction_path",
        "selected_candidate_source": None,
    }
    with pytest.raises(ValueError, match="route evidence"):
        validate_route_evidence([unclassified], llm_mode="none")

    wrong_source = {
        "llm_provider_called": False,
        "llm_mode_active": "none",
        "method_path": "pysr_only",
        "selected_candidate_source": "llm_proposal",
    }
    with pytest.raises(ValueError, match="route evidence"):
        validate_route_evidence([wrong_source], llm_mode="none")

    with pytest.raises(ValueError, match="no protocol directions"):
        validate_route_evidence([], llm_mode="none")


def test_no_llm_route_smoke_process_exit_is_gated_by_summary_failures():
    repo_root = Path(__file__).resolve().parents[3]
    source = (
        repo_root / "scripts/ci/run_exp2_hybrid_discovery_route_smoke.py"
    ).read_text(encoding="utf-8")
    assert 'summary["unclassified_direction_count"]' in source
    assert 'summary["case_harness_error_count"]' in source
    assert "no-LLM route smoke failed closed" in source
