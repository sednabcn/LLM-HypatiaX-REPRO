#!/usr/bin/env python3
"""Evaluate a historical automatic DeFi family-D checkpoint with strict inference."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

SEEDS = (42, 99, 123, 777, 2024)
EXPERIMENT_ID = "exp1_hypatiax_stats_4060_seeds"
EXPECTED_CAMPAIGN_ID = "defi74-auto-4060-49375238503"


def _load_aggregator():
    path = Path(__file__).with_name("aggregate_exp1_hypatiax_stats_defi.py")
    spec = importlib.util.spec_from_file_location("defi_stats_aggregator", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load strict aggregator: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def evaluate(results_root: Path, source_run_id: int, expected_campaign_id: str):
    results_root = results_root.resolve()
    manifest_path = results_root / "checkpoint_manifest_4060.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing checkpoint manifest: {manifest_path}")
    checkpoint = json.loads(manifest_path.read_text(encoding="utf-8"))

    required = {
        "validated": True,
        "defi_stats_run_id": expected_campaign_id,
        "split_protocol": "pca_4060_pc1",
        "families_completed": ["A", "B", "C", "D"],
        "expected_seeds": list(SEEDS),
        "expected_total_cases": 74,
        "expected_case_count": 74,
    }
    for key, value in required.items():
        if checkpoint.get(key) != value:
            raise ValueError(
                f"checkpoint manifest {key} mismatch: "
                f"expected {value!r}, got {checkpoint.get(key)!r}"
            )

    for seed in SEEDS:
        path = results_root / f"seed{seed}" / f"exp1_hypatiax_stats_4060_seed{seed}.json"
        if not path.is_file():
            raise FileNotFoundError(f"missing seed {seed} payload: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("seed") != seed:
            raise ValueError(f"seed payload mismatch in {path}")
        if payload.get("defi_stats_run_id") != expected_campaign_id:
            raise ValueError(f"campaign ID mismatch in {path}")
        if payload.get("families_completed") != ["A", "B", "C", "D"]:
            raise ValueError(f"seed {seed} is not a cumulative A-D checkpoint")
        if payload.get("equation_count") != 74 or payload.get("record_count") != 222:
            raise ValueError(f"seed {seed} does not contain 74 cases x 3 arms")

    # This strict aggregator is the authoritative validation and inference path.
    summary = _load_aggregator().aggregate(
        results_root, "4060", experiment_id=EXPERIMENT_ID
    )
    provenance = {
        "source_workflow_run_id": source_run_id,
        "source_campaign_id": expected_campaign_id,
        "source_checkpoint_manifest": "checkpoint_manifest_4060.json",
        "source_checkpoint_validated": True,
        "families_completed": ["A", "B", "C", "D"],
        "seeds": list(SEEDS),
        "split_protocol": "pca_4060_pc1",
        "experiment_id": EXPERIMENT_ID,
        "inference": summary["inference"],
    }
    (results_root / "evaluation_provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    summary_path = results_root / "exp1_hypatiax_stats_4060_multiseed" / "summary.json"
    summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
    summary_data["evaluation_provenance"] = provenance
    summary_path.write_text(
        json.dumps(summary_data, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    report_path = summary_path.parent / "report.md"
    with report_path.open("a", encoding="utf-8") as report:
        report.write(
            "\n## Source and validation provenance\n\n"
            f"- Source workflow run: [{source_run_id}]"
            f"(https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/{source_run_id})\n"
            f"- Campaign: `{expected_campaign_id}`\n"
            "- Checkpoint: validated cumulative A-D manifest; five required seeds; "
            "74 equations and three arms per seed.\n"
            "- Inference: equation-family cluster bootstrap and two-sided "
            "equation-family sign-flip permutation.\n"
        )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--source-run-id", type=int, required=True)
    parser.add_argument("--expected-campaign-id", default=EXPECTED_CAMPAIGN_ID)
    args = parser.parse_args()
    evaluate(args.results_root, args.source_run_id, args.expected_campaign_id)


if __name__ == "__main__":
    main()
