"""Offline tests for integrated HypatiaX protocol-event serialization."""

from hypatiax.experiments.benchmarks.exp1_ablation_contracts import (
    build_integrated_protocol_events,
    validate_integrated_protocol_events,
)


def test_protocol_events_preserve_unknown_lifecycle_and_selection():
    events = build_integrated_protocol_events({
        "llm_model": "claude-test",
        "llm_prompt_sha256": "a" * 64,
        "llm_response_source": "live_api_response",
        "llm_provider_request_count": 1,
        "llm_sdk_max_retries": 0,
        "llm_sdk_retries_disabled": True,
        "llm_temperature_requested": 0.25,
        "llm_temperature_sent": True,
        "llm_max_tokens_requested": 2000,
        "llm_parsed_candidate_count": 2,
        "llm_returned_candidate_count": 2,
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
    assert events["proposal"]["parsed_count"] == 2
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
    # Candidate presence and selection establish candidate provenance, not
    # that the PhysicsAware fallback execution branch was entered.
    assert events["fallbacks"]["physics_aware"]["attempted"] is None
    assert events["fallbacks"]["physics_aware"]["selected"] is True
    assert events["fallbacks"]["physics_aware"]["success"] is None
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


def test_protocol_events_preserve_failed_llm_proposal_attempt():
    events = build_integrated_protocol_events({
        "llm_attempted": True,
        "llm_called": False,
        "llm_proposal_generated": False,
        "discovery_report": {
            "status": "llm_unavailable_fallback_used",
            "selected_candidate_id": "template-1",
            "candidates": [
                {"candidate_id": "template-1", "source": "domain_template",
                 "eligible": True, "rejection_reasons": []},
            ],
        },
    })
    assert events["proposal"]["requested"] is True
    assert events["proposal"]["returned"] is False
    assert events["proposal"]["generated"] is False
    assert events["routing"]["selected_candidate_id"] == "template-1"
    assert events["fallbacks"]["candidate_selection"]["llm_unavailable_fallback_used"] is True
    assert events["fallbacks"]["physics_aware"]["attempted"] is None
    assert events["fallbacks"]["physics_aware"]["selected"] is True
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_preserve_candidate_rejection_without_selection():
    events = build_integrated_protocol_events({
        "llm_model": "claude-test",
        "llm_prompt_sha256": "d" * 64,
        "llm_response_source": "live_api_response",
        "llm_provider_request_count": 1,
        "llm_sdk_max_retries": 0,
        "llm_sdk_retries_disabled": True,
        "llm_temperature_requested": 0.25,
        "llm_temperature_sent": True,
        "llm_max_tokens_requested": 2000,
        "llm_parsed_candidate_count": 1,
        "llm_returned_candidate_count": 1,
        "llm_attempted": True,
        "llm_called": True,
        "llm_proposal_generated": True,
        "discovery_report": {
            "status": "rejected",
            "selected_candidate_id": None,
            "candidates": [
                {"candidate_id": "llm-bad", "source": "llm_proposal",
                 "eligible": False, "rejection_reasons": ["non_finite_output"]},
            ],
        },
    })
    assert events["proposal"]["accepted_for_consideration_count"] == 0
    assert events["proposal"]["rejected_count"] == 1
    assert events["proposal"]["rejection_reasons"] == [
        {"candidate_id": "llm-bad", "reasons": ["non_finite_output"]}
    ]
    assert events["routing"]["selected_candidate_id"] is None
    assert events["routing"]["selected_candidate_source"] is None
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_do_not_invent_route_after_selection_failure():
    events = build_integrated_protocol_events({
        "llm_model": "claude-test",
        "llm_prompt_sha256": "a" * 64,
        "llm_response_source": "live_api_response",
        "llm_provider_request_count": 1,
        "llm_sdk_max_retries": 0,
        "llm_sdk_retries_disabled": True,
        "llm_temperature_requested": 0.25,
        "llm_temperature_sent": True,
        "llm_max_tokens_requested": 2000,
        "llm_parsed_candidate_count": 2,
        "llm_returned_candidate_count": 2,
        "llm_attempted": True,
        "llm_called": True,
        "llm_proposal_generated": True,
        "routing_reason": "all_candidates_rejected",
        "discovery_report": {
            "status": "rejected",
            "candidates": [
                {"candidate_id": "llm-bad", "source": "llm_proposal",
                 "eligible": False, "rejection_reasons": ["constraint_violation"]},
            ],
        },
    })
    assert events["routing"]["routing_reason"] == "all_candidates_rejected"
    assert events["routing"]["selected_candidate_id"] is None
    assert events["routing"]["selected_candidate_source"] is None
    assert events["fallbacks"]["physics_aware"]["attempted"] is None
    assert events["fallbacks"]["physics_aware"]["selected"] is None
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_do_not_infer_fallback_attempt_from_candidate_selection():
    attempted_not_selected = build_integrated_protocol_events({
        "discovery_engine": "llm_proposal",
        "discovery_report": {
            "status": "accepted",
            "selected_candidate_id": "llm-1",
            "candidates": [
                {"candidate_id": "template-1", "source": "domain_template",
                 "eligible": True, "rejection_reasons": []},
                {"candidate_id": "llm-1", "source": "llm_proposal",
                 "eligible": True, "rejection_reasons": []},
            ],
        },
    })
    assert attempted_not_selected["fallbacks"]["physics_aware"]["attempted"] is None
    assert attempted_not_selected["fallbacks"]["physics_aware"]["selected"] is False
    assert attempted_not_selected["routing"]["selected_candidate_source"] == "llm_proposal"
    assert validate_integrated_protocol_events(attempted_not_selected) == []




def test_physics_fallback_attempt_requires_explicit_execution_telemetry():
    candidate_only = build_integrated_protocol_events({
        "discovery_report": {
            "status": "selected",
            "selected_candidate_id": "template-1",
            "candidates": [
                {"candidate_id": "template-1", "source": "domain_template",
                 "eligible": True, "rejection_reasons": []},
            ],
        },
    })
    explicit_not_attempted = build_integrated_protocol_events({
        "physics_fallback_attempted": False,
        "discovery_report": {
            "candidates": [
                {"candidate_id": "template-1", "source": "domain_template"},
            ],
        },
    })
    attempted_failed = build_integrated_protocol_events({
        "physics_fallback_attempted": True,
        "physics_fallback_success": False,
        "physics_fallback_error": "RuntimeError: fit failed",
    })
    assert candidate_only["fallbacks"]["physics_aware"]["attempted"] is None
    assert explicit_not_attempted["fallbacks"]["physics_aware"]["attempted"] is False
    assert attempted_failed["fallbacks"]["physics_aware"]["attempted"] is True
    assert attempted_failed["fallbacks"]["physics_aware"]["success"] is False
    assert attempted_failed["fallbacks"]["physics_aware"]["error"] == "RuntimeError: fit failed"
    assert validate_integrated_protocol_events(candidate_only) == []
    assert validate_integrated_protocol_events(explicit_not_attempted) == []
    assert validate_integrated_protocol_events(attempted_failed) == []


def test_protocol_events_bind_selected_route_to_predictor_fingerprint():
    identity = "a" * 64
    events = build_integrated_protocol_events({
        "discovery_engine": "symbolic",
        "selected_predictor_identity": identity,
        "discovery_report": {
            "status": "accepted",
            "selected_candidate_id": "candidate-7",
            "candidates": [
                {"candidate_id": "candidate-7", "source": "pysr_search",
                 "eligible": True, "predictor_identity": identity},
            ],
        },
    })
    routing = events["routing"]
    assert routing["selected_route"] == "symbolic"
    assert routing["selected_candidate_id"] == "candidate-7"
    assert routing["selected_predictor_identity"] == identity
    assert routing["selected_candidate_predictor_identity"] == identity
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_reject_malformed_or_mismatched_predictor_identity():
    malformed = build_integrated_protocol_events({
        "selected_predictor_identity": "not-a-sha256",
    })
    assert "selected predictor identity must be a lowercase SHA-256" in (
        validate_integrated_protocol_events(malformed)
    )

    mismatched = build_integrated_protocol_events({
        "selected_predictor_identity": "a" * 64,
        "discovery_report": {
            "status": "accepted",
            "selected_candidate_id": "candidate-8",
            "candidates": [
                {"candidate_id": "candidate-8", "source": "llm_proposal",
                 "eligible": True, "predictor_identity": "b" * 64},
            ],
        },
    })
    assert "selected predictor identity does not match the selected candidate identity" in (
        validate_integrated_protocol_events(mismatched)
    )


def test_protocol_events_preserve_timeout_failure_injection():
    events = build_integrated_protocol_events({
        "timed_out": True,
        "failure_reason": "engine deadline exceeded",
    })
    failure = events["fallbacks"]["failure_evidence"]
    assert failure["timed_out"] is True
    assert failure["predictor_valid"] is None
    assert failure["fallback_failed"] is None
    assert failure["reason"] == "engine deadline exceeded"
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_preserve_invalid_predictor_failure_injection():
    events = build_integrated_protocol_events({
        "success": False,
        "predictor_valid": False,
        "failure_reason": "prediction vector contains non-finite values",
    })
    failure = events["fallbacks"]["failure_evidence"]
    assert failure["predictor_valid"] is False
    assert failure["reason"] == "prediction vector contains non-finite values"
    assert validate_integrated_protocol_events(events) == []


def test_protocol_events_preserve_fallback_failure_injection():
    events = build_integrated_protocol_events({
        "physics_fallback_attempted": True,
        "physics_fallback_success": False,
        "physics_fallback_error": "ValueError: fallback predictor unavailable",
        "fallback_failed": True,
        "failure_reason": "fallback predictor unavailable",
    })
    physics = events["fallbacks"]["physics_aware"]
    failure = events["fallbacks"]["failure_evidence"]
    assert physics["attempted"] is True
    assert physics["success"] is False
    assert physics["error"] == "ValueError: fallback predictor unavailable"
    assert failure["fallback_failed"] is True
    assert failure["reason"] == "fallback predictor unavailable"
    assert validate_integrated_protocol_events(events) == []



def test_provider_ledger_distinguishes_replay_from_live_call():
    replayed = build_integrated_protocol_events({
        "llm_attempted": True,
        "llm_called": False,
        "llm_response_replayed": True,
        "llm_response_source": "replay_cache",
        "llm_provider_request_count": 0,
        "llm_model": "claude-test",
        "llm_prompt_sha256": "b" * 64,
        "llm_sdk_max_retries": 0,
        "llm_sdk_retries_disabled": True,
        "llm_temperature_requested": 0.25,
        "llm_temperature_sent": False,
        "llm_max_tokens_requested": 2000,
        "llm_parsed_candidate_count": 2,
        "llm_returned_candidate_count": 2,
    })
    provider = replayed["proposal"]["provider"]
    assert provider["response_source"] == "replay_cache"
    assert provider["request_count"] == 0
    assert provider["parsed_candidate_count"] == 2
    assert validate_integrated_protocol_events(replayed) == []


def test_live_provider_ledger_fails_closed_when_request_evidence_is_missing():
    events = build_integrated_protocol_events({
        "llm_attempted": True,
        "llm_called": True,
        "llm_response_replayed": False,
    })
    errors = validate_integrated_protocol_events(events)
    assert "live LLM response lacks live_api_response provenance" in errors
    assert "live LLM response must record exactly one provider request" in errors
    assert "live LLM response has no valid prompt SHA-256" in errors


def test_live_provider_ledger_requires_retry_free_frozen_call():
    events = build_integrated_protocol_events({
        "llm_attempted": True,
        "llm_called": True,
        "llm_response_replayed": False,
        "llm_model": "claude-test",
        "llm_prompt_sha256": "c" * 64,
        "llm_response_source": "live_api_response",
        "llm_provider_request_count": 1,
        "llm_sdk_max_retries": 2,
        "llm_sdk_retries_disabled": False,
        "llm_temperature_requested": 0.25,
        "llm_temperature_sent": False,
        "llm_max_tokens_requested": 2000,
    })
    errors = validate_integrated_protocol_events(events)
    assert "live LLM response does not prove SDK retries are disabled" in errors
    assert "live LLM response does not prove the frozen temperature was sent" in errors



def test_provider_error_retains_attempt_and_retry_policy_evidence():
    events = build_integrated_protocol_events({
        "llm_attempted": True,
        "llm_called": False,
        "llm_response_source": "live_api_error",
        "llm_provider_request_count": 1,
        "llm_model": "claude-test",
        "llm_prompt_sha256": "e" * 64,
        "llm_sdk_max_retries": 0,
        "llm_sdk_retries_disabled": True,
        "llm_temperature_requested": 0.25,
        "llm_temperature_sent": False,
        "llm_max_tokens_requested": 2000,
    })
    assert validate_integrated_protocol_events(events) == []


def test_core15_reproducibility_manifest_is_stable_and_content_addressed():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import build_core15_reproducibility_manifest, validate_core15_reproducibility_manifest
    payload = {"model_identifier": "claude-sonnet-4-6", "prompt_template_sha256": "a" * 64,
        "dependency_manifest_sha256": "b" * 64, "runtime": {"python_version": "3.12.1"},
        "installed_packages": {"anthropic": "0.73.0"}, "experiment_config": {"seed": 42},
        "sources_sha256": {"engine": "c" * 64}}
    manifest = build_core15_reproducibility_manifest(payload)
    rebuilt = build_core15_reproducibility_manifest(dict(reversed(list(payload.items()))))
    assert manifest == rebuilt
    assert validate_core15_reproducibility_manifest({"__reproducibility_manifest__": manifest}, manifest) == []


def test_core15_reproducibility_manifest_fails_closed_for_legacy_resume():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import validate_core15_reproducibility_manifest
    assert validate_core15_reproducibility_manifest({"0": {"hypatia": {"completed": True}}}, {"fingerprint_sha256": "d" * 64}) == [
        "checkpoint is missing __reproducibility_manifest__; legacy resume is uncertified"]


def test_core15_reproducibility_manifest_rejects_environment_drift():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import build_core15_reproducibility_manifest, validate_core15_reproducibility_manifest
    payload = {"model_identifier": "claude-sonnet-4-6", "prompt_template_sha256": "a" * 64,
        "dependency_manifest_sha256": "b" * 64, "runtime": {"python_version": "3.12.1"},
        "installed_packages": {"anthropic": "0.73.0"}, "experiment_config": {"seed": 42},
        "sources_sha256": {"engine": "c" * 64}}
    saved = build_core15_reproducibility_manifest(payload)
    changed = dict(payload); changed["experiment_config"] = {"seed": 99}
    current = build_core15_reproducibility_manifest(changed)
    assert validate_core15_reproducibility_manifest({"__reproducibility_manifest__": saved}, current) == [
        "checkpoint reproducibility manifest differs from the current execution environment"]


def test_core15_reproducibility_manifest_requires_all_fingerprint_inputs():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import build_core15_reproducibility_manifest
    try: build_core15_reproducibility_manifest({"model_identifier": "claude-test"})
    except ValueError as exc:
        assert "prompt_template_sha256" in str(exc)
        assert "dependency_manifest_sha256" in str(exc)
    else: raise AssertionError("incomplete reproducibility manifest must fail closed")


def test_protocol_events_do_not_promote_attempted_strategy_to_selected_route():
    failed = build_integrated_protocol_events({
        "strategy": "error",
        "generation_path": "symbolic+llm",
        "routing_reason": "discovery_failed",
        "success": False,
    })
    assert failed["routing"]["selected_route"] is None
    assert failed["routing"]["selected_candidate_id"] is None
    assert failed["routing"]["selected_candidate_source"] is None
    assert validate_integrated_protocol_events(failed) == []

    explicitly_selected = build_integrated_protocol_events({
        "selected_route": "symbolic",
        "strategy": "error",
        "generation_path": "symbolic+llm",
    })
    assert explicitly_selected["routing"]["selected_route"] == "symbolic"
    assert validate_integrated_protocol_events(explicitly_selected) == []



def test_legacy_protocol_events_without_engine_selection_telemetry_remain_valid():
    events = build_integrated_protocol_events({})
    # Records written before candidate_selection_engine_v1 did not contain
    # this optional projection field and must remain readable on resume.
    del events["fallbacks"]["candidate_selection"]["engine_telemetry"]
    assert validate_integrated_protocol_events(events) == []


def test_core15_manifest_fingerprints_llm_cache_and_retry_controls():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import (
        build_core15_reproducibility_manifest,
        core15_llm_execution_controls,
        validate_core15_reproducibility_manifest,
    )
    baseline = core15_llm_execution_controls(
        {"NO_LLM_CACHE": "1"}, engine_max_retries=3, llm_candidates_default=3
    )
    replay_enabled = core15_llm_execution_controls(
        {"NO_LLM_CACHE": "1", "HYPATIAX_LLM_REPLAY_DIR": "/tmp/replay"},
        engine_max_retries=3, llm_candidates_default=3,
    )
    cache_enabled = core15_llm_execution_controls(
        {"NO_LLM_CACHE": "1", "HYPATIAX_LLM_CACHE_DIR": "/tmp/cache"},
        engine_max_retries=3, llm_candidates_default=3,
    )
    retry_changed = core15_llm_execution_controls(
        {"NO_LLM_CACHE": "1"}, engine_max_retries=2, llm_candidates_default=3
    )
    candidates_changed = core15_llm_execution_controls(
        {"NO_LLM_CACHE": "1"}, engine_max_retries=3, llm_candidates_default=4
    )
    assert baseline["provider_sdk_max_retries"] == 0
    assert baseline["provider_sdk_retries_disabled"] is True
    assert baseline["replay"]["enabled"] is False
    assert replay_enabled["replay"]["enabled"] is True
    assert cache_enabled["response_cache"]["configured"] is True

    payload = {
        "model_identifier": "claude-sonnet-4-6",
        "prompt_template_sha256": "a" * 64,
        "dependency_manifest_sha256": "b" * 64,
        "runtime": {"python_version": "3.12.1"},
        "installed_packages": {"anthropic": "0.73.0"},
        "experiment_config": {"llm_execution_controls": baseline},
        "sources_sha256": {"engine": "c" * 64},
    }
    saved = build_core15_reproducibility_manifest(payload)
    for controls in (replay_enabled, cache_enabled, retry_changed, candidates_changed):
        changed_payload = {**payload, "experiment_config": {"llm_execution_controls": controls}}
        current = build_core15_reproducibility_manifest(changed_payload)
        assert validate_core15_reproducibility_manifest(
            {"__reproducibility_manifest__": saved}, current
        ) == ["checkpoint reproducibility manifest differs from the current execution environment"]


def test_core15_llm_execution_controls_reject_invalid_retry_or_candidate_budgets():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import core15_llm_execution_controls
    for kwargs in (
        {"engine_max_retries": 0},
        {"engine_max_retries": 3, "llm_candidates_default": 0},
    ):
        try:
            core15_llm_execution_controls({}, **kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid LLM execution controls must fail closed")


def test_core15_prompt_execution_contract_freezes_source_flags_and_config():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import core15_prompt_execution_contract
    sources = {key: "source-" + key for key in (
        "build_prompt", "generate_hypotheses", "parse_response", "llm_config", "flag_on", "legacy_allowed")}
    config = {"model": "claude-sonnet-4-6", "temperature": 0.25, "max_tokens": 2000, "n_candidates_default": 3}
    baseline = core15_prompt_execution_contract(source_texts=sources, environment={}, config=config)
    assert baseline["effective_flags"] == {"prompt_hints_disabled": True, "legacy_allowed": False}
    assert baseline == core15_prompt_execution_contract(source_texts=dict(reversed(list(sources.items()))), environment={}, config=config)
    changed_source = dict(sources); changed_source["build_prompt"] += "-changed"
    changed_config = {**config, "temperature": 0.2}
    legacy_env = {"HYPATIAX_DISABLE_PROMPT_HINTS": "0", "HYPATIAX_ALLOW_LEGACY": "1"}
    assert core15_prompt_execution_contract(source_texts=changed_source, environment={}, config=config)["fingerprint_sha256"] != baseline["fingerprint_sha256"]
    assert core15_prompt_execution_contract(source_texts=sources, environment={}, config=changed_config)["fingerprint_sha256"] != baseline["fingerprint_sha256"]
    assert core15_prompt_execution_contract(source_texts=sources, environment=legacy_env, config=config)["fingerprint_sha256"] != baseline["fingerprint_sha256"]


def test_core15_prompt_execution_contract_rejects_unsafe_hint_override():
    from hypatiax.experiments.benchmarks.exp1_ablation_contracts import core15_prompt_execution_contract
    sources = {key: "source" for key in ("build_prompt", "generate_hypotheses", "parse_response", "llm_config", "flag_on", "legacy_allowed")}
    config = {"model": "claude-test", "temperature": 0.25, "max_tokens": 2000, "n_candidates_default": 3}
    try:
        core15_prompt_execution_contract(source_texts=sources, environment={"HYPATIAX_DISABLE_PROMPT_HINTS": "0"}, config=config)
    except ValueError as exc:
        assert "HYPATIAX_ALLOW_LEGACY" in str(exc)
    else:
        raise AssertionError("legacy prompt hints must fail closed without explicit override")
