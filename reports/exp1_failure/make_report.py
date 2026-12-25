"""Write report.tex from the committed result files. Run from the repository root:
    python reports/exp1_failure/make_report.py && (cd reports/exp1_failure && latexmk -pdf report.tex)
"""
import collections
import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path("hypatiax/data/results/comparison_results/noise-noiseless/noiseless/defi_failure_v3c")
SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("neural_network", "llm_only", "hybrid")

recs = []
for s in SEEDS:
    j = json.loads((DATA / f"exp1_failure_v3c_results_seed{s}.json").read_text())
    r = j["records"] if isinstance(j, dict) else j
    assert len(r) == 341
    recs += r
live = [r for r in recs if not r.get("timed_out")]


def r2(r, a):
    return r["far_region"]["per_arm"][a]["far_r2"]


def ok(r, a):
    v = r2(r, a)
    return v is not None and v >= 0.95


def tt(s):
    return r"\texttt{" + str(s).replace("_", r"\_") + "}"


def num(v):
    if v is None:
        return "--"
    if abs(v) >= 1e4:
        m, e = f"{v:.1e}".split("e")
        return rf"${m}\times10^{{{int(e)}}}$"
    return f"${v:.3f}$"


def table(spec, head, rows, caption):
    body = "\n".join(" & ".join(str(c) for c in row) + r" \\" for row in rows)
    return (rf"""\begin{{table}}[H]\centering\small
\caption{{{caption}}}
\begin{{tabular}}{{{spec}}}\toprule
{head} \\ \midrule
{body}
\bottomrule\end{{tabular}}
\end{{table}}
""")


groups = ["feynman_extrap", "controls", "generated_families", "literature_failures"]
sel = {g: [r for r in live if r["stratum"] == g] for g in groups}
sel["All"] = live
name = lambda g: g if g == "All" else tt(g)

success = [[name(g), len(v)] + [sum(ok(r, a) for r in v) for a in ARMS] for g, v in sel.items()]
medians = []
for g, v in sel.items():
    row = [name(g)]
    for a in ARMS:
        x = [r2(r, a) for r in v if r2(r, a) is not None]
        row.append(f"{num(statistics.median(x))} ({len(x)})")
    medians.append(row)
per_seed = [[s] + [sum(ok(r, a) for r in live if r["seed"] == s) for a in ARMS] for s in SEEDS]
uniq = {a: len({r["equation_id"] for r in live if ok(r, a)}) for a in ARMS}
gain = [r for r in live if ok(r, "hybrid") and not ok(r, "neural_network")]
missed = sum(ok(r, "llm_only") and not ok(r, "hybrid") for r in live)
dec = collections.Counter(r["results"]["hybrid"].get("decision") for r in live)
abst = sum(bool(r["results"]["neural_network"].get("abstained")) for r in live)
timed = sorted({r["equation_id"] for r in recs if r.get("timed_out")})
assert len(timed) == 1
noscore = sum(r2(r, "llm_only") is None for r in live)
diff = [r2(r, "hybrid") - r2(r, "neural_network") for r in live]
helped, hurt = sum(d > 0.01 for d in diff), sum(d < -0.01 for d in diff)

blend = json.loads((HERE / "blend_controls_from_logs.json").read_text())
brow = []
for s, v in blend.items():
    for k, c in sorted(v["cases"].items()):
        f = c["far_r2"]
        brow.append([s, k, num(f["nn"]), num(f["llm"]), num(f["blend_ridge"]), f"{c['theta_ridge']:.2f}", num(f["router"])])
d = [c["far_r2"]["blend_ridge"] - c["far_r2"]["nn"] for v in blend.values() for c in v["cases"].values()]
bh, bu = sum(x > 0.01 for x in d), sum(x < -0.01 for x in d)

# ---- v4c same-data pilot: every number below comes from the committed records
V4C = Path("hypatiax/data/results/comparison_results/exp1_v4c/pilot")
v4 = {s: {r["equation_id"]: r for r in json.loads((V4C / f"seed{s}" / "v4c_pilot_records.json").read_text())["records"]}
      for s in SEEDS}
