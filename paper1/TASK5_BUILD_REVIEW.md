# Paper 1 — Task 5: compilation and PDF review

**Date:** 28 December 2026  
**Status:** Local build and visual review passed; ready for Task 6 submission preparation, not authorised for submission.

## Reviewed manuscript

- Source: `paper1/paper1_manuscript.tex`
- PDF: `paper1/paper1_manuscript.pdf`
- Style: existing `paper1/jmlr2e.sty`
- Bibliography: `paper1/references.bib`
- PDF SHA-256: `99756bc8bbe31f905d123938d705a82ce5b3965d15edd04b86d153ff3ab37424`
- PDF size: 265,826 bytes; 14 letter-size pages.
- Build: pdfTeX 1.40.26 (TeX Live 2025/dev), BibTeX 0.99d, latexmk. Workspace-local TeX format and font map were needed because the executor lacked a writable system TeX index; neither workaround is part of the research code.

## Checks completed

| Check | Result |
|---|---|
| Final LaTeX/BibTeX build | Pass |
| Undefined citations/references, final LaTeX warnings or overflowing boxes | None in final log |
| BibTeX warnings/errors | 0 |
| Text extraction | All 14 pages nonempty; no unresolved reference markers |
| Bibliography | 7 cited entries |
| Tables and figure | 6 tables; 1 HDS schematic |
| Fonts | Embedded Type 1 fonts |
| Visual inspection | Rendered and reviewed all 14 pages, including tables, schematic, bibliography, appendix and manifest |
| Selected quantitative results | Text extraction verified primary and strict replay estimates, upper interval bound, 58/75 and 128 formula replays |
| Workflow YAML and shell syntax | Valid locally |

## Changes

- Added PDF metadata; made long repository paths and bibliography URLs breakable; corrected bibliography title capitalisation; adjusted spacing, bullet fonts and appendix table placement.
- Preserved scientific scope, original analysis, primary contrast and numerical estimates. No model fit, LLM/API request, experiment or new statistical analysis was run for this task.
- Updated `.github/workflows/compile-paper1.yml` to independently compile the manuscript rather than the older template. It runs on relevant source/style/bibliography/workflow changes or manual dispatch, checks the build, and uploads the PDF and logs as an Actions artifact. It uses read-only repository access and does not overwrite the committed, visually reviewed PDF. The older template is retained.
- The remote workflow's execution has not been verified at the time of this local review.

## Task 6 gate

Prepare the submission package only: confirm author/affiliation and corresponding email, target venue and article format, funding/conflict/disclosure declarations, overlap with any existing article, and data/code archive arrangements. Preserve the original historical Actions artifact before its recorded expiry of 14 March 2027. The retrospective Core-15 study is not a preregistered confirmatory experiment or evidence of unseen-family/extrapolation performance. Actual submission requires the author's explicit approval.
