"""Exp1 blend variant: y = NN + theta * (LLM - NN), theta in [0, 1].

The LLM sees the inner-training rows (x, y) and far-region INPUTS only.
theta is fitted on the outer edge of the training range and frozen before the
interpolation and far regions are scored. Far-region y is used for scoring only.

Arms: nn, llm, router (unchanged v3c routing, same formula and NN fit),
blend_ridge (headline), blend_lasso, blend_elasticnet.

New method, designed after the v3c controls smoke. It does not change v3c.

    python -m hypatiax.experiments.benchmarks.exp1_blend_variant \
        --seed 42 --strata controls --out blend_seed42.json
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

from hypatiax.experiments.benchmarks import exp1_failure_benchmark as base

# Fixed before any far-region result is seen.
EDGE_FRAC = 0.2
INTERP_FRAC = 0.2
LAMBDAS = (0.0, 0.01, 0.1, 1.0)
MAX_TOKENS = 4000  # 1000 cut replies off before the function
PENALTIES = {"ridge": 0.0, "lasso": 1.0, "elasticnet": 0.5}
HEADLINE = "blend_ridge"


def split_training(X_tr, seed, var_idx, direction):
    """Return (inner, edge, interp) row indices of the training range."""
    order = np.argsort(X_tr[:, var_idx], kind="stable")
    if direction == "low":
        order = order[::-1]
    n_edge = max(5, int(round(EDGE_FRAC * len(order))))
    rest, edge = order[:-n_edge], order[-n_edge:]
    shuffled = np.random.default_rng(seed).permutation(rest)
    n_interp = max(5, int(round(INTERP_FRAC * len(rest))))
    return np.sort(shuffled[n_interp:]), edge, np.sort(shuffled[:n_interp])


def fit_theta(y, llm, nn, lam, alpha, scale):
    """Penalised one-coefficient fit, shrunk towards 0 (the NN). alpha: 0 ridge, 1 lasso."""
    if llm is None:
        return 0.0
    d, r = (llm - nn) / scale, (y - nn) / scale
    if not (np.all(np.isfinite(d)) and np.all(np.isfinite(r))):
        return 0.0
    s, q = float(np.mean(d * r)), float(np.mean(d * d))
    num = np.sign(s) * max(abs(s) - lam * alpha, 0.0)
    den = q + lam * (1.0 - alpha)
    return float(np.clip(num / den, 0.0, 1.0)) if den > 0 else 0.0


def choose_theta(y, llm, nn, alpha, scale, seed, folds=5):
    """Pick lambda by K-fold CV on the edge rows (ties: more shrinkage), then refit on all of them."""
    if llm is None:
        return 0.0, None
    parts = np.array_split(np.random.default_rng(seed).permutation(len(y)), folds)
    best_lam, best_err = None, np.inf
    for lam in sorted(LAMBDAS, reverse=True):
        err = 0.0
        for held in parts:
            keep = np.setdiff1d(np.arange(len(y)), held)
            t = fit_theta(y[keep], llm[keep], nn[keep], lam, alpha, scale)
            pred = nn[held] + t * (llm[held] - nn[held]) if t > 0 else nn[held]
            err += float(np.sum(((y[held] - pred) / scale) ** 2))
        if err < best_err - 1e-12:
            best_lam, best_err = lam, err
    if best_lam is None:
        return 0.0, None
    return fit_theta(y, llm, nn, best_lam, alpha, scale), best_lam


def blend(llm, nn, theta):
    """theta == 0 is the NN. theta > 0 with no LLM prediction is undefined, never swapped for NN."""
    if theta == 0.0:
        return nn
    return None if llm is None else nn + theta * (llm - nn)


def build_prompt(var_names, X_fit, y_fit, far_X, constants=None):
    """Takes no far-region y by construction."""
    rows = "\n".join(", ".join(f"{v:.6g}" for v in x) + f" -> {t:.6g}" for x, t in zip(X_fit, y_fit))
    pick = np.linspace(0, len(far_X) - 1, min(10, len(far_X))).astype(int)
    far = "\n".join(", ".join(f"{v:.6g}" for v in x) for x in far_X[pick])
    args = ", ".join(var_names)
    return (
        "Find a formula y = f(inputs) that fits the data and stays valid outside the sampled range.\n"
        f"Inputs, in order: {args}\nConstants: {json.dumps(constants or {})}\n\n"
        f"Training rows (inputs -> y, noisy):\n{rows}\n\n"
        f"You will also be evaluated at inputs like these (y not shown):\n{far}\n\n"
        "Return ONLY a Python function, with numeric coefficients written in, no imports:\n"
        f"def formula({args}):\n    return <expression using np.*>\n"
    )


def extract_formula(text):
    """The `def formula` block of a reply, without surrounding prose or fences ("" if none).
    With several definitions the last one wins."""
    lines = text.splitlines()
    starts = [i for i, ln in enumerate(lines) if ln.startswith("def formula")]
    if not starts:
        return ""
    block = [lines[starts[-1]]]
    for ln in lines[starts[-1] + 1:]:
        if ln.strip() and not ln[0].isspace():
            break
        block.append(ln)
    return "\n".join(block).strip()


def ask_llm(bench, prompt):
    """One live call. No retries."""
    info = {"python_code": None, "llm_called": False, "bypass_kind": "none",
            "success": False, "llm_source": "blend_variant", "error": None}
    try:
        from anthropic import Anthropic
        from hypatiax.core.llm_call import create_message
        client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"],
                           timeout=float(os.environ.get("LLM_METHOD_TIMEOUT", "120")), max_retries=0)
        info.update(llm_called=True, bypass_kind="live")
        resp = create_message(client, model=bench.LLM_MODEL, max_tokens=MAX_TOKENS,
                              messages=[{"role": "user", "content": prompt}])
        reply = resp.content[0].text
        code = extract_formula(reply)
        info.update(python_code=code, formula=code, success=bool(code), reply=reply,
                    stop_reason=getattr(resp, "stop_reason", None))
    except Exception as exc:  # recorded, never imputed
        info["error"] = f"{type(exc).__name__}: {exc}"
    return info


def run_case(bench, case, seed, llm=ask_llm):
    name, X, y, var_names, meta = case
    X_tr, y_tr, X_far, y_far = base.protocol_split(X, y, meta)
    sd = base.split_details("v3c", X_tr, X_far, var_names, meta)
    inner, edge, interp = split_training(X_tr, seed, sd["split_var_idx"], sd["split_type"])
    regions = {"edge": (X_tr[edge], y_tr[edge]), "interp": (X_tr[interp], y_tr[interp]),
               "far": (X_far, y_far)}
    X_fit, y_fit = X_tr[inner], y_tr[inner]
    X_all = np.vstack([regions[k][0] for k in regions])
    y_all = np.concatenate([regions[k][1] for k in regions])

    nn_res = bench._train_and_eval_nn(X_fit, y_fit, X_all, y_all, split_metadata=sd)
    if nn_res.get("y_pred_test") is None:
        raise RuntimeError(f"NN produced no predictions: {nn_res.get('failure_reason')}")
    cuts = np.cumsum([len(regions[k][1]) for k in regions])[:-1]
    nn = dict(zip(regions, np.split(np.asarray(nn_res["y_pred_test"], float).reshape(-1), cuts)))

    constants = meta.get("constants") or {}
    info = llm(bench, build_prompt(var_names, X_fit, y_fit, X_far, constants))
    code = info.get("python_code") or ""
    pred = {}
    for k, (Xk, _) in regions.items():
        p = bench._execute_formula(code, Xk, constants=constants) if "def formula" in code else None
        p = None if p is None else np.asarray(p, float).reshape(-1)
        pred[k] = p if p is not None and np.all(np.isfinite(p)) else None

    # Why a formula could not be scored, per region. An unusable reply is not an API error.
    rejected = {}
    diagnose = getattr(bench, "_execute_formula_diagnostic", None)
    for k, (Xk, _) in regions.items():
        if pred[k] is None:
            why = {}
            if "def formula" not in code:
                why = {"failure_reason": "no_formula_in_reply"}
            elif diagnose:
                why = diagnose(code, Xk, constants=constants)
            rejected[k] = ": ".join(str(why[f]) for f in ("failure_reason", "detail") if why.get(f)) or "unusable"

    def r2(k, p):
        return None if p is None else base.fin(bench._r2_checked(regions[k][1], p)[0])

    scale = float(np.std(y_fit)) or 1.0
    arms = {"nn": {k: r2(k, nn[k]) for k in ("interp", "far")},
            "llm": {k: r2(k, pred[k]) for k in ("interp", "far")}}
    for pen, alpha in PENALTIES.items():
        theta, lam = choose_theta(regions["edge"][1], pred["edge"], nn["edge"], alpha, scale, seed)
        arms[f"blend_{pen}"] = {"theta": theta, "lambda": lam,
                                **{k: r2(k, blend(pred[k], nn[k], theta)) for k in ("interp", "far")}}

    # Unchanged v3c routing on the same formula and NN fit, once per scored region.
    original = bench._generate_llm_formula
    bench._generate_llm_formula = lambda *a, **k: dict(info)
    try:
        arms["router"] = {}
        for k in ("interp", "far"):
            Xk, yk = regions[k]
            sliced = dict(nn_res, y_pred_test=nn[k], test_r2=bench._r2_checked(yk, nn[k])[0])
            res = bench._hybrid_predict_and_eval(
                name, meta["stratum"], X_fit, y_fit, Xk, yk, var_names,
                dict(meta, extrapolation_test=k == "far", extrapolation_intractable=False),
                llm_attempt_state={}, nn_result=sliced, split_metadata=sd)
            arms["router"][k] = base.fin(res.get("test_r2"))
            arms["router"][f"decision_{k}"] = res.get("decision")
    finally:
        bench._generate_llm_formula = original

    return {"equation_id": name, "stratum": meta["stratum"], "seed": seed, "headline": HEADLINE,
            "n_rows": {"inner": len(inner), "edge": len(edge), "interp": len(interp), "far": len(y_far)},
            "llm": {**{k: info.get(k) for k in ("llm_called", "bypass_kind", "error", "stop_reason", "reply")},
                    "rejected": rejected},
            "formula": code or None, "arms": arms}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--strata", nargs="+", default=["controls"])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    bench = base.load_benchmark("v3c", a.seed)
    _, cases = base.load_cases(a.strata)
    records = []
    for case in cases:
        t0 = time.perf_counter()
        rec = run_case(bench, case, a.seed)
        rec["time_s"] = round(time.perf_counter() - t0, 2)
        records.append(rec)
        far = {k: v.get("far") for k, v in rec["arms"].items()}
        print(f"{rec['equation_id']} seed={a.seed} theta={rec['arms'][HEADLINE]['theta']:.3f} "
              f"llm={ {k: v for k, v in rec['llm'].items() if k != 'reply'} } far_r2={far}", flush=True)
        if rec["llm"].get("rejected"):
            print(f"  reply: {rec['llm'].get('reply')!r}", flush=True)
        a.out.write_text(json.dumps(base.json_safe({"seed": a.seed, "records": records}), indent=2))

    # A failed call or unusable formula leaves blends equal to the NN; do not exit 0 on such a run.
    failed = [r["equation_id"] for r in records if r["llm"]["error"] or r["llm"].get("rejected")]
    if failed:
        raise SystemExit(f"No usable LLM formula for {len(failed)}/{len(records)} cases: {', '.join(failed)}")


if __name__ == "__main__":
    main()