eqs = sorted(v4[SEEDS[0]])
assert all(sorted(v4[s]) == eqs for s in SEEDS)


def vok(v):
    return v is not None and v >= 0.95


def vmed(e, a):
    return statistics.median([-float("inf") if v4[s][e]["far_r2"].get(a) is None else v4[s][e]["far_r2"][a]
                              for s in SEEDS])


METHODS = (("blend_base", "Blend (primary)"), ("llm", "LLM alone"), ("baseline_selected", "Selected baseline"),
           ("poly", "Polynomial"), ("sparse", "Sparse terms"), ("blend_nn", "NN blend"), ("router", "Router"),
           ("nn", "NN"), ("linear", "Linear"), ("power", "Power law"), ("mean", "Training mean"))
v4rows = []
for a, label in METHODS:
    per = [sum(vok(v4[s][e]["far_r2"].get(a)) for e in eqs) for s in SEEDS]
    v4rows.append([label, sum(vok(vmed(e, a)) for e in eqs), f"{min(per)}--{max(per)}"])


def paired(ref):
    w = sum(vok(vmed(e, "blend_base")) and not vok(vmed(e, ref)) for e in eqs)
    lost = sum(vok(vmed(e, ref)) and not vok(vmed(e, "blend_base")) for e in eqs)
    n = w + lost
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(w, lost) + 1)) / 2**n) if n else 1.0
    return f"wins {w}, losses {lost} (exact sign test $p={p:.3g}$)"


n_replies = len(SEEDS) * len(eqs)
n_bad = sum(bool(v4[s][e].get("llm_rejected", {}).get("edge")) for s in SEEDS for e in eqs)

v4tex = rf"""
\section{{v4c: same-data pilot ({len(eqs)} equations, {len(SEEDS)} seeds)}}
Every method is fitted on the same 80\% of the training region and makes its choices on the outer 20\%.
The LLM sees the fitting rows, the far-region inputs (not their targets), variable names and protocol constants.
The primary comparison is the blend against the baseline selected on the outer rows.
The equations were picked by a hash of their names, 8 from each of three groups.
Each equation counts once, scored by its median over seeds.
""" + table("lrr", "Method & Equations & Range over single seeds", v4rows,
            r"v4c: equations with far-region $R^2\ge0.95$") + rf"""
\begin{{itemize}}
\item Blend against the selected baseline: {paired("baseline_selected")}.
\item Blend against polynomial, picked as the best single baseline after seeing results: {paired("poly")}.
\item {n_bad} of {n_replies} replies gave no usable formula (constant zero) and count as LLM failures.
\end{{itemize}}
The pilot shows no statistically reliable gain from adding the LLM. It is too small to rule out a small one.
These equations had been run under v3c, so they are not new to the project.
A first seed-42 run showed that the formula check rejected very small-valued predictions;
the check was made scale-free before the five-seed run reported here.
"""

