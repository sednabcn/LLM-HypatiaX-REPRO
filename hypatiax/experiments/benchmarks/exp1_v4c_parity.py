"""Which information-parity rule should the confirmatory study use?

In v4c the LLM saw far-region inputs and the baselines did not use them.
  Rule A: remove far-region inputs from the LLM prompt.
  Rule B: let the baselines use far-region inputs too.

Rule fixed in this file before either new arm was run. v4c results were already
known, and the equations are the v4c ones, so this only chooses a design. It is
not evidence for or against the LLM, and these equations stay out of the
confirmatory set.

Rule B as tested: a baseline candidate (each family and each degree or term
count) is dropped if, on the unlabeled far inputs, any prediction is non-finite
or is further than K * range(y_fit) from mean(y_fit). The choice among the rest
is made on the edge rows as before. If none is left, the training mean is used.
K = 10 is primary; 3 and 100 are sensitivity checks. Far-region y is used for
scoring only. This is one way to use unlabeled inputs, not the only one.

Choice, using each side's own success count (never blend minus baseline, so the
rule cannot be picked for favouring a result). "Material" is 4 equations, half
of the v4c difference of 8.
  1. B is viable only if far inputs raise baseline successes by 4 or more at
     every K. If not, the baselines cannot use what the LLM is given: choose A.
  2. If B is viable, run the live arm. Choose B only if removing far inputs
     changes LLM-formula successes by 4 or more; otherwise choose A, which adds
     no design choice.

    python -m hypatiax.experiments.benchmarks.exp1_v4c_parity offline --out DIR
    python -m hypatiax.experiments.benchmarks.exp1_v4c_parity live --seeds 42 --out DIR   # paid
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from hypatiax.experiments.benchmarks import exp1_blend_variant as blendlib
from hypatiax.experiments.benchmarks import exp1_failure_benchmark as base
from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v4c as v4c

SAVED = Path(__file__).resolve().parents[2] / "data/results/comparison_results/exp1_v4c/full"
SEEDS = (42, 99, 123, 777, 2024)
PRIMARY_K = 10.0
KS = (3.0, PRIMARY_K, 100.0)
MATERIAL = 4


def candidates(X_fit, y_fit, X_edge, y_edge, X_all):
    """[(family, edge error, predictions on X_all)], in v4c's order of preference."""
    out = []

    def add(family, pred):
        if pred is not None and np.all(np.isfinite(pred[:len(y_edge)])):
            out.append((family, v4c._mse(y_edge, pred[:len(y_edge)]), pred))

    add("mean", np.full(len(X_all), float(np.mean(y_fit))))
    add("linear", v4c._monomials(X_all, 1) @ v4c._lstsq(v4c._monomials(X_fit, 1), y_fit))
    for degree in (1, 2, 3, 4):
        A = v4c._monomials(X_fit, degree)
        if A.shape[1] > len(y_fit) // 2:
            break
        add("poly", v4c._monomials(X_all, degree) @ v4c._lstsq(A, y_fit))
    X_sel = np.vstack([X_fit, X_edge])
    if (np.all(y_fit > 0) or np.all(y_fit < 0)) and np.all(X_sel != 0):
        def design(X):
            with np.errstate(all="ignore"):
                return np.column_stack([np.ones(len(X)), np.log(np.abs(X))])
        w = v4c._lstsq(design(X_fit), np.log(np.abs(y_fit)))
        with np.errstate(all="ignore"):
            add("power", np.sign(y_fit[0]) * np.exp(design(X_all) @ w))
    L_fit, L_edge, L_all = v4c._library(X_fit), v4c._library(X_edge), v4c._library(X_all)
    usable = [j for j in range(L_fit.shape[1])
              if np.all(np.isfinite(L_fit[:, j])) and np.all(np.isfinite(L_edge[:, j]))]
    chosen = []
    for _ in range(v4c.MAX_TERMS):
        trials = []
        for j in usable:
            if j in chosen:
                continue
            A = np.column_stack([np.ones(len(y_fit)), L_fit[:, chosen + [j]]])
            with np.errstate(all="ignore"):
                w = v4c._lstsq(A, y_fit)
                err = v4c._mse(y_fit, A @ w)
            if np.isfinite(err):
                trials.append((err, j, w))
        if not trials:
            break
        _, j, w = min(trials, key=lambda t: (t[0], t[1]))
        chosen.append(j)
        with np.errstate(all="ignore"):
            add("sparse", np.column_stack([np.ones(len(X_all)), L_all[:, chosen]]) @ w)
    return out


