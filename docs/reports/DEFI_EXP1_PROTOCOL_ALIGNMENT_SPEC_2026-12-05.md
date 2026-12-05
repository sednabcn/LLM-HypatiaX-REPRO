# Exp1 DeFi protocol-alignment specification

**Status:** audit specification; not an authorization to normalize scientific methods  
**Baseline:** `master` at `1bdd5bba833cbc5d57eea979a7e247c4a053b821`  
**Reviewed:** 2026-12-05

## Purpose

The five DeFi Exp1 collections are often discussed as if they were replications that differ only in their outer train/test split. The current source does not support that interpretation. This document separates implementation invariants from intentional experimental conditions and unresolved scientific choices.

This specification is deliberately conservative: it does not select a winning candidate family, change a validation threshold, retrofit historical outputs, or claim that existing collections are directly comparable.

## Collections in scope

| Collection | Runner / evidence | Outer split | Seeds / records | Provenance state |
|---|---|---|---|---|
| Historical `exp1` | Exact historical runner not established | Feature-directed 40/60 (audit designation) | Seed 42; 74 cases | Exact run, source revision, script hash, and data/config identity unresolved |
| `exp1_4060_seeds` | `hypatiax_defi_benchmark_v3c_4060.py` | Seeded random 40/60 | 5 seeds; 370 records | Reconstruction exists; original benchmark source/config provenance incomplete |
| `exp1_8020_seeds` | `hypatiax_defi_benchmark_v3c.py` | Seeded random 80/20 | 5 seeds; 370 records expected | Source revision and data/config hashes unresolved |
| `exp1b_pca` | `hypatiax_defi_benchmark_pca.py` | PCA-directed 40/60 | 5 seeds; 370 records, 365 finite hybrid scores in inventory | Exact original run/source provenance incomplete |
| `exp1_pca_8020_seeds` | `hypatiax_defi_benchmark_pca_8020.py` | PCA-directed 80/20 | 5 seeds; 370 records expected/committed | Source revision and worker artifacts partly identified; aggregate/provenance closeout incomplete |

Do not silently equate the separate `exp1-provenance` collection with any of these rows. The provenance matrix explicitly leaves that identity unresolved.

## Classification of observed differences

### A. Must align for future comparable collections

These are artifact and evaluation-contract requirements, not a demand that every experiment use the same model.

1. **Identity and provenance.** Every run must identify the exact runner commit, runner file hash, protocol/config hash, dataset identity/hash, seed, workflow/run ID, and dependency/runtime profile. A filename or folder label is not provenance.
2. **Outer split disclosure.** Persist the requested and realized split protocol, fraction, seed, row counts, stable row identifiers or a reproducible index/hash representation, and the split implementation version. Random and PCA conditions remain different protocols.
3. **Metric contract.** All comparable result records must use the shared canonical R² policy and the same definitions/denominators for MAE, RMSE, and MAPE. Record undefined/non-finite metrics explicitly; do not silently substitute another metric.
4. **Evaluation partition discipline.** Candidate generation, feature-map fitting, hyperparameter selection, and abstention decisions must not read outer-test targets. Any transductive use of outer-test features to define a PCA split must be declared.
5. **Symbolic adjudication contract.** If symbolic equivalence is reported, use the same validator version and a versioned, explicit alias/constants map for all compared arms. Record validator status separately from predictive fit metrics. A missing alias map must be represented as missing/unknown, not interpreted as a negative symbolic result.
6. **Result schema.** Keep candidate identity, selected predictor, fallback/abstention reason, validation diagnostics, symbolic adjudication, and outer-test metrics as distinct fields. Do not collapse them into one success score.

### B. Intentional experimental differences — preserve and label

1. **Outer split strategy and fraction.** Random 40/60, random 80/20, PCA 40/60, and PCA 80/20 are different experimental conditions. The historical feature-directed 40/60 designation is retained only as an audit label until its source is recovered.
2. **PCA split is transductive.** The shared PCA splitter fits one-component PCA on all raw, unstandardized feature rows to define an oriented PC1 ordering; it does not use targets to construct the boundary. Models still receive the original features. This must be disclosed as a split-design procedure, not described as an inductive preprocessing pipeline.
3. **Seed and runtime conditions.** Preserve the recorded seed set and Julia/PySR/runtime requirements as part of each collection's identity. In particular, the PCA 80/20 workflow's Julia-enabled runtime differs from the random 80/20 runner's declared environment.

