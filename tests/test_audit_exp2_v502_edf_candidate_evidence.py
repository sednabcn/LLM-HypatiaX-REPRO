import json
import zipfile

from scripts.ci.audit_exp2_v502_edf_candidate_evidence import audit_zip


def _protocol(case_id, domain, direction):
    selected = {
        "candidate_id": "selected",
        "source": "pysr_search",
        "eligible": True,
        "expression": "sqrt(x0)",
        "metrics": {"training_validation": {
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
        assert case["selected_training_validation"]["fold_count"] == 2
        assert case["selected_training_validation"]["unique_expression_count"] == 2
        assert case["far_prediction_rows"] == 40
        assert case["raw_component_prediction_vectors"]["hybrid_discovery_symbolic_fit"]["finite"]
        assert case["input_coordinate_arrays_present"] is False
        assert case["candidate_far_disagreement_estimable"] is False
