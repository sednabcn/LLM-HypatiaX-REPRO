#!/usr/bin/env python3
"""Validate one REPRO worker's Exp2 Feynman extrapolation outputs.

This is an offline structural/provenance gate. It does not run experiments,
load model backends, or call any LLM API.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EXPECTED_METHOD_COUNT = 6

# Canonical campaign domains (same list as aggregate_exp2_feynman_extrap_shards).
# Output for one of these that this worker was not assigned is another shard's
# and is ignored; output for any other domain is still rejected.
KNOWN_CAMPAIGN_DOMAINS = frozenset({
    "feynman_biology", "feynman_chemistry", "feynman_electrochemistry",
    "feynman_electromagnetism", "feynman_electrostatics", "feynman_magnetism",
    "feynman_mechanics", "feynman_optics", "feynman_probability",
    "feynman_quantum", "feynman_thermodynamics",
})
REQUIRED_DISCOVERY_REPORT_METHOD = "HybridDiscoverySystem v50_2 (tools)"


def _reject_nonfinite(token: str) -> None:
    raise ValueError(f"non-standard JSON numeric token: {token}")



def _load_run_metadata_module():
    """Load run_metadata.py by path so the script works without repo on sys.path."""
    path = Path(__file__).resolve().parents[2] / "hypatiax" / "core" / "run_metadata.py"
    spec = importlib.util.spec_from_file_location("_hypatiax_run_metadata", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module



def _method_equivalence(rows: list[dict[str, Any]], tol: float = 1e-9) -> dict[str, Any]:
    """Audit whether methods are distinguishable on far-region R2 (task 2).

    Reports, for every method pair, the number of shared equations with identical
    far R2, and for methods with an NN residual correction the number of
    equations where it was applied and how far R2 changed versus PureLLM.
    Advisory only: it documents when 'different' methods behave identically.
    """
    by_method: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        if isinstance(row, dict) and row.get("method") and row.get("test"):
            by_method.setdefault(str(row["method"]), {})[str(row["test"])] = row

    def far(row):
        v = row.get("extrap_r2_far")
        return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None

    names = sorted(by_method)
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            shared = sorted(set(by_method[a]) & set(by_method[b]))
            both = [(far(by_method[a][t]), far(by_method[b][t])) for t in shared]
            comparable = [(x, y) for x, y in both if x is not None and y is not None]
            ident = sum(1 for x, y in comparable if abs(x - y) <= tol * max(1.0, abs(x)))
            pairs.append({"a": a, "b": b, "shared": len(shared), "comparable": len(comparable),
                          "identical_far_r2": ident,
                          "fully_identical": bool(comparable) and ident == len(comparable)})
    base = next((m for m in names if m.startswith("PureLLM")), None)
    residual = {}
    for m in names:
        applied = [t for t, r in by_method[m].items() if r.get("residual_correction_applied") is True]
        deltas = []
        if base and m != base:
            for t in applied:
                x, y = far(by_method[m][t]), far(by_method[base].get(t, {}))
                if x is not None and y is not None:
                    deltas.append(x - y)
        if applied:
            residual[m] = {"applied_equations": len(applied),
                           "max_abs_far_r2_change_vs_pure_llm": max((abs(d) for d in deltas), default=None)}
    return {"pairs": pairs, "residual_correction": residual,
            "fully_identical_pairs": [f"{p['a']} == {p['b']}" for p in pairs if p["fully_identical"]]}


def _load_strict_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_nonfinite)
    except ValueError as exc:
        if str(exc).startswith("non-standard JSON numeric token"):
            raise ValueError(f"{path.name}: {exc}") from exc
        raise


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()



DISCOVERY_REPORT_SCHEMA_VERSIONS = {"1.0", "discovery_contract_v1"}
DISCOVERY_REPORT_STATUSES = {
    "accepted", "provisional", "no_credible_candidate", "execution_failed",
    "invalid_problem_specification", "no_candidates_generated",
    "all_candidates_failed_symbolic_validation",
    "all_candidates_failed_physical_gates", "insufficient_validation_evidence",
    "search_budget_exhausted", "llm_unavailable_fallback_used",
    "accepted_with_warnings",
}
DISCOVERY_CANDIDATE_SOURCES = {
    "llm_proposal", "domain_template", "pysr_search", "residual_search", "unknown",
}
DISCOVERY_CONSTRAINT_STATUSES = {
    "pass", "fail", "warning", "not_applicable", "unknown", "not_checked",
}



def _validate_soft_constraint_pareto_contract(report: dict[str, Any]) -> None:
    """Validate serialized soft-constraint Pareto provenance and candidate audit."""
    provenance = report.get("provenance", {})
    if not isinstance(provenance, dict):
        return
    policy = provenance.get("selection_policy")
    supported = {
        "training_only_pareto_v5_soft_constraints",
        "training_only_pareto_v6_nested_structure_soft_constraints",
    }
    if policy not in supported:
        return
    constraint_ids = provenance.get("soft_constraint_ids")
    if (not isinstance(constraint_ids, list) or not constraint_ids
        or any(not isinstance(item, str) or not item for item in constraint_ids)
        or len(constraint_ids) != len(set(constraint_ids))):
        raise ValueError("soft-constraint Pareto policy requires unique declared soft_constraint_ids")
    if provenance.get("soft_constraint_aggregation") != "unweighted_mean_of_declared_violation_fractions":
        raise ValueError("soft-constraint Pareto policy has unsupported aggregation")
    if "mean_declared_soft_constraint_violation_fraction_min" not in provenance.get("objectives", []):
        raise ValueError("soft-constraint Pareto policy is missing its declared objective")
    for index, candidate in enumerate(report["candidates"]):
        metrics = candidate.get("metrics", {})
        selection = metrics.get("pareto_selection") if isinstance(metrics, dict) else None
        if not isinstance(selection, dict):
            raise ValueError(f"soft-constraint candidate[{index}] is missing Pareto selection audit")
        if selection.get("declared_soft_constraint_ids") != constraint_ids:
            raise ValueError(f"soft-constraint candidate[{index}] declared IDs differ from report provenance")
        matching = [
            item for item in candidate["constraint_outcomes"]
            if item["constraint_id"] in set(constraint_ids)
        ]
        complete = len(matching) == len(constraint_ids) and {item["constraint_id"] for item in matching} == set(constraint_ids)
        fractions: list[float] = []
        if complete:
            by_id = {item["constraint_id"]: item for item in matching}
            for constraint_id in constraint_ids:
                outcome = by_id[constraint_id]
                evidence = outcome["evidence"]
                count, violations, fraction = evidence.get("evaluation_count"), evidence.get("violation_count"), evidence.get("violation_fraction")
                if (outcome["severity"] != "soft" or outcome["status"] not in {"pass", "fail"}
                    or isinstance(count, bool) or not isinstance(count, int) or count <= 0
                    or isinstance(violations, bool) or not isinstance(violations, int)
                    or not 0 <= violations <= count or isinstance(fraction, bool)
                    or not isinstance(fraction, (int, float)) or not math.isfinite(float(fraction))
                    or not 0.0 <= float(fraction) <= 1.0
                    or not math.isclose(float(fraction), violations / count, rel_tol=1e-9, abs_tol=1e-12)
                    or ((outcome["status"] == "pass") != (violations == 0))):
                    complete = False
                    break
                fractions.append(float(fraction))
        aggregate = sum(fractions) / len(fractions) if complete else None
        recorded = selection.get("mean_soft_constraint_violation_fraction")
        if aggregate is None:
            if "soft_constraint_evidence_incomplete" not in selection.get("eligibility_reasons", []):
                raise ValueError(f"soft-constraint candidate[{index}] incomplete evidence lacks exclusion reason")
            if recorded is not None:
                raise ValueError(f"soft-constraint candidate[{index}] records an aggregate without complete evidence")
            if selection.get("eligible_for_pareto") is True:
                raise ValueError(f"soft-constraint candidate[{index}] with incomplete evidence is Pareto-eligible")
        else:
            if isinstance(recorded, bool) or not isinstance(recorded, (int, float)) or not math.isclose(float(recorded), aggregate, rel_tol=1e-9, abs_tol=1e-12):
                raise ValueError(f"soft-constraint candidate[{index}] aggregate does not match declared outcomes")
            objectives = selection.get("objectives")
            if selection.get("eligible_for_pareto") is True and (
                not isinstance(objectives, dict)
                or not math.isclose(float(objectives.get("mean_soft_constraint_violation_fraction", float("nan"))), aggregate, rel_tol=1e-9, abs_tol=1e-12)
            ):
                raise ValueError(f"soft-constraint candidate[{index}] Pareto objective differs from audited aggregate")


def _validate_pareto_selection_consistency(report: dict[str, Any]) -> None:
    """Recompute the serialized Pareto front and deterministic winner."""
    provenance = report.get("provenance", {})
    if not isinstance(provenance, dict):
        return
    policy = provenance.get("selection_policy")
    policy_objectives = {
        "training_only_pareto_v3_stability": (
            "mean_normalized_rmse", "worst_normalized_rmse", "complexity",
            "negative_expression_stability",
        ),
        "training_only_pareto_v4_nested_structure_stability": (
            "mean_normalized_rmse", "worst_normalized_rmse", "complexity",
            "negative_expression_stability",
        ),
        "training_only_pareto_v5_soft_constraints": (
            "mean_normalized_rmse", "worst_normalized_rmse", "complexity",
            "negative_expression_stability", "mean_soft_constraint_violation_fraction",
        ),
        "training_only_pareto_v6_nested_structure_soft_constraints": (
            "mean_normalized_rmse", "worst_normalized_rmse", "complexity",
            "negative_expression_stability", "mean_soft_constraint_violation_fraction",
        ),
    }
    if policy not in policy_objectives:
        return
    expected_keys = policy_objectives[policy]
    objective_names = [
        "mean_normalized_rmse_min", "worst_normalized_rmse_min",
        "symbolic_operation_count_min", "expression_stability_fraction_max",
    ]
    if len(expected_keys) == 5:
        objective_names.append("mean_declared_soft_constraint_violation_fraction_min")
    recorded_names = provenance.get("objectives")
    candidates = report.get("candidates", [])
    eligible_vectors: dict[str, dict[str, float]] = {}
    for index, candidate in enumerate(candidates):
        metrics = candidate.get("metrics", {})
        selection = metrics.get("pareto_selection") if isinstance(metrics, dict) else None
        if not isinstance(selection, dict):
            raise ValueError(f"Pareto candidate[{index}] is missing selection audit")
        reasons = selection.get("eligibility_reasons")
        eligible = selection.get("eligible_for_pareto")
        if (not isinstance(reasons, list) or any(not isinstance(item, str) for item in reasons)
            or not isinstance(eligible, bool) or eligible != (len(reasons) == 0)):
            raise ValueError(f"Pareto candidate[{index}] eligibility flag/reasons are inconsistent")
        vector = selection.get("objectives")
        if eligible:
            if not isinstance(vector, dict) or set(vector) != set(expected_keys):
                raise ValueError(f"Pareto candidate[{index}] has an incomplete objective vector")
            normalized: dict[str, float] = {}
            for key in expected_keys:
                value = vector[key]
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(float(value))):
                    raise ValueError(f"Pareto candidate[{index}] objective {key!r} is not finite")
                normalized[key] = float(value)
            validation = metrics.get("training_validation", {})
            folds = validation.get("fold_metrics", []) if isinstance(validation, dict) else []
            if not isinstance(folds, list):
                raise ValueError(f"Pareto candidate[{index}] training fold metrics must be a list")
            fold_scores = []
            for fold in folds:
                if not isinstance(fold, dict):
                    continue
                score = fold.get("normalized_rmse")
                if (isinstance(score, (int, float)) and not isinstance(score, bool)
                    and math.isfinite(float(score)) and float(score) >= 0):
                    fold_scores.append(float(score))
            if selection.get("valid_normalized_fold_count") != len(fold_scores):
                raise ValueError(f"Pareto candidate[{index}] fold count audit does not match training evidence")
            if not fold_scores:
                raise ValueError(f"Pareto candidate[{index}] lacks finite training fold scores")
            expected_training_values = {
                "mean_normalized_rmse": sum(fold_scores) / len(fold_scores),
                "worst_normalized_rmse": max(fold_scores),
            }
            complexity = selection.get("complexity_node_count")
            stability = selection.get("expression_stability_fraction")
            if isinstance(complexity, bool) or not isinstance(complexity, int) or complexity < 0:
                raise ValueError(f"Pareto candidate[{index}] complexity audit is invalid")
            supplied_complexity = metrics.get("complexity")
            if isinstance(supplied_complexity, dict) and "node_count" in supplied_complexity:
                supplied_node_count = supplied_complexity.get("node_count")
                if (isinstance(supplied_node_count, bool) or not isinstance(supplied_node_count, int)
                    or supplied_node_count < 0 or supplied_node_count != complexity):
                    raise ValueError(f"Pareto candidate[{index}] complexity objective does not match supplied complexity evidence")
            else:
                expression = candidate.get("normalized_expression") or candidate.get("expression")
                parser_path = Path(__file__).resolve().parents[2] / "hypatiax" / "tools" / "validation" / "safe_sympy_parser.py"
                spec = importlib.util.spec_from_file_location(
                    "_exp2_safe_sympy_parser", parser_path
                )
                if spec is None or spec.loader is None:
                    raise ValueError(f"Pareto candidate[{index}] safe expression parser is unavailable")
                parser_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(parser_module)
                try:
                    import sympy as sp
                    parsed = parser_module.parse_sympy_expression(expression)
                    recomputed_complexity = int(sp.count_ops(parsed, visual=False))
                except Exception as exc:
                    raise ValueError(
                        f"Pareto candidate[{index}] complexity cannot be recomputed from its expression"
                    ) from exc
                if complexity != recomputed_complexity:
                    raise ValueError(
                        f"Pareto candidate[{index}] complexity objective does not match parsed expression"
                    )
            if (isinstance(stability, bool) or not isinstance(stability, (int, float))
                or not math.isfinite(float(stability)) or not 0.0 <= float(stability) <= 1.0):
                raise ValueError(f"Pareto candidate[{index}] expression stability audit is invalid")
            stability_evidence = validation.get("expression_stability")
            if not isinstance(stability_evidence, dict) or stability_evidence.get("status") != "measured":
                raise ValueError(f"Pareto candidate[{index}] lacks measured expression-stability evidence")
            evidence_fraction = stability_evidence.get("dominant_fraction")
            if (isinstance(evidence_fraction, bool) or not isinstance(evidence_fraction, (int, float))
                or not math.isfinite(float(evidence_fraction)) or not 0.0 <= float(evidence_fraction) <= 1.0
                or not math.isclose(float(stability), float(evidence_fraction), rel_tol=1e-9, abs_tol=1e-12)):
                raise ValueError(f"Pareto candidate[{index}] stability objective does not match training evidence")
            expected_training_values.update({
                "complexity": float(complexity),
                "negative_expression_stability": -float(stability),
            })
            if len(expected_keys) == 5:
                soft_value = selection.get("mean_soft_constraint_violation_fraction")
                if (isinstance(soft_value, bool) or not isinstance(soft_value, (int, float))
                    or not math.isfinite(float(soft_value)) or not 0.0 <= float(soft_value) <= 1.0):
                    raise ValueError(f"Pareto candidate[{index}] soft-constraint objective audit is invalid")
                expected_training_values["mean_soft_constraint_violation_fraction"] = float(soft_value)
            for key, expected_value in expected_training_values.items():
                if not math.isclose(normalized[key], expected_value, rel_tol=1e-9, abs_tol=1e-12):
                    raise ValueError(
                        f"Pareto candidate[{index}] objective {key!r} does not match underlying training evidence"
                    )
            eligible_vectors[candidate["candidate_id"]] = normalized
        elif vector is not None:
            raise ValueError(f"Pareto-ineligible candidate[{index}] must not carry an objective vector")

    if not eligible_vectors:
        if report.get("pareto_candidate_ids") or report.get("selected_candidate_id") is not None:
            raise ValueError("empty eligible Pareto set must not declare Pareto or selected candidates")
        return
    if recorded_names != objective_names:
        raise ValueError("Pareto provenance objective names do not match the selection policy")

    ids = list(eligible_vectors)
    expected_front = [
        candidate_id for candidate_id in ids
        if not any(
            other_id != candidate_id
            and all(eligible_vectors[other_id][key] <= eligible_vectors[candidate_id][key] for key in expected_keys)
            and any(eligible_vectors[other_id][key] < eligible_vectors[candidate_id][key] for key in expected_keys)
            for other_id in ids
        )
    ]
    if report.get("pareto_candidate_ids") != expected_front:
        raise ValueError("serialized Pareto candidate IDs do not match recomputed objective front")

    def tie_break(candidate_id: str) -> tuple[Any, ...]:
        vector = eligible_vectors[candidate_id]
        return (
            vector["mean_normalized_rmse"],
            vector["worst_normalized_rmse"],
            vector["complexity"],
            vector.get("mean_soft_constraint_violation_fraction", 0.0),
            candidate_id,
        )

    expected_selected = min(expected_front, key=tie_break)
    if report.get("selected_candidate_id") != expected_selected:
        raise ValueError("selected candidate does not match deterministic Pareto tie-break")


def _validate_multi_candidate_provenance(report: dict[str, Any]) -> None:
    """Recompute serialized candidate-source and Pareto-source audit claims."""
    provenance = report.get("provenance", {})
    if not isinstance(provenance, dict):
        raise ValueError("discovery_report provenance must be an object")

    count_key = "candidate_source_counts"
    coverage_key = "pareto_source_coverage"
    has_counts = count_key in provenance
    has_coverage = coverage_key in provenance
    if has_counts != has_coverage:
        raise ValueError("multi-candidate provenance must include both source counts and Pareto coverage")
    if not has_counts:
        return

    allowed_sources = DISCOVERY_CANDIDATE_SOURCES
    recomputed_counts: Counter[str] = Counter()
    candidate_sources: dict[str, set[str]] = {}
    for index, candidate in enumerate(report.get("candidates", [])):
        source = candidate.get("source")
        if source not in allowed_sources:
            raise ValueError(f"multi-candidate candidate[{index}] has unsupported source")
        sources = {source}
        metrics = candidate.get("metrics", {})
        source_provenance = metrics.get("source_provenance", [])
        if not isinstance(source_provenance, list):
            raise ValueError(
                f"multi-candidate candidate[{index}] source_provenance must be a list"
            )
        for provenance_index, item in enumerate(source_provenance):
            if not isinstance(item, dict) or item.get("source") not in allowed_sources:
                raise ValueError(
                    f"multi-candidate candidate[{index}] source_provenance[{provenance_index}] has invalid source"
                )
            if not isinstance(item.get("strategy"), str) or not item["strategy"].strip():
                raise ValueError(
                    f"multi-candidate candidate[{index}] source provenance needs a strategy"
                )
            sources.add(item["source"])
        candidate_sources[candidate["candidate_id"]] = sources
        for candidate_source in sources:
            recomputed_counts[candidate_source] += 1

    recorded_counts = provenance[count_key]
    if not isinstance(recorded_counts, dict):
        raise ValueError("candidate_source_counts must be an object")
    normalized_counts = {}
    for source, count in recorded_counts.items():
        if source not in allowed_sources or isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("candidate_source_counts contains an invalid source/count")
        normalized_counts[source] = count
    if normalized_counts != dict(sorted(recomputed_counts.items())):
        raise ValueError("candidate_source_counts do not match candidate source provenance")

    pareto_ids = report.get("pareto_candidate_ids", [])
    expected_pareto_sources = sorted({
        source
        for candidate_id in pareto_ids
        for source in candidate_sources.get(candidate_id, set())
    })
    recorded_coverage = provenance[coverage_key]
    if not isinstance(recorded_coverage, dict):
        raise ValueError("pareto_source_coverage must be an object")
    if recorded_coverage.get("sources") != expected_pareto_sources:
        raise ValueError("Pareto source coverage does not match candidate provenance")
    expected_both = (
        "llm_proposal" in expected_pareto_sources
        and "pysr_search" in expected_pareto_sources
    )
    if recorded_coverage.get("contains_llm_and_pysr") is not expected_both:
        raise ValueError("Pareto cross-source coverage flag does not match candidate provenance")



def _validate_candidate_envelope_audit(report: dict[str, Any]) -> None:
    """Recompute all arithmetic and completeness claims in the envelope audit."""
    provenance = report.get("provenance", {})
    if not isinstance(provenance, dict):
        raise ValueError("discovery_report provenance must be an object")
    if "candidate_envelope_audit" not in provenance:
        return

    audit = provenance["candidate_envelope_audit"]
    if not isinstance(audit, dict):
        raise ValueError("candidate_envelope_audit must be an object")
    if audit.get("schema") != "discovery_candidates_v1":
        raise ValueError("candidate_envelope_audit has unsupported schema")

    container_valid = audit.get("container_valid")
    if not isinstance(container_valid, bool):
        raise ValueError("candidate envelope container_valid must be boolean")

    def nonnegative_int(field: str, value: Any) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"candidate envelope {field} must be a nonnegative integer")
        return value

    retained = nonnegative_int("retained_item_count", audit.get("retained_item_count"))
    malformed = nonnegative_int("malformed_item_count", audit.get("malformed_item_count"))
    failures = nonnegative_int("ingestion_failure_count", audit.get("ingestion_failure_count"))
    if malformed > retained:
        raise ValueError("candidate envelope malformed count exceeds retained item count")

    if container_valid:
        declared = nonnegative_int("declared_item_count", audit.get("declared_item_count"))
        if retained != declared:
            raise ValueError("candidate envelope retained count differs from declared item count")
        expected_failures = malformed
    else:
        if audit.get("declared_item_count") is not None:
            raise ValueError("invalid candidate envelope container must not claim a declared item count")
        expected_failures = 1 + malformed

    if failures != expected_failures:
        raise ValueError("candidate envelope ingestion failure count is inconsistent")

    generation_count = audit.get("generation_reported_candidate_count")
    if generation_count is not None:
        generation_count = nonnegative_int("generation_reported_candidate_count", generation_count)
    expected_count_match = (
        retained == generation_count
        if container_valid and generation_count is not None
        else None
    )
    if audit.get("count_matches_generation_metadata") is not expected_count_match:
        raise ValueError("candidate envelope generation count match flag is inconsistent")

    generation = audit.get("producer_generation")
    if generation is not None:
        if not isinstance(generation, dict):
            raise ValueError("candidate envelope producer_generation must be an object")
        def count(field: str) -> int:
            return nonnegative_int(field, generation.get(field))
        observed = count("llm_hypotheses_observed")
        admitted = count("llm_hypotheses_admitted")
        missing_llm = count("llm_hypotheses_missing_expression")
        dedup_llm = count("llm_hypotheses_deduplicated")
        raw = count("raw_proposal_count")
        unique = count("deduplicated_candidate_count")
        dedup_total = count("deduplication_count")
        missing_total = count("missing_expression_count")
        if observed != admitted + missing_llm + dedup_llm:
            raise ValueError("producer LLM proposal accounting is inconsistent")
        pysr_generated = generation.get("pysr_search_generated_candidate")
        pysr_missing = generation.get("pysr_candidate_missing_expression")
        pysr_dedup = generation.get("pysr_candidate_deduplicated")
        if not all(isinstance(value, bool) for value in (pysr_generated, pysr_missing, pysr_dedup)):
            raise ValueError("producer PySR generation flags must be boolean")
        if raw != observed + int(pysr_generated):
            raise ValueError("producer raw proposal count is inconsistent")
        if unique != retained or (generation_count is not None and unique != generation_count):
            raise ValueError("producer unique candidate count differs from retained envelope count")
        if dedup_total != dedup_llm + int(pysr_dedup):
            raise ValueError("producer deduplication count is inconsistent")
        if missing_total != missing_llm + int(pysr_missing):
            raise ValueError("producer missing-expression count is inconsistent")
        if pysr_missing and pysr_dedup:
            raise ValueError("producer PySR candidate cannot be both missing and deduplicated")
        if not pysr_generated and (pysr_dedup or pysr_missing):
            raise ValueError("producer PySR candidate accounting lacks a generated proposal")

    expected_complete = (
        container_valid and malformed == 0
        and (generation_count is None or retained == generation_count)
        and (generation is None or (
            generation.get("missing_expression_count") == 0
            and generation.get("deduplication_count") == 0
        ))
    )
    if audit.get("ingestion_complete") is not expected_complete:
        raise ValueError("candidate envelope ingestion_complete flag is inconsistent")


def _discovery_report_from_result(result: Any) -> dict[str, Any] | None:
    """Extract a typed report and validate its versioned, serialized contract."""
    if not isinstance(result, dict):
        return None
    report = result.get("discovery_report")
    if report is None and isinstance(result.get("metadata"), dict):
        report = result["metadata"].get("discovery_report")
    if report is None and isinstance(result.get("discovery"), dict):
        report = result["discovery"].get("discovery_report")
    if report is None:
        return None
    if not isinstance(report, dict):
        raise ValueError("discovery_report must be a JSON object when present")

    required = {
        "schema_version", "status", "candidates", "selected_candidate_id",
        "pareto_candidate_ids", "failure_reasons", "provenance",
        "far_evaluation", "far_evaluation_used_for_selection",
    }
    missing = sorted(required - set(report))
    if missing:
        raise ValueError(f"discovery_report missing required fields: {missing}")
    if report["schema_version"] not in DISCOVERY_REPORT_SCHEMA_VERSIONS:
        raise ValueError(
            f"unsupported discovery_report schema_version {report['schema_version']!r}"
        )
    if report["status"] not in DISCOVERY_REPORT_STATUSES:
        raise ValueError(f"unsupported discovery_report status {report['status']!r}")
    if not isinstance(report["candidates"], list):
        raise ValueError("discovery_report candidates must be a list")
    if not isinstance(report["pareto_candidate_ids"], list):
        raise ValueError("discovery_report Pareto IDs must be a list")
    if not isinstance(report["failure_reasons"], list) or any(
        not isinstance(reason, str) for reason in report["failure_reasons"]
    ):
        raise ValueError("discovery_report failure_reasons must be a list of strings")
    if not isinstance(report["provenance"], dict) or not isinstance(report["far_evaluation"], dict):
        raise ValueError("discovery_report provenance/far_evaluation must be objects")
    if report["far_evaluation_used_for_selection"] is not False:
        raise ValueError("discovery_report must declare far evaluation as unused for selection")

    ids: list[str] = []
    candidate_required = {
        "candidate_id", "expression", "normalized_expression", "source",
        "search_strategy", "seed", "constraint_outcomes", "metrics",
        "rejection_reasons", "eligible",
    }
    for index, candidate in enumerate(report["candidates"]):
        if not isinstance(candidate, dict):
            raise ValueError(f"discovery_report candidate[{index}] must be an object")
        absent = sorted(candidate_required - set(candidate))
        if absent:
            raise ValueError(f"discovery_report candidate[{index}] missing fields: {absent}")
        candidate_id = candidate["candidate_id"]
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            raise ValueError(f"discovery_report candidate[{index}] has invalid candidate_id")
        ids.append(candidate_id)
        for field in ("expression", "normalized_expression", "search_strategy"):
            if not isinstance(candidate[field], str) or not candidate[field].strip():
                raise ValueError(f"discovery_report candidate[{index}] {field} must be non-empty")
        if candidate["source"] not in DISCOVERY_CANDIDATE_SOURCES:
            raise ValueError(f"discovery_report candidate[{index}] has unsupported source")
        if isinstance(candidate["seed"], bool) or not isinstance(candidate["seed"], int):
            raise ValueError(f"discovery_report candidate[{index}] seed must be an integer")
        if not isinstance(candidate["constraint_outcomes"], list):
            raise ValueError(f"discovery_report candidate[{index}] constraint_outcomes must be a list")
        if not isinstance(candidate["metrics"], dict):
            raise ValueError(f"discovery_report candidate[{index}] metrics must be an object")
        if not isinstance(candidate["rejection_reasons"], list) or any(
            not isinstance(reason, str) for reason in candidate["rejection_reasons"]
        ):
            raise ValueError(f"discovery_report candidate[{index}] rejection_reasons must be strings")
        if not isinstance(candidate["eligible"], bool):
            raise ValueError(f"discovery_report candidate[{index}] eligible must be boolean")
        for outcome_index, outcome in enumerate(candidate["constraint_outcomes"]):
            if not isinstance(outcome, dict):
                raise ValueError(
                    f"discovery_report candidate[{index}] constraint_outcomes[{outcome_index}] must be an object"
                )
            if not isinstance(outcome.get("constraint_id"), str) or not outcome["constraint_id"]:
                raise ValueError("discovery_report constraint outcome needs a constraint_id")
            if outcome.get("status") not in DISCOVERY_CONSTRAINT_STATUSES:
                raise ValueError("discovery_report constraint outcome has unsupported status")
            if outcome.get("severity") not in {"hard", "soft"}:
                raise ValueError("discovery_report constraint outcome has unsupported severity")
            if not isinstance(outcome.get("reason"), str) or not isinstance(outcome.get("evidence"), dict):
                raise ValueError("discovery_report constraint outcome reason/evidence have invalid types")

    _validate_multi_candidate_provenance(report)
    _validate_candidate_envelope_audit(report)
    _validate_soft_constraint_pareto_contract(report)
    _validate_pareto_selection_consistency(report)

    if len(ids) != len(set(ids)):
        raise ValueError("discovery_report candidate records must have unique candidate IDs")
    selected_id = report["selected_candidate_id"]
    if selected_id is not None and (not isinstance(selected_id, str) or selected_id not in ids):
        raise ValueError("discovery_report selected candidate is absent from candidate records")
    pareto_ids = report["pareto_candidate_ids"]
    if any(not isinstance(item, str) for item in pareto_ids) or len(pareto_ids) != len(set(pareto_ids)):
        raise ValueError("discovery_report Pareto IDs must be unique strings")
    if not set(pareto_ids).issubset(set(ids)):
        raise ValueError("discovery_report Pareto IDs are absent from candidate records")
    if selected_id is not None and selected_id not in pareto_ids:
        raise ValueError("discovery_report selected candidate must belong to the Pareto set")
    if report["status"] in {
        "no_credible_candidate", "execution_failed", "invalid_problem_specification",
        "no_candidates_generated", "all_candidates_failed_symbolic_validation",
        "all_candidates_failed_physical_gates", "insufficient_validation_evidence",
        "search_budget_exhausted",
    } and selected_id is not None:
        raise ValueError("discovery_report failure status cannot carry a selected candidate")
    return report

def _build_gate_diagnostics(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate candidate/gate evidence without changing scientific selection."""
    report_statuses: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    candidate_sources_in_pareto: Counter[str] = Counter()
    eligibility_reasons: Counter[str] = Counter()
    constraint_outcomes: Counter[str] = Counter()
    selected_sources: Counter[str] = Counter()
    candidate_total = 0
    pareto_total = 0
    selected_total = 0
    reports_with_multiple_sources = 0
    reports_with_empty_pareto = 0

    for record in records:
        report = record["discovery_report"]
        report_statuses[str(report.get("status") or "missing_status")] += 1
        candidates = report.get("candidates", [])
        if not isinstance(candidates, list):
            candidates = []
        source_set: set[str] = set()
        pareto_ids = set(report.get("pareto_candidate_ids") or [])
        selected_id = report.get("selected_candidate_id")
        selected_source = None
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            candidate_total += 1
            candidate_id = candidate.get("candidate_id")
            source = str(candidate.get("source") or "unknown")
            source_set.add(source)
            source_counts[source] += 1
            if candidate_id in pareto_ids:
                candidate_sources_in_pareto[source] += 1
                pareto_total += 1
            if candidate_id == selected_id:
                selected_source = source
            metrics = candidate.get("metrics", {})
            selection = metrics.get("pareto_selection", {}) if isinstance(metrics, dict) else {}
            reasons = selection.get("eligibility_reasons", []) if isinstance(selection, dict) else []
            for reason in reasons if isinstance(reasons, list) else []:
                eligibility_reasons[str(reason)] += 1
            outcomes = candidate.get("constraint_outcomes", [])
            for outcome in outcomes if isinstance(outcomes, list) else []:
                if isinstance(outcome, dict):
                    severity = str(outcome.get("severity") or "unknown")
                    status = str(outcome.get("status") or "unknown")
                    constraint_outcomes[f"{severity}:{status}"] += 1
        if len(source_set) > 1:
            reports_with_multiple_sources += 1
        if not pareto_ids:
            reports_with_empty_pareto += 1
        if selected_id is not None:
            selected_total += 1
            selected_sources[str(selected_source or "unknown")] += 1

    return {
        "schema_version": "exp2_gate_diagnostics_v1",
        "report_count": len(records),
        "candidate_count": candidate_total,
        "pareto_candidate_count": pareto_total,
        "selected_candidate_count": selected_total,
        "reports_with_multiple_candidate_sources": reports_with_multiple_sources,
        "reports_with_empty_pareto_set": reports_with_empty_pareto,
        "report_status_counts": dict(sorted(report_statuses.items())),
        "candidate_source_counts": dict(sorted(source_counts.items())),
        "pareto_candidate_source_counts": dict(sorted(candidate_sources_in_pareto.items())),
        "selected_candidate_source_counts": dict(sorted(selected_sources.items())),
        "pareto_eligibility_reason_counts": dict(sorted(eligibility_reasons.items())),
        "constraint_severity_status_counts": dict(sorted(constraint_outcomes.items())),
        "interpretation": {
            "selection_scope": "training_region_only",
            "far_region_used_for_candidate_selection": False,
            "gate_policy_changed": False,
            "note": "Diagnostics describe candidate availability and gate outcomes; they do not establish comparative method superiority.",
        },
    }


