# Coulomb structural evidence audit

## Purpose

The v50.2 Coulomb diagnostic now records an audit-only comparison between each
candidate expression and the declared reference structure

\[
F = k\,q_1q_2/r^2.
\]

The audit checks two deliberately narrow syntactic relationships:

1. A multiplicative interaction containing both q1 and q2.
2. A power of r equal to -2.

The parser treats k as an opaque symbolic coefficient. It does not validate
the coefficient's numerical value, dimensions, units, or physical identity.
The checks are conservative structural indicators, not proof of algebraic or
physical equivalence. Equivalent expressions written in forms outside the
detector may be reported as unrecognized.

## No selection effect

This evidence is descriptive only. It does not:

- add a hard candidate gate;
- add a Pareto objective or tie-break;
- change candidate eligibility, fitting, ranking, or acceptance;
- use far/test observations;
- promote a known equation into the candidate pool.

The existing training-only ranking and acceptance policy remain unchanged.
The artifact records the structural result beside the original candidate,
fold scores, source, and nested-structure evidence.

## Additional diagnostics

The artifact also retains the nested-structure matching report and the
fold-local promotion audit, including explicit transform-contract rejection
reasons. This distinguishes lack of recurrent structure from a promotion
blocked by an incompatible transform.

For the inspected seed-42 Coulomb diagnostic, all three fold winners had
outer_y_log=true. The identity-raw promotion contract therefore correctly
rejected all three with
nonidentity_or_unknown_target_log_transform. This is a safety boundary,
not evidence that those expressions can safely be promoted after simply
turning off the transform. Any future support for transformed promotions
must carry and replay the complete frozen target transform contract.

The nested-structure audit also recorded parse failures for expressions
containing undeclared k, and no recurrent candidate across the three folds.
The diagnostic-only structural auditor accepts k as an opaque symbol so
the candidate structure can still be described. This does not silently alter
the stricter nested matcher or its candidate selection behavior.

Finally, worker-reported RMSE and authoritative replay RMSE are emitted
together with an explicit consistency status. A discrepancy is surfaced,
not repaired or hidden by this reporting change.

## Validation

Unit tests cover the expected product/inverse-square form, a selected-like
nonmatching expression, a partial match, promotion and nested-match audit
preservation, and worker/replay RMSE discrepancy reporting.
