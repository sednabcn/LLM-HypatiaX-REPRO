"""
HypatiaX Hybrid Discovery System v5.4
======================================
Adds five NaN RMSE / NRMSE fixes (RC-1 … RC-5, FIX-NAN v5.4) on top of
the v5.3 engineering-hardening rewrite.

What v5.4 fixes (NaN RMSE / NRMSE root causes)
------------------------------------------------
RC-1  Wrong X fed to formula evaluator when _last_X_aug is absent.
    When the engine does not expose _last_X_aug (e.g. base SymbolicEngine),
    the code previously fell back to _X_for_rmse (the ORIGINAL unscaled X).
    The formula was fitted on the log-scaled X, so evaluating it on raw
    magnitudes (e.g. 1e11 kg masses) produced overflow / NaN.
    Fix: fall back to the current post-transform X (= _X_scaled_for_rmse),
    which is correct regardless of whether log-scaling was applied.

RC-2  Inverse log-transform 10**|_y_pred| overflows float64 for |pred|≥309.
    np.power(10., 309.) = inf, which is then replaced with nan, leaving
    too few valid residuals → RMSE = nan.
    Fix: clip the exponent to ≤308 with np.clip(np.abs(_y_pred), 0, 308)
    before calling np.power(10., …).

RC-3  _overflow_count diagnostic was measured AFTER inf→nan replacement,
    so it always reported 0 — masking the real problem.
    Fix: count ~np.isfinite(_y_pred) BEFORE the np.where replacement.

RC-4  NRMSE (= RMSE / std(y_true)) was never computed or returned.
    Callers that need a scale-invariant metric received KeyError.
    Fix: compute nrmse after rmse; guard against near-zero std (constant y);
    add "nrmse" key to both the success and error return dicts.

RC-5  Stale _last_X_aug from a prior discover() call could have a different
    row count than _y_for_rmse, causing lambdify to produce a
    wrong-length array → residuals shape error → exception → nan.
    Fix: validate _X_aug.shape[0] == len(_y_for_rmse); if not, fall back
    to the current scaled X (same as RC-1 fallback).

What v5.3 fixes (from v5.2 review)
------------------------------------
Issue-1 / FIX-A v5.3
    RMSE inverse-transform missing for scale_log=True.
    Gravity-style equations reported RMSE in log-space units rather than
    original units.  Added: y_pred = sign(y_pred) * (10**|y_pred| - 1)
    before the RMSE sqrt when _discover_scale_log=True.

Issue-2 / FIX-A v5.3
    eval() replaced with sympy.lambdify() in the RMSE path.
    eval() with restricted builtins still allows pathological expressions
    (__class__, nested exp explosions).  lambdify() compiles a numpy
    function safely and is faster for repeated evaluation.

Issue-3
    _normalise_expression() no longer calls sympy.simplify().
    Aggressive simplification in the evaluation path can change
    mathematical domains (sqrt(x**2) → Abs(x); log(exp(x)) → x under
    wrong assumptions), silently altering physical meaning.
    A new _display_expression() method applies simplification for
    human-readable output only.

Issue-4
    _last_X_aug / _last_aug_names accessed via getattr() with safe
    defaults so AttributeError cannot surface if SymbolicEngine
    internals change.  (Full fix requires engine to expose these in
    its return dict; tracked as TODO.)

Issue-5
    llm_mode state machine split into:
      self.requested_llm_mode — immutable intent set at __init__
      self.llm_mode           — active mode (may degrade to "none" on
                                missing key or construction failure)
    Prevents the three-way requested/enabled/runtime confusion.

Issue-6
    Warm-start Phase 2 now applies operator constraints to a
    copy.deepcopy of the engine config and swaps it in/out via a
    try/finally block.  The original mutation pattern was thread-unsafe:
    concurrent discover() calls could race on binary_operators.

All earlier fixes (FIX-1 … FIX-6, FIX-A … FIX-D, FIX-C, FIX-POW,
PROD-1 … PROD-7, PIN-1 … PIN-4) are preserved unchanged.

Bug history
-----------
v3.5  use_llm parameter introduced in discover_validate_interpret() signature.
      AnthropicProvider / GoogleProvider imported directly.
      Bug: neither provider was ever called; SymbolicEngineWithLLM never used.

v3.8  Direct LLM imports removed (regression).
      Bug: persisted — use_llm still a no-op.

v4.1-PROD (v40)
      PROD-1…7 performance improvements added.
      Bug: persisted — self.anthropic_provider / self.google_provider set but
      never read; SymbolicEngineWithLLM never imported; use_llm flag never
      checked in method body.

v4.2 / v4.2.1 (hybrid_system.py / v43)
      Variable-name fix, optional import guards added.
      Bug: persisted unchanged.

v5.0  LLM-wiring rewrite (FIX-1 … FIX-6).  Output-correctness bugs below
      were not addressed.

v5.1  Output-correctness fixes (FIX-A … FIX-D) ported from v4.1.

v5.2  FIX-D threshold relaxed (6→4 OOM), FIX-POW, FIX-RATIO, FIX-SIMPLIFY
      (aggressive simplification added — later found to be unsafe, reverted
      in v5.3 Issue-3).

v5.3  This version.  Six engineering issues from code review addressed
      (see above).

Reproducibility pins (inherited from v4.0, preserved in v5.3)
--------------------------------------------------------------
PIN-1   max_retries default = 5  (matches v4 reference run).
PIN-2   Default DiscoveryConfig niterations = 50.
PIN-3   Warm-start Phase 2 disabled by default (_WS_THRESHOLD = -1.0).
PIN-4   enable_physics_fallback default = False.

Public API is backward-compatible: callers that pass use_llm=False (or omit
it) get pure-PySR behaviour identical to v4.1-PROD.
"""

import copy
import hashlib
import json
import logging
import os
import re
from collections import deque
from datetime import datetime
from dataclasses import replace as dataclass_replace
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

import numpy as np
from dotenv import load_dotenv

def _attach_selected_route_provenance(best_result, candidate_attempts, llm_attempt_info, llm_mode_active):
    """Attach route evidence from the selected candidate and observed attempts.

    Unknown or contradictory combinations remain explicitly unclassified.
    """
    attempts = [item for item in (llm_attempt_info or []) if isinstance(item, Mapping)]
    llm_attempted = any(item.get("llm_attempted") is True for item in attempts)
    llm_called = any(item.get("llm_called") is True for item in attempts)
    selected_source = best_result.get("candidate_source")
    # A selected candidate explicitly labelled as a PySR result is itself
    # evidence that the PySR search path was used. Keep the attempt ledger as
    # additional evidence, but do not report False when a compatibility
    # discovery result carries the selected source and has no typed ledger.
    pysr_search_used = (
        selected_source == "pysr_search"
        or any(
            str(getattr(record, "source", "")) == "pysr_search"
            for record, _ in (candidate_attempts or [])
        )
    )
    if selected_source == "llm_proposal":
        route = "llm_selected_after_pysr" if pysr_search_used else "llm_only"
    elif selected_source == "pysr_search":
        if llm_called:
            route = "pysr_selected_after_llm"
        elif llm_attempted:
            route = "pysr_fallback_after_llm_failure"
        elif llm_mode_active in (None, "none"):
            route = "pysr_only_or_llm_unavailable"
        else:
            route = "route_unclassified"
    else:
        route = "route_unclassified"
    best_result["selected_candidate_source"] = selected_source
    best_result["selected_route"] = route
    best_result["pysr_search_used"] = bool(pysr_search_used)
    best_result["llm_mode_active"] = llm_mode_active
    best_result["llm_attempted"] = bool(llm_attempted)
    best_result["llm_called"] = bool(llm_called)
    return best_result

def _build_llm_proposal_acceptance_audit(candidate_records, *, generation_summary=None, selected_candidate_id=None, pareto_candidate_ids=None):
    """Report proposal generation, admission, candidate-gate outcome and selection separately.

    CandidateRecord.eligible is the authoritative result of the candidate validation
    gates. A proposal being generated or admitted is never treated as accepted.
    """
    summary = generation_summary if isinstance(generation_summary, Mapping) else {}
    pareto_ids = set(pareto_candidate_ids or ())
    proposal_records = []
    for record in candidate_records or ():
        source = str(getattr(record, "source", "unknown"))
        metrics = getattr(record, "metrics", {}) or {}
        source_provenance = metrics.get("source_provenance", []) if isinstance(metrics, Mapping) else []
        has_llm_lineage = source == "llm_proposal" or any(
            isinstance(item, Mapping) and item.get("source") == "llm_proposal"
            for item in (source_provenance or [])
        )
        if not has_llm_lineage:
            continue
        candidate_id = str(getattr(record, "candidate_id", "") or "")
        eligible = getattr(record, "eligible", None)
        validation_completed = isinstance(eligible, bool)
        proposal_records.append({
            "candidate_id": candidate_id or None,
            "source": source,
            "admitted": True,
            "validation_completed": validation_completed,
            "accepted_by_candidate_gates": eligible if validation_completed else None,
            "validation_status": (
                "accepted_by_candidate_gates" if eligible is True
                else "rejected_by_candidate_gates" if eligible is False
                else "unknown"
            ),
            "rejection_reasons": list(getattr(record, "rejection_reasons", ()) or ()),
            "in_pareto_front": candidate_id in pareto_ids if candidate_id else False,
            "selected": bool(candidate_id and candidate_id == selected_candidate_id),
        })
    generated = summary.get("llm_hypotheses_observed")
    admitted = summary.get("llm_hypotheses_admitted")
    generated = int(generated) if isinstance(generated, (int, np.integer)) else None
    admitted = int(admitted) if isinstance(admitted, (int, np.integer)) else len(proposal_records)
    validated = sum(item["validation_completed"] for item in proposal_records)
    accepted = sum(item["accepted_by_candidate_gates"] is True for item in proposal_records)
    rejected = sum(item["accepted_by_candidate_gates"] is False for item in proposal_records)
    complete = validated == admitted
    return {
        "schema": "llm_proposal_acceptance_v1",
        "status": "complete" if complete else ("partial" if proposal_records else "unknown"),
        "generated_count": generated,
        "admitted_count": admitted,
        "validated_count": validated,
        "accepted_by_candidate_gates_count": accepted,
        "rejected_by_candidate_gates_count": rejected,
        "unresolved_count": max(0, admitted - validated),
        "selected_count": sum(item["selected"] for item in proposal_records),
        "selection_is_separate_from_validation": True,
        "proposal_records": proposal_records,
    }


def _build_unexpected_discovery_failure_report(
    exc,
    *,
    discovery_problem=None,
    training_search_selection=None,
    candidate_selection_telemetry=None,
    llm_attempt_info=None,
):
    """Build an explicit failed report when discover() exits through an exception.

    This envelope records the interruption without inventing a candidate,
    candidate metrics, or a successful selection. Search progress is marked
    unknown because the exception may occur at several pipeline stages.
    """
    problem_snapshot = (
        discovery_problem.to_dict()
        if discovery_problem is not None and hasattr(discovery_problem, "to_dict")
        else None
    )
    exception_type = type(exc).__name__
    exception_message = str(exc) or exception_type
    provenance = {
        "failure_stage": "top_level_discover_exception",
        "exception_type": exception_type,
        "exception_message": exception_message,
        "search_execution": "interrupted_or_unknown",
        "far_test_data_used": False,
        "discovery_problem": problem_snapshot,
        "training_only_search_selection": training_search_selection,
        "candidate_selection_telemetry": candidate_selection_telemetry,
        "llm_attempt_info": list(llm_attempt_info or []),
    }
    return DiscoveryReport(
        status="execution_failed",
        failure_reasons=(f"{exception_type}: {exception_message}",),
        provenance=provenance,
    ).to_dict()


def _build_training_search_failure_report(selection_audit, *, discovery_problem=None, reason=None):
    """Return an explicit typed report when search-configuration validation fails.

    No symbolic candidates have been generated at this stage.  The report
    records that distinction rather than inventing an empty/failed candidate.
    """
    from hypatiax.tools.symbolic.discovery_contracts import DiscoveryReport

    audit = dict(selection_audit or {})
    failure_reason = str(
        reason
        or audit.get("error")
        or audit.get("reason")
        or "No search configuration passed training-only fold validation."
    )
    problem_snapshot = (
        discovery_problem.to_dict()
        if discovery_problem is not None and hasattr(discovery_problem, "to_dict")
        else None
    )
    report = DiscoveryReport(
        status="no_credible_candidate",
        failure_reasons=(failure_reason,),
        provenance={
            "failure_stage": "training_only_search_configuration_validation",
            "search_execution": "not_started",
            "selection_scope": "training_region_only",
            "far_test_data_used": False,
            "training_only_search_selection": audit,
            "discovery_problem": problem_snapshot,
        },
    )
    return report.to_dict()


def _mark_discovery_report_provisional_after_failure(
    report: Mapping[str, Any] | None,
    *,
    failure_stage: str,
    failure_reason: str,
    threshold: float | None = None,
    observed_r2: float | None = None,
) -> dict[str, Any] | None:
    """Keep candidate evidence, but revoke report acceptance when discovery fails.

    Candidate-level fold acceptance is not final predictor acceptance. A usable
    predictor is published only after the selected full-training fit passes its
    configured gate and the inference handoff completes. If a later stage fails,
    preserve the selected candidate and its evidence while marking the report
    provisional so it is not counted as a final accepted report.
    """
    if not isinstance(report, Mapping):
        return None
    updated = dict(report)
    if updated.get("status") not in {"accepted", "accepted_with_warnings"}:
        return updated

    def _finite_or_none(value):
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
        return numeric if np.isfinite(numeric) else None

    threshold_value = _finite_or_none(threshold)
    observed_value = _finite_or_none(observed_r2)
    reason = f"{failure_stage}: {str(failure_reason)[:400]}"
    reasons = list(updated.get("failure_reasons") or [])
    if reason not in reasons:
        reasons.append(reason)
    provenance = dict(updated.get("provenance") or {})
    provenance["final_predictor_acceptance"] = {
        "status": "failed",
        "failure_stage": str(failure_stage),
        "failure_reason": str(failure_reason)[:400],
        "selection_scope": "training_region_only",
        "observed_training_r2": observed_value,
        "required_training_r2": threshold_value,
        "far_test_data_used": False,
        "predictor_published": False,
    }
    updated["status"] = "provisional"
    updated["failure_reasons"] = reasons
    updated["provenance"] = provenance
    return updated

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def _deduplicate_candidate_attempts(candidate_attempts):
    """Coalesce repeated proposals with the same stable CandidateRecord identity.

    Candidate IDs intentionally identify normalized expression + source +
    strategy + seed. Repeated proposals with that identity are one scientific
    candidate, not separate Pareto rows. Keep the first proposal as the
    deterministic predictor representative and retain every producer lineage.
    Conflicting gate evidence fails closed. Non-mapping result payloads
    are retained as explicitly ineligible audit records and never reach
    lineage extraction or candidate scoring.
    """
    normalized_attempts = []
    for record, result in candidate_attempts:
        if not isinstance(result, Mapping):
            reason = "candidate_result_missing_or_not_mapping"
            metrics = dict(record.metrics or {})
            metrics["candidate_result_validation"] = {
                "status": "failed_closed",
                "reason": reason,
                "observed_type": type(result).__name__,
            }
            record = dataclass_replace(
                record,
                metrics=metrics,
                eligible=False,
                rejection_reasons=tuple(
                    dict.fromkeys((*record.rejection_reasons, reason))
                ),
            )
            result = {}
        normalized_attempts.append((record, result))
    candidate_attempts = normalized_attempts

    grouped = {}
    duplicate_count = 0

    def _lineage(result, index):
        return {
            "proposal_index": index,
            "inner_candidate_id": result.get("inner_candidate_id"),
            "source_provenance": list(result.get("source_provenance") or []),
            "raw_candidate_expression": result.get("raw_candidate_expression"),
            "fit_expression": result.get("fit_expression") or result.get("expression"),
        }

    def _canonical_source_provenance(items):
        """Normalize producer strategy aliases to the serialized contract key."""
        normalized = []
        for item in items or []:
            if not isinstance(item, Mapping):
                continue
            entry = dict(item)
            if not entry.get("strategy") and isinstance(entry.get("search_strategy"), str):
                entry["strategy"] = entry["search_strategy"]
            normalized.append(entry)
        return normalized

    for index, (record, result) in enumerate(candidate_attempts):
        candidate_id = record.candidate_id
        current_lineage = _lineage(result, index)
        if candidate_id not in grouped:
            metrics = dict(record.metrics)
            metrics["proposal_lineage"] = [current_lineage]
            metrics["duplicate_proposal_count"] = 1
            initial_provenance = []
            seen_initial = set()
            for item in (
                [{
                    "source": str(record.source),
                    "search_strategy": str(record.search_strategy),
                    "strategy": str(record.search_strategy),
                }]
                + _canonical_source_provenance(metrics.get("source_provenance"))
                + _canonical_source_provenance(result.get("source_provenance"))
            ):
                if not isinstance(item, Mapping):
                    continue
                item = dict(item)
                key = json.dumps(item, sort_keys=True, separators=(",", ":"), default=str)
                if key not in seen_initial:
                    seen_initial.add(key)
                    initial_provenance.append(item)
            if initial_provenance:
                metrics["source_provenance"] = initial_provenance
            grouped[candidate_id] = (
                dataclass_replace(record, metrics=metrics), result
            )
            continue

        duplicate_count += 1
        previous, representative = grouped[candidate_id]
        metrics = dict(previous.metrics)
        lineage = list(metrics.get("proposal_lineage") or [])
        lineage.append(current_lineage)
        metrics["proposal_lineage"] = lineage
        metrics["duplicate_proposal_count"] = len(lineage)

        # Preserve all distinct producer records in stable encounter order.
        provenance = []
        seen_provenance = set()
        for item in (
            [
                {
                    "source": str(previous.source),
                    "search_strategy": str(previous.search_strategy),
                    "strategy": str(previous.search_strategy),
                },
                {
                    "source": str(record.source),
                    "search_strategy": str(record.search_strategy),
                    "strategy": str(record.search_strategy),
                },
            ]
            + _canonical_source_provenance(metrics.get("source_provenance"))
            + _canonical_source_provenance(result.get("source_provenance"))
        ):
            if not isinstance(item, Mapping):
                continue
            item = dict(item)
            key = json.dumps(item, sort_keys=True, separators=(",", ":"), default=str)
            if key not in seen_provenance:
                seen_provenance.add(key)
                provenance.append(item)
        if provenance:
            metrics["source_provenance"] = provenance

        gate_conflict = (
            previous.constraint_outcomes != record.constraint_outcomes
            or previous.eligible != record.eligible
            or previous.rejection_reasons != record.rejection_reasons
        )
        reasons = list(previous.rejection_reasons)
        if gate_conflict:
            reasons.append("duplicate_candidate_identity_conflicting_gate_evidence")
        else:
            reasons.extend(record.rejection_reasons)
        merged = dataclass_replace(
            previous,
            metrics=metrics,
            eligible=bool(previous.eligible and record.eligible and not gate_conflict),
            rejection_reasons=tuple(dict.fromkeys(reasons)),
        )
        # Keep the first result: proposal order is deterministic, and the
        # shared candidate identity means only one predictor may be bound to it.
        grouped[candidate_id] = (merged, representative)

    return list(grouped.values()), duplicate_count


def _finite_numeric_score(value: Any) -> float | None:
    """Return a finite numeric score, or None when the score is unavailable."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(
        value, (int, float, np.integer, np.floating)
    ):
        return None
    score = float(value)
    return score if np.isfinite(score) else None

_env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(_env_path)

# ---------------------------------------------------------------------------
# FIX-1: Import BOTH SymbolicEngine and SymbolicEngineWithLLM.
# Previous versions only imported the base class, making LLM guidance
# unreachable regardless of what use_llm was set to.
# ---------------------------------------------------------------------------
from hypatiax.tools.symbolic.physics_aware_regressor import PhysicsAwareRegressor
from hypatiax.tools.symbolic.symbolic_engine import (
    DiscoveryConfig,
    LLMConfig,
    SymbolicEngine,
    SymbolicEngineWithLLM,
    detect_collapsed_constants,
)
from hypatiax.tools.validation.ensemble_validator import EnsembleValidator
from hypatiax.tools.symbolic.discovery_contracts import (
    CandidateRecord,
    ConstraintOutcome,
    DiscoveryProblem,
    DiscoveryReport,
)
from hypatiax.tools.symbolic.discovery_validation import CandidateValidator
from hypatiax.tools.symbolic.extreme_scale_preprocessing import apply_extreme_scale_preprocessing


def _should_apply_extreme_log_transform(problem: DiscoveryProblem | None) -> bool:
    """Keep declared physical-law candidate gates in the same raw variable space.

    Signed-log preprocessing is useful for unconstrained extreme-scale discovery,
    but its transformed algebra is not the declared physical equation.  For
    contracts that explicitly require original-space structure, preserve raw X/y
    and rely on the engine's reversible linear scale normalization instead.
    """
    return not bool(
        problem is not None
        and problem.metadata.get("preserve_original_variable_space") is True
    )


class DiscoveryMode(Enum):
    STRICT = "strict"
    CALIBRATED = "calibrated"


# ---------------------------------------------------------------------------
# A3: single R² threshold policy — exactly two values used everywhere.
#   R2_STANDARD : "good fit" (acceptance, standard early-stop)
#   R2_EXACT    : "exact recovery" (transcendental early-stop, overfit flag)
# ---------------------------------------------------------------------------
R2_STANDARD = 0.99
R2_EXACT = 0.999999


def _r2_np(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Plain numpy R² (PHASE1-FIX: delegates to the canonical policy).

    Degenerate target -> NaN (never 1.0); non-finite prediction -> -inf.
    """
    from hypatiax.core.r2_canonical import r2_checked
    return r2_checked(y_true, y_pred)[0]



