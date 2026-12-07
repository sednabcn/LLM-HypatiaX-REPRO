"""Offline tests for integrated HypatiaX protocol-event serialization."""

from hypatiax.experiments.benchmarks.exp1_ablation_contracts import (
    build_integrated_protocol_events,
    validate_integrated_protocol_events,
)


def test_protocol_events_preserve_unknown_lifecycle_and_selection():
    events = build_integrated_protocol_events({
        "llm_attempted": True,
        "llm_called": True,
        "llm_proposal_generated": True,
        "llm_response_replayed": False,
        "routing_reason": "complexity_requires_hybrid",
        "discovery_report": {
            "status": "selected",
            "selected_candidate_id": "llm-2",
            "candidates": [
                {"candidate_id": "llm-1", "source": "llm_proposal",
                 "eligible": False, "rejection_reasons": ["missing_required_variable"]},
                {"candidate_id": "llm-2", "source": "llm_proposal",
                 "eligible": True, "rejection_reasons": []},
                {"candidate_id": "pysr-1", "source": "pysr_search",
                 "eligible": True, "rejection_reasons": []},
            ],
        },
    })
    assert events["proposal"]["requested"] is True
    assert events["proposal"]["returned"] is True
    assert events["proposal"]["parsed_count"] is None
    assert events["proposal"]["accepted_for_consideration_count"] == 1
    assert events["proposal"]["rejected_count"] == 1
    assert events["routing"]["selected_candidate_id"] == "llm-2"
    assert events["routing"]["selected_candidate_source"] == "llm_proposal"
    assert events["fallbacks"]["physics_aware"]["attempted"] is None
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_do_not_infer_events_without_report():
    events = build_integrated_protocol_events({"llm_proposal_generated": True})
    assert events["proposal"]["parsed_count"] is None
    assert events["proposal"]["accepted_for_consideration_count"] is None
    assert events["proposal"]["rejected_count"] is None
    assert events["routing"]["selected_candidate_id"] is None
    assert events["fallbacks"]["physics_aware"]["attempted"] is None
    assert events["proposal"]["candidate_evidence_unknown_reason"]
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_distinguish_physics_fallback_selection():
    events = build_integrated_protocol_events({
        "discovery_engine": "physics_aware",
        "discovery_report": {
            "status": "selected",
            "selected_candidate_id": "template-1",
            "candidates": [
                {"candidate_id": "template-1", "source": "domain_template",
                 "eligible": True, "rejection_reasons": []}
            ],
        },
    })
    assert events["fallbacks"]["physics_aware"]["attempted"] is True
    assert events["fallbacks"]["physics_aware"]["selected"] is True
    assert events["routing"]["selected_route"] == "physics_aware"


def test_protocol_event_validator_requires_envelope_but_allows_nulls():
    events = build_integrated_protocol_events({})
    assert validate_integrated_protocol_events(events) == []
    assert validate_integrated_protocol_events({}) == [
        "protocol_events has an unsupported schema_version",
        "protocol_events.proposal must be an object",
        "protocol_events.routing must be an object",
        "protocol_events.fallbacks must be an object",
    ]



def test_llm_unavailable_fallback_is_only_claimed_from_explicit_report_status():
    used = build_integrated_protocol_events({
        "discovery_report": {"status": "llm_unavailable_fallback_used"}
    })
    not_used = build_integrated_protocol_events({
        "discovery_report": {"status": "accepted"}
    })
    unknown = build_integrated_protocol_events({
        "discovery_report": {"status": "search_budget_exhausted"}
    })
    assert used["fallbacks"]["candidate_selection"]["llm_unavailable_fallback_used"] is True
    assert not_used["fallbacks"]["candidate_selection"]["llm_unavailable_fallback_used"] is False
    assert unknown["fallbacks"]["candidate_selection"]["llm_unavailable_fallback_used"] is None
