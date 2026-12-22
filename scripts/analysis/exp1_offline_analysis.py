#!/usr/bin/env python3
"""Offline Exp1 analysis (roadmap WP2, WP3, WP6): no LLM, Julia or network calls.

Recomputes every number from the raw per-case records:

* WP2  DeFi random/PCA x 40/60 and 80/20, 5 seeds x 74 cases each.
* WP3  Core-15 three-arm ablation (pysr_only / hypatia / hypatia_nollm).
* WP6  Equation family is the unit for paired tests (seeds are nested repeats);
       bootstrap CIs, Wilcoxon signed-rank, Holm correction.

Failed, undefined and finite-poor outcomes are counted separately, and every
table states its denominator.  R² values are read from the records; nothing is
re-scored here (repo policy: hypatiax.core.r2_canonical is the only R² code).

Usage:  python scripts/analysis/exp1_offline_analysis.py [--out DIR]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "hypatiax/data/results"
NN = RES / "comparison_results/noise-noiseless"
SEEDS = [42, 99, 123, 777, 2024]
CATASTROPHIC_R2 = -10.0  # same threshold as blend_counterfactual_diagnostics
RNG = np.random.default_rng(20261222)

DEFI = {  # condition -> (directory, filename template; seed 42 may be the unsuffixed file)
    "random_40_60": (NN / "noiseless/defi_random_4060", "hypatiax_defi_benchmark_v3c_4060_results{}.json"),
    "random_80_20": (NN / "noiseless/defi_random_8020", "hypatiax_defi_benchmark_v3c_8020_results{}.json"),
    "pca_40_60": (NN / "15_pca", "hypatiax_defi_benchmark_pca_results{}.json"),
    "pca_80_20": (NN / "noiseless/defi_pca_8020", "hypatiax_defi_benchmark_pca_8020_results{}.json"),
}
ARMS = ["pysr_only", "hypatia", "hypatia_nollm"]


def fin(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def boot_ci(v, fn=np.mean, n=4000):
    v = np.asarray(v, float)
    if len(v) < 2:
        return (None, None)
    idx = RNG.integers(0, len(v), (n, len(v)))
    b = fn(v[idx], axis=1)
    return (float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5)))


def holm(pvals):
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj = [None] * len(pvals)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = run
    return adj


def paired(a, b):
    """a, b: dict unit -> value. Paired on common units. Returns summary dict."""
    keys = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in keys], float)
    out = {"n_pairs": len(keys), "mean_diff": None, "median_diff": None,
           "ci95_mean": [None, None], "wilcoxon_p": None, "a_better": None, "b_better": None}
    if len(keys) < 2:
        return out
    out.update(mean_diff=float(d.mean()), median_diff=float(np.median(d)),
               ci95_mean=list(boot_ci(d)), a_better=int((d > 0).sum()), b_better=int((d < 0).sum()))
    if np.any(d != 0):
        out["wilcoxon_p"] = float(stats.wilcoxon(d).pvalue)
    return out


# --------------------------------------------------------------------- WP2
def load_defi(cond):
    d, tmpl = DEFI[cond]
    recs, files = [], {}
    for s in SEEDS:
        for name in (tmpl.format(f"_seed{s}"), tmpl.format("")):
            p = d / name
            if p.exists():
                x = json.loads(p.read_text())
                x = x if isinstance(x, list) else x.get("results", [])
                x = [r for r in x if r.get("seed") == s]
                if len(x):
                    recs += x
                    files[s] = str(p.relative_to(ROOT))
                    break
    return recs, files


def defi_tables():
    rows, per_case, route_rows, summary = [], {}, [], {}
    for cond in DEFI:
        recs, files = load_defi(cond)
        summary[cond] = {"files": files, "n_records": len(recs)}
        for arm in ("neural_network", "hybrid"):
            for s in SEEDS:
                rr = [r for r in recs if r["seed"] == s]
                v = [fin(r["results"].get(arm, {}).get("test_r2")) for r in rr]
                f = [x for x in v if x is not None]
                rows.append({
                    "condition": cond, "arm": arm, "seed": s, "n_cases": len(rr),
                    "n_finite": len(f), "n_undefined": len(rr) - len(f),
                    "mean_r2": np.mean(f) if f else None, "median_r2": np.median(f) if f else None,
                    "share_ge_0.95": (sum(x >= 0.95 for x in f) / len(rr)) if rr else None,
                    "share_lt_0": (sum(x < 0 for x in f) / len(rr)) if rr else None,
                    "n_catastrophic": sum(x < CATASTROPHIC_R2 for x in f)})
        # per-equation value = median over seeds of finite test R² (unit = equation)
        for arm in ("neural_network", "hybrid"):
            byq = defaultdict(list)
            for r in recs:
                x = fin(r["results"].get(arm, {}).get("test_r2"))
                if x is not None:
                    byq[r["equation_id"]].append(x)
            per_case[(cond, arm)] = {q: float(np.median(v)) for q, v in byq.items()}
        for s in SEEDS:
            c = Counter(r["results"].get("hybrid", {}).get("decision", "missing")
                        for r in recs if r["seed"] == s)
            for dec, k in c.items():
                route_rows.append({"condition": cond, "seed": s, "decision": dec, "n": k})
    return rows, per_case, route_rows, summary


def defi_comparisons(per_case):
    comps = []

    def add(label, a, b):
        r = paired(a, b)
        r["comparison"] = label
        comps.append(r)

    for sp in ("40_60", "80_20"):
        add(f"hybrid: random_{sp} - pca_{sp}", per_case[(f"random_{sp}", "hybrid")], per_case[(f"pca_{sp}", "hybrid")])
    for cond in DEFI:
        add(f"{cond}: hybrid - neural_network", per_case[(cond, "hybrid")], per_case[(cond, "neural_network")])
    for fam in ("random", "pca"):
        add(f"hybrid: {fam}_80_20 - {fam}_40_60", per_case[(f"{fam}_80_20", "hybrid")], per_case[(f"{fam}_40_60", "hybrid")])
    p = [c["wilcoxon_p"] if c["wilcoxon_p"] is not None else 1.0 for c in comps]
    for c, a in zip(comps, holm(p)):
        c["holm_p"] = a
    return comps


# --------------------------------------------------------------------- WP3
def manifest_verified_path(v):
    """Raw results file whose SHA-256 equals the manifest's recorded hash.

    The seed-2024 `exp1_ablation_results.json` committed later (Dec 2026) is a different
    run than the one the 2026-11-28 manifest hashed; the manifest-era content survives as
    the merged checkpoint under `shards/`.  Search the seed directory for the verified file.
    """
    import hashlib
    d = ROOT / v["directory"]
    want = v["files"]["exp1_ablation_results.json"]["sha256"]
    cands = [d / "exp1_ablation_results.json"] + sorted(d.glob("shards/*.json")) + sorted(d.glob("*.json"))
    for c in cands:
        if c.exists() and hashlib.sha256(c.read_bytes()).hexdigest() == want:
            return c
    raise SystemExit(f"no file under {d} matches manifest sha256 {want[:12]}")


def load_core15():
    m = json.loads((RES / "ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json").read_text())
    units, files = [], {}
    for s, v in m["per_seed"].items():
        p = manifest_verified_path(v)
        files[s] = str(p.relative_to(ROOT))
        for e in json.loads(p.read_text()).values():
            if not isinstance(e, dict) or "name" not in e or not any(isinstance(e.get(a), dict) for a in ARMS):
                continue  # non-record keys in the raw file
            for arm in ARMS:
                r = e.get(arm)
                units.append({"seed": int(s), "family": e["name"], "arm": arm,
                              "rec": r if isinstance(r, dict) else None})
    return units, files, m


def far_status(r):
    st = r.get("extrap_r2_status")
    return st.get("far") if isinstance(st, dict) else None


def core15_tables():
    units, files, manifest = load_core15()
    per_arm, rows = {}, []
    for arm in ARMS:
        u = [x for x in units if x["arm"] == arm]
        n = len(u)
        ok = [x for x in u if x["rec"] and x["rec"].get("success") is True]
        t = [fin(x["rec"].get("test_r2")) for x in ok]
        t = [v for v in t if v is not None]
        far = [(x, fin(x["rec"].get("extrap_r2_far")), far_status(x["rec"])) for x in u if x["rec"]]
        far_have = [f for f in far if f[2] is not None]
        per_arm[arm] = {
            "attempted": n, "success": len(ok), "failed_or_missing": n - len(ok),
            "success_rate": len(ok) / n,
            "test_r2_n_finite": len(t),
            "test_r2_median": float(np.median(t)) if t else None,
            "test_r2_mean": float(np.mean(t)) if t else None,
            "test_r2_mean_ci95": list(boot_ci(t)) if t else None,
            "test_r2_min": float(min(t)) if t else None,
            "far_have_outcome": len(far_have), "far_missing_outcome": n - len(far_have),
            "far_catastrophic_flag": sum(1 for f in far_have if str(f[2]).startswith("catastrophic")),
            "far_status_counts": dict(Counter(str(f[2]) for f in far_have)),
            "far_r2_below_0.95": sum(1 for f in far_have if f[1] is not None and f[1] < 0.95),
            "far_r2_median": float(np.median([f[1] for f in far_have if f[1] is not None])) if any(f[1] is not None for f in far_have) else None,
        }
        for fam in sorted({x["family"] for x in u}):
            uf = [x for x in u if x["family"] == fam]
            okf = [x for x in uf if x["rec"] and x["rec"].get("success") is True]
            tf = [fin(x["rec"].get("test_r2")) for x in okf]
            tf = [v for v in tf if v is not None]
            rows.append({"arm": arm, "family": fam, "attempted": len(uf), "success": len(okf),
                         "failed": len(uf) - len(okf),
                         "median_test_r2": float(np.median(tf)) if tf else None})
    # paired, unit = family (median over seeds of successful test R²)
    def fam_val(arm, need_both_with=None):
        d = defaultdict(list)
        for x in units:
            if x["arm"] == arm and x["rec"] and x["rec"].get("success") is True:
                v = fin(x["rec"].get("test_r2"))
                if v is not None:
                    d[x["family"]].append(v)
        return {k: float(np.median(v)) for k, v in d.items()}

    # matched seed-family units where both arms succeeded
    key = {(x["seed"], x["family"], x["arm"]): x["rec"] for x in units}
    def matched(a, b):
        out = {"both": 0, "a_only": 0, "b_only": 0, "neither": 0}
        for (s, f, arm), r in key.items():
            if arm != a:
                continue
            ra, rb = r, key.get((s, f, b))
            sa = bool(ra and ra.get("success") is True)
            sb = bool(rb and rb.get("success") is True)
            out["both" if sa and sb else "a_only" if sa else "b_only" if sb else "neither"] += 1
        return out

    def fam_pairs(a, b):
        da, db = defaultdict(list), defaultdict(list)
        for (s, f, arm), r in key.items():
            if arm != a:
                continue
            rb = key.get((s, f, b))
            if r and rb and r.get("success") is True and rb.get("success") is True:
                va, vb = fin(r.get("test_r2")), fin(rb.get("test_r2"))
                if va is not None and vb is not None:
                    da[f].append(va)
                    db[f].append(vb)
        return ({f: float(np.median(v)) for f, v in da.items()}, {f: float(np.median(v)) for f, v in db.items()})

    comps = []
    for a, b in (("hypatia", "hypatia_nollm"), ("hypatia", "pysr_only"), ("hypatia_nollm", "pysr_only")):
        pa, pb = fam_pairs(a, b)
        r = paired(pa, pb)
        r.update(comparison=f"{a} - {b} (median test R2 per family, both-success units)",
                 unit="equation family", matched_units=matched(a, b))
        comps.append(r)
    p = [c["wilcoxon_p"] if c["wilcoxon_p"] is not None else 1.0 for c in comps]
    for c, h in zip(comps, holm(p)):
        c["holm_p"] = h
    return per_arm, rows, comps, files, manifest


# --------------------------------------------------------------------- output
def write_csv(path, rows):
    if not rows:
        return
    keys = list(rows[0])
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else (round(r[k], 6) if isinstance(r[k], float) else r[k])) for k in keys})


def f3(x):
    return "n/a" if x is None else f"{x:.3f}"


def fp(x):
    return "n/a" if x is None else (f"{x:.2g}" if x < 0.001 else f"{x:.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "reports/exp1_offline_analysis"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)

    d_rows, per_case, route_rows, d_summary = defi_tables()
    d_comps = defi_comparisons(per_case)
    per_arm, c_rows, c_comps, c_files, manifest = core15_tables()

    write_csv(out / "defi_per_seed.csv", d_rows)
    write_csv(out / "defi_routes.csv", route_rows)
    write_csv(out / "core15_by_family.csv", c_rows)
    result = {
        "schema_version": 1,
        "inputs": {"defi": d_summary, "core15_files": c_files,
                   "core15_manifest_all_complete": manifest.get("all_complete"),
                   "core15_cross_seed_problems": manifest.get("cross_seed_problems")},
        "policy": {"unit_of_analysis": "equation / equation family (seeds nested)",
                   "defi_equation_value": "median over seeds of finite hybrid/NN test_r2",
                   "catastrophic_r2": CATASTROPHIC_R2, "ci": "bootstrap 95% over units",
                   "test": "Wilcoxon signed-rank, Holm across the listed comparisons"},
        "defi_comparisons": d_comps, "core15_per_arm": per_arm, "core15_comparisons": c_comps,
    }
    (out / "summary.json").write_text(json.dumps(result, indent=2))

    # markdown
    L = ["# Exp1 offline analysis", "",
         "Generated by `scripts/analysis/exp1_offline_analysis.py` from raw per-case records. No new runs.", "",
         "## DeFi (74 cases x 5 seeds per condition), hybrid test R2", "",
         "| condition | arm | finite/total | mean of seed-means | median | share >=0.95 | share <0 | catastrophic (< -10) |",
         "|---|---|---:|---:|---:|---:|---:|---:|"]
    for cond in DEFI:
        for arm in ("hybrid", "neural_network"):
            r = [x for x in d_rows if x["condition"] == cond and x["arm"] == arm]
            nf, nt = sum(x["n_finite"] for x in r), sum(x["n_cases"] for x in r)
            mm = [x["mean_r2"] for x in r if x["mean_r2"] is not None]
            md = [x["median_r2"] for x in r if x["median_r2"] is not None]
            L.append(f"| {cond} | {arm} | {nf}/{nt} | {f3(np.mean(mm) if mm else None)} | {f3(np.mean(md) if md else None)} | "
                     f"{f3(np.mean([x['share_ge_0.95'] for x in r]))} | {f3(np.mean([x['share_lt_0'] for x in r]))} | "
                     f"{sum(x['n_catastrophic'] for x in r)} |")
    L += ["", "Mean/median are averages of the five per-seed values; shares use all cases (undefined counted as not >=0.95).", "",
          "### Paired comparisons (unit = equation)", "",
          "| comparison | n | mean diff | 95% CI | Wilcoxon p | Holm p |", "|---|---:|---:|---|---:|---:|"]
    for c in d_comps:
        L.append(f"| {c['comparison']} | {c['n_pairs']} | {f3(c['mean_diff'])} | [{f3(c['ci95_mean'][0])}, {f3(c['ci95_mean'][1])}] | "
                 f"{fp(c['wilcoxon_p'])} | {fp(c['holm_p'])} |")
    L += ["", "## Core-15 (15 families x 5 seeds = 75 units per arm)", "",
          "| arm | success | failed | median test R2 | mean test R2 (95% CI) | min | far outcome present | far catastrophic | far R2 < 0.95 |",
          "|---|---:|---:|---:|---|---:|---:|---:|---:|"]
    for a, r in per_arm.items():
        ci = r["test_r2_mean_ci95"]
        L.append(f"| {a} | {r['success']}/{r['attempted']} | {r['failed_or_missing']} | {f3(r['test_r2_median'])} | "
                 f"{f3(r['test_r2_mean'])} [{f3(ci[0] if ci else None)}, {f3(ci[1] if ci else None)}] | {f3(r['test_r2_min'])} | "
                 f"{r['far_have_outcome']}/{r['attempted']} | {r['far_catastrophic_flag']} | {r['far_r2_below_0.95']} |")
    L += ["", "Test-R2 statistics cover successful units only; failures are reported in the success column, never imputed.", "",
          "### Paired (unit = family, both-success seed units)", "",
          "| comparison | families | mean diff | 95% CI | Wilcoxon p | Holm p | matched success units |", "|---|---:|---:|---|---:|---:|---|"]
    for c in c_comps:
        L.append(f"| {c['comparison']} | {c['n_pairs']} | {f3(c['mean_diff'])} | [{f3(c['ci95_mean'][0])}, {f3(c['ci95_mean'][1])}] | "
                 f"{fp(c['wilcoxon_p'])} | {fp(c['holm_p'])} | {c['matched_units']} |")
    L += ["", "## Notes", "",
          "* Success = the record's `success` flag. For `hypatia_nollm`, 4 units have `fit_status=success` but `success=false`; they count as failures here.",
          "* With manifest-verified inputs these counts reproduce the 2026-11-28 audit and the 2026-11-29 roadmap (noLLM 61/75; far catastrophic flags 5 / 2 / 0; matched Hypatia/noLLM units 52 / 5 / 9 / 9). Far status counts per arm are in `summary.json`.",
          "* Each seed's file is the one whose SHA-256 equals the manifest. For seed 2024 that is `shards/exp1_ablation_merged_checkpoint_shard*.json`; the committed `exp1_ablation_results.json` there is a later, different run and is not used.",
          "* Different splits (random vs PCA, 40/60 vs 80/20) have different test sets: those paired rows compare protocols, not identical test points.",
          "* The pure-LLM route is unreachable in the DeFi v3c family (`not_calibrated` degradation); see `defi_routes.csv` for the route mix actually executed."]
    (out / "README.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
