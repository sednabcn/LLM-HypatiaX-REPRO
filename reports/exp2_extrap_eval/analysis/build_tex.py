import json
R=json.load(open('results.json')); E=json.load(open('extras.json'))
M=R['methods']; T=R['meta']['equations']
short={'PureLLM':'PureLLM','EnhancedHybrid':'EnhancedHybrid','HybridLLMNN':'HybridLLMNN','ImprovedNN':'ImprovedNN','SymbolicEngine+LLM':'SymbolicEngine+LLM','HybridDiscovery-v50.2':'HybridDiscovery v50.2'}
def tx(s): return s.replace('_','\\_').replace('&','\\&').replace('%','\\%')
def p(x): return '$<$0.001' if x<0.001 else f'{x:.3f}'
rows=''.join(f"{short[m['method']]} & {m['avail']} & {m['solved99']} & {100*m['rate']:.1f} & [{100*m['wlo']:.1f}, {100*m['whi']:.1f}] & [{100*m['clo']:.1f}, {100*m['chi']:.1f}] & {m['solved90']} & {100*m['precision']:.1f} & {m['rt_tot_h']:.2f} & {m['rt_med']:.1f}\\\\\n" for m in M)
# precision above = solved/avail (check): fix label below
names=[m['method'] for m in M]
mc=R['mcnemar']
pairs=[('PureLLM','ImprovedNN'),('PureLLM','SymbolicEngine+LLM'),('PureLLM','HybridDiscovery-v50.2'),('ImprovedNN','SymbolicEngine+LLM'),('ImprovedNN','HybridDiscovery-v50.2'),('SymbolicEngine+LLM','HybridDiscovery-v50.2'),('PureLLM','EnhancedHybrid'),('PureLLM','HybridLLMNN')]
mrows=''.join(f"{short[a]} vs {short[b]} & {mc[a+'|'+b]['a_only']} & {mc[a+'|'+b]['b_only']} & {p(mc[a+'|'+b]['p'])}\\\\\n" for a,b in pairs)
C=R['contrib']
sh=E['shapley_collapsed']; loo=E['loo_collapsed']
crow=''.join(f"{n} & {sh[k]:.1f} & {loo[k]}\\\\\n" for n,k in [('LLM trio (PureLLM = EnhancedHybrid = HybridLLMNN)','LLM-trio'),('ImprovedNN','ImprovedNN'),('SymbolicEngine+LLM','SymbolicEngine+LLM'),('HybridDiscovery v50.2','HybridDiscovery-v50.2')])
dom=''.join(f"{tx(d.replace('feynman_',''))} & {v['n']} & {v['PureLLM']} & {v['EnhancedHybrid']} & {v['HybridLLMNN']} & {v['ImprovedNN']} & {v['SymbolicEngine+LLM']} & {v['HybridDiscovery-v50.2']} & {v['oracle']}\\\\\n" for d,v in sorted(R['per_domain'].items()))
tot=lambda k:sum(v[k] for v in R['per_domain'].values())
dom+="\\midrule\nTotal & %d & %d & %d & %d & %d & %d & %d & %d\\\\\n"%(tot('n'),tot('PureLLM'),tot('EnhancedHybrid'),tot('HybridLLMNN'),tot('ImprovedNN'),tot('SymbolicEngine+LLM'),tot('HybridDiscovery-v50.2'),tot('oracle'))
def f(x): return '--' if x is None else f'{x:.3f}'
lf=''.join(f"{tx(r['test'].split(' [')[0][:52])} & {tx(r['domain'].replace('feynman_',''))[:14]} & {f(r['ImprovedNN'])} & {f(r['SymbolicEngine+LLM'])} & {f(r['HybridDiscovery-v50.2'])}\\\\\n" for r in R['llm_fail'])
V=R['v50']; sv=V['status_vs_success']; so=V['selected_source_outcome']; dg=V['diag']
resid=R['resid_applied']
assert R['trio_identical_far_r2']==98 and R['oracle_solved']==97
tex=r'''\documentclass[10pt,a4paper]{article}
\usepackage[margin=2.2cm]{geometry}
\usepackage{booktabs,longtable,tabularx,array,float,caption,amsmath,graphicx,enumitem}
\usepackage[hidelinks]{hyperref}
\captionsetup{font=small,labelfont=bf}
\setlist{nosep,leftmargin=*}
\newcommand{\rsq}{$R^2$}
\title{Scientific evaluation of the \texttt{exp2\_feynman\_extrap} extrapolation benchmark:\\ per-method contribution and publication readiness}
\author{Analysis of CI run 50367383115 (commit \texttt{94c0537}), repository \texttt{sednabcn/LLM-HypatiaX-REPRO}}
\date{19 December 2026}
\begin{document}
\maketitle

\begin{abstract}
We analyse the completed run 50367383115 of the extrapolation experiment: six methods on 98 equations (30 distinct laws, 11 domains), 588 method--equation results, single seed. An equation counts as \emph{solved} if the far-region \rsq{} is at least 0.99 (160 training / 40 far test points per equation).
The three LLM-based ``hybrid'' variants solve 86/98 (87.8\%) and are \emph{identical on all 98 equations}; the residual-NN correction, applied on 12 equations, changed nothing measurable. ImprovedNN solves 51, SymbolicEngine+LLM 55 and HybridDiscovery v50.2 42, with high precision (95--97\%) but low coverage. An oracle union of the methods solves 97/98, but only because the non-LLM methods rescue 4 laws on which every LLM variant fails.
\textbf{Verdict: the results are not ready for publication as evidence for the hybrid method.} The pipeline is now operationally sound, but the benchmark as run cannot distinguish the hybrid components from a plain LLM. Section~\ref{sec:tasks} lists the work needed and the go/no-go gate for relaunching the expensive run.
\end{abstract}

\section{Setup and data}
All figures are computed from the committed result files of run 50367383115: \texttt{benchmark\_results\_extrap.json} (588 rows), \texttt{discovery\_reports\_extrap.json} (98 reports) and the per-domain protocol files, using \texttt{analysis/analysis.py} and \texttt{analysis/extras.py}. Methods: PureLLM; EnhancedHybrid (LLM plus residual-NN correction); HybridLLMNN; ImprovedNN; SymbolicEngine+LLM; and HybridDiscovery v50.2 (LLM proposals and PySR search, selection on training region only, typed discovery report).
\emph{Solved} means far-region \rsq{}~$\ge0.99$. \emph{Available} is the number of equations on which a method returned a usable predictor. Intervals are 95\% Wilson intervals (treating 98 equations as independent) and, for the more honest figure, a law-cluster bootstrap over the 30 laws. Paired comparisons use the exact McNemar test.

\section{Headline results}
\begin{table}[H]\centering\small
\caption{Extrapolation outcome per method (98 equations). Wilson = 95\% Wilson CI; Cluster = law-cluster bootstrap CI. Precision = solved among available. Runtime is total hours over all equations and median seconds per equation.}
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{lrrrccrrrr}\toprule
Method & Avail. & Solved & \% & Wilson & Cluster & $\ge$0.9 & Prec.\% & h & s/eq\\\midrule
'''+rows+r'''\bottomrule\end{tabular}\end{table}

\begin{figure}[H]\centering\includegraphics[width=0.85\textwidth]{fig_methods.pdf}\caption{Solved fraction (bars, Wilson CI) and coverage (black ticks) per method.}\end{figure}

Two patterns stand out. First, the LLM variants dominate on coverage (96/98 predictors) while the symbolic methods are very precise when they produce a formula (SymbolicEngine+LLM 96.5\%, v50.2 95.5\%, with no negative far-region \rsq{} for either) but fail to produce one on many equations (57 and 44 available). Second, the cost ordering is the reverse of the accuracy ordering: v50.2 needs about 26 times the total time of PureLLM (7.3~h vs 0.28~h) and solves fewer equations.

\section{Contribution of each method}
\subsection{The three LLM variants are one method}
PureLLM, EnhancedHybrid and HybridLLMNN have identical far-region \rsq{} on all 98 equations, although their formula strings differ on all 98 and each records the LLM source as \texttt{delegate}. The residual correction in EnhancedHybrid was applied on '''+str(resid['EnhancedHybrid'])+r''' equations; on all of them the far \rsq{} was 1.0 for both the corrected and the pure-LLM prediction, and it was never applied on any of the 12 equations where the LLM fails. McNemar tests between the three are degenerate (0 discordant pairs). \textbf{The data show no measurable contribution from the NN components of the hybrids.}

\subsection{Pairwise comparison}
\begin{table}[H]\centering\small
\caption{Exact McNemar tests on solved@0.99 (discordant counts: equations solved only by the first / only by the second method).}
\begin{tabular}{lrrr}\toprule Pair & first only & second only & $p$\\\midrule
'''+mrows+r'''\bottomrule\end{tabular}\end{table}
The LLM trio is significantly better than each of the other three methods on this benchmark; ImprovedNN and SymbolicEngine+LLM are not distinguishable ($p=0.67$), and SymbolicEngine+LLM beats v50.2 only moderately ($p=0.024$, uncorrected for the 6 comparisons shown). The discordance is not one-sided: the non-LLM methods solve 8--10 equations each that the LLM trio does not.

\subsection{Marginal and Shapley contribution}
Treating the LLM trio as a single player, we computed the Shapley value of each method for the number of equations solved by the coalition (oracle union = '''+str(R['oracle_solved'])+r'''/98), and the leave-one-out loss.
\begin{table}[H]\centering\small
\caption{Marginal contributions to the union of solved equations.}
\begin{tabular}{lrr}\toprule Player & Shapley (equations) & Leave-one-out loss\\\midrule
'''+crow+r'''\bottomrule\end{tabular}\end{table}
\begin{figure}[H]\centering\includegraphics[width=0.75\textwidth]{fig_contrib.pdf}\caption{Shapley value and leave-one-out loss with the LLM trio as one player.}\end{figure}
Removing the LLM trio costs 18 equations; removing ImprovedNN costs 3 (the only equations it alone solves); removing SymbolicEngine+LLM or v50.2 costs nothing because ImprovedNN and the other symbolic method cover the same equations. With the trio kept as three players, each receives a Shapley value of 20.6, which is an artefact of splitting one credit three ways rather than evidence of three contributions.

\subsection{Where the LLM fails}
The LLM trio fails on 12 equations that belong to four laws (Nernst, 4 variants; Clausius--Mossotti, 3; Fourier, 3; Zeeman, 2), and every variant of those laws fails: 10 of the 12 give negative far-region \rsq{} and 2 return no predictor. This is a law-level failure, not noise. ImprovedNN rescues 10 of the 12, SymbolicEngine+LLM 8 and v50.2 8 (Table~\ref{tab:llmfail}); Zeeman \texttt{[extrap:ms]} is the only equation unsolved by all methods (ImprovedNN reaches 0.967). This is the one real scientific signal in favour of a combination, but it needs a selector (see below), because choosing between candidates after seeing far-region data is not allowed.
\begin{table}[H]\centering\scriptsize
\caption{Equations on which the LLM trio fails: far \rsq{} of the methods that rescue them (`--' = no predictor).}\label{tab:llmfail}
\begin{tabular}{llrrr}\toprule Equation & Domain & ImprovedNN & SymbolicEng. & v50.2\\\midrule
'''+lf+r'''\bottomrule\end{tabular}\end{table}

\subsection{Per-domain view}
\begin{table}[H]\centering\small
\caption{Equations solved (far \rsq{}~$\ge0.99$) per domain. LLM = PureLLM, Enh = EnhancedHybrid, LNN = HybridLLMNN, INN = ImprovedNN, SE = SymbolicEngine+LLM, v50 = v50.2.}
\begin{tabular}{lrrrrrrrr}\toprule Domain & $n$ & LLM & Enh & LNN & INN & SE & v50 & Oracle\\\midrule
'''+dom+r'''\bottomrule\end{tabular}\end{table}
Electrochemistry (all four equations are Nernst variants) is solved by none of the LLM variants and by every non-LLM method, while electrostatics, mechanics and probability show the opposite pattern: the LLM variants solve them and the symbolic methods mostly return nothing or fail.

\begin{figure}[H]\centering\includegraphics[width=0.8\textwidth]{fig_laws.pdf}\caption{Fraction of variants solved per law, with the LLM trio as one column. Variants of the same law are strongly correlated.}\end{figure}

\section{HybridDiscovery v50.2: pipeline diagnosis}
\begin{table}[H]\centering\small
\caption{v50.2 discovery-report status versus whether a usable predictor was returned.}
\begin{tabular}{lrr}\toprule Report status & predictor returned & no predictor\\\midrule
accepted & '''+str(sv['accepted|True'])+' & '+str(sv['accepted|False'])+r'''\\
insufficient\_validation\_evidence & 0 & '''+str(sv['insufficient_validation_evidence|False'])+r'''\\
no\_credible\_candidate & 0 & '''+str(sv['no_credible_candidate|False'])+r'''\\\bottomrule\end{tabular}\end{table}
Of 98 reports, 81 were accepted, but \textbf{37 of those 81 accepted reports produced no usable predictor} (18 with an LLM-selected candidate, 19 with a PySR-selected one). When the handoff works, v50.2 is accurate: the selected PySR candidates were solved in '''+str(so['pysr_search|success=True|solved=True'])+r''' of 53 cases (2 further returned but missed the threshold) and LLM candidates in '''+str(so['llm_proposal|success=True|solved=True'])+r''' of 28. The failure is therefore concentrated in the handoff from an accepted candidate to a callable predictor, and it alone explains why v50.2 sits at 42/98 rather than near 80/98. Earlier logs of this run family report ``symbolic fit expression/schema is missing or invalid'' messages, which is consistent with, but does not prove, this diagnosis; the root cause has to be confirmed on a single failing equation before any relaunch. Candidate pool: '''+str(dg['candidate_count'])+r''' candidates (332 LLM proposals, 87 PySR), '''+str(dg['pareto_candidate_count'])+r''' on Pareto fronts, '''+str(dg['selected_candidate_count'])+r''' selected, and '''+str(dg['reports_with_empty_pareto_set'])+r''' reports with an empty Pareto set. The training-only selection discipline (\texttt{far\_evaluation\_used\_for\_selection = false}) held in all reports we inspected, which is a strength worth keeping.

\section{Validity threats}
\begin{table}[H]\centering\small
\begin{tabularx}{\textwidth}{lXX}\toprule Threat & Evidence & Effect on claims\\\midrule
Effective sample size & 98 equations are variants of 30 laws; failures cluster by law & Wilson CIs are too narrow; use law-clustered intervals (PureLLM: 75.6--97.8\%)\\
Memorisation & 57/98 equation names contain a named law text & LLM success may be recall, not discovery; favours LLM methods\\
LLM ceiling & LLM alone reaches 87.8\% & Benchmark has little headroom for a hybrid to show superiority\\
Duplicate methods & Trio identical on 98/98 & Three ``methods'' are one; no ablation of NN components\\
Single run & One seed, one far-region split (train fraction 0.8, near extrapolation), noiseless data & No variance estimate; no robustness to noise or distance\\
Reproducibility metadata & LLM model/version, prompts and decoding settings not recorded in outputs & Results cannot be reproduced exactly\\
Oracle upper bound & Union 97/98 needs a selector that does not exist & Must not be reported as a method result\\
Cost & v50.2 about 26$\times$ PureLLM runtime with lower coverage & Efficiency claim unsupported\\\bottomrule\end{tabularx}
\caption{Threats to validity.}\end{table}

\section{Publication readiness}
\textbf{Not ready.} What can be claimed today: (i) a reproducible CI pipeline that completes end to end; (ii) a descriptive benchmark in which an LLM-only baseline solves 87.8\% of Feynman-style extrapolation equations and non-LLM methods have complementary strengths on four specific laws; (iii) symbolic methods, when they return a formula, are very precise. What cannot be claimed: that the hybrid or discovery architecture improves extrapolation, that the NN residual correction helps, or that v50.2 is competitive. The central comparison is confounded by identical methods, contamination risk, a single seed and a pipeline defect that discards 37 accepted discoveries.

\section{Tasks before relaunching the expensive run}\label{sec:tasks}
\begin{longtable}{p{0.04\textwidth}p{0.5\textwidth}p{0.36\textwidth}}\toprule
\# & Task & Acceptance check\\\midrule\endhead
1 & Diagnose and fix the v50.2 predictor handoff (37 of 81 accepted reports unusable); add a unit test with a recorded failing report & On the 37 saved reports, predictor availability $\ge$ 95\% without re-running search\\
2 & Make the trio genuinely different or drop duplicates: log whether the LLM or the NN produced each prediction; add real ablations (LLM+NN residual forced on, NN only, LLM only) & Methods differ on $\ge$ 1 equation, or are reported as one\\
3 & v50.2 ablations: LLM proposals only, PySR only, both & Each arm run on the same equations\\
4 & Contamination control: rename or reparametrise equations, add novel and perturbed laws not in the Feynman set; report results by memorisable vs novel & $\ge$ 30 laws that are not named laws\\
5 & Statistics: report law-clustered intervals, 5 seeds (data split and LLM sampling), LLM repeats $\ge$ 3, multiple-comparison correction & Every headline number has a clustered interval\\
6 & Robustness: noise levels (0, 1, 5\%), several far-region distances, not only train fraction 0.8 & Table of solved rate versus noise and distance\\
7 & Training-only selector across LLM, NN and PySR candidates, so the combination can be reported without an oracle & Selector never reads far-region data; compare with 97/98 oracle\\
8 & Record metadata in every output: model id, prompt hashes, decoding parameters, package versions, git sha & Schema check in the validator fails if missing\\
9 & Cost control: pilot on one domain (Nernst plus two others), then 3 domains with a time and cost cap; resume-checkpoint fix (PR 728) verified on a real run first & Pilot passes all validators; per-domain checkpoints restored (``Restored N domain checkpoint(s)'')\\\bottomrule
\end{longtable}
\paragraph{Go/no-go gate.} Relaunch the full run only when (a) tasks 1, 2, 8 are merged with tests, (b) the one-domain pilot and the three-domain pilot both pass the validators and show v50.2 predictor availability of at least 95\% on accepted reports, (c) the resume path is verified, and (d) the seed and noise grid is sized against a stated budget. Until then no further full run is justified.

\section*{Reproducibility}
Scripts: \texttt{analysis/} in this repository (\texttt{analysis.py}, \texttt{extras.py}, \texttt{figs.py}, \texttt{build\_tex.py}); all tables are generated from \texttt{results.json} and \texttt{extras.json}, which are also committed.
\end{document}
'''
open('report.tex','w').write(tex)
