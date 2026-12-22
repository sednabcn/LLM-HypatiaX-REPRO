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
    _json_safe,
    validate_manifest,
)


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
            "nested_structure_evidence_enabled": True,
            "fold_subtree_composition_enabled": True,
            "minimum_subtree_recurrence": 2,
            "maximum_composed_candidates": 24,
            "maximum_composition_tree_nodes": 24,
            "far_test_data_used_for_generation_or_selection": False,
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
