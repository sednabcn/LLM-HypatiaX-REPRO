# DeFi Exp1 Symbolic-Validation and Answer-Key Contract Audit

**Date:** 2026-12-05  
**Scope:** Read-only source audit of the four current DeFi Exp1 runners and the shared offline symbolic-audit implementation on `master`.  
**Purpose:** Determine whether symbolic-equivalence outcomes and post-hoc audits are comparable across Random/PCA and 40/60/80/20 collections.

## Executive finding

The four runners do **not** currently implement a uniform symbolic-validation and persistence contract. Random 40/60 and PCA 40/60 call the shared validator and persist the result; Random 80/20 calls it without passing ground-truth aliases and does not persist the answer key in its formula context; PCA 80/20 does not call the validator in its hybrid evaluation path and does not persist a symbolic result there.

Consequently, symbolic-equivalence rates derived directly from runner outputs should not be compared across all four collections. Missing validation is not evidence of non-equivalence, and a missing answer key is not evidence that the generated formula is wrong.

No historical result files or runner code were changed for this audit.

## Scope and source revisions

The following source files were inspected on the repository's `master` branch:

| Component | Path | Blob SHA |
|---|---|---|
| Random 40/60 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c_4060.py` | `e09d012bb1849b980a127ad42fdd631ff61eb529` |
| Random 80/20 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py` | `752dd1a00bdd6fa584f4d284371e50821b8ed8dd` |
| PCA 40/60 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca.py` | `a0923a5d7015e3f5b417b10cc18746fb924439f2` |
| PCA 80/20 | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py` | `7ea347ea1e10d22a1d75f4493824fa5480d0184c` |
| Metadata validation | `hypatiax/experiments/audit/formula_validation.py` | `57bcdcc52ee7480f43ebcbfde6b4a39dd7e4d853` |
| Symbolic audit adapter | `hypatiax/experiments/audit/symbolic_audit.py` | `7800f0f54bb2f34733df24ae594cc5a9262403d0` |
| Symbolic parser/adjudicator | `hypatiax/experiments/symbolic_equivalence.py` | `ef6c703d6ddd2bde998d92a0281636c4878ec7dd` |
| Saved-result audit reader | `hypatiax/experiments/audit/saved_results.py` | `44bbbbbbb90e6bffec10fd8a2887ca5d42766a70` |
| 40/60 artifact integrity tests | `tests/test_4060_artifact_integrity.py` | `886611c09bde9d3a238320ea46f06eb0d3e3cb87` |

Blob SHAs identify the inspected source snapshots; they are not claims that these files were changed by this report.

## Runner comparison

| Runner | Calls `validate_generated_formula` in hybrid path | Passes aliases from metadata | Persists symbolic result in hybrid result | Persists answer key in `formula_context` |
|---|---:|---:|---:|---:|
| Random 40/60 | Yes | Yes, when metadata contains a dictionary | Yes | Yes |
| Random 80/20 | Yes | No | Yes | No |
| PCA 40/60 | Yes | Yes, when metadata contains a dictionary | Yes | Yes |
| PCA 80/20 | No | No | No | Yes |

### Random 40/60

The runner invokes the shared validator with formula source, ground-truth expression, variable names, optional `ground_truth_aliases`, and constants. It stores the resulting decision in the per-case hybrid result and in the LLM attempt state. Its formula context persists the ground-truth expression, identifies its source as `protocol_metadata`, and marks it as excluded from the LLM prompt.

### Random 80/20

The runner invokes the validator with formula source, ground truth, variable names, and constants, but does not pass `ground_truth_aliases`. It persists the returned symbolic-validation object in the hybrid result. Its formula context stores variable names and constants but omits the ground-truth expression and its provenance/exclusion fields.

This means the persisted record is not self-contained for the normal post-hoc audit path: `audit_saved_records` reads the answer key from `formula_context.ground_truth_expression`, which is absent in this runner's record shape.

### PCA 40/60

The runner invokes the same validator and passes a dictionary of ground-truth aliases when available. It persists the symbolic decision in the hybrid result and attempt state. Its formula context retains the protocol answer key and records that it was excluded from the LLM prompt.

### PCA 80/20

The inspected `_hybrid_predict_and_eval` path does not invoke `validate_generated_formula`, does not set a symbolic-validation result, and does not include one in the returned hybrid result. Its formula context does retain the protocol ground-truth expression, provenance, and prompt-exclusion marker. The answer key is therefore available for a separate offline audit, but the runner's hybrid result itself has no corresponding symbolic decision.

## Shared adjudicator semantics

The shared implementation is layered:

