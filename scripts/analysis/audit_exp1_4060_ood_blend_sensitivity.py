#!/usr/bin/env python3
"""Read-only counterfactual sensitivity audit of the Exp1 random-40/60 OOD blend.

Reconstructs saved LLM formulas on the exact saved test covariates and compares
the executed per-query OOD weights with fixed LLM weights. It does not fit a
model, call an LLM, change a route, or use test labels to select a policy.
The analysis is conditional on the benchmark's already-selected ensemble
route; it is not an unbiased estimate of performance across all 370 records.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from hypatiax.core.r2_canonical import r2_checked
from hypatiax.safe_formula import parse_formula

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_random_4060"
SEEDS = (42, 99, 123, 777, 2024)


def finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def safe_r2(y: Any, pred: Any) -> float | None:
    y = np.asarray(y, dtype=float).reshape(-1)
    pred = np.asarray(pred, dtype=float).reshape(-1)
    if y.shape != pred.shape or y.size < 2 or not np.isfinite(y).all() or not np.isfinite(pred).all():
        return None
    value, status = r2_checked(y, pred)
    return float(value) if status == "ok" and math.isfinite(float(value)) else None


def execute_formula(code: Any, X: Any, constants: Any) -> np.ndarray:
    if not isinstance(code, str) or "def formula" not in code:
        raise ValueError("missing_saved_formula")
    x = np.asarray(X, dtype=float)
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError("invalid_saved_test_covariates")
    fn = parse_formula(code, constants=constants if isinstance(constants, dict) else {})
    args = [x[:, i] for i in range(x.shape[1])]
    try:
        pred = np.asarray(fn(*args), dtype=float)
    except Exception:
        pred = np.asarray([fn(*row) for row in x], dtype=float)
    if pred.ndim == 0:
        pred = np.full(len(x), float(pred))
    if pred.shape != (len(x),) or not np.isfinite(pred).all():
        raise ValueError("invalid_or_nonfinite_formula_predictions")
    if float(np.std(pred)) < 1e-12:
        raise ValueError("constant_formula_predictions")
    return pred


def load_records() -> tuple[list[dict], list[dict]]:
    records, manifests = [], []
    for seed in SEEDS:
        name = (
            "hypatiax_defi_benchmark_v3c_4060_results.json"
            if seed == 42 else f"hypatiax_defi_benchmark_v3c_4060_results_seed{seed}.json"
        )
        path = RESULTS / name
        raw = path.read_bytes()
        payload = json.loads(raw.decode("utf-8"), parse_constant=lambda _: None)
        if not isinstance(payload, list) or len(payload) != 74:
            raise ValueError(f"{path}: expected 74 records")
        manifests.append({
            "seed": seed, "path": str(path.relative_to(ROOT)),
            "sha256": hashlib.sha256(raw).hexdigest(), "records": len(payload),
        })
        for record in payload:
            if int(record.get("seed", -1)) != seed:
                raise ValueError(f"{path}: seed mismatch")
            records.append(record)
    if len(records) != 370:
        raise AssertionError(f"expected 370 records, got {len(records)}")
    return records, manifests


def audit_record(record: dict) -> dict | None:
    results = record.get("results") or {}
    hybrid = results.get("hybrid") or {}
    if hybrid.get("decision") != "ensemble":
        return None

    nn = results.get("neural_network") or {}
    data = record.get("audit_data") or {}
    context = record.get("formula_context") or {}
    y = np.asarray(data.get("y_test"), dtype=float).reshape(-1)
    X = np.asarray(data.get("X_test"), dtype=float)
    nn_pred = np.asarray(nn.get("y_pred_test"), dtype=float).reshape(-1)
    llm_pred = execute_formula(hybrid.get("formula"), X, context.get("constants") or {})
    if nn_pred.shape != y.shape or not np.isfinite(nn_pred).all():
        raise ValueError(f"{record.get('equation_id')}: invalid saved NN predictions")

    weights = hybrid.get("blend_weights") or {}
    actual_llm_w = np.asarray(weights.get("llm"), dtype=float).reshape(-1)
    actual_nn_w = np.asarray(weights.get("nn"), dtype=float).reshape(-1)
    p_ood = np.asarray((hybrid.get("ood_diagnostic") or {}).get("p_ood_per_query"), dtype=float).reshape(-1)
    n = len(y)
    if actual_llm_w.size != n or actual_nn_w.size != n or p_ood.size != n:
        raise ValueError(f"{record.get('equation_id')}: blend/OOD weight length mismatch")
    if not all(np.isfinite(v).all() for v in (y, llm_pred, nn_pred, actual_llm_w, actual_nn_w, p_ood)):
        raise ValueError(f"{record.get('equation_id')}: non-finite saved/reconstructed values")
    if not np.allclose(actual_llm_w + actual_nn_w, 1.0, atol=1e-12):
        raise ValueError(f"{record.get('equation_id')}: saved weights do not sum to one")
    if np.any((p_ood < 0.0) | (p_ood > 1.0)):
        raise ValueError(f"{record.get('equation_id')}: invalid p_OOD values")

    manuscript_llm_w = 0.3 + 0.7 * p_ood
    if not np.allclose(actual_llm_w, manuscript_llm_w, rtol=0.0, atol=1e-12):
        raise ValueError(f"{record.get('equation_id')}: saved weights differ from 0.3 + 0.7*p_OOD")

    current_pred = actual_llm_w * llm_pred + actual_nn_w * nn_pred
    current_r2 = safe_r2(y, current_pred)
    saved_ensemble_r2 = hybrid.get("ensemble_test_r2")
    if current_r2 is None or not finite(saved_ensemble_r2) or abs(current_r2 - float(saved_ensemble_r2)) > 1e-8:
        raise ValueError(f"{record.get('equation_id')}: current blend does not reproduce saved ensemble R2")

    row = {
        "equation_id": record["equation_id"],
        "seed": int(record["seed"]),
        "difficulty": record.get("difficulty"),
        "mean_p_ood": float(np.mean(p_ood)),
        "mean_llm_weight": float(np.mean(actual_llm_w)),
        "llm_test_r2": safe_r2(y, llm_pred),
        "nn_test_r2": safe_r2(y, nn_pred),
        "current_ood_blend_r2": current_r2,
        "fixed_llm_0_3_r2": safe_r2(y, 0.3 * llm_pred + 0.7 * nn_pred),
        "fixed_llm_0_5_r2": safe_r2(y, 0.5 * llm_pred + 0.5 * nn_pred),
        "fixed_llm_0_7_r2": safe_r2(y, 0.7 * llm_pred + 0.3 * nn_pred),
        "pure_llm_r2": safe_r2(y, llm_pred),
    }
    if any(not finite(row[k]) for k in (
        "llm_test_r2", "nn_test_r2", "current_ood_blend_r2",
        "fixed_llm_0_3_r2", "fixed_llm_0_5_r2", "fixed_llm_0_7_r2", "pure_llm_r2"
    )):
        raise ValueError(f"{record.get('equation_id')}: undefined counterfactual score")
    return row


def cluster_bootstrap_difference(rows: list[dict], left: str, right: str, reps: int, seed: int) -> dict:
    by_family: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        by_family[row["equation_id"]].append(float(row[left]) - float(row[right]))
    families = sorted(by_family)
    family_means = np.asarray([np.mean(by_family[name]) for name in families], dtype=float)
    if len(family_means) < 2:
        return {"families": len(family_means), "mean_difference": None, "ci95": None}
    rng = np.random.default_rng(seed)
    draws = rng.choice(family_means, size=(reps, len(family_means)), replace=True).mean(axis=1)
    return {
        "families": len(families),
        "mean_difference": float(np.mean(family_means)),
        "ci95": [float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))],
        "bootstrap_replicates": reps,
        "resampling_unit": "equation family; seed records remain clustered within family",
    }


def summarize(rows: list[dict], reps: int) -> dict:
    if len(rows) != 60:
        raise AssertionError(f"expected 60 selected ensemble records, got {len(rows)}")
    methods = (
        "nn_test_r2", "current_ood_blend_r2", "fixed_llm_0_3_r2",
        "fixed_llm_0_5_r2", "fixed_llm_0_7_r2", "pure_llm_r2",
    )
    metrics = {}
    for key in methods:
        values = np.asarray([r[key] for r in rows], dtype=float)
        metrics[key] = {
            "n": int(values.size), "mean": float(np.mean(values)),
            "median": float(np.median(values)), "min": float(np.min(values)),
            "max": float(np.max(values)),
        }
    return {
        "n_records": len(rows),
        "n_equation_families": len({r["equation_id"] for r in rows}),
        "n_llm_formula_scores_equal_to_one": sum(abs(r["llm_test_r2"] - 1.0) <= 1e-12 for r in rows),
        "mean_query_p_ood": float(np.mean([r["mean_p_ood"] for r in rows])),
        "mean_query_llm_weight": float(np.mean([r["mean_llm_weight"] for r in rows])),
        "metrics": metrics,
        "paired_equation_cluster_bootstrap": {
            "current_ood_vs_fixed_0_3": cluster_bootstrap_difference(rows, "current_ood_blend_r2", "fixed_llm_0_3_r2", reps, 912731),
            "current_ood_vs_fixed_0_5": cluster_bootstrap_difference(rows, "current_ood_blend_r2", "fixed_llm_0_5_r2", reps, 912732),
            "current_ood_vs_fixed_0_7": cluster_bootstrap_difference(rows, "current_ood_blend_r2", "fixed_llm_0_7_r2", reps, 912733),
            "pure_llm_vs_current_ood": cluster_bootstrap_difference(rows, "pure_llm_r2", "current_ood_blend_r2", reps, 912734),
        },
        "interpretation": (
            "Retrospective, conditional comparison on the 60 records already selected "
            "for the ensemble route. It is not an unbiased comparison over all 370 "
            "attempts and does not validate a new routing policy."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "analysis_outputs/exp1_4060_ood_blend_sensitivity")
    parser.add_argument("--bootstrap-reps", type=int, default=20000)
    args = parser.parse_args()
    if args.bootstrap_reps < 1000:
        parser.error("--bootstrap-reps must be at least 1000")
    records, manifests = load_records()
    rows = [row for record in records if (row := audit_record(record)) is not None]
    summary = summarize(rows, args.bootstrap_reps)
    summary["seeds"] = list(SEEDS)
    summary["input_artifacts"] = manifests
    summary["scope"] = {
        "read_only": True, "benchmark_reruns": 0, "model_fits": 0, "llm_calls": 0,
        "policy_selection": "none; all alternatives are retrospective diagnostics",
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "ood_blend_sensitivity.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    with (args.output_dir / "ood_blend_sensitivity_cases.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
