# Paper 1 — Two-hour execution and submission-readiness plan

**Timebox:** one 120-minute working session, measured from the agreed start (UK local time if a clock start is supplied).  
**Branch:** `docs/two-paper-research-programme`; do not modify master.  
**Status:** scheduled work plan, not an authorization to launch training, LLM API calls, paid experiments, or an external submission.  
**Goal:** close the existing narrow Paper 1 as a transparent retrospective Core-15 evaluation of HDS v50.2, or produce a ready-to-review draft and a finite blocker list. Do not treat two hours as a guarantee of scientific readiness or journal acceptance.

## Fixed scope

- Question: does enabling LLM proposals change held-out in-domain predictive performance on Core-15?
- B: HDS v50.2 with LLM off; C: HDS v50.2 with LLM on. PySR-only (A) is contextual.
- Primary historical evaluation: random 80/20, 15 equations, five repeated seeds 42, 99, 123, 777 and 2024; held-out test R², C minus B; equation-level paired means and 95% equation-cluster bootstrap interval (10,000 replicates). No claim of preregistration: this is retrospective.
- One comparison, one primary endpoint and one benchmark. Report full denominators, scientific gate vs evaluation success, finite complete-pair counts and missingness separately. Do not claim symbolic recovery, far extrapolation or unseen-family transfer. The larger A–F programme and Paper 2 are out of scope.

## Schedule (120 minutes)

| Elapsed | Duration | Category | Action | Expected partial result / acceptance gate |
|---|---:|---|---|---|
| 00:00–00:10 | 10 min | Scope and evidence | Freeze the narrow question and endpoint; inventory source commit, workflow, corrected Core-15 campaign, artifact IDs and integrity reports. Record the difference from the wider experiment design. | Evidence manifest and claim ledger; artifact 16802993989 is available at plan preparation; no new experiments authorized. |
| 00:10–00:30 | 20 min | Coding / development | Inspect `ci_runner_paper1.yml`, `paper1_analyze_core15.py` and its tests. If needed, add the smallest read-only adapter from the archived campaign's per-record JSON to the existing analyzer, selecting random 80/20 only. Verify original artifact SHA-256 and apply source-backed scoring corrections to a separate copy. | Offline input manifest and analysis input; no raw archive overwrite, no auto-dispatch. If adapter or provenance cannot be validated by minute 30, stop new coding and mark unresolved. |
| 00:30–00:45 | 15 min | Verification / analysis | Run offline unit tests and paired analysis only. Verify 75 expected B and 75 C attempts, five seeds, 15 equations, matching ordered split/data identity, treatment parity and zero-call/no-attempt telemetry where available; check formula replay and inverse transform state where evidence permits. Record failures, 95% interval and numerator/denominator. | Audited JSON/Markdown and one results table, or explicit failure report. Missing telemetry or unsupported parity cannot be treated as passed. No fabrication, no imputation of unavailable scores, no rerun. |
| 00:45–01:20 | 35 min | Writing | Populate `paper1/paper1_template.tex` (or a new manuscript source preserving the template): author, abstract, motivation, HDS methods, actual Core-15 protocol, paired results, discussion, limitations and reproducibility. Cite scientific literature and immutable repository artifacts. | Draft manuscript with no projected findings; replace NRMSE/synthetic/confirmatory TODOs that do not describe the historical study. If primary analysis blocked, label results descriptive and draft incomplete, not submission-ready. |
| 01:20–01:45 | 25 min | Build / review | Compile LaTeX with JMLR style and bibliography, using the existing TeX Live CI pattern or verified local toolchain. Inspect all pages, citations, figures, tables, extracted text, author metadata and source-PDF consistency; check logs. Resolve only blocking issues. | Compiled PDF, bibliography, sources and QA checklist; no missing references, placeholder results, clipping or unresolved scientific claims. |
| 01:45–02:00 | 15 min | Submission preparation | Prepare cover letter, abstract/keywords, reproducibility statement, authorship and disclosure checklist; review target venue, article type, format, originality/overlap and eligibility requirements. Commit the reviewed submission package and record GO/NO-GO. | Submission-ready package only if gates pass and target/author approval are confirmed. External journal submission requires explicit approval and account access; if not available, hand off the package. |

## Existing evidence and exact inputs

Use the [corrected Core-15 campaign report](../docs/reports/CORE15_CAMPAIGN_49381716759_SCIENTIFIC_RESULTS.md), original run [49381716759](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759), [aggregate artifact](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759/artifacts/16802993989), companion manifest 16805035958, [double-log correction](../docs/exp1/CORE15_DOUBLE_LOG_INVERSE_2026-12-27.md), [missing training RMSE note](../docs/exp1/CORE15_MISSING_TRAIN_RMSE_2026-12-27.md) and [corrected split summary](../docs/reports/CORE15_CAMPAIGN_49381716759_CORRECTED_SPLIT_SUMMARY.csv).

- Whole campaign: 900 terminal records, 300/300 cross-arm dataset-fingerprint groups matched; this does not itself demonstrate treatment parity or complete scientific success.
- Original historical campaign 49038178334 had 45 mismatched groups and cannot be pooled.
- Random 80/20 recorded corrected evaluation-success counts: A 75/75, B 61/75, C 63/75. Finite test scores: A 75, B 65, C 63. Completed-case and finite-score criteria are distinct; predefine which records are admissible under the retrospective analysis contract, report the other criterion as sensitivity, and disclose that choice.
- The split-level median R² values are descriptive and cannot replace the paired primary estimate. The far-field paired table is not the in-domain result.
- Eight LLM records across the four splits were corrected for double log inversion. Eleven no-LLM records had missing training RMSE; any revised success definition is post-hoc sensitivity only. Scientific gate counts were not re-evaluated by that correction.

The current `.github/workflows/ci_runner_paper1.yml` analysis stage expects committed legacy results under `hypatiax/data/results/ablation`, not necessarily the newer campaign artifact layout. Resolve that compatibility explicitly; do not run `core15_seed42` or `core15_five_seed` to create inputs. The broader `EXPERIMENT_DESIGN.md` is retained as a future research design rather than represented as completed.

## Delivery checklist and hard stop

- [ ] Verified evidence manifest and immutable source/analysis commit
- [ ] Paired primary analysis with uncertainty, admissibility and failures (or clearly marked blocker)
- [ ] Versioned manuscript TEX/PDF, bibliography, tables and reproducibility appendix
- [ ] Compile/visual QA and citation checks
- [ ] Target-specific submission checklist, cover letter and author approval

At minute 120, freeze the work. **GO** only if all scientific, manuscript and venue checks pass. Otherwise **NO-GO** with a short prioritized blocker list and the unfinished deliverables. No new benchmark development, expensive computation, or automatic journal submission. Academic title is not added to the scientific manuscript author line; use the verified existing author/affiliation convention.