1. `formula_validation.validate_generated_formula` checks for a formula, a source-backed ground-truth expression, and valid variable/constant metadata.
2. `symbolic_audit.audit_formula` delegates to `adjudicate_symbolic_equivalence`.
3. `symbolic_equivalence.py` parses generated formula source and ground-truth expressions using a restricted AST-to-SymPy path. Generated source is not executed.
4. The adjudicator compares the expressions using `simplify(together(llm - ground_truth)) == 0`.

The status vocabulary distinguishes at least missing formula, missing ground truth, missing variable schema, exact symbolic equivalence, non-equivalence, and not-assessable parse/validation outcomes. The validator also adds `eligible_for_exact_match` and a `validation_scope` marker.

This is an important methodological separation: predictive R², training fit, and routing outcomes are not proof of formal identity. The adjudicator's stated scope is formal identity under the declared variable and constant mapping; it does not infer domain restrictions.

### Alias handling

Aliases are applied while constructing the ground-truth symbol environment. An alias must be an identifier and its canonical target must already exist in that environment. The current implementation assigns `env[alias] = env[canonical]`; it does not explicitly reject an alias that reuses an existing variable or constant name. Such a collision can overwrite an existing mapping. This is a parser-contract hardening opportunity, not evidence that a collision occurred in the committed benchmark data.

Alias behavior must therefore be part of any common contract and test suite. Passing an empty alias mapping and omitting aliases are semantically equivalent for ordinary cases, but omitting a required mapping can cause a valid expression to become not-assessable or to be interpreted under the wrong symbol names.

## Post-hoc audit and existing test coverage

The saved-result reader, `audit_saved_records`, reads the generated formula from `results.hybrid.formula` and reads variables, constants, aliases, and answer key from `formula_context`. It recomputes symbolic status from those saved inputs rather than treating a stored status field as authoritative.

The existing `tests/test_4060_artifact_integrity.py` checks five-seed coverage, case counts, basic record structure, and the presence/provenance/prompt-exclusion markers for 40/60 answer keys. Its comments explicitly distinguish answer-key presence from symbolic assessability. It does not establish four-runner symbolic-contract parity, alias-collision safety, or PCA 80/20 symbolic-result coverage.

## Comparability disposition

- **Random 40/60 vs PCA 40/60:** both call the shared gate, accept aliases when supplied, persist the symbolic result, and retain the answer key in formula context. This is the closest pair on the reviewed symbolic contract, but does not by itself establish that their actual alias mappings or all case metadata are identical.
- **Random 80/20:** has a saved symbolic result but does not pass aliases and does not retain the answer key in formula context. Direct post-hoc reconstruction from its standard record shape is incomplete.
- **PCA 80/20:** retains the answer key but has no symbolic-validation result in the inspected hybrid path. Its records could be eligible for a separate offline audit if the saved formula and metadata are otherwise sufficient.
- **All four together:** not comparable as a single symbolic-equivalence outcome set under the current runner/persistence contracts.

Do not interpret absent symbolic results as failures, and do not infer equivalence from predictive performance.

## Recommended versioned common contract

For a future protocol version, without silently changing historical runners or rewriting committed artifacts:

1. Call the same shared validator in all four runner paths with the same argument semantics.
2. Persist the same answer-key fields in every record: expression, source, prompt-exclusion marker, constants, variable names/order, and alias mapping (including an explicit empty mapping when none applies).
3. Persist a uniform symbolic result object with validator/schema version, status, equivalence boolean, exact-match eligibility, validation scope, and reason/error details.
4. Harden alias validation to reject collisions with declared variables, constants, reserved function names, or other aliases unless a deliberate, documented shadowing rule is intended.
5. Add offline contract tests for: exact identity; non-equivalence; no formula; missing answer key; unsupported syntax; alias success; missing alias; alias-to-variable collision; alias-to-constant collision; deterministic normalization; and persisted-record round trips.
6. Keep symbolic adjudication independent from candidate selection, numerical fit, trust gates, and routing.
7. Treat any retrospective audit as a separately identified derived artifact. Preserve original benchmark outputs and record the audit code/version and source-file identities.

## Non-actions and limitations

This was a source-level audit only. No runner or result file was modified; no benchmark was executed; no LLM request or workflow dispatch was made; and no new symbolic rates were calculated from committed result files. The audit does not establish that aliases were actually needed or used in each benchmark case, nor does it certify every persisted formula as parseable.

The next comparability stage should inventory the actual per-case alias metadata and run the existing saved-result audit strictly offline against each collection where the required formula context is present. Missing inputs must remain explicitly unassessable rather than being imputed.
