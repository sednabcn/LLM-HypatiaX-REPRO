from types import SimpleNamespace

from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
    _build_llm_proposal_acceptance_audit,
)


def _candidate(candidate_id, *, eligible, reasons=(), source="llm_proposal", provenance=()):
    return SimpleNamespace(
        candidate_id=candidate_id,
        source=source,
        eligible=eligible,
        rejection_reasons=tuple(reasons),
        metrics={"source_provenance": list(provenance)},
    )


def test_llm_proposal_audit_separates_generated_admitted_validated_and_selected():
    records = [
        _candidate("llm-a", eligible=True),
        _candidate("llm-b", eligible=False, reasons=("dimension_mismatch",)),
        _candidate("pysr-c", eligible=True, source="pysr_search"),
    ]

    audit = _build_llm_proposal_acceptance_audit(
        records,
        generation_summary={
            "llm_hypotheses_observed": 2,
            "llm_hypotheses_admitted": 2,
        },
        selected_candidate_id="llm-a",
        pareto_candidate_ids=["llm-a", "pysr-c"],
    )

    assert audit["status"] == "complete"
    assert audit["generated_count"] == 2
    assert audit["admitted_count"] == 2
    assert audit["validated_count"] == 2
    assert audit["accepted_by_candidate_gates_count"] == 1
    assert audit["rejected_by_candidate_gates_count"] == 1
    assert audit["unresolved_count"] == 0
    assert audit["selected_count"] == 1
    assert audit["proposal_records"][0]["selected"] is True
    assert audit["proposal_records"][0]["in_pareto_front"] is True
    assert audit["proposal_records"][1]["accepted_by_candidate_gates"] is False
    assert audit["proposal_records"][1]["rejection_reasons"] == ["dimension_mismatch"]


def test_llm_proposal_audit_keeps_validation_unknown_when_candidate_record_missing():
    audit = _build_llm_proposal_acceptance_audit(
        [],
        generation_summary={
            "llm_hypotheses_observed": 2,
            "llm_hypotheses_admitted": 2,
        },
    )

    assert audit["status"] == "unknown"
    assert audit["generated_count"] == 2
    assert audit["admitted_count"] == 2
    assert audit["validated_count"] == 0
    assert audit["unresolved_count"] == 2
    assert audit["accepted_by_candidate_gates_count"] == 0


def test_llm_lineage_is_counted_when_candidate_source_is_pysr():
    records = [
        _candidate(
            "merged-lineage",
            eligible=True,
            source="pysr_search",
            provenance=({"source": "llm_proposal", "proposal_index": 0},),
        )
    ]

    audit = _build_llm_proposal_acceptance_audit(
        records,
        generation_summary={
            "llm_hypotheses_observed": 1,
            "llm_hypotheses_admitted": 1,
        },
        selected_candidate_id="merged-lineage",
        pareto_candidate_ids=["merged-lineage"],
    )

    assert audit["validated_count"] == 1
    assert audit["accepted_by_candidate_gates_count"] == 1
    assert audit["selected_count"] == 1
