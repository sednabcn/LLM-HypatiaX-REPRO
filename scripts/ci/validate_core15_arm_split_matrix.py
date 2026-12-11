#!/usr/bin/env python3
"""Strictly validate and merge the 12-child Core-15 arm × split matrix.

This is an experiment-data validator, not a statistical analysis step. It never
fills missing records from historical checkpoints and never runs exp1_stats_*.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ARMS = ("pysr_only", "hypatia_nollm", "hypatia")
PROTOCOLS = ("random_8020", "random_4060", "pca_8020", "pca_4060")
SEEDS = (42, 99, 123, 777, 2024)
EQUATION_IDS = tuple(str(i) for i in range(15))


def _read(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def validate_matrix(matrix_root: Path, output_dir: Path) -> dict:
    validated = []
    for protocol in PROTOCOLS:
        for arm in ARMS:
            child_dir = matrix_root / protocol / arm
            child_manifest_path = child_dir / "core15_arm_split_child_complete.json"
            child = _read(child_manifest_path)
            expected_child = {
                "status": "complete", "arm": arm, "split_protocol": protocol,
                "seeds": list(SEEDS), "seed_workers_expected": 5,
                "seed_workers_complete": 5,
            }
            for key, expected in expected_child.items():
                if child.get(key) != expected:
                    raise ValueError(
                        f"{child_manifest_path}: {key}={child.get(key)!r}, expected {expected!r}"
                    )
            child_workers = child.get("workers")
            if not isinstance(child_workers, list) or len(child_workers) != len(SEEDS):
                raise ValueError(f"{child_manifest_path}: expected five worker manifest records")
            if sorted(w.get("seed") for w in child_workers if isinstance(w, dict)) != list(SEEDS):
                raise ValueError(f"{child_manifest_path}: child manifest seed list is incomplete or duplicated")
            child_workers_by_seed = {}
            for worker in child_workers:
                if (not isinstance(worker, dict) or worker.get("status") != "complete"
                        or worker.get("arm") != arm or worker.get("split_protocol") != protocol
                        or worker.get("equations_expected") != 15
                        or worker.get("equations_terminal") != 15):
                    raise ValueError(f"{child_manifest_path}: invalid child worker manifest entry")
                worker_seed = worker.get("seed")
                if not isinstance(worker_seed, int) or worker_seed not in SEEDS:
                    raise ValueError(f"{child_manifest_path}: invalid child worker seed {worker_seed!r}")
                if worker_seed in child_workers_by_seed:
                    raise ValueError(f"{child_manifest_path}: duplicate child worker seed {worker_seed}")
                child_workers_by_seed[worker_seed] = worker
            for seed in SEEDS:
                worker_dir = child_dir / f"seed{seed}"
                marker_path = worker_dir / "core15_arm_worker_complete.json"
                checkpoint_path = worker_dir / "exp1_ablation_checkpoint.json"
                marker = _read(marker_path)
                expected_marker = {
                    "status": "complete", "arm": arm, "split_protocol": protocol,
                    "seed": seed, "equations_expected": 15, "equations_terminal": 15,
                }
                for key, expected in expected_marker.items():
                    if marker.get(key) != expected:
                        raise ValueError(
                            f"{marker_path}: {key}={marker.get(key)!r}, expected {expected!r}"
                        )
                checkpoint = _read(checkpoint_path)
                archived_manifest = checkpoint.get("__reproducibility_manifest__")
                if not isinstance(archived_manifest, dict):
                    raise ValueError(f"{checkpoint_path}: missing reproducibility manifest")
                fingerprint = archived_manifest.get("fingerprint_sha256")
                if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
                    raise ValueError(f"{checkpoint_path}: invalid manifest fingerprint")
                experiment_config = archived_manifest.get("experiment_config")
                shared_conditions = (
                    experiment_config.get("conditions")
                    if isinstance(experiment_config, dict) else None
                )
                if (not isinstance(shared_conditions, list)
                        or set(shared_conditions) != set(ARMS)
                        or len(shared_conditions) != len(ARMS)
                        or experiment_config.get("worker_condition") is not None):
                    raise ValueError(
                        f"{checkpoint_path}: arm worker manifest must declare the shared three-arm "
                        "protocol and keep worker_condition out of shared provenance"
                    )
                if marker.get("reproducibility_fingerprint") != fingerprint:
                    raise ValueError(f"{marker_path}: reproducibility fingerprint differs from checkpoint")
                child_worker = child_workers_by_seed.get(seed)
                if (not isinstance(child_worker, dict)
                        or child_worker.get("reproducibility_fingerprint") != fingerprint
                        or child_worker.get("seed") != seed):
                    raise ValueError(
                        f"{child_manifest_path}: seed {seed} child record does not match its worker checkpoint"
                    )
                rows = {}
                for eq_id in EQUATION_IDS:
                    row = checkpoint.get(eq_id)
                    if not isinstance(row, dict):
                        raise ValueError(f"{checkpoint_path}: missing equation ID {eq_id}")
                    if row.get("_protocol_signature") != fingerprint:
                        raise ValueError(f"{checkpoint_path}: equation {eq_id} protocol signature mismatch")
                    result = row.get(arm)
                    if not isinstance(result, dict) or result.get("completed") is not True:
                        raise ValueError(f"{checkpoint_path}: equation {eq_id} has no terminal {arm} record")
                    if not isinstance(row.get("dataset_fingerprint"), dict):
                        raise ValueError(f"{checkpoint_path}: equation {eq_id} lacks dataset fingerprint")
                    unexpected_arms = [
                        other for other in ARMS
                        if other != arm and isinstance(row.get(other), dict)
                    ]
                    if unexpected_arms:
                        raise ValueError(
                            f"{checkpoint_path}: equation {eq_id} contains results for unassigned arms {unexpected_arms}"
                        )
                    rows[eq_id] = row
                validated.append((protocol, arm, seed, checkpoint_path, archived_manifest, rows))

    # Merge arms only after all 60 worker checkpoints have independently passed.
    merged_paths = []
    for protocol in PROTOCOLS:
        for seed in SEEDS:
            group = [item for item in validated if item[0] == protocol and item[2] == seed]
            manifests = [item[4] for item in group]
            if len(group) != len(ARMS) or any(m != manifests[0] for m in manifests[1:]):
                raise ValueError(f"{protocol}/seed{seed}: arm workers have inconsistent manifests")
            merged = {"__reproducibility_manifest__": manifests[0],
                      "__matrix_metadata__": {"protocol": protocol, "seed": seed,
                                              "arms": list(ARMS), "equations": 15}}
            for eq_id in EQUATION_IDS:
                source_rows = [item[5][eq_id] for item in group]
                fingerprints = [row["dataset_fingerprint"] for row in source_rows]
                if any(fp != fingerprints[0] for fp in fingerprints[1:]):
                    raise ValueError(f"{protocol}/seed{seed}/equation{eq_id}: arm dataset fingerprints differ")
                combined = {key: value for key, value in source_rows[0].items() if key not in ARMS}
                for arm, row in zip(ARMS, source_rows):
                    if arm in combined:
                        raise ValueError(f"{protocol}/seed{seed}/equation{eq_id}: duplicate arm {arm}")
                    combined[arm] = row[arm]
                merged[eq_id] = combined
            dest = output_dir / protocol / f"seed{seed}" / "exp1_ablation_checkpoint.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
            merged_paths.append(str(dest))

    summary = {"schema_version": 1, "status": "complete",
               "children_expected": 12, "children_validated": 12,
               "seed_workers_expected": 60, "seed_workers_validated": 60,
               "arms": list(ARMS), "split_protocols": list(PROTOCOLS),
               "seeds": list(SEEDS), "equations_per_worker": 15,
               "merged_checkpoints": merged_paths,
               "statistics_executed": False}
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "core15_matrix_validation.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    summary = validate_matrix(args.matrix_root, args.output_dir)
    print("Validated 12 arm×split children, 60 seed workers, 900 equation-arm-split-seed evaluations.")
    print(f"Merged checkpoints: {len(summary['merged_checkpoints'])}")
    print("exp1_stats_* remains blocked; this command performs validation only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
