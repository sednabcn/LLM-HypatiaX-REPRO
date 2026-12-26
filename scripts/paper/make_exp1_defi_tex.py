#!/usr/bin/env python3
"""Fill the Exp1 DeFi tables and their headings from pinned result files.

Rewrites only the text between "% BEGIN exp1-defi:<name>" and "% END exp1-defi:<name>".
    python scripts/paper/make_exp1_defi_tex.py
"""
import collections
import hashlib
import json
import math
import re
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "artifacts/exp1b-45199365116/results-exp1b-shard0"
SEEDS = (42, 99, 123, 777, 2024)
RESCUED = "__shard0_rescued_1795214655"
# (protocol, seed): (file suffix, md5 prefix)
PINNED = {("v3", 42): ("", "cbf503d0"), ("v3", 99): (RESCUED, "9919ef76"), ("v3", 123): ("", "557a98b2"),
          ("v3", 777): (RESCUED, "1db3f486"), ("v3", 2024): ("", "1c9980aa"),
          ("pca", 42): ("", "a58b0887"), ("pca", 99): ("", "f1d4156e"), ("pca", 123): ("", "e99a3945"),
          ("pca", 777): ("", "23bddaef"), ("pca", 2024): ("", "e731f4af")}
ROUTED = {"llm": "pure_llm", "nn": "neural_network", "nn_fallback": "neural_network"}
TIERS = ("easy", "medium", "hard")


def load(protocol, seed):
    suffix, md5 = PINNED[protocol, seed]
    path = DATA / f"hypatiax_defi_benchmark_{protocol}_results_seed{seed}{suffix}.json"
    raw = path.read_bytes()
    if not hashlib.md5(raw).hexdigest().startswith(md5):
        raise SystemExit(f"{path} does not match its pinned checksum")
    records = json.loads(raw)
    if len(records) != 74:
        raise SystemExit(f"{path}: expected 74 records")
    return records


def r2(x):
    v = x.get("test_r2")
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


def hybrid(r):
    return r["results"]["hybrid"]


def routed(r):
    """The result of the method the routing decision names (hybrid's own if it names none)."""
    return r["results"][ROUTED.get(hybrid(r).get("decision"), "hybrid")]


def near(x):
    return r2(x) is not None and r2(x) > 0.99


def stats(values):
    ok = [v for v in values if v is not None]
    clip = [min(1.0, max(-10.0, v)) for v in ok]
    n = len(values)
    return {"median": st.median(clip), "mean": st.mean(clip), "p99": 100 * sum(v > .99 for v in ok) / n,
            "p9": 100 * sum(v > .9 for v in ok) / n, "cat": sum(v < -10 for v in ok),
            "n99": sum(v > .99 for v in ok), "nan": n - len(ok)}


def num(v):
    return f"${v:.4f}$" if v < 0 else f"{v:.4f}"


def cell(v):
    if v is None:
        return "---"
    if abs(v) >= 1000:
        mantissa, exponent = f"{v:.2e}".split("e")
        return rf"${mantissa}\times10^{{{int(exponent)}}}$"
    return num(v)


def tex(s):
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")


def mm(values):
    return f"{st.mean(values):.2f} / {st.median(values):.2f}"


