#!/usr/bin/env python3
"""Archive only the prior Exp2 Feynman extrapolation outputs and resume state.

The benchmark stores per-domain checkpoints in comparison_results/ while its
result bundle lives in comparison_results/feynman-tests/exp2_extrap. Keep the
archive outside both active locations and never touch another experiment.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil

DOMAINS = (
    "feynman_biology",
    "feynman_chemistry",
    "feynman_electrochemistry",
    "feynman_electromagnetism",
    "feynman_electrostatics",
    "feynman_magnetism",
    "feynman_mechanics",
    "feynman_optics",
    "feynman_probability",
    "feynman_quantum",
    "feynman_thermodynamics",
)


def archive_state(repo_root: Path, results_root: Path) -> Path | None:
    repo_root = repo_root.resolve()
    results_root = results_root.resolve()
    active_results = results_root / "comparison_results/feynman-tests/exp2_extrap"
    checkpoint_root = repo_root / "hypatiax/data/results/comparison_results"
    checkpoints = [
        checkpoint_root / f"feynman_extrap_checkpoint_{domain}{suffix}"
        for domain in DOMAINS
        for suffix in (".json", ".tmp")
    ]

    existing_checkpoints = [path for path in checkpoints if path.is_file()]
    has_results = active_results.exists()
    if not has_results and not existing_checkpoints:
        print("Exp2 Feynman extrap archive: nothing to move; active state is already clean.")
        return None

    archive_parent = results_root / "archive/exp2_feynman_extrap"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    archive = archive_parent / stamp
    archive.mkdir(parents=True, exist_ok=False)

    if has_results:
        destination = archive / "results"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(active_results), str(destination))
        print(f"Archived old Exp2 extrap results: {destination}")

    if existing_checkpoints:
        checkpoint_archive = archive / "checkpoints"
        checkpoint_archive.mkdir(parents=True, exist_ok=True)
        for source in existing_checkpoints:
            shutil.move(str(source), str(checkpoint_archive / source.name))
        print(f"Archived {len(existing_checkpoints)} Exp2 extrap checkpoint file(s): {checkpoint_archive}")

    print(f"Exp2 Feynman extrap archive complete: {archive}")
    return archive


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--results-root", type=Path, required=True)
    args = parser.parse_args()
    archive_state(args.repo_root, args.results_root)


if __name__ == "__main__":
    main()
