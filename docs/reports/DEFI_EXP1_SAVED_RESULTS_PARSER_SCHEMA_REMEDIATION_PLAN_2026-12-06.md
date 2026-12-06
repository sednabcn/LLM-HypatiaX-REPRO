# DeFi Exp1 saved-results audit: parser/schema remediation plan

**Evidence source:** manual read-only workflow run [47653428662](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47653428662), artifact `defi-exp1-four-runner-saved-results-audit`, generated 2026-12-06.

## Findings

The audit covered 1,480 saved cases across four distinct collections:

| Collection | Cases | Exact symbolic | Not equivalent | Not assessable | Ground truth missing |
|---|---:|---:|---:|---:|---:|
| Random 40/60 | 370 | 80 | 25 | 265 | 0 |
| Random 80/20 | 370 | 0 | 0 | 0 | 370 |
| PCA 40/60 | 370 | 85 | 20 | 265 | 0 |
| PCA 80/20 | 370 | 85 | 20 | 265 | 0 |
| **Total** | **1,480** | **250** | **65** | **795** | **370** |

The 370 Random 80/20 records are not parser failures: their saved ground-truth expression is absent, so symbolic adjudication cannot proceed. This collection needs a provenance/source-data investigation, not parser changes.

For each of the three collections with saved ground truth, 265/370 records are `not_assessable`. The saved-result reason inventory attributes these records to unmapped identifiers and malformed formula text:

| Collection | Unmapped-symbol parser errors | Python syntax errors | Total not assessable |
|---|---:|---:|---:|
| Random 40/60 | 260 | 5 | 265 |
| PCA 40/60 | 257 | 8 | 265 |
| PCA 80/20 | 262 | 3 | 265 |
| **Total** | **779** | **16** | **795** |

Across those saved records, the most frequent unmapped identifiers are:

| Identifier | Occurrences |
|---|---:|
| `S` | 86 |
| `P_upper` | 45 |
| `r` | 45 |
| `collateral` | 30 |
| `dx` | 30 |
| `k` | 30 |
| `portfolio` | 30 |
| `staked` | 30 |
| `var1` | 30 |
| `volatility` | 30 |

These are **saved-record occurrences across seeds and collections**, not unique equations or proof that each token should be accepted as an alias. The inventory is diagnostic only. A token such as `r`, `S`, or `k` may be a feature, a constant, a local notation choice, or a genuinely undeclared symbol depending on the equation.

The 65 `not_symbolically_equivalent` records remain a separate adjudication category. They must not be reclassified as parser failures or silently repaired by aliasing.

## Remediation sequence

1. **Resolve the 370 missing-ground-truth records independently.** Trace Random 80/20 to its canonical source artifact and provenance. If the source expression cannot be recovered from an authoritative committed source, retain `ground_truth_missing`; do not reconstruct an answer key from model outputs or generated formulas.
2. **Build a case-level symbol reconciliation sheet for the 779 unmapped-symbol occurrences.** For each affected `equation_id`, compare the saved ground-truth expression, generated formula, canonical v3c case feature names, declared constants, and saved variable schema. Classify each symbol as (a) declared feature omitted from schema, (b) declared constant omitted from schema, (c) proven notation synonym, or (d) genuinely undeclared/ambiguous.
3. **Repair metadata only when source-backed.** Correct an omitted feature/constant declaration at the authoritative schema boundary. Add an alias only where the canonical case definition and mathematical meaning prove equivalence. Keep the collision and missing-target protections from the symbolic adjudication safeguards; never add global aliases for short or overloaded tokens.
4. **Treat the 16 syntax errors as a separate producer/serialization issue.** Inspect the original saved formula text and its producer path. Add minimal regression fixtures for the exact malformed representations and fix future serialization at source. Do not rewrite historical result JSON or make the adjudicator execute Python.
5. **Preserve strict adjudication semantics.** Unsupported syntax, ambiguous identifiers, missing schema, and missing ground truth remain `not_assessable`. Do not turn parse failures into passes, use numerical fit as proof of symbolic identity, or expose ground-truth expressions to model prompts.
6. **Validate offline before any new experiment.** Add focused fixtures and case-level tests, then rerun only the saved-results audit against immutable committed inputs. Report before/after status counts and per-case transitions. Any later benchmark rerun requires a separately approved protocol and isolated output location.

## Scope guardrails

- No benchmark, LLM, PySR, NN, training, or model jobs are part of this remediation.
- Do not modify historical result JSON or benchmark scores.
- Keep Random 40/60, Random 80/20, PCA 40/60, and PCA 80/20 as distinct collections.
- Keep parser/schema defects, missing ground truth, and true symbolic mismatches as separate categories.
- Do not infer unique equation counts from occurrence totals; the saved records repeat cases across seeds.
