#!/usr/bin/env python3
"""Artifact-only, single-case Bose-Einstein HybridDiscovery v50.2 verification.

This is a separate fixed diagnostic so the six-direction closure manifest stays
immutable. It executes only the pre-registered Bose-Einstein frequency direction.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hypatiax.protocols.experiment_protocol_benchmark_v2 import FEYNMAN_BY_ID
from run_exp2_hybrid_discovery_v502_closure import run_case

CASE = {
    "id": "bose_einstein_f",
    "domain": "feynman_quantum",
    "match": "Bose-Einstein",
    "equation_id": "III.4.33",
    "description": "Max/Min parser and physical-constant regression after subprocess stdout repair",
    "expected_route_family": "diagnostic_only",
    "feature_index": "0",
    "expected_direction": "f",
}
METHOD_NAME = "HybridDiscoverySystem v50_2 (tools)"

def validate_fixed_case() -> None:
    equation = FEYNMAN_BY_ID.get(CASE["equation_id"])
    if equation is None:
        raise ValueError(f"unknown equation ID {CASE['equation_id']!r}")
    if equation.domain != "quantum":
        raise ValueError(f"{CASE['equation_id']} is in {equation.domain!r}, expected 'quantum'")
    if CASE["match"].lower() not in equation.description.lower():
        raise ValueError(f"equation title mismatch: {equation.description!r}")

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
        raise SystemExit("Bose-Einstein smoke is fixed to samples=200 and seed=42")
    validate_fixed_case()
    root = Path(args.output_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to reuse non-empty diagnostic output root: {root}")
    try:
        result = run_case(CASE, args, root)
    except Exception as exc:
        result = {
            "case_id": CASE["id"],
            "domain": CASE["domain"],
            "equation_id": CASE["equation_id"],
            "case_status": "harness_error",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "direction_count": 0,
            "classified_direction_count": 0,
            "directions": [],
        }
    payload = {
        "schema_version": "exp2_hybrid_discovery_v502_bose_smoke_v1",
        "diagnostic_only": True,
        "official_benchmark": False,
        "closure_scope": "single_pre_registered_bose_einstein_frequency_direction",
        "seed": args.seed,
        "samples": args.samples,
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "git_sha": os.environ.get("GITHUB_SHA"),
        "workflow": os.environ.get("GITHUB_WORKFLOW"),
        "method": METHOD_NAME,
        "case": result,
        "summary": {
            "case_count": 1,
            "case_harness_error_count": int(result.get("case_status") == "harness_error"),
            "direction_count": result.get("direction_count", 0),
            "classified_direction_count": result.get("classified_direction_count", 0),
        },
    }
    (root / "bose_smoke_summary.json").write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\\n", encoding="utf-8"
    )
    print(json.dumps(payload["summary"], sort_keys=True), flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
