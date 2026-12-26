"""v4c: a same-data comparison on the literature-failure protocol.

Rules, fixed in this file before any v4c result:

1. Same data. Each equation's training rows are split once into fit (80%) and
   edge (the outer 20%). Every method fits on the fit rows and, if it has a
   choice to make, makes it on the edge rows. The LLM is called once per
   equation; the llm, router and blend arms share that formula and the NN fit.
2. Non-LLM baselines: training mean, linear, polynomial, power law and a sparse
   term search (a small symbolic regression, not PySR).
3. Each equation counts once. With several seeds, its score is the median.
4. Pilot first: a fixed, hash-selected set of 24 equations, controls excluded.

Primary comparison: blend_base against baseline_selected, that is, what the LLM
adds to the best non-LLM baseline as chosen on the edge rows. Success is
far-region R^2 >= 0.95. Far-region y is used for scoring only.

v3c results already exist for every protocol equation, so the pilot set is not
unseen by the project; it was not chosen using any result.

    python -m hypatiax.experiments.benchmarks.hypatiax_defi_benchmark_v4c \
        --set pilot --seeds 42 --out-dir v4c_pilot

New method. It does not change v3c.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import multiprocessing
import os
import sys
import time
from pathlib import Path

import numpy as np

from hypatiax.experiments.benchmarks import exp1_blend_variant as blendlib
from hypatiax.experiments.benchmarks import exp1_failure_benchmark as base

EDGE_FRAC = 0.2
SUCCESS_R2 = base.FAR_FAILURE_R2
PILOT_PER_STRATUM = 8
PILOT_STRATA = ("literature_failures", "feynman_extrap", "generated_families")
PILOT_SALT = "v4c-pilot-1"
EXCLUDED = ("feynman-iii.8.54",)  # hung in every seed of the v3c run
BASELINES = ("mean", "linear", "poly", "power", "sparse")
ARMS = BASELINES + ("baseline_selected", "nn", "llm", "router", "blend_nn", "blend_base")
PRIMARY = ("blend_base", "baseline_selected")
RIDGE = 1e-8
MAX_TERMS = 3


def excluded(name):
    """Case names may carry a description before the equation id."""
    return any(name == e or name.endswith(" " + e) for e in EXCLUDED)


def pilot_cases(cases, per_stratum=PILOT_PER_STRATUM):
    """Deterministic pick by hash of the equation name; uses no data and no results."""
    out = []
    for stratum in PILOT_STRATA:
        pool = [c for c in cases if c[4]["stratum"] == stratum and not excluded(c[0])]
        pool.sort(key=lambda c: hashlib.sha256(f"{PILOT_SALT}:{c[0]}".encode()).hexdigest())
        out += pool[:per_stratum]
    return out


def split_fit_edge(X_tr, var_idx, direction):
    order = np.argsort(X_tr[:, var_idx], kind="stable")
    if direction == "low":
        order = order[::-1]
    n_edge = max(5, int(round(EDGE_FRAC * len(order))))
    return np.sort(order[:-n_edge]), order[-n_edge:]


# ---------------------------------------------------------------- baselines

def _lstsq(A, y):
    """Ridge-stabilised least squares with column scaling."""
    scale = np.linalg.norm(A, axis=0)
    scale[scale == 0] = 1.0
    B = A / scale
    w = np.linalg.solve(B.T @ B + RIDGE * np.eye(B.shape[1]), B.T @ y)
    return w / scale


def _monomials(X, degree):
    cols = [np.ones(len(X))]
    for d in range(1, degree + 1):
        for idx in itertools.combinations_with_replacement(range(X.shape[1]), d):
            cols.append(np.prod(X[:, idx], axis=1))
    return np.column_stack(cols)


def _library(X):
    """Candidate terms for the sparse search."""
    with np.errstate(all="ignore"):
        cols = [X[:, i] for i in range(X.shape[1])]
        cols += [X[:, i] ** 2 for i in range(X.shape[1])]
        cols += [1.0 / X[:, i] for i in range(X.shape[1])]
        cols += [np.sqrt(np.abs(X[:, i])) for i in range(X.shape[1])]
        cols += [np.log(np.abs(X[:, i])) for i in range(X.shape[1])]
        cols += [np.exp(np.clip(X[:, i], -30, 30)) for i in range(X.shape[1])]
        cols += [np.sin(X[:, i]) for i in range(X.shape[1])]
        cols += [np.cos(X[:, i]) for i in range(X.shape[1])]
        for i, j in itertools.combinations(range(X.shape[1]), 2):
            cols += [X[:, i] * X[:, j], X[:, i] / X[:, j], X[:, j] / X[:, i]]
    return np.column_stack(cols)


def _mse(y, p):
    if p is None or not np.all(np.isfinite(p)):
        return np.inf
    with np.errstate(all="ignore"):
        return float(np.mean((y - p) ** 2))


def fit_baselines(X_fit, y_fit, X_edge, y_edge, X_all):
    """{name: predictions on X_all, or None}. Choices are made on the edge rows only."""
    out = {"mean": np.full(len(X_all), float(np.mean(y_fit)))}
    n_fit = len(y_fit)
    X_sel = np.vstack([X_fit, X_edge])

    A = _monomials(X_fit, 1)
    out["linear"] = _monomials(X_all, 1) @ _lstsq(A, y_fit)

    best = (np.inf, None)
    for degree in (1, 2, 3, 4):
        A = _monomials(X_fit, degree)
        if A.shape[1] > n_fit // 2:
            break
        w = _lstsq(A, y_fit)
        err = _mse(y_edge, _monomials(X_edge, degree) @ w)
        if err < best[0]:
            best = (err, _monomials(X_all, degree) @ w)
    out["poly"] = best[1]

    # y = c * prod |x_i|^p_i, for targets and inputs of one sign
    out["power"] = None
    one_sign = np.all(y_fit > 0) or np.all(y_fit < 0)
    if one_sign and np.all(X_sel != 0):
        def design(X):
            with np.errstate(all="ignore"):
                return np.column_stack([np.ones(len(X)), np.log(np.abs(X))])
        w = _lstsq(design(X_fit), np.log(np.abs(y_fit)))
        with np.errstate(all="ignore"):
            out["power"] = np.sign(y_fit[0]) * np.exp(design(X_all) @ w)

    # forward selection of up to MAX_TERMS library terms
    L_fit, L_edge, L_all = _library(X_fit), _library(X_edge), _library(X_all)
    usable = [j for j in range(L_fit.shape[1])
              if np.all(np.isfinite(L_fit[:, j])) and np.all(np.isfinite(L_edge[:, j]))]
    chosen, best = [], (np.inf, None)
    for _ in range(MAX_TERMS):
        trials = []
        for j in usable:
            if j in chosen:
                continue
            cols = chosen + [j]
            A = np.column_stack([np.ones(n_fit), L_fit[:, cols]])
            with np.errstate(all="ignore"):
                w = _lstsq(A, y_fit)
                err = _mse(y_fit, A @ w)  # terms are added by fit error
            if np.isfinite(err):
                trials.append((err, j, w))
        if not trials:
            break
        _, j, w = min(trials, key=lambda t: (t[0], t[1]))
        chosen.append(j)
        with np.errstate(all="ignore"):
            err = _mse(y_edge, np.column_stack([np.ones(len(y_edge)), L_edge[:, chosen]]) @ w)
            if err < best[0]:  # the number of terms is chosen on the edge rows
                best = (err, np.column_stack([np.ones(len(X_all)), L_all[:, chosen]]) @ w)
    out["sparse"] = best[1]
    return out


# ---------------------------------------------------------------- one case

def evaluate_formula(bench, code, X, constants):
    """(predictions, None), or (None, why the formula could not be scored)."""
    diagnose = getattr(bench, "_execute_formula_diagnostic", None)
    if diagnose is None:
        pred, why = bench._execute_formula(code, X, constants=constants), "rejected"
    else:
        res = diagnose(code, X, constants=constants, relative_constant_check=True)
        pred = res.get("predictions") if res.get("ok") else None
        why = ": ".join(str(res[k]) for k in ("failure_reason", "detail") if res.get(k))
    if pred is None:
        return None, why or "rejected"
    pred = np.asarray(pred, float).reshape(-1)
    return (pred, None) if np.all(np.isfinite(pred)) else (None, "nonfinite_predictions")


def run_case(bench, case, seed, llm=blendlib.ask_llm):
    name, X, y, var_names, meta = case
    X_tr, y_tr, X_far, y_far = base.protocol_split(X, y, meta)
    sd = base.split_details("v3c", X_tr, X_far, var_names, meta)
    fit, edge = split_fit_edge(X_tr, sd["split_var_idx"], sd["split_type"])
    X_fit, y_fit, X_edge, y_edge = X_tr[fit], y_tr[fit], X_tr[edge], y_tr[edge]
    X_all, y_all = np.vstack([X_edge, X_far]), np.concatenate([y_edge, y_far])
    n_edge = len(edge)
    errors = {}

    preds = fit_baselines(X_fit, y_fit, X_edge, y_edge, X_all)
    preds = {k: None if p is None or not np.all(np.isfinite(p[:n_edge])) else p for k, p in preds.items()}
    selected = min((k for k in BASELINES if preds[k] is not None),
                   key=lambda k: (_mse(y_edge, preds[k][:n_edge]), BASELINES.index(k)))
    preds["baseline_selected"] = preds[selected]

    nn_res = None
    try:
        nn_res = bench._train_and_eval_nn(X_fit, y_fit, X_all, y_all, split_metadata=sd)
        if nn_res.get("y_pred_test") is None:
            raise RuntimeError(f"no predictions: {nn_res.get('failure_reason')}")
        preds["nn"] = np.asarray(nn_res["y_pred_test"], float).reshape(-1)
    except Exception as exc:  # recorded; the other arms still run
        preds["nn"], errors["nn"] = None, f"{type(exc).__name__}: {exc}"

    constants = meta.get("constants") or {}
    info = llm(bench, blendlib.build_prompt(var_names, X_fit, y_fit, X_far, constants))
    code = info.get("python_code") or ""
    preds["llm"], rejected = None, {}
    if "def formula" in code:
        parts = {}
        for region, Xk in (("edge", X_edge), ("far", X_far)):
            parts[region], why = evaluate_formula(bench, code, Xk, constants)
            if why:
                rejected[region] = why
        if not rejected:
            preds["llm"] = np.concatenate([parts["edge"], parts["far"]])
    elif not info.get("error"):
        rejected["edge"] = "no formula in reply"
    llm_edge_ok = preds["llm"] is not None

    scale = float(np.std(y_fit)) or 1.0
    theta = {}
    for arm, other in (("blend_nn", "nn"), ("blend_base", "baseline_selected")):
        ref = preds[other]
        if ref is None:
            preds[arm], theta[arm] = None, None
            continue
        t, _ = blendlib.choose_theta(y_edge, preds["llm"][:n_edge] if llm_edge_ok else None,
                                     ref[:n_edge], 0.0, scale, seed)
        theta[arm] = t
        preds[arm] = blendlib.blend(preds["llm"], ref, t)

    def far_r2(p):
        if p is None:
            return None
        q = p[n_edge:]
        return base.fin(bench._r2_checked(y_far, q)[0]) if np.all(np.isfinite(q)) else None

    scores = {arm: far_r2(preds.get(arm)) for arm in ARMS if arm != "router"}

    scores["router"], decision = None, None
    if nn_res is not None and preds["nn"] is not None:
        original = bench._generate_llm_formula
        bench._generate_llm_formula = lambda *a, **k: dict(info)
        try:
            sliced = dict(nn_res, y_pred_test=preds["nn"][n_edge:],
                          test_r2=bench._r2_checked(y_far, preds["nn"][n_edge:])[0])
            res = bench._hybrid_predict_and_eval(
                name, meta["stratum"], X_fit, y_fit, X_far, y_far, var_names,
                dict(meta, extrapolation_test=True, extrapolation_intractable=False),
                llm_attempt_state={}, nn_result=sliced, split_metadata=sd)
            scores["router"], decision = base.fin(res.get("test_r2")), res.get("decision")
        except Exception as exc:
            errors["router"] = f"{type(exc).__name__}: {exc}"
        finally:
            bench._generate_llm_formula = original

    return {"equation_id": name, "stratum": meta["stratum"], "cluster": meta.get("cluster"), "seed": seed,
            "n_rows": {"fit": len(fit), "edge": n_edge, "far": len(y_far)},
            "selected_baseline": selected, "theta": theta, "router_decision": decision,
            "far_r2": scores, "errors": errors, "formula": code or None, "llm_rejected": rejected,
            "llm": {k: info.get(k) for k in ("llm_called", "bypass_kind", "error", "stop_reason", "reply")}}


def _child(conn, args):
    try:
        conn.send(run_case(*args))
    except BaseException as exc:
        conn.send(failed_record(args[1], args[2], f"{type(exc).__name__}: {exc}"))
    finally:
        sys.stdout.flush()
        conn.close()


def failed_record(case, seed, reason):
    return {"equation_id": case[0], "stratum": case[4]["stratum"], "cluster": case[4].get("cluster"),
            "seed": seed, "far_r2": {a: None for a in ARMS}, "errors": {"case": reason},
            "llm": {"error": None}}


def saved_llm(path):
    """{(equation, seed): llm stand-in} from an earlier records file, so nothing is called again."""
    out = {}
    for r in json.loads(Path(path).read_text())["records"]:
        if has_llm_problem(r):
            continue
        code = r.get("formula") or ""
        info = dict(r["llm"], python_code=code, formula=code, success=bool(code), llm_source="replay")
        out[(r["equation_id"], r["seed"])] = lambda bench, prompt, info=info: dict(info)
    return out


def run_limited(bench, case, seed, timeout_s, llm=None):
    """run_case in a forked child, killed after timeout_s. A failure never stops the run."""
    args = (bench, case, seed) if llm is None else (bench, case, seed, llm)
    if not timeout_s or "fork" not in multiprocessing.get_all_start_methods():
        try:
            return run_case(*args)
        except Exception as exc:
            return failed_record(case, seed, f"{type(exc).__name__}: {exc}")
    ctx = multiprocessing.get_context("fork")
    recv, send = ctx.Pipe(duplex=False)
    sys.stdout.flush()
    child = ctx.Process(target=_child, args=(send, args))
    child.start()
    send.close()
    try:
        if not recv.poll(timeout_s):
            return failed_record(case, seed, f"timed out after {timeout_s:g} s")
        try:
            return recv.recv()
        except EOFError:
            return failed_record(case, seed, "case process died")
    finally:
        if child.is_alive():
            child.kill()
        child.join()
        recv.close()


# ---------------------------------------------------------------- summary

def sign_test(wins, losses):
    """Two-sided exact sign test on the discordant equations."""
    n = wins + losses
    if n == 0:
        return 1.0
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2 ** n)


def summarize(records):
    """One score per equation (median over seeds; undefined ranks worst), then counts."""
    by_eq = {}
    for r in records:
        by_eq.setdefault(r["equation_id"], []).append(r)
    scores, strata = {}, {}
    for eq, rs in by_eq.items():
        strata[eq] = rs[0]["stratum"]
        scores[eq] = {}
        for arm in ARMS:
            v = [r["far_r2"].get(arm) for r in rs]
            m = float(np.median([-np.inf if x is None else x for x in v]))
            scores[eq][arm] = m if math.isfinite(m) else None

    def ok(eq, arm):
        return scores[eq][arm] is not None and scores[eq][arm] >= SUCCESS_R2

    def table(eqs):
        a, b = PRIMARY
        wins = sum(ok(e, a) and not ok(e, b) for e in eqs)
        losses = sum(ok(e, b) and not ok(e, a) for e in eqs)
        return {"n_equations": len(eqs),
                "successes": {arm: sum(ok(e, arm) for e in eqs) for arm in ARMS},
                "undefined": {arm: sum(scores[e][arm] is None for e in eqs) for arm in ARMS},
                "primary": {"comparison": f"{a} vs {b}", "wins": wins, "losses": losses,
                            "sign_test_p": sign_test(wins, losses)}}

    out = {"all": table(sorted(scores))}
    for s in sorted(set(strata.values())):
        out[s] = table(sorted(e for e in scores if strata[e] == s))
    return out


def markdown(summary, n_errors, n_unusable=0, n_far=0):
    lines = [f"Equations reaching far-region R^2 >= {SUCCESS_R2} (each counted once)", "",
             "| Method | " + " | ".join(summary) + " |", "|---" * (len(summary) + 1) + "|"]
    for arm in ARMS:
        lines.append(f"| {arm} | " + " | ".join(
            f"{t['successes'][arm]}/{t['n_equations']}" for t in summary.values()) + " |")
    p = summary["all"]["primary"]
    lines += ["", f"Primary, {p['comparison']}: {p['wins']} wins, {p['losses']} losses, "
                  f"exact sign test p = {p['sign_test_p']:.3g}",
              f"Records with an error: {n_errors}",
              f"Replies without a usable formula: {n_unusable}",
              f"Formulas usable on the edge rows but not in the far region: {n_far}"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- main

def has_llm_problem(r):
    """No usable call: an API error, or the case never finished."""
    return bool(r["llm"].get("error") or r["errors"].get("case"))


def out_of_credit(r):
    """The API refused the call for lack of credit, so every later call would be refused too."""
    error = str(r["llm"].get("error") or "")
    return "credit balance is too low" in error or "budget limit reached" in error


def unusable_reply(r):
    """The reply gave nothing to score on the edge rows. Far-region rows play no part."""
    return r.get("llm_rejected", {}).get("edge")


def constant_reply(r):
    """A formula that ran but is constant: a miss for the llm arm, not a broken run."""
    return str(unusable_reply(r) or "").startswith("constant_predictions")


def timed_out(r):
    return str(r["errors"].get("case", "")).startswith("timed out")


def usable_record(r):
    """Final for a merge: scored, or given up after the longest time limit."""
    return bool(r.get("gave_up")) or not has_llm_problem(r)


def read_records(root, set_name, wanted):
    """{(equation, seed): record} from every records file under root; a scored record wins."""
    found = {}
    for f in sorted(Path(root).rglob(f"v4c_{set_name}_records.json")):
        for r in json.loads(f.read_text())["records"]:
            k = (r["equation_id"], r["seed"])
            if k in wanted and usable_record(r) and (k not in found or found[k].get("gave_up")):
                found[k] = r
    return found


def write_records(path, set_name, records):
    tmp = path.with_suffix(".tmp")  # a job killed mid-write must not leave half a file
    tmp.write_text(json.dumps(base.json_safe({"set": set_name, "records": records}), indent=1))
    tmp.replace(path)


def shard_spec(text):
    i, n = (int(x) for x in text.split("/"))
    if not 0 <= i < n:
        raise argparse.ArgumentTypeError("shard must be I/N with 0 <= I < N")
    return i, n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--set", choices=("pilot", "full"), default="pilot")
    ap.add_argument("--seeds", type=int, nargs="+", default=[42])
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--resume", action="store_true", help="keep finished records; no repeat LLM calls")
    ap.add_argument("--replay", type=Path, help="rescore the formulas in this records file; no LLM calls")
    ap.add_argument("--merge", type=Path, help="summarise the records files under this folder; no runs")
    ap.add_argument("--shard", type=shard_spec, help="I/N: run only every Nth equation, starting at I")
    ap.add_argument("--prior", type=Path, help="reuse scored records found under this folder")
    ap.add_argument("--budget-s", type=float, default=0, help="never start a case that could end after this")
    ap.add_argument("--retry-timeout-s", type=float, default=0,
                    help="retry a timed-out case once with this limit; if it times out again, count it as failed")
    ap.add_argument("--list", action="store_true", help="print the equations and exit; no LLM calls")
    a = ap.parse_args(argv)

    started = time.monotonic()
    _, cases = base.load_cases()
    cases = pilot_cases(cases) if a.set == "pilot" else [c for c in cases if not excluded(c[0])]
    if a.shard:
        cases = cases[a.shard[0]::a.shard[1]]
    if a.list:
        for c in cases:
            print(f"{c[4]['stratum']:22s} {c[0]}")
        print(f"{len(cases)} equations, {len(cases) * len(a.seeds)} LLM calls")
        return 0

    saved = saved_llm(a.replay) if a.replay else None
    if saved is not None:
        missing = [c[0] for s in a.seeds for c in cases if (c[0], s) not in saved]
        if missing:
            raise SystemExit(f"{a.replay} has no saved reply for: {', '.join(missing)}")

    a.out_dir.mkdir(parents=True, exist_ok=True)
    path = a.out_dir / f"v4c_{a.set}_records.json"
    records = []
    if a.resume and path.exists():
        records = [r for r in json.loads(path.read_text())["records"] if not has_llm_problem(r)]
    elif path.exists():
        raise SystemExit(f"{path} exists; use --resume or another --out-dir")
    wanted = {(c[0], s) for c in cases for s in a.seeds}
    if a.prior:
        have = {(r["equation_id"], r["seed"]) for r in records}
        records += [r for k, r in read_records(a.prior, a.set, wanted).items()
                    if k not in have and not r.get("gave_up")]
        write_records(path, a.set, records)  # kept even if this job is cut off
    if a.merge:
        found = read_records(a.merge, a.set, wanted)
        records = [found[k] for k in sorted(found)]
        if len(records) != len(wanted):
            raise SystemExit(f"Incomplete: {len(wanted) - len(records)}/{len(wanted)} results missing under {a.merge}")
        for seed in a.seeds:
            seed_dir = a.out_dir / f"seed{seed}"
            seed_dir.mkdir(exist_ok=True)
            write_records(seed_dir / f"v4c_{a.set}_records.json", a.set, [r for r in records if r["seed"] == seed])
    done = {(r["equation_id"], r["seed"]) for r in records}
    limit = float(os.environ.get("CASE_TIMEOUT_S") or base.CASE_TIMEOUT_S)
    unstarted, benches = [], {}
    broke = False  # the API has refused a call for lack of credit

    def fits(seconds):
        return not a.budget_s or time.monotonic() - started + seconds <= a.budget_s

    def attempt(seed, case, seconds):
        if seed not in benches:
            benches[seed] = base.load_benchmark("v3c", seed)
        t0 = time.perf_counter()
        replay = {} if saved is None else {"llm": saved[(case[0], seed)]}
        rec = run_limited(benches[seed], case, seed, seconds, **replay)
        rec["time_s"] = round(time.perf_counter() - t0, 2)
        print(f"    far R2: {rec['far_r2']} errors={rec['errors']} llm_error={rec['llm'].get('error')} rejected={rec.get('llm_rejected')}", flush=True)
        return rec

    for seed in a.seeds:
        for i, case in enumerate(cases, 1):
            if (case[0], seed) in done:
                continue
            if broke or not fits(limit):
                unstarted.append(case[0])
                continue
            print(f"[seed {seed} {i:03d}/{len(cases)}] {case[0]}", flush=True)
            records.append(attempt(seed, case, limit))
            write_records(path, a.set, records)
            broke = out_of_credit(records[-1])

    # timed-out cases go last, so one slow equation cannot hold up the others
    by_name = {c[0]: c for c in cases}
    for k, r in enumerate(records):
        if broke or a.merge or not a.retry_timeout_s or not timed_out(r) or r.get("gave_up"):
            continue
        if limit < a.retry_timeout_s:
            if not fits(a.retry_timeout_s):
                continue
            print(f"[retry, limit {a.retry_timeout_s:g} s] {r['equation_id']}", flush=True)
            records[k] = attempt(r["seed"], by_name[r["equation_id"]], a.retry_timeout_s)
        if timed_out(records[k]):
            records[k]["gave_up"] = True
        write_records(path, a.set, records)

    summary = summarize(records)
    n_errors = sum(bool(r["errors"] or r["llm"].get("error")) for r in records)
    (a.out_dir / f"v4c_{a.set}_summary.json").write_text(json.dumps(summary, indent=1))
    constant = sorted({r["equation_id"] for r in records if constant_reply(r)})
    unusable = {r["equation_id"]: unusable_reply(r) for r in records
                if unusable_reply(r) and not constant_reply(r)}
    n_far = sum(set(r.get("llm_rejected", {})) == {"far"} for r in records)
    text = markdown(summary, n_errors, sum(bool(unusable_reply(r)) for r in records), n_far)
    if constant:
        text += f"Constant formulas, counted as a miss for the llm arm: {', '.join(constant)}\n"
    gave_up = [r["equation_id"] for r in records if r.get("gave_up")]
    if gave_up:
        text += f"Timed out and counted as a failure for every method: {', '.join(gave_up)}\n"
    (a.out_dir / f"v4c_{a.set}_summary.md").write_text(text)
    print(text)
    failed = [r["equation_id"] for r in records if not usable_record(r)]
    if broke:
        raise SystemExit(f"API credit exhausted: stopped with {len(unstarted)} cases not started; "
                         "add credit (or raise LLM_BUDGET_USD) and rerun with prior_run_id")
    if unstarted:
        raise SystemExit(f"Out of time budget: {len(unstarted)} cases not started; rerun with prior_run_id")
    if failed:
        raise SystemExit(f"No LLM result for {len(failed)} records: {', '.join(failed)}")
    if unusable:
        raise SystemExit("No usable formula: " + "; ".join(f"{e} ({w})" for e, w in unusable.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
