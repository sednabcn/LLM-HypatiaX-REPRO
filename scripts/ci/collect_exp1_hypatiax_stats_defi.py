#!/usr/bin/env python3
"""Collect already-committed DeFi family/seed payloads without running experiments.

The collector is intentionally read-only with respect to experiment execution.
It validates each selected file independently, reports missing combinations,
and writes a deterministic collection manifest plus combined records.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SEEDS = (42, 99, 123, 777, 2024)
FAMILIES = ("A", "B", "C", "D")
ARMS = ("pysr_only", "hypatia", "hypatia_nollm")


def _reject_constant(token: str):
    raise ValueError(f"non-standard JSON numeric token: {token}")


def _finite_float(token: str):
    value = float(token)
    if not __import__("math").isfinite(value):
        raise ValueError(f"non-finite JSON number: {token}")
    return value


def _read_json(path: Path):
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"missing or empty JSON file: {path}")
    return json.loads(
        path.read_text(encoding="utf-8"),
        parse_constant=_reject_constant,
        parse_float=_finite_float,
    )


def _catalogue():
    import importlib.util
    source = Path(__file__).resolve().parents[2] / (
        "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py"
    )
    spec = importlib.util.spec_from_file_location("defi_collection_catalogue", source)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load canonical DeFi catalogue: {source}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._get_test_cases()


def _filename(split: str, seed: int, family: str) -> str:
    return f"exp1_hypatiax_stats_{split}-seed-{seed}--family-{family}.json"


def _validate_payload(payload, split: str, seed: int, family: str, expected_cases):
    label = f"seed={seed}, family={family}"
    expected = {
        "seed": seed,
        "family": family,
        "split_protocol": f"pca_{split}_pc1",
        "expected_seeds": list(SEEDS),
        "arms": list(ARMS),
        "equation_count": len(expected_cases),
        "record_count": len(expected_cases) * len(ARMS),
        "family_case_names": expected_cases,
    }
    for key, value in expected.items():
        if payload.get(key) != value:
            raise ValueError(
                f"{label}: {key} mismatch; expected {value!r}, got {payload.get(key)!r}"
            )
    if not isinstance(payload.get("run_config"), dict) or not payload["run_config"]:
        raise ValueError(f"{label}: missing run_config provenance")
    environment = payload.get("environment")
    if not isinstance(environment, dict) or not environment.get("catalogue_sha256"):
        raise ValueError(f"{label}: missing catalogue/environment provenance")
    records = payload.get("records")
    if not isinstance(records, list) or len(records) != len(expected_cases) * len(ARMS):
        raise ValueError(f"{label}: records must contain exactly three arms per case")
    wanted = {(case, arm) for case in expected_cases for arm in ARMS}
    observed = set()
    for index, row in enumerate(records):
        if not isinstance(row, dict):
            raise ValueError(f"{label}: record[{index}] must be an object")
        if row.get("seed") != seed:
            raise ValueError(f"{label}: record[{index}] seed mismatch")
        key = (str(row.get("equation_id")), str(row.get("arm")))
        if key in observed:
            raise ValueError(f"{label}: duplicate equation/arm record {key}")
        observed.add(key)
        if key not in wanted:
            raise ValueError(f"{label}: unexpected equation/arm record {key}")
        if row.get("equation_specific_candidate_shortcut") is not False:
            raise ValueError(f"{label}: equation-specific candidate shortcut must be disabled")
        if row.get("llm_enabled") is not (row.get("arm") == "hypatia"):
            raise ValueError(f"{label}: LLM-enabled flag disagrees with arm")
        if row.get("status") not in {"completed", "failed"}:
            raise ValueError(f"{label}: invalid terminal status in record {key}")
    if observed != wanted:
        missing = sorted(wanted - observed)
        raise ValueError(f"{label}: missing equation/arm records: {missing[:8]}")


def collect(results_root: Path, output_dir: Path, split: str,
            seeds=None, families=None, catalogue=None):
    if split not in {"4060", "8020"}:
        raise ValueError("split must be 4060 or 8020")
    selected_seeds = list(SEEDS if seeds is None else seeds)
    selected_families = list(FAMILIES if families is None else [str(x).upper() for x in families])
    if not selected_seeds or any(seed not in SEEDS for seed in selected_seeds):
        raise ValueError(f"seeds must be selected from {SEEDS}")
    if not selected_families or any(family not in FAMILIES for family in selected_families):
        raise ValueError(f"families must be selected from {FAMILIES}")
    if len(set(selected_seeds)) != len(selected_seeds) or len(set(selected_families)) != len(selected_families):
        raise ValueError("duplicate seed or family selection")
    catalogue = _catalogue() if catalogue is None else catalogue
    from hypatiax.experiments.benchmarks.defi_stats_families import cases_for_family
    records, files, missing, errors = [], [], [], []
    for seed in selected_seeds:
        for family in selected_families:
            path = results_root / _filename(split, seed, family)
            if not path.is_file():
                missing.append({"seed": seed, "family": family, "file": path.name})
                continue
            try:
                payload = _read_json(path)
                expected_cases = [str(item["name"]) for item in cases_for_family(catalogue, family)]
                _validate_payload(payload, split, seed, family, expected_cases)
            except Exception as exc:
                errors.append({"seed": seed, "family": family, "file": path.name, "error": str(exc)})
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            files.append({
                "seed": seed, "family": family, "file": path.name,
                "sha256": digest, "bytes": path.stat().st_size,
                "record_count": len(payload["records"]),
                "case_count": payload["equation_count"],
                "run_config": payload["run_config"],
                "environment": payload["environment"],
            })
            records.extend(payload["records"])
    complete = not missing and not errors
    manifest = {
        "schema_version": 1,
        "experiment_id": f"exp1_hypatiax_stats_{split}_seeds",
        "split": split,
        "selected_seeds": selected_seeds,
        "selected_families": selected_families,
        "expected_combinations": len(selected_seeds) * len(selected_families),
        "collected_combinations": len(files),
        "missing_combinations": missing,
        "invalid_combinations": errors,
        "complete": complete,
        "validated": not errors,
        "files": files,
        "record_count": len(records),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "collection_manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (output_dir / "collected_records.json").write_text(
        json.dumps(records, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("4060", "8020"), required=True)
    parser.add_argument("--results-root", type=Path, required=True,
                        help="Directory containing the committed *-seed-N--family-X.json files.")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=SEEDS,
                        help="Collect one seed across selected families; omit for all five seeds.")
    parser.add_argument("--family", choices=("all", *FAMILIES), default="all",
                        help="Collect one family across selected seeds, or all A-D.")
    parser.add_argument("--require-complete", action="store_true",
                        help="Return nonzero if any requested file is missing or invalid.")
    args = parser.parse_args()
    result = collect(
        args.results_root, args.output_dir, args.split,
        seeds=[args.seed] if args.seed is not None else None,
        families=None if args.family == "all" else [args.family],
    )
    print(json.dumps(result, indent=2))
    if args.require_complete and not result["complete"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
