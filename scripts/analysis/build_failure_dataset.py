#!/usr/bin/env python3
"""Build a failure dataset from an exp2 extrapolation run (no LLM, no network).

One record per (equation variant, method). Failures are split into the two modes
asked for, separately and together:
  in_sample_fail  : training R2 < threshold          (the formula is wrong where it was fit)
  far_fail        : far-region R2 < threshold         (the formula does not extrapolate)
  category        : both | extrapolation_only | in_sample_only | none | no_prediction
Where possible (single-variable extrapolation variants) the predicted formula is
re-evaluated against the ground-truth law on fresh points in the training and far
regions, independent of the saved metrics, and agreement with the saved far R2 is
recorded. A second table lists every HybridDiscovery v50.2 candidate (LLM proposal
or PySR search) with its provenance, so wrong formulas from each generator can be
studied before selection.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import warnings
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

THRESH = 0.99
FAMILY = [("PureLLM", "LLM"), ("EnhancedHybrid", "LLM+NN residual"), ("HybridSystemLLMNN", "LLM+NN"),
          ("ImprovedNN", "NN"), ("SymbolicEngine", "PySR+LLM"), ("HybridDiscovery", "PySR+LLM discovery")]


def family(method: str) -> str:
    return next((f for k, f in FAMILY if method.startswith(k)), "other")


def finite(x):
    return float(x) if isinstance(x, (int, float)) and math.isfinite(x) else None


def category(train, far, has_pred):
    if not has_pred or train is None and far is None:
        return "no_prediction"
    t_bad = train is None or train < THRESH
    f_bad = far is None or far < THRESH
    return {(True, True): "both", (False, True): "extrapolation_only",
            (True, False): "in_sample_only", (False, False): "none"}[(t_bad, f_bad)]


def r2(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    d = float(np.sum((y - y.mean()) ** 2))
    return None if d == 0 or not np.all(np.isfinite(p)) else 1.0 - float(np.sum((y - p) ** 2)) / d


def recompute(eq, variant, row, n=200, seed=0):
    """Independent train/far R2 of the saved formula against the ground-truth fn."""
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import _runner_eval_formula
    m = re.match(r"^[a-z_0-9]+$", variant or "", re.I)
    var = variant if m and variant in eq.variable_names else None
    xmax, ceil = finite(row.get("extrap_x_train_max")), finite(row.get("extrap_far_ceiling"))
    formula = row.get("formula")
    if var is None or xmax is None or ceil is None or not isinstance(formula, str) or eq.fn is None:
        return None
    rng = np.random.default_rng(seed)
    names = eq.variable_names
    lo = eq.variable_ranges[var][0]

    def sample(a, b):
        cols = []
        for v in names:
            l, h = eq.variable_ranges[v]
            cols.append(rng.uniform(a, b, n) if v == var else rng.uniform(l, h, n))
        return np.column_stack(cols)

    out = {}
    for region, (a, b) in (("train", (lo, xmax)), ("far", (xmax, ceil))):
        X = sample(a, b)
        y = np.asarray(eq.fn(*[X[:, i] for i in range(X.shape[1])]), float)
        try:
            p = _runner_eval_formula(formula, X, list(names))
        except Exception:
            p = None
        out[region] = None if p is None else r2(y, p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("out_dir")
    a = ap.parse_args()
    run, out = Path(a.run_dir), Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    from hypatiax.protocols.experiment_protocol_benchmark_v2 import _build_feynman_equations
    eqs = _build_feynman_equations()
    rows = json.loads((run / "benchmark_results_extrap.json").read_text())
    rows = rows if isinstance(rows, list) else rows["results"]

    def find_eq(test):
        base = test.split(" [extrap:")[0]
        c = [e for e in eqs if base.startswith(e.description)]
        return max(c, key=lambda e: len(e.description)) if c else None

    recs = []
    for r in rows:
        eq = find_eq(r["test"])
        variant = (re.search(r"\[extrap:([^\]]+)\]", r["test"]) or [None, None])[1]
        train, far = finite(r.get("r2")), finite(r.get("extrap_r2_far"))
        has_pred = bool(r.get("success")) and (train is not None or far is not None)
        rc = recompute(eq, variant, r) if (eq and has_pred) else None
        rec = {
            "feynman_id": eq.feynman_id if eq else None, "law": eq.description if eq else r["test"].split(" [")[0],
            "domain": r["domain"], "difficulty": eq.difficulty if eq else None,
            "extrap_variant": variant, "ground_truth": eq.ground_truth if eq else None,
            "variables": ",".join(eq.variable_names) if eq else None,
            "method": r["method"], "method_family": family(r["method"]),
            "predicted_formula": (r.get("formula") or "").replace("\n", " ⏎ ")[:600],
            "has_prediction": has_pred, "train_r2": train, "far_r2": far,
            "far_nrmse": finite(r.get("extrap_nrmse_far")),
            "in_sample_fail": (train is None or train < THRESH) if has_pred else None,
            "far_fail": (far is None or far < THRESH) if has_pred else None,
            "category": category(train, far, has_pred),
            "recomputed_train_r2": None if not rc else rc["train"],
            "recomputed_far_r2": None if not rc else rc["far"],
            "runtime_s": finite(r.get("runtime")),
        }
        rec["is_failure"] = rec["category"] != "none"
        recs.append(rec)

    cols = list(recs[0])
    with open(out / "failures_by_method.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(recs)
    (out / "failures_by_method.json").write_text(json.dumps(recs, indent=1))

    # candidate-level table (HybridDiscovery v50.2)
    cand_rows = []
    for x in json.loads((run / "discovery_reports_extrap.json").read_text())["records"]:
        rp = x["discovery_report"]
        pareto = set(rp.get("pareto_candidate_ids") or [])
        for c in rp.get("candidates", []):
            hard_fail = [o["constraint_id"] for o in c.get("constraint_outcomes", [])
                         if o.get("status") == "fail" and o.get("severity") == "hard"]
            cand_rows.append({
                "domain": x["domain"], "law": x["equation"].split(" [")[0], "variant": (re.search(r"\[extrap:([^\]]+)\]", x["equation"]) or [0, None])[1],
                "report_status": rp["status"], "candidate_id": c["candidate_id"], "source": c["source"],
                "expression": c["expression"][:400], "on_pareto": c["candidate_id"] in pareto,
                "selected": c["candidate_id"] == rp.get("selected_candidate_id"),
                "hard_constraint_failures": ";".join(hard_fail),
            })
    with open(out / "candidates_v50_2.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, list(cand_rows[0]))
        w.writeheader()
        w.writerows(cand_rows)

    # summary
    cat = Counter((r["method_family"], r["category"]) for r in recs)
    agree = [abs(r["recomputed_far_r2"] - r["far_r2"]) for r in recs
             if r["recomputed_far_r2"] is not None and r["far_r2"] is not None and r["far_r2"] > -1]
    summary = {
        "records": len(recs), "failures": sum(r["is_failure"] for r in recs),
        "by_family_and_category": {f"{k[0]}|{k[1]}": v for k, v in sorted(cat.items())},
        "recomputed_records": sum(r["recomputed_far_r2"] is not None for r in recs),
        "recomputed_far_r2_within_0.05_of_saved": sum(d <= 0.05 for d in agree), "recomputed_compared": len(agree),
        "v50_2_candidates": len(cand_rows), "v50_2_candidates_by_source": dict(Counter(c["source"] for c in cand_rows)),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
