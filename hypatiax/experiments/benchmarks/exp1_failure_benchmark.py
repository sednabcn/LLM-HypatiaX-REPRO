#!/usr/bin/env python3
"""Exp1 failure-dataset benchmark: the v3c / PCA hybrid on the literature-failure protocol.

Experiments
-----------
exp1_failure_seeds      hybrid + NN code from hypatiax_defi_benchmark_v3c.py
exp1_failure_pca_seeds  hybrid + NN code from hypatiax_defi_benchmark_pca.py

Both run the 341-equation protocol in hypatiax/protocols/experiment_protocol_literature_failures.py
(strata: literature_failures, controls, feynman_extrap, generated_families).

Split (differs from the DeFi runs, on purpose)
----------------------------------------------
The DeFi benchmarks cut a random / PCA-directed split of one pool.  The failure protocol
defines its own split: rows [:split_index] are the training region (noisy) and the remaining
rows are the far region (clean).  A random split would put far-region points into training and
make the failure test meaningless, so this runner uses the protocol split for BOTH variants:

* v3c  variant: NN validation edge follows the extrapolation direction of the extrapolated variable.
* pca  variant: additionally gives the PCA NN code a PC1 validation axis computed from the TRAINING
  covariates only (sign chosen so the far region lies on the "high" side; test covariates are used
  for the sign, test labels never).

Seeds vary the NN initialisation / PySR / LLM sampling only; the data of each equation is fixed by
the protocol, so seeds measure method variability, not data variability.

``test_r2`` of every arm is the FAR-REGION R^2 (canonical R^2, hypatiax.core.r2_canonical via the
benchmark's own metric code); ``far_failure`` is test_r2 < 0.95 (non-finite counts as failure).
Ground truth is audit-only and is never put into the prompt (the benchmark prompt builder only reads
description, domain, variable names, constants and formula_guidance).

Usage
-----
python exp1_failure_benchmark.py --variant v3c --seed 42 --output-dir DIR
python exp1_failure_benchmark.py --variant pca --seed 99 --strata controls feynman_extrap --resume
python exp1_failure_benchmark.py --variant v3c --list            # print the cases, run nothing
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BENCH_DIR = Path(__file__).resolve().parent
VARIANTS = {
    "v3c": {"file": "hypatiax_defi_benchmark_v3c.py", "experiment": "exp1_failure_seeds",
            "prefix": "exp1_failure_v3c"},
    "pca": {"file": "hypatiax_defi_benchmark_pca.py", "experiment": "exp1_failure_pca_seeds",
            "prefix": "exp1_failure_pca"},
}
SEEDS = (42, 99, 123, 777, 2024)
FAR_FAILURE_R2 = 0.95
SCHEMA_VERSION = 1


def result_name(variant: str, seed: int) -> str:
    return f"{VARIANTS[variant]['prefix']}_results_seed{seed}.json"


def fin(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def json_safe(obj, depth=0):
    """JSON-safe copy: drops arrays (prediction vectors) and non-finite floats."""
    if depth > 8:
        return None
    if isinstance(obj, dict):
        return {str(k): json_safe(v, depth + 1) for k, v in obj.items()
                if not str(k).startswith("y_pred") and not isinstance(v, np.ndarray)}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v, depth + 1) for v in obj]
    if isinstance(obj, np.generic):
        obj = obj.item()
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, (str, int, bool)) or obj is None:
        return obj
    return str(obj)


def load_benchmark(variant: str, seed: int):
    """Import the v3c / PCA benchmark module with the experiment seed set BEFORE import
    (the module reads PYSR_SEED / EXPERIMENT_SEED / NN_SEED at import time)."""
    for var in ("PYSR_SEED", "EXPERIMENT_SEED", "NN_SEED"):
        os.environ[var] = str(seed)
    path = BENCH_DIR / VARIANTS[variant]["file"]
    spec = importlib.util.spec_from_file_location(f"_exp1_failure_{variant}_bench", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_cases(strata=None):
    from hypatiax.protocols.experiment_protocol_literature_failures import LiteratureFailureProtocol
    proto = LiteratureFailureProtocol()
    domains = [d for d in proto.domains if not strata or d in strata]
    cases = []
    for dom in domains:
        for case in proto.load_test_data(dom, 50):
            cases.append(case)
    return proto, cases


def protocol_split(X, y, meta):
    """Train = rows [:split_index]; far region = the rest."""
    k = int(meta["split_index"])
    X = np.asarray(X, float)
    y = np.asarray(y, float).reshape(-1)
    if not 0 < k < len(y):
        raise ValueError(f"bad split_index {k} for n={len(y)}")
    return X[:k], y[:k], X[k:], y[k:]


def split_details(variant, X_tr, X_te, var_names, meta):
    """Metadata consumed by the benchmark's NN code (validation edge direction/axis)."""
    ex = meta.get("test_range_extrapolated_var") or {}
    var = ex.get("var")
    idx = var_names.index(var) if var in var_names else 0
    lo, hi = X_tr[:, idx].min(), X_tr[:, idx].max()
    direction = "high" if float(np.mean(X_te[:, idx])) >= float(np.mean(X_tr[:, idx])) else "low"
    d = {
        "name": f"far_region_{variant}", "split_type": direction,
        "validation_split_type": direction,
        "validation_split_var_idx": int(idx), "split_var_idx": int(idx),
        "validation_split_feature_name": var_names[idx],
        "validation_split_realized_method": "primary_feature_percentile",
        "realized_method": "primary_feature_percentile",
        "protocol": "literature_failure_far_region",
        "train_size": int(len(X_tr)), "test_size": int(len(X_te)),
        "train_range_on_extrapolated_var": [float(lo), float(hi)],
        "feature_names": list(var_names),
    }
    if variant == "pca":
        Xc = X_tr - X_tr.mean(axis=0)
        if X_tr.shape[1] == 1:
            w = np.array([1.0])
        else:
            w = np.linalg.svd(Xc, full_matrices=False)[2][0]
        if float(np.mean(X_te @ w)) < float(np.mean(X_tr @ w)):   # covariates only
            w = -w
        d["pc1_loadings"] = {n: float(v) for n, v in zip(var_names, w)}
        d["pc1_fit_rows"] = "X_train"
        d["pc1_orientation"] = "far region on the high side (test covariates only, no labels)"
        d["validation_split_realized_method"] = "primary_feature_percentile"
    return d