def select(cands, y_fit, n_edge, k=None):
    """(family, predictions). k=None is the v4c baseline; a number applies rule B."""
    if k is not None:
        centre, limit = float(np.mean(y_fit)), k * float(np.ptp(y_fit))
        cands = [c for c in cands if np.all(np.isfinite(c[2][n_edge:]))
                 and np.all(np.abs(c[2][n_edge:] - centre) <= limit)]
        if not cands:
            return "mean", None
    family, _, pred = min(cands, key=lambda c: (c[1], v4c.BASELINES.index(c[0])))
    return family, pred


def prompt_without_far(var_names, X_fit, y_fit, constants=None):
    """The v4c prompt with the far-input paragraph removed and nothing else changed."""
    full = blendlib.build_prompt(var_names, X_fit, y_fit, X_fit, constants)
    head, rest = full.split("You will also be evaluated at inputs like these", 1)
    return head + rest[rest.index("Return ONLY"):]


def prepare(case):
    name, X, y, var_names, meta = case
    X_tr, y_tr, X_far, y_far = base.protocol_split(X, y, meta)
    sd = base.split_details("v3c", X_tr, X_far, var_names, meta)
    fit, edge = v4c.split_fit_edge(X_tr, sd["split_var_idx"], sd["split_type"])
    return (X_tr[fit], y_tr[fit], X_tr[edge], y_tr[edge], X_far, y_far)


def llm_predictions(bench, code, X_edge, X_far, constants):
    if "def formula" not in code:
        return None
    parts = [v4c.evaluate_formula(bench, code, X, constants) for X in (X_edge, X_far)]
    return None if any(why for _, why in parts) else np.concatenate([p for p, _ in parts])


def score(bench, y_far, pred, n_edge):
    if pred is None or not np.all(np.isfinite(pred[n_edge:])):
        return None
    return base.fin(bench._r2_checked(y_far, pred[n_edge:])[0])


def arms(bench, case, seed, codes):
    """Far R^2 of every baseline rule, and of every given LLM formula with its blends."""
    X_fit, y_fit, X_edge, y_edge, X_far, y_far = prepare(case)
    meta, n_edge = case[4], len(y_edge)
    X_all = np.vstack([X_edge, X_far])
    cands = candidates(X_fit, y_fit, X_edge, y_edge, X_all)
    chosen = {"plain": select(cands, y_fit, n_edge)}
    for k in KS:
        family, pred = select(cands, y_fit, n_edge, k)
        chosen[f"k{k:g}"] = (family, np.full(len(X_all), float(np.mean(y_fit))) if pred is None else pred)
    out = {f"baseline_{r}": score(bench, y_far, p, n_edge) for r, (_, p) in chosen.items()}
    scale = float(np.std(y_fit)) or 1.0
    for tag, code in codes.items():
        llm = llm_predictions(bench, code, X_edge, X_far, meta.get("constants") or {})
        out[f"llm_{tag}"] = score(bench, y_far, llm, n_edge)
        for rule, (_, ref) in chosen.items():
            theta, _ = blendlib.choose_theta(y_edge, None if llm is None else llm[:n_edge],
                                             ref[:n_edge], 0.0, scale, seed)
            out[f"blend_{tag}_{rule}"] = score(bench, y_far, blendlib.blend(llm, ref, theta), n_edge)
    return out, chosen["plain"][0]


def summarize(records):
    """Successes per arm on the median over seeds (undefined ranks worst), and the medians."""
    by = {}
    for r in records:
        by.setdefault(r["equation_id"], []).append(r)
    ok = {}
    for eq, rs in by.items():
        ok[eq] = {a: float(np.median([-np.inf if r["far_r2"][a] is None else r["far_r2"][a]
                                      for r in rs])) >= v4c.SUCCESS_R2 for a in rs[0]["far_r2"]}
    cluster = {eq: rs[0]["cluster"] or eq for eq, rs in by.items()}
    return ok, cluster


def compare(ok, cluster, a, b):
    """a against b: wins and losses per equation and per family (sign of net wins)."""
    net, wins, losses = {}, 0, 0
    for eq, v in ok.items():
        d = int(v[a]) - int(v[b])
        wins, losses = wins + (d > 0), losses + (d < 0)
        net[cluster[eq]] = net.get(cluster[eq], 0) + d
    fw, fl = sum(v > 0 for v in net.values()), sum(v < 0 for v in net.values())
    return {"a": sum(v[a] for v in ok.values()), "b": sum(v[b] for v in ok.values()),
            "wins": wins, "losses": losses, "p": v4c.sign_test(wins, losses),
            "family_wins": fw, "family_losses": fl, "family_p": v4c.sign_test(fw, fl)}


