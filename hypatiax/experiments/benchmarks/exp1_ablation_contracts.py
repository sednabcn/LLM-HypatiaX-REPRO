"""Stable contracts shared by Exp1 ablation shard gates and regression tests.

This module deliberately validates *assigned* Core-15 equations at worker scope.
The aggregate gate remains responsible for validating the complete 0..14 registry.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Iterable

CORE15_SHARD_EQUATION_IDS = {
    "chemistry": (0, 1, 2),
    "biology": (3, 4, 5),
    "physics": (6, 7, 8),
    "defi_amm": (9, 10, 11),
    "defi_risk": (12, 13, 14),
}

# Backwards-compatible aliases accepted by exp1_ablation.py's shard filter.
CORE15_SHARD_EQUATION_IDS.update({
    "amm": (9, 10, 11),
    "liquidity": (9, 10, 11),
    "risk_var": (12,),
    "expected_shortfall": (12,),
    "liquidation": (13,),
    "risk": (14,),
    "lending": (),
    "staking": (),
    "trading": (),
    "derivatives": (),
})


CORE15_REPRODUCIBILITY_MANIFEST_VERSION = "core15_reproducibility_v1"


def build_core15_reproducibility_manifest(payload: dict) -> dict:
    """Build a canonical, content-addressed Core-15 execution manifest."""
    if not isinstance(payload, dict): raise TypeError("Core-15 reproducibility payload must be an object")
    required = ("model_identifier", "prompt_template_sha256", "dependency_manifest_sha256", "runtime", "installed_packages", "experiment_config", "sources_sha256")
    missing = [key for key in required if key not in payload or payload[key] in (None, "", {})]
    if missing: raise ValueError("Core-15 reproducibility manifest is incomplete: " + ", ".join(missing))
    for key in ("prompt_template_sha256", "dependency_manifest_sha256"):
        if not isinstance(payload[key], str) or not re.fullmatch(r"[0-9a-f]{64}", payload[key]): raise ValueError(f"{key} must be a lowercase SHA-256")
    manifest = {"schema_version": CORE15_REPRODUCIBILITY_MANIFEST_VERSION, **payload}
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")
    manifest["fingerprint_sha256"] = hashlib.sha256(canonical).hexdigest()
    return manifest


def validate_core15_reproducibility_manifest(checkpoint: dict, current: dict) -> list[str]:
    """Fail closed if a checkpoint lacks or differs from the current run manifest."""
    if not isinstance(checkpoint, dict): return ["checkpoint root must be an object"]
    saved = checkpoint.get("__reproducibility_manifest__")
    if not isinstance(saved, dict): return ["checkpoint is missing __reproducibility_manifest__; legacy resume is uncertified"]
    if not isinstance(current, dict) or not isinstance(current.get("fingerprint_sha256"), str): return ["current Core-15 reproducibility manifest is invalid"]
    if saved != current: return ["checkpoint reproducibility manifest differs from the current execution environment"]
    return []

def validate_archived_core15_reproducibility_manifest(checkpoint: dict) -> list[str]:
    """Validate an archived worker manifest without comparing it to the recovery host."""
    if not isinstance(checkpoint, dict):
        return ["checkpoint root must be an object"]
    saved = checkpoint.get("__reproducibility_manifest__")
    if not isinstance(saved, dict):
        return ["checkpoint is missing __reproducibility_manifest__; archived aggregation is uncertified"]
    if saved.get("schema_version") != CORE15_REPRODUCIBILITY_MANIFEST_VERSION:
        return ["archived Core-15 reproducibility manifest has an unsupported schema version"]
    payload = {
        key: value for key, value in saved.items()
        if key not in {"schema_version", "fingerprint_sha256"}
    }
    try:
        expected = build_core15_reproducibility_manifest(payload)
    except (TypeError, ValueError) as exc:
        return [f"archived Core-15 reproducibility manifest is invalid: {exc}"]
    if saved != expected:
        return ["archived Core-15 reproducibility manifest fingerprint is invalid"]
    return []



def core15_llm_execution_controls(
    environment: dict,
    *,
    engine_max_retries: int,
    llm_candidates_default: int = 3,
) -> dict:
    """Return the effective LLM retry/candidate/cache controls for the run manifest.

    Cache roots are recorded as configuration, not treated as immutable cache
    contents. A fresh live run must still disable replay/cache inputs explicitly.
    """
    if not isinstance(environment, dict):
        raise TypeError("Core-15 LLM execution environment must be an object")
    if type(engine_max_retries) is not int or engine_max_retries < 1:
        raise ValueError("engine_max_retries must be a positive integer")
    if type(llm_candidates_default) is not int or llm_candidates_default < 1:
        raise ValueError("llm_candidates_default must be a positive integer")
    replay_dir = environment.get("HYPATIAX_LLM_REPLAY_DIR") or None
    response_cache_dir = environment.get("HYPATIAX_LLM_CACHE_DIR") or None
    freeze_cache_file = environment.get("HYPATIAX_LLM_FREEZE_CACHE") or None
    return {
        "engine_search_max_retries": engine_max_retries,
        "llm_candidates_per_call_default": llm_candidates_default,
        "provider_sdk_max_retries": 0,
        "provider_sdk_retries_disabled": True,
        "replay": {"enabled": replay_dir is not None, "directory": replay_dir},
        "response_cache": {"configured": response_cache_dir is not None, "directory": response_cache_dir},
        "freeze_cache": {"configured": freeze_cache_file is not None, "path": freeze_cache_file},
        "no_llm_cache_flag": environment.get("NO_LLM_CACHE"),
    }


def core15_prompt_execution_contract(*, source_texts: dict, environment: dict, config: dict) -> dict:
    """Fingerprint prompt construction, parsing, and effective prompt-hint controls.

    Source text is hashed, never persisted. Only non-secret prompt flags are
    interpreted; API keys and prompt/data contents are excluded.
    """
    required_sources = ("build_prompt", "generate_hypotheses", "parse_response",
                        "llm_config", "flag_on", "legacy_allowed")
    if not isinstance(source_texts, dict) or any(
        not isinstance(source_texts.get(key), str) or not source_texts[key]
        for key in required_sources
    ):
        raise ValueError("Core-15 prompt contract requires all prompt/parse/flag source texts")
    if not isinstance(environment, dict) or not isinstance(config, dict):
        raise TypeError("Core-15 prompt contract environment and config must be objects")
    raw_hint = environment.get("HYPATIAX_DISABLE_PROMPT_HINTS")
    raw_legacy = environment.get("HYPATIAX_ALLOW_LEGACY")
    if raw_hint not in (None, "1", "0"):
        raise ValueError("HYPATIAX_DISABLE_PROMPT_HINTS must be unset, '1', or '0'")
    if raw_legacy not in (None, "0", "1"):
        raise ValueError("HYPATIAX_ALLOW_LEGACY must be unset, '0', or '1'")
    if raw_hint == "0" and raw_legacy != "1":
        raise ValueError("HYPATIAX_DISABLE_PROMPT_HINTS='0' requires HYPATIAX_ALLOW_LEGACY='1'")
    required_config = ("model", "temperature", "max_tokens", "n_candidates_default")
    missing = [key for key in required_config if key not in config or config[key] in (None, "")]
    if missing:
        raise ValueError("Core-15 prompt contract is missing config: " + ", ".join(missing))
    source_hashes = {key: hashlib.sha256(source_texts[key].encode("utf-8")).hexdigest()
                     for key in sorted(required_sources)}
    contract = {
        "schema_version": "core15_prompt_execution_v1",
        "source_sha256": source_hashes,
        "effective_flags": {"prompt_hints_disabled": raw_hint in (None, "1"),
                            "legacy_allowed": raw_legacy == "1"},
        "config": dict(config),
    }
    canonical = json.dumps(contract, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, default=str).encode("utf-8")
    contract["fingerprint_sha256"] = hashlib.sha256(canonical).hexdigest()
    return contract


def expected_equation_ids(task_ids: Iterable[str]) -> tuple[int, ...]:
    """Resolve workflow task slugs to stable global Core-15 equation IDs."""
    ids = []
    unknown = []
    for raw in task_ids:
        slug = str(raw).strip().lower()
        if not slug:
            continue
        if slug not in CORE15_SHARD_EQUATION_IDS:
            unknown.append(slug)
            continue
        ids.extend(CORE15_SHARD_EQUATION_IDS[slug])
    if unknown:
        raise ValueError(f"unknown Exp1 ablation shard task ID(s): {sorted(set(unknown))}")
    return tuple(sorted(set(ids)))


def validate_shard_checkpoint(
    checkpoint: dict,
    task_ids: Iterable[str],
    arms: Iterable[str],
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for only this shard's assigned equations.

    A completed arm may legitimately contain a failed model outcome or timeout:
    completion records the attempt; success records its scientific outcome.
    """
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(checkpoint, dict):
        return ["checkpoint root must be a JSON object"], warnings
    assigned = expected_equation_ids(task_ids)
    if not assigned:
        return ["shard task IDs resolve to no Core-15 equations"], warnings

    arm_names = tuple(arms)
    for eq_id in assigned:
        key = str(eq_id)
        row = checkpoint.get(key)
        if not isinstance(row, dict):
            errors.append(f"equation {key}: missing assigned equation record")
            continue
        missing = [
            arm for arm in arm_names
            if not isinstance(row.get(arm), dict)
            or row[arm].get("completed") is not True
        ]
        if missing:
            errors.append(f"equation {key}: missing/incomplete arm(s) {missing}")
            continue

        hypatia = row.get("hypatia") or {}
        nollm = row.get("hypatia_nollm") or {}

        for arm_name in ("hypatia", "hypatia_nollm"):
            arm_row = row.get(arm_name)
            if not isinstance(arm_row, dict):
                continue
            if arm_row.get("protocol_events_required") is True:
                if "protocol_events" not in arm_row:
                    errors.append(
                        f"equation {key}: {arm_name} requires protocol_events"
                    )
                else:
                    event_errors = validate_integrated_protocol_events(
                        arm_row.get("protocol_events")
                    )
                    errors.extend(
                        f"equation {key}: {arm_name}: {message}"
                        for message in event_errors
                    )
            elif "protocol_events" in arm_row:
                event_errors = validate_integrated_protocol_events(
                    arm_row.get("protocol_events")
                )
                errors.extend(
                    f"equation {key}: {arm_name}: {message}"
                    for message in event_errors
                )

        if "hypatia_nollm" in arm_names and nollm.get("llm_called") is True:
            errors.append(f"equation {key}: hypatia_nollm made an LLM call")
        elif "hypatia_nollm" in arm_names and nollm.get("llm_attempted") is True:
            errors.append(f"equation {key}: hypatia_nollm attempted an LLM call")
        elif "hypatia_nollm" in arm_names and (
            nollm.get("llm_called") is None or nollm.get("llm_attempted") is None
        ):
            warnings.append(
                f"equation {key}: missing LLM attempt/call telemetry on hypatia_nollm; "
                "LLM-free status is unproven"
            )
        if "hypatia" in arm_names and hypatia.get("llm_called") is not True:
            if hypatia.get("timed_out"):
                warnings.append(f"equation {key}: hypatia timed out before a live LLM call")
            else:
                errors.append(
                    f"equation {key}: hypatia has no evidence of a live LLM call "
                    f"(llm_called={hypatia.get('llm_called')!r})"
                )
        elif "hypatia" in arm_names and hypatia.get("success") is False:
            warnings.append(
                f"equation {key}: hypatia failed after a live LLM call; retained as a negative result"
            )
    return errors, warnings




