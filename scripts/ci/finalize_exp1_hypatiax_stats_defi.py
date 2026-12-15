#!/usr/bin/env python3
"""Finalize an automatic DeFi A-D campaign from its cumulative checkpoint.

This is the single orchestration entry point for Family D: verify checkpoint
provenance and coverage, run the unchanged strict statistical aggregator,
validate its products, and persist an explicit campaign status document.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("pysr_only", "hypatia", "hypatia_nollm")
FAMILIES = ("A", "B", "C", "D")


def _load_aggregator():
    path = Path(__file__).resolve().with_name("aggregate_exp1_hypatiax_stats_defi.py")
    spec = importlib.util.spec_from_file_location("defi_strict_aggregator", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load strict aggregator from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_json(path: Path):
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"missing or empty required JSON: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _validate_checkpoint(root: Path, split: str, run_id: str, experiment_id: str):
    checkpoint_path = root / f"checkpoint_manifest_{split}.json"
    checkpoint = _read_json(checkpoint_path)
    expected_protocol = f"pca_{split}_pc1"
    required = {
        "validated": True,
        "defi_stats_run_id": run_id,
        "split_protocol": expected_protocol,
        "families_completed": list(FAMILIES),
        "expected_seeds": list(SEEDS),
        "expected_total_cases": 74,
        "expected_case_count": 74,
    }
    for key, value in required.items():
        if checkpoint.get(key) != value:
            raise ValueError(
                f"checkpoint manifest {key} mismatch: expected {value!r}, "
                f"got {checkpoint.get(key)!r}"
            )
    case_map = checkpoint.get("family_case_names")
    if not isinstance(case_map, dict) or tuple(case_map) != FAMILIES:
        raise ValueError("checkpoint family case map must contain A, B, C, D in order")
    all_cases = [case for family in FAMILIES for case in case_map[family]]
    if len(all_cases) != 74 or len(set(all_cases)) != 74:
        raise ValueError("checkpoint family case map must contain 74 unique cases")

    for seed in SEEDS:
        path = root / f"seed{seed}" / f"exp1_hypatiax_stats_{split}_seed{seed}.json"
        payload = _read_json(path)
        checks = {
            "seed": seed,
            "split_protocol": expected_protocol,
            "family": "D",
            "families_completed": list(FAMILIES),
            "family_case_names": case_map,
            "defi_stats_run_id": run_id,
            "family_manifest_sha256": checkpoint.get("family_manifest_sha256"),
            "equation_count": 74,
            "record_count": 74 * len(ARMS),
        }
        for key, value in checks.items():
            if payload.get(key) != value:
                raise ValueError(
                    f"seed {seed} checkpoint {key} mismatch: expected {value!r}, "
                    f"got {payload.get(key)!r}"
                )
        if tuple(payload.get("arms", ())) != ARMS:
            raise ValueError(f"seed {seed}: arm registry mismatch")
    return checkpoint


def finalize(root: Path, split: str, run_id: str, experiment_id: str):
    root.mkdir(parents=True, exist_ok=True)
    status_path = root / "campaign_status.json"
    status = {
        "schema_version": 1,
        "campaign_id": run_id,
        "experiment_id": experiment_id,
        "split": split,
        "state": "family_checkpoint_pending",
        "state_history": ["family_checkpoint_pending"],
        "families_completed": [],
        "expected_seeds": list(SEEDS),
        "expected_equations": 74,
        "expected_arms": list(ARMS),
        "expected_arm_records": 74 * len(SEEDS) * len(ARMS),
    }
    def save_state(state):
        status["state"] = state
        status["state_history"].append(state)
        status_path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")

    status_path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    try:
        _validate_checkpoint(root, split, run_id, experiment_id)
        status["families_completed"] = list(FAMILIES)
        save_state("family_checkpoint_complete")
        save_state("aggregate_pending")
        aggregator = _load_aggregator()
        summary = aggregator.aggregate(
            root, split, experiment_id=experiment_id
        )

        manifest_name = (
            f"exp1_hypatiax_stats_{split}_manifest.json"
            if experiment_id == f"exp1_hypatiax_stats_{split}_seeds"
            else f"{experiment_id}_manifest.json"
        )
        output_name = (
            f"exp1_hypatiax_stats_{split}_multiseed"
            if experiment_id == f"exp1_hypatiax_stats_{split}_seeds"
            else f"{experiment_id}_multiseed"
        )
        manifest = _read_json(root / manifest_name)
        persisted_summary = _read_json(root / output_name / "summary.json")
        for label, payload in (("manifest", manifest), ("summary", persisted_summary)):
            expected = {
                "validated": True,
                "experiment_id": experiment_id,
                "expected_seeds": list(SEEDS),
                "expected_equations": 74,
                "expected_arm_records": status["expected_arm_records"],
                "observed_arm_records": status["expected_arm_records"],
                "validation_errors": [],
            }
            for key, value in expected.items():
                if payload.get(key) != value:
                    raise ValueError(
                        f"{label} {key} mismatch: expected {value!r}, "
                        f"got {payload.get(key)!r}"
                    )
        for filename in ("report.md", "case_seed_records.csv"):
            artifact = root / output_name / filename
            if not artifact.is_file() or artifact.stat().st_size == 0:
                raise ValueError(f"missing or empty aggregate artifact: {artifact}")
        if summary.get("validated") is not True:
            raise ValueError("strict aggregator did not return a validated summary")

        save_state("aggregate_complete")
        save_state("aggregate_complete")
        status.update({
            "aggregate_validated": True,
            "aggregate_manifest": manifest_name,
            "aggregate_summary": f"{output_name}/summary.json",
            "aggregate_report": f"{output_name}/report.md",
            "case_seed_records": f"{output_name}/case_seed_records.csv",
        })
        status["state"] = "campaign_complete"
        status["state_history"].append("campaign_complete")
        status_path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(status, indent=2))
        return status
    except Exception as exc:
        status.update({"state": "aggregate_failed", "error": str(exc)})
        status["state_history"].append("aggregate_failed")
        status_path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("4060", "8020"), required=True)
    parser.add_argument("--checkpoint-root", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--experiment-id", required=True)
    args = parser.parse_args()
    finalize(args.checkpoint_root, args.split, args.run_id, args.experiment_id)


if __name__ == "__main__":
    main()
