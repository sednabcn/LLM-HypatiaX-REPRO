#!/usr/bin/env python3
"""Single-case, artifact-only Coulomb v50.2 search diagnostic.

Reuses the registered Coulomb q1 protocol, seed, sample count, split and
method-6 runner. Captures candidate generation, every persisted training-fold
score/expression, selection status, and final training acceptance separately.
Far-region scores/targets are deliberately excluded from this diagnostic
summary; the underlying benchmark runner freezes selection before evaluation.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
from typing import Any

from run_exp2_hybrid_discovery_v502_gap_verification import (
    CASES as GAP_CASES,
    _find_test,
    _load_json,
)
from run_exp2_hybrid_discovery_v502_closure import METHOD_NAME, run_case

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
    if isinstance(value, float) and not __import__("math").isfinite(value):
        return None
    return value


def _candidate_trace(metadata: dict) -> dict:
    report = metadata.get("discovery_report")
    report = report if isinstance(report, dict) else {}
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
        candidates.append({
            "candidate_id": item.get("candidate_id"),
            "expression": item.get("normalized_expression") or item.get("expression"),
            "source": item.get("source") or item.get("candidate_source"),
            "eligible": item.get("eligible"),
            "rejection_reasons": item.get("rejection_reasons"),
            "fold_metrics": validation.get("fold_metrics"),
            "mean_normalized_rmse": validation.get("mean_normalized_rmse"),
            "worst_normalized_rmse": validation.get("worst_normalized_rmse"),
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

    return {
        "report_status": report.get("status"),
        "selected_candidate_id": report.get("selected_candidate_id"),
        "pareto_candidate_ids": report.get("pareto_candidate_ids"),
        "candidate_quality_gate": (report.get("provenance") or {}).get("candidate_quality_gate"),
        "candidate_generation": metadata.get("discovery_candidate_generation"),
        "candidate_source_counts": metadata.get("candidate_source_counts"),
        "candidate_count": len(candidates),
        "candidates": candidates,
        "search_selection_status": search.get("status"),
        "selected_search_strategy": search.get("selected_strategy"),
        "search_strategy_trace": strategy_trace,
        "far_test_data_used_for_selection": (
            report.get("provenance") or {}
        ).get("far_test_data_used_for_selection"),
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
            "predictor_replay_audit": metadata.get("symbolic_predictor_audit"),
            "fold_validation_audit": metadata.get("training_only_search_selection"),
            "candidate_trace": trace,
            "run_summary": run_summary,
            "protocol_file": str(protocol_files[0].relative_to(root)),
        }
    except Exception as exc:
        outcome.update({"error_type": type(exc).__name__, "error": str(exc)})

    payload = {
        "schema_version": "exp2_v502_coulomb_search_diagnostic_v1",
        "diagnostic_only": True,
        "official_benchmark": False,
        "selection_scope": "training_region_only",
        "far_region_metrics_included": False,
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