def arm_record(res):
    return json_safe(res) if isinstance(res, dict) else {}


def run_case(bench, variant, case, seed, log=print):
    name, X, y, var_names, meta = case
    X_tr, y_tr, X_te, y_te = protocol_split(X, y, meta)
    sd = split_details(variant, X_tr, X_te, var_names, meta)
    metadata = dict(meta)
    metadata.update({"extrapolation_test": True, "extrapolation_intractable": False})
    description = name
    results = {}
    nn_m = {"train_r2": float("nan"), "test_r2": float("nan"), "success": False,
            "y_pred_train": None, "y_pred_test": None, "failure_reason": "standalone_nn_fit_raised"}
    t0 = time.perf_counter()
    try:
        nn_m = bench._train_and_eval_nn(X_tr, y_tr, X_te, y_te, split_metadata=sd)
        results["neural_network"] = arm_record(nn_m)
        results["neural_network"]["time_s"] = round(time.perf_counter() - t0, 3)
    except Exception as exc:  # recorded, never imputed
        results["neural_network"] = {"success": False, "test_r2": None, "error": f"{type(exc).__name__}: {exc}"}
    state = {}
    t1 = time.perf_counter()
    try:
        hy = bench._hybrid_predict_and_eval(
            description, meta["stratum"], X_tr, y_tr, X_te, y_te, var_names, metadata,
            llm_attempt_state=state, nn_result=nn_m, split_metadata=sd)
        results["hybrid"] = arm_record(hy)
        results["hybrid"]["formula"] = hy.get("llm_code")
        results["hybrid"]["time_s"] = round(time.perf_counter() - t1, 3)
    except Exception as exc:
        results["hybrid"] = {"success": False, "test_r2": None, "error": f"{type(exc).__name__}: {exc}",
                             "llm_called": state.get("llm_called"), "bypass_kind": state.get("bypass_kind")}
    far = {}
    for arm in ("neural_network", "hybrid"):
        v = fin(results[arm].get("test_r2"))
        far[arm] = {"far_r2": v, "far_failure": (v is None) or (v < FAR_FAILURE_R2)}
    return {
        "equation_id": name,
        "stratum": meta["stratum"], "family": meta.get("family"), "cluster": meta.get("cluster"),
        "difficulty": "failure_set", "formula_type": meta.get("family"),
        "extrapolation_intractable": False,
        "results": results,
        "far_region": {"threshold": FAR_FAILURE_R2, "per_arm": far},
        "split_protocol": sd,
        "failure_dataset": {k: meta.get(k) for k in ("source", "failure_basis", "noise_spec", "train_range",
                                                    "test_range", "seed", "spec_status")},
        "formula_context": {"variable_names": list(var_names), "constants": metadata.get("constants") or {},
                            "ground_truth_expression": meta.get("ground_truth"),
                            "ground_truth_excluded_from_prompt": True},
        "audit_data": {"X_train": X_tr.tolist(), "y_train": y_tr.tolist(),
                       "X_test": X_te.tolist(), "y_test": y_te.tolist()},
        "seed": seed,
    }