def validate_domain_discovery_contract(output_dir: Path, domain: str) -> dict[str, Any]:
    """Fail fast on one completed domain's typed-discovery output contract.

    This deliberately validates protocol/report provenance only. The full
    worker validator still checks cross-domain coverage and flat benchmark
    parity after all assigned domains finish.
    """
    output_dir = output_dir.resolve()
    if not domain or any(char.isspace() for char in domain):
        raise ValueError("validate-domain requires one non-empty domain ID")
    matches: list[tuple[int, str, Path, dict[str, Any]]] = []
    for path in output_dir.glob("protocol_core_extrap_*.json"):
        protocol = _load_strict_json(path)
        tests = protocol.get("tests")
        if not isinstance(tests, list) or not tests:
            continue
        domains = {
            str(test.get("domain") or "")
            for test in tests if isinstance(test, dict)
        }
        if domains == {domain}:
            matches.append((path.stat().st_mtime_ns, path.name, path, protocol))
    if not matches:
        raise ValueError(f"domain {domain!r}: no protocol_core_extrap_*.json output found")
    _, _, protocol_path, protocol = max(matches, key=lambda item: (item[0], item[1]))
    methods = protocol.get("methods")
    tests = protocol.get("tests")
    if not isinstance(methods, list) or len(methods) != EXPECTED_METHOD_COUNT:
        raise ValueError(f"{protocol_path.name}: expected {EXPECTED_METHOD_COUNT} methods")
    if REQUIRED_DISCOVERY_REPORT_METHOD not in methods:
        raise ValueError(f"{protocol_path.name}: required discovery method is absent")
    if not isinstance(tests, list) or not tests:
        raise ValueError(f"{protocol_path.name}: tests must be a non-empty list")

    checked = 0
    for test in tests:
        if not isinstance(test, dict) or str(test.get("domain") or "") != domain:
            raise ValueError(f"{protocol_path.name}: mixed or malformed domain records")
        description = str(test.get("description") or "")
        results = test.get("results")
        if not description or not isinstance(results, dict):
            raise ValueError(f"{protocol_path.name}: malformed test record")
        result = results.get(REQUIRED_DISCOVERY_REPORT_METHOD)
        if not isinstance(result, dict):
            raise ValueError(f"{protocol_path.name}: {description!r}/{REQUIRED_DISCOVERY_REPORT_METHOD} result missing")
        if not isinstance(result.get("success"), bool):
            raise ValueError(f"{protocol_path.name}: {description!r} missing success boolean")
        report = _discovery_report_from_result(result)
        if report is None:
            raise ValueError(
                f"{protocol_path.name}: {description!r}/{REQUIRED_DISCOVERY_REPORT_METHOD} "
                "completed without the required DiscoveryReport"
            )
        metadata = result.get("metadata")
        if not isinstance(metadata, dict):
            raise ValueError(
                f"{protocol_path.name}: {description!r}/{REQUIRED_DISCOVERY_REPORT_METHOD} "
                "has no structured result metadata"
            )
        contract = metadata.get("discovery_problem_contract")
        # A failed (success=False) result makes no scientific claim; its typed
        # failure report is the required record. Contract activation is
        # enforced for successful results.
        if result.get("success") is True and (
            not isinstance(contract, dict) or contract.get("active") is not True
        ):
            raise ValueError(
                f"{protocol_path.name}: {description!r}/{REQUIRED_DISCOVERY_REPORT_METHOD} "
                "did not activate the typed DiscoveryProblem contract"
            )
        checked += 1
    return {"domain": domain, "protocol_file": protocol_path.name, "equations_checked": checked}


