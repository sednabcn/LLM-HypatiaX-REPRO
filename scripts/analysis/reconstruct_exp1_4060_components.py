#!/usr/bin/env python3
"""Reconstruct and verify predictive components in the saved DeFi random-40/60 run.

Read-only: no model fitting, LLM calls, benchmark execution, or edits to source
artifacts. Formula evaluation uses the repository's restricted formula parser.
The script keeps task-seed rows intact and uses equation-family cluster
resampling for uncertainty; it does not treat 370 rows as independent.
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
FILES = {
    seed: RESULTS / (
        "hypatiax_defi_benchmark_v3c_4060_results.json"
        if seed == 42 else f"hypatiax_defi_benchmark_v3c_4060_results_seed{seed}.json"
    )
    for seed in SEEDS
}


def finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def safe_r2(y: np.ndarray, pred: np.ndarray) -> float | None:
    y = np.asarray(y, dtype=float).reshape(-1)
    pred = np.asarray(pred, dtype=float).reshape(-1)
    if y.shape != pred.shape or y.size < 2 or not np.isfinite(y).all() or not np.isfinite(pred).all():
        return None
    value, status = r2_checked(y, pred)
    return float(value) if status == "ok" and math.isfinite(float(value)) else None


def execute_saved_formula(code: Any, X: Any, constants: Any) -> tuple[np.ndarray | None, str]:
    if not isinstance(code, str) or "def formula" not in code:
        return None, "missing_formula"
    try:
        x = np.asarray(X, dtype=float)
        if x.ndim != 2 or not np.isfinite(x).all():
            return None, "invalid_X"
        fn = parse_formula(code, constants=constants if isinstance(constants, dict) else {})
        args = [x[:, i] for i in range(x.shape[1])]
        try:
            raw = fn(*args)
        except Exception:
            raw = np.asarray([fn(*row) for row in x], dtype=float)
        pred = np.asarray(raw, dtype=float)
        if pred.ndim == 0:
            pred = np.full(len(x), float(pred))
        if pred.shape != (len(x),):
            return None, "invalid_prediction_shape"
        bad = ~np.isfinite(pred)
        fraction = float(np.mean(bad))
        if fraction > 0.10 or np.all(bad):
            return None, "too_many_nonfinite_predictions"
        if fraction:
            pred = pred.copy()
            pred[bad] = float(np.median(pred[~bad]))
        if float(np.std(pred)) < 1e-12:
            return None, "constant_predictions"
        return pred, "ok"
    except Exception as exc:
        return None, f"formula_error:{type(exc).__name__}"


def load_records() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records, manifests = [], []
    for seed, path in FILES.items():
        if not path.exists():
            raise FileNotFoundError(path)
        raw = path.read_bytes()
        # JSON decoder accepts the non-standard NaN/Infinity tokens present in
        # historical outputs; they are converted to null only in parsed memory.
        payload = json.loads(raw.decode("utf-8"), parse_constant=lambda _: None)
        if not isinstance(payload, list) or len(payload) != 74:
            raise ValueError(f"{path}: expected 74 records")
        manifests.append({
            "seed": seed, "path": str(path.relative_to(ROOT)),
            "sha256": hashlib.sha256(raw).hexdigest(), "records": len(payload),
        })
        for i, record in enumerate(payload):
            if int(record.get("seed", -1)) != seed:
                raise ValueError(f"{path}[{i}]: seed mismatch")
            if not record.get("equation_id"):
                raise ValueError(f"{path}[{i}]: missing equation_id")
            records.append(record)
    return records, manifests


def record_audit(record: dict[str, Any]) -> dict[str, Any]:
    results = record.get("results") or {}
    hybrid = results.get("hybrid") or {}
    nn = results.get("neural_network") or {}
    data = record.get("audit_data") or {}
    context = record.get("formula_context") or {}
    code = hybrid.get("formula")
    constants = context.get("constants") or {}
    xtr, ytr = data.get("X_train"), data.get("y_train")
    xte, yte = data.get("X_test"), data.get("y_test")

    out: dict[str, Any] = {
        "equation_id": str(record.get("equation_id")),
        "seed": int(record.get("seed")),
        "route": hybrid.get("decision"),
        "route_reason": hybrid.get("route_reason"),
        "selected_source": hybrid.get("selected_predictor_source"),
        "formula_present": bool(isinstance(code, str) and code.strip()),
        "symbolic_status_saved": (hybrid.get("symbolic_validation") or {}).get("status"),
        "llm_test_r2_saved": hybrid.get("llm_test_r2"),
        "ensemble_test_r2_saved": hybrid.get("ensemble_test_r2"),
        "selected_test_r2_saved": hybrid.get("selected_predictor_test_r2"),
        "nn_test_r2_saved": nn.get("test_r2"),
        "reconstructed_llm_test_r2": None,
        "reconstructed_ensemble_test_r2": None,
        "llm_reconstruction_status": "no_audit_data",
        "ensemble_reconstruction_status": "not_applicable",
        "llm_test_r2_abs_error": None,
        "ensemble_test_r2_abs_error": None,
        "hybrid_minus_nn_test_r2": None,
        "llm_minus_nn_test_r2": None,
        "blend_weights_valid": None,
    }
    if not all(k in data for k in ("X_train", "y_train", "X_test", "y_test")):
        return out

    X_train = np.asarray(xtr, dtype=float)
    y_train = np.asarray(ytr, dtype=float).reshape(-1)
    X_test = np.asarray(xte, dtype=float)
    y_test = np.asarray(yte, dtype=float).reshape(-1)
    llm_train, train_status = execute_saved_formula(code, X_train, constants)
    llm_test, test_status = execute_saved_formula(code, X_test, constants)
    out["llm_reconstruction_status"] = test_status
    if llm_test is not None:
        out["reconstructed_llm_test_r2"] = safe_r2(y_test, llm_test)
        saved = hybrid.get("llm_test_r2")
        rec = out["reconstructed_llm_test_r2"]
        if finite_number(saved) and rec is not None:
            out["llm_test_r2_abs_error"] = abs(float(saved) - rec)
        if finite_number(nn.get("test_r2")) and rec is not None:
            out["llm_minus_nn_test_r2"] = rec - float(nn["test_r2"])

    # Rebuild only the manuscript weighted ensemble actually executed by the
    # ensemble route. It is not valid to infer a blend for fallback routes.
    if hybrid.get("decision") == "ensemble":
        pred_nn = nn.get("y_pred_test")
        weights = hybrid.get("blend_weights")
        if llm_test is None or pred_nn is None or not isinstance(weights, dict):
            out["ensemble_reconstruction_status"] = "missing_component_or_weights"
        else:
            try:
                pred_nn = np.asarray(pred_nn, dtype=float).reshape(-1)
                wl = np.asarray(weights.get("llm"), dtype=float).reshape(-1)
                wn = np.asarray(weights.get("nn"), dtype=float).reshape(-1)
                n = len(y_test)
                if wl.size == 1: wl = np.full(n, wl.item())
                if wn.size == 1: wn = np.full(n, wn.item())
                valid = (
                    len(pred_nn) == n and wl.size == n and wn.size == n
                    and np.isfinite(pred_nn).all() and np.isfinite(wl).all()
                    and np.isfinite(wn).all()
                    and np.all((wl >= 0) & (wl <= 1))
                    and np.all((wn >= 0) & (wn <= 1))
                    and np.allclose(wl + wn, 1.0)
                )
                out["blend_weights_valid"] = bool(valid)
                if valid:
                    ensemble_pred = wl * llm_test + wn * pred_nn
                    rec = safe_r2(y_test, ensemble_pred)
                    out["reconstructed_ensemble_test_r2"] = rec
                    out["ensemble_reconstruction_status"] = "ok" if rec is not None else "undefined_r2"
                    saved = hybrid.get("ensemble_test_r2")
                    if finite_number(saved) and rec is not None:
                        out["ensemble_test_r2_abs_error"] = abs(float(saved) - rec)
                else:
                    out["ensemble_reconstruction_status"] = "invalid_shapes_values_or_weights"
            except Exception as exc:
                out["ensemble_reconstruction_status"] = f"reconstruction_error:{type(exc).__name__}"

    nn_score = nn.get("test_r2")
    selected_score = hybrid.get("selected_predictor_test_r2")
    if finite_number(nn_score) and finite_number(selected_score):
        out["hybrid_minus_nn_test_r2"] = float(selected_score) - float(nn_score)
    return out


def cluster_bootstrap(rows: list[dict[str, Any]], value_key: str, reps: int = 10000, seed: int = 20261204) -> dict[str, Any]:
    by_family: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        value = row.get(value_key)
        if finite_number(value):
            by_family[row["equation_id"]].append(float(value))
    families = sorted(by_family)
    if len(families) < 2:
        return {"families": len(families), "estimate": None, "ci95": None}
    family_means = np.asarray([np.mean(by_family[f]) for f in families], dtype=float)
    rng = np.random.default_rng(seed)
    draws = rng.choice(family_means, size=(reps, len(family_means)), replace=True).mean(axis=1)
    return {
        "families": len(families),
        "estimate": float(np.mean(family_means)),
        "ci95": [float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))],
        "bootstrap_replicates": reps,
        "resampling_unit": "equation_id (family); all seed records within family stay together",
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    keys = ("nn_test_r2_saved", "reconstructed_llm_test_r2",
            "reconstructed_ensemble_test_r2", "selected_test_r2_saved")
    summaries = {}
    for key in keys:
        vals = np.asarray([float(r[key]) for r in rows if finite_number(r.get(key))], dtype=float)
        summaries[key] = {
            "n_finite": int(len(vals)),
            "mean": float(np.mean(vals)) if len(vals) else None,
            "median": float(np.median(vals)) if len(vals) else None,
            "min": float(np.min(vals)) if len(vals) else None,
            "max": float(np.max(vals)) if len(vals) else None,
        }
    paired = [
        (float(r["reconstructed_llm_test_r2"]), float(r["nn_test_r2_saved"]))
        for r in rows
        if finite_number(r.get("reconstructed_llm_test_r2"))
        and finite_number(r.get("nn_test_r2_saved"))
    ]
    paired_delta = np.asarray([llm - nn for llm, nn in paired], dtype=float)
    summaries["llm_vs_nn_paired"] = {
        "n_paired": int(len(paired_delta)),
        "llm_better": int(np.sum(paired_delta > 1e-12)),
        "tied_within_1e-12": int(np.sum(np.abs(paired_delta) <= 1e-12)),
        "llm_worse": int(np.sum(paired_delta < -1e-12)),
        "mean_delta_raw": float(np.mean(paired_delta)) if len(paired_delta) else None,
        "median_delta": float(np.median(paired_delta)) if len(paired_delta) else None,
        "mean_delta_clipped_to_minus10_plus1": float(np.mean(np.clip(paired_delta, -10.0, 1.0))) if len(paired_delta) else None,
        "catastrophic_llm_scores_below_minus10": int(sum(llm < -10.0 for llm, _ in paired)),
    }
    summaries["llm_minus_nn_cluster_bootstrap"] = cluster_bootstrap(rows, "llm_minus_nn_test_r2")
    summaries["hybrid_minus_nn_cluster_bootstrap"] = cluster_bootstrap(rows, "hybrid_minus_nn_test_r2")
    summaries["reconstruction_checks"] = {
        "llm_score_matches_saved_within_1e-8": sum(
            finite_number(r.get("llm_test_r2_abs_error")) and r["llm_test_r2_abs_error"] <= 1e-8 for r in rows
        ),
        "llm_score_comparable_n": sum(finite_number(r.get("llm_test_r2_abs_error")) for r in rows),
        "ensemble_score_matches_saved_within_1e-8": sum(
            finite_number(r.get("ensemble_test_r2_abs_error")) and r["ensemble_test_r2_abs_error"] <= 1e-8 for r in rows
        ),
        "ensemble_score_comparable_n": sum(finite_number(r.get("ensemble_test_r2_abs_error")) for r in rows),
        "ensemble_reconstructed": sum(r["ensemble_reconstruction_status"] == "ok" for r in rows),
    }
    if summaries["reconstruction_checks"]["llm_score_matches_saved_within_1e-8"] != summaries["reconstruction_checks"]["llm_score_comparable_n"]:
        raise AssertionError("Reconstructed LLM scores do not match every comparable stored score")
    if summaries["reconstruction_checks"]["ensemble_score_matches_saved_within_1e-8"] != summaries["reconstruction_checks"]["ensemble_score_comparable_n"]:
        raise AssertionError("Reconstructed ensemble scores do not match every comparable stored score")
    if summaries["reconstruction_checks"]["ensemble_reconstructed"] != 60:
        raise AssertionError("Expected all 60 ensemble-routed records to reconstruct")
    routes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        routes[str(row.get("route") or "missing")].append(row)
    summaries["by_route"] = {
        route: {
            "n": len(group),
            "llm_finite": sum(finite_number(r.get("reconstructed_llm_test_r2")) for r in group),
            "ensemble_reconstructed": sum(r["ensemble_reconstruction_status"] == "ok" for r in group),
            "mean_hybrid_minus_nn": (
                float(np.mean([r["hybrid_minus_nn_test_r2"] for r in group
                               if finite_number(r.get("hybrid_minus_nn_test_r2"))]))
                if any(finite_number(r.get("hybrid_minus_nn_test_r2")) for r in group) else None
            ),
        } for route, group in sorted(routes.items())
    }
    return summaries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "analysis_outputs/exp1_4060_component_reconstruction")
    parser.add_argument("--bootstrap-reps", type=int, default=10000)
    args = parser.parse_args()
    records, manifests = load_records()
    rows = [record_audit(r) for r in records]
    summary = summarize(rows)
    summary["bootstrap_replicates"] = args.bootstrap_reps
    # Recompute cluster intervals using caller-selected replicate count.
    summary["llm_minus_nn_cluster_bootstrap"] = cluster_bootstrap(rows, "llm_minus_nn_test_r2", args.bootstrap_reps)
    summary["hybrid_minus_nn_cluster_bootstrap"] = cluster_bootstrap(rows, "hybrid_minus_nn_test_r2", args.bootstrap_reps)
    summary["input_artifacts"] = manifests
    summary["n_records"] = len(rows)
    summary["seeds"] = list(SEEDS)
    summary["scope"] = {
        "collection": "defi_random_4060 / exp1_4060_seeds",
        "read_only": True, "benchmark_reruns": 0, "llm_calls": 0, "model_fits": 0,
        "ensemble_reconstruction": "saved formula + saved NN test predictions + serialized per-query weights",
        "limitation": "The selected NN-side candidate may be MLP or a training-only fallback; route/source fields are retained for attribution.",
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "exp1_4060_component_reconstruction.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    with (args.output_dir / "exp1_4060_component_reconstruction_cases.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({k: summary[k] for k in ("n_records", "seeds", "nn_test_r2_saved",
          "reconstructed_llm_test_r2", "reconstructed_ensemble_test_r2",
          "selected_test_r2_saved", "reconstruction_checks",
          "llm_minus_nn_cluster_bootstrap", "hybrid_minus_nn_cluster_bootstrap")}, indent=2))


if __name__ == "__main__":
    main()
