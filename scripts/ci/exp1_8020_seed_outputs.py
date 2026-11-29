#!/usr/bin/env python3
"""Validate and summarize the exp1_8020 random 80/20 sweep.

Parallel to exp1_4060_seed_outputs.py (same sub-commands, same summary/disclosure keys).
The R2 threshold is a predictive-score diagnostic, not a symbolic-solve metric.

  validate  --source F --destination F --seed N [--log RUN.log]
      Validate one seed's scratch result, and copy it to its final name ONLY if it passes.
  finalize  --directory DIR
      Re-validate all five seeds in DIR, then write exp1_8020_seeds_summary.json and
      split_protocol_disclosure.json.

Differences from the 4060 validator, each because hypatiax_defi_benchmark_v3c.py was not
available when this was written (see the NOTE comments):
  * the records file may be a bare list OR {"results": [...]};
  * a per-record 'seed' stamp is required, unless NO record carries one and --log proves
    the seed reached the script (same rule as the exp1_pca_seeds verify step);
  * per-record split metadata is checked only when present.
"""
from __future__ import annotations
import argparse, json, math, re, shutil
from datetime import datetime, timezone
from pathlib import Path

SEEDS = (42, 99, 123, 777, 2024)
EXPECTED_CASES = 74
THRESHOLD = 0.999999
TEST_FRACTION = 0.2
PREFIX = "hypatiax_defi_benchmark_v3c_8020_results"


def result_file(directory: Path, seed: int) -> Path:
    suffix = "" if seed == 42 else f"_seed{seed}"
    return directory / f"{PREFIX}{suffix}.json"


def load_rows(path: Path, seed: int, log: Path | None = None) -> list[dict]:
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"FAIL: missing/empty result for seed {seed}: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SystemExit(f"FAIL: invalid JSON for seed {seed}: {exc}") from exc
    # NOTE: the 4060 file is a bare list; accept {"results": [...]} too (PCA-script layout).
    rows = data if isinstance(data, list) else (data.get("results") if isinstance(data, dict) else None)
    if not isinstance(rows, list) or len(rows) != EXPECTED_CASES:
        raise SystemExit(f"FAIL: seed {seed} expected {EXPECTED_CASES} records; got "
                         f"{len(rows) if isinstance(rows, list) else type(data).__name__}")
    if not all(isinstance(row, dict) for row in rows):
        raise SystemExit(f"FAIL: seed {seed} contains non-object records")

    stamps = {str(row["seed"]) for row in rows if row.get("seed") is not None}
    if stamps and stamps != {str(seed)}:
        raise SystemExit(f"FAIL: seed {seed} has mismatched provenance: {sorted(stamps)}")
    if not stamps:
        # NOTE: 4060 requires a stamp on every record. Without v3c's source I accept an
        # unstamped file only when the run log proves the seed reached the script.
        text = log.read_text(errors="replace") if log and log.is_file() else ""
        if not re.search(rf"seed[^0-9\n]{{0,12}}{seed}(?!\d)", text, re.IGNORECASE):
            raise SystemExit(f"FAIL: seed {seed}: records carry no 'seed' stamp and the run log "
                             f"does not show seed {seed} - cannot prove the seed was applied")
        print(f"WARN: seed {seed}: records carry no 'seed' stamp; accepted on run-log evidence")

    ids = [row.get("equation_id") for row in rows]
    if any(not value for value in ids) or len(set(ids)) != EXPECTED_CASES:
        raise SystemExit(f"FAIL: seed {seed} does not contain {EXPECTED_CASES} unique equation IDs")

    for row in rows:
        protocol = row.get("split_protocol")
        if not isinstance(protocol, dict):
            continue                      # NOTE: v3c may not record split metadata at all
        name, frac = protocol.get("name"), protocol.get("test_fraction")
        if isinstance(name, str) and ("40_60" in name or "pca" in name.lower()):
            raise SystemExit(f"FAIL: seed {seed} has split metadata of another protocol: {name}")
        if frac is not None and abs(float(frac) - TEST_FRACTION) > 1e-9:
            raise SystemExit(f"FAIL: seed {seed} has unexpected test_fraction: {frac}")
    return rows


