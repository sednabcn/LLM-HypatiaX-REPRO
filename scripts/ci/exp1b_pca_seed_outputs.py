#!/usr/bin/env python3
"""Validate and summarize isolated all-74 exp1b_pca five-seed benchmark outputs."""
from __future__ import annotations

import argparse
import ast
import json
import math
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SEEDS = (42, 99, 123, 777, 2024)
EXPECTED_CASES = 74
THRESHOLD = 0.999999
SPLIT_NAME = "pca_40_60_pc1"


def result_file(directory: Path, seed: int) -> Path:
    return directory / f"hypatiax_defi_benchmark_pca_results_seed{seed}.json"


def expected_equation_ids() -> tuple[str, ...]:
    """Read the canonical 74-case names without importing the heavy benchmark."""
    root = Path(__file__).resolve().parents[2]
    source = root / "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py"
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    function = next(
        (node for node in tree.body if isinstance(node, ast.FunctionDef)
         and node.name == "_get_test_cases"),
        None,
    )
    if function is None:
        raise ValueError(f"canonical DeFi catalogue has no _get_test_cases(): {source}")
    returned = next((node for node in function.body if isinstance(node, ast.Return)), None)
    if returned is None:
        raise ValueError(f"canonical DeFi catalogue has no literal return: {source}")
    cases = ast.literal_eval(returned.value)
    names = tuple(str(case["name"]) for case in cases)
    if len(names) != EXPECTED_CASES or len(set(names)) != EXPECTED_CASES:
        raise ValueError(
            f"canonical DeFi catalogue must contain {EXPECTED_CASES} unique cases; "
            f"found {len(names)}"
        )
    return names


def _atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _validate_split(row: dict, seed: int) -> None:
    split = row.get("split_protocol")
    equation_id = row.get("equation_id")
    if not isinstance(split, dict) or split.get("name") != SPLIT_NAME:
        raise ValueError(f"{equation_id}: missing/wrong PCA split protocol for seed {seed}")
    try:
        test_fraction = float(split.get("test_fraction"))
        train_size = int(split.get("train_size"))
        test_size = int(split.get("test_size"))
        n_samples = int(split.get("n_samples"))
        random_state = int(split.get("random_state"))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{equation_id}: incomplete PCA split metadata for seed {seed}") from exc
    expected_train = int(n_samples * 0.4) if n_samples > 0 else 0
    if (
        not math.isclose(test_fraction, 0.6, rel_tol=0.0, abs_tol=1e-9)
        or n_samples < 2
        or train_size != expected_train
        or test_size != n_samples - expected_train
        or random_state != seed
        or split.get("split_is_transductive") is not True
        or split.get("feature_scaling") != "none"
    ):
        raise ValueError(f"{equation_id}: inconsistent PCA 40/60 split metadata for seed {seed}")


def load_and_validate(path: Path, seed: int) -> list[dict]:
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"FAIL: missing/empty PCA result for seed {seed}: {path}")
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SystemExit(f"FAIL: invalid JSON for seed {seed}: {path}: {exc}") from exc
    if not isinstance(rows, list) or len(rows) != EXPECTED_CASES:
        count = len(rows) if isinstance(rows, list) else type(rows).__name__
        raise SystemExit(f"FAIL: seed {seed} expected {EXPECTED_CASES} case records; got {count}")
    if not all(isinstance(row, dict) for row in rows):
        raise SystemExit(f"FAIL: seed {seed} contains non-object case records")
    observed = {row.get("seed") for row in rows}
    if observed != {seed}:
        raise SystemExit(f"FAIL: seed {seed} output has mismatched seed provenance: {observed}")
    equation_ids = [row.get("equation_id") for row in rows]
    if any(not value for value in equation_ids) or len(set(equation_ids)) != EXPECTED_CASES:
        raise SystemExit(f"FAIL: seed {seed} does not contain 74 unique equation IDs")
    expected_ids = set(expected_equation_ids())
    if set(equation_ids) != expected_ids:
        missing = sorted(expected_ids - set(equation_ids))
        unexpected = sorted(set(equation_ids) - expected_ids)
        raise SystemExit(
            f"FAIL: seed {seed} does not match the canonical DeFi-74 catalogue; "
            f"missing={missing[:5]}, unexpected={unexpected[:5]}"
        )
    for row in rows:
        try:
            _validate_split(row, seed)
        except ValueError as exc:
            raise SystemExit(f"FAIL: {path.name}: {exc}") from exc
        results = row.get("results")
        if not isinstance(results, dict) or not isinstance(results.get("hybrid"), dict):
            raise SystemExit(
                f"FAIL: seed {seed} {row.get('equation_id')}: missing results.hybrid record"
            )
    return rows


def metric_undefined_reason(case: dict, arm: str) -> str | None:
    """Return the explicit reason an arm has no finite held-out R² score."""
    results = case.get("results")
    result = results.get(arm) if isinstance(results, dict) else None
    result = result if isinstance(result, dict) else {}
    value = result.get("test_r2")
    if value is None:
        return str(result.get("test_r2_status") or result.get("failure_reason")
                   or "missing_test_r2")
    try:
        score = float(value)
    except (TypeError, ValueError):
        return str(result.get("test_r2_status") or "non_numeric_test_r2")
    if not math.isfinite(score):
        return str(result.get("test_r2_status") or "nonfinite_test_r2")
    return None


def finite_r2(case: dict) -> float | None:
    """Read only the Hybrid arm's held-out score; never fall back to ambiguous case fields."""
    results = case.get("results")
    result = results.get("hybrid") if isinstance(results, dict) else None
    value = result.get("test_r2") if isinstance(result, dict) else None
    try:
        score = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(score) or score > 1.01:
        return None
    return score


