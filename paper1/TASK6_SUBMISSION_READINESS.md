# Paper 1 — Task 6: submission preparation and closeout

**Date:** 28 December 2026 (UK)  
**Branch:** `docs/two-paper-research-programme`  
**Timebox:** Task 6, final 15-minute stage of the two-hour closeout.  
**Decision:** **GO for author review; NO-GO for external submission until the finite gates below are resolved.** Tasks 1–6 deliverables are complete; no new discovery experiment, model fit, provider request or journal submission was initiated.

## Completed package

- Reviewed named-author [manuscript PDF](paper1_manuscript.pdf), [LaTeX](paper1_manuscript.tex), existing JMLR style and bibliography.
- [Source archive](submission/paper1_manuscript_source.zip): PDF, TEX, BIB, BBL and style.
- [Draft JMLR cover letter](submission/JMLR_COVER_LETTER_DRAFT.txt), [submission metadata](submission/SUBMISSION_METADATA.md), [author approval checklist](submission/AUTHOR_APPROVAL_CHECKLIST.md).
- [Reproducibility statement](submission/REPRODUCIBILITY.md) and [offline supplement](submission/paper1_reproducibility_supplement.zip): exact historical source files, scripts and output files, correction ledger, child-run manifest, environment requirements, and checksums.
- [Submission package index](submission/README.md).

The inspected version uses a 180-word abstract, five keywords, the existing 42-character running title, and 14 pages. The body, results, bibliography and scientific scope were not changed. Local compilation succeeded with no final LaTeX/BibTeX warnings or errors. All rendered pages were inspected, six tables/one figure/seven citations retained, and the revised PDF checked for numeric and reference consistency. The Task 5 remote build completed successfully (run 52273502491); a new source-triggered PDF build will validate this revision separately.

| File | SHA-256 |
|---|---|
| paper1_manuscript.pdf | `24e54607d227683d6e3184b715907236d7099ab9a8fa6f68b0209e7a6a2f0557` |
| submission/paper1_manuscript_source.zip | `ccd406dd31c6bff54ee060fec1a8c5ff62f874053d5f7bc8dbb99fa95ca05952` |
| submission/paper1_reproducibility_supplement.zip | `4cc5a54116ef94b5ea44fa8309457f749b12e40c9a13e23a6d6fd158c593b59e` |

ZIPs pass integrity checks. Supplement was extracted into a fresh directory; every included checksum passed. Offline scripts reproduced Task 3 statistics JSON, equation and paired-cell CSVs, primary analysis JSON and formula replay JSON exactly. Five historical source files were verified against their pinned Git blobs and analysis scripts, ledger and machine-readable results against the immutable analysis revision. The original historical ZIP (8,331,444 bytes; SHA-256 `25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b`) was checked and retained privately for the author, not publicly redistributed. Both aggregate and child manifest artifacts remain available at the review date and expire 14 March 2027. The child-run manifest ZIP is preserved in the supplement. Private preservation does not establish durable public reviewer access or an archival DOI.

## Venue assessment

Proposed venue: **Journal of Machine Learning Research (JMLR), regular research article**, pending author selection. It considers research about ML methods and studies that advance understanding of their behavior. This article's strengths are the controlled comparison, explicit limitations, and independent replay; the narrow retrospective Core-15 sample and modest contribution create a material editorial fit risk. Do not present it as a financial application paper or claim a new superior algorithm.

JMLR format checks (official author instructions checked 28 December 2026):
- Named corresponding author/affiliation/email present but author confirmation pending.
- PDF is typeset using the repository's JMLR style, 266,090 bytes, 14 pages, below 5 MB; abstract 180 words, five keywords, running title 42 characters.
- Separate plain-text cover letter is prepared; includes four tentative action editors and four potential reviewers. Author conflict checks and final declarations are pending.
- JMLR does not permit simultaneous submissions, requires disclosure of overlapping prior publications, and expects a substantive contribution.
- TMLR is a possible alternative if the author prefers its emphasis on technically supported findings, but requires its own anonymised format, and disallows reuse of results from published/accepted/parallel archival submissions. No parallel submission.

Sources: https://www.jmlr.org/author-info.html ; https://jmlr.org/editorial-board.html ; https://jmlr.org/tmlr/editorial-policies.html ; https://www.jmlr.org/tmlr/author-guide.html

## Originality and overlapping manuscript

At the Task 5 parent revision, the existing broad manuscript `paper/jmlr_paper_main_skeleton.tex` (blob `5a174be38136f932ea6dac7617053722e867e73f`), titled *HypatiaX: A Hybrid Symbolic-Neural Framework for Evidence-Aware Analytical Discovery*, explicitly discusses run 49381716759, the same 900-record Core-15 campaign, aggregate completion and paired far-field evidence. Paper 1 uses a subset (random 80/20) of the same source campaign, but its added analysis is the equation-weighted in-domain endpoint, independent dataset/final-formula replay and strict-replay sensitivity. The narrower endpoint is not a guarantee of sufficient novelty. The broad manuscript's external publication/submission status is unknown. If both are unpublished, recommend allocating the focused in-domain B/C and replay results to Paper 1, reserving distinct extrapolation and broader methods questions for a later manuscript, referencing Paper 1 and avoiding duplicated results/figures. If prior archival publication or current review exists, disclose and reassess eligibility; do not submit either in parallel on overlapping evidence.

## Scientific result and limitations

75 expected B/C pairs; 58 jointly successful finite pairs (12/15 equation cases); equation-weighted difference C minus B in held-out R² = -0.00833562, 95% descriptive bootstrap interval [-0.02504551, +0.00005061]. Strict replay 57 pairs, -0.00833898. The evidence does not establish incremental LLM predictive benefit, equivalence or general harm. All 75 input fingerprints and 128 hybrid held-out score sets reproduce; training-score exceptions and missingness remain, and realized search opportunities are not proven identical. The study is retrospective, not confirmatory; the broader independent-equation benchmark, memorisation controls, symbolic recovery, prospective power and extrapolation experiments remain future research.

## Finite submission gates

1. **Author and journal:** confirm sole authorship, contribution, affiliation/email, target venue, and personal final editorial review.
2. **Originality:** confirm publication/review/preprint status of the broader paper and related work; disclose overlap and resolve the nonduplicative route.
3. **Declarations:** confirm funding/support (36 months), interests, conflicts, acknowledgements, AI assistance and ethics; screen proposed editors/reviewers. No declarations have been invented.
4. **Data/access:** approve access to the hash-pinned original archive after log/privacy/licence review, arrange durable reviewer-facing access/public deposit if appropriate; no DOI fabricated.
5. **Explicit submission approval:** complete final letter, select one journal and authorize upload through its submission system.

**Closeout:** all scheduled preparation deliverables exist. The submission decision remains with the author. Scientific experiments are not required to finish these administrative gates; neither article acceptance nor broader research validation is implied.

## Expanded replay addendum — 28 December 2026

The expanded campaign replay independently verified 494 hybrid test/far score values or unavailable status, all 300 PySR test scores (75 in the primary random-80/20 split), and all eight ledger corrections. Six pinned sources and the new record-level outputs are included in the updated supplement. The manuscript contains a separate numerical-validation paragraph; primary analysis/abstract and all tables remain unchanged. Local PDF compiled and all 14 pages reviewed. Hashes in the table above refer to the updated package; original Task 6 revision remains in commit 1d1b6c84ad3f21f22082ef473a96bb413d0e5247. See [expanded audit](EXPANDED_CORE15_AUDIT.md). Author/venue, overlap, disclosure and public archive gates still apply.
