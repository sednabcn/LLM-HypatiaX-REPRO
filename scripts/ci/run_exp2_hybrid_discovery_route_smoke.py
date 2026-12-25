#!/usr/bin/env python3
"""Artifact-only, three-equation HybridDiscovery route diagnostic.

This is deliberately not an official Exp2 aggregate. Each selected equation is
run in its own isolated output directory and the observed route is reported
without forcing an LLM/PySR outcome or changing scientific gates.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

# Direct script execution sets sys.path[0] to scripts/ci, not the repo root.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hypatiax.protocols.experiment_protocol_benchmark_v2 import FEYNMAN_BY_ID

CASES = (
    {
        "id": "snell_law",
        "domain": "feynman_optics",
        "match": "Snell",
        "equation_id": "I.26.2",
        "description": "LLM-selected candidate in the prior protocol",
        "expected_route_family": "llm_selected",
        "feature_index": "0",
        "expected_direction": "n1",
    },
    {
        "id": "nernst_equation",
        "domain": "feynman_electrochemistry",
        "match": "Nernst",
        "equation_id": "FEY_CHEM_NERNST",
        "description": "PySR selected after LLM proposal attempts in the prior protocol",
        "expected_route_family": "pysr_selected_after_llm",
        "feature_index": "0",
        "expected_direction": "T",
    },
    {
        "id": "double_slit",
        "domain": "feynman_optics",
        "match": "Double-slit",
        "equation_id": "I.37.4",
        "description": "PySR selected with mixed LLM proposal-generation evidence in the prior protocol",
        "expected_route_family": "pysr_selected_with_llm_generation_failure_evidence",
        "feature_index": "joint",
        "expected_direction": "joint",
    },
)
METHOD_NAME = "HybridDiscoverySystem v50_2 (tools)"


def _load_json(path: Path) -> Any:
    def reject_constant(value: str):
        raise ValueError(f"non-standard JSON constant {value!r} in {path}")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)


def _nested_value(metadata: dict, key: str):
    sources = [
        metadata,
        metadata.get("discovery_report"),
        metadata.get("benchmark_provenance"),
        metadata.get("training_only_search_selection"),
    ]
    for source in sources:
        if isinstance(source, dict) and source.get(key) is not None:
            return source[key]
    return None


def validate_case_manifest(cases=CASES) -> None:
    """Fail before any worker cost if a fixed selector is absent or mis-domain."""
    for case in cases:
        equation_id = case["equation_id"]
        equation = FEYNMAN_BY_ID.get(equation_id)
        if equation is None:
            raise ValueError(f"{case['id']}: unknown Feynman equation ID {equation_id!r}")
        expected_domain = case["domain"].removeprefix("feynman_")
        if equation.domain != expected_domain:
            raise ValueError(
                f"{case['id']}: {equation_id} belongs to {equation.domain!r}, "
                f"not expected domain {expected_domain!r}"
            )
        if case["match"].lower() not in equation.description.lower():
            raise ValueError(
                f"{case['id']}: title check {case['match']!r} does not match "
                f"{equation.description!r}"
            )


def summarize_protocol(protocol_path: Path, case: dict) -> dict:
    protocol = _load_json(protocol_path)
    tests = protocol.get("tests") if isinstance(protocol, dict) else None
    if not isinstance(tests, list) or not tests:
        raise ValueError(f"{protocol_path.name}: missing non-empty tests list")
    matching = [
        item for item in tests
        if isinstance(item, dict)
        and item.get("domain") == case["domain"]
        and case["match"].lower() in str(item.get("description", "")).lower()
        and f"[extrap:{case['expected_direction']}]" in str(item.get("description", ""))
    ]
    if len(matching) != 1:
        raise ValueError(
            f"{protocol_path.name}: expected exactly one selected direction for "
            f"{case['match']!r}, found {len(matching)}"
        )

    directions = []
    for item in matching:
        result = (item.get("results") or {}).get(METHOD_NAME)
        if not isinstance(result, dict):
            directions.append({
                "description": item.get("description"),
                "status": "missing_method_record",
            })
            continue
        metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
        telemetry = metadata.get("telemetry") if isinstance(metadata.get("telemetry"), dict) else {}
        raw = metadata.get("raw_component_predictions")
        raw = raw if isinstance(raw, dict) else {}
        component_summary = {}
        for name, component in raw.items():
            component = component if isinstance(component, dict) else {}
            component_summary[name] = {
                "available": component.get("available") is True,
                "sha256": component.get("sha256"),
                "row_count": component.get("row_count"),
                "reason": component.get("reason"),
            }
        directions.append({
            "description": item.get("description"),
            "success": result.get("success"),
            "method_outcome": "success" if result.get("success") is True else "failed_or_unavailable",
            "error": result.get("error") or result.get("failure_reason"),
            "r2": result.get("r2"),
            "extrap_r2_far": item.get("extrap_r2_far"),
            "method_path": metadata.get("method_path"),
            "selected_route": _nested_value(metadata, "selected_route"),
            "selected_candidate_source": _nested_value(metadata, "selected_candidate_source"),
            "llm_provider_called": telemetry.get("llm_provider_called"),
            "llm_attempted": _nested_value(metadata, "llm_attempted"),
            "llm_mode_active": _nested_value(metadata, "llm_mode_active"),
            "llm_proposal_accepted": telemetry.get("llm_proposal_accepted"),
            "pysr_selected": telemetry.get("pysr_selected"),
            "pysr_search_used": telemetry.get("pysr_search_used"),
            "nn_correction_applied": telemetry.get("nn_correction_applied"),
            "route_classification_reason": telemetry.get("route_classification_reason"),
            "raw_component_predictions": component_summary,
        })

    classified = [
        item for item in directions
        if item.get("method_path") not in (None, "unclassified_prediction_path")
    ]
    return {
        "case_id": case["id"],
        "domain": case["domain"],
        "equation_match": case["match"],
        "equation_id": case["equation_id"],
        "prior_protocol_route_hypothesis": case["expected_route_family"],
        "protocol_file": protocol_path.name,
        "direction_count": len(directions),
        "classified_direction_count": len(classified),
        "directions": directions,
    }



def validate_no_llm_contract(directions: list[dict]) -> None:
    """Fail closed unless every observed direction proves that LLM was disabled."""
    violations = [
        direction for direction in directions
        if direction.get("llm_provider_called") is not False
        or direction.get("llm_mode_active") != "none"
    ]
    if violations:
        raise ValueError(
            "no-LLM contract violated: every direction must report "
            "llm_provider_called=false and llm_mode_active='none'; "
            f"observed={violations}"
        )



def validate_route_evidence(directions: list[dict], *, llm_mode: str) -> None:
    """Fail closed when route attribution is absent or contradicts the run mode."""
    if not directions:
        raise ValueError("route evidence unavailable: no protocol directions were recorded")
    violations = []
    for direction in directions:
        classified = direction.get("method_path") not in (
            None, "unclassified_prediction_path"
        )
        source = direction.get("selected_candidate_source")
        valid_source = source in {"pysr_search", "llm_proposal"}
        if llm_mode == "none":
            valid_source = source == "pysr_search"
            classified = classified and direction.get("method_path") == "pysr_only"
        if not classified or not valid_source:
            violations.append(direction)
    if violations:
        raise ValueError(
            "route evidence incomplete or inconsistent with the requested mode; "
            f"llm_mode={llm_mode!r}, observed={violations}"
        )


def run_case(case: dict, args: argparse.Namespace, root: Path) -> dict:
    case_dir = root / case["id"]
    case_dir.mkdir(parents=True, exist_ok=False)
    flat_dir = case_dir / "flat"
    flat_dir.mkdir()
    runner = Path(args.runner).resolve()
    cmd = [
        sys.executable, str(runner),
        "--benchmark", "feynman",
        "--domain", case["domain"],
        "--test", case["equation_id"],
        "--samples", str(args.samples),
        "--methods", "6",
        "--extrap",
        "--extrap-multiplier", "2.0",
        "--extrap-train-frac", "0.8",
        "--extrap-feature-index", str(case["feature_index"]),
        "--pysr-timeout", str(args.pysr_timeout),
        "--method-timeout", str(args.method_timeout),
        "--populations", str(args.populations),
        "--parsimony", "0.01",
        "--noiseless",
        "--no-llm-cache",
        "--threshold", "0.999999",
        "--no-checkpoint",
        "--output-dir", str(case_dir),
    ]
    env = os.environ.copy()
    # Keep the source checkout importable in the child runner as well.
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(REPO_ROOT), existing_pythonpath) if part
    )
    # This helper runs one direct case at a time, not a shard-aware runner.
    # The workflow value is JSON, while legacy runner code splits it on spaces.
    env.pop("SHARD_IDS", None)
    env["HYPATIAX_FLAT_OUTPUT_DIR"] = str(flat_dir)
    env["PYSR_SEED"] = str(args.seed)
    env["EXPERIMENT_SEED"] = str(args.seed)
    env["NN_SEED"] = str(args.seed)
    env["FEYNMAN_SAMPLES"] = str(args.samples)
    env["FEYNMAN_TIMEOUT"] = str(args.pysr_timeout)
    env["METHOD_TIMEOUT"] = str(args.method_timeout)
    env["PYSR_POPULATIONS"] = str(args.populations)
    env["HYPATIAX_DISABLE_HARDCODED"] = "1"
    env["HYPATIAX_DISABLE_PROMPT_HINTS"] = "1"
    env["HYPATIAX_EXP2_HYBRID_USE_LLM"] = "0" if args.llm_mode == "none" else "1"
    print(
        f"[route-smoke] {case['id']} (llm_mode={args.llm_mode}): {' '.join(cmd)}",
        flush=True,
    )
    subprocess.run(cmd, cwd=Path.cwd(), env=env, check=True)

    protocol_files = sorted(case_dir.glob("protocol_core_extrap_*.json"))
    if len(protocol_files) != 1:
        raise RuntimeError(
            f"{case['id']}: expected exactly one protocol JSON, found {len(protocol_files)}"
        )
    summary = summarize_protocol(protocol_files[0], case)
    if args.llm_mode == "none":
        validate_no_llm_contract(summary["directions"])
        validate_route_evidence(summary["directions"], llm_mode=args.llm_mode)
    summary["llm_mode"] = args.llm_mode
    summary["output_dir"] = str(case_dir.relative_to(root))
    summary["benchmark_files"] = sorted(p.name for p in flat_dir.glob("*.json"))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--runner", default="hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py")
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pysr-timeout", type=int, default=1100)
    parser.add_argument("--method-timeout", type=int, default=900)
    parser.add_argument("--populations", type=int, default=30)
    parser.add_argument(
        "--llm-mode", choices=("hybrid", "none"), default="hybrid",
        help="Use the registered hybrid path or explicitly disable all LLM calls.",
    )
    args = parser.parse_args()

    if args.samples < 4 or args.seed != 42:
        raise SystemExit("route smoke requires samples >= 4 and the pre-registered seed 42")
    validate_case_manifest()
    root = Path(args.output_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to reuse non-empty diagnostic output root: {root}")
    results = []
    for case in CASES:
        try:
            # A rejected/unavailable predictor is a diagnostic outcome, not a harness failure.
            results.append(run_case(case, args, root))
        except Exception as exc:
            # Preserve case-level harness failures and continue through the fixed manifest.
            results.append({
                "case_id": case["id"],
                "domain": case["domain"],
                "equation_id": case["equation_id"],
                "prior_protocol_route_hypothesis": case["expected_route_family"],
                "case_status": "harness_error",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "direction_count": 0,
                "classified_direction_count": 0,
                "directions": [],
            })

    payload = {
        "schema_version": "exp2_hybrid_discovery_route_smoke_v1",
        "diagnostic_only": True,
        "official_benchmark": False,
        "seed": args.seed,
        "samples": args.samples,
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "git_sha": os.environ.get("GITHUB_SHA"),
        "workflow": os.environ.get("GITHUB_WORKFLOW"),
        "method": METHOD_NAME,
        "llm_mode": args.llm_mode,
        "cases": results,
        "summary": {
            "case_count": len(results),
            "case_harness_error_count": sum(x.get("case_status") == "harness_error" for x in results),
            "method_failure_direction_count": sum(
                1 for case_result in results for direction in case_result.get("directions", [])
                if direction.get("success") is not True
            ),
            "classified_direction_count": sum(x["classified_direction_count"] for x in results),
            "direction_count": sum(x["direction_count"] for x in results),
            "unclassified_direction_count": sum(
                x["direction_count"] - x["classified_direction_count"] for x in results
            ),
        },
    }
    (root / "route_smoke_summary.json").write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload["summary"], sort_keys=True), flush=True)
    if args.llm_mode == "none":
        summary = payload["summary"]
        if (
            summary["case_harness_error_count"]
            or summary["method_failure_direction_count"]
            or summary["unclassified_direction_count"]
        ):
            raise SystemExit(
                "no-LLM route smoke failed closed: "
                + json.dumps(summary, sort_keys=True)
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