tex = r"""\documentclass[11pt,a4paper]{article}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage[margin=2.4cm]{geometry}
\usepackage{booktabs,float,hyperref}
\title{HypatiaX Exp1 failure benchmark (v3c):\\far-region results, blend runs and the v4c pilot}
\author{Draft for author review --- prepared with Claude}
\date{25 December 2026}
\setlength{\emergencystretch}{3em}
\begin{document}
\maketitle

\section{Summary}
On this benchmark the results do not show that adding the LLM meaningfully improves far-region prediction.
""" + rf"""The hybrid reached $R^2\ge0.95$ in {sum(ok(r,'hybrid') for r in live)} of {len(live)} runs and the NN arm in {sum(ok(r,'neural_network') for r in live)}.
The {len(gain)} extra successes come from {len({r['equation_id'] for r in gain})} distinct equations.
The LLM in this benchmark was not shown any data rows, so this is not a test of what an LLM given data could do.
A later pilot that does give the LLM data (v4c) also shows no statistically reliable gain.

\section{{Setup}}
The benchmark has 341 equations in four groups, run with seeds 42, 99, 123, 777 and 2024.
Models are fitted on the protocol's training region (noisy) and scored by $R^2$ on its far region (clean).
Seeds vary method randomness only; the data for each equation is fixed, so the five runs of an equation are not independent samples.
Three arms are reported: a neural network (\emph{{NN}}), the LLM formula alone (\emph{{LLM}}) and a router choosing between them (\emph{{hybrid}}).
The LLM prompt is built from the description, domain, variable names, constants and formula guidance.
When the NN fails its own quality check, a fallback prediction is scored as the NN arm ({abst} of {len(live)} runs).

One equation, ``{timed[0].replace('_', ' ')}'', exceeded the 600\,s case limit in all five seeds. Its cause is unknown.
It is excluded below, leaving {len(live)} runs (340 equations).

\section{{Results}}
""" + table("lrrrr", "Group & Runs & NN & LLM & Hybrid", success, r"Runs with far-region $R^2\ge0.95$") \
 + table("lrrr", "Group & NN & LLM & Hybrid", medians, r"Median far-region $R^2$ over scored runs (number scored)") \
 + table("rrrr", "Seed & NN & LLM & Hybrid", per_seed, r"Successes by seed (340 equations each)") + rf"""
\begin{{itemize}}
\item Distinct equations solved in at least one seed: NN {uniq['neural_network']}, LLM {uniq['llm_only']}, hybrid {uniq['hybrid']}.
\item Hybrid minus NN exceeded $+0.01$ in {helped} runs and fell below $-0.01$ in {hurt}.
\item Router decisions: {', '.join(f'{tt(k)} {v}' for k, v in dec.most_common())}.
\item The LLM formula succeeded while the hybrid did not in {missed} runs.
\item The LLM arm had no scorable formula in {noscore} runs; its medians cover scored runs only.
\end{{itemize}}

\section{{Exploratory blend variant (four controls only)}}
The blend adds a weighted correction from an LLM formula to the NN prediction; the weight is fitted on the outer edge of the training region.
Unlike the benchmark above, its prompt includes training data and its NN is fitted on fewer rows (32 of 50), so the two sets of numbers are not comparable.
It was designed after a controls smoke run, and its reply handling and token limit were changed after early live runs.
Against its own NN, the ridge blend was better by more than 0.01 in {bh} of {len(d)} runs and worse by more than 0.01 in {bu}.
It failed severely once (K2, seed 777) despite a small weight.
""" + table("rlrrrrr", r"Seed & Case & NN & LLM & Blend & $\theta$ & Router", brow, "Far-region $R^2$, ridge blend") + r"""
""" + v4tex + r"""
\section{Limitations}
\begin{itemize}
\item The v3c NN baseline is weak, so improvements over it say little; v3c has no stronger non-LLM baselines.
\item Why v3c replies could not be scored was not recorded; its formula check may have rejected some very small-valued formulas.
\item The LLM arm and the blend do not receive the same information.
\item The blend has been run on four synthetic controls only.
\item The full results combine two runs: 110 chunks from commit \texttt{88eceee} and chunk 7 from commit \texttt{3afb312}.
\end{itemize}

\section{Suggested next experiment}
Run v4c on the full set of equations, one seed first, with the rules unchanged.

\section{Provenance}
Full results: GitHub Actions runs 51563584987 and 51606431963, re-merged in pull request \#830 (commit \texttt{5b45c2b}).
Blend: runs 51444720677, 51452528841, 51452533676, 51452538520 and 51452543546; values were taken from the job logs
and are stored in \texttt{blend\_controls\_from\_logs.json}.
v4c: run 51779515537, records committed in \texttt{1262d7bc}. Every table is generated by \texttt{make\_report.py}.
\end{document}
"""
(HERE / "report.tex").write_text(tex)