def _predict_selected_fit_space_candidate(
    symbolic_engine,
    candidate_result: Mapping[str, Any],
    X_raw: np.ndarray,
    raw_feature_names: list[str],
    x_log_flags: list[bool] | tuple[bool, ...] | None = None,
    y_log: bool = False,
    identity_raw_space: bool = False,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Replay a selected candidate with its frozen fit contract."""
    # LLM-proposed candidates can be validated directly in the declared raw
    # feature space and therefore legitimately have no SymbolicEngine fit
    # transform envelope. Prefer the validator-preserved raw expression for
    # this identity-transform case; never infer or reconstruct a missing scale.
    fit_expression = str(
        candidate_result.get("fit_expression")
        or candidate_result.get("raw_candidate_expression")
        or ""
    ).strip()
    fit_names = list(candidate_result.get("fit_variable_names") or raw_feature_names)
    state = candidate_result.get("fit_transform_state")

    values = np.asarray(X_raw, dtype=float)
    raw_names = list(raw_feature_names)
    if identity_raw_space:
        if fit_names != raw_names or values.ndim != 2 or values.shape[1] != len(raw_names):
            raise ValueError("identity-raw promotion schema does not match declared raw inputs")
        if not np.isfinite(values).all():
            raise ValueError("identity-raw promotion inputs are non-finite")
        prediction = np.asarray(
            symbolic_engine._predict_from_equation(fit_expression, values, raw_names),
            dtype=float,
        ).reshape(-1)
        if prediction.shape != (values.shape[0],) or not np.isfinite(prediction).all():
            raise FloatingPointError("identity-raw promotion produced invalid predictions")
        return prediction, {
            "status": "identity_raw_space_replay",
            "fit_expression": fit_expression,
            "fit_variable_names": fit_names,
            "transform_fit_scope": "identity_raw_space_v1",
            "far_test_data_used": False,
        }
    if not fit_expression or not fit_names:
        raise ValueError("selected candidate is missing its executable expression/schema")
    if not isinstance(state, Mapping) or not state:
        if fit_names != raw_names:
            raise ValueError(
                "selected candidate has no frozen transform state and its variable "
                "schema is not identical to the declared raw input schema"
            )
        if values.ndim != 2 or values.shape[1] != len(raw_names):
            raise ValueError("selected raw-expression candidate input schema mismatch")
        if not np.isfinite(values).all():
            raise ValueError("selected raw-expression candidate inputs are non-finite")
        prediction = np.asarray(
            symbolic_engine._predict_from_equation(fit_expression, values, raw_names),
            dtype=float,
        ).reshape(-1)
        if prediction.shape != (values.shape[0],) or not np.isfinite(prediction).all():
            raise FloatingPointError(
                "selected raw-expression candidate produced invalid predictions"
            )
        return prediction, {
            "status": "validated_raw_expression_identity_transform",
            "fit_expression": fit_expression,
            "fit_variable_names": fit_names,
            "input_feature_count": len(raw_names),
            "transformed_feature_count": len(raw_names),
            "transform_fit_scope": "identity_no_fitted_transform",
            "raw_expression_sha256": hashlib.sha256(
                fit_expression.encode("utf-8")
            ).hexdigest(),
        }
    input_count = int(state.get("input_feature_count", -1))
    if values.ndim != 2 or values.shape[1] != len(raw_names) or input_count != len(raw_names):
        raise ValueError("selected candidate raw input schema does not match frozen fit state")
    if not np.isfinite(values).all():
        raise ValueError("selected candidate raw inputs contain non-finite values")

    flags = list(x_log_flags or [False] * len(raw_names))
    if len(flags) != len(raw_names):
        raise ValueError("selected candidate outer X-log flags do not match raw schema")
    transformed = values.copy()
    for index, enabled in enumerate(flags):
        if enabled:
            transformed[:, index] = (
                np.sign(transformed[:, index])
                * np.log10(np.abs(transformed[:, index]) + 1.0)
            )

    scales = np.asarray(state.get("x_scales", []), dtype=float)
    if scales.shape != (len(raw_names),) or not np.isfinite(scales).all() or np.any(scales <= 0):
        raise ValueError("selected candidate has invalid frozen X scales")
    transformed = transformed / scales[np.newaxis, :]

    # Preserve SymbolicEngine's exact append order: reciprocal, GM, then ratio.
    for source_index in state.get("reciprocal_indices", []):
        index = int(source_index)
        if index < 0 or index >= input_count or np.any(transformed[:, index] <= 0):
            raise ValueError("selected candidate reciprocal feature is outside its fitted domain")
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            feature = 1.0 / transformed[:, index]
        transformed = np.column_stack((transformed, feature))
    for left, right in state.get("gm_pairs", []):
        left, right = int(left), int(right)
        if min(left, right) < 0 or max(left, right) >= input_count:
            raise ValueError("selected candidate GM feature index is outside raw schema")
        if np.any(transformed[:, left] <= 0) or np.any(transformed[:, right] <= 0):
            raise ValueError("selected candidate GM feature is outside its fitted domain")
        with np.errstate(invalid="ignore", over="ignore"):
            feature = np.sqrt(transformed[:, left] * transformed[:, right])
        transformed = np.column_stack((transformed, feature))
    for numerator, denominator in state.get("ratio_pairs", []):
        numerator, denominator = int(numerator), int(denominator)
        if min(numerator, denominator) < 0 or max(numerator, denominator) >= input_count:
            raise ValueError("selected candidate ratio feature index is outside raw schema")
        if np.any(transformed[:, numerator] <= 0) or np.any(transformed[:, denominator] <= 0):
            raise ValueError("selected candidate ratio is outside its fitted domain")
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            feature = transformed[:, numerator] / (transformed[:, denominator] + 1e-300)
        transformed = np.column_stack((transformed, feature))

    expected_names = list(state.get("feature_names") or fit_names)
    if expected_names != fit_names or transformed.shape != (values.shape[0], len(fit_names)):
        raise ValueError("selected candidate transformed matrix does not match its frozen feature schema")
    if not np.isfinite(transformed).all():
        raise FloatingPointError("selected candidate transformed features are non-finite")

    fit_prediction = np.asarray(
        symbolic_engine._predict_from_equation(fit_expression, transformed, fit_names),
        dtype=float,
    ).reshape(-1)
    if fit_prediction.shape != (values.shape[0],) or not np.isfinite(fit_prediction).all():
        raise FloatingPointError("selected candidate fit-space predictions are invalid")

    y_scale = float(state.get("y_std", 1.0))
    if not np.isfinite(y_scale) or y_scale <= 0:
        raise ValueError("selected candidate has invalid frozen target scale")
    prediction = fit_prediction * y_scale
    if y_log:
        exponent = np.clip(np.abs(prediction), 0.0, 308.0)
        with np.errstate(over="ignore", invalid="ignore"):
            prediction = np.sign(prediction) * (np.power(10.0, exponent) - 1.0)
    if prediction.shape != (values.shape[0],) or not np.isfinite(prediction).all():
        raise FloatingPointError("selected candidate physical-space predictions are invalid")

    audit = {
        "status": "frozen_fit_transform_replay",
        "fit_expression": fit_expression,
        "fit_variable_names": fit_names,
        "input_feature_count": input_count,
        "transformed_feature_count": int(transformed.shape[1]),
        "x_scales": scales.tolist(),
        "reciprocal_indices": list(state.get("reciprocal_indices", [])),
        "gm_pairs": [list(pair) for pair in state.get("gm_pairs", [])],
        "ratio_pairs": [list(pair) for pair in state.get("ratio_pairs", [])],
        "y_std": y_scale,
        "outer_x_signed_log": flags,
        "outer_y_signed_log": bool(y_log),
        "transform_fit_scope": "candidate_engine_fit_only",
    }
    return prediction, audit


# ---------------------------------------------------------------------------
# PROD-1: Cached quality check (unchanged from v4.1-PROD).
# ---------------------------------------------------------------------------
@lru_cache(maxsize=256)
def _cached_quality(
    expression: str,
    r2_rounded: float,
    complexity_threshold: int,
) -> tuple[bool, int, tuple[str, ...]]:
    """
    Pure-function quality check used as the LRU target.
    Returns (is_overfit, complexity, warnings_tuple) — fully hashable.
    """
    # node count (variables, constants, operators), not string length, which
    # penalised long variable names such as N_A * k_B.
    complexity = len(re.findall(r"[A-Za-z_]\w*|\d+\.?\d*(?:[eE][-+]?\d+)?|\*\*|[-+*/^]", expression))
    is_overfit = False
    warnings: list[str] = []

    if complexity > complexity_threshold and r2_rounded < R2_EXACT:
        is_overfit = True
        warnings.append(f"High complexity ({complexity}) but R2={r2_rounded:.4f}")

    constants = re.findall(r"\d+\.\d+", expression)
    if len(constants) > 5:
        warnings.append(f"Many constants detected ({len(constants)})")

    suspicious = [c for c in constants if float(c) < 0.001 or float(c) > 1000]
    if suspicious:
        warnings.append(f"Suspicious constants: {suspicious[:3]}")

    return is_overfit, complexity, tuple(warnings)


# ---------------------------------------------------------------------------
# PROD-3: Pre-compiled regex patterns for PySR operator normalisation.
# ---------------------------------------------------------------------------
def _build_op_patterns(aliases: dict[str, str]) -> dict[str, tuple[re.Pattern, str]]:
    return {
        pysr_name: (re.compile(r"\b" + re.escape(pysr_name) + r"\b"), numpy_name)
        for pysr_name, numpy_name in aliases.items()
    }


# ---------------------------------------------------------------------------
# PROD-4: Recursive serialisation helper.
# ---------------------------------------------------------------------------
def _to_serialisable(obj: Any) -> Any:
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, dict):
        return {str(k): _to_serialisable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_serialisable(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    return obj


def _make_original_space_predictor(
    expr_sym,
    var_names,
    safe_names,
    x_log_flags,
    y_log,
    modules,
    constants=None,
):
    """
    Build predict(X_raw) -> y_raw for a formula fitted in (possibly) log space.

    FIX-C4: discover() may fit on signed-log10 features and/or a signed-log10
    target.  Evaluation (RMSE here, OOD R² in exp1_ablation) must therefore
        1. apply the SAME per-column x transform discover() applied,
        2. evaluate the formula,
        3. invert the y transform ONLY if y itself was log-scaled
           (the old code inverted whenever any X column was scaled).
    Engineered ratio_/gm_ features are rebuilt from the input columns.  Returns None —
    so the caller fails loudly — when the formula references any other non-input symbol.

    Self-contained (module level, imports sympy locally) so it can be unit
    tested in isolation.
    """
    import numpy as _np
    import sympy as _sp

    names = list(safe_names) if safe_names else list(var_names)
    syms = [_sp.Symbol(n) for n in names]
    if constants:  # bind named constants; input columns always take precedence
        _sub = {_sp.Symbol(k): v for k, v in constants.items() if _sp.Symbol(k) not in syms}
        if _sub:
            expr_sym = expr_sym.subs(_sub)
    # Engineered features the engine appended during fitting (EXP-RATIO / OPTICS-GM):
    #   ratio_<a>_<b> = a / (b + 1e-300)      gm_<a>_<b> = sqrt(a * b)
    # They are pure functions of the input columns, so rebuild them from X here instead
    # of giving up (Henderson-Hasselbalch's correct law used ratio_HA_A and its OOD R²
    # came back null).  Computed on the same (log-scaled) columns the fit saw.
    _eng = {}
    for _extra_sym in sorted(set(expr_sym.free_symbols) - set(syms), key=str):
        _nm = str(_extra_sym)
        for _ia, _a in enumerate(names):
            if _nm == f"inv_{_a}":
                _eng[_extra_sym] = ("reciprocal", _ia, -1)
            for _ib, _b in enumerate(names):
                if _ia != _ib and _nm == f"ratio_{_a}_{_b}":
                    _eng[_extra_sym] = ("ratio", _ia, _ib)
                elif _ia < _ib and _nm in (f"gm_{_a}_{_b}", f"gm_{_b}_{_a}"):
                    _eng[_extra_sym] = ("gm", _ia, _ib)
    if set(expr_sym.free_symbols) - set(syms) - set(_eng):
        return None
    _eng_syms = list(_eng)

    def _inv(x):
        with _np.errstate(divide="ignore", invalid="ignore"):
            return 1.0 / x

    _extra = {
        "square": _np.square, "cube": lambda x: x ** 3, "inv": _inv,
        "pow": _np.power, "Abs": _np.abs,
    }
    _mods = [_extra] + list(modules or ["numpy"])
    _func = _sp.lambdify(syms + _eng_syms, expr_sym, modules=_mods)
    _flags = list(x_log_flags or []) + [False] * max(0, len(names) - len(x_log_flags or []))
    _y_log = bool(y_log)

    def predict(X):
        Xr = _np.asarray(X, dtype=float)
        cols = []
        for i in range(len(names)):
            c = Xr[:, i]
            if _flags[i]:
                c = _np.sign(c) * _np.log10(_np.abs(c) + 1.0)
            cols.append(c)
        with _np.errstate(all="ignore"):
            for _sy in _eng_syms:
                _kind, _i, _j = _eng[_sy]
                if _kind == "ratio":
                    cols.append(cols[_i] / (cols[_j] + 1e-300))
                elif _kind == "reciprocal":
                    with _np.errstate(divide="ignore", invalid="ignore"):
                        cols.append(1.0 / cols[_i])
                else:
                    cols.append(_np.sqrt(cols[_i] * cols[_j]))
            out = _np.asarray(_func(*cols), dtype=_np.float64)
            if out.ndim == 0:
                out = _np.full(Xr.shape[0], float(out))
            if _y_log:
                # clip exponent to float64-safe range (RC-2)
                e = _np.clip(_np.abs(out), 0.0, 308.0)
                out = _np.sign(out) * (_np.power(10.0, e) - 1.0)
        return out

    return predict


ENGINE_VERSION = "5.4"


def selected_candidate_uses_identity_raw_space(discovery_report, selected_candidate_id=None):
    """Return the raw-space contract for the report's selected candidate.

    This is used at the isolated-worker boundary, where the selected result
    fields and discovery report are serialized separately. Bind by candidate
    ID; never infer the contract from expression text or a non-selected row.
    """
    if not isinstance(discovery_report, dict):
        return False
    selected_id = selected_candidate_id or discovery_report.get("selected_candidate_id")
    if not selected_id:
        return False
    candidates = discovery_report.get("candidates")
    if not isinstance(candidates, list):
        return False
    for candidate in candidates:
        if not isinstance(candidate, dict) or candidate.get("candidate_id") != selected_id:
            continue
        metrics = candidate.get("metrics")
        if not isinstance(metrics, dict):
            return False
        promotion = metrics.get("fold_local_promotion")
        return bool(
            isinstance(promotion, dict)
            and promotion.get("promotion_contract") == "identity_raw_space_v1"
        )
    return False


def _split_x_normalised_label(formula: str) -> tuple[str, dict[str, float]]:
    """Separate the engine's "[X-normalised: a÷1.0e+11, ...]" label from a formula.

    Returns the equation and the per-variable scales named in the label.
    """
    label = re.match(r"\s*\[X-normali[sz]ed(?::([^\]]*))?\]\s*", formula, re.IGNORECASE)
    if label is None:
        return formula, {}
    scales = {
        name.strip(): float(value)
        for name, value in re.findall(r"([^,÷]+)÷([^,\s]+)", label.group(1) or "")
    }
    return formula[label.end():], scales


class HybridDiscoverySystem:
    """
    Hybrid discovery system v5.4.

    Now correctly wires LLM guidance through SymbolicEngineWithLLM when
    use_llm=True or when an API key is present.  Backward-compatible:
    use_llm=False (default) gives pure-PySR behaviour identical to v4.1-PROD.

    LLM modes (passed as llm_mode, or inferred from primary_llm):
        "none"     — pure PySR (default, same as all previous versions)
        "seed"     — LLM configures PySR operator set before search
        "hybrid"   — LLM attempts first; PySR refines if needed
        "fallback" — PySR first; LLM fires only when PySR underperforms
    """

    VERSION = ENGINE_VERSION  # programmatic access: HybridDiscoverySystem.VERSION

    # PROD-3: Alias table (unchanged from v4.1-PROD)
    _PYSR_OP_ALIASES: dict[str, str] = {
        "safe_asin":   "arcsin",
        "safe_acos":   "arccos",
        "asin_of_sin": "arcsin",
        "acos_of_cos": "arccos",
        "atan_of_tan": "arctan",
    }
    _PYSR_OP_PATTERNS: dict[str, tuple[re.Pattern, str]] = _build_op_patterns(
        _PYSR_OP_ALIASES
    )

    # FIX (2026-07-27): _PYSR_OP_ALIASES above aliases asin_of_sin/acos_of_cos
    # to *bare* arcsin/arccos, and safe_asin/safe_acos to bare arcsin/arccos
    # with no clipping. That's fine for _safe_validate's symbolic/dimensional
    # checks (which don't care about numeric domain), but it silently
    # destroyed the clip/compose semantics when reused for the RMSE
    # lambdify path: asin_of_sin(x) -- meant to handle x outside [-1, 1] by
    # composing through sin() first -- became plain arcsin(x), which is
    # exactly the domain failure asin_of_sin exists to avoid. This table
    # supplies numerically-correct implementations for use with sympy's
    # lambdify(modules=...) override, keyed by the *original* PySR names
    # (left un-substituted by _normalise_expression_numeric below) rather
    # than by aliasing the names away before lambdify ever sees them.
    _TRIG_NUMERIC_FUNCS: dict[str, Any] = {
        "safe_asin":   lambda x: np.arcsin(np.clip(x, -1.0, 1.0)),
        "safe_acos":   lambda x: np.arccos(np.clip(x, -1.0, 1.0)),
        "asin_of_sin": lambda x: np.arcsin(np.clip(np.sin(x), -1.0, 1.0)),
        "acos_of_cos": lambda x: np.arccos(np.clip(np.cos(x), -1.0, 1.0)),
        "atan_of_tan": lambda x: np.arctan(np.tan(x)),
    }

    @staticmethod
    def _normalise_expression_numeric(expression_str: str) -> str:
        """Numeric-safe counterpart to _normalise_expression.

        Only rewrites '^' -> '**'. Deliberately leaves safe_asin/safe_acos/
        asin_of_sin/acos_of_cos/atan_of_tan as literal function names so
        sympy.sympify parses them as undefined Functions; the caller must
        pass _TRIG_NUMERIC_FUNCS in lambdify's `modules` list so they
        evaluate with correct clip/compose semantics instead of being
        aliased to domain-unsafe bare arcsin/arccos/arctan.
        """
        return expression_str.replace("^", "**")

    def __init__(
        self,
        domain: str = "general",
        discovery_config: DiscoveryConfig | None = None,
        discovery_mode: DiscoveryMode = DiscoveryMode.STRICT,
        max_results: int | None = 100,
        validation_weights: dict[str, float] | None = None,
        use_rich_output: bool = True,
        primary_llm: str = "anthropic",
        enable_fallback: bool = True,
        enable_physics_fallback: bool = False,
        physics_fallback_threshold: float = 0.85,
        complexity_penalty_threshold: int = 20,
        physics_population_size: int = 20,
        physics_generations: int = 100,
        max_retries: int = 5,                # PIN-1: raised from 3 for reproducibility
        enable_auto_config: bool = True,
        anthropic_api_key: str | None = None,
        google_api_key: str | None = None,
        # FIX-2: New parameters to control LLM engine behaviour.
        use_llm: bool = False,
        llm_mode: str = "hybrid",          # none | seed | hybrid | fallback
        llm_n_candidates: int = 3,
        llm_temperature: float = 0.25,  # Core-15 protocol default; API wrapper enforces 0.25
        # FIX-C: deterministic PySR (eliminates non-determinism warning).
        allow_nondeterministic: bool = False,
    ):
        """
        Initialize HybridDiscoverySystem v5.1.

        New parameters vs v4.1-PROD
        ----------------------------
        use_llm : bool
            Master switch.  When False (default) behaviour is identical to all
            previous versions.  When True, SymbolicEngineWithLLM is used and
            llm_mode controls the integration strategy.
        llm_mode : str
            "none"     — pure PySR (same as use_llm=False)
            "seed"     — LLM suggests operators; PySR searches
            "hybrid"   — LLM first, PySR refines (recommended)
            "fallback" — PySR first, LLM backup on poor R²
        llm_n_candidates : int
            Number of equation hypotheses to request from the LLM per call.
        llm_temperature : float
            Legacy-compatible value; the shared Core-15 API wrapper enforces temperature=0.25 for every live request.
        allow_nondeterministic : bool
            When False (default), forces deterministic=True + parallelism=
            'serial' on the engine call so PySR suppresses its non-determinism
            warning and results are reproducible across runs.
            Set True only when you want parallel search and can tolerate
            run-to-run variation.
        """
        self.domain = domain
        self.discovery_mode = discovery_mode
        self.primary_llm = primary_llm
        self.enable_fallback = enable_fallback
        self.enable_physics_fallback = enable_physics_fallback
        self.physics_fallback_threshold = physics_fallback_threshold
        self.complexity_penalty_threshold = complexity_penalty_threshold
        self.physics_population_size = physics_population_size
        self.physics_generations = physics_generations
        self.max_retries = max_retries
        self.enable_auto_config = enable_auto_config
        self._active_discovery_problem: DiscoveryProblem | None = None
        # Discovery reports are populated only after typed candidate selection;
        # fallback/error paths must still have an explicit unknown value.
        self._last_discovery_report: dict[str, Any] | None = None
        self._active_budget_runtime = None
        self._candidate_validator = CandidateValidator()
        self.use_llm = use_llm
        self.requested_llm_mode = llm_mode if use_llm else "none"  # Issue-5: immutable intent
        self.llm_mode = self.requested_llm_mode                     # Issue-5: active mode (may degrade)

        logger.info("=" * 70)
        logger.info("HybridDiscoverySystem v5.4 — LLM WIRING + OUTPUT FIXES + NaN RMSE FIXES")
        logger.info("=" * 70)
        logger.info(f"Domain: {domain}")
        logger.info(f"Discovery mode: {self.discovery_mode.value}")
        logger.info(f"Primary LLM: {primary_llm}")
        logger.info(f"use_llm: {use_llm}  |  llm_mode: {self.llm_mode}")
        logger.info(f"Auto-config: {enable_auto_config}")
        logger.info(f"Max retries: {max_retries}")
        logger.info(f"PhysicsAware fallback: {enable_physics_fallback}")
        logger.info(f"Complexity threshold: {complexity_penalty_threshold}")
        logger.info(f"Deterministic PySR: {not allow_nondeterministic}")
        logger.info("=" * 70)

        # FIX-C: store for use in _discover_with_retry
        self._pysr_deterministic = not allow_nondeterministic
        self._pysr_parallelism = "serial" if not allow_nondeterministic else None

        if discovery_config is None:
            symbolic_config = DiscoveryConfig(
                niterations=50,              # PIN-2: matches v4 reference run
                enable_auto_configuration=enable_auto_config,
            )
            logger.info("Using default iterations: 50")
        else:
            symbolic_config = discovery_config
            logger.info(f"Using provided iterations: {symbolic_config.niterations}")
            logger.info(f"Parsimony: {symbolic_config.parsimony}")
            logger.info(
                f"Transcendental compositions: {symbolic_config.use_transcendental_compositions}"
            )

        # PROD-2: operator injection (unchanged from v4.1-PROD)
        self._inject_operators(symbolic_config, domain)

        # FIX-2: Resolve the API key that will be used for LLM guidance.
        _llm_api_key = (
            anthropic_api_key
            if primary_llm == "anthropic"
            else (google_api_key or os.getenv("GOOGLE_API_KEY"))
        ) or os.getenv("ANTHROPIC_API_KEY")

        # FIX-2: Auto-enable LLM if a key is present and use_llm was not
        # explicitly set to False by the caller.
        _key_present = bool(_llm_api_key)
        if _key_present and not use_llm:
            logger.info(
                "[LLM] API key found but use_llm=False — running pure PySR. "
                "Pass use_llm=True to enable LLM guidance."
            )

        # FIX-2: Instantiate the correct engine class.
        # Previous versions ALWAYS used SymbolicEngine (base) even when
        # use_llm=True, because SymbolicEngineWithLLM was never imported.
        if self.llm_mode != "none" and _key_present:
            llm_config = LLMConfig(
                enabled=True,
                api_key=_llm_api_key,
                n_candidates=llm_n_candidates,
                temperature=llm_temperature,
            )
            try:
                self.symbolic_engine: SymbolicEngine = SymbolicEngineWithLLM(
                    symbolic_config,
                    domain=domain,
                    llm_config=llm_config,
                    llm_mode=self.llm_mode,
                )
                logger.info(
                    f"[LLM] SymbolicEngineWithLLM instantiated "
                    f"(mode={self.llm_mode}, candidates={llm_n_candidates})"
                )
            except Exception:
                logger.error(
                    "SymbolicEngineWithLLM construction FAILED — "
                    "falling back to base SymbolicEngine",
                    exc_info=True,
                )
                self.symbolic_engine = SymbolicEngine(symbolic_config, domain=domain)
                self.llm_mode = "none"  # active mode degraded; requested_llm_mode preserved
        else:
            # Pure-PySR path: identical to all previous versions.
            self.symbolic_engine = SymbolicEngine(symbolic_config, domain=domain)
            if self.llm_mode != "none":
                logger.warning(
                    "[LLM] llm_mode != 'none' but no API key available — "
                    "running pure PySR.  Set ANTHROPIC_API_KEY or pass "
                    "anthropic_api_key= to enable LLM guidance."
                )
                self.llm_mode = "none"  # active mode degraded; requested_llm_mode preserved

        try:
            self.validator = EnsembleValidator(
                domain=domain, max_history=max_results, weights=validation_weights
            )
        except Exception:
            logger.error("EnsembleValidator construction FAILED", exc_info=True)
            raise

        # FIX-5: Keep external provider attributes for callers that use them
        # directly (e.g. interpretation, explanation steps).  These are NOT
        # used in the discovery path — SymbolicEngineWithLLM owns that now.
        self._initialize_llm_providers(anthropic_api_key, google_api_key)

        self.max_results = max_results
        self.results: Any = deque(maxlen=max_results) if max_results is not None else []

        self.stats: dict[str, int] = {
            "discoveries": 0,
            "symbolic_attempts": 0,
            "symbolic_successes": 0,
            "symbolic_failures": 0,
            "llm_guided": 0,
            "llm_skipped": 0,
            "physics_used": 0,
            "physics_successes": 0,
            "validations": 0,
            "auto_configs": 0,
        }

        self.use_rich_output = use_rich_output
        logger.info("[OK] HybridDiscoverySystem v5.1 initialized\n")

    # ------------------------------------------------------------------
    # PROD-2: shared operator-injection logic (unchanged from v4.1-PROD)
    # ------------------------------------------------------------------
    @staticmethod
    def _inject_operators(symbolic_config: DiscoveryConfig, domain: str) -> None:
        """Inject safe_asin/safe_acos when use_transcendental_compositions is True."""
        _TRIG_DEFAULTS = ["sin", "cos", "tan"]
        _needs_inv_trig = getattr(symbolic_config, "use_transcendental_compositions", False)
        if _needs_inv_trig:
            _inv_trig = ["safe_asin", "safe_acos"]
            _current = list(getattr(symbolic_config, "unary_operators", None) or [])
            if not _current:
                _current = list(_TRIG_DEFAULTS)
                logger.info(
                    f"[AUTO-v5.1] unary_operators was empty — seeding with trig defaults: {_current}"
                )
            _added = [op for op in _inv_trig if op not in _current]
            if _added:
                symbolic_config.unary_operators = _current + _added
                logger.info(
                    f"[AUTO-v5.1] Injected inverse-trig operators {_added} "
                    f"(use_tc=True). Full unary set: {symbolic_config.unary_operators}"
                )
        else:
            logger.info(
                f"[AUTO-v5.1] Skipping safe_asin/safe_acos injection "
                f"(domain='{domain}', use_tc=False)"
            )

    def _initialize_llm_providers(
        self, anthropic_api_key: str | None, google_api_key: str | None
    ) -> None:
        """
        Initialize external LLM provider references (FIX-5).

        These are kept for callers that use anthropic_provider / google_provider
        directly (e.g. interpretation, summarisation steps outside discovery).
        The discovery path itself now uses SymbolicEngineWithLLM internally.
        """
        self.anthropic_provider = None   # llm_providers module is not shipped; no caller uses these
        self.google_provider = None

    def _create_optimized_physics_regressor(
        self, noise_level: float | None = None
    ) -> PhysicsAwareRegressor:
        return PhysicsAwareRegressor(
            domain=self.domain,
            verbose=True,
            population_size=self.physics_population_size,
            generations=self.physics_generations,
            noise_level=noise_level,
        )

    def _check_expression_quality(self, expression: str, r2: float) -> dict[str, Any]:
        """Quality check — PROD-1: delegates to LRU-cached pure function."""
        r2_rounded = round(r2, 6)
        is_overfit, complexity, warnings_tuple = _cached_quality(
            expression, r2_rounded, self.complexity_penalty_threshold
        )
        return {
            "is_overfit": is_overfit,
            "complexity": complexity,
            "warnings": list(warnings_tuple),
        }

    def _detect_rational_pattern(self, X: np.ndarray, y: np.ndarray) -> bool:
        """Detect if data likely follows a rational/saturation pattern (unchanged)."""
        from sklearn.linear_model import LinearRegression

        if X.shape[1] < 1 or np.any(y <= 0):
            return False
        try:
            inv_y = 1.0 / y
            for i in range(X.shape[1]):
                xi = X[:, i]
                if np.any(xi <= 0):
                    continue
                inv_x = 1.0 / xi
                r2 = _r2_np(
                    inv_y,
                    LinearRegression()
                    .fit(inv_x.reshape(-1, 1), inv_y)
                    .predict(inv_x.reshape(-1, 1)),
                )
                if r2 > 0.85:
                    logger.info(
                        f"[RATIONAL] Lineweaver-Burk R²={r2:.3f} on var {i} — injecting inv"
                    )
                    return True
            for i in range(X.shape[1]):
                xi = X[:, i]
                sort_idx = np.argsort(xi)
                y_sorted = y[sort_idx]
                if y_sorted[-1] > y_sorted[0]:
                    diffs = np.diff(y_sorted)
                    if np.all(diffs >= -1e-6) and diffs[-1] < diffs[0] * 0.3:
                        logger.info(
                            f"[RATIONAL] Saturation shape detected on var {i} — injecting inv"
                        )
                        return True
        except Exception as exc:
            logger.warning(f"[RATIONAL] Detection failed: {exc}")
        return False

    # ------------------------------------------------------------------
    # Core discovery worker
    # ------------------------------------------------------------------
    def _discover_with_retry(
        self,
        X: np.ndarray,
        y: np.ndarray,
        variable_names: list[str],
        variable_descriptions: dict[str, str],
        variable_units: dict[str, str],
        equation_name: str | None = None,
    ) -> dict[str, Any]:
        """
        Discover with retry.

        FIX-4: No engine-routing needed here — the correct engine type
        (SymbolicEngine or SymbolicEngineWithLLM) was already selected in
        __init__ based on use_llm and key availability.  All retry logic and
        physics fallback are unchanged from v4.1-PROD.
        """
        # Tests and compatibility callers may construct this engine without
        # invoking __init__; keep report reads safe on every discovery path.
        if not hasattr(self, "_last_discovery_report"):
            self._last_discovery_report = None

        # Keep a clean candidate pool separate from candidates flagged by the
        # existing complexity heuristic.  A high training R² must not silently
        # outrank a simpler, non-flagged expression.
        best_result = None
        best_r2 = -np.inf
        _candidate_attempts: list[tuple[Any, dict[str, Any]]] = []
        best_complexity = np.inf
        flagged_result = None
        flagged_r2 = -np.inf
        flagged_complexity = np.inf
        last_attempt_error: Exception | None = None
        _discovery_timed_out = False
        _physics_fallback_telemetry = {
            "enabled": bool(self.enable_physics_fallback),
            "attempted": False,
            "fit_succeeded": None,
            "candidate_accepted": None,
            "success": None,
            "selected": False,
            "error": None,
            "trigger_reason": "disabled" if not self.enable_physics_fallback else "not_evaluated",
        }
        self._physics_fallback_telemetry = _physics_fallback_telemetry
        _candidate_selection_telemetry = {
            "schema_version": "candidate_selection_engine_v1",
            "status": "in_progress",
            "attempt_count": 0,
            "candidate_count": 0,
            "rejected_candidate_count": 0,
            "provider_unavailable": False,
            "provider_unavailable_fallback_used": False,
            "report_status": None,
            "timed_out": False,
            "selected_candidate_id": None,
            "selected_candidate_source": None,
            "error": None,
        }
        self._last_candidate_selection_telemetry = _candidate_selection_telemetry
        _inv_injected = False
        _selection_tolerance = 1e-3

        def _pareto_pool_coverage():
            """Count distinct eligible expressions available to typed Pareto selection."""
            _eligible = [
                record for record, _ in _candidate_attempts
                if bool(getattr(record, "eligible", False))
            ]
            _expressions = {
                re.sub(r"\s+", "", str(getattr(record, "expression", ""))).replace("^", "**")
                for record in _eligible
                if str(getattr(record, "expression", "")).strip()
            }
            return len(_eligible), len(_expressions)

        def _prefer_candidate(candidate_r2, candidate_complexity, current_r2, current_complexity):
            if current_r2 == -np.inf or candidate_r2 > current_r2 + _selection_tolerance:
                return True
            return (
                abs(candidate_r2 - current_r2) <= _selection_tolerance
                and candidate_complexity < current_complexity
            )


        def _candidate_gate_payload(candidate_result, fallback_expression):
            """Map the engine's fit-space expression back to raw input variables."""
            fit_expression = str(
                candidate_result.get("fit_expression") or fallback_expression
            ).strip().replace("^", "**")
            fit_names = list(
                candidate_result.get("fit_variable_names")
                or candidate_result.get("variable_names")
                or variable_names
            )
            state = candidate_result.get("fit_transform_state") or {}
            if not state:
                return fit_expression, fit_names, {}

            raw_names = list(variable_names)
            if len(fit_names) < len(raw_names):
                raise ValueError("fit feature schema omits declared raw variables")
            scales = list(state.get("x_scales", []))
            if len(scales) != len(raw_names):
                raise ValueError("fit transform state does not match raw feature count")
            log_flags = list(
                getattr(self, "_discover_x_log_flags", [False] * len(raw_names))
            )
            if len(log_flags) != len(raw_names):
                raise ValueError("outer log flags do not match raw feature count")

            substitutions = {}
            for index, (raw_name, fit_name) in enumerate(zip(raw_names, fit_names)):
                if log_flags[index]:
                    base = f"(sign({raw_name})*log10(abs({raw_name})+1))"
                else:
                    base = raw_name
                scale = float(scales[index])
                if not np.isfinite(scale) or scale <= 0:
                    raise ValueError("fit feature scale must be finite and positive")
                substitutions[fit_name] = f"(({base})/{scale:.17g})"

            for left, right in state.get("gm_pairs", []):
                left_name, right_name = fit_names[int(left)], fit_names[int(right)]
                engineered_name = f"gm_{left_name}_{right_name}"
                substitutions[engineered_name] = (
                    f"sqrt(({substitutions[left_name]})*({substitutions[right_name]}))"
                )
            for source_index in state.get("reciprocal_indices", []):
                source_name = fit_names[int(source_index)]
                substitutions[f"inv_{source_name}"] = f"(1/({substitutions[source_name]}))"
            for numerator, denominator in state.get("ratio_pairs", []):
                numerator_name = fit_names[int(numerator)]
                denominator_name = fit_names[int(denominator)]
                engineered_name = f"ratio_{numerator_name}_{denominator_name}"
                substitutions[engineered_name] = (
                    f"({substitutions[numerator_name]}/"
                    f"({substitutions[denominator_name]}+1e-300))"
                )

            y_scale = float(state.get("y_std", 1.0))
            if not np.isfinite(y_scale) or y_scale <= 0:
                raise ValueError("fit target scale must be finite and positive")
            fit_output = f"({y_scale:.17g}*({fit_expression}))"
            if bool(getattr(self, "_discover_y_log", False)):
                physical_expression = (
                    f"(sign({fit_output})*(10**abs({fit_output})-1))"
                )
            else:
                physical_expression = fit_output
            return physical_expression, fit_names, substitutions

        _budget_runtime = getattr(self, "_active_budget_runtime", None)
        _search_limit = (
            min(self.max_retries, _budget_runtime.budget.max_search_attempts)
            if _budget_runtime is not None else self.max_retries
        )
        for attempt in range(_search_limit):
            if _budget_runtime is not None:
                if not _budget_runtime.can_start_search(self.max_retries):
                    break
                _budget_runtime.record_search_attempt()
            result = None
            try:
                # HYPATIAX_ENGINE_SEED (set only by exp1_ablation) makes repeat-seed runs vary
                # the hybrid's PySR attempts too; default 42 keeps every other experiment unchanged.
                seed = int(
                    getattr(self, "_active_training_validation_seed",
                            os.environ.get("HYPATIAX_ENGINE_SEED", "42"))
                ) + attempt
                logger.info(f"\n[SYMBOLIC] Attempt {attempt + 1}/{self.max_retries} (seed={seed})")
                self.stats["symbolic_attempts"] += 1

                _llm_engine = getattr(self.symbolic_engine, "llm_engine", None)
                if _llm_engine is not None:
                    _llm_engine.last_call_attempted = False
                    _llm_engine.last_response_received = False
                    _llm_engine.last_response_replayed = False
                    _llm_engine.last_proposal_generated = False
                    _llm_engine.last_call_info = {}
                    _llm_engine.last_error = None

                result = self.symbolic_engine.discover(
                    X, y, variable_names, equation_name=equation_name, random_state=seed,
                    # FIX-C: suppress non-determinism warning when running in
                    # deterministic mode.  The engine's discover() accepts **kwargs
                    # and forwards recognised keys to PySR via pysr_kwargs.
                    **({"deterministic": True, "parallelism": "serial"}
                       if self._pysr_deterministic else {}),
                    **(
                        {"reciprocal_feature_names": ["T"]}
                        if os.environ.get("HYPATIAX_ARRHENIUS_RECIPROCAL_FEATURE") == "1"
                        and str(equation_name).strip().lower() == "arrhenius"
                        and list(variable_names).count("T") == 1
                        else {}
                    ),
                )
                _candidate_selection_telemetry["attempt_count"] += 1
                if isinstance(result, dict):
                    _response_source = result.get("llm_response_source")
                    _candidate_selection_telemetry["provider_unavailable"] = bool(
                        _candidate_selection_telemetry["provider_unavailable"]
                        or _response_source == "live_api_error"
                    )
                    _report_for_attempt = result.get("discovery_report")
                    if (
                        isinstance(_report_for_attempt, dict)
                        and _report_for_attempt.get("status") == "llm_unavailable_fallback_used"
                    ):
                        _candidate_selection_telemetry["provider_unavailable_fallback_used"] = True
                    _generated_candidates = result.get("discovery_candidates")
                    if isinstance(_generated_candidates, list):
                        _candidate_selection_telemetry["candidate_count"] += len(
                            _generated_candidates
                        )
                # A fit/provider request cannot be interrupted safely, but a
                # result returned after the caller's deadline is not eligible
                # for promotion into the selected discovery result.
                _deadline_exhausted = bool(
                    _budget_runtime is not None and _budget_runtime.expired()
                )

                r2 = result.get("r2_score", 0)
                expr = result.get("expression", "")

                # Track live LLM response/proposal provenance for this attempt.
                if result.get("llm_mode") and result["llm_mode"] != "none":
                    self.stats["llm_guided"] += 1
                    if not hasattr(self, "_llm_attempt_modes"):
                        self._llm_attempt_modes = []
                    self._llm_attempt_modes.append(result["llm_mode"])
                    if not hasattr(self, "_llm_attempt_info"):
                        self._llm_attempt_info = []
                    self._llm_attempt_info.append({
                        k: result.get(k) for k in (
                            "llm_mode", "llm_time", "llm_best_expression", "llm_best_r2",
                            "llm_confidence", "llm_hypotheses_raw", "llm_error",
                            "llm_attempted", "llm_called", "llm_proposal_generated",
                            "llm_response_replayed", "llm_temperature_requested",
                            "llm_temperature_sent", "llm_provider_request_count",
                            "llm_input_tokens", "llm_output_tokens",
                            "llm_cache_read_input_tokens", "llm_cache_creation_input_tokens",
                            "llm_model", "llm_prompt_sha256", "llm_response_source",
                            "llm_sdk_max_retries", "llm_sdk_retries_disabled",
                            "llm_parsed_candidate_count", "llm_returned_candidate_count",
                            "llm_max_tokens_requested", "llm_cost_usd")})
                else:
                    self.stats["llm_skipped"] += 1

                try:
                    collapsed = detect_collapsed_constants(expr, variable_names)
                except Exception:
                    logger.error("detect_collapsed_constants FAILED", exc_info=True)
                    collapsed = []

                result["collapsed_constants"] = collapsed
                logger.info(f"   Result: {expr}")
                logger.info(f"   R2 = {r2:.4f}")
                if result.get("llm_mode"):
                    logger.info(f"   LLM mode: {result['llm_mode']}")

                _valid_expression = bool(expr) and expr not in (
                    "DISCOVERY_FAILED", "NO_VALID_EQUATIONS", "VALIDATION_FAILED"
                )
                _valid_score = isinstance(r2, (int, float, np.integer, np.floating)) and np.isfinite(r2)
                _candidate_gate = None
                _candidate_gate_passed = True
                _llm_mode_for_source = str(result.get("llm_mode", ""))
                _candidate_source = (
                    "llm_proposal"
                    if _llm_mode_for_source.endswith(("_llm_better", "_llm_only"))
                    else "pysr_search"
                )
                result["candidate_source"] = _candidate_source
                _candidate_envelope_handled = bool(
                    result.get("discovery_candidates_schema") == "discovery_candidates_v1"
                    and getattr(self, "_active_discovery_problem", None) is not None
                    and bool(getattr(self, "_active_training_validation_settings", None))
                )
                if _candidate_envelope_handled:
                    # Every inner-engine proposal gets its own scientific gate
                    # and report record. Do not attach the compatibility winner's
                    # training R2 or transform state to another proposal.
                    _raw_inner_candidates = result.get("discovery_candidates", [])
                    _envelope_items_are_list = isinstance(_raw_inner_candidates, list)
                    if not _envelope_items_are_list:
                        _raw_inner_candidates = []
                    _envelope_item_count = len(_raw_inner_candidates)
                    _envelope_malformed_count = 0
                    _generation_summary_raw = result.get("discovery_candidate_generation")
                    _generation_summary = (
                        dict(_generation_summary_raw)
                        if isinstance(_generation_summary_raw, dict) else None
                    )
                    _generation_candidate_count = (
                        _generation_summary.get("deduplicated_candidate_count")
                        if isinstance(_generation_summary, dict) else None
                    )
                    for _inner_index, _raw_inner_candidate in enumerate(_raw_inner_candidates):
                        _inner_item_malformed = not isinstance(_raw_inner_candidate, dict)
                        if _inner_item_malformed:
                            _envelope_malformed_count += 1
                            _inner_candidate = {
                                "candidate_id": f"malformed-envelope-item-{_inner_index}",
                                "expression": "<invalid>",
                                "fit_expression": "<invalid>",
                                "source": "unknown",
                                "search_strategy": "malformed_candidate_envelope_item",
                                "seed": seed,
                                "source_provenance": [],
                            }
                        else:
                            _inner_candidate = _raw_inner_candidate
                        _inner_result = dict(result)
                        _inner_result.update({
                            "expression": _inner_candidate.get("expression"),
                            "fit_expression": _inner_candidate.get("fit_expression"),
                            "fit_variable_names": list(
                                _inner_candidate.get("fit_variable_names") or variable_names
                            ),
                            "fit_transform_state": dict(
                                _inner_candidate.get("fit_transform_state") or {}
                            ),
                            "r2_score": None,
                            "candidate_source": _inner_candidate.get("source"),
                            "inner_candidate_id": _inner_candidate.get("candidate_id"),
                            "source_provenance": list(
                                _inner_candidate.get("source_provenance") or []
                            ),
                        })
                        _inner_source = str(_inner_candidate.get("source") or "")
                        _inner_expression = str(
                            _inner_candidate.get("fit_expression")
                            or _inner_candidate.get("expression") or ""
                        ).strip()
                        _inner_valid = (
                            not _inner_item_malformed
                            and bool(_inner_expression)
                            and _inner_expression not in (
                                "DISCOVERY_FAILED", "NO_VALID_EQUATIONS",
                                "VALIDATION_FAILED", "N/A",
                            )
                        )
                        _inner_gate = None
                        _inner_reasons = []
                        if _inner_item_malformed:
                            _inner_reasons.append(
                                f"malformed_candidate_envelope_item:{_inner_index}"
                            )
                        if not _inner_valid:
                            _inner_reasons.append("invalid_or_empty_candidate_expression")
                        _inner_budget_rejected = False
                        # LLM hypotheses are already counted by IntegratedLLMEngine
                        # when generated (including replay). Only charge this adapter
                        # for a real PySR proposal carried in the candidate provenance.
                        _inner_sources = {
                            _inner_source,
                            *(
                                str(_item.get("source"))
                                for _item in (_inner_candidate.get("source_provenance") or [])
                                if isinstance(_item, dict) and _item.get("source")
                            ),
                        }
                        if (
                            _inner_valid and _budget_runtime is not None
                            and "pysr_search" in _inner_sources
                        ):
                            _inner_budget_rejected = (
                                _budget_runtime.record_candidates(1) == 0
                            )
                            if _inner_budget_rejected:
                                _inner_reasons.append("discovery_candidate_budget_exhausted")
                        if _inner_valid:
                            try:
                                (
                                    _inner_gate_expression,
                                    _inner_gate_names,
                                    _inner_substitutions,
                                ) = _candidate_gate_payload(
                                    _inner_result, _inner_result["expression"]
                                )
                                _inner_gate = self._candidate_validator.validate(
                                    getattr(self, "_active_discovery_problem", None),
                                    _inner_gate_expression,
                                    source=_inner_source,
                                    search_strategy=str(
                                        _inner_candidate.get("search_strategy") or "inner_hybrid_candidate"
                                    ),
                                    seed=int(_inner_candidate.get("seed", seed)),
                                    candidate_variable_names=_inner_gate_names,
                                    feature_substitutions=_inner_substitutions,
                                )
                                _inner_result["raw_candidate_expression"] = _inner_gate_expression
                                _inner_result["candidate_validation"] = _inner_gate.to_dict()
                                _inner_result["candidate_validation_status"] = (
                                    "eligible" if _inner_gate.eligible else "rejected"
                                )
                                if not _inner_gate.eligible:
                                    _inner_reasons.extend(list(_inner_gate.rejection_reasons))
                            except Exception as _inner_exc:
                                _inner_reasons.append(
                                    "candidate_gate_error:"
                                    + f"{type(_inner_exc).__name__}:{_inner_exc}"[:300]
                                )
                        if _budget_runtime is not None and _budget_runtime.expired():
                            _inner_reasons.append("discovery_deadline_exhausted")
                        if _inner_gate is not None:
                            _inner_record = dataclass_replace(
                                _inner_gate,
                                metrics={
                                    "inner_candidate_id": _inner_candidate.get("candidate_id"),
                                    "source_provenance": list(
                                        _inner_candidate.get("source_provenance") or []
                                    ),
                                    "quality_check": {
                                        "complexity": len(_inner_expression),
                                        "is_overfit": False,
                                        "warnings": [],
                                        "status": "not_scored_from_compatibility_winner",
                                    },
                                },
                                eligible=bool(
                                    _inner_gate.eligible
                                    and not _inner_budget_rejected
                                    and not (_budget_runtime is not None and _budget_runtime.expired())
                                ),
                                rejection_reasons=tuple(
                                    dict.fromkeys(
                                        list(_inner_gate.rejection_reasons) + _inner_reasons
                                    )
                                ),
                            )
                            _candidate_attempts.append((_inner_record, _inner_result))
                        else:
                            # Preserve every generated inner candidate in the report,
                            # even when transform reconstruction or the scientific
                            # validator itself fails. Unknown hard evidence is
                            # deliberately ineligible rather than silently omitted.
                            _audit_expression = str(
                                _inner_candidate.get("fit_expression")
                                or _inner_candidate.get("expression")
                                or "<invalid>"
                            ).strip() or "<invalid>"
                            _audit_source = (
                                _inner_source if _inner_source in {
                                    "llm_proposal", "domain_template", "pysr_search",
                                    "residual_search", "unknown",
                                } else "unknown"
                            )
                            _audit_strategy = str(
                                _inner_candidate.get("search_strategy")
                                or "inner_candidate_validation_error"
                            ).strip() or "inner_candidate_validation_error"
                            if _inner_item_malformed:
                                # CandidateRecord IDs are derived from record
                                # content; identical malformed placeholders must
                                # remain distinct audit entries.
                                _audit_strategy = f"{_audit_strategy}_{_inner_index}"
                            try:
                                _audit_seed = int(_inner_candidate.get("seed", seed))
                            except (TypeError, ValueError, OverflowError):
                                _audit_seed = int(seed)
                            _audit_reason = "; ".join(_inner_reasons) or (
                                "candidate scientific validation could not be completed"
                            )
                            _audit_record = CandidateRecord(
                                expression=_audit_expression,
                                normalized_expression=_audit_expression,
                                source=_audit_source,
                                search_strategy=_audit_strategy,
                                seed=_audit_seed,
                                metrics={
                                    "inner_candidate_id": _inner_candidate.get("candidate_id"),
                                    "source_provenance": list(
                                        _inner_candidate.get("source_provenance") or []
                                    ),
                                    "validation_execution": "not_completed",
                                },
                                rejection_reasons=(_audit_reason,),
                                eligible=False,
                                constraint_outcomes=(
                                    ConstraintOutcome(
                                        "builtin.candidate_validation_execution",
                                        "unknown",
                                        "hard",
                                        _audit_reason,
                                        {"validation_completed": False},
                                    ),
                                ),
                            )
                            _candidate_attempts.append((_audit_record, _inner_result))
                            logger.warning(
                                "   [REJECTED] Inner candidate %s retained as ineligible audit record: %s",
                                _inner_candidate.get("candidate_id"),
                                _inner_reasons,
                            )
                    result["candidate_envelope_consumed"] = True
                    result["candidate_envelope_audit"] = {
                        "schema": "discovery_candidates_v1",
                        "container_valid": _envelope_items_are_list,
                        "declared_item_count": (
                            _envelope_item_count if _envelope_items_are_list else None
                        ),
                        "retained_item_count": _envelope_item_count,
                        "malformed_item_count": _envelope_malformed_count,
                        "ingestion_failure_count": (
                            (0 if _envelope_items_are_list else 1)
                            + _envelope_malformed_count
                        ),
                        "generation_reported_candidate_count": _generation_candidate_count,
                        "producer_generation": _generation_summary,
                        "count_matches_generation_metadata": (
                            _envelope_item_count == _generation_candidate_count
                            if isinstance(_generation_candidate_count, int)
                            and not isinstance(_generation_candidate_count, bool)
                            and _envelope_items_are_list else None
                        ),
                        "ingestion_complete": (
                            _envelope_items_are_list
                            and _envelope_malformed_count == 0
                            and (_generation_summary or {}).get("missing_expression_count", 0) == 0
                            and (_generation_summary or {}).get("deduplication_count", 0) == 0
                            and (
                                _generation_candidate_count is None
                                or (
                                    isinstance(_generation_candidate_count, int)
                                    and not isinstance(_generation_candidate_count, bool)
                                    and _envelope_item_count == _generation_candidate_count
                                )
                            )
                        ),
                    }

                if (
                    _valid_expression and _valid_score
                    and getattr(self, "_active_discovery_problem", None) is not None
                    and not _candidate_envelope_handled
                ):
                    _gate_expression, _gate_variable_names, _gate_substitutions = (
                        _candidate_gate_payload(result, expr)
                    )
                    result["raw_candidate_expression"] = _gate_expression
                    _candidate_gate = self._candidate_validator.validate(
                        getattr(self, "_active_discovery_problem", None),
                        _gate_expression,
                        source=_candidate_source,
                        search_strategy="retry_search",
                        seed=seed,
                        candidate_variable_names=_gate_variable_names,
                        feature_substitutions=_gate_substitutions,
                    )
                    _candidate_gate_passed = bool(_candidate_gate.eligible)
                    result["candidate_validation"] = _candidate_gate.to_dict()
                    result["candidate_validation_status"] = (
                        "eligible" if _candidate_gate_passed else "rejected"
                    )
                    if not _candidate_gate_passed:
                        logger.warning(
                            "   [REJECTED] Candidate failed declared scientific gates: %s",
                            list(_candidate_gate.rejection_reasons),
                        )
                elif getattr(self, "_active_discovery_problem", None) is None:
                    result["candidate_validation_status"] = "not_configured"
                # Validation itself may consume the remaining wall-time budget.
                if _budget_runtime is not None and _budget_runtime.expired():
                    _deadline_exhausted = True
                if _deadline_exhausted:
                    _candidate_gate_passed = False
                    result["candidate_validation_status"] = "rejected_deadline"

                _budget_candidate_rejected = False
                if _valid_expression and _valid_score:
                    _llm_mode_for_candidate = str(result.get("llm_mode", ""))
                    _result_is_llm_proposal = _llm_mode_for_candidate.endswith(
                        ("_llm_better", "_llm_only")
                    )
                    if (
                        not _candidate_envelope_handled
                        and _budget_runtime is not None and not _result_is_llm_proposal
                        and _budget_runtime.record_candidates(1) == 0
                    ):
                        _budget_candidate_rejected = True
                        _candidate_gate_passed = False
                        result["candidate_validation_status"] = "rejected_budget"
                    if _budget_runtime is not None and _budget_runtime.expired():
                        _deadline_exhausted = True
                        _candidate_gate_passed = False
                        result["candidate_validation_status"] = "rejected_deadline"
                    quality = self._check_expression_quality(expr, float(r2))
                    if quality["is_overfit"]:
                        logger.warning("   [WARNING] Possible overfit")
                        for w in quality["warnings"]:
                            logger.warning(f"      {w}")
                else:
                    quality = {"is_overfit": False, "complexity": 0, "warnings": []}

                if _candidate_gate is not None:
                    _candidate_record = dataclass_replace(
                        _candidate_gate,
                        metrics={
                            "training_r2": float(r2),
                            "quality_check": quality,
                        },
                        eligible=bool(_candidate_gate.eligible and _candidate_gate_passed),
                        rejection_reasons=(
                            tuple(_candidate_gate.rejection_reasons)
                            + (("discovery_candidate_budget_exhausted",) if _budget_candidate_rejected else ())
                            + (("discovery_deadline_exhausted",) if _deadline_exhausted else ())
                        ),
                    )
                    _candidate_attempts.append((_candidate_record, result))

                # Never let an invalid/sentinel result win.  Prefer candidates
                # that pass the existing complexity screen; retain the best
                # flagged candidate only as an explicit last-resort fallback.
                # Within each pool, training-R² differences <= 1e-3 are ties
                # and the simpler expression wins.  No far/test metric is used.
                if _valid_expression and _valid_score and _candidate_gate_passed:
                    _candidate_complexity = int(quality["complexity"])
                    result["discovery_engine"] = "symbolic"
                    result["attempt"] = attempt + 1
                    result["quality_check"] = quality
                    result["candidate_selection_policy"] = (
                        "prefer_non_overfit_then_training_r2_with_simplicity_tiebreak"
                    )
                    if quality["is_overfit"]:
                        if _prefer_candidate(
                            float(r2), _candidate_complexity,
                            flagged_r2, flagged_complexity,
                        ):
                            flagged_result = result
                            flagged_r2 = float(r2)
                            flagged_complexity = _candidate_complexity
                            logger.info("   [BEST FLAGGED] New fallback candidate")
                    elif _prefer_candidate(
                        float(r2), _candidate_complexity, best_r2, best_complexity
                    ):
                        best_r2 = float(r2)
                        best_complexity = _candidate_complexity
                        best_result = result
                        logger.info("   [BEST] New eligible candidate!")

                if attempt == 0 and r2 < 0.1 and not _inv_injected:
                    if self._detect_rational_pattern(X, y):
                        _current_unary = list(
                            getattr(self.symbolic_engine.config, "unary_operators", None) or []
                        )
                        if "inv" not in _current_unary:
                            self.symbolic_engine.config.unary_operators = _current_unary + ["inv"]
                            logger.info("[RATIONAL] Injected 'inv' into unary_operators for next attempt")
                            _inv_injected = True

                _early_stop_r2 = (
                    R2_EXACT
                    if getattr(self.symbolic_engine.config, "use_transcendental_compositions", False)
                    else R2_STANDARD
                )
                _typed_pareto_enabled = (
                    getattr(self, "_active_discovery_problem", None) is not None
                    and bool(getattr(self, "_active_training_validation_settings", None))
                )
                _minimum_candidate_pool = int(
                    (getattr(self, "_active_training_validation_settings", None) or {}).get(
                        "minimum_candidate_pool_size", 2
                    )
                )
                _eligible_pool_size, _unique_pool_size = _pareto_pool_coverage()
                _pareto_pool_ready = (
                    not _typed_pareto_enabled
                    or (
                        _minimum_candidate_pool >= 1
                        and _unique_pool_size >= _minimum_candidate_pool
                    )
                )
                if (
                    _valid_expression and _valid_score and _candidate_gate_passed
                    and r2 >= _early_stop_r2 and not quality["is_overfit"]
                    and _pareto_pool_ready
                ):
                    logger.info(f"   [EARLY STOP] Excellent result (R²={r2:.6f}); candidate pool has {_unique_pool_size} distinct eligible expression(s)")
                    self.stats["symbolic_successes"] += 1
                    break
                elif (
                    _valid_expression and _valid_score and _candidate_gate_passed
                    and r2 >= _early_stop_r2 and not quality["is_overfit"]
                    and _typed_pareto_enabled and not _pareto_pool_ready
                ):
                    logger.info(
                        "[EARLY STOP DEFERRED] Typed Pareto pool coverage "
                        f"{_unique_pool_size}/{_minimum_candidate_pool} distinct eligible expressions"
                    )

            except Exception as e:
                _llm_engine = getattr(self.symbolic_engine, "llm_engine", None)
                if (
                    _llm_engine is not None
                    and getattr(_llm_engine, "last_call_attempted", False)
                    and not (
                        isinstance(result, dict)
                        and result.get("llm_mode") not in (None, "", "none")
                    )
                ):
                    if not hasattr(self, "_llm_attempt_modes"):
                        self._llm_attempt_modes = []
                    if not hasattr(self, "_llm_attempt_info"):
                        self._llm_attempt_info = []
                    _response_replayed = bool(getattr(_llm_engine, "last_response_replayed", False))
                    _response_received = bool(getattr(_llm_engine, "last_response_received", False))
                    _call_info = getattr(_llm_engine, "last_call_info", {}) or {}
                    self._llm_attempt_modes.append("hybrid_llm_failed")
                    self._llm_attempt_info.append({
                        "llm_mode": "hybrid_llm_failed",
                        "llm_error": getattr(_llm_engine, "last_error", None) or f"{type(e).__name__}: {e}",
                        "llm_attempted": True,
                        "llm_called": _response_received and not _response_replayed,
                        "llm_proposal_generated": bool(getattr(_llm_engine, "last_proposal_generated", False)),
                        "llm_response_replayed": _response_replayed,
                        "llm_temperature_requested": _call_info.get("temperature_requested"),
                        "llm_temperature_sent": _call_info.get("temperature_sent"),
                        "llm_provider_request_count": _call_info.get("provider_request_count", 0),
                        "llm_model": _call_info.get("model"),
                        "llm_prompt_sha256": _call_info.get("prompt_sha256"),
                        "llm_response_source": _call_info.get("response_source"),
                        "llm_sdk_max_retries": _call_info.get("sdk_max_retries"),
                        "llm_sdk_retries_disabled": _call_info.get("sdk_retries_disabled"),
                        "llm_parsed_candidate_count": _call_info.get("parsed_candidate_count"),
                        "llm_returned_candidate_count": _call_info.get("returned_candidate_count"),
                        "llm_max_tokens_requested": _call_info.get("max_tokens_requested"),
                    })
                _call_info = (
                    getattr(_llm_engine, "last_call_info", {}) or {}
                    if _llm_engine is not None else {}
                )
                if _call_info.get("response_source") == "live_api_error":
                    _candidate_selection_telemetry["provider_unavailable"] = True
                last_attempt_error = e
                logger.error(f"   [ERROR] Attempt {attempt + 1} failed: {e}")
                logger.error(f"Attempt {attempt + 1} exception", exc_info=True)
                # A hard timeout is a resource-budget boundary, not a signal
                # to launch another equivalent full search. Preserve any
                # earlier best result and return through the normal fallback
                # path rather than multiplying the timeout cost.
                _error_text = str(e).lower()
                if isinstance(e, TimeoutError) or "timed out" in _error_text or "timeout" in _error_text:
                    logger.warning(
                        "[SYMBOLIC] Stopping retries after timeout; "
                        "not repeating the same expensive search."
                    )
                    _discovery_timed_out = True
                    break

        else:
            if _budget_runtime is not None and _budget_runtime.search_attempts >= _search_limit:
                _budget_runtime.stop_reason = _budget_runtime.stop_reason or "max_search_attempts"

        if best_result is None and flagged_result is not None:
            # Do not discard all discoveries when every candidate triggers the
            # complexity screen, but make the exception visible to downstream
            # audit consumers.
            best_result = flagged_result
            best_r2 = flagged_r2
            best_result["candidate_selection_fallback"] = "all_candidates_flagged_by_complexity_screen"
            best_result["candidate_selection_policy"] = (
                "best_training_r2_simplicity_tiebreak_after_all_candidates_flagged"
            )

        _pareto_report_enabled = (
            getattr(self, "_active_discovery_problem", None) is not None
            and bool(getattr(self, "_active_training_validation_settings", None))
        )
        if best_result and best_r2 >= 0.97 and not _pareto_report_enabled:
            logger.info(f"\n[SUCCESS] SymbolicEngine succeeded (R2={best_r2:.4f})")
            self.stats["symbolic_successes"] += 1
            if self.enable_physics_fallback:
                _physics_fallback_telemetry["trigger_reason"] = "best_symbolic_candidate_met_threshold"
            _selection_report = (
                best_result.get("discovery_report")
                if isinstance(best_result.get("discovery_report"), dict)
                else None
            )
            _selected_candidate_id = (
                best_result.get("candidate_id")
                or best_result.get("selected_candidate_id")
                or (
                    _selection_report.get("selected_candidate_id")
                    if isinstance(_selection_report, dict) else None
                )
                or best_result.get("inner_candidate_id")
            )
            _candidate_selection_telemetry.update({
                "status": "selected",
                "candidate_count": max(
                    int(_candidate_selection_telemetry["candidate_count"]),
                    len(_candidate_attempts),
                    1,
                ),
                "rejected_candidate_count": sum(
                    not bool(record.eligible) for record, _ in _candidate_attempts
                ),
                "provider_unavailable_fallback_used": bool(
                    _candidate_selection_telemetry["provider_unavailable_fallback_used"]
                    or (
                        isinstance(_selection_report, dict)
                        and _selection_report.get("status") == "llm_unavailable_fallback_used"
                    )
                ),
                "timed_out": bool(_discovery_timed_out),
                "selected_candidate_id": _selected_candidate_id,
                "selected_candidate_source": (
                    best_result.get("candidate_source")
                    or best_result.get("discovery_engine")
                ),
                "error": (
                    f"{type(last_attempt_error).__name__}: {last_attempt_error}"[:500]
                    if last_attempt_error is not None else None
                ),
            })
            self._last_candidate_selection_telemetry = dict(_candidate_selection_telemetry)
            best_result["candidate_selection_telemetry"] = dict(_candidate_selection_telemetry)
            best_result["physics_fallback_telemetry"] = dict(_physics_fallback_telemetry)
            best_result["timed_out"] = bool(_discovery_timed_out)
            _attach_selected_route_provenance(
                best_result,
                _candidate_attempts,
                getattr(self, "_llm_attempt_info", None),
                getattr(self, "llm_mode", None),
            )
            # Publish the selected fitted predictor as a versioned, JSON-safe
            # artifact. Legacy scalar fields remain during the migration so
            # older workers and saved artifacts continue to function.
            from hypatiax.tools.symbolic.fitted_model_contract import FittedSymbolicModel

            _contract_expression = str(
                best_result.get("fit_expression")
                or best_result.get("expression")
                or ""
            ).strip()
            _contract_expression_names = list(
                best_result.get("fit_variable_names")
                or best_result.get("variable_names")
                or variable_names
            )
            _contract_transform_state = best_result.get("fit_transform_state") or {}
            _contract_identity_raw = bool(best_result.get("identity_raw_space", False))
            _contract_x_log_flags = list(
                best_result.get(
                    "outer_x_log_flags",
                    getattr(self, "_discover_x_log_flags", [False] * len(variable_names)),
                ) or []
            )
            _contract_y_log = bool(
                best_result.get(
                    "outer_y_log", getattr(self, "_discover_y_log", False)
                )
            )
            _contract_input_transform_state = dict(_contract_transform_state)
            _contract_y_std = _contract_input_transform_state.pop("y_std", None)
            _contract_output_transform = (
                {}
                if _contract_identity_raw or not _contract_transform_state
                else {
                    "y_std": _contract_y_std,
                    "y_log": _contract_y_log,
                }
            )
            _fitted_model = FittedSymbolicModel(
                expression=_contract_expression,
                input_variable_names=tuple(variable_names),
                expression_variable_names=tuple(_contract_expression_names),
                input_transform={
                    "identity_raw_space": _contract_identity_raw,
                    "x_log_flags": _contract_x_log_flags,
                    "fit_transform_state": _contract_input_transform_state,
                },
                output_transform=_contract_output_transform,
                expression_space=(
                    "raw_input"
                    if _contract_identity_raw or not _contract_input_transform_state
                    else "transformed_input"
                ),
                output_space="raw_output",
                candidate_id=str(_selected_candidate_id) if _selected_candidate_id is not None else None,
                engine={
                    "name": "HybridDiscoverySystem",
                    "selected_candidate_source": str(
                        best_result.get("candidate_source")
                        or best_result.get("discovery_engine")
                        or "unknown"
                    ),
                },
            )
            best_result["fitted_symbolic_model"] = _fitted_model.to_dict()
            best_result["selected_candidate_id"] = _selected_candidate_id
            best_result["selected_predictor_identity"] = hashlib.sha256(
                str(best_result.get("expression") or "").encode("utf-8")
            ).hexdigest()
            return best_result
        elif not (best_result and best_r2 >= 0.97):
            logger.warning(f"\n[WARNING] SymbolicEngine best R2={best_r2:.4f}")
            self.stats["symbolic_failures"] += 1

        _physics_triggered = bool(
            self.enable_physics_fallback
            and (not best_result or best_r2 < self.physics_fallback_threshold)
            and (
                _budget_runtime is None
                or (_budget_runtime.remaining_candidates > 0 and not _budget_runtime.expired())
            )
        )
        if self.enable_physics_fallback and not _physics_triggered:
            _physics_fallback_telemetry["trigger_reason"] = (
                "best_symbolic_candidate_met_threshold"
                if best_result and best_r2 >= self.physics_fallback_threshold
                else "discovery_budget_exhausted"
            )
        if _physics_triggered:
            _physics_fallback_telemetry.update({
                "attempted": True,
                "trigger_reason": "no_candidate" if not best_result else "best_candidate_below_threshold",
            })
            try:
                logger.info("\n[FALLBACK] Using PhysicsAwareRegressor...")
                _meta_noise = getattr(self, "_current_noise_level", None)
                physics_regressor = self._create_optimized_physics_regressor(noise_level=_meta_noise)
                physics_regressor.fit_noise_aware(
                    X=X, y=y, variable_names=variable_names, noise_level=_meta_noise,
                    variable_units=variable_units, variable_descriptions=variable_descriptions,
                )
                expression = physics_regressor.get_expression()
                r2 = physics_regressor.best_fitness_
                _physics_fallback_telemetry["fit_succeeded"] = True
                logger.info(f"   PhysicsAware: {expression}")
                logger.info(f"   R2 = {r2:.4f}")
                if _budget_runtime is not None and _budget_runtime.record_candidates(1) == 0:
                    raise RuntimeError("discovery candidate budget exhausted before physics fallback")
                physics_result = {
                    "expression": expression, "r2_score": r2,
                    "discovery_engine": "physics_aware", "complexity": len(expression),
                }
                _physics_gate = None
                if getattr(self, "_active_discovery_problem", None) is not None:
                    _physics_gate = self._candidate_validator.validate(
                        getattr(self, "_active_discovery_problem", None), expression,
                        source="domain_template", search_strategy="physics_aware_fallback",
                        seed=int(getattr(self, "_active_training_validation_seed",
                                         os.environ.get("HYPATIAX_ENGINE_SEED", "42"))),
                    )
                    physics_result["candidate_validation"] = _physics_gate.to_dict()
                    physics_result["candidate_validation_status"] = (
                        "eligible" if _physics_gate.eligible else "rejected"
                    )
                    _physics_fallback_telemetry["candidate_accepted"] = bool(_physics_gate.eligible)
                    if not _physics_gate.eligible:
                        _rejected_physics_record = dataclass_replace(
                            _physics_gate,
                            metrics={"quality_check": {"complexity": physics_result["complexity"]}},
                        )
                        _candidate_attempts.append((_rejected_physics_record, physics_result))
                        logger.warning(
                            "[FALLBACK] PhysicsAware candidate rejected by declared gates: %s",
                            list(_physics_gate.rejection_reasons),
                        )
                        physics_result = None
                if physics_result is not None:
                    self.stats["physics_used"] += 1
                    _physics_fallback_telemetry["success"] = True
                    if _physics_gate is not None:
                        _physics_record = dataclass_replace(
                            _physics_gate,
                            metrics={"quality_check": {"complexity": physics_result["complexity"]}},
                        )
                        _candidate_attempts.append((_physics_record, physics_result))
                else:
                    _physics_fallback_telemetry["success"] = False
                if physics_result is not None and r2 > best_r2:
                    logger.info("   [BEST] PhysicsAware better!")
                    best_result = physics_result
                    best_r2 = r2
                    _physics_fallback_telemetry["selected"] = True
                    self.stats["physics_successes"] += 1
            except Exception as e:
                if _physics_fallback_telemetry["fit_succeeded"] is None:
                    _physics_fallback_telemetry["fit_succeeded"] = False
                _physics_fallback_telemetry["success"] = False
                _physics_fallback_telemetry["error"] = f"{type(e).__name__}: {e}"[:500]
                logger.error(f"   [ERROR] PhysicsAware failed: {e}")

        _problem = getattr(self, "_active_discovery_problem", None)
        _validation_settings = getattr(self, "_active_training_validation_settings", None)
        if _problem is not None and _validation_settings:
            from hypatiax.tools.symbolic.hybrid_fold_search import (
                evaluate_hybrid_candidate_on_training_folds,
            )
            from hypatiax.tools.symbolic.pareto_discovery import (
                select_pareto_discovery_report,
            )
            from hypatiax.tools.symbolic.training_validation import make_training_folds

            _raw_X = np.asarray(getattr(self, "_discover_X_orig", X), dtype=float)
            _raw_y = np.asarray(getattr(self, "_discover_y_orig", y), dtype=float).reshape(-1)
            if tuple(variable_names) != tuple(_problem.variable_names):
                raise ValueError(
                    "NO_CREDIBLE_CANDIDATE: DiscoveryProblem.variable_names must "
                    "exactly match the raw training feature names and order"
                )
            _n_splits = int(_validation_settings.get("n_splits", 2))
            _fold_creation_error = None
            _budget_runtime = getattr(self, "_active_budget_runtime", None)
            if _budget_runtime is not None and _budget_runtime.expired():
                # A configured training-only validation stage is mandatory for
                # this typed path. Never fall back to the retry-loop R2 winner
                # when the shared deadline has already expired.
                _folds = ()
                _fold_creation_error = "discovery_deadline_exhausted_before_candidate_validation"
            else:
                try:
                    _folds = make_training_folds(
                        _raw_X.shape[0],
                        n_splits=_n_splits,
                        n_repeats=1,
                        validation_fraction=float(_validation_settings.get("validation_fraction", 0.2)),
                        seed=int(getattr(self, "_active_training_validation_seed", _problem.budget.seed)),
                        strategy=str(_validation_settings.get("fold_strategy", "repeated_random")),
                    )
                except Exception as _fold_error:
                    _folds = ()
                    _fold_creation_error = f"{type(_fold_error).__name__}: {_fold_error}"[:500]
            _minimum_folds = int(
                _validation_settings.get("minimum_valid_folds", max(1, len(_folds) or _n_splits))
            )
            # Optional nested structure search is opt-in because it adds
            # fresh fold-local symbolic fits when the user runs an experiment.
            _nested_cfg = _validation_settings.get("nested_structure_evidence", {})
            if _nested_cfg is True:
                _nested_cfg = {"enabled": True}
            if not isinstance(_nested_cfg, dict):
                raise TypeError("nested_structure_evidence must be a dict or bool")
            _nested_enabled = bool(_nested_cfg.get("enabled", False)) and bool(_folds)
            _require_nested = bool(_nested_cfg.get("require_for_selection", True)) if _nested_enabled else False
            _nested_matching = None
            _nested_error = None
            _nested_promotion_audit = {
                "enabled": bool(_nested_enabled and _nested_cfg.get("promote_fold_candidates", True)),
                "contract": "identity_raw_space_v1",
                "discovered": 0,
                "promoted_to_candidate_pool": 0,
                "unique_identity_safe_expressions": 0,
                "rejected_by_candidate_validator": 0,
                "skipped_candidate_budget": 0,
                "identity_safe_fold_searches": 0,
                "ineligible_transform_contract": 0,
                "far_test_data_used": False,
            }
            if _nested_enabled:
                try:
                    from hypatiax.tools.symbolic.hybrid_fold_search import (
                        evaluate_nested_hybrid_structure_search_on_training_folds,
                        extract_identity_safe_fold_promotions,
                        build_fold_promotion_candidate_result,
                    )
                    from hypatiax.tools.symbolic.expression_tree_composition import (
                        compose_fold_subtree_candidates,
                    )
                    _nested_result = evaluate_nested_hybrid_structure_search_on_training_folds(
                        _raw_X,
                        _raw_y,
                        _folds,
                        variable_names=list(_problem.variable_names),
                        equation_name=str(equation_name or "unknown"),
                        domain=str(self.domain),
                        base_config=self.symbolic_engine.config,
                        parsimony=getattr(self, "_selected_training_search_parsimony", None),
                        seed=int(getattr(self, "_active_training_validation_seed", _problem.budget.seed)),
                        fold_iterations=int(_nested_cfg.get("fold_iterations", _validation_settings.get("fold_iterations", 20))),
                        fold_timeout_seconds=int(_nested_cfg.get("fold_timeout_seconds", _validation_settings.get("fold_timeout_seconds", 20))),
                        allow_pow=None,
                        minimum_valid_folds=_minimum_folds,
                        minimum_structure_recurrence=int(_nested_cfg.get("minimum_recurrence", 2)),
                        minimum_structure_recurrence_fraction=float(_nested_cfg.get("minimum_recurrence_fraction", 0.5)),
                        budget_runtime=getattr(self, "_active_budget_runtime", None),
                    )
                    _nested_matching = _nested_result.get("structure_matching")
                    if _nested_promotion_audit["enabled"]:
                        _fold_searches = _nested_result.get("fold_searches") or []
                        _promotions = extract_identity_safe_fold_promotions(
                            _fold_searches,
                            list(_problem.variable_names),
                            audit=_nested_promotion_audit,
                        )
                        _nested_promotion_audit["discovered"] = len(_fold_searches)
                        _nested_promotion_audit["unique_identity_safe_expressions"] = len(_promotions)
                        _composed_promotions = []
                        if bool(_nested_cfg.get("compose_fold_subtrees", True)):
                            _composed_promotions = compose_fold_subtree_candidates(
                                _promotions,
                                list(_problem.variable_names),
                                minimum_subtree_recurrence=int(
                                    _nested_cfg.get("minimum_subtree_recurrence", 2)
                                ),
                                max_subtrees=int(_nested_cfg.get("max_composition_subtrees", 16)),
                                max_candidates=int(_nested_cfg.get("max_composed_candidates", 24)),
                                max_tree_nodes=int(_nested_cfg.get("max_composition_tree_nodes", 24)),
                                operators=tuple(
                                    _nested_cfg.get(
                                        "composition_operators", ("*", "**", "+", "-")
                                    )
                                ),
                            )
                        _nested_promotion_audit["subtree_composition"] = {
                            "enabled": bool(_nested_cfg.get("compose_fold_subtrees", True)),
                            "candidate_count": len(_composed_promotions),
                            "minimum_subtree_recurrence": int(
                                _nested_cfg.get("minimum_subtree_recurrence", 2)
                            ),
                            "max_candidates": int(_nested_cfg.get("max_composed_candidates", 24)),
                            "far_test_data_used": False,
                        }
                        _promotions.extend(_composed_promotions)
                        for _promotion in _promotions:
                            if _budget_runtime is not None and _budget_runtime.record_candidates(1) == 0:
                                _nested_promotion_audit["skipped_candidate_budget"] += 1
                                continue
                            _promotion_expression = _promotion["expression"]
                            _promotion_seed = int(_promotion.get("seed") or seed)
                            _promotion_strategy = (
                                "fold_subtree_composed"
                                if _promotion.get("promotion_kind") == "fold_subtree_composition"
                                else "fold_local_promoted"
                            )
                            _promotion_record = self._candidate_validator.validate(
                                _problem,
                                _promotion_expression,
                                source="pysr_search",
                                search_strategy=_promotion_strategy,
                                seed=_promotion_seed,
                            )
                            _promotion_result = build_fold_promotion_candidate_result(
                                _promotion,
                                seed=_promotion_seed,
                                search_strategy=_promotion_strategy,
                            )
                            _promotion_record = dataclass_replace(
                                _promotion_record,
                                metrics={
                                    **dict(_promotion_record.metrics or {}),
                                    "fold_local_promotion": dict(_promotion),
                                    "source_provenance": _promotion_result["source_provenance"],
                                },
                            )
                            _candidate_attempts.append((_promotion_record, _promotion_result))
                            _nested_promotion_audit["promoted_to_candidate_pool"] += 1
                            if _promotion.get("promotion_kind") == "fold_subtree_composition":
                                _nested_promotion_audit["subtree_composition"]["promoted_to_candidate_pool"] = (
                                    _nested_promotion_audit["subtree_composition"].get(
                                        "promoted_to_candidate_pool", 0
                                    ) + 1
                                )
                            if not _promotion_record.eligible:
                                _nested_promotion_audit["rejected_by_candidate_validator"] += 1
                except Exception as _nested_exc:
                    _nested_error = f"{type(_nested_exc).__name__}: {_nested_exc}"[:500]
            # CandidateRecord IDs describe scientific identity, so repeated
            # proposals with the same normalized expression/source/strategy/seed
            # must become one Pareto row while retaining all proposal lineage.
            _unique_candidate_attempts, _duplicate_candidate_attempt_count = (
                _deduplicate_candidate_attempts(_candidate_attempts)
            )
            _reported_candidates = []
            _candidate_result_by_id = {}
            for _record, _attempt_result in _unique_candidate_attempts:
                _metrics = dict(_record.metrics)
                if _record.eligible and _folds:
                    try:
                        _fit_expression = str(
                            _attempt_result.get("fit_expression")
                            or _attempt_result.get("expression")
                            or _record.expression
                        )
                        _fit_variable_names = list(
                            _attempt_result.get("fit_variable_names")
                            or _attempt_result.get("variable_names")
                            or _problem.variable_names
                        )
                        _raw_safe_names = _fit_variable_names[:len(_problem.variable_names)]
                        _summary = evaluate_hybrid_candidate_on_training_folds(
                            _fit_expression,
                            _fit_variable_names,
                            _raw_safe_names,
                            _raw_X,
                            _raw_y,
                            _folds,
                            minimum_valid_folds=_minimum_folds,
                            max_nfev=int(_validation_settings.get("coefficient_max_nfev", 500)),
                            budget_runtime=getattr(self, "_active_budget_runtime", None),
                            identity_raw_space=(
                                isinstance(_attempt_result.get("fold_local_promotion"), dict)
                                and _attempt_result["fold_local_promotion"].get(
                                    "promotion_contract"
                                ) == "identity_raw_space_v1"
                            ),
                        )
                        _metrics["training_validation"] = _summary.to_dict()
                        if _nested_enabled:
                            from hypatiax.tools.symbolic.structural_matching import (
                                crosswalk_full_training_candidate_to_fold_structure,
                            )
                            _metrics["nested_structure_evidence"] = (
                                crosswalk_full_training_candidate_to_fold_structure(
                                    _fit_expression,
                                    _fit_variable_names,
                                    _nested_matching or {},
                                )
                                if _nested_matching is not None
                                else {
                                    "status": "NO_CREDIBLE_CANDIDATE",
                                    "reason": _nested_error or "nested_structure_matching_unavailable",
                                    "candidate_specific_nested_evidence": False,
                                    "far_test_data_used": False,
                                }
                            )
                    except Exception as _fold_error:
                        _metrics["training_validation_error"] = (
                            f"{type(_fold_error).__name__}: {_fold_error}"[:500]
                        )
                _enriched = dataclass_replace(_record, metrics=_metrics)
                _reported_candidates.append(_enriched)
                _candidate_result_by_id[_enriched.candidate_id] = _attempt_result

            _candidate_source_counts = {}
            for _record in _reported_candidates:
                _sources_for_record = {str(_record.source)}
                _record_source_provenance = (
                    _record.metrics.get("source_provenance", [])
                    if hasattr(_record.metrics, "get") else []
                )
                _sources_for_record.update(
                    str(_item["source"])
                    for _item in _record_source_provenance
                    if isinstance(_item, dict) and _item.get("source")
                )
                for _source in _sources_for_record:
                    _candidate_source_counts[_source] = (
                        _candidate_source_counts.get(_source, 0) + 1
                    )

            _report = select_pareto_discovery_report(
                _reported_candidates,
                variable_names=list(_problem.variable_names),
                provenance={
                    "engine": "HybridDiscoverySystem",
                    "training_search_selection": getattr(
                        self, "_training_only_search_selection", None
                    ),
                    "fold_strategy": str(_validation_settings.get("fold_strategy", "repeated_random")),
                    "fold_count": len(_folds),
                    "fold_creation_error": _fold_creation_error,
                    "candidate_pool_coverage": {
                        "eligible_candidate_records": _pareto_pool_coverage()[0],
                        "distinct_eligible_expressions": _pareto_pool_coverage()[1],
                        "minimum_for_early_stop": int(
                            _validation_settings.get("minimum_candidate_pool_size", 2)
                        ),
                        "early_stop_requires_pool_coverage": True,
                    },
                    "minimum_valid_folds": _minimum_folds,
                    "candidate_evaluation": (
                        "fold_local_signed_log_x_scale_engineered_features_target_transform_and_coefficient_refit"
                    ),
                    "candidate_feature_support": ["raw", "geometric_mean", "directed_ratio"],
                    "nested_structure_search_enabled": _nested_enabled,
                    "nested_structure_evidence_required": _require_nested,
                    "nested_structure_matching": _nested_matching,
                    "nested_structure_search_error": _nested_error,
                    "nested_structure_search_scope": "fresh_pure_pysr_per_training_fold",
                    "fold_local_candidate_promotion": _nested_promotion_audit,
                    "candidate_source_counts": dict(sorted(_candidate_source_counts.items())),
                    "duplicate_candidate_attempt_count": _duplicate_candidate_attempt_count,
                    "unique_candidate_identity_count": len(_unique_candidate_attempts),
                    "multi_candidate_handoff_consumed": any(
                        bool(_attempt_result.get("inner_candidate_id"))
                        for _, _attempt_result in _candidate_attempts
                    ),
                    "candidate_envelope_audit": dict(
                        result.get("candidate_envelope_audit") or {}
                    ),
                },
                minimum_valid_folds=_minimum_folds,
                require_nested_structure_evidence=_require_nested,
                soft_constraint_ids=[
                    spec.constraint_id for spec in _problem.constraints
                    if spec.severity == "soft"
                ],
                max_candidate_mean_normalized_rmse=_validation_settings.get(
                    "max_candidate_mean_normalized_rmse"
                ),
            )
            self._last_discovery_report = _report.to_dict()
            if isinstance(self._last_discovery_report, dict):
                _report_provenance = self._last_discovery_report.setdefault("provenance", {})
                _pareto_candidate_ids_for_audit = set(_report.pareto_candidate_ids or ())
                _fold_promotion_outcomes = []
                for _candidate_record in _reported_candidates:
                    _candidate_metrics = dict(_candidate_record.metrics or {})
                    _promotion_evidence = _candidate_metrics.get("fold_local_promotion")
                    if not isinstance(_promotion_evidence, dict):
                        continue
                    _candidate_validation = _candidate_metrics.get("training_validation")
                    _candidate_validation = (
                        _candidate_validation if isinstance(_candidate_validation, dict) else {}
                    )
                    _candidate_in_pareto = (
                        _candidate_record.candidate_id in _pareto_candidate_ids_for_audit
                    )
                    _candidate_selected = (
                        _candidate_record.candidate_id == _report.selected_candidate_id
                    )
                    _fold_promotion_outcomes.append({
                        "candidate_id": _candidate_record.candidate_id,
                        "expression": _promotion_evidence.get("expression"),
                        "fold_origins": list(_promotion_evidence.get("fold_origins") or []),
                        "recurrence_count": _promotion_evidence.get("recurrence_count"),
                        "candidate_validator_eligible": bool(_candidate_record.eligible),
                        "training_validation_status": (
                            "evaluated" if _candidate_validation else
                            "failed" if _candidate_metrics.get("training_validation_error") else
                            "not_evaluated"
                        ),
                        "training_validation_error": _candidate_metrics.get("training_validation_error"),
                        "mean_normalized_rmse": _candidate_validation.get("mean_normalized_rmse"),
                        "pareto_eligible": _candidate_in_pareto,
                        "selected": _candidate_selected,
                        "selection_outcome": (
                            "selected" if _candidate_selected else
                            "pareto_not_selected" if _candidate_in_pareto else
                            "not_pareto_eligible"
                        ),
                        "far_test_data_used": False,
                    })
                _report_provenance["fold_local_candidate_outcomes"] = _fold_promotion_outcomes
                _report_provenance["fold_local_candidate_quality_gate"] = (
                    _report_provenance.get("candidate_quality_gate")
                )
                _report_provenance["llm_proposal_acceptance"] = _build_llm_proposal_acceptance_audit(
                    _reported_candidates,
                    generation_summary=result.get("discovery_candidate_generation"),
                    selected_candidate_id=_report.selected_candidate_id,
                    pareto_candidate_ids=_report.pareto_candidate_ids,
                )
            _candidate_selection_telemetry["report_status"] = _report.status
            _candidate_selection_telemetry["provider_unavailable_fallback_used"] = bool(
                _candidate_selection_telemetry["provider_unavailable_fallback_used"]
                or _report.status == "llm_unavailable_fallback_used"
            )
            _pareto_ids = set(_report.pareto_candidate_ids or ())
            _pareto_sources_set = set()
            _result_by_candidate_id = {
                _record.candidate_id: _attempt_result
                for _record, _attempt_result in _unique_candidate_attempts
            }
            for _record in _reported_candidates:
                if _record.candidate_id not in _pareto_ids:
                    continue
                _pareto_sources_set.add(str(_record.source))
                _candidate_provenance = _result_by_candidate_id.get(
                    _record.candidate_id, {}
                ).get("source_provenance", [])
                for _source_item in _candidate_provenance:
                    if isinstance(_source_item, dict) and _source_item.get("source"):
                        _pareto_sources_set.add(str(_source_item["source"]))
            _pareto_sources = sorted(_pareto_sources_set)
            if isinstance(self._last_discovery_report, dict):
                self._last_discovery_report.setdefault("provenance", {})[
                    "pareto_source_coverage"
                ] = {
                    "sources": _pareto_sources,
                    "contains_llm_and_pysr": (
                        "llm_proposal" in _pareto_sources
                        and "pysr_search" in _pareto_sources
                    ),
                }
            if _report.selected_candidate_id is None:
                _candidate_selection_telemetry.update({
                    "status": "rejected",
                    "candidate_count": len(_reported_candidates),
                    "rejected_candidate_count": sum(
                        not bool(record.eligible) for record in _reported_candidates
                    ),
                    "timed_out": bool(_discovery_timed_out),
                    "error": (
                        "training-only candidate report did not select an equation "
                        f"({_report.status})"
                    ),
                })
                raise ValueError(
                    "NO_CREDIBLE_CANDIDATE: training-only candidate report "
                    f"did not select an equation ({_report.status})"
                )
            best_result = _candidate_result_by_id[_report.selected_candidate_id]
            # Bind the persisted formula to the exact report record selected by
            # candidate ID. A mismatched/missing record is a hard integrity error.
            _selected_record = next(
                (
                    record for record in _report.candidates
                    if record.candidate_id == _report.selected_candidate_id
                ),
                None,
            )
            _selected_raw_expression = str(
                best_result.get("raw_candidate_expression")
                or best_result.get("expression")
                or ""
            ).strip()
            _report_expression = (
                str(_selected_record.expression).strip()
                if _selected_record is not None else ""
            )
            # Candidate IDs are the stable binding between the report entry and
            # the result object. The report's expression may be canonicalized by
            # CandidateValidator while raw_candidate_expression deliberately
            # preserves the executable original-variable-space formula. Do not
            # require byte-for-byte equality between those two representations.
            _candidate_binding_valid = bool(
                _selected_record is not None
                and _selected_record.candidate_id == _report.selected_candidate_id
                and _candidate_result_by_id.get(_report.selected_candidate_id) is best_result
                and _selected_raw_expression
                and _report_expression
            )
            if not _candidate_binding_valid:
                raise RuntimeError(
                    "selected candidate ID is not bound to a non-empty report/result formula"
                )
            _selected_promotion = best_result.get("fold_local_promotion")
            best_result["identity_raw_space"] = bool(
                isinstance(_selected_promotion, dict)
                and _selected_promotion.get("promotion_contract") == "identity_raw_space_v1"
            )
            if best_result["identity_raw_space"]:
                # Selection is frozen from forward-fold evidence. Fit the
                # selected structure's floating coefficients on all training
                # rows only after selection; this cannot change candidate rank.
                from hypatiax.tools.symbolic.training_validation import (
                    make_symbolic_refit_predictor,
                )
                _fit_names = list(
                    best_result.get("fit_variable_names") or variable_names
                )
                _refit = make_symbolic_refit_predictor(
                    str(best_result.get("fit_expression") or _selected_raw_expression),
                    _fit_names,
                )
                _, _full_training_fit_expression = _refit(_raw_X, _raw_y, _raw_X)
                best_result["fit_expression"] = _full_training_fit_expression
                best_result["raw_candidate_expression"] = _full_training_fit_expression
                best_result["expression"] = _full_training_fit_expression
                best_result["full_training_refit_audit"] = {
                    "status": "completed",
                    "fit_scope": "all_training_rows_after_candidate_selection",
                    "selection_reused": False,
                    "far_test_data_used": False,
                    "coefficient_policy": "floating_literals_refit_only",
                }
                _selected_raw_expression = _full_training_fit_expression
                self._last_discovery_report.setdefault("provenance", {})[
                    "selected_candidate_full_training_refit"
                ] = dict(best_result["full_training_refit_audit"])
            _raw_formula_sha256 = hashlib.sha256(
                _selected_raw_expression.encode("utf-8")
            ).hexdigest()
            _report_formula_sha256 = hashlib.sha256(
                _report_expression.encode("utf-8")
            ).hexdigest()
            self._last_discovery_report.setdefault("provenance", {}).update({
                "selected_candidate_formula_match": True,
                "selected_candidate_formula_binding": "candidate_id",
                "selected_candidate_expression_text_match": (
                    _report_expression == _selected_raw_expression
                ),
                "selected_candidate_formula_sha256": _raw_formula_sha256,
                "selected_report_expression_sha256": _report_formula_sha256,
            })
            best_result["selected_candidate_formula_match"] = True
            best_result["selected_candidate_formula_sha256"] = _raw_formula_sha256
            best_result["selected_report_expression_sha256"] = _report_formula_sha256
            # The report is already frozen using fold-only evidence. A full-training
            # R2 may now be recomputed for the selected equation as a diagnostic only;
            # it is never fed back into candidate admission, ranking, or tie-breaking.
            _selected_raw_expression = best_result.get("raw_candidate_expression")
            _selected_fit_expression = best_result.get("fit_expression")
            if _selected_fit_expression:
                try:
                    _selected_predictions, _predictor_handoff_audit = (
                        _predict_selected_fit_space_candidate(
                            self.symbolic_engine, best_result, _raw_X,
                            list(variable_names),
                            x_log_flags=best_result.get(
                                "outer_x_log_flags",
                                getattr(self, "_discover_x_log_flags",
                                        [False] * len(variable_names)),
                            ),
                            y_log=bool(best_result.get(
                                "outer_y_log",
                                getattr(self, "_discover_y_log", False),
                            )),
                            identity_raw_space=bool(best_result.get("identity_raw_space", False)),
                        )
                    )
                    from sklearn.metrics import r2_score as _diagnostic_r2_score
                    best_result["expression"] = _selected_raw_expression or _selected_fit_expression
                    best_result["predictions"] = _selected_predictions
                    best_result["r2_score"] = float(_diagnostic_r2_score(_raw_y, _selected_predictions))
                    best_result["training_r2_role"] = "post_selection_diagnostic_only"
                    _predictor_handoff_audit["training_replay_r2"] = best_result["r2_score"]
                    _predictor_handoff_audit["training_replay_rmse"] = float(
                        np.sqrt(np.mean(np.square(_raw_y - _selected_predictions)))
                    )
                    best_result["training_predictor_handoff"] = _predictor_handoff_audit
                except Exception as _diagnostic_exc:
                    best_result["training_r2_diagnostic_error"] = (
                        f"{type(_diagnostic_exc).__name__}: {_diagnostic_exc}"[:300]
                    )
                    best_result["training_predictor_handoff"] = {
                        "status": "failed_closed",
                        "failure_stage": "selected_candidate_predictor_replay",
                        "error_type": type(_diagnostic_exc).__name__,
                        "error": best_result["training_r2_diagnostic_error"],
                        "candidate_id": best_result.get("candidate_id"),
                        "selected_candidate_formula_sha256": best_result.get(
                            "selected_candidate_formula_sha256"
                        ),
                    }
            elif _selected_raw_expression:
                # Compatibility path for pre-envelope results with no fit-space contract.
                try:
                    _selected_predictions = np.asarray(
                        self.symbolic_engine._predict_from_equation(
                            _selected_raw_expression, _raw_X, list(variable_names)
                        ), dtype=float,
                    ).reshape(-1)
                    if _selected_predictions.shape == _raw_y.shape and np.isfinite(_selected_predictions).all():
                        from sklearn.metrics import r2_score as _diagnostic_r2_score
                        best_result["predictions"] = _selected_predictions
                        best_result["r2_score"] = float(_diagnostic_r2_score(_raw_y, _selected_predictions))
                        best_result["training_r2_role"] = "post_selection_diagnostic_only"
                        best_result["training_predictor_handoff"] = {
                            "status": "legacy_raw_expression",
                            "training_replay_r2": best_result["r2_score"],
                        }
                except Exception as _diagnostic_exc:
                    best_result["training_r2_diagnostic_error"] = (
                        f"{type(_diagnostic_exc).__name__}: {_diagnostic_exc}"[:300]
                    )
            _selected_training_r2 = best_result.get("r2_score")
            best_r2 = (
                float(_selected_training_r2)
                if isinstance(_selected_training_r2, (int, float, np.integer, np.floating))
                and np.isfinite(_selected_training_r2)
                else -np.inf
            )
            best_result["discovery_report"] = self._last_discovery_report
            best_result["candidate_selection_policy"] = "training_only_physics_gated_pareto"

        if best_result:
            _acceptance_threshold = getattr(
                self, "_active_training_acceptance_threshold", None
            )
            if (
                _acceptance_threshold is not None
                and (
                    not np.isfinite(best_r2)
                    or best_r2 < _acceptance_threshold
                )
            ):
                # Fold-level candidate acceptance is not final predictor
                # acceptance. Keep candidate evidence, but make the report
                # provisional when the full-training replay fails its gate.
                _handoff_failure = best_result.get("training_predictor_handoff") or {}
                _replay_error = best_result.get("training_r2_diagnostic_error")
                _failure_stage = (
                    "selected_candidate_predictor_replay"
                    if _replay_error else "final_training_acceptance"
                )
                _failure_reason = (
                    str(_replay_error)
                    if _replay_error
                    else f"training R2={best_r2!r} below threshold={_acceptance_threshold!r}"
                )
                self._last_discovery_report = (
                    _mark_discovery_report_provisional_after_failure(
                        getattr(self, "_last_discovery_report", None),
                        failure_stage=_failure_stage,
                        failure_reason=_failure_reason,
                        threshold=_acceptance_threshold,
                        observed_r2=best_r2,
                    )
                )
                best_result["discovery_report"] = self._last_discovery_report
                if _replay_error:
                    raise ValueError(
                        "SELECTED_CANDIDATE_PREDICTOR_REPLAY_FAILED: "
                        f"{_replay_error}"
                    )
                raise ValueError(
                    "TRAINING_ACCEPTANCE_FAILED: selected V50.2 candidate "
                    f"training R2={best_r2:.6g} is below the required "
                    f"training-only acceptance threshold={_acceptance_threshold:.6g}"
                )
            if best_r2 >= 0.97:
                logger.info(
                    "[SUCCESS] Returning Pareto-selected candidate "
                    f"with R2={best_r2:.4f}."
                )
            else:
                logger.warning(
                    f"[PARTIAL] Returning best result with R2={best_r2:.4f}. "
                    "If R2 is very low, check that the right unary operators are enabled."
                )
            _physics_fallback_telemetry["selected"] = bool(
                best_result.get("discovery_engine") == "physics_aware"
            )
            _selection_report = (
                best_result.get("discovery_report")
                if isinstance(best_result.get("discovery_report"), dict)
                else self._last_discovery_report
            )
            _selected_candidate_id = (
                best_result.get("candidate_id")
                or best_result.get("selected_candidate_id")
                or (
                    _selection_report.get("selected_candidate_id")
                    if isinstance(_selection_report, dict) else None
                )
                or best_result.get("inner_candidate_id")
            )
            _candidate_selection_telemetry.update({
                "status": "selected",
                "candidate_count": max(
                    int(_candidate_selection_telemetry["candidate_count"]),
                    len(_candidate_attempts),
                    1,
                ),
                "rejected_candidate_count": sum(
                    not bool(record.eligible) for record, _ in _candidate_attempts
                ),
                "provider_unavailable_fallback_used": bool(
                    _candidate_selection_telemetry["provider_unavailable_fallback_used"]
                    or (
                        isinstance(best_result.get("discovery_report"), dict)
                        and best_result["discovery_report"].get("status")
                        == "llm_unavailable_fallback_used"
                    )
                ),
                "timed_out": bool(_discovery_timed_out),
                "selected_candidate_id": _selected_candidate_id,
                "selected_candidate_source": (
                    best_result.get("candidate_source")
                    or best_result.get("discovery_engine")
                ),
                "error": (
                    f"{type(last_attempt_error).__name__}: {last_attempt_error}"[:500]
                    if last_attempt_error is not None else None
                ),
            })
            self._last_candidate_selection_telemetry = dict(_candidate_selection_telemetry)
            best_result["candidate_selection_telemetry"] = dict(_candidate_selection_telemetry)
            best_result["physics_fallback_telemetry"] = dict(_physics_fallback_telemetry)
            best_result["timed_out"] = bool(_discovery_timed_out)
            _attach_selected_route_provenance(
                best_result,
                _candidate_attempts,
                getattr(self, "_llm_attempt_info", None),
                getattr(self, "llm_mode", None),
            )
            best_result["selected_candidate_id"] = _selected_candidate_id
            best_result["selected_predictor_identity"] = hashlib.sha256(
                str(best_result.get("expression") or "").encode("utf-8")
            ).hexdigest()
            return best_result
        else:
            _candidate_selection_telemetry.update({
                "status": (
                    "timed_out" if _discovery_timed_out
                    else "rejected" if _candidate_attempts
                    and any(not bool(record.eligible) for record, _ in _candidate_attempts)
                    else "provider_unavailable" if _candidate_selection_telemetry["provider_unavailable"]
                    else "exception"
                ),
                "candidate_count": max(
                    int(_candidate_selection_telemetry["candidate_count"]),
                    len(_candidate_attempts),
                ),
                "rejected_candidate_count": sum(
                    not bool(record.eligible) for record, _ in _candidate_attempts
                ),
                "timed_out": bool(_discovery_timed_out),
                "error": (
                    f"{type(last_attempt_error).__name__}: {last_attempt_error}"[:500]
                    if last_attempt_error is not None else "no eligible discovery candidate"
                ),
            })
            self._last_candidate_selection_telemetry = dict(_candidate_selection_telemetry)
            raise ValueError(
                f"All {self.max_retries} discovery attempts failed"
                + (f": {last_attempt_error}" if last_attempt_error else "")
                + f"\n  Domain detected: '{getattr(self, 'domain', 'general')}'."
            ) from last_attempt_error

    @staticmethod
    def _normalise_expression(expression_str: str) -> str:
        """Replace PySR custom operator names — PROD-3: uses pre-compiled patterns.

        Issue-3 fix (v5.3): aggressive SymPy simplification is removed from
        the evaluation path.  simplify() can change mathematical domains
        (e.g. sqrt(x**2) → Abs(x), log(exp(x)) → x under specific assumptions)
        which alters the physical meaning of discovered expressions.
        Simplification is now reserved for _display_expression() only.
        """
        result = expression_str
        result = result.replace("^", "**")
        for pat, numpy_name in HybridDiscoverySystem._PYSR_OP_PATTERNS.values():
            result = pat.sub(numpy_name, result)
        return result

    @staticmethod
    def _display_expression(expression_str: str) -> str:
        """Return a human-readable simplified form of an expression (display-only).

        Uses SymPy simplification but is NEVER called during RMSE computation
        or validation — only for printing/logging.  Issue-3 fix (v5.3).
        """
        normalised = HybridDiscoverySystem._normalise_expression(expression_str)
        try:
            import sympy as _sp
            _free = _sp.sympify(normalised).free_symbols
            _assumptions = {str(s): _sp.Symbol(str(s), real=True, positive=False)
                            for s in _free}
            _sym = _sp.sympify(normalised, locals=_assumptions)
            _simp = str(_sp.simplify(_sym))
            return _simp if len(_simp) < len(normalised) else normalised
        except Exception:
            return normalised

    def _safe_validate(
        self,
        expression_str: str,
        variable_definitions: dict[str, str],
        variable_units: dict[str, str],
        test_data: dict[str, np.ndarray],
    ) -> dict[str, Any]:
        """Safe validation (unchanged from v4.1-PROD)."""
        normalised = self._normalise_expression(expression_str)
        if normalised != expression_str:
            logger.info(
                f"[NORMALISE] Expression rewritten for validator: "
                f"'{expression_str}' → '{normalised}'"
            )
        try:
            return self.validator.validate_complete(
                expression_str=normalised,
                variable_definitions=variable_definitions,
                variable_units=variable_units,
                test_data=test_data,
            )
        except Exception as e:
            logger.warning(f"[WARNING] Validation error: {str(e)[:100]}")
            return {
                "valid": False,
                "total_score": 60.0,
                "layer_scores": {
                    "symbolic": 100.0,
                    "dimensional": 20.0,
                    "domain": 60.0,
                    "numerical": 100.0,
                },
                "errors": [f"Validation error: {str(e)[:200]}"],
                "warnings": ["Validation failed - likely unit system issue"],
                "validation_exception": True,
            }

    # ------------------------------------------------------------------
    # Complete discovery workflow
    # ------------------------------------------------------------------
    def discover_validate_interpret(
        self,
        X: np.ndarray,
        y: np.ndarray,
        variable_names: list[str],
        variable_descriptions: dict[str, str],
        variable_units: dict[str, str],
        description: str | None = None,
        equation_name: str | None = None,
        validate_first: bool = True,
        show_formatted: bool = True,
        use_llm: bool = False,          # FIX-3: now actually read and respected
        min_validation_score: float = 85.0,
    ) -> dict[str, Any]:
        """
        Complete discovery workflow v5.1.

        FIX-3: use_llm is now respected.  If True and the instance was
        initialised with use_llm=False (pure-PySR engine), a warning is
        logged and the call proceeds with pure PySR.  The recommended
        pattern is to set use_llm at __init__ time; the parameter here
        acts as a per-call override guard only.
        """
        # FIX-3: Per-call use_llm guard.
        _effective_llm = use_llm or self.use_llm
        if use_llm and self.llm_mode == "none":
            logger.warning(
                "[LLM] use_llm=True passed to discover_validate_interpret() but "
                "the engine was initialised in pure-PySR mode (either use_llm=False "
                "at __init__ or no API key was found).  Running pure PySR.  "
                "Reinitialise with use_llm=True to enable LLM guidance."
            )

        print(f"\n{'=' * 70}")
        print("DISCOVERY WORKFLOW v5.1")
        print(f"{'=' * 70}")
        print(f"Description: {description or 'Unnamed'}")
        print(f"Domain: {self.domain.upper()}")
        print(f"Samples: {len(X)}")
        print(f"Variables: {variable_names}")
        print(f"LLM mode: {self.llm_mode}")
        if equation_name:
            print(f"Equation hint: {equation_name}")
        print(f"{'=' * 70}")

        print("\n[DISCOVER] Running symbolic regression...")
        try:
            self._llm_attempt_modes = []   # llm modes seen in ANY attempt of this discover()
            self._llm_attempt_info = []    # per-attempt LLM audit trail
            discovery_result = self._discover_with_retry(
                X, y, variable_names, variable_descriptions, variable_units,
                equation_name=equation_name,
            )
            self.stats["discoveries"] += 1

            # PATCH-3: Warm-start Phase 2.
            # If Phase 1 did not reach the quality threshold, extract structural
            # constraints from the best expression and re-run PySR with a tighter
            # search space.  No Julia fork required — constraints are passed as
            # standard PySR kwargs via pysr_kwargs.update(kwargs) (line 1203 of
            # symbolic_engine.py).
            _WS_THRESHOLD = -1.0   # PIN-3: disabled (set to R2_STANDARD to re-enable)
            _p1_r2_raw = discovery_result.get("r2_score")
            _p1_r2 = _finite_numeric_score(_p1_r2_raw)
            if _p1_r2 is None:
                discovery_result["r2_score_validation"] = {
                    "status": "failed",
                    "reason": "missing_or_non_finite_r2",
                    "observed_value": repr(_p1_r2_raw),
                }
                logger.warning(
                    "[DISCOVERY] R² is missing or non-finite; warm-start comparison "
                    "is skipped and the result cannot be accepted."
                )
            else:
                discovery_result["r2_score_validation"] = {
                    "status": "passed", "score": _p1_r2
                }
            _p1_expr = discovery_result.get("expression", "")

            if (
                _p1_r2 is not None
                and _p1_r2 < _WS_THRESHOLD
                and _p1_expr
                and _p1_expr not in ("DISCOVERY_FAILED", "NO_VALID_EQUATIONS", "VALIDATION_FAILED")
                and hasattr(self.symbolic_engine, "_extract_operators_from_equation")
            ):
                logger.info(
                    f"\n[WARM-START] Phase 1 R²={_p1_r2:.4f} < {_WS_THRESHOLD}. "
                    "Running constrained Phase 2..."
                )
                _orig_binary  = list(self.symbolic_engine.config.binary_operators)
                _orig_unary   = list(self.symbolic_engine.config.unary_operators)
                _orig_maxsize = self.symbolic_engine.config.maxsize

                try:
                    import copy as _copy
                    _ws_constraints = self.symbolic_engine._extract_operators_from_equation(
                        _p1_expr
                    )
                    # Issue-6 fix (v5.3): apply constraints to a deep-copied config
                    # so concurrent discover() calls cannot interfere with each other.
                    _ws_config = _copy.deepcopy(self.symbolic_engine.config)
                    if _ws_constraints.get("binary_operators"):
                        _ws_config.binary_operators = _ws_constraints["binary_operators"]
                    if _ws_constraints.get("unary_operators"):
                        _ws_config.unary_operators = _ws_constraints["unary_operators"]
                    if _ws_constraints.get("maxsize"):
                        _ws_config.maxsize = _ws_constraints["maxsize"]

                    logger.info(f"   [WARM-START] Constraints: {_ws_constraints}")

                    # Temporarily swap config on the engine, run Phase 2, restore.
                    _saved_config = self.symbolic_engine.config
                    self.symbolic_engine.config = _ws_config
                    try:
                        _p2_result = self._discover_with_retry(
                            X, y, variable_names, variable_descriptions, variable_units,
                            equation_name=equation_name,
                        )
                    finally:
                        # Always restore — even if _discover_with_retry raises.
                        self.symbolic_engine.config = _saved_config

                    _p2_r2_raw = _p2_result.get("r2_score")
                    _p2_r2 = _finite_numeric_score(_p2_r2_raw)
                    _p2_display = f"{_p2_r2:.4f}" if _p2_r2 is not None else "unavailable"
                    logger.info(
                        f"   [WARM-START] Phase 2 R²={_p2_display} vs Phase 1 R²={_p1_r2:.4f}"
                    )

                    if _p2_r2 is not None and _p2_r2 > _p1_r2:
                        logger.info("   [WARM-START] Phase 2 is better — adopting result.")
                        _p2_result["warm_start_phase"] = 2
                        _p2_result["phase1_r2"] = _p1_r2
                        discovery_result = _p2_result
                    else:
                        logger.info("   [WARM-START] Phase 1 still best — keeping.")
                        discovery_result["warm_start_phase"] = 1

                except Exception as _ws_err:
                    logger.warning(f"   [WARM-START] Phase 2 failed ({_ws_err}) — keeping Phase 1.")
                    # Config is already restored by the inner try/finally above.

            _budget_runtime = getattr(self, "_active_budget_runtime", None)
            if _budget_runtime is not None:
                discovery_result["discovery_budget"] = _budget_runtime.to_dict()

            engine = discovery_result.get("discovery_engine", "unknown")
            llm_info = discovery_result.get("llm_mode", "")
            print("\n[OK] Discovery complete")
            print(f"   Expression: {discovery_result['expression']}")
            _display_r2 = _finite_numeric_score(discovery_result.get("r2_score"))
            print(
                f"   R2 Score: {_display_r2:.4f}"
                if _display_r2 is not None
                else "   R2 Score: unavailable (missing or non-finite)"
            )
            print(f"   Engine: {engine}")
            if llm_info:
                print(f"   LLM mode used: {llm_info}")
            if "attempt" in discovery_result:
                print(f"   Attempt: {discovery_result['attempt']}/{self.max_retries}")
            if discovery_result.get("auto_configuration", {}).get("used"):
                auto_cfg = discovery_result["auto_configuration"]["config"]
                print(f"   Auto-config: {auto_cfg.get('reason', 'N/A')}")
                self.stats["auto_configs"] += 1

        except Exception as e:
            import traceback as _tb_mod
            _tb_str = _tb_mod.format_exc()
            logger.error(f"Discovery failed: {e}")
            logger.error(_tb_str)
            return {
                "error": "discovery_failed",
                "message": str(e),
                "traceback": _tb_str,
                # Keep a fail-closed scientific report observable when candidate
                # validation/Pareto selection rejects every candidate.
                "discovery_report": getattr(self, "_last_discovery_report", None),
                "candidate_selection_telemetry": getattr(
                    self, "_last_candidate_selection_telemetry", None
                ),
                "training_only_search_selection": getattr(
                    self, "_training_only_search_selection", None
                ),
                "discovery_budget": (
                    self._active_budget_runtime.to_dict()
                    if getattr(self, "_active_budget_runtime", None) is not None
                    else None
                ),
            }

        print("\n[VALIDATE] Checking expression quality...")
        test_data = {name: X[:, i] for i, name in enumerate(variable_names)}
        validation_result = self._safe_validate(
            expression_str=discovery_result["expression"],
            variable_definitions=variable_descriptions,
            variable_units=variable_units,
            test_data=test_data,
        )
        self.stats["validations"] += 1

        print("[OK] Validation complete")
        print(f"   Score: {validation_result['total_score']:.1f}/100")
        if validation_result.get("validation_exception"):
            print("   [WARNING] Validation had errors (likely unit system)")

        if discovery_result.get("collapsed_constants"):
            validation_result.setdefault("warnings", []).append(
                f"Collapsed constants detected: {discovery_result['collapsed_constants']}"
            )

        validation_score = validation_result["total_score"]
        r2_score = _finite_numeric_score(discovery_result.get("r2_score"))
        r2_validation = discovery_result.get("r2_score_validation")
        if r2_score is None:
            r2_validation = {
                "status": "failed",
                "reason": "missing_or_non_finite_r2",
                "observed_value": repr(discovery_result.get("r2_score")),
            }
        else:
            r2_validation = {"status": "passed", "score": r2_score}
        validation_result["fit_metric_validation"] = r2_validation

        accepted = False
        accept_reason = None
        if r2_score is None:
            accept_reason = "missing_or_non_finite_r2"
        elif self.discovery_mode == DiscoveryMode.STRICT:
            accepted = validation_score >= min_validation_score
        elif self.discovery_mode == DiscoveryMode.CALIBRATED:
            accepted = r2_score >= R2_STANDARD and validation_score >= 30.0
            if accepted:
                accept_reason = "Calibrated physics acceptance (constants absorbed)"

        complete_result = {
            "timestamp": datetime.now().isoformat(),
            "description": description,
            "domain": self.domain,
            "discovery": discovery_result,
            "validation": validation_result,
            "acceptance": {
                "accepted": accepted,
                "mode": self.discovery_mode.value,
                "reason": accept_reason,
            },
            "metadata": {
                "n_samples": len(X),
                "n_features": X.shape[1],
                "variable_names": variable_names,
                "discovery_engine": discovery_result.get("discovery_engine"),
                "llm_mode": self.llm_mode,
                "equation_name": equation_name,
                "version": "5.4",
            },
        }

        self.results.append(complete_result)

        print(f"\n{'=' * 70}")
        print("[OK] WORKFLOW COMPLETE")
        print(f"{'=' * 70}\n")

        return complete_result

    # ------------------------------------------------------------------
    # discover() thin adapter — FIX-6: propagates use_llm from metadata
    # ------------------------------------------------------------------
    def discover(
        self,
        X: np.ndarray,
        y: np.ndarray,
        var_names: list[str],
        description: str = "",
        metadata: dict | None = None,
        verbose: bool = False,
    ) -> dict[str, Any]:
        """
        Thin adapter for benchmark runners.

        FIX-6: metadata may now contain use_llm (bool) and llm_mode (str)
        to override the instance defaults per-call.  This lets benchmark
        runners toggle LLM guidance equation-by-equation without
        reinstantiating the system.
        """
        metadata = metadata or {}

        _problem = metadata.get("discovery_problem")
        if _problem is not None and not isinstance(_problem, DiscoveryProblem):
            raise TypeError(
                "metadata['discovery_problem'] must be a DiscoveryProblem instance; "
                "construct it explicitly so units, domains, and constraints are typed."
            )
        # Reset per-call scientific and training-only selection state so no
        # equation's validation result or contract can leak into the next call.
        self._active_discovery_problem = _problem
        self._active_budget_runtime = None
        if _problem is not None:
            from hypatiax.tools.symbolic.discovery_budget_runtime import DiscoveryBudgetRuntime
            self._active_budget_runtime = DiscoveryBudgetRuntime(
                _problem.budget, configured_search_attempts=self.max_retries
            )
        _llm_runtime_engine = getattr(self.symbolic_engine, "llm_engine", None)
        if _llm_runtime_engine is not None:
            _llm_runtime_engine.budget_runtime = self._active_budget_runtime
        self._training_only_search_selection = None
        _acceptance_threshold = metadata.get("training_acceptance_threshold")
        self._active_training_acceptance_threshold = None
        if _acceptance_threshold is not None:
            if (
                isinstance(_acceptance_threshold, bool)
                or not isinstance(_acceptance_threshold, (int, float, np.integer, np.floating))
                or not np.isfinite(float(_acceptance_threshold))
                or not 0.0 <= float(_acceptance_threshold) <= 1.0
            ):
                raise ValueError(
                    "metadata['training_acceptance_threshold'] must be a finite number in [0, 1]"
                )
            self._active_training_acceptance_threshold = float(_acceptance_threshold)

        _validation_settings = metadata.get("training_only_search_validation")
        self._active_training_validation_settings = _validation_settings or None
        self._active_training_validation_seed = int(
            metadata.get(
                "random_seed",
                _problem.budget.seed if _problem is not None
                else os.environ.get("HYPATIAX_ENGINE_SEED", "42"),
            )
        )
        self._last_discovery_report = None
        if _validation_settings and not (
            self._active_budget_runtime is not None
            and self._active_budget_runtime.expired()
        ):
            if not isinstance(_validation_settings, dict):
                raise TypeError(
                    "metadata['training_only_search_validation'] must be a dict"
                )
            if not bool(_validation_settings.get("select_search_configuration", True)):
                # Keep the caller-declared base search configuration and still
                # activate candidate-level training-fold validation/Pareto
                # selection. This avoids an additional PySR configuration sweep.
                self._training_only_search_selection = {
                    "status": "configured_default",
                    "selected_strategy": "configured_default",
                    "selection_scope": "training_region_only",
                    "selection_method": "experiment_declared_base_config",
                    "far_test_data_used": False,
                }
                self._selected_training_search_strategy = "configured_default"
                self._selected_training_search_parsimony = (
                    self.symbolic_engine.config.parsimony
                )
            else:
                from hypatiax.tools.symbolic.hybrid_fold_search import (
                    select_hybrid_search_configuration,
                )
                _selection_seed = self._active_training_validation_seed
                try:
                    _selection, _parsimony_options = select_hybrid_search_configuration(
                        X,
                        y,
                        variable_names=var_names,
                        equation_name=str(metadata.get("equation_name", description or "unknown")),
                        domain=str(metadata.get("domain") or self.domain),
                        base_config=self.symbolic_engine.config,
                        seed=_selection_seed,
                        n_splits=int(_validation_settings.get("n_splits", 2)),
                        validation_fraction=float(
                            _validation_settings.get("validation_fraction", 0.2)
                        ),
                        fold_iterations=int(_validation_settings.get("fold_iterations", 20)),
                        fold_timeout_seconds=int(
                            _validation_settings.get("fold_timeout_seconds", 20)
                        ),
                        allow_pow=metadata.get("allow_pow"),
                        max_mean_normalized_rmse=_validation_settings.get(
                            "max_mean_normalized_rmse"
                        ),
                        budget_runtime=self._active_budget_runtime,
                        fold_strategy=str(
                            _validation_settings.get("fold_strategy", "repeated_random")
                        ),
                    )
                    self._training_only_search_selection = _selection.to_dict()
                    if _selection.status != "selected" or not _selection.selected_strategy:
                        _failure_report = _build_training_search_failure_report(
                            self._training_only_search_selection,
                            discovery_problem=getattr(self, "_active_discovery_problem", None),
                        )
                        self._last_discovery_report = _failure_report
                        return {
                            "success": False,
                            "error": "NO_CREDIBLE_CANDIDATE",
                            "discovery_report": _failure_report,
                            "message": (
                                "No PySR search configuration met the training-only "
                                "fold-validation requirements; full-training discovery "
                                "was not run."
                            ),
                            "training_only_search_selection": self._training_only_search_selection,
                            "discovery_budget": (
                                self._active_budget_runtime.to_dict()
                                if self._active_budget_runtime is not None else None
                            ),
                        }
                    self._selected_training_search_strategy = _selection.selected_strategy
                    self._selected_training_search_parsimony = _parsimony_options[
                        _selection.selected_strategy
                    ]
                    logger.info(
                        "[TRAINING-VALIDATION] selected strategy=%s parsimony=%s",
                        self._selected_training_search_strategy,
                        self._selected_training_search_parsimony,
                    )
                except Exception as _selection_error:
                    self._training_only_search_selection = {
                        "status": "NO_CREDIBLE_CANDIDATE",
                        "selected_strategy": None,
                        "selection_scope": "training_region_only",
                        "error": f"{type(_selection_error).__name__}: {_selection_error}"[:400],
                        "far_test_data_used": False,
                    }
                    _failure_report = _build_training_search_failure_report(
                        self._training_only_search_selection,
                        discovery_problem=getattr(self, "_active_discovery_problem", None),
                    )
                    self._last_discovery_report = _failure_report
                    return {
                        "success": False,
                        "error": "NO_CREDIBLE_CANDIDATE",
                        "discovery_report": _failure_report,
                        "message": "Training-only search configuration validation failed closed.",
                        "training_only_search_selection": self._training_only_search_selection,
                        "discovery_budget": (
                            self._active_budget_runtime.to_dict()
                            if self._active_budget_runtime is not None else None
                        ),
                    }

        _noise_level = metadata.get("noise_level", None)
        self._current_noise_level = _noise_level

        # PROD-7: domain fast-path (unchanged)
        _domain_from_meta = metadata.get("domain", "")
        if _domain_from_meta and _domain_from_meta != self.domain:
            logger.info(
                f"[DOMAIN-FIX] Updating domain: '{self.domain}' → '{_domain_from_meta}'"
            )
            self.domain = _domain_from_meta
            self.symbolic_engine.domain = _domain_from_meta

        # FIX-6: per-call LLM override from metadata
        _meta_use_llm = metadata.get("use_llm", self.use_llm)

        variable_descriptions = metadata.get(
            "variable_descriptions", {v: v for v in var_names}
        )
        variable_units = metadata.get("variable_units", {v: "" for v in var_names})
        equation_name = metadata.get("equation_name", description or "unknown")

        # FIX-D: extreme-scale log-transform.
        # When any feature spans >6 orders of magnitude PySR collapses to a
        # constant (e.g. gravitational force: 1e-9 kg masses, 1e22 N force).
        # Apply signed log10 per feature and flag the result so callers know
        # the returned expression is in log-space.
        _X_orig = X
        _y_orig = y
        _log_scaled = False
        _x_log_flags: list[bool] = [False] * X.shape[1]   # FIX-C4: exact per-column record
        _y_log_flag = False                               # FIX-C4: was y itself log-scaled?
        _LOG_THRESHOLD = 4  # log10 OOM (v5.2: was 6, too strict for gravity/EM)
        _ABS_MAG_THRESHOLD = 1e5  # trigger if X column median abs > this

        try:
            X, y, _x_log_flags, _y_log_flag, _log_scaled = apply_extreme_scale_preprocessing(
                X,
                y,
                preserve_original_variable_space=not _should_apply_extreme_log_transform(_problem),
                log_threshold=_LOG_THRESHOLD,
                abs_mag_threshold=_ABS_MAG_THRESHOLD,
            )
            if not _should_apply_extreme_log_transform(_problem):
                logger.info(
                    "[FIX-D] Signed-log preprocessing skipped: the active "
                    "DiscoveryProblem requires original-space physical structure"
                )
            elif _log_scaled:
                logger.info("[FIX-D] Extreme-scale log transform applied")
        except Exception as _fd_err:
            logger.warning(f"[FIX-D] Scale detection failed ({_fd_err}) — using raw data")
            X, y = _X_orig, _y_orig
            _log_scaled = False
            _x_log_flags = [False] * _X_orig.shape[1]
            _y_log_flag = False

        # Reciprocal-temperature search is defined in raw linear T, not in
        # signed-log(T). Preserve that source column for the opt-in Arrhenius profile.
        if (
            os.environ.get("HYPATIAX_ARRHENIUS_RECIPROCAL_FEATURE") == "1"
            and str(equation_name).strip().lower() == "arrhenius"
            and list(var_names).count("T") == 1
        ):
            _temperature_index = list(var_names).index("T")
            X = np.asarray(X, dtype=float).copy()
            X[:, _temperature_index] = np.asarray(_X_orig, dtype=float)[:, _temperature_index]
            _x_log_flags[_temperature_index] = False

        # Store originals so FIX-A can compute RMSE in original (unscaled) units.
        self._discover_X_orig = _X_orig
        self._discover_y_orig = _y_orig
        self._discover_scale_log = _log_scaled
        self._discover_x_log_flags = _x_log_flags
        self._discover_y_log = _y_log_flag

        # FIX-POW: enable "pow" only when every feature value is non-negative
        # (evaluated on post-scaled X so log-transform is already factored in).
        # Negative bases cause Julia DomainError with fractional exponents.
        # Callers can override via metadata: metadata={"allow_pow": True/False}.
        _allow_pow = metadata.get(
            "allow_pow",
            bool(np.isfinite(X).all() and float(np.min(X)) >= 0.0),
        )
        _orig_binary_ops = list(self.symbolic_engine.config.binary_operators)
        if _allow_pow and "pow" not in _orig_binary_ops:
            self.symbolic_engine.config.binary_operators = _orig_binary_ops + ["pow"]
            logger.info(
                "[FIX-POW] X is non-negative — adding 'pow' to binary_operators "
                "(was: %s)", _orig_binary_ops,
            )
        elif not _allow_pow and "pow" in _orig_binary_ops:
            self.symbolic_engine.config.binary_operators = [
                op for op in _orig_binary_ops if op != "pow"
            ]
            logger.info(
                "[FIX-POW] X has negative values — removing 'pow' from binary_operators "
                "(was: %s)", _orig_binary_ops,
            )

        _fixd_ctx = None
        if _log_scaled:
            try:
                # Sign-aware mapping (see _llm_to_fit_space) handles negative
                # values (noisy targets), so only non-finite data is unsafe.
                _fd_safe = bool(np.isfinite(_X_orig).all() and np.isfinite(_y_orig).all())
            except Exception:
                _fd_safe = False
            _fixd_ctx = {"safe": _fd_safe, "x_log_flags": list(_x_log_flags), "y_log": bool(_y_log_flag)}
        # Always assigned so a stale context can never leak into the next call.
        self.symbolic_engine._fixd_ctx = _fixd_ctx

        try:
            _original_parsimony = self.symbolic_engine.config.parsimony
            try:
                if self._training_only_search_selection is not None:
                    self.symbolic_engine.config.parsimony = (
                        self._selected_training_search_parsimony
                    )
                full_result = self.discover_validate_interpret(
                    X=X,
                    y=y,
                    variable_names=var_names,
                    variable_descriptions=variable_descriptions,
                    variable_units=variable_units,
                    description=description,
                    equation_name=equation_name,
                    show_formatted=verbose,
                    use_llm=_meta_use_llm,
                )
                if self._training_only_search_selection is not None:
                    full_result.setdefault("metadata", {})[
                        "training_only_search_selection"
                    ] = self._training_only_search_selection
                    full_result["metadata"]["selected_search_strategy"] = (
                        self._selected_training_search_strategy
                    )
                if self._last_discovery_report is not None:
                    full_result.setdefault("metadata", {})[
                        "discovery_report"
                    ] = self._last_discovery_report
            finally:
                self.symbolic_engine.config.parsimony = _original_parsimony

            # FIX-POW: restore original binary_operators regardless of result
            self.symbolic_engine.config.binary_operators = _orig_binary_ops

            if "error" in full_result and full_result["error"] == "discovery_failed":
                raise RuntimeError(full_result.get("message", "Discovery failed"))

            discovery = full_result.get("discovery", {})
            validation = full_result.get("validation", {})
            r2 = float(discovery.get("r2_score", 0.0))

            formula = discovery.get("expression", "N/A")

            # A published formula can already be in original units: an
            # identity-raw candidate, or the candidate gate's reconstruction,
            # which embeds the X and y log transforms. Drop the outer record so
            # neither the RMSE below nor the caller's predictor applies it twice.
            # Without fit state the gate passes the fit-space text through.
            _formula_is_raw = bool(discovery.get("identity_raw_space")) or bool(
                discovery.get("fit_transform_state")
                and formula == discovery.get("raw_candidate_expression")
            )
            if _formula_is_raw:
                self._discover_x_log_flags = [False] * _X_orig.shape[1]
                self._discover_y_log = False
                X = _X_orig

            # FIX-A v5.3: robust RMSE computation.
            # Changes vs v5.2:
            #   1. eval() → sympy.lambdify()  (Issue 2 / security)
            #   2. inverse log-transform added when scale_log=True  (Issue 1)
            #   3. inf → nan fallback  (nan = not computable; inf ≠ infinitely bad fit)
            #   4. scalar predictions broadcast to vector
            #   5. finite-mask validates both y_pred and y_orig before sqrt
            #   6. failure cause logged at WARNING level
            #
            # FIX-NAN v5.4 (additional fixes):
            #   RC-1  When _last_X_aug is absent, fall back to the SCALED X (not
            #         the original unscaled X).  The formula was fitted on the
            #         scaled data, so evaluating it on raw original magnitudes
            #         produces garbage / overflow → NaN.
            #   RC-2  Inverse log-transform clips the exponent to ≤308 before
            #         np.power(10, …) to avoid float64 overflow → inf → NaN.
            #   RC-3  _overflow_count is now measured on the raw prediction
            #         BEFORE inf→NaN replacement, so the diagnostic is accurate.
            #   RC-4  NRMSE (normalised by std(y_true)) computed and returned.
            #   RC-5  Length-mismatch guard: if _X_aug row count ≠ _y_for_rmse
            #         length (stale _last_X_aug from a prior call), fall back to
            #         the current scaled X so evaluation never silently truncates.
            rmse  = None  # audit-M3: was float('nan')
            nrmse = float("nan")
            _X_for_rmse = getattr(self, "_discover_X_orig", X)
            _y_for_rmse = getattr(self, "_discover_y_orig", y)
            _scale_log  = getattr(self, "_discover_scale_log", False)
            # RC-1: the formula was fitted on *scaled* X (when _scale_log=True).
            # Use scaled X as the safe fallback; only use original if we can
            # confirm the engine stored the augmented matrix for this call.
            _X_scaled_for_rmse = X   # post-transform X (may equal _X_for_rmse when no log)
            if formula and formula not in (
                "DISCOVERY_FAILED", "NO_VALID_EQUATIONS", "VALIDATION_FAILED", "N/A"
            ):
                try:
                    import sympy as _sp
                    # FIX (2026-07-27): use the numeric-safe normaliser here,
                    # not _normalise_expression -- see _TRIG_NUMERIC_FUNCS
                    # comment above. This keeps safe_asin/asin_of_sin/etc as
                    # literal function names so lambdify's modules override
                    # (below) can give them correct clip/compose semantics,
                    # instead of _normalise_expression silently aliasing them
                    # to domain-unsafe bare arcsin/arccos/arctan.
                    # The engine prefixes a display-only "[X-normalised: ...]"
                    # label when it divided input columns by a scale. Parse the
                    # equation only; the result keeps the labelled string.
                    _math_formula, _label_scales = _split_x_normalised_label(formula)
                    _norm_expr = self._normalise_expression_numeric(_math_formula)
                    _safe_names = discovery.get("variable_names", var_names)

                    # RC-1 / RC-5: prefer engine's augmented matrix; validate row count
                    # The cached fit matrix may be log-scaled: skip it for
                    # an original-units formula.
                    _X_aug   = None if _formula_is_raw else getattr(self.symbolic_engine, "_last_X_aug", None)
                    _aug_nms = getattr(self.symbolic_engine, "_last_aug_names", None)
                    if (
                        _X_aug is None
                        or _X_aug.shape[0] != len(_y_for_rmse)   # RC-5: stale matrix guard
                    ):
                        # Fall back to the current (possibly log-scaled) X.
                        # For a log-scaled run this is the scaled matrix, which is
                        # correct because the formula was fitted in that space.
                        _X_aug   = _X_scaled_for_rmse
                        _aug_nms = list(var_names)
                        # The cached fit matrix is already scaled; this one is
                        # not, so apply the scales the equation was fitted with.
                        if _label_scales:
                            _X_aug = np.array(_X_aug, dtype=float)
                            for _i, _nm in enumerate(_safe_names[:_X_aug.shape[1]]):
                                _X_aug[:, _i] /= _label_scales.get(_nm, 1.0)

                    # Build variable → column mapping
                    _vars_dict: dict[str, np.ndarray] = {}
                    for _i, _nm in enumerate(var_names):
                        if _i < _X_aug.shape[1]:
                            _vars_dict[_nm] = _X_aug[:, _i]
                    for _i, _nm in enumerate(_safe_names):
                        if _i < _X_aug.shape[1] and _nm not in _vars_dict:
                            _vars_dict[_nm] = _X_aug[:, _i]
                    for _i, _nm in enumerate(_aug_nms):
                        if _i < _X_aug.shape[1] and _nm not in _vars_dict:
                            _vars_dict[_nm] = _X_aug[:, _i]

                    # sympy.lambdify — safer than eval(), caches well for repeated calls
                    _expr_sym = _sp.sympify(_norm_expr)
                    from hypatiax.core.constants import PHYSICAL_CONSTANTS as _PC
                    _expr_sym = _expr_sym.subs({_sp.Symbol(_k): _v for _k, _v in _PC.items() if _k not in _vars_dict})
                    from hypatiax.core.constants import PHYSICAL_CONSTANTS as _PC
                    _expr_sym = _expr_sym.subs({_sp.Symbol(_k): _v for _k, _v in _PC.items()
                                                if _k not in _vars_dict})
                    _ordered_syms = [_sp.Symbol(k) for k in _vars_dict]

                    # FIX-B v5.5 (§10.7 investigation, Bug #2): when the RC-5
                    # stale-matrix guard above fires, _aug_nms is replaced with
                    # plain `var_names`, dropping any engineered/derived feature
                    # names (e.g. ratio_A_HA) that the *fitted formula* may still
                    # reference. Previously this left those symbols unbound in
                    # `_expr_sym`; lambdify would compile a function that, when
                    # evaluated, returned a raw sympy object (Symbol/Pow/Mul)
                    # instead of a float wherever that symbol appeared, and the
                    # first numpy ufunc applied to it (log/exp/sqrt/...) raised
                    # a TypeError ("... has no callable <fn> method"), silently
                    # leaving rmse/nrmse as NaN with no real diagnostic.
                    #
                    # Detect this case explicitly and fail loudly with the
                    # actual missing variable name(s), rather than crashing
                    # inside the numpy evaluation a few lines down.
                    _unbound = _expr_sym.free_symbols - set(_ordered_syms)
                    if _unbound:
                        raise ValueError(
                            f"Formula references {sorted(str(s) for s in _unbound)} "
                            f"which are not present in _vars_dict (likely engineered/"
                            f"ratio features dropped by the RC-5 stale-matrix fallback "
                            f"at line ~1223-1224). Cannot evaluate RMSE for this formula."
                        )

                    _func = _sp.lambdify(
                        _ordered_syms,
                        _expr_sym,
                        modules=[HybridDiscoverySystem._TRIG_NUMERIC_FUNCS, "numpy"],
                    )
                    _y_pred = _func(*[_vars_dict[k] for k in _vars_dict])
                    _y_pred = np.asarray(_y_pred, dtype=np.float64)

                    # Broadcast scalar prediction to vector
                    if _y_pred.ndim == 0:
                        _y_pred = np.full(len(_y_for_rmse), float(_y_pred))

                    # Issue 1 / RC-2: inverse log-transform predictions back to
                    # original units when the engine operated in log-space.
                    # Clip the exponent to float64-safe range (≤308) BEFORE
                    # np.power to prevent overflow → inf → dropped → NaN RMSE.
                    # FIX-C4: invert ONLY when y itself was log-scaled.  The old
                    # `if _scale_log:` also fired when only X columns were
                    # scaled, corrupting predictions that were already in raw
                    # y units.
                    if getattr(self, "_discover_y_log", _scale_log):
                        _exp_safe = np.clip(np.abs(_y_pred), 0.0, 308.0)
                        _y_pred = np.sign(_y_pred) * (np.power(10.0, _exp_safe) - 1.0)

                    # ------------------------------------------------------------------
                    # FIX-NAN v5.4: overflow-safe RMSE + NRMSE
                    # ------------------------------------------------------------------

                    # RC-3: count non-finite predictions BEFORE replacing them with nan,
                    # so the warning reflects the true number of overflowed values.
                    _overflow_count = int(np.sum(~np.isfinite(_y_pred)))
                    if _overflow_count > 0:
                        logger.warning(
                            f"[RMSE] {_overflow_count} non-finite "
                            "predictions excluded from RMSE / NRMSE"
                        )

                    # Replace inf / -inf → nan so nanmean ignores them
                    _y_pred = np.where(np.isfinite(_y_pred), _y_pred, np.nan)

                    _y_true = np.asarray(_y_for_rmse, dtype=np.float64)
                    _y_true = np.where(np.isfinite(_y_true), _y_true, np.nan)

                    with np.errstate(over="ignore", invalid="ignore"):
                        _residuals = _y_true - _y_pred

                    _valid = np.isfinite(_residuals)

                    if _valid.sum() >= 2:
                        # Prevent catastrophic overflow in squaring step
                        _residuals_valid = np.clip(_residuals[_valid], -1e150, 1e150)

                        with np.errstate(over="ignore", invalid="ignore"):
                            _sq = _residuals_valid ** 2

                        _sq = np.where(np.isfinite(_sq), _sq, np.nan)

                        if not np.all(np.isnan(_sq)):
                            rmse = float(np.sqrt(np.nanmean(_sq)))

                            # RC-4: NRMSE = RMSE / std(y_true) — normalises scale
                            # so equations with wildly different y magnitudes are
                            # comparable.  Guard against near-zero std (constant y).
                            _y_true_valid = _y_true[_valid]
                            _y_std = float(np.nanstd(_y_true_valid))
                            if _y_std > 1e-30:
                                nrmse = rmse / _y_std
                            else:
                                nrmse = float("nan")
                                logger.warning(
                                    "[RMSE] y_true std ≈ 0 — NRMSE undefined (constant target)"
                                )
                    # (else: rmse and nrmse remain nan)

                except Exception as _rmse_err:
                    logger.warning(f"[FIX-A] RMSE computation failed: {_rmse_err}")

            success = r2 > 0.0 and formula not in (
                "DISCOVERY_FAILED", "NO_VALID_EQUATIONS", "VALIDATION_FAILED", "N/A"
            )

            return {
                # FIX-B: all three key aliases test harnesses look for
                "formula": formula,
                "expression": formula,
                "final_formula": formula,
                # FIX-B: variable names so callers can bind the expression
                "variable_names": var_names,
                "success": success,
                "r2": r2,
                "rmse": rmse,
                "nrmse": nrmse,   # RC-4: NRMSE = RMSE / std(y_true); nan if undefined
                "training_only_search_selection": self._training_only_search_selection,
                "discovery_report": getattr(self, "_last_discovery_report", None),
                # Preserve the exact candidate-level scientific gate outcome
                # (including transform reconstruction) for benchmark auditing.
                "candidate_validation": discovery.get("candidate_validation"),
                "candidate_selection_telemetry": discovery.get(
                    "candidate_selection_telemetry"
                ),
                "candidate_validation_status": discovery.get(
                    "candidate_validation_status", "not_configured"
                ),
                "physics_fallback_telemetry": discovery.get("physics_fallback_telemetry"),
                "physics_fallback_attempted": (
                    discovery.get("physics_fallback_telemetry", {}).get("attempted")
                    if isinstance(discovery.get("physics_fallback_telemetry"), dict) else None
                ),
                "physics_fallback_success": (
                    discovery.get("physics_fallback_telemetry", {}).get("success")
                    if isinstance(discovery.get("physics_fallback_telemetry"), dict) else None
                ),
                "physics_fallback_error": (
                    discovery.get("physics_fallback_telemetry", {}).get("error")
                    if isinstance(discovery.get("physics_fallback_telemetry"), dict) else None
                ),
                "timed_out": discovery.get("timed_out"),
                "selected_route": discovery.get("selected_route"),
                "selected_candidate_id": discovery.get("selected_candidate_id"),
                "selected_predictor_identity": discovery.get("selected_predictor_identity"),
                # Preserve the selected candidate's exact fit-space inference contract
                # across the isolated worker boundary; the parent rebuilds and verifies
                # this predictor before exposing it to far-region scoring.
                "fit_expression": discovery.get("fit_expression"),
                "fit_variable_names": discovery.get("fit_variable_names"),
                "fit_transform_state": discovery.get("fit_transform_state"),
                "strategy": discovery.get("discovery_engine", "symbolic"),
                # FIX: a later pure-PySR retry can win the attempt loop and carries no
                # llm_mode, which used to hide that the LLM WAS called in attempt 1
                # (eq 7 in CI run 2026-10-24: API call logged, llm_called=False).
                "llm_mode": (discovery.get("llm_mode")
                             or (getattr(self, "_llm_attempt_modes", None) or [None])[0]
                             or self.llm_mode),
                # B2: explicit provenance so result checkers can verify the
                # LLM actually participated, and that no hardcoded-formula
                # bypass was used (this engine has none: always "none").
                # llm_called means a live API response was received; proposal
                # availability is recorded separately from mere request attempts.
                "llm_attempted": any(
                    item.get("llm_attempted") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_called": any(
                    item.get("llm_called") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_proposal_generated": any(
                    item.get("llm_proposal_generated") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_response_replayed": any(
                    item.get("llm_response_replayed") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_temperature_requested": next((
                    item.get("llm_temperature_requested")
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                    if item.get("llm_temperature_requested") is not None
                ), None),
                "llm_temperature_sent": any(
                    item.get("llm_temperature_sent") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "bypass_kind": "live" if any(
                    item.get("llm_called") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ) else "none",
                "generation_path": "symbolic+llm" if any(
                    item.get("llm_called") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ) else "symbolic",
                "llm_info": (getattr(self, "_llm_attempt_info", None) or [None])[0],
                "llm_attempt_info": list(getattr(self, "_llm_attempt_info", None) or []),
                "structural_risk_flag": bool(discovery.get("structural_risk_flag", False)),
                "structural_risk_tokens": list(discovery.get("structural_risk_tokens", [])),
                "complexity_routing_enabled": bool(discovery.get("complexity_routing_enabled", True)),
                "routing_reason": discovery.get("routing_reason"),
                "validations": 1 if validation else 0,
                "validation_score": validation.get("total_score", 0.0),
                # FIX-D: flag log-space transform
                "scale_log": _scale_log,
                # FIX-C4: exact transform record so callers can evaluate OOD
                # data identically (see _make_original_space_predictor).
                "x_log_flags": list(getattr(self, "_discover_x_log_flags", [])),
                "y_log": bool(getattr(self, "_discover_y_log", False)),
                "error": None,
            }

        except Exception as exc:
            # FIX-POW: always restore binary_operators on exception path too
            self.symbolic_engine.config.binary_operators = _orig_binary_ops
            logger.error(
                f"discover() caught top-level exception — {type(exc).__name__}: {exc}",
                exc_info=True,
            )
            # Strict-mode provider exceptions can escape before the normal
            # per-attempt result is assembled. Preserve that attempted request.
            _llm_engine = getattr(self.symbolic_engine, "llm_engine", None)
            _call_info = getattr(_llm_engine, "last_call_info", {}) or {}
            _provider_requests = int(_call_info.get("provider_request_count") or 0)
            if _provider_requests:
                if not hasattr(self, "_llm_attempt_info"):
                    self._llm_attempt_info = []
                if not any(
                    item.get("llm_provider_request_count")
                    for item in self._llm_attempt_info if isinstance(item, dict)
                ):
                    self._llm_attempt_info.append({
                        "llm_mode": "hybrid_llm_failed",
                        "llm_attempted": True,
                        "llm_called": False,
                        "llm_proposal_generated": False,
                        "llm_response_replayed": False,
                        "llm_error": getattr(_llm_engine, "last_error", None)
                            or f"{type(exc).__name__}: {exc}",
                        "llm_temperature_requested": _call_info.get("temperature_requested"),
                        "llm_temperature_sent": _call_info.get("temperature_sent"),
                        "llm_provider_request_count": _provider_requests,
                        "llm_input_tokens": _call_info.get("input_tokens"),
                        "llm_output_tokens": _call_info.get("output_tokens"),
                        "llm_cache_read_input_tokens": _call_info.get("cache_read_input_tokens"),
                        "llm_cache_creation_input_tokens": _call_info.get("cache_creation_input_tokens"),
                        "llm_model": _call_info.get("model"),
                        "llm_prompt_sha256": _call_info.get("prompt_sha256"),
                        "llm_response_source": _call_info.get("response_source"),
                        "llm_sdk_max_retries": _call_info.get("sdk_max_retries"),
                        "llm_sdk_retries_disabled": _call_info.get("sdk_retries_disabled"),
                        "llm_parsed_candidate_count": _call_info.get("parsed_candidate_count"),
                        "llm_returned_candidate_count": _call_info.get("returned_candidate_count"),
                        "llm_max_tokens_requested": _call_info.get("max_tokens_requested"),
                        "llm_cost_usd": None,
                    })
            _discovery_report = getattr(self, "_last_discovery_report", None)
            if isinstance(_discovery_report, dict) and _discovery_report.get("status") in {
                "accepted", "accepted_with_warnings"
            }:
                _discovery_report = _mark_discovery_report_provisional_after_failure(
                    _discovery_report,
                    failure_stage="top_level_discover_exception",
                    failure_reason=f"{type(exc).__name__}: {exc}",
                    threshold=getattr(self, "_active_training_acceptance_threshold", None),
                    observed_r2=locals().get("best_r2"),
                )
                self._last_discovery_report = _discovery_report
            if _discovery_report is None:
                _discovery_report = _build_unexpected_discovery_failure_report(
                    exc,
                    discovery_problem=getattr(self, "_active_discovery_problem", None),
                    training_search_selection=getattr(
                        self, "_training_only_search_selection", None
                    ),
                    candidate_selection_telemetry=getattr(
                        self, "_last_candidate_selection_telemetry", None
                    ),
                    llm_attempt_info=getattr(self, "_llm_attempt_info", None),
                )
                self._last_discovery_report = _discovery_report
            return {
                "success": False,
                "r2": None,  # PHASE1-FIX: failure, not a score
                "rmse": None,   # nan = not computable; inf would mean infinitely bad fit
                "nrmse": float("nan"),
                "formula": "N/A",
                "expression": "N/A",
                "final_formula": "N/A",
                "variable_names": var_names,
                "discovery_report": _discovery_report,
                "candidate_selection_telemetry": getattr(
                    self, "_last_candidate_selection_telemetry", None
                ),
                "timed_out": bool(
                    (getattr(self, "_last_candidate_selection_telemetry", None) or {}).get("timed_out")
                ),
                "failure_reason": (
                    (getattr(self, "_last_candidate_selection_telemetry", None) or {}).get("error")
                ),
                "strategy": "error",
                "llm_mode": (getattr(self, "_llm_attempt_modes", None) or ["none"])[0],
                "llm_attempted": any(
                    item.get("llm_attempted") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_called": any(
                    item.get("llm_called") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_proposal_generated": any(
                    item.get("llm_proposal_generated") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_response_replayed": any(
                    item.get("llm_response_replayed") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_temperature_requested": next((
                    item.get("llm_temperature_requested")
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                    if item.get("llm_temperature_requested") is not None
                ), None),
                "llm_temperature_sent": any(
                    item.get("llm_temperature_sent") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ),
                "llm_info": (getattr(self, "_llm_attempt_info", None) or [None])[0],
                "llm_attempt_info": list(getattr(self, "_llm_attempt_info", None) or []),
                "structural_risk_flag": False,
                "structural_risk_tokens": [],
                "complexity_routing_enabled": False,
                "routing_reason": "discovery_failed",
                "bypass_kind": "live" if any(
                    item.get("llm_called") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ) else "none",
                "generation_path": "symbolic+llm" if any(
                    item.get("llm_called") is True
                    for item in (getattr(self, "_llm_attempt_info", None) or [])
                ) else "symbolic",
                "validations": 0,
                "scale_log": False,
                "x_log_flags": [False] * len(var_names),
                "y_log": False,
                "error": f"{type(exc).__name__}: {exc}"[:500], "reason": "fit_or_metric_failed",
            }

    def print_statistics_summary(self) -> None:
        """Print statistics summary."""
        print(f"\n{'=' * 70}")
        print("STATISTICS SUMMARY v5.1")
        print(f"{'=' * 70}")
        print("\nOverall:")
        print(f"   Discoveries: {self.stats['discoveries']}")
        print(f"   Validations: {self.stats['validations']}")
        print("\nSymbolicEngine:")
        print(f"   Attempts: {self.stats['symbolic_attempts']}")
        print(f"   Successes: {self.stats['symbolic_successes']}")
        print(f"   Failures: {self.stats['symbolic_failures']}")
        if self.stats["symbolic_attempts"] > 0:
            rate = 100 * self.stats["symbolic_successes"] / self.stats["symbolic_attempts"]
            print(f"   Success rate: {rate:.1f}%")
        print(f"\nLLM Guidance (mode={self.llm_mode}):")
        print(f"   Calls guided by LLM: {self.stats['llm_guided']}")
        print(f"   Calls using pure PySR: {self.stats['llm_skipped']}")
        if self.enable_physics_fallback:
            print("\nPhysicsAware:")
            print(f"   Used: {self.stats['physics_used']}")
            print(f"   Successes: {self.stats['physics_successes']}")
        print("\nAuto-Configuration:")
        print(f"   Used: {self.stats['auto_configs']} times")
        print(f"\n{'=' * 70}\n")

    def save_results(self, filename: str | None = None) -> str:
        """Save results to JSON — PROD-4/5: single-pass serialisation."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"discovery_results_v54_{timestamp}.json"

        results_list = [_to_serialisable(r) for r in self.results]

        output = {
            "version": "5.4",
            "timestamp": datetime.now().isoformat(),
            "domain": self.domain,
            "llm_mode": self.llm_mode,
            "statistics": self.stats,
            "results": results_list,
        }

        with open(filename, "w") as f:
            json.dump(output, f, indent=2)

        logger.info(f"[OK] Results saved to {filename}")
        return filename


# ============================================================================
# QUICK TEST
# ============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("HYBRID SYSTEM v5.1 — QUICK TEST (covers FIX-A … FIX-D)")
    print("=" * 80)

    # ── Test A: Ohm's Law — verifies FIX-A (RMSE), FIX-B (key aliases), FIX-C (deterministic)
    print("\nTest A: Ohm's Law — pure PySR (FIX-A: RMSE, FIX-B: keys, FIX-C: deterministic)")
    print("-" * 80)
    rng = np.random.default_rng(42)
    I = rng.uniform(0.1, 10, 100)
    R = rng.uniform(1, 100, 100)
    V = I * R + rng.normal(0, np.abs(I * R) * 0.01, 100)
    X_ohm = np.column_stack([I, R])

    sys_a = HybridDiscoverySystem(
        domain="physics",
        discovery_config=DiscoveryConfig(niterations=50, enable_auto_configuration=True),
        enable_physics_fallback=False,
        max_retries=5,
        use_llm=False,
        allow_nondeterministic=False,   # FIX-C default — explicit here for clarity
    )
    res_a = sys_a.discover(
        X_ohm, V, ["I", "R"],
        description="Ohm's Law",
        metadata={
            "equation_name": "ohms_law",
            "variable_descriptions": {"I": "Current", "R": "Resistance"},
            "variable_units": {"I": "A", "R": "ohm"},  # Pint requires lowercase
        },
    )
    print(f"  formula       : {res_a['formula']}")
    print(f"  expression    : {res_a['expression']}")       # FIX-B: alias
    print(f"  final_formula : {res_a['final_formula']}")    # FIX-B: alias
    print(f"  variable_names: {res_a['variable_names']}")   # FIX-B: new key
    print(f"  R²            : {res_a['r2']:.4f}")
    rmse_ok = res_a["rmse"] < float("inf") and res_a["rmse"] >= 0
    print(f"  RMSE          : {res_a['rmse']:.4f}  {'[FIX-A OK]' if rmse_ok else '[FIX-A FAIL]'}")
    print(f"  scale_log     : {res_a['scale_log']}  (should be False for Ohm's Law)")
    sys_a.print_statistics_summary()

    # ── Test B: Gravitational Force — verifies FIX-D (extreme-scale log transform)
    print("\nTest B: Gravitational Force — extreme-scale log transform (FIX-D)")
    print("-" * 80)
    rng = np.random.default_rng(42)
    G = 6.674e-11
    m1 = rng.uniform(1e10, 1e12, 120)
    m2 = rng.uniform(1e10, 1e12, 120)
    r  = rng.uniform(1e6,  1e8,  120)
    F  = G * m1 * m2 / r ** 2
    X_grav = np.column_stack([m1, m2, r])

    sys_d = HybridDiscoverySystem(
        domain="physics",
        discovery_config=DiscoveryConfig(niterations=50, enable_auto_configuration=True),
        enable_physics_fallback=False,
        max_retries=5,
        use_llm=False,
    )
    res_d = sys_d.discover(
        X_grav, F, ["m1", "m2", "r"],
        description="Gravitational Force",
        metadata={
            "equation_name": "gravity",
            "variable_descriptions": {"m1": "mass 1", "m2": "mass 2", "r": "distance"},
            "variable_units": {"m1": "kg", "m2": "kg", "r": "m"},
        },
    )
    print(f"  formula   : {res_d['formula']}")
    print(f"  R²        : {res_d['r2']:.4f}")
    print(f"  RMSE      : {res_d['rmse']}")
    log_ok = res_d["scale_log"]
    print(f"  scale_log : {log_ok}  {'[FIX-D: log-transform applied]' if log_ok else '[WARNING: no log-transform — check data ranges]'}")

    # ── Test C: LLM hybrid mode (optional — requires ANTHROPIC_API_KEY)
    print("\nTest C: LLM hybrid mode (use_llm=True, requires ANTHROPIC_API_KEY)")
    print("-" * 80)
    if os.getenv("ANTHROPIC_API_KEY"):
        sys_llm = HybridDiscoverySystem(
            domain="physics",
            discovery_config=DiscoveryConfig(niterations=50, enable_auto_configuration=True),
            enable_physics_fallback=False,
            max_retries=5,
            use_llm=True,
            llm_mode="hybrid",
            llm_n_candidates=3,
        )
        res_llm = sys_llm.discover_validate_interpret(
            X=X_ohm, y=V,
            variable_names=["I", "R"],
            variable_descriptions={"I": "Current in amperes", "R": "Resistance in ohms"},
            variable_units={"I": "A", "R": "Ohm"},
            description="Ohm's Law (LLM hybrid)",
            equation_name="ohms_law",
        )
        print(f"  Expression : {res_llm['discovery']['expression']}")
        print(f"  R²         : {res_llm['discovery']['r2_score']:.4f}")
        print(f"  LLM mode   : {res_llm['discovery'].get('llm_mode', 'N/A')}")
        sys_llm.print_statistics_summary()
    else:
        print("  Skipping — ANTHROPIC_API_KEY not set.")
        print("  Set the key and rerun with use_llm=True to test LLM guidance.")
