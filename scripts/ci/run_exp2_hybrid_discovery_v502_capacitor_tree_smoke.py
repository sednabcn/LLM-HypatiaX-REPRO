#!/usr/bin/env python3
"""Artifact-only, single-case capacitor joint-feature tree-composition diagnostic.

Uses the exact capacitor direction and split contract from the registered
v50.2 gap manifest, but intentionally runs no Stefan/Coulomb cases.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from run_exp2_hybrid_discovery_v502_gap_verification import (
    CASES,
    _audit_case,
    _find_test,
    _json_safe,
    _load_json,
    METHOD_NAME,
    validate_manifest,
)


def _walk_mappings(value):
    """Yield mappings recursively from the JSON protocol result tree."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_mappings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_mappings(child)


def _far_test_data_used_for_generation_or_selection(subtree_audit):
    """Preserve the engine's explicit far-test-use boolean; unknown stays unknown."""
    value = subtree_audit.get("far_test_data_used") if isinstance(subtree_audit, dict) else None
    return value if isinstance(value, bool) else None


def _extract_runtime_audits(method_result):
    """Read engine audit data from its nested protocol/provenance location."""
    promotion_audit = {}
    for mapping in _walk_mappings(method_result):
        candidate = mapping.get("fold_local_candidate_promotion")
        if isinstance(candidate, dict):
            promotion_audit = candidate
            break

    llm_audit = method_result.get("benchmark_provenance") if isinstance(method_result, dict) else None
    if not isinstance(llm_audit, dict) or not {
        "llm_requested", "llm_attempted", "llm_called"
    }.issubset(llm_audit):
        llm_audit = next((
            mapping for mapping in _walk_mappings(method_result)
            if {"llm_requested", "llm_attempted", "llm_called"}.issubset(mapping)
        ), {})
    return promotion_audit, llm_audit if isinstance(llm_audit, dict) else {}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--runner", default="hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py")
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pysr-timeout", type=int, default=1100)
    parser.add_argument("--method-timeout", type=int, default=900)
    parser.add_argument("--populations", type=int, default=30)
    args = parser.parse_args()

    if args.samples != 200 or args.seed != 42:
        raise SystemExit("capacitor tree smoke is fixed to samples=200 and seed=42")
    validate_manifest()
    case = CASES[0]
    if case["id"] != "capacitor_energy_joint" or case["equation_id"] != "II_11_28_capacitor":
        raise SystemExit("fixed capacitor case manifest mismatch")

    root = Path(args.output_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to reuse non-empty diagnostic output root: {root}")

    try:
        outcome = _audit_case(case, args, root)
    except Exception as exc:
        outcome = {
            "case_id": case["id"],
            "domain": case["domain"],
            "equation_id": case["equation_id"],
            "direction": case["expected_direction"],
            "case_status": "harness_error",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "comparison": {
                "target_vector_matches_baseline": False,
                "split_contract_matches": False,
                "comparable": False,
                "far_r2_delta_vs_baseline": None,
                "far_r2_improved": None,
            },
        }

    protocol_files = sorted((root / case["id"]).glob("protocol_core_extrap_*.json"))
    promotion_audit, llm_audit = {}, {}
    if len(protocol_files) == 1:
        protocol = _load_json(protocol_files[0])
        test = _find_test(protocol, case)
        method_result = (test.get("results") or {}).get(METHOD_NAME) or {}
        promotion_audit, llm_audit = _extract_runtime_audits(method_result)
    subtree_audit = promotion_audit.get("subtree_composition")
    subtree_audit = subtree_audit if isinstance(subtree_audit, dict) else {}

    payload = {
        "schema_version": "exp2_hybrid_discovery_v502_capacitor_tree_smoke_v1",
        "diagnostic_only": True,
        "official_benchmark": False,
        "artifact_only": True,
        "manifest": [case["id"]],
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "git_sha": os.environ.get("GITHUB_SHA"),
        "workflow": os.environ.get("GITHUB_WORKFLOW"),
        "seed": args.seed,
        "samples": args.samples,
        "split": {"train_fraction": 0.8, "multiplier": 2.0, "train_rows": 160, "far_rows": 40},
        "method": "HybridDiscoverySystem",
        "candidate_generation": {
            "nested_structure_evidence_enabled": bool(promotion_audit.get("enabled")),
            "fold_subtree_composition_enabled": subtree_audit.get("enabled"),
            "minimum_subtree_recurrence": subtree_audit.get("minimum_subtree_recurrence"),
            "composed_candidate_count": subtree_audit.get("candidate_count"),
            "composed_candidates_promoted_to_pool": subtree_audit.get("promoted_to_candidate_pool", 0),
            "fold_search_count": promotion_audit.get("discovered"),
            "identity_safe_fold_expression_count": promotion_audit.get("unique_identity_safe_expressions"),
            "promotion_audit_available": bool(promotion_audit),
            "far_test_data_used_for_generation_or_selection": (
                _far_test_data_used_for_generation_or_selection(subtree_audit)
            ),
        },
        "llm_audit": {
            "audit_available": all(
                key in llm_audit for key in ("llm_requested", "llm_attempted", "llm_called")
            ),
            "llm_requested": llm_audit.get("llm_requested"),
            "llm_mode_requested": llm_audit.get("llm_mode_requested"),
            "llm_mode_active": llm_audit.get("llm_mode_active"),
            "llm_attempted": llm_audit.get("llm_attempted"),
            "llm_called": llm_audit.get("llm_called"),
            "llm_source": llm_audit.get("llm_source"),
            "llm_attempts": llm_audit.get("llm_attempts", []),
        },
        "historical_reference_run_id": "50634657642",
        "historical_reference_source_sha": "698fb7c143262af5dc482c1740f10b3912f9ee40",
        "cases": [outcome],
        "summary": {
            "case_count": 1,
            "case_status": outcome.get("case_status"),
            "comparable_to_historical_baseline": outcome.get("comparison", {}).get("comparable") is True,
            "far_r2_delta_vs_baseline": outcome.get("comparison", {}).get("far_r2_delta_vs_baseline"),
            "experiment_worker_invoked": True,
            "repository_result_commit": False,
        },
    }
    (root / "capacitor_tree_smoke_summary.json").write_text(
        json.dumps(_json_safe(payload), indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(payload["summary"], sort_keys=True), flush=True)
    # A method failure is diagnostic evidence, not a harness failure. The
    # artifact verifier checks completeness; scientific status stays in JSON.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
