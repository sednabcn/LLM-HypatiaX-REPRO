# DeFi Exp1 Feature-Construction Audit

**Date:** 2026-12-05  
**Scope:** Read-only source audit of the four current DeFi Exp1 benchmark runners on `master`.  
**Purpose:** Determine whether the feature-construction contracts are aligned well enough to interpret the Random/PCA and 40/60–80/20 collections as controlled split comparisons.

## Executive finding

The four runners share the same ordinary feature-augmentation mechanism, and the two PCA runners additionally share the same signed-polynomial and signed-physics feature-map implementations. However, the random runners do not expose equivalent signed-polynomial and signed-physics candidate paths in the reviewed source. Consequently, the Random and PCA collections do not search the same candidate feature space. This is an additional protocol difference beyond the split construction and validation/selection differences already recorded in the Exp1 protocol-alignment specification.

**Disposition:** Do not interpret Random-versus-PCA results as a split-only comparison. Preserve existing runners and historical outputs. If a controlled split-only comparison is required, introduce a separately versioned protocol with a common candidate feature space and aligned validation/selection contracts.

## Scope and method

This is a source-code inspection, not an execution or empirical equivalence test. The review compared feature-construction helpers and their call sites in the four runners and the shared benchmark utility module. It did not run benchmarks, invoke LLM calls, dispatch workflows, modify result files, or change runner behavior.

Reviewed source files:

| Arm | Source path | Reviewed source revision |
|---|---|---|
| Random 40/60 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c_4060.py` | `e09d012bb1849b980a127ad42fdd631ff61eb529` |
| Random 80/20 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py` | `752dd1a00bdd6fa584f4d284371e50821b8ed8dd` |
| PCA 40/60 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca.py` | `a0923a5d7015e3f5b417b10cc18746fb924439f2` |
| PCA 80/20 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py` | `7ea347ea1e10d22a1d75f4493824fa5480d0184c` |
| Shared utilities | `hypatiax/experiments/benchmarks/defi_benchmark_shared.py` | Shared helper source inspected |

The findings below describe the reviewed source at these revisions; they should not be read as a claim that the functions were dynamically tested.

## Findings

### 1. Ordinary augmentation is shared across all four runners

All four runners use the shared `_feature_augmentation_schema()` and `_augment_features()` mechanism.

The ordinary augmentation contract:

- Retains the raw input columns.
- Adds `log(x)` when a feature is strictly positive over the inner-fit rows.
- Adds `sqrt(x + 1e-8)` when a feature is nonnegative over the inner-fit rows.
- For two-feature inputs, adds both directional ratios: `x1/(x2+eps)` and `x2/(x1+eps)`.
- Determines augmentation eligibility from inner-fit rows, then applies the resulting schema to validation, outer-training, and outer-test rows.

The schema fitting boundary is important: feature eligibility is not decided using the outer-test rows. The reviewed call sites were approximately lines 570–583 in the random runners, 860–873 in PCA 40/60, and 781–794 in PCA 80/20.

**Finding:** The ordinary augmentation mechanism is aligned across the four runners at source level.

### 2. PCA runners add signed-polynomial and signed-physics candidate maps

Both PCA runners additionally define and use:

- `_signed_polynomial_features`: raw features plus degree-two monomials.
- `_signed_physics_features`: sign-preserving `log1p`, signed square root, reciprocal terms, pairwise products, and ratios.

These maps feed separate Ridge/Lasso candidate paths, with candidates evaluated and selected through validation-based logic. The random 40/60 and random 80/20 runners do not expose equivalent signed-polynomial and signed-physics candidate paths in the reviewed source.

The relevant PCA 40/60 feature-map/candidate call sites appear around lines 742–775 and subsequent candidate construction; PCA 80/20 call sites appear around lines 662–695 and 721 onward.

**Finding:** Although ordinary augmentation is shared, the PCA arms search a richer candidate feature space than the random arms. This changes the model/candidate search space and is a material experimental-protocol difference.

