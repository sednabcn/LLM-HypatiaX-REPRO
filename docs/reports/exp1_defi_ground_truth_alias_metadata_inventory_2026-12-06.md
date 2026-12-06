# Exp1 DeFi ground-truth alias metadata inventory

**Date:** 2026-12-06  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Scope:** Read-only inventory of persisted alias and symbolic-adjudication metadata across the four DeFi Exp1 collections  
**Method:** Inspected the saved `formula_context.ground_truth_aliases` field; alias use was not inferred from generated formula text.

## Executive summary

The four committed collections contain 1,480 records and no persisted ground-truth alias mappings. No alias collisions or missing canonical targets were found. This means the historical collections do not exercise the alias-collision cases covered by the symbolic-adjudicator hardening in PR #553; it does not mean those edge cases are impossible.

The Random 80/20 collection has no saved ground-truth expressions (0/370), so those records cannot be symbolically adjudicated from the committed metadata without introducing new information. The other three collections have ground truth, generated formula, and variable schema saved for every record, although parser and schema limitations can still make individual records not assessable.

No historical audit outcomes were changed. No benchmark runs, LLM calls, training, reconstruction/backfilling of missing ground truth, or historical artifact modifications were performed.

## 1. Alias inventory

| Collection | Cases inspected | Cases with aliases | Alias mappings | Collisions | Missing canonical targets |
|---|---:|---:|---:|---:|---:|
| Random 40/60 | 370 | 0 | 0 | 0 | 0 |
| Random 80/20 | 370 | 0 | 0 | 0 | 0 |
| PCA 40/60 | 370 | 0 | 0 | 0 | 0 |
| PCA 80/20 | 370 | 0 | 0 | 0 | 0 |
| **Total** | **1,480** | **0** | **0** | **0** | **0** |

### Interpretation

- No record in these saved collections has a non-empty alias mapping in `formula_context.ground_truth_aliases`.
- Consequently, there are no persisted alias mappings in this inventory that collide with declared variables, constants, or supported function names.
- There are likewise no persisted alias targets to check for missing canonical variables.
- These zero counts describe the inspected saved metadata only. They are not evidence that alias collisions occurred in historical runs, nor do they replace the synthetic regression tests for valid aliases and invalid collision cases.

## 2. Saved metadata coverage

| Collection | Ground truth present | Generated formula present | Variable schema present |
|---|---:|---:|---:|
| Random 40/60 | 370/370 | 370/370 | 370/370 |
| Random 80/20 | **0/370** | 370/370 | 370/370 |
| PCA 40/60 | 370/370 | 370/370 | 370/370 |
| PCA 80/20 | 370/370 | 370/370 | 370/370 |
| **Total** | **1,110/1,480** | **1,480/1,480** | **1,480/1,480** |

Random 80/20 is the material exception: all 370 records lack saved ground-truth expressions. Generated formulas and variable schemas alone are insufficient to establish symbolic equivalence against ground truth. These records must remain **ground truth missing / not assessable** unless an authoritative historical source is discovered and separately documented. Do not reconstruct or impute expressions for this audit.

For the other three collections, the core saved fields required by the existing audit process are present in all 1,110 records. Field presence does not guarantee that every record can be adjudicated: parser support, schema completeness/compatibility, and other existing adjudicator limitations may still produce a not-assessable result.

## 3. Historical symbolic audit status

The previously established historical totals remain unchanged:

| Status | Cases |
|---|---:|
| Exact symbolic equivalent | 250 |
| Not equivalent | 65 |
| Not assessable | 795 |
| Ground truth missing | 370 |
| **Total** | **1,480** |

This metadata inventory does not recalculate or revise those adjudication outcomes. In particular:

- The 60 confirmed liquidation-formula deviations remain historical mismatches.
- The five impermanent-loss cases previously identified as domain-equivalent retain their strict symbolic-mismatch classification.
- The 370 Random 80/20 records without saved ground truth remain unavailable for symbolic adjudication.

## 4. Relationship to alias hardening (PR #553)

PR #553 added defensive validation so that ground-truth aliases cannot overwrite declared variables or constants, reuse reserved constants or supported function names, or point to missing canonical targets. The inventory finds no persisted aliases in these four collections, so the new checks are not exercised by these historical records. Synthetic regression fixtures remain necessary to verify those edge cases independently of the historical corpus.

## 5. Audit boundaries and reproducibility notes

This is a read-only report of the saved metadata inventory and the previously established audit summary. It makes no claim that a new benchmark or LLM execution was performed.

- Historical benchmark outputs and adjudication artifacts were not edited.
- Missing ground-truth expressions were not reconstructed, inferred, or backfilled.
- No benchmark, training, or LLM calls were made.
- The inventory is limited to the four named DeFi Exp1 collections and the persisted metadata fields described above.
- The historical status totals are reported as the previously established audit baseline; this document does not independently rerun the symbolic adjudicator.

## 6. Recommended follow-up

Keep the PR #553 synthetic regression coverage as the source of validation for alias behavior. If future collections persist non-empty `ground_truth_aliases`, run the same read-only checks against those records and report the mappings, collisions, and canonical-target coverage separately. Keep records without authoritative ground truth explicitly not assessable rather than imputing answers.
