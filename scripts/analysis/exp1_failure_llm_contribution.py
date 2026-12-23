#!/usr/bin/env python3
"""LLM vs no-LLM contribution to far-region (extrapolation) R2 on the literature-failure dataset.

Input: merged per-seed files exp1_failure_<v3c|pca>_results_seed<N>.json (no network, no LLM).
Arms, all scored by the runner with the canonical R2 on the far region:
  no-LLM  = standalone NN (its quality gate included)      -> record arm "neural_network"
  LLM-only= the LLM formula alone                           -> record arm "llm_only"
  hybrid  = LLM + NN routed by the trust gate / ensemble    -> record arm "hybrid"
Unit of analysis = equation (seeds are repeats: values are averaged per equation first).
Contrasts: hybrid-noLLM (what the LLM adds to the pipeline), LLM-only-noLLM, hybrid-LLM-only.
Undefined values are counted, never imputed; Holm over all contrasts x strata.

Usage: python scripts/analysis/exp1_failure_llm_contribution.py --input-dir DIR [--out DIR]
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

THR = 0.95
ARMS = {"noLLM_nn": "neural_network", "llm_only": "llm_only", "hybrid": "hybrid"}
CONTRASTS = [("hybrid", "noLLM_nn"), ("llm_only", "noLLM_nn"), ("hybrid", "llm_only")]
RNG = np.random.default_rng(0)


def fin(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


def holm(p):
    order = sorted(range(len(p)), key=lambda i: (p[i] is None, p[i] if p[i] is not None else 1))
    adj, run, m = [None] * len(p), 0.0, sum(v is not None for v in p)
    for rank, i in enumerate(order):
        if p[i] is None:
            continue
        run = max(run, min(1.0, (m - rank) * p[i]))
        adj[i] = run
    return adj


def load(input_dir):
    per = defaultdict(lambda: defaultdict(dict))      # (stratum, eq) -> arm -> seed -> r2
    route, llm = Counter(), Counter()
    files = sorted(glob.glob(str(Path(input_dir) / "exp1_failure_*_results_seed*.json")))
    files = [f for f in files if "_chunk" not in f]
    for f in files:
        d = json.load(open(f))
        for r in d["records"]:
            k = (r["stratum"], r["equation_id"])
            for a, name in ARMS.items():
                v = r["far_region"]["per_arm"].get(name, {}).get("far_r2")
                per[k][a][d["seed"]] = fin(v)
            h = r["results"]["hybrid"]
            route[(r["stratum"], str(h.get("decision")))] += 1
            lo = r["results"].get("llm_only", {})
            llm[(r["stratum"], "llm_called" if lo.get("llm_called") else "llm_not_called")] += 1
            llm[(r["stratum"], "formula" if lo.get("has_formula") else "no_formula")] += 1
    return per, route, llm, files


def unit_values(per, stratum):
    """equation -> arm -> mean over seeds with a finite value, plus n_undefined counts."""
    out, undef = {}, Counter()
    for (s, eq), arms in per.items():
        if stratum not in (None, s):
            continue
        row = {}
        for a, byseed in arms.items():
            v = [x for x in byseed.values() if x is not None]
            undef[a] += sum(x is None for x in byseed.values())
            if v:
                row[a] = float(np.mean(v))
        out[(s, eq)] = row
    return out, undef


def contrast(units, a, b):
    keys = [k for k, r in units.items() if a in r and b in r]
    d = np.array([units[k][a] - units[k][b] for k in keys], float)
    o = {"n_pairs": len(keys), "mean_diff": None, "median_diff": None, "ci95_mean": [None, None],
         "wilcoxon_p": None, "a_better": None, "b_better": None,
         "a_far_failures": sum(units[k][a] < THR for k in keys), "b_far_failures": sum(units[k][b] < THR for k in keys)}
    if len(d) < 2:
        return o
    idx = RNG.integers(0, len(d), (4000, len(d)))
    bm = d[idx].mean(axis=1)
    o.update(mean_diff=float(d.mean()), median_diff=float(np.median(d)),
             ci95_mean=[float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))],
             a_better=int((d > 0.01).sum()), b_better=int((d < -0.01).sum()))
    if np.any(d != 0):
        o["wilcoxon_p"] = float(stats.wilcoxon(d).pvalue)
    return o


def analyse(input_dir):
    per, route, llm, files = load(input_dir)
    strata = sorted({s for s, _ in per})
    rows = []
    for st in strata + ["ALL"]:
        units, undef = unit_values(per, None if st == "ALL" else st)
        for a, b in CONTRASTS:
            c = contrast(units, a, b)
            rows.append({"stratum": st, "contrast": f"{a} - {b}", **c, "undefined_a": undef[a], "undefined_b": undef[b]})
    adj = holm([r["wilcoxon_p"] for r in rows])
    for r, p in zip(rows, adj):
        r["holm_p"] = p
    return {"files": [Path(f).name for f in files], "contrasts": rows,
            "routes": {f"{s}/{d}": n for (s, d), n in sorted(route.items())},
            "llm_usage": {f"{s}/{d}": n for (s, d), n in sorted(llm.items())},
            "note": "unit = equation, seeds averaged; helped/hurt use a 0.01 R2 margin; undefined never imputed"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--out", default="reports/exp1_failure_llm_contribution")
    a = ap.parse_args(argv)
    res = analyse(a.input_dir)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, indent=1))
    cols = list(res["contrasts"][0]) if res["contrasts"] else []
    with open(out / "contrasts.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in res["contrasts"]:
            w.writerow({k: (json.dumps(v) if isinstance(v, list) else v) for k, v in r.items()})
    print(f"{len(res['files'])} seed files -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