INTEGRATED_PROTOCOL_EVENTS_VERSION = "integrated_hypatiax_core15_v0.1"


def build_integrated_protocol_events(result: dict) -> dict:
    """Create a conservative, versioned event projection from engine evidence.

    Unknown lifecycle events remain null with an explanation. The full discovery
    report is persisted separately so this projection never replaces raw evidence.
    """
    result = result if isinstance(result, dict) else {}
    report = result.get("discovery_report")
    if not isinstance(report, dict):
        report = (result.get("metadata") or {}).get("discovery_report")
    if not isinstance(report, dict):
        report = None

    candidates = []
    if report is not None:
        for key in ("candidates", "candidate_records", "candidate_results"):
            value = report.get(key)
            if isinstance(value, list):
                candidates = [item for item in value if isinstance(item, dict)]
                break

    engine_telemetry = result.get("candidate_selection_telemetry")
    if not isinstance(engine_telemetry, dict):
        engine_telemetry = None
    selected_id = report.get("selected_candidate_id") if report else None
    if selected_id is None and engine_telemetry is not None:
        if engine_telemetry.get("status") == "selected":
            selected_id = engine_telemetry.get("selected_candidate_id")
    selected = next(
        (item for item in candidates
         if selected_id is not None
         and item.get("candidate_id", item.get("id")) == selected_id),
        None,
    )
    selected_source = selected.get("source") if selected else None
    if selected_source is None and engine_telemetry is not None:
        if engine_telemetry.get("status") == "selected":
            selected_source = engine_telemetry.get("selected_candidate_source")
    selected_predictor_identity = result.get("selected_predictor_identity")
    if selected_predictor_identity is None and selected is not None:
        selected_predictor_identity = selected.get("predictor_identity")
    selected_candidate_predictor_identity = (
        selected.get("predictor_identity") if selected is not None else None
    )
    llm_candidates = [
        item for item in candidates
        if str(item.get("source", "")).lower() == "llm_proposal"
    ]
    accepted = [item for item in llm_candidates if item.get("eligible") is True]
    rejected = [item for item in llm_candidates if item.get("eligible") is False]

    def explicit_bool(key):
        value = result.get(key)
        return value if isinstance(value, bool) else None

    llm_attempted = explicit_bool("llm_attempted")
    llm_called = explicit_bool("llm_called")
    proposal_generated = explicit_bool("llm_proposal_generated")
    replayed = explicit_bool("llm_response_replayed")
    selection_status = (
        report.get("status") if report
        else engine_telemetry.get("status") if engine_telemetry is not None
        else None
    )
    # A strategy/generation path describes an attempted execution path, not
    # necessarily the route that produced a selected predictor. In particular,
    # failure adapters commonly report strategy="error" and generation_path
    # without selecting any candidate. Only explicit selected-route evidence,
    # or the selected candidate's own source, may populate this field.
    route = result.get("selected_route")
    if route is None and selected is not None:
        route = result.get("discovery_engine") or selected_source
    elif route is None and engine_telemetry is not None:
        if engine_telemetry.get("status") == "selected":
            route = engine_telemetry.get("selected_candidate_source")

    physics_records = [
        item for item in candidates
        if str(item.get("source", "")).lower() in {"domain_template", "physics_aware"}
    ]
    # A candidate record proves that a candidate reached the audit pool; it does
    # not prove that the PhysicsAware fallback execution path was entered.
    # Only explicit engine telemetry (or an explicit report field) can establish
    # an attempt. Preserve unknown for older engine results.
    physics_attempted = explicit_bool("physics_fallback_attempted")
    if physics_attempted is None and report is not None:
        report_attempted = report.get("physics_fallback_attempted")
        if isinstance(report_attempted, bool):
            physics_attempted = report_attempted
    physics_success = explicit_bool("physics_fallback_success")
    physics_selected = (
        selected_source in {"domain_template", "physics_aware"}
        if selected is not None else None
    )
    physics_error = result.get("physics_fallback_error")
    if not isinstance(physics_error, str):
        physics_error = None

    return {
        "schema_version": INTEGRATED_PROTOCOL_EVENTS_VERSION,
        "proposal": {
            "requested": llm_attempted,
            "returned": llm_called,
            "generated": proposal_generated,
            "replayed": replayed,
            "parsed_count": result.get("llm_parsed_candidate_count"),
            "parsed_unknown_reason": (
                None if isinstance(result.get("llm_parsed_candidate_count"), int)
                else "engine did not expose a parsed candidate count"
            ),
            "accepted_for_consideration_count": len(accepted) if report is not None else None,
            "rejected_count": len(rejected) if report is not None else None,
            "rejection_reasons": [
                {"candidate_id": item.get("candidate_id", item.get("id")),
                 "reasons": item.get("rejection_reasons")}
                for item in rejected
            ],
            "candidate_evidence_unknown_reason": (
                None if report is not None
                else "discovery report unavailable; candidate lifecycle cannot be counted"
            ),
            "provider": {
                "model": result.get("llm_model"),
                "prompt_sha256": result.get("llm_prompt_sha256"),
                "response_source": result.get("llm_response_source"),
                "request_count": result.get("llm_provider_request_count"),
                "sdk_max_retries": result.get("llm_sdk_max_retries"),
                "sdk_retries_disabled": result.get("llm_sdk_retries_disabled"),
                "temperature_requested": result.get("llm_temperature_requested"),
                "temperature_sent": result.get("llm_temperature_sent"),
                "max_tokens_requested": result.get("llm_max_tokens_requested"),
                "parsed_candidate_count": result.get("llm_parsed_candidate_count"),
                "returned_candidate_count": result.get("llm_returned_candidate_count"),
                "input_tokens": result.get("llm_input_tokens"),
                "output_tokens": result.get("llm_output_tokens"),
                "cache_read_input_tokens": result.get("llm_cache_read_input_tokens"),
                "cache_creation_input_tokens": result.get("llm_cache_creation_input_tokens"),
            },
        },
        "routing": {
            "selected_route": route,
            "routing_reason": result.get("routing_reason"),
            "selected_candidate_id": selected_id,
            "selected_candidate_source": selected_source,
            "selected_predictor_identity": selected_predictor_identity,
            "selected_candidate_predictor_identity": selected_candidate_predictor_identity,
            "selection_status": selection_status,
            "selection_unknown_reason": (
                None if report is not None or engine_telemetry is not None
                else "discovery report and engine selection telemetry unavailable"
            ),
        },
        "fallbacks": {
            "candidate_selection": {
                "report_available": report is not None,
                "status": selection_status,
                "selected_candidate_id": selected_id,
                "reason": (
                    None if report is not None or engine_telemetry is not None
                    else "discovery report and engine selection telemetry unavailable"
                ),
                "engine_telemetry": engine_telemetry,
                "llm_unavailable_fallback_used": (
                    True if (
                        selection_status == "llm_unavailable_fallback_used"
                        or (
                            engine_telemetry is not None
                            and engine_telemetry.get("provider_unavailable_fallback_used") is True
                        )
                    )
                    else False if selection_status in {
                        "accepted", "accepted_with_warnings", "provisional", "selected"
                    }
                    else None
                ),
            },
            "physics_aware": {
                "attempted": physics_attempted,
                "selected": physics_selected,
                "candidate_ids": [
                    item.get("candidate_id", item.get("id"))
                    for item in physics_records
                ],
                "success": physics_success,
                "error": physics_error,
                "unknown_reason": (
                    None if physics_attempted is not None
                    else "engine did not expose an explicit PhysicsAware fallback attempt event"
                ),
            },
            "failure_evidence": {
                "timed_out": explicit_bool("timed_out"),
                "predictor_valid": explicit_bool("predictor_valid"),
                "fallback_failed": explicit_bool("fallback_failed"),
                "reason": (
                    result.get("failure_reason")
                    if isinstance(result.get("failure_reason"), str)
                    else result.get("error")
                    if isinstance(result.get("error"), str)
                    else None
                ),
            },
        },
    }