def summarize(records):
    out = {}
    for stratum in sorted({r["stratum"] for r in records}):
        rs = [r for r in records if r["stratum"] == stratum]
        row = {"n": len(rs)}
        for arm in ("neural_network", "hybrid"):
            vals = [r["far_region"]["per_arm"][arm]["far_r2"] for r in rs]
            fin_vals = [v for v in vals if v is not None]
            row[arm] = {"n_finite": len(fin_vals), "n_undefined": len(vals) - len(fin_vals),
                        "n_far_failure": sum(r["far_region"]["per_arm"][arm]["far_failure"] for r in rs),
                        "median_far_r2": float(np.median(fin_vals)) if fin_vals else None,
                        "mean_far_r2_clipped0": float(np.mean([max(v, 0.0) for v in fin_vals])) if fin_vals else None}
        out[stratum] = row
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variant", choices=sorted(VARIANTS), required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--strata", nargs="*", default=None, help="subset of strata (default: all four)")
    ap.add_argument("--task-ids", default=os.environ.get("TASK_IDS", ""),
                    help="space/comma separated equation ids to run (default: all)")
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--list", action="store_true", help="print the selected cases and exit")
    ap.add_argument("--limit", type=int, default=0, help="first N cases only (smoke)")
    a = ap.parse_args(argv)

    proto, cases = load_cases(a.strata)
    ids = set(a.task_ids.replace(",", " ").split())
    if ids:
        cases = [c for c in cases if c[0] in ids]
    if a.limit:
        cases = cases[: a.limit]
    if a.list:
        for c in cases:
            print(f"{c[4]['stratum']:22s} {c[0]}  n={len(c[2])} split_index={c[4]['split_index']}")
        print(f"{len(cases)} cases")
        return 0

    out_dir = Path(a.output_dir or ROOT / "hypatiax/data/results/comparison_results/noise-noiseless/noiseless"
                   / ("defi_failure_v3c" if a.variant == "v3c" else "defi_failure_pca"))
    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / result_name(a.variant, a.seed)
    ckpt = out_dir / f"_checkpoint_{VARIANTS[a.variant]['prefix']}_seed{a.seed}.json"

    bench = load_benchmark(a.variant, a.seed)
    records = []
    if a.resume and ckpt.exists():
        records = json.loads(ckpt.read_text())
    done = {r["equation_id"] for r in records}
    print(f"[{VARIANTS[a.variant]['experiment']}] seed={a.seed} cases={len(cases)} already_done={len(done)}")
    for i, case in enumerate(cases, 1):
        if case[0] in done:
            continue
        print(f"[{i:03d}/{len(cases)}] {case[4]['stratum']}/{case[0]}")
        rec = run_case(bench, a.variant, case, a.seed)
        hy = rec["far_region"]["per_arm"]["hybrid"]["far_r2"]
        nn = rec["far_region"]["per_arm"]["neural_network"]["far_r2"]
        print(f"    far R2: hybrid={hy} nn={nn} route={rec['results']['hybrid'].get('decision')}")
        records.append(rec)
        ckpt.write_text(json.dumps(records))
    payload = {"schema_version": SCHEMA_VERSION, "experiment": VARIANTS[a.variant]["experiment"],
               "variant": a.variant, "seed": a.seed, "n_cases": len(records),
               "far_failure_threshold": FAR_FAILURE_R2,
               "preregistration": getattr(sys.modules.get("hypatiax.protocols.experiment_protocol_literature_failures"),
                                          "PREREGISTRATION", None),
               "summary_by_stratum": summarize(records), "records": records}
    final.write_text(json.dumps(payload))
    print(json.dumps(payload["summary_by_stratum"], indent=1))
    print(f"wrote {final}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