### C. Requires a scientific decision before harmonization

These differences are observed in current source and must not be “fixed” by mechanical code deduplication.

| Topic | Observed difference | Required decision |
|---|---|---|
| PCA equation-specific candidates | PCA 40/60 has 15 equation-specific branches; PCA 80/20 has 7 | Approve a common candidate catalogue, or retain separate method versions and label comparisons accordingly |
| PCA inner validation | PCA 40/60 uses the frozen outer-PC1 validation projection and nested 10%/20% edge cutoffs; PCA 80/20 uses a primary-feature percentile validation path | Decide the validation estimand and freeze it before new runs |
| PCA acceptance / abstention | PCA 40/60 requires a 5% MAE improvement over the training-mean baseline on both validation cutoffs; PCA 80/20 uses a different nonnegative NN-edge-R² comparison and training-mean fallback rule | Decide one predeclared acceptance policy, or explicitly treat them as different algorithms |
| Symbolic validation | PCA 40/60 calls the offline symbolic validator and passes ground-truth aliases; PCA 80/20 does not have the equivalent call in its hybrid evaluator | Decide whether symbolic equivalence is part of every arm's evaluation contract; if yes, apply consistently in a separately reviewed change |
| Random-family symbolic aliases | Random 40/60 passes ground-truth aliases; random 80/20 does not | Confirm whether the same versioned alias map is valid for both collections |
| Feature construction | Earlier source review flagged differences in feature augmentation/reverse-ratio handling across runners | Re-audit the exact feature-map functions and decide whether the difference is a protocol condition or accidental drift before aligning |
| Historical Exp1 | Exact runner and provenance are unresolved | Recover original source/artifacts; do not reconstruct from a similarly named runner and call it historical |

The current implementation is an observed baseline, not an endorsement of either side of these differences. The offline tests added with this specification intentionally snapshot key differences so a future edit cannot silently make them disappear without updating this document and the tests.

## Split-family relationships

For a fixed row ordering and seed, the shared random splitter uses the same seeded permutation. The random 80/20 test set is therefore nested within the random 40/60 test set.

For a fixed feature matrix, the shared PCA splitter uses the same stable oriented-PC1 ordering. The PCA 80/20 high-PC1 test set is therefore nested within the PCA 40/60 high-PC1 test set.

This nesting makes paired row-level analysis possible only if the collections actually share the same input rows, row identities, and source/configuration. The current provenance inventory does not establish that for all archived collections.

## Required gates before claiming a split-only comparison

A future comparison may be described as split-only only after all of the following are demonstrated:

- identical dataset content and row identity/order;
- identical candidate generation and feature construction;
- identical model classes, training seeds, hyperparameter search, and stopping rules;
- identical inner-validation and model-selection/abstention policies;
- identical symbolic validator, aliases, constants, and adjudication version;
- identical metric definitions and result schema;
- exact runner/config/runtime provenance for each collection;
- a row-level mapping proving the intended paired or nested split relationship.

Until then, report the results as separate benchmark conditions and avoid causal claims about the split strategy alone.

## Implementation sequence

1. Preserve the current runner behavior and publish this alignment specification.
2. Add offline regression tests for split nesting, protocol wrapper parameters, and the currently observed candidate/validation/symbolic-policy differences.
3. Resolve each “requires a scientific decision” row explicitly.
4. Make any approved algorithm changes in a separate PR with source-level and unit tests.
5. Only after protocol and provenance gates pass, prepare a new, versioned experiment plan. Existing artifacts remain immutable; no rerun is implied by this document.

## Evidence links

- [Shared split and metric adapter](../../hypatiax/experiments/benchmarks/defi_benchmark_shared.py)
- [PCA splitter](../../hypatiax/tools/utils/pca_split_utils.py)
- [Random 80/20 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py)
- [Random 40/60 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c_4060.py)
- [PCA 40/60 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca.py)
- [PCA 80/20 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py)
- [Exp1 provenance matrix](../exp1/EXP1_PROVENANCE_MATRIX_2026-11-29.md)