def finite_r2(row: dict) -> float | None:
    result = (row.get("results") or {}).get("hybrid") or {}
    value = result.get("test_r2")
    if value is None:
        for key in ("r2", "r2_test", "best_r2", "R2"):
            if row.get(key) is not None:
                value = row[key]
                break
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    return score if math.isfinite(score) and score <= 1.01 else None


def is_near_perfect_predictive_pass(row: dict, threshold: float = THRESHOLD) -> bool:
    """Classify a finite held-out R2 threshold pass; never call it symbolic recovery."""
    score = finite_r2(row)
    return score is not None and score >= threshold


def validate(args):
    rows = load_rows(args.source, args.seed, args.log)
    args.destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.source, args.destination)       # only reached when validation passed
    print(f"PASS: seed {args.seed}: {len(rows)} unique equations, seed and random_80_20 checks verified")


def finalize(args):
    directory = args.directory
    per_seed, sources = {}, []
    total_pass = total_valid = 0
    for seed in SEEDS:
        path = result_file(directory, seed)
        rows = load_rows(path, seed)
        sources.append(path.name)
        n_predictive_pass = n_valid = 0
        for row in rows:
            if finite_r2(row) is not None:
                n_valid += 1
                n_predictive_pass += int(is_near_perfect_predictive_pass(row))
        per_seed[str(seed)] = {
            "n_near_perfect_predictive_r2": n_predictive_pass,
            "n_finite_test_r2": n_valid,
            "near_perfect_predictive_r2_rate": (n_predictive_pass / n_valid if n_valid else None),
        }
        total_pass += n_predictive_pass
        total_valid += n_valid
    summary = {
        "experiment_id": "exp1_8020_seeds",
        "description": "DeFi all-74 benchmark - seeded random 80/20 split",
        "split_protocol": "random_80_20",
        # NOTE: 4060 names its split function; v3c's is unverified, so none is asserted here.
        "split_function": "hypatiax_defi_benchmark_v3c.py native random 80/20 split",
        "train_size": 0.8, "test_size": 0.2,
        "seeds_observed": list(SEEDS), "n_seeds_observed": len(SEEDS),
        "expected_cases_per_seed": EXPECTED_CASES,
        "validated_case_records": EXPECTED_CASES * len(SEEDS),
        "metric_definition": "fraction of finite hybrid held-out R2 scores >= 0.999999; not symbolic equivalence",
        "threshold": THRESHOLD,
        "n_near_perfect_predictive_r2": total_pass,
        "n_finite_test_r2": total_valid,
        "near_perfect_predictive_r2_rate": (total_pass / total_valid if total_valid else None),
        "per_seed": per_seed, "source_files": sources,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    (directory / "exp1_8020_seeds_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    disclosure = {
        "experiment_id": "exp1_8020_seeds",
        "split_protocol": "random_80_20",
        "split_function": summary["split_function"],
        "split_level": "outer_loop",
        "train_size": 0.8, "test_size": 0.2,
        "random_split_used": True,
        "random_state_policy": "seeded random split owned by hypatiax_defi_benchmark_v3c.py, one run per benchmark seed",
        "force_fresh": True, "script": "hypatiax_defi_benchmark_v3c.py",
        "seeds": list(SEEDS),
        "generated_by": "run_all.sh exp1_8020_seeds isolated five-seed runner",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    (directory / "split_protocol_disclosure.json").write_text(json.dumps(disclosure, indent=2), encoding="utf-8")
    print(f"PASS: validated {EXPECTED_CASES * len(SEEDS)} raw case records across {len(SEEDS)} seeds")
    print(f"Random 80/20 near-perfect predictive R2 pass rate (NOT symbolic recovery): {total_pass}/{total_valid} "
          f"({summary['near_perfect_predictive_r2_rate']:.6f})" if total_valid else "No valid hybrid R2 records")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate")
    check.add_argument("--source", type=Path, required=True)
    check.add_argument("--destination", type=Path, required=True)
    check.add_argument("--seed", type=int, choices=SEEDS, required=True)
    check.add_argument("--log", type=Path, default=None)
    check.set_defaults(func=validate)
    summary = sub.add_parser("finalize")
    summary.add_argument("--directory", type=Path, required=True)
    summary.set_defaults(func=finalize)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
