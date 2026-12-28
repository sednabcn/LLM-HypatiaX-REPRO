# Paper 1 — Task 4: manuscript writing

**Date:** 2026-12-28 (UK). **Scheduled stage:** 00:45–01:20.  
**Status:** retrospective manuscript draft complete; conditional GO to Task 5 (build and review). Submission remains NO-GO pending review and explicit authorization.

## Deliverables

- [paper1_manuscript.tex](paper1_manuscript.tex): complete JMLR-style manuscript with title, abstract, author and affiliation, related work, HDS architecture schematic, Core-15 generator and protocol, statistical methods, results, replay audit, sensitivities, validity and limitations, conclusion, data/code availability, and provenance/function appendices.
- [references.bib](references.bib): existing bibliography preserved; added verified published entries for FunSearch (Nature 2024), LLM-SR (ICLR 2025) and LLM-SRBench (ICML 2025).
- Existing [paper1_template.tex](paper1_template.tex), template PDF and local JMLR style left unchanged. New manuscript source is explicitly distinct from the older planned confirmatory design. Task 5 should compile the **new** manuscript and save `paper1_manuscript.pdf`, not overwrite the old template PDF.

Author metadata reused verbatim from `paper/jmlr_paper_main_skeleton.tex`: Ruperto Pedro Bonet Chaple, Independent Researcher, London, United Kingdom, ruperto.bonet@modelphysmat.com. No academic title/degree invented. Author must confirm metadata, contribution, funding, competing interests and acknowledgements before submission.

## Evidence boundary

Primary results are drawn from immutable Task 3 analysis revision `00f6bdc1c4e75f723320f892350acb7c04794edb`, not extrapolated from other experiments. The manuscript reports:
- 75 expected B/C pairs, 58 successful/finite pairs, 12/15 equations; mean $\Delta R^2=-0.00833562$, 95% interval [$-0.02504551$, $+0.00005061$].
- Strict replay sensitivity 57/75 pairs, 12/15 equations, mean $-0.00833898$; all checked held-out metrics reproduce, but training-score exceptions remain.
- Evaluation success B 61/75, C 63/75; PySR-only A 75/75 (context). Four B failures have finite held-out scores and missing training RMSE; no retrospective reclassification.
- Separate finite-only and leave-Allometric-Scaling-out sensitivity; no claim of equivalence or significant harm.
- 75/75 exact regenerated fingerprints; 128/128 hybrid test R²/RMSE/MAE replay; training exceptions retained. No PySR-only formula replay.
- HDS v50.2 filename and internal version 5.4 confirmed at historical source revision. Shared declared budgets do not establish identical realized compute or fully isolated causal effect. No claim of symbolic recovery, unseen-family transfer, far extrapolation or empirical financial performance.
- Fixed synthetic benchmark and retrospective conditional estimand; memorization, power, selection/missingness and provider drift limitations. Future new equation families and anonymized prompts are proposed, not completed.

## Literature checked

- [PySR, Cranmer (2023)](https://arxiv.org/abs/2305.01582)
- [SRBench, La Cava et al. (2021)](https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/hash/c0c7c76d30bd3dcaefc96f40275bdc0a-Abstract-round1.html)
- [AI Feynman, Udrescu and Tegmark (2020)](https://doi.org/10.1126/sciadv.aay2631)
- [Schmidt and Lipson (2009)](https://doi.org/10.1126/science.1165893)
- [FunSearch, Romera-Paredes et al. (2024)](https://doi.org/10.1038/s41586-023-06924-6)
- [LLM-SR, Shojaee et al. (2025)](https://proceedings.iclr.cc/paper_files/paper/2025/hash/28df8e730c054c5331855fd4d5403ba9-Abstract-Conference.html)
- [LLM-SRBench, Shojaee et al. (2025)](https://proceedings.mlr.press/v267/shojaee25a.html)

Source checks: seven cited BibTeX keys resolved, 21 unique LaTeX labels, ten distinct referenced labels all defined, no TODO/result-pending markers in manuscript. The numerical and method statements were cross-checked against Task 3, and the manuscript includes one original schematic and data tables. Full TeX compilation, citation resolution in the rendered output, all-page visual/typographic review, PDF text/metadata comparison and PDF commit remain Task 5; no PDF has been generated in Task 4.

## Required review before submission

1. Confirm author metadata, authorship, funding/conflicts/acknowledgements and target venue. JMLR style is reused but venue suitability is not assumed.
2. Check overlap with `paper/jmlr_paper_main_skeleton.tex`, which already discusses the same campaign. A narrow component-level paper may be defensible, but duplicate publication/submission must be avoided. No claim of publication novelty beyond the scope of this study.
3. Preserve the original Actions artifact before its March 14, 2027 expiry; establish a durable archive and permanent data link if appropriate. No DOI, repository release or permanent preservation has been fabricated.
4. Task 5 must compile the new source using the existing style/bibliography and inspect the final PDF; Task 6 prepares, but does not externally submit, a reviewed package without explicit approval.

No experimental workflow, model fitting, provider request or external journal submission was initiated in Task 4.
