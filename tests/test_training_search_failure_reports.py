"""Regression tests for typed reports on training-search early failures."""

import json

from hypatiax.tools.symbolic.discovery_contracts import (
    DiscoveryProblem,
    DiscoveryReport,
)
from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
    _build_training_search_failure_report,
    _build_unexpected_discovery_failure_report,
)


def test_training_search_rejection_emits_explicit_failure_report():
    selection = {
        "status": "NO_CREDIBLE_CANDIDATE",
        "selected_strategy": None,
        "selection_scope": "training_region_only",
        "reason": "all fold configurations exceeded the declared threshold",
        "far_test_data_used": False,
    }
    problem = DiscoveryProblem(
        target_name="force",
        variable_names=("q1", "q2", "r"),
        domain="electrostatics",
        target_unit="N",
        variable_units={"q1": "C", "q2": "C", "r": "m"},
    )

    payload = _build_training_search_failure_report(
        selection,
        discovery_problem=problem,
    )
    report = DiscoveryReport(**{
        key: value for key, value in payload.items()
        if key in {
            "status", "candidates", "selected_candidate_id",
            "pareto_candidate_ids", "failure_reasons", "provenance",
            "far_evaluation", "schema_version",
        }
    })

    assert report.status == "no_credible_candidate"
    assert report.candidates == ()
    assert report.selected_candidate_id is None
    assert report.pareto_candidate_ids == ()
    assert report.failure_reasons == (
        "all fold configurations exceeded the declared threshold",
    )
    assert report.provenance["failure_stage"] == (
        "training_only_search_configuration_validation"
    )
    assert report.provenance["search_execution"] == "not_started"
    assert report.provenance["selection_scope"] == "training_region_only"
    assert report.provenance["far_test_data_used"] is False
    assert report.provenance["discovery_problem"]["target_name"] == "force"
    assert report.to_dict()["far_evaluation_used_for_selection"] is False
    json.dumps(payload, allow_nan=False)


def test_training_search_exception_is_reported_without_fabricating_candidates():
    selection = {
        "status": "NO_CREDIBLE_CANDIDATE",
        "selected_strategy": None,
        "selection_scope": "training_region_only",
        "error": "RuntimeError: fold runner unavailable",
        "far_test_data_used": False,
    }

    payload = _build_training_search_failure_report(selection)

    assert payload["status"] == "no_credible_candidate"
    assert payload["candidates"] == []
    assert payload["selected_candidate_id"] is None
    assert payload["failure_reasons"] == [
        "RuntimeError: fold runner unavailable",
    ]
    assert payload["provenance"]["search_execution"] == "not_started"
    assert payload["provenance"]["training_only_search_selection"] == selection
    assert payload["far_evaluation_used_for_selection"] is False


def test_both_training_search_early_returns_attach_the_report():
    import inspect
    import hypatiax.tools.symbolic.hybrid_system_v50_2 as module

    source = inspect.getsource(module.HybridDiscoverySystem.discover)
    assert source.count("_build_training_search_failure_report(") == 2
    assert source.count('"discovery_report": _failure_report') == 2


def test_execution_failed_is_a_distinct_typed_discovery_status():
    report = DiscoveryReport(
        status="execution_failed",
        failure_reasons=("subprocess exit 1",),
        provenance={
            "failure_stage": "pysr_subprocess_exit",
            "search_execution": "failed",
            "far_test_data_used": False,
            "report_synthesized_by_adapter": True,
        },
    )
    assert report.status == "execution_failed"
    assert report.provenance["search_execution"] == "failed"
    assert report.selected_candidate_id is None


def test_unexpected_discover_exception_is_not_misreported_as_no_candidate():
    report = _build_unexpected_discovery_failure_report(
        RuntimeError("PySR worker terminated unexpectedly")
    )
    assert report["status"] == "execution_failed"
    assert report["provenance"]["failure_stage"] == "top_level_discover_exception"
    assert report["provenance"]["search_execution"] == "interrupted_or_unknown"
    assert report["candidates"] == []