def validate_integrated_protocol_events(events: dict) -> list[str]:
    """Validate event envelope shape without rejecting explicit unknown values."""
    errors = []
    if not isinstance(events, dict):
        return ["protocol_events must be an object"]
    if events.get("schema_version") != INTEGRATED_PROTOCOL_EVENTS_VERSION:
        errors.append("protocol_events has an unsupported schema_version")
    for key in ("proposal", "routing", "fallbacks"):
        if not isinstance(events.get(key), dict):
            errors.append(f"protocol_events.{key} must be an object")
    proposal = events.get("proposal")
    if isinstance(proposal, dict):
        for key in ("requested", "returned", "generated", "replayed",
                    "parsed_count", "accepted_for_consideration_count", "rejected_count",
                    "provider"):
            if key not in proposal:
                errors.append(f"protocol_events.proposal missing {key}")
        provider = proposal.get("provider")
        if not isinstance(provider, dict):
            errors.append("protocol_events.proposal.provider must be an object")
        else:
            for key in ("model", "prompt_sha256", "response_source", "request_count",
                        "sdk_max_retries", "sdk_retries_disabled", "temperature_requested",
                        "temperature_sent", "max_tokens_requested", "parsed_candidate_count",
                        "returned_candidate_count"):
                if key not in provider:
                    errors.append(f"protocol_events.proposal.provider missing {key}")
            if proposal.get("returned") is True:
                if provider.get("response_source") != "live_api_response":
                    errors.append("live LLM response lacks live_api_response provenance")
                if provider.get("request_count") != 1:
                    errors.append("live LLM response must record exactly one provider request")
                if provider.get("sdk_max_retries") != 0 or provider.get("sdk_retries_disabled") is not True:
                    errors.append("live LLM response does not prove SDK retries are disabled")
                if provider.get("temperature_sent") is not True:
                    errors.append("live LLM response does not prove the frozen temperature was sent")
                prompt_hash = provider.get("prompt_sha256")
                if not isinstance(prompt_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", prompt_hash):
                    errors.append("live LLM response has no valid prompt SHA-256")
            if provider.get("response_source") == "live_api_error":
                if provider.get("request_count") != 1:
                    errors.append("provider error must retain exactly one attempted provider request")
                if provider.get("sdk_max_retries") != 0 or provider.get("sdk_retries_disabled") is not True:
                    errors.append("provider error does not prove SDK retries are disabled")
                prompt_hash = provider.get("prompt_sha256")
                if not isinstance(prompt_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", prompt_hash):
                    errors.append("provider error has no valid prompt SHA-256")
            if proposal.get("replayed") is True:
                if provider.get("response_source") != "replay_cache":
                    errors.append("replayed proposal lacks replay_cache provenance")
                if provider.get("request_count") != 0:
                    errors.append("replayed proposal must record zero provider requests")
    routing = events.get("routing")
    if isinstance(routing, dict):
        for key in ("selected_route", "selected_candidate_id", "selected_candidate_source",
                    "selection_status"):
            if key not in routing:
                errors.append(f"protocol_events.routing missing {key}")
        predictor_identity = routing.get("selected_predictor_identity")
        candidate_identity = routing.get("selected_candidate_predictor_identity")
        for label, value in (
            ("selected predictor", predictor_identity),
            ("selected candidate predictor", candidate_identity),
        ):
            if value is not None and (
                not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            ):
                errors.append(f"{label} identity must be a lowercase SHA-256")
        if (
            predictor_identity is not None
            and candidate_identity is not None
            and predictor_identity != candidate_identity
        ):
            errors.append(
                "selected predictor identity does not match the selected candidate identity"
            )
    fallbacks = events.get("fallbacks")
    if isinstance(fallbacks, dict):
        for key in ("candidate_selection", "physics_aware"):
            if not isinstance(fallbacks.get(key), dict):
                errors.append(f"protocol_events.fallbacks.{key} must be an object")
        if not isinstance(fallbacks.get("failure_evidence"), dict):
            errors.append("protocol_events.fallbacks.failure_evidence must be an object")
        else:
            for key in ("timed_out", "predictor_valid", "fallback_failed", "reason"):
                if key not in fallbacks["failure_evidence"]:
                    errors.append(f"protocol_events.fallbacks.failure_evidence missing {key}")
        candidate_selection = fallbacks.get("candidate_selection")
        if isinstance(candidate_selection, dict):
            if "llm_unavailable_fallback_used" not in candidate_selection:
                errors.append("protocol_events.fallbacks.candidate_selection missing llm_unavailable_fallback_used")
            # Optional for compatibility with protocol-event records written
            # before engine-level candidate-selection telemetry was introduced.
            telemetry = candidate_selection.get("engine_telemetry")
            if telemetry is not None:
                if not isinstance(telemetry, dict):
                    errors.append("protocol_events.fallbacks.candidate_selection.engine_telemetry must be an object or null")
                else:
                    for key in (
                        "schema_version", "status", "attempt_count", "candidate_count",
                        "rejected_candidate_count", "provider_unavailable",
                        "provider_unavailable_fallback_used", "timed_out",
                        "selected_candidate_id", "selected_candidate_source", "error",
                    ):
                        if key not in telemetry:
                            errors.append(
                                "protocol_events.fallbacks.candidate_selection.engine_telemetry "
                                f"missing {key}"
                            )
        physics = fallbacks.get("physics_aware")
        if isinstance(physics, dict):
            for key in ("attempted", "selected", "success", "error", "candidate_ids", "unknown_reason"):
                if key not in physics:
                    errors.append(f"protocol_events.fallbacks.physics_aware missing {key}")
    return errors


def scientific_audit_readiness(fit_rows):
    """Summarize explicit scientific outcomes without treating rejection as incompletion.

    Each row is (equation_key, condition, scientific_status). Only explicit
    pass/failed outcomes complete the audit; missing or unknown values fail closed.
    """
    passed, rejected, missing = [], [], []
    for equation_key, condition, status in fit_rows:
        item = (equation_key, condition)
        if status == "pass":
            passed.append(item)
        elif status == "failed":
            rejected.append(item)
        else:
            missing.append(item)
    total = len(passed) + len(rejected) + len(missing)
    complete = total > 0 and not missing
    validity_rate = len(passed) / total if total else None
    return {
        "complete": complete,
        "passed": passed,
        "rejected": rejected,
        "missing": missing,
        "total": total,
        "validity_rate": validity_rate,
    }


def formula_pathology_reasons(code: str | None) -> list[str]:
    """v3c-style, non-operative formula pathology diagnostics for Exp1 records.

    These labels are annotations only: they never reject a candidate, change a
    predictor, affect model selection, or alter the ablation's result accounting.
    """
    if not isinstance(code, str) or not code.strip():
        return []
    reasons = []
    if re.search(r"\bnan\b", code):
        reasons.append("bare_nan_token")
    low = code.lower()
    for pattern, reason in (
        ("1/0", "literal_division_by_zero"),
        ("np.inf", "numpy_infinity_literal"),
        ("**1000", "extreme_power_literal"),
    ):
        if pattern in low:
            reasons.append(reason)
    return reasons


def build_core15_discovery_problem(
    equation: dict,
    safe_variable_names: Iterable[str],
    seed: int,
):
    """Build an explicit, label-free scientific contract for one Core-15 task.

    The contract contains only declared input ranges and equation-structure
    requirements. It never receives train/test/far target arrays or scores.
    Variable names are the sanitized names passed to the symbolic engine.
    """
    from hypatiax.tools.symbolic.discovery_contracts import (
        ConstraintSpec,
        DiscoveryBudget,
        DiscoveryProblem,
    )

    names = tuple(str(name) for name in safe_variable_names)
    original_names = tuple(str(name) for name in equation.get("vars", ()))
    train_ranges = tuple(equation.get("train_range", ()))
    if not names or len(names) != len(original_names) or len(train_ranges) != len(names):
        raise ValueError("Core-15 contract requires aligned variables and training ranges")

    domains = {}
    for safe_name, bounds in zip(names, train_ranges):
        if len(bounds) != 2:
            raise ValueError(f"invalid training range for {safe_name}")
        low, high = float(bounds[0]), float(bounds[1])
        if not (low < high):
            raise ValueError(f"invalid training range for {safe_name}: {(low, high)}")
        domains[safe_name] = {"minimum": low, "maximum": high}

    constraints = [
        ConstraintSpec(
            "core15.required_variables",
            "required_variables",
            severity="hard",
            source="core15_benchmark_contract",
            parameters={"variables": list(names)},
            description="Every declared independent input must occur in the selected expression.",
        ),
        ConstraintSpec(
            "core15.finite_training_domain",
            "finite_output_screen",
            severity="hard",
            source="core15_benchmark_contract",
            description="Expression must remain finite on a deterministic grid over the declared training domain.",
        ),
    ]

    def add(kind, suffix, parameters=None, description=""):
        constraints.append(ConstraintSpec(
            f"core15.{suffix}",
            kind,
            severity="hard",
            source="core15_benchmark_contract",
            parameters=parameters or {},
            description=description,
        ))

    equation_name = str(equation.get("name", "")).strip().lower()
    safe_by_original = dict(zip(original_names, names))
    if equation_name == "impermanent loss":
        add("nonpositive_output_screen", "impermanent_loss_nonpositive",
            description="Impermanent loss is non-positive relative to the hold benchmark.")
    else:
        add("positive_output_screen", "core15_positive_output",
            description="This Core-15 target family is positive over its declared training domain.")

    if equation_name == "arrhenius":
        add("required_functions", "arrhenius_exponential", {"functions": ["exp"]},
            "Arrhenius kinetics requires exponential dependence.")
        add("required_inverse_inside_function", "arrhenius_reciprocal_temperature",
            {"function": "exp", "variable": safe_by_original["T"]},
            "The exponential argument must depend on reciprocal absolute temperature.")
        add("no_nested_functions", "arrhenius_no_nested_exponential", {"functions": ["exp"]},
            "Nested exponentials are not part of the declared Arrhenius family.")
    elif equation_name == "impermanent loss":
        add("required_power", "impermanent_loss_square_root",
            {"variable": safe_by_original["r"], "exponent": 0.5},
            "The constant-product impermanent-loss family contains a square-root price-ratio term.")
        add("reciprocal_even_in", "impermanent_loss_reciprocal_symmetry",
            {"variable": safe_by_original["r"]},
            "Impermanent loss is invariant under reciprocal price-ratio transformation.")
    elif equation_name == "ideal gas law":
        add("required_power", "ideal_gas_mole_linearity",
            {"variable": safe_by_original["n"], "exponent": 1.0},
            "The ideal-gas law is linear in amount of substance.")
        add("required_power", "ideal_gas_temperature_linearity",
            {"variable": safe_by_original["T"], "exponent": 1.0},
            "The ideal-gas law is linear in absolute temperature.")
        add("required_power", "ideal_gas_inverse_volume",
            {"variable": safe_by_original["V"], "exponent": -1.0},
            "The ideal-gas law is inverse in volume.")
        add("no_variable_exponents", "ideal_gas_constant_exponents",
            description="Ideal-gas exponents are fixed, not input-dependent.")
    elif equation_name == "michaelis-menten":
        add("variable_in_denominator", "michaelis_menten_saturation_denominator",
            {"variable": safe_by_original["S"]},
            "Michaelis-Menten kinetics has substrate concentration in its saturation denominator.")
        add("monotone_concave_in", "michaelis_menten_saturating_shape",
            {"variable": safe_by_original["S"]},
            "The Michaelis-Menten rate is increasing and concave-down over the declared substrate domain.")
    elif equation_name == "kinetic energy":
        add("required_power", "kinetic_energy_mass_linearity",
            {"variable": safe_by_original["m"], "exponent": 1.0},
            "Classical kinetic energy is linear in mass.")
        add("required_power", "kinetic_energy_velocity_squared",
            {"variable": safe_by_original["v"], "exponent": 2.0, "tolerance": 0.05},
            "Classical kinetic energy is quadratic in velocity.")
        add("forbidden_functions", "kinetic_energy_no_log", {"functions": ["log", "log10"]},
            "A logarithmic transform is not part of the declared kinetic-energy law.")
        add("no_variable_exponents", "kinetic_energy_constant_exponents",
            description="The physical power-law exponents are constants, not input-dependent.")
    elif equation_name == "gravitational force":
        add("required_power", "gravity_linear_mass_1",
            {"variable": safe_by_original["m1"], "exponent": 1.0},
            "Newtonian gravity is linear in the first mass.")
        add("required_power", "gravity_linear_mass_2",
            {"variable": safe_by_original["m2"], "exponent": 1.0},
            "Newtonian gravity is linear in the second mass.")
        add("required_power", "gravity_inverse_square_distance",
            {"variable": safe_by_original["r"], "exponent": -2.0},
            "Newtonian gravity has inverse-square distance dependence.")
        add("forbidden_functions", "gravity_no_log", {"functions": ["log", "log10"]},
            "Logarithmic transforms are not part of the declared Newtonian force law.")
        add("no_variable_exponents", "gravity_constant_exponents",
            description="Newtonian mass and distance exponents are constants.")
    elif equation_name == "logistic growth":
        add("required_power", "logistic_quadratic_population",
            {"variable": safe_by_original["N"], "exponent": 2.0},
            "The logistic growth law contains a quadratic population term.")
        add("monotone_concave_in", "logistic_training_domain_shape",
            {"variable": safe_by_original["N"]},
            "On the declared pre-carrying-capacity training interval, logistic growth is increasing and concave-down.")

    return DiscoveryProblem(
        target_name=str(equation.get("name", "Core-15 target")),
        variable_names=names,
        domain=str(equation.get("domain", "general")).lower().replace(" ", "_"),
        variable_domains=domains,
        constraints=tuple(constraints),
        split_protocol={
            "training_domain_only": True,
            "held_out_targets_available_to_selector": False,
            "far_ood_target_data_available_to_selector": False,
        },
        budget=DiscoveryBudget(
            max_search_attempts=3,
            max_candidates=100,
            max_llm_calls=1,
            seed=int(seed),
        ),
        metadata={
            "contract_family": "exp1_core15",
            "contract_version": 1,
            "equation_name": str(equation.get("name", "")),
            "original_variable_names": list(original_names),
            "safe_variable_names": list(names),
            "scientific_priors_are_declared": True,
            # These physical laws are screened in original input/target space.
            # Signed-log preprocessing changes their algebraic structure and can
            # make an exact physical law appear to contain forbidden log terms.
            "preserve_original_variable_space": equation_name in {
                "kinetic energy", "gravitational force", "ideal gas law",
            },
        },
    )


def audit_core15_expression(equation: dict, expression: str, seed: int) -> dict:
    """Return a post-selection scientific audit without changing benchmark metrics."""
    from hypatiax.tools.symbolic.discovery_validation import CandidateValidator

    problem = build_core15_discovery_problem(
        equation, equation.get("vars", ()), seed
    )
    return CandidateValidator().validate(
        problem,
        expression,
        source="unknown",
        search_strategy="audit_only",
        seed=seed,
    ).to_dict()
