#!/usr/bin/env python3
"""Fail fast when a DeFi A-D family changes the campaign search budget."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

FAMILIES = ("A", "B", "C", "D")
FILENAME = "exp1_hypatiax_stats_{split}_seed{seed}.json"
CONFIG_FIELDS = {
    "niterations": "iterations",
    "populations": "populations",
    "pysr_timeout_seconds": "timeout",
}


def validate(checkpoint_root: Path, family: str, split: str, seed: int,
             run_id: str, niterations: int, populations: int, timeout: int):
    family = str(family).upper()
    if family not in FAMILIES:
        raise ValueError(f"family must be one of {FAMILIES}")
    if split not in {"4060", "8020"}:
        raise ValueError("split must be 4060 or 8020")
    if family == "A":
        return {"family": "A", "predecessor": None, "validated": True}

    index = FAMILIES.index(family)
    predecessor = FAMILIES[index - 1]
    path = Path(checkpoint_root) / f"seed{int(seed)}" / FILENAME.format(
        split=split, seed=int(seed)
    )
    if not path.is_file():
        raise FileNotFoundError(
            f"family {family} requires the committed family {predecessor} "
            f"checkpoint for seed {seed}: {path}"
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    expected_completed = list(FAMILIES[:index])
    if payload.get("family") != predecessor:
        raise ValueError(
            f"seed {seed}: family {family} requires predecessor {predecessor}; "
            f"cumulative campaign checkpoint identifies family {payload.get('family')!r}. "
            f"Legacy per-case checkpoints are not valid substitutes; complete and "
            f"successfully merge Family {predecessor} for this seed before starting "
            f"Family {family}."
        )
    if payload.get("families_completed") != expected_completed:
        raise ValueError(
            f"seed {seed}: family {family} requires completed families "
            f"{expected_completed}; checkpoint has {payload.get('families_completed')!r}"
        )
    if payload.get("defi_stats_run_id") != run_id:
        raise ValueError(f"seed {seed}: predecessor checkpoint run_id mismatch")

    requested = {
        "niterations": int(niterations),
        "populations": int(populations),
        "pysr_timeout_seconds": int(timeout),
    }
    recorded = payload.get("run_config")
    if not isinstance(recorded, dict):
        raise ValueError(f"seed {seed}: predecessor checkpoint has no run_config")
    mismatches = []
    for key, label in CONFIG_FIELDS.items():
        actual = recorded.get(key)
        if actual != requested[key]:
            mismatches.append(
                f"{label}: requested {requested[key]}, checkpoint {actual!r}"
            )
    if mismatches:
        details = "; ".join(mismatches)
        raise ValueError(
            f"seed {seed}: family {family} configuration does not match "
            f"committed family {predecessor} checkpoint ({details}). "
            "Re-dispatch this family using the predecessor's iterations, "
            "populations, and timeout values. Do not merge mixed-budget families."
        )
    return {
        "family": family,
        "predecessor": predecessor,
        "seed": int(seed),
        "run_id": run_id,
        "validated": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-root", type=Path, required=True)
    parser.add_argument("--family", choices=FAMILIES, required=True)
    parser.add_argument("--split", choices=("4060", "8020"), required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--niterations", type=int, required=True)
    parser.add_argument("--populations", type=int, required=True)
    parser.add_argument("--timeout", type=int, required=True)
    args = parser.parse_args()
    result = validate(
        args.checkpoint_root, args.family, args.split, args.seed, args.run_id,
        args.niterations, args.populations, args.timeout,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