def validate_worker_outputs(
    output_dir: Path,
    run_start_marker: Path,
    expected_domains: list[str],
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    marker_time = run_start_marker.stat().st_mtime
    expected_domains = [domain for domain in expected_domains if domain]
    if not expected_domains or len(expected_domains) != len(set(expected_domains)):
        raise ValueError("expected domains must be non-empty and unique")

    # Worker output directories are shard-isolated and checkpoint-cached. A
    # resumed domain can leave an older protocol file beside its replacement;
    # validate the newest complete protocol per domain and ignore superseded files.
    protocol_candidates = sorted(
        output_dir.glob("protocol_core_extrap_*.json"),
        key=lambda path: (path.stat().st_mtime_ns, path.name),
    )
    latest_protocol_by_domain: dict[str, Path] = {}
    expected_domain_names = set(expected_domains)
    foreign_protocol_files: list[str] = []
    for candidate_path in protocol_candidates:
        # Stale files for other domains (committed earlier results, resume
        # imports) may predate the null-for-NaN writers. Peek at the domain
        # leniently so such a file is ignored instead of failing the shard; any
        # file for an assigned or unknown domain is still parsed strictly.
        try:
            peek = json.loads(candidate_path.read_text(encoding="utf-8"), parse_constant=lambda _t: None)
            peek_domains = {
                str(t.get("domain") or "") for t in (peek.get("tests") or []) if isinstance(t, dict)
            }
        except (ValueError, AttributeError):
            peek_domains = set()
        if (
            len(peek_domains) == 1
            and next(iter(peek_domains)) in KNOWN_CAMPAIGN_DOMAINS
            and next(iter(peek_domains)) not in expected_domain_names
        ):
            foreign_protocol_files.append(candidate_path.name)
            continue
        candidate = _load_strict_json(candidate_path)
        candidate_tests = candidate.get("tests")
        if not isinstance(candidate_tests, list) or not candidate_tests:
            raise ValueError(f"{candidate_path.name}: tests must be a non-empty list")
        candidate_domains = {
            str(test.get("domain") or "") for test in candidate_tests
            if isinstance(test, dict)
        }
        if len(candidate_domains) != 1 or "" in candidate_domains:
            raise ValueError(f"{candidate_path.name}: protocol file must represent exactly one domain")
        candidate_domain = next(iter(candidate_domains))
        if candidate_domain not in expected_domain_names and candidate_domain in KNOWN_CAMPAIGN_DOMAINS:
            # The shard directory also holds committed results from earlier runs
            # and files imported on resume for domains this worker was not
            # assigned. They are not this worker's output: ignore, never validate.
            foreign_protocol_files.append(candidate_path.name)
            continue
        latest_protocol_by_domain[candidate_domain] = candidate_path
    protocol_files = sorted(latest_protocol_by_domain.values())
    if len(protocol_files) != len(expected_domains):
        raise ValueError(
            f"expected one current-run protocol file per assigned domain "
            f"({len(expected_domains)}), found {len(protocol_files)}"
        )

    expected_domain_set = set(expected_domains)
    expected_identities: set[tuple[str, str, str]] = set()
    expected_flat_records: dict[tuple[str, str, str], tuple[bool, Any, Any]] = {}
    methods_reference: list[str] | None = None
    equation_domains: set[str] = set()
    protocol_manifest: list[dict[str, Any]] = []
    discovery_report_records: list[dict[str, Any]] = []
    expected_discovery_report_identities: set[tuple[str, str, str]] = set()
    hybrid_discovery_report_count = 0

    run_metadata_missing: dict[str, list[str]] = {}
    for protocol_path in protocol_files:
        protocol = _load_strict_json(protocol_path)
        _missing = _load_run_metadata_module().missing_required(protocol.get("run_metadata") if isinstance(protocol, dict) else None)
        if _missing:
            run_metadata_missing[protocol_path.name] = _missing
        methods = protocol.get("methods")
        tests = protocol.get("tests")
        if not isinstance(methods, list) or len(methods) != EXPECTED_METHOD_COUNT:
            raise ValueError(f"{protocol_path.name}: expected {EXPECTED_METHOD_COUNT} methods")
        if len(methods) != len(set(methods)):
            raise ValueError(f"{protocol_path.name}: duplicate method names")
        if methods_reference is None:
            methods_reference = methods
        elif methods != methods_reference:
            raise ValueError(f"{protocol_path.name}: method roster differs between domains")
        if not isinstance(tests, list) or not tests:
            raise ValueError(f"{protocol_path.name}: tests must be a non-empty list")
        if protocol.get("total_tests") != len(tests):
            raise ValueError(
                f"{protocol_path.name}: total_tests={protocol.get('total_tests')} "
                f"but tests has {len(tests)} records"
            )

        file_domains: set[str] = set()
        for test in tests:
            domain = str(test.get("domain") or "")
            description = str(test.get("description") or "")
            if not domain or not description:
                raise ValueError(f"{protocol_path.name}: test missing domain/description")
            if domain not in expected_domain_set:
                raise ValueError(
                    f"{protocol_path.name}: unexpected domain {domain!r}; "
                    f"expected {sorted(expected_domain_set)}"
                )
            file_domains.add(domain)
            equation_domains.add(domain)

            results = test.get("results")
            far_r2 = test.get("extrap_r2_far")
            far_rmse = test.get("extrap_rmse_far")
            if not isinstance(results, dict) or set(results) != set(methods):
                raise ValueError(f"{protocol_path.name}: {description!r} has incomplete method results")
            if not isinstance(far_r2, dict) or set(far_r2) != set(methods):
                raise ValueError(f"{protocol_path.name}: {description!r} has incomplete far-R2 map")
            if not isinstance(far_rmse, dict) or set(far_rmse) != set(methods):
                raise ValueError(f"{protocol_path.name}: {description!r} has incomplete far-RMSE map")
            if int(test.get("extrap_n_train") or 0) < 2:
                raise ValueError(f"{protocol_path.name}: {description!r} has fewer than 2 train rows")
            if int(test.get("extrap_n_test") or 0) < 2:
                raise ValueError(f"{protocol_path.name}: {description!r} has fewer than 2 far rows")

            for method in methods:
                result = results[method]
                if not isinstance(result.get("success"), bool):
                    raise ValueError(
                        f"{protocol_path.name}: {description!r}/{method} missing success boolean"
                    )
                identity = (domain, description, method)
                expected_identities.add(identity)
                expected_flat_records[identity] = (
                    result["success"], far_r2[method], far_rmse[method],
                )
                report = _discovery_report_from_result(result)
                if method == REQUIRED_DISCOVERY_REPORT_METHOD:
                    identity = (domain, description, method)
                    expected_discovery_report_identities.add(identity)
                    if report is None:
                        raise ValueError(
                            f"{protocol_path.name}: {description!r}/{method} "
                            "completed without the required DiscoveryReport"
                        )
                    result_metadata = result.get("metadata", {})
                    if not isinstance(result_metadata, dict):
                        raise ValueError(
                            f"{protocol_path.name}: {description!r}/{method} "
                            "has no structured result metadata"
                        )
                    contract_audit = result_metadata.get(
                        "discovery_problem_contract", {}
                    )
                    if result.get("success") is True and (
                        not isinstance(contract_audit, dict) or contract_audit.get("active") is not True
                    ):
                        raise ValueError(
                            f"{protocol_path.name}: {description!r}/{method} "
                            "did not activate the typed DiscoveryProblem contract"
                        )
                    hybrid_discovery_report_count += 1
                if report is not None:
                    discovery_report_records.append({
                        "domain": domain,
                        "equation": description,
                        "method": method,
                        "protocol_file": protocol_path.name,
                        "discovery_report": report,
                    })

        if len(file_domains) != 1:
            raise ValueError(
                f"{protocol_path.name}: protocol file must represent exactly one domain, "
                f"found {sorted(file_domains)}"
            )
        protocol_manifest.append({
            "file": protocol_path.name,
            "sha256": _sha256(protocol_path),
            "bytes": protocol_path.stat().st_size,
            "domain": next(iter(file_domains)),
            "equations": len(tests),
        })

    if equation_domains != expected_domain_set:
        raise ValueError(
            f"protocol domain coverage mismatch: expected {sorted(expected_domain_set)}, "
            f"found {sorted(equation_domains)}"
        )

    if len(expected_discovery_report_identities) != hybrid_discovery_report_count:
        raise ValueError(
            "required HybridDiscovery DiscoveryReport coverage mismatch: "
            f"expected {len(expected_discovery_report_identities)}, "
            f"found {hybrid_discovery_report_count} records"
        )

    benchmark_path = output_dir / "benchmark_results_extrap.json"
    if not benchmark_path.is_file():
        raise ValueError("benchmark_results_extrap.json is missing from the isolated worker output")
    benchmark_rows = _load_strict_json(benchmark_path)
    if not isinstance(benchmark_rows, list):
        raise ValueError("benchmark_results_extrap.json must contain a JSON list")

    # Resume imports and committed results can leave flat rows for domains this
    # worker was not assigned (they belong to other shards). Drop them from this
    # worker's flat outputs, so each shard file holds only its own domains, and
    # record how many were removed. Rows with a missing/invalid domain are kept
    # and still fail the identity checks below.
    def _is_foreign(row: Any) -> bool:
        domain = row.get("domain") if isinstance(row, dict) else None
        return (isinstance(domain, str) and domain in KNOWN_CAMPAIGN_DOMAINS
                and domain not in expected_domain_names)

    foreign_benchmark_rows = [row for row in benchmark_rows if _is_foreign(row)]
    if foreign_benchmark_rows:
        benchmark_rows = [row for row in benchmark_rows if not _is_foreign(row)]
        benchmark_path.write_text(
            json.dumps(benchmark_rows, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        for shard_path in sorted(output_dir.glob("benchmark_results_extrap_shard*.json")):
            shard_rows = _load_strict_json(shard_path)
            if isinstance(shard_rows, list):
                shard_path.write_text(
                    json.dumps([r for r in shard_rows if not _is_foreign(r)], indent=2, allow_nan=False) + "\n",
                    encoding="utf-8",
                )

    row_counts: Counter[tuple[str, str, str]] = Counter()
    for row in benchmark_rows:
        if not isinstance(row, dict):
            raise ValueError("benchmark flat output rows must be JSON objects")
        identity_values = (row.get("domain"), row.get("test"), row.get("method"))
        if any(not isinstance(value, str) or not value for value in identity_values):
            raise ValueError("benchmark row domain/test/method identity must be non-empty strings")
        identity = identity_values
        row_counts[identity] += 1
        if identity not in expected_identities:
            raise ValueError(f"benchmark flat output contains unexpected method/equation identity {identity}")
        if not isinstance(row.get("success"), bool):
            raise ValueError(f"current-run row {identity} missing success boolean")
        if "extrap_r2_far" not in row or "extrap_rmse_far" not in row:
            raise ValueError(f"current-run row {identity} missing far-region metrics")
        expected_success, expected_r2, expected_rmse = expected_flat_records[identity]
        if row["success"] is not expected_success:
            raise ValueError(f"benchmark flat row {identity} success differs from its protocol record")
        for field, actual, expected in (
            ("extrap_r2_far", row["extrap_r2_far"], expected_r2),
            ("extrap_rmse_far", row["extrap_rmse_far"], expected_rmse),
        ):
            if actual is None or expected is None:
                matches = actual is None and expected is None
            elif (isinstance(actual, bool) or not isinstance(actual, (int, float))
                  or isinstance(expected, bool) or not isinstance(expected, (int, float))
                  or not math.isfinite(float(actual)) or not math.isfinite(float(expected))):
                matches = False
            else:
                matches = math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-12)
            if not matches:
                raise ValueError(f"benchmark flat row {identity} {field} differs from its protocol record")

    missing = sorted(identity for identity in expected_identities if row_counts[identity] == 0)
    duplicated = sorted(identity for identity in expected_identities if row_counts[identity] > 1)
    if missing:
        raise ValueError(f"benchmark flat output missing {len(missing)} expected method/equation rows")
    if duplicated:
        raise ValueError(f"benchmark flat output duplicates {len(duplicated)} expected method/equation rows")
    if len(benchmark_rows) != len(expected_identities):
        raise ValueError("benchmark flat output row count does not exactly match the protocol method/equation roster")

    report_path = output_dir / "discovery_reports_extrap.json"
    report_artifact = {
        "schema_version": "exp2_discovery_report_artifact_v1",
        "report_count": len(discovery_report_records),
        "records": discovery_report_records,
        "selection_boundary": {
            "selection_data_scope": "training_region_only",
            "far_evaluation_used_for_selection": False,
        },
    }
    report_path.write_text(
        json.dumps(report_artifact, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    if run_metadata_missing and os.environ.get("EXP2_REQUIRE_RUN_METADATA") == "1":
        raise ValueError(
            "run_metadata missing or incomplete (set by EXP2_REQUIRE_RUN_METADATA=1): "
            + json.dumps(run_metadata_missing, sort_keys=True)
        )
    gate_diagnostics = _build_gate_diagnostics(discovery_report_records)
    gate_diagnostics_path = output_dir / "exp2_gate_diagnostics.json"
    gate_diagnostics_path.write_text(
        json.dumps(gate_diagnostics, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "step": "exp2_feynman_extrap",
        "worker_outputs_complete": True,
        "status": "complete",
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "git_sha": os.environ.get("GITHUB_SHA"),
        "shard": os.environ.get("SHARD_INDEX", os.environ.get("SHARD")),
        "expected_domains": expected_domains,
        "run_metadata_missing": run_metadata_missing,
        "method_equivalence": _method_equivalence(benchmark_rows if isinstance(benchmark_rows, list) else []),
        "ignored_foreign_protocol_files": sorted(foreign_protocol_files),
        "ignored_foreign_benchmark_rows": len(foreign_benchmark_rows),
        "method_count": len(methods_reference or []),
        "equation_count": len(expected_identities) // EXPECTED_METHOD_COUNT,
        "expected_method_equation_rows": len(expected_identities),
        "benchmark_row_count": len(benchmark_rows),
        "protocol_files": protocol_manifest,
        "discovery_report_artifact": {
            "file": report_path.name,
            "sha256": _sha256(report_path),
            "bytes": report_path.stat().st_size,
            "report_count": len(discovery_report_records),
            "status": "present" if discovery_report_records else "no_typed_discovery_reports",
        },
        "gate_diagnostics_artifact": {
            "file": gate_diagnostics_path.name,
            "sha256": _sha256(gate_diagnostics_path),
            "bytes": gate_diagnostics_path.stat().st_size,
            "report_count": gate_diagnostics["report_count"],
            "candidate_count": gate_diagnostics["candidate_count"],
            "status": "present",
        },
        "benchmark_file": {
            "file": benchmark_path.name,
            "sha256": _sha256(benchmark_path),
            "bytes": benchmark_path.stat().st_size,
        },
        "post_run_analysis": {
            "repository": "sednabcn/LLM-HypatiaX-DEV",
            "status": "delegated_to_post_run_repository",
        },
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--run-start-marker", type=Path, required=True)
    parser.add_argument("--expected-domains", required=True)
    parser.add_argument("--validate-domain", help="Fail-fast validation for one completed domain; skips shard aggregation.")
    parser.add_argument("--summary-name", default="exp2_extrap_summary.json")
    args = parser.parse_args()

    if args.validate_domain:
        result = validate_domain_discovery_contract(args.output_dir, args.validate_domain)
        print(
            f"[exp2-extrap-validation] domain contract complete: "
            f"domain={result['domain']} equations={result['equations_checked']} "
            f"protocol={result['protocol_file']}"
        )
        return 0

    domains = args.expected_domains.split()
    summary = validate_worker_outputs(args.output_dir, args.run_start_marker, domains)
    summary_path = args.output_dir / args.summary_name
    summary_path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(
        f"[exp2-extrap-validation] complete: domains={len(summary['expected_domains'])}, "
        f"equations={summary['equation_count']}, methods={summary['method_count']}, "
        f"method-equation rows={summary['expected_method_equation_rows']}, discovery reports={summary['discovery_report_artifact']['report_count']}"
    )
    print(f"[exp2-extrap-validation] manifest: {summary_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"::error::Exp2 extrapolation output validation failed: {exc}")