def baseline_gains(ok):
    plain = sum(v["baseline_plain"] for v in ok.values())
    return {k: sum(v[f"baseline_k{k:g}"] for v in ok.values()) - plain for k in KS}


def decide(gains, llm_change=None):
    if min(gains.values()) < MATERIAL:
        return "A"
    if llm_change is None:
        return "needs the live arm"
    return "B" if abs(llm_change) >= MATERIAL else "A"


def load_saved(seed):
    records = json.loads((SAVED / f"seed{seed}" / "v4c_full_records.json").read_text())["records"]
    return {r["equation_id"]: r for r in records}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=("offline", "live"))
    ap.add_argument("--seeds", type=int, nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    seeds = a.seeds or (SEEDS if a.mode == "offline" else (42,))
    _, cases = base.load_cases()
    cases = [c for c in cases if not v4c.excluded(c[0])]
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"parity_{a.mode}_records.json"
    records = json.loads(path.read_text())["records"] if path.exists() else []
    done = {(r["equation_id"], r["seed"]) for r in records}
    mismatches = []
    for seed in seeds:
        bench = base.load_benchmark("v3c", seed)
        saved = load_saved(seed) if a.mode == "offline" else None
        for case in cases:
            if (case[0], seed) in done:
                continue
            extra = {}
            if a.mode == "offline":
                codes = {"far": saved[case[0]].get("formula") or ""}
            else:  # both prompts are called now, so model drift cannot separate them
                X_fit, y_fit, _, _, X_far, _ = prepare(case)
                constants = case[4].get("constants") or {}
                prompts = {"far": blendlib.build_prompt(case[3], X_fit, y_fit, X_far, constants),
                           "blind": prompt_without_far(case[3], X_fit, y_fit, constants)}
                extra["llm"] = {t: blendlib.ask_llm(bench, p) for t, p in prompts.items()}
                errors = [i["error"] for i in extra["llm"].values() if i["error"]]
                if errors:
                    raise SystemExit(f"LLM call failed on {case[0]}: {errors[0]} (rerun to resume)")
                codes = {t: i.get("python_code") or "" for t, i in extra["llm"].items()}
            far_r2, family = arms(bench, case, seed, codes)
            records.append({"equation_id": case[0], "cluster": case[4].get("cluster"), "seed": seed,
                            "selected_baseline": family, "far_r2": far_r2, **extra})
            if a.mode == "offline":  # the v4c arms must come out as published
                old = saved[case[0]]["far_r2"]
                for new, was in (("baseline_plain", "baseline_selected"), ("llm_far", "llm"),
                                 ("blend_far_plain", "blend_base")):
                    x, y = far_r2[new], old[was]
                    if (x is not None and x >= v4c.SUCCESS_R2) != (y is not None and y >= v4c.SUCCESS_R2):
                        mismatches.append([seed, case[0], new, x, y])
            path.write_text(json.dumps(base.json_safe({"records": records})))
        print(f"seed {seed} done", flush=True)
    ok, cluster = summarize(records)
    gains = baseline_gains(ok)
    llm_change = None
    comparisons = {"B_plain": compare(ok, cluster, "blend_far_plain", "baseline_plain")}
    for k in KS:
        comparisons[f"rule_B_k{k:g}"] = compare(ok, cluster, f"blend_far_k{k:g}", f"baseline_k{k:g}")
    if a.mode == "live":
        llm_change = sum(v["llm_blind"] - v["llm_far"] for v in ok.values())
        comparisons["rule_A"] = compare(ok, cluster, "blend_blind_plain", "baseline_plain")
        comparisons["llm_blind_vs_far"] = compare(ok, cluster, "llm_blind", "llm_far")
    comparisons["v4c_as_run"] = comparisons.pop("B_plain")
    summary = {"mode": a.mode, "seeds": list(seeds), "n_equations": len(ok),
               "baseline_gain_by_k": {f"{k:g}": g for k, g in gains.items()},
               "llm_change_without_far": llm_change, "decision": decide(gains, llm_change),
               "comparisons": comparisons, "reproduction_mismatches": mismatches}
    (a.out / f"parity_{a.mode}_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
