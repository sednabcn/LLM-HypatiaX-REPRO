import json
R=json.load(open('results.json')); E=json.load(open('extras.json')); O=json.load(open('results_run50367383115.json'))
OEx=json.load(open('extras_run50367383115.json'))
M=R['methods']; OM={m['method']:m for m in O['methods']}
short={'PureLLM':'PureLLM','EnhancedHybrid':'EnhancedHybrid','HybridLLMNN':'HybridLLMNN','ImprovedNN':'ImprovedNN','SymbolicEngine+LLM':'SymbolicEngine+LLM','HybridDiscovery-v50.2':'HybridDiscovery v50.2'}
def tx(s): return s.replace('_','\\_').replace('&','\\&').replace('%','\\%')
def p(x): return '$<$0.001' if x<0.001 else f'{x:.3f}'
rows=''.join(f"{short[m['method']]} & {m['avail']} & {m['solved99']} & {100*m['rate']:.1f} & [{100*m['clo']:.1f}, {100*m['chi']:.1f}] & {m['solved90']} & {100*m['precision']:.1f} & {m['rt_tot_h']:.2f}\\\\\n" for m in M)
cmp_=''.join(f"{short[m['method']]} & {OM[m['method']]['avail']} & {m['avail']} & {OM[m['method']]['solved99']} & {m['solved99']} & {m['solved99']-OM[m['method']]['solved99']:+d}\\\\\n" for m in M)
mc=R['mcnemar']
pairs=[('PureLLM','ImprovedNN'),('PureLLM','SymbolicEngine+LLM'),('PureLLM','HybridDiscovery-v50.2'),('ImprovedNN','SymbolicEngine+LLM'),('ImprovedNN','HybridDiscovery-v50.2'),('SymbolicEngine+LLM','HybridDiscovery-v50.2'),('PureLLM','EnhancedHybrid'),('PureLLM','HybridLLMNN')]
mrows=''.join(f"{short[a]} vs {short[b]} & {mc[a+'|'+b]['a_only']} & {mc[a+'|'+b]['b_only']} & {p(mc[a+'|'+b]['p'])}\\\\\n" for a,b in pairs)
sh=E['shapley_collapsed']; loo=E['loo_collapsed']
crow=''.join(f"{n} & {sh[k]:.1f} & {loo[k]}\\\\\n" for n,k in [('LLM trio (as one player)','LLM-trio'),('ImprovedNN','ImprovedNN'),('SymbolicEngine+LLM','SymbolicEngine+LLM'),('HybridDiscovery v50.2','HybridDiscovery-v50.2')])
dom=''.join(f"{tx(d.replace('feynman_',''))} & {v['n']} & {v['PureLLM']} & {v['EnhancedHybrid']} & {v['HybridLLMNN']} & {v['ImprovedNN']} & {v['SymbolicEngine+LLM']} & {v['HybridDiscovery-v50.2']} & {v['oracle']}\\\\\n" for d,v in sorted(R['per_domain'].items()))
tot=lambda k:sum(v[k] for v in R['per_domain'].values())
dom+="\\midrule\nTotal & %d & %d & %d & %d & %d & %d & %d & %d\\\\\n"%tuple([tot('n')]+[tot(k) for k in ('PureLLM','EnhancedHybrid','HybridLLMNN','ImprovedNN','SymbolicEngine+LLM','HybridDiscovery-v50.2','oracle')])
def f(x): return '--' if x is None else f'{x:.3f}'
lf=R['llm_fail']
resc={k:sum(1 for r in lf if (r[k] or -9)>=0.99) for k in ('ImprovedNN','SymbolicEngine+LLM','HybridDiscovery-v50.2')}
lfrows=''.join(f"{tx(r['test'].split(' [')[0][:44])} [{tx(r['test'].split('[extrap:')[1][:-1])}] & {f(r['ImprovedNN'])} & {f(r['SymbolicEngine+LLM'])} & {f(r['HybridDiscovery-v50.2'])}\\\\\n" for r in lf)
V=R['v50']; sv=V['status_vs_success']; so=V['selected_source_outcome']; dg=V['diag']; Vo=O['v50']['status_vs_success']
assert R['meta']['run_id']=='50550481094' and R['oracle_solved']==98 and R['trio_identical_far_r2']==98
tex=r'''\documentclass[10pt,a4paper]{article}
\usepackage[margin=2.2cm]{geometry}
\usepackage{booktabs,longtable,tabularx,array,float,caption,amsmath,graphicx,enumitem}
\usepackage[hidelinks]{hyperref}
\captionsetup{font=small,labelfont=bf}
\setlist{nosep,leftmargin=*}
\newcommand{\rsq}{$R^2$}
\title{Scientific evaluation of the \texttt{exp2\_feynman\_extrap} extrapolation benchmark:\\ per-method contribution and publication readiness (revision 2)}
\author{Run 50550481094 (commit \texttt{593a5e7}) compared with run 50367383115; \texttt{sednabcn/LLM-HypatiaX-REPRO}}
\date{20 December 2026}
\begin{document}
\maketitle
\begin{abstract}
Revision 1 analysed run 50367383115 and concluded the results were not publishable, largely because predictor-handoff defects discarded many symbolic results. Those defects have since been fixed (PRs 731, 736, 738, 742), and a new full run, 50550481094, completed on all 11 domains. On it, SymbolicEngine+LLM solves 83/98 (was 55) and HybridDiscovery v50.2 solves 64/98 (was 42); a training-only selector over the methods solves 98/98, equal to the oracle. The three LLM-based ``hybrid'' variants still solve 86/98 and are still identical on every comparable equation, with zero measurable effect from the NN residual correction.
\textbf{Verdict: improved, but still not ready to publish as evidence for the hybrid architecture.} The remaining blockers are the duplicated LLM variants, memorisation risk, noiseless single-seed data and the selector having been designed after seeing the first run. Section~\ref{sec:tasks} gives the updated task list and the gate for the next expensive run.
\end{abstract}

\section{Setup}
Numbers come from the checked-in results of run 50550481094 (588 rows, 98 equations, 30 laws, 11 domains, single seed), using the scripts in \texttt{reports/exp2\_extrap\_eval/analysis}. \emph{Solved} means far-region \rsq{}~$\ge0.99$ (160 training / 40 far points). \emph{Available} means the method returned a usable predictor. Intervals are law-cluster bootstrap 95\% intervals (30 laws as the independent units); Wilson intervals treating 98 equations as independent are narrower and are given in the repository tables.

\section{What changed between the two runs}
\begin{table}[H]\centering\small
\caption{Predictors returned (Avail.) and equations solved, old run 50367383115 versus new run 50550481094.}
\begin{tabular}{lrrrrr}\toprule Method & Avail. old & Avail. new & Solved old & Solved new & Change\\\midrule
'''+cmp_+r'''\bottomrule\end{tabular}\end{table}
The LLM variants and ImprovedNN are unchanged, as expected, since the fixes listed below touched only the symbolic handoff and evaluation. The gain in SymbolicEngine+LLM and v50.2 comes mainly from predictors that were previously discarded, not from better search; the new run is also a different LLM sample, so small differences are not attributable. The fixes were: an R$^2$-authoritative replay check instead of a worker-RMSE check (PR 731, 736); the ``LLM solution excellent, skipping PySR'' exit now publishes its fit contract (736); a dataset variable named \texttt{k} no longer gets overwritten by Boltzmann's constant (738); and the frozen replay evaluator now resolves physical constants (742). The R$^2$ mismatch check stayed fail-closed, and it caught the \texttt{k} bug.

\section{Headline results}
\begin{table}[H]\centering\small
\caption{Run 50550481094, 98 equations. Cluster = law-cluster bootstrap CI. Precision = solved among available. Hours are total runtime.}
\begin{tabular}{lrrrcrrr}\toprule Method & Avail. & Solved & \% & Cluster 95\% & $\ge$0.9 & Prec.\% & h\\\midrule
'''+rows+r'''\bottomrule\end{tabular}\end{table}
\begin{figure}[H]\centering\includegraphics[width=0.85\textwidth]{fig_methods.pdf}\caption{Solved fraction (bars, Wilson CI) and coverage (black ticks), run 50550481094.}\end{figure}
SymbolicEngine+LLM now has the best precision (98.8\%) and 83/98 solved at 2.8~h total, against 0.28~h for PureLLM, which solves 86. v50.2 remains the slowest (7.4~h) with the lowest coverage among the symbolic methods.

\section{Contribution of each method}
\subsection{The three LLM variants are still one method}
PureLLM, EnhancedHybrid and HybridLLMNN have identical far-region \rsq{} on 96 of 96 comparable equations (the method-equivalence audit in the shard summary confirms this independently). The residual correction in EnhancedHybrid was applied on 12 equations and changed far \rsq{} by at most 0.0 on all of them. \textbf{There is still no measurable contribution from the NN components of the hybrids.}

\subsection{Pairwise comparison}
\begin{table}[H]\centering\small
\caption{Exact McNemar tests on solved@0.99 (equations solved only by the first / only by the second method).}
\begin{tabular}{lrrr}\toprule Pair & first only & second only & $p$\\\midrule
'''+mrows+r'''\bottomrule\end{tabular}\end{table}
The LLM trio still beats ImprovedNN and v50.2. SymbolicEngine+LLM is now significantly better than both ImprovedNN ($p<0.001$) and v50.2 ($p<0.001$) and is the only method that is competitive with the LLM trio (83 vs 86). $p$-values are uncorrected for the 8 comparisons shown.

\subsection{Marginal and Shapley contribution}
\begin{table}[H]\centering\small
\caption{Contribution to the union of solved equations (oracle = 98/98), LLM trio as one player.}
\begin{tabular}{lrr}\toprule Player & Shapley (equations) & Leave-one-out loss\\\midrule
'''+crow+r'''\bottomrule\end{tabular}\end{table}
\begin{figure}[H]\centering\includegraphics[width=0.75\textwidth]{fig_contrib.pdf}\caption{Shapley value and leave-one-out loss.}\end{figure}
Removing the LLM trio now costs only 9 equations, and removing any one of the other three costs nothing, because they overlap. In revision 1 the LLM trio was irreplaceable on 18; the repaired symbolic methods have absorbed much of what only the LLM trio covered. Conversely, the LLM trio is the only method that solves 9 equations. The methods are genuinely complementary at the union level.

\subsection{Where the LLM fails}
The LLM trio fails on the same 12 equations as before (four laws: Nernst, Clausius--Mossotti, Fourier, Zeeman), all with negative far-region \rsq{}. They are rescued by ImprovedNN on '''+str(resc['ImprovedNN'])+r''', SymbolicEngine+LLM on '''+str(resc['SymbolicEngine+LLM'])+r''' and v50.2 on '''+str(resc['HybridDiscovery-v50.2'])+r''' of the 12. In revision 1 these counts were 10, 8 and 8.
\begin{table}[H]\centering\scriptsize
\caption{Far \rsq{} of the non-LLM methods on the 12 equations where the LLM trio fails (`--' = no predictor).}
\begin{tabular}{lrrr}\toprule Equation & ImprovedNN & SymbolicEng. & v50.2\\\midrule
'''+lfrows+r'''\bottomrule\end{tabular}\end{table}

\subsection{Per-domain view}
\begin{table}[H]\centering\small
\caption{Equations solved per domain. LLM = PureLLM, Enh = EnhancedHybrid, LNN = HybridLLMNN, INN = ImprovedNN, SE = SymbolicEngine+LLM, v50 = v50.2.}
\begin{tabular}{lrrrrrrrr}\toprule Domain & $n$ & LLM & Enh & LNN & INN & SE & v50 & Oracle\\\midrule
'''+dom+r'''\bottomrule\end{tabular}\end{table}
\begin{figure}[H]\centering\includegraphics[width=0.8\textwidth]{fig_laws.pdf}\caption{Fraction of variants solved per law (30 laws).}\end{figure}

\section{HybridDiscovery v50.2: remaining gaps}
\begin{table}[H]\centering\small
\caption{Discovery-report status versus predictor availability: old run and new run.}
\begin{tabular}{lrrrr}\toprule Report status & old: predictor & old: none & new: predictor & new: none\\\midrule
accepted & '''+str(Vo['accepted|True'])+' & '+str(Vo['accepted|False'])+' & '+str(sv['accepted|True'])+' & '+str(sv['accepted|False'])+r'''\\
insufficient\_validation\_evidence & 0 & '''+str(Vo['insufficient_validation_evidence|False'])+r''' & 0 & '''+str(sv['insufficient_validation_evidence|False'])+r'''\\
no\_credible\_candidate & 0 & '''+str(Vo['no_credible_candidate|False'])+r''' & 0 & '''+str(sv['no_credible_candidate|False'])+r'''\\\bottomrule\end{tabular}\end{table}
Accepted reports without a usable predictor fell from 37 of 81 to '''+str(sv['accepted|False'])+r''' of '''+str(sv['accepted|True']+sv['accepted|False'])+r'''. The remaining '''+str(sv['accepted|False'])+r''' are still handoff failures worth diagnosing; the structured \texttt{[HANDOFF-DIAG]} log line added in PR 737 now records the cause. A further 20 equations end with no credible or insufficiently validated candidate; these are search failures, not plumbing. When a predictor is returned, v50.2 is accurate (94.1\% precision), and its selected PySR candidates were solved in '''+str(so['pysr_search|success=True|solved=True'])+r''' of '''+str(sum(v for k,v in so.items() if k.startswith('pysr')))+r''' cases. The candidate pool had '''+str(dg['candidate_count'])+r''' candidates ('''+str(dg['candidate_source_counts']['llm_proposal'])+r''' LLM proposals, '''+str(dg['candidate_source_counts']['pysr_search'])+r''' PySR) and '''+str(dg['reports_with_empty_pareto_set'])+r''' reports with an empty Pareto set. Selection used training data only in all inspected reports.

\section{Training-only selector}
A selector that chooses one method per equation from training-side fields only (success flag, training \rsq{}, a fixed priority order; far data never read) solves \textbf{98/98} on this run, equal to the oracle, choosing PureLLM on 86 equations and SymbolicEngine+LLM on 12. This is the strongest result so far in favour of combining methods: the LLM fails visibly in training on its 12 failing equations (training \rsq{} below 0), so a training-only rule can route around it. Caveats: the rule was designed after seeing run 50367383115; the data are noiseless, which makes training \rsq{} an unusually clean signal; and the same 98 equations were used for design and test. It must be validated on held-out laws and with noise before it is claimed.

\section{Validity threats (unchanged unless stated)}
\begin{table}[H]\centering\small
\begin{tabularx}{\textwidth}{lXX}\toprule Threat & Evidence & Effect on claims\\\midrule
Effective sample size & 98 equations are variants of 30 laws & Use law-clustered intervals\\
Memorisation & 57/98 equation names contain named-law text & LLM success may be recall; favours LLM methods\\
LLM ceiling & LLM alone reaches 87.8\% & Limited headroom for a hybrid\\
Duplicate methods & Trio identical on all comparable equations & Three ``methods'' are one; no ablation of NN components\\
Single run, noiseless & One seed, one far-region split & No variance estimate, no noise robustness\\
Selector design reuse & Rule designed on run 1, tested on the same laws & Optimistic; needs held-out laws\\
Metadata & Run metadata now recorded (PR 732) & Improved: model, prompt hashes and versions are logged\\
Cost & v50.2 about 26$\times$ PureLLM runtime & Efficiency claim unsupported\\\bottomrule\end{tabularx}
\caption{Threats to validity.}\end{table}

\section{Publication readiness}
\textbf{Not yet, but much closer.} Claimable now: a reproducible pipeline that completes end to end with run metadata and method-equivalence audits; a descriptive benchmark in which an LLM alone solves 87.8\% and non-LLM methods cover its four failing laws; SymbolicEngine+LLM as a strong, precise method (83/98, 98.8\% precision); and an exploratory training-only combination at 98/98. Not claimable: that the NN residual correction or the hybrid architecture adds anything beyond the LLM; that the selector generalises; or that v50.2 is competitive in cost or coverage.

\section{Task status and plan}\label{sec:tasks}
\begin{longtable}{p{0.04\textwidth}p{0.47\textwidth}p{0.12\textwidth}p{0.27\textwidth}}\toprule
\# & Task & Status & Evidence / next step\\\midrule\endhead
1 & Fix v50.2 predictor handoff & mostly done & 37/81 to 10/78 accepted-without-predictor; diagnose the remaining 10 from \texttt{[HANDOFF-DIAG]}\\
2 & Make LLM trio genuinely different, real ablations & open & Audit added (PR 732) and shows identity; ablation arms still to build\\
3 & v50.2 ablations: LLM-only, PySR-only, both & open & Candidate table identifies sources; arms not run\\
4 & Contamination control: renamed, reparametrised and novel laws & open & Needed before any hybrid claim\\
5 & Seeds (5), LLM repeats ($\ge$3), law-clustered intervals, multiplicity correction & open & Single seed so far\\
6 & Noise levels and several far-region distances & open & Noiseless only; also stress-tests the selector\\
7 & Training-only selector & done, unvalidated & 98/98 here; validate on held-out laws and noise\\
8 & Record model, prompt hashes, versions, git sha & done & \texttt{run\_metadata} in every protocol file (PR 732)\\
9 & Pilot on few domains before full runs, resume fix verified & partly done & Pilots found four bugs; resume-checkpoint fix (PR 728) still not verified on a real run\\\bottomrule
\end{longtable}
\paragraph{Go/no-go for the next expensive run.} Proceed when tasks 2 and 3 have working arms (verified on one-domain pilots), the remaining 10 v50.2 handoff failures are diagnosed, tasks 4--6 are specified with a stated cost cap, and the resume-checkpoint fix has been exercised on a real run. A rerun of the same 98 equations with the same settings would add little.

\section*{Sources}
Failure dataset for run 50367383115: \texttt{reports/exp2\_extrap\_eval/failure\_dataset}; for run 50550481094: \texttt{failure\_dataset\_run50550481094}. Scripts in \texttt{reports/exp2\_extrap\_eval/analysis}.
\end{document}
'''
open('report_v2.tex','w').write(tex)
