import json
import zipfile

from scripts.ci.audit_exp2_v502_edf_candidate_evidence import audit_zip


def _protocol(case_id, domain, direction):
    selected = {
        "candidate_id": "selected",
        "source": "pysr_search",
        "eligible": True,
        "expression": "sqrt(x0)",
        "metrics": {
            "fold_local_promotion": {
                "expression": "sqrt(x0)",
                "promotion_contract": "identity_raw_space_v1",
                "recurrence_count": 2,
                "fold_origins": [{"fold": 0}, {"fold": 1}],
                "far_test_data_used": False,
            },
            "training_validation": {
            "mean_normalized_rmse": 0.5,
            "fold_metrics": [{"normalized_rmse": 0.4}, {"normalized_rmse": 0.6}],
            "expression_stability": {
                "status": "measured", "expression_count": 2,
                "unique_expression_count": 2, "dominant_fraction": 0.5,
            },
        }},
    }
    llm = {
        "candidate_id": "other",
        "source": "llm_proposal",
        "eligible": True,
        "expression": "x0",
        "metrics": {"training_validation": {"mean_normalized_rmse": 0.7}},
    }
    return {
        "tests": [{
            "domain": domain,
            "description": f"fixture [extrap:{direction}]",
            "results": {"HybridDiscoverySystem v50_2 (tools)": {
                "success": True, "r2": 0.99, "metadata": {
                    "discovery_report": {
                        "selected_candidate_id": "selected",
                        "pareto_candidate_ids": ["selected"],
                        "status": "provisional",
                        "provenance": {
                            "fold_local_candidate_promotion": {
                                "enabled": True,
                                "discovered": 3,
                                "unique_identity_safe_expressions": 1,
                                "promoted_to_candidate_pool": 1,
                                "identity_safe_fold_searches": 2,
                                "ineligible_transform_contract": 1,
                                "fold_search_audit": [{
                                    "fold": 0, "expression": "sqrt(x0)",
                                    "raw_space_eligible": True,
                                    "eligibility_reason": "identity_raw_space_contract_passed",
                                }],
                            },
                            "fold_local_candidate_outcomes": [{
                                "candidate_id": "selected",
                                "recurrence_count": 2,
                                "candidate_validator_eligible": True,
                                "training_validation_status": "evaluated",
                                "mean_normalized_rmse": 0.5,
                                "pareto_eligible": True,
                                "selected": True,
                                "selection_outcome": "selected",
                                "far_test_data_used": False,
                            }],
                            "candidate_quality_gate": {
                                "max_candidate_mean_normalized_rmse": 1.0,
                                "passed": True,
                                "calibration_status": "caller_declared_threshold_not_automatically_calibrated",
                            },
                        },
                        "candidates": [selected, llm],
                    },
                    "raw_component_predictions": {
                        "hybrid_discovery_symbolic_fit": {
                            "available": True, "values": [1.0, 2.0, 3.0],
                        },
                    },
                },
            }},
            "extrap_r2_far": {"HybridDiscoverySystem v50_2 (tools)": 0.32},
            "extrap_prediction_audit": {"HybridDiscoverySystem v50_2 (tools)": {
                "row_count": 40, "prediction_source": "frozen_predictor",
                "y_true": [1.0] * 40, "y_pred": [1.1] * 40,
            }},
        }],
    }


def test_audit_extracts_saved_candidates_without_claiming_missing_diagnostics(tmp_path):
    archive_path = tmp_path / "fixture.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        for case_id, (domain, direction) in {
            "capacitor_energy_joint": ("feynman_electromagnetism", "joint"),
            "stefan_boltzmann_T": ("feynman_thermodynamics", "T"),
            "coulomb_q1": ("feynman_electrostatics", "q1"),
        }.items():
            archive.writestr(
                f"{case_id}/protocol_core_extrap_fixture.json",
                json.dumps(_protocol(case_id, domain, direction)),
            )

    report = audit_zip(str(archive_path))
    assert report["read_only"] is True
    assert report["experiment_workers_invoked"] is False
    assert report["candidate_expressions_evaluated"] is False
    assert len(report["cases"]) == 3
    for case in report["cases"]:
        assert case["candidate_count"] == 2
        assert case["selected_candidate_source"] == "pysr_search"
        assert case["candidate_summaries"][0]["fold_local_promotion"]["recurrence_count"] == 2
        assert case["candidate_summaries"][0]["pareto_eligible"] is True
        assert case["fold_local_candidate_promotion_audit"]["ineligible_transform_contract"] == 1
        assert case["fold_local_candidate_outcomes"][0]["selection_outcome"] == "selected"
        assert case["fold_local_candidate_quality_gate"]["calibration_status"] == (
            "caller_declared_threshold_not_automatically_calibrated"
        )
        assert case["discovery_report_status"] == "provisional"
        assert case["selected_training_validation"]["fold_count"] == 2
        assert case["selected_training_validation"]["unique_expression_count"] == 2
        assert case["far_prediction_rows"] == 40
        assert case["raw_component_prediction_vectors"]["hybrid_discovery_symbolic_fit"]["finite"]
        assert case["input_coordinate_arrays_present"] is False
        assert case["candidate_far_disagreement_estimable"] is False
