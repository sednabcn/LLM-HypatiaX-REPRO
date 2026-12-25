#!/usr/bin/env python3
"""Single-case, artifact-only Coulomb v50.2 search diagnostic.

The structural audit is descriptive only: it annotates candidate expressions
against an explicitly declared Coulomb structure and never changes eligibility,
ranking, fitting, or selection. All candidate evidence is training-only.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
from pathlib import Path
from typing import Any

from run_exp2_hybrid_discovery_v502_gap_verification import (
    CASES as GAP_CASES,
    _find_test,
    _load_json,
)
from run_exp2_hybrid_discovery_v502_closure import METHOD_NAME, run_case
from hypatiax.tools.validation.safe_sympy_parser import parse_sympy_expression

CASE = copy.deepcopy(GAP_CASES[2])
EXPECTED_SEED = 42
EXPECTED_SAMPLES = 200


def _finite_json(value: Any) -> Any:
    """Convert NumPy-like scalar values and reject non-finite JSON numbers."""
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, dict):
        return {str(k): _finite_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite_json(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _coulomb_structure_audit(expression: str) -> dict:
    """Conservatively detect q1*q2 and r**-2 without altering candidate scores.

    The symbol k is accepted as an opaque coefficient symbol for parsing only;
    this audit does not assert its numerical value or physical units.
    """
    import sympy as sp

    expected = {
        "charge_product": "multiplicative_interaction_between_q1_and_q2",
        "distance_power": "inverse_square_r",
    }
    try:
        parsed = parse_sympy_expression(
            expression,
            variable_names=["q1", "q2", "r", "k"],
        )
    except Exception as exc:
        return {
            "status": "unparsed",
            "expected_relationships": expected,
            "charge_product_present": None,
            "inverse_square_distance_present": None,
            "parse_error": f"{type(exc).__name__}: {exc}",
            "selection_effect": "none_audit_only",
        }

    nodes = tuple(sp.preorder_traversal(parsed))
    q1_symbols = {symbol for symbol in parsed.free_symbols if symbol.name == "q1"}
    q2_symbols = {symbol for symbol in parsed.free_symbols if symbol.name == "q2"}
    charge_product = False
    for node in nodes:
        if not isinstance(node, sp.Mul):
            continue
        # Require distinct multiplicative factors: one depends on q1 but not
        # q2, and another on q2 but not q1. Merely co-occurring inside a
        # function or exponent (e.g. cos(q1**q2)) is not a charge product.
        q1_factor = any(
            bool(factor.free_symbols & q1_symbols)
            and not bool(factor.free_symbols & q2_symbols)
            for factor in node.args
        )
        q2_factor = any(
            bool(factor.free_symbols & q2_symbols)
            and not bool(factor.free_symbols & q1_symbols)
            for factor in node.args
        )
        if q1_factor and q2_factor:
            charge_product = True
            break
    radius = next(
        (symbol for symbol in parsed.free_symbols if symbol.name == "r"),
        sp.Symbol("r", real=True),
    )
    inverse_square = any(
        isinstance(node, sp.Pow)
        and (
            (node.base == radius and node.exp == -2)
            or (
                isinstance(node.base, sp.Pow)
                and node.base.base == radius
                and node.base.exp == 2
                and node.exp == -1
            )
        )
        for node in nodes
    )
    matched = int(charge_product) + int(inverse_square)
    return {
        "status": "both_relationships_detected" if matched == 2 else (
            "partial_relationship_detected" if matched == 1 else "neither_relationship_detected"
        ),
        "expected_relationships": expected,
        "charge_product_present": bool(charge_product),
        "inverse_square_distance_present": bool(inverse_square),
        "matched_relationship_count": matched,
        "selection_effect": "none_audit_only",
    }


def _candidate_trace(metadata: dict) -> dict:
    report = metadata.get("discovery_report")
    report = report if isinstance(report, dict) else {}
    provenance = report.get("provenance")
    provenance = provenance if isinstance(provenance, dict) else {}
    raw_candidates = report.get("candidates")
    raw_candidates = raw_candidates if isinstance(raw_candidates, list) else []
    candidates = []
    for item in raw_candidates:
        if not isinstance(item, dict):
            continue
        metrics = item.get("metrics")
        metrics = metrics if isinstance(metrics, dict) else {}
        validation = metrics.get("training_validation")
        validation = validation if isinstance(validation, dict) else {}
        expression = item.get("normalized_expression") or item.get("expression")
        candidates.append({
            "candidate_id": item.get("candidate_id"),
            "expression": expression,
            "source": item.get("source") or item.get("candidate_source"),
            "eligible": item.get("eligible"),
            "rejection_reasons": item.get("rejection_reasons"),
            "fold_metrics": validation.get("fold_metrics"),
            "mean_normalized_rmse": validation.get("mean_normalized_rmse"),
            "worst_normalized_rmse": validation.get("worst_normalized_rmse"),
            "nested_structure_evidence": metrics.get("nested_structure_evidence"),
            "expected_coulomb_structure_audit": (
                _coulomb_structure_audit(str(expression)) if expression else {
                    "status": "missing_expression",
                    "selection_effect": "none_audit_only",
                }
            ),
        })

    search = metadata.get("training_only_search_selection")
    search = search if isinstance(search, dict) else {}
    ranked = search.get("ranked_strategies")
    ranked = ranked if isinstance(ranked, list) else []
    strategy_trace = []
    for strategy in ranked:
        if not isinstance(strategy, dict):
            continue
        validation = strategy.get("validation")
        validation = validation if isinstance(validation, dict) else {}
        strategy_trace.append({
            "strategy_name": strategy.get("strategy_name"),
            "score": strategy.get("score"),
            "validation": validation,
        })

    promotion = provenance.get("fold_local_candidate_promotion")
    promotion = promotion if isinstance(promotion, dict) else {}
    nested_matching = provenance.get("nested_structure_matching")
    nested_matching = nested_matching if isinstance(nested_matching, dict) else {}
    return {
        "report_status": report.get("status"),
        "selected_candidate_id": report.get("selected_candidate_id"),
        "pareto_candidate_ids": report.get("pareto_candidate_ids"),
        "candidate_quality_gate": provenance.get("candidate_quality_gate"),
        "candidate_generation": metadata.get("discovery_candidate_generation"),
        "candidate_source_counts": metadata.get("candidate_source_counts"),
        "candidate_count": len(candidates),
        "candidates": candidates,
        "search_selection_status": search.get("status"),
        "selected_search_strategy": search.get("selected_strategy"),
        "search_strategy_trace": strategy_trace,
        "nested_structure_matching": nested_matching,
        "fold_local_candidate_promotion": promotion,
        "far_test_data_used_for_selection": provenance.get(
            "far_test_data_used_for_selection"
        ),
    }


def _rmse_consistency_audit(predictor_audit: Any) -> dict:
    audit = predictor_audit if isinstance(predictor_audit, dict) else {}
    worker = audit.get("worker_reported_rmse")
    replay = audit.get("replay_rmse")
    valid = all(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        and math.isfinite(float(value)) and float(value) >= 0
        for value in (worker, replay)
    )
    matches = (
        math.isclose(float(worker), float(replay), rel_tol=1e-9, abs_tol=1e-12)
        if valid else None
    )
    return {
        "worker_reported_rmse": worker,
        "replay_rmse": replay,
        "replay_rmse_basis": audit.get("training_rmse_basis"),
        "values_match": matches,
        "status": "match" if matches is True else (
            "discrepancy" if matches is False else "insufficient_evidence"
        ),
        "selection_effect": "none_audit_only",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--runner", default="hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py")
    parser.add_argument("--samples", type=int, default=EXPECTED_SAMPLES)
    parser.add_argument("--seed", type=int, default=EXPECTED_SEED)
    parser.add_argument("--pysr-timeout", type=int, default=1100)
    parser.add_argument("--method-timeout", type=int, default=900)
    parser.add_argument("--populations", type=int, default=30)
    args = parser.parse_args()

    if args.samples != EXPECTED_SAMPLES or args.seed != EXPECTED_SEED:
        raise SystemExit("Coulomb diagnostic is fixed to samples=200 and seed=42")
    root = Path(args.output_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to reuse non-empty diagnostic output root: {root}")

    outcome = {"case_id": CASE["id"], "case_status": "harness_error"}
    try:
        run_summary = run_case(CASE, args, root)
        case_dir = root / CASE["id"]
        protocol_files = sorted(case_dir.glob("protocol_core_extrap_*.json"))
        if len(protocol_files) != 1:
            raise RuntimeError(f"expected one protocol JSON, found {len(protocol_files)}")
        protocol = _load_json(protocol_files[0])
        test = _find_test(protocol, CASE)
        result = (test.get("results") or {}).get(METHOD_NAME)
        if not isinstance(result, dict):
            raise RuntimeError("protocol omitted the method-6 result record")
        metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
        trace = _candidate_trace(metadata)
        predictor_audit = metadata.get("symbolic_predictor_audit")
        outcome = {
            "case_id": CASE["id"],
            "domain": CASE["domain"],
            "equation_id": CASE["equation_id"],
            "direction": CASE["expected_direction"],
            "case_status": "scored" if result.get("success") is True else "method_failure",
            "method_success": result.get("success"),
            "final_training_r2": result.get("r2"),
            "final_training_error": result.get("error") or result.get("failure_reason"),
            "training_acceptance_threshold": metadata.get("training_acceptance_threshold"),
            "predictor_replay_audit": predictor_audit,
            "worker_replay_rmse_consistency": _rmse_consistency_audit(predictor_audit),
            "fold_validation_audit": metadata.get("training_only_search_selection"),
            "candidate_trace": trace,
            "run_summary": run_summary,
            "protocol_file": str(protocol_files[0].relative_to(root)),
        }
    except Exception as exc:
        outcome.update({"error_type": type(exc).__name__, "error": str(exc)})

    payload = {
        "schema_version": "exp2_v502_coulomb_search_diagnostic_v2",
        "diagnostic_only": True,
        "official_benchmark": False,
        "selection_scope": "training_region_only",
        "far_region_metrics_included": False,
        "structural_expectation": {
            "law": "F = k*q1*q2/r**2",
            "variables": ["q1", "q2", "r"],
            "checks": ["multiplicative_q1_q2_interaction", "r_power_minus_2"],
            "role": "descriptive_audit_only_not_a_hard_gate_or_selection_objective",
        },
        "seed": args.seed,
        "samples": args.samples,
        "split": {"train_fraction": 0.8, "multiplier": 2.0, "train_rows": 160, "far_rows": 40},
        "git_sha": os.environ.get("GITHUB_SHA"),
        "workflow_run_id": os.environ.get("GITHUB_RUN_ID"),
        "outcome": outcome,
    }
    output = root / "coulomb_search_diagnostic.json"
    output.write_text(json.dumps(_finite_json(payload), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "case_status": outcome.get("case_status"),
        "final_training_r2": outcome.get("final_training_r2"),
        "candidate_count": (outcome.get("candidate_trace") or {}).get("candidate_count"),
        "selected_candidate_id": (outcome.get("candidate_trace") or {}).get("selected_candidate_id"),
        "report_status": (outcome.get("candidate_trace") or {}).get("report_status"),
    }, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
