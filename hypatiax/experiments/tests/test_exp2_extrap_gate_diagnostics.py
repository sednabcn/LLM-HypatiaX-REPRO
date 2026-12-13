from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ci" / "validate_exp2_extrap_worker.py"
SPEC = importlib.util.spec_from_file_location("exp2_extrap_worker_validator", SCRIPT)
assert SPEC and SPEC.loader
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


def test_gate_diagnostics_preserve_source_and_rejection_evidence():
    records = [
        {
            "discovery_report": {
                "status": "accepted",
                "candidates": [
                    {
                        "candidate_id": "llm-1",
                        "source": "llm_proposal",
                        "metrics": {
                            "pareto_selection": {
                                "eligible_for_pareto": True,
                                "eligibility_reasons": [],
                            }
                        },
                        "constraint_outcomes": [
                            {"severity": "hard", "status": "pass"}
                        ],
                    },
                    {
                        "candidate_id": "pysr-1",
                        "source": "pysr_search",
                        "metrics": {
                            "pareto_selection": {
                                "eligible_for_pareto": False,
                                "eligibility_reasons": ["insufficient_validation_evidence"],
                            }
                        },
                        "constraint_outcomes": [
                            {"severity": "soft", "status": "warning"}
                        ],
                    },
                ],
                "pareto_candidate_ids": ["llm-1"],
                "selected_candidate_id": "llm-1",
            }
        }
    ]
    result = validator._build_gate_diagnostics(records)
    assert result["report_count"] == 1
    assert result["candidate_count"] == 2
    assert result["pareto_candidate_count"] == 1
    assert result["selected_candidate_count"] == 1
    assert result["reports_with_multiple_candidate_sources"] == 1
    assert result["candidate_source_counts"] == {
        "llm_proposal": 1,
        "pysr_search": 1,
    }
    assert result["pareto_candidate_source_counts"] == {"llm_proposal": 1}
    assert result["selected_candidate_source_counts"] == {"llm_proposal": 1}
    assert result["pareto_eligibility_reason_counts"] == {
        "insufficient_validation_evidence": 1
    }
    assert result["constraint_severity_status_counts"] == {
        "hard:pass": 1,
        "soft:warning": 1,
    }
    assert result["interpretation"]["far_region_used_for_candidate_selection"] is False
    assert result["interpretation"]["gate_policy_changed"] is False


def test_gate_diagnostics_report_empty_pareto_and_missing_selection():
    result = validator._build_gate_diagnostics([
        {"discovery_report": {
            "status": "insufficient_validation_evidence",
            "candidates": [],
            "pareto_candidate_ids": [],
            "selected_candidate_id": None,
        }}
    ])
    assert result["reports_with_empty_pareto_set"] == 1
    assert result["selected_candidate_count"] == 0