def validate(args: argparse.Namespace) -> None:
    rows = load_and_validate(args.source, args.seed)
    args.destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=f".{args.destination.name}.", suffix=".tmp", dir=args.destination.parent
    )
    os.close(fd)
    try:
        shutil.copy2(args.source, temporary)
        os.replace(temporary, args.destination)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    print(f"PASS: seed {args.seed}: {len(rows)} unique equations; split and provenance verified")
    print(f"Promoted isolated result: {args.destination}")


def finalize(args: argparse.Namespace) -> None:
    directory: Path = args.directory
    per_seed: dict[str, dict] = {}
    source_files: list[str] = []
    total_pass = total_scored = total_cases = 0
    nn_undefined_metrics: list[dict] = []
    hybrid_undefined_metrics: list[dict] = []
    feature_mismatch_records: list[dict] = []

    for seed in SEEDS:
        path = result_file(directory, seed)
        rows = load_and_validate(path, seed)
        source_files.append(path.name)
        seed_pass = seed_scored = 0
        for case in rows:
            score = finite_r2(case)
            if score is not None:
                seed_scored += 1
                if score >= THRESHOLD:
                    seed_pass += 1
            equation_id = str(case.get("equation_id"))
            nn_reason = metric_undefined_reason(case, "neural_network")
            if nn_reason:
                nn_undefined_metrics.append({
                    "equation_id": equation_id, "seed": seed, "reason": nn_reason,
                })
                results = case.get("results") or {}
                nn = results.get("neural_network") or {}
                detail = str(nn.get("error") or nn.get("failure_reason") or "")
                if "feature" in detail.lower() or "standardscaler" in detail.lower():
                    feature_mismatch_records.append({
                        "equation_id": equation_id, "seed": seed, "detail": detail,
                    })
            hybrid_reason = metric_undefined_reason(case, "hybrid")
            if hybrid_reason:
                hybrid_undefined_metrics.append({
                    "equation_id": equation_id, "seed": seed, "reason": hybrid_reason,
                })
        seed_cases = len(rows)
        per_seed[str(seed)] = {
            "n_pass": seed_pass,
            "n_total": seed_cases,
            "n_scored": seed_scored,
            "n_undefined": seed_cases - seed_scored,
            "solve_rate": seed_pass / seed_cases,
            "finite_metric_solve_rate": seed_pass / seed_scored if seed_scored else None,
            "metric_coverage": seed_scored / seed_cases,
        }
        total_pass += seed_pass
        total_scored += seed_scored
        total_cases += seed_cases

    expected_records = EXPECTED_CASES * len(SEEDS)
    if total_cases != expected_records:
        raise SystemExit(
            f"FAIL: validated {total_cases} records; expected {expected_records}"
        )
    summary = {
        "schema_version": 2,
        "fixc3_step": "exp1b_pca",
        "description": "DeFi all-74 equation seed sweep — PCA-directed 40/60 split",
        "split_protocol": "pca_40_60",
        "test_size": 0.6,
        "train_size": 0.4,
        "task_filter": "all_74_equations",
        "n_pass": total_pass,
        "n_total": total_cases,
        "n_scored": total_scored,
        "n_undefined": total_cases - total_scored,
        "solve_rate": total_pass / total_cases,
        "finite_metric_solve_rate": total_pass / total_scored if total_scored else None,
        "metric_coverage": total_scored / total_cases,
        "seeds_observed": list(SEEDS),
        "n_seeds_observed": len(SEEDS),
        "expected_cases_per_seed": EXPECTED_CASES,
        "expected_case_records": expected_records,
        "validated_case_records": total_cases,
        "per_seed": per_seed,
        "source_files": source_files,
        "nn_undefined_metrics": nn_undefined_metrics,
        "hybrid_undefined_metrics": hybrid_undefined_metrics,
        "nn_feature_mismatch_records": feature_mismatch_records,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _atomic_json(directory / "exp1b_pca_summary.json", summary)
    disclosure = {
        "fixc3": True,
        "split_protocol": "pca_40_60",
        "split_function": "pca_directed_split",
        "split_level": "outer_loop",
        "force_fresh": True,
        "script": "hypatiax_defi_benchmark_pca.py",
        "test_size": 0.6,
        "train_size": 0.4,
        "random_split_used": False,
        "dfi_parity": True,
        "section_reference": "sec:6.4 + sec:10.2-10.4",
        "generated_by": "run_all.sh exp1b_pca isolated five-seed runner",
        "seeds": list(SEEDS),
        "expected_case_records": expected_records,
        "validated_case_records": total_cases,
        "undefined_hybrid_test_r2_records": len(hybrid_undefined_metrics),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _atomic_json(directory / "split_protocol_disclosure.json", disclosure)
    print(f"PASS: validated {total_cases} records across seeds {list(SEEDS)}")
    print(
        f"PCA all-case solve rate: {total_pass}/{total_cases}; "
        f"finite-metric rate: {total_pass}/{total_scored}"
    )
    print(f"Summary: {directory / 'exp1b_pca_summary.json'}")
    print(f"NN undefined test-R2 metrics: {len(nn_undefined_metrics)}")
    print(f"Hybrid undefined test-R2 metrics: {len(hybrid_undefined_metrics)}")
    print(f"Confirmed NN feature-mismatch records: {len(feature_mismatch_records)}")
    for item in nn_undefined_metrics[:20]:
        print("  NN undefined:", item)


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate")
    check.add_argument("--source", type=Path, required=True)
    check.add_argument("--destination", type=Path, required=True)
    check.add_argument("--seed", type=int, choices=SEEDS, required=True)
    check.set_defaults(func=validate)
    summary = sub.add_parser("finalize")
    summary.add_argument("--directory", type=Path, required=True)
    summary.set_defaults(func=finalize)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