### 3. Ratio handling differs between ordinary augmentation and signed physics

The ordinary augmentation ratios use a denominator offset of `1e-8`, e.g. `x1/(x2+1e-8)`. For negative or near-zero denominators, this can yield large or numerically sensitive values; the offset is not sign-preserving.

The signed-physics path handles near-zero denominators more carefully and preserves denominator sign in its reciprocal/ratio construction.

**Finding:** The two ratio implementations are not interchangeable. The ordinary shared ratio augmentation and the PCA signed-physics ratio terms should be documented as distinct transformations rather than treated as equivalent duplicate features.

### 4. Leakage boundary for ordinary augmentation

The ordinary augmentation schema is fitted on inner-fit rows and reused on downstream partitions. This is a positive alignment property and avoids using outer-test values to decide which ordinary transformations exist.

This observation is limited to the reviewed ordinary augmentation schema. It does not independently certify every preprocessing, candidate-selection, or validation path as leakage-free.

## Comparison matrix

| Comparison | Source-level finding | Consequence |
|---|---|---|
| Random 40/60 vs Random 80/20 | Ordinary augmentation implementation matches | No feature-augmentation difference identified in this shared path |
| PCA 40/60 vs PCA 80/20 | Ordinary augmentation and signed feature-map implementations match | No feature-map implementation difference identified between these PCA runners |
| Random vs PCA | PCA has additional signed-polynomial and signed-physics candidate paths | Candidate spaces differ; not a split-only comparison |
| Ordinary ratios vs signed-physics ratios | Different near-zero/sign handling | Ratio semantics differ |
| Ordinary augmentation fit boundary | Eligibility schema fitted on inner-fit rows | Outer-test values do not determine ordinary augmentation eligibility |

## Interpretation and recommendations

1. **Preserve the historical runners and outputs.** Do not retrofit one family in place: doing so would change the meaning of existing benchmark collections and impair historical reproducibility.
2. **Do not make a causal split-only claim from Random-versus-PCA results.** The candidate feature spaces differ, and the broader Exp1 alignment audit also records differences in validation/fallback, candidate generation, symbolic validation, and ground-truth-alias handling.
3. **If split-only attribution is required, create a separately versioned common-candidate protocol.** Specify one shared feature map, candidate set, fitting boundary, validation/fallback policy, selection rule, symbolic adjudication contract, and runtime contract; vary only the split mechanism/ratio under study.
4. **Test the contract independently before generating results.** Add deterministic unit/contract tests for feature names, transformation eligibility, numerical behavior near zero and for negative inputs, train/validation/test application, and parity of candidate inventories across arms.
5. **Keep source review distinct from execution evidence.** This audit did not run tests or benchmarks and does not establish numerical parity from runtime outputs.

## Relationship to the broader protocol audit

This report is a focused supplement to `docs/reports/DEFI_EXP1_PROTOCOL_ALIGNMENT_SPEC_2026-12-05.md`. It records the feature-construction layer in more detail; it does not supersede that broader alignment specification or resolve the historical Exp1 runner/provenance questions.

## Source links

- [Random 40/60 runner](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/e09d012bb1849b980a127ad42fdd631ff61eb529/hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c_4060.py)
- [Random 80/20 runner](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/752dd1a00bdd6fa584f4d284371e50821b8ed8dd/hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py)
- [PCA 40/60 runner](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/a0923a5d7015e3f5b417b10cc18746fb924439f2/hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca.py)
- [PCA 80/20 runner](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/7ea347ea1e10d22a1d75f4493824fa5480d0184c/hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py)
- [Shared benchmark utilities on master](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/hypatiax/experiments/benchmarks/defi_benchmark_shared.py)
- [Broader Exp1 protocol-alignment specification](https://github.com/sednabcn/LLM-HypatiaX-REPRO/blob/master/docs/reports/DEFI_EXP1_PROTOCOL_ALIGNMENT_SPEC_2026-12-05.md)
