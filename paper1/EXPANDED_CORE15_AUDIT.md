# Expanded Core-15 scoring audit — 28 December 2026

**Scope:** Offline replay of the historical campaign 49381716759, four splits, 15 equations, five seeds, three arms (900 terminal attempts). No new fitting, search, scientific-gate adjudication, or LLM calls. Primary Paper 1 remains random 80/20 only.

## Verification

- Original ZIP SHA-256 `25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b`; published correction ledger SHA-256 `b65a42e5de379d85be657806ee0d672562439c62daa48ce508e6380da31b3fdb`. Both verified.
- Six source files from pinned worker revision `3f94940af77c7040b73208a65a711f02a92a863e` are hash-checked by the audit script. Dataset regeneration uses the historical pure generator and PCA split utility, not the search engine. All 300 cross-arm groups agree; 228 regenerate exact fingerprints in this runtime, 72 regenerate matching array hashes when archived PCA metadata is substituted (different floating PCA statistics; no changed array order).
- Reproduced archived test and far R² for all 494 saved B/C formulas (240 B, 254 C), counting matching unavailable/nonfinite far scores as status matches, NOT finite values. For all 300 A/PySR formulas the test R² reproduces; 75 are in the Paper 1 primary random-80/20 split. PySR far scores were not replayed.
- Recomputed the eight ledger corrections by the published double-inverse expression/scale predicate, verifying all original recorded fields and recomputing test and near/medium/far R², RMSE, MAE, predictor validity and evaluation success. No other formula mismatch under this replay. The scientific gate, training-score exceptions, stochastic search and transform-state promotion in general were not re-evaluated.
- Score comparisons use the published correction script tolerance `abs(a-b) <= 1e-8 * max(1, abs(a))`; unavailable/nonfinite values match only unavailable/nonfinite values. The narrower Task 3 B/C replay remains a separate stricter check and is not superseded.
- Archived source data are never modified. Derived corrected metrics are applied in memory. This audit's runtime differs from the original (see JSON).

## Corrected descriptive scores

| Metric | A PySR | B HDS off | C HDS on |
|---|---:|---:|---:|
| Attempts | 300 | 300 | 300 |
| Evaluation-success count | 300 | 229 | 250 |
| Finite test R² count | 300 | 240 | 254 |
| Median finite test R² | 0.996704 | 0.997038 | 0.997010 |
| Test R² below -1 | 7 | 2 | 8 |
| Finite guarded far R² count | 276 | 237 | 246 |
| Median finite guarded far R² | 0.999392 | 0.998961 | 0.999850 |
| Negative guarded far R² | 26 | 8 | 11 |
| Finite raw far R² count | 294 | 239 | 253 |
| Median finite raw far R² | 0.999025 | 0.998947 | 0.999766 |
| Negative raw far R² | 44 | 10 | 18 |
| Guarded near-exact far R² > 0.999999 | 38 | 20 | 100 |

Raw and guarded R² are NOT interchangeable. The campaign scorer marks catastrophic scores below -100 unavailable/nonfinite. Finite-only medians do not penalize failures. Of 100 C near-exact far results, 89 have the archived selected route `llm_proposal` and 11 `pysr_search`. This count differs from the initially reported informal count of 85; use the explicit selected-route definition, without asserting a mechanism of memorisation.

The informal 227 paired far comparisons are reproduced using *finite raw* far scores irrespective of evaluation-success flags. Flooring both at -1 and defining a tie as absolute difference <= 0.0001 gives **67 C wins, 21 losses, 139 ties** (not the informal 68/22/137 without a supplied tie threshold). Median across equation-level arithmetic mean differences is +0.00027610. With finite guarded scores regardless of evaluation success, 223 pairs give 66/19/138 at that threshold; requiring both evaluation successes gives 214 pairs and 61/19/134. These are post-hoc descriptions of dependent split/seed trials, not independent tests or a new primary estimate. Paired far outcomes are reserved for Paper 2. The 11 missing training-RMSE records are not reclassified.

## Implication for Paper 1

The prior primary random-80/20 58/75 successful finite B/C pairs and strict 57-pair sensitivity are unchanged; the expanded audit adds numerical validation for all 75 A test scores. A remains contextual, budgets not necessarily equal. No new scoring discrepancy was found for the replayed quantities, not a guarantee that the complete system is defect-free.

## Reproduce

From repository root, using the historical six source files copied to a directory with original filenames (see JSON SHA-256 values; PCA utility path is `hypatiax/tools/utils/pca_split_utils.py`), the same original ZIP and published correction ledger:

```bash
python scripts/ci/paper1_core15_expanded_audit.py \
  --artifact-zip /path/to/original.zip --source-dir /path/to/pinned-sources \
  --correction-ledger docs/exp1/CORE15_DOUBLE_LOG_INVERSE_CORRECTION_2026-12-27.json \
  --output-dir /tmp/core15-expanded
```

Outputs: [summary JSON](analysis/core15_expanded_audit.json), [900-row record-level CSV](analysis/core15_expanded_audit_records.csv). They document the complete denominators, guarded versus raw values, replay matches and correction flags. The supplemental archive contains the required source files, dependencies and prior analysis.

## Scientific validation decision

For the formal assessment of scope, statistical inference, original A–F objectives and the GO/NO-GO publication decision, see the [scientific validation audit (PDF)](PAPER1_SCIENTIFIC_VALIDATION_AUDIT.pdf) and its [LaTeX source](PAPER1_SCIENTIFIC_VALIDATION_AUDIT.tex). This supplements, not replaces, the numerical audit and does not change the primary result.