def blocks():
    data = {key: load(*key) for key in PINNED}
    R = data["v3", 42]
    n = len(R)
    s = {"Pure LLM": stats([r2(r["results"]["pure_llm"]) for r in R]),
         "Neural MLP": stats([r2(r["results"]["neural_network"]) for r in R]),
         "HypatiaX (uncorrected)": stats([r2(hybrid(r)) for r in R]),
         "HypatiaX (corrected)": stats([r2(routed(r)) for r in R])}
    out = {}
    out["main_results"] = "\n".join(
        f"{k} & {num(v['median'])} & {num(v['mean'])} & {v['p99']:.1f} & {v['p9']:.1f} & {v['cat']} \\\\"
        for k, v in s.items())

    tiers = {t: [r for r in R if r["difficulty"] == t] for t in TIERS}
    tiers["overall"] = R
    counts = {}
    for t, rs in tiers.items():
        counts[t] = {"n": len(rs), "llm": sum(near(r["results"]["pure_llm"]) for r in rs),
                     "rep": sum(near(hybrid(r)) for r in rs),
                     "unc": sum(near(hybrid(r)) and not near(routed(r)) for r in rs),
                     "cor": sum(near(routed(r)) for r in rs)}
    pct = lambda c, k: f"{100 * c[k] / c['n']:.1f}"
    rows = lambda f: "\n".join(("\\midrule\n" if t == "overall" else "") + f(t.capitalize(), c) + r" \\"
                               for t, c in counts.items())
    out["difficulty"] = rows(lambda t, c: f"{t} & {c['n']} & {pct(c, 'llm')} & {pct(c, 'rep')} & "
                             f"{pct(c, 'cor')} & ${100 * (c['cor'] - c['llm']) / c['n']:.1f}$")
    out["bug_breakdown"] = rows(lambda t, c: f"{t} & {c['n']} & {c['rep']} & {c['unc']} & {c['cor']}")

    timing, llm_rows = [], []
    for protocol, label in (("v3", "v3"), ("pca", "PCA")):
        pooled = []
        runs = [(f"{label} seed{seed}", data[protocol, seed], False) for seed in SEEDS]
        for seed in SEEDS:
            pooled += data[protocol, seed]
        for name, rs, is_pool in runs + [(f"{label} all seeds", pooled, True)]:
            t = lambda arm, group: [r["results"][arm]["time_s"] for r in group]
            L = [r for r in rs if hybrid(r).get("decision") == "llm"]
            nn = t("neural_network", rs)
            b = (lambda x: rf"\textbf{{{x}}}") if is_pool else (lambda x: x)
            ratio = st.mean(t("hybrid", rs)) / st.mean(nn)
            timing.append(" & ".join(map(b, [name, str(len(rs)), mm(t("pure_llm", rs)), mm(nn),
                                             mm(t("hybrid", rs)), f"{len(L)}/{len(rs)}",
                                             rf"{ratio:.2f}$\times$ slower"])) + r" \\")
            h = t("hybrid", L)
            llm_rows.append(" & ".join(map(b, [
                f"{name} ({len(L)}/{len(rs)})", mm(nn), mm(h),
                rf"{st.mean(h) / st.mean(nn):.2f}$\times$ / {st.median(h) / st.median(nn):.2f}$\times$ slower"
            ])) + r" \\")
    out["timing"] = "\n".join(timing)
    out["timing_llm"] = "\n".join(llm_rows)

    out["llm_cases"] = "\n".join(
        f"{tex(r['equation_id'])} & {cell(r2(r['results']['pure_llm']))} & "
        f"{r['results']['pure_llm']['time_s']:.2f} \\\\" for r in R)
    out["hybrid_cases"] = "\n".join(
        f"{tex(r['equation_id'])} & {cell(r2(routed(r)))} & {hybrid(r)['time_s']:.2f} & "
        rf"\texttt{{{tex(str(hybrid(r).get('decision')))}}} \\" for r in R)

    llm, nn = s["Pure LLM"], s["Neural MLP"]
    c = counts["overall"]
    between = n - llm["n99"] - llm["cat"] - llm["nan"]
    out["p_bimodal"] = (
        f"On seed 42 the pure LLM exceeds $\\Rsq=0.99$ on {llm['n99']} of {n} tasks, returns no numeric "
        f"$\\Rsq$ on {llm['nan']}, falls below $-10$ on {llm['cat']}, and lies in between on {between}. "
        "Its outcomes are mostly either near-exact or unusable.")
    out["p_nn"] = (
        f"The neural MLP exceeds $\\Rsq=0.99$ on {nn['n99']} of {n} tasks and $0.9$ on "
        f"{round(nn['p9'] * n / 100)}; its median clipped $\\Rsq$ under extrapolation is {num(nn['median'])}.")
    for t in TIERS:
        k = counts[t]
        out[f"p_{t}"] = (
            f"Of {k['n']} {t} tasks, the pure LLM is near-perfect on {k['llm']}. The hybrid system reports "
            f"{k['rep']}, of which {k['cor']} are confirmed by the method its decision names.")
    unc = [r for r in R if near(hybrid(r)) and not near(routed(r))]
    kinds = collections.Counter(hybrid(r).get("decision") for r in unc)
    missing = sum(r2(routed(r)) is None for r in unc)
    out["p_bug"] = (
        "The hybrid record stores its own $\\Rsq$ and success flag, and these can report a near-perfect "
        "result that the method named in its \\texttt{decision} field did not achieve.")
    out["p_method"] = (
        "For each task we replace the hybrid $\\Rsq$ by the $\\Rsq$ of the method named by the decision "
        "(\\texttt{llm}, \\texttt{nn} or \\texttt{nn\\_fallback}). A missing value stays missing and "
        "counts as a miss.")
    out["p_magnitude"] = (
        f"Of {c['rep']} near-perfect results reported by the hybrid system, {c['unc']} are not confirmed, "
        f"which leaves {c['cor']} of {n}.")
    out["p_composition"] = (
        f"The {c['unc']} unconfirmed results have decisions "
        + ", ".join(rf"\texttt{{{tex(str(k))}}} ({v})" for k, v in kinds.most_common())
        + f". In {missing} of them the named method has no numeric $\\Rsq$ at all.")
    first = unc[0]
    got = r2(routed(first))
    out["p_example"] = (
        f"For \\emph{{{tex(first['equation_id'])}}}, the hybrid system reports $\\Rsq={cell(r2(hybrid(first))).strip('$')}$ "
        f"with decision \\texttt{{{tex(str(hybrid(first).get('decision')))}}}, but that method "
        + ("has no numeric $\\Rsq$." if got is None else f"reaches only $\\Rsq={cell(got).strip('$')}$."))
    out["p_list"] = "; ".join(tex(r["equation_id"]) for r in unc) + "."
    per_seed = []
    for seed in SEEDS:
        rs = data["v3", seed]
        per_seed.append((seed, sum(near(hybrid(r)) for r in rs), sum(near(routed(r)) for r in rs),
                         sum(near(r["results"]["pure_llm"]) for r in rs)))
    out["p_seeds"] = (
        "Near-perfect counts out of 74 (reported, corrected, pure LLM) are "
        + "; ".join(f"seed {a}: {b}, {d}, {e}" for a, b, d, e in per_seed) + ". "
        + ("The corrected hybrid count equals the pure LLM count on every seed."
           if all(d == e for _, _, d, e in per_seed) else
           "The corrected hybrid count differs from the pure LLM count on some seeds."))
    out["p_affects"] = (
        "The correction changes the hybrid accuracy figures for this benchmark. It does not change the "
        "timings, and it says nothing about experiments that do not use this decision field.")
    out["p_provenance"] = (
        "The timing tables use ten files of 74 records each, five per protocol, in "
        "\\path{artifacts/exp1b-45199365116/results-exp1b-shard0/}; the generating script checks each "
        "file against a pinned checksum.")
    ratios = []
    for key, rs in data.items():
        ratios.append(st.mean(hybrid(r)["time_s"] for r in rs)
                      / st.mean(r["results"]["neural_network"]["time_s"] for r in rs))
    out["p_summary"] = (
        f"In all ten runs the hybrid system is slower than the neural MLP, by a factor of "
        f"{min(ratios):.2f} to {max(ratios):.2f} on mean time.")
    out["p_deploy"] = (
        "On these records the hybrid system offers no speed advantage over the neural MLP, and its "
        "corrected seed-42 accuracy does not exceed that of the pure LLM.")
    return out


def fill(text, contents):
    for name, body in contents.items():
        pattern = rf"(% BEGIN exp1-defi:{name}\n).*?(\n% END exp1-defi:{name}\n)"
        text = re.sub(pattern, lambda m: m.group(1) + body + m.group(2), text, flags=re.S)
    return text


def main():
    contents = blocks()
    for name in ("jmlr_paper_main_skeleton.tex", "supp_benchmark_report_skeleton.tex"):
        path = ROOT / "paper" / name
        path.write_text(fill(path.read_text(), contents))


if __name__ == "__main__":
    main()
