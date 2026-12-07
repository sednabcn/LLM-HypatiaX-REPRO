# Integrated LLM-routing telemetry preflight audit

**Protocol:** `integrated_hypatiax_core15_v0.1`  
**Audit date:** 2026-12-07  
**Status:** runtime fallback instrumentation added; remaining preflight gates still block benchmark dispatch

## Scope

This follow-up corrects the earlier preflight status using the merged protocol-event serializer, checkpoint gate, and regression tests. It is a source-level and offline-test change only: no provider calls, benchmark dispatch, or historical-result edits.

## Previously closed by merged work

- The benchmark adapter persists the discovery report and a versioned `protocol_events` projection for both matched arms.
- Proposal attempt/call/generated/replay telemetry, selected candidate identity/source, candidate acceptance/rejection evidence, and candidate-selection fallback status are retained.
- The checkpoint gate validates the event envelope while preserving explicit unknown values.
- PR #574 added offline regression coverage for unavailable proposal evidence, candidate rejection, missing selection, and fallback-selection distinctions.

## Defect corrected in this follow-up

The serializer previously inferred `physics_aware.attempted=true` whenever a `domain_template` or `physics_aware` candidate appeared in the discovery report. That inference was not justified: a candidate record establishes that a candidate entered the audit pool, not that the optional PhysicsAware fallback execution branch was entered. It also incorrectly labeled an LLM-unavailable candidate-selection fallback as a PhysicsAware fallback attempt.

The serializer now:
- sets PhysicsAware `attempted` only from an explicit boolean `physics_fallback_attempted` in engine result telemetry or the discovery report;
- leaves the attempt unknown when that evidence is absent, even if a physics/template candidate is present;
- records PhysicsAware `success` and `error` only from explicit result fields;
- continues to derive `selected` from the selected candidate's recorded source, keeping selection distinct from execution attempt and successful execution.

## Failure-evidence contract and tests

The event envelope now includes explicit, nullable failure evidence for:
- `timed_out`;
- `predictor_valid`;
- `fallback_failed`;
- a source-provided failure/error reason.

Offline failure-injection tests exercise timeout, invalid predictor output, and fallback failure, asserting that each explicit signal survives serialization and unknown sibling signals remain null. These are serializer contract tests with synthetic inputs; they do not claim that the underlying engine has yet been instrumented to emit all three signals on every live failure path.

## Runtime instrumentation added in this follow-up

- `HybridDiscoverySystem._discover_with_retry()` now emits a typed PhysicsAware fallback record for disabled, not-triggered, attempted, fit-failed, candidate-rejected, successful, and selected states. Exception details are retained, including failures after a fit but before candidate promotion.
- A timed-out symbolic retry is retained as an explicit `timed_out` result signal even when an earlier candidate is returned.
- The Core-15 adapter validates the outer-test predictor output for row alignment and finiteness, records `predictor_valid`, and projects timeout, predictor, and fallback failure evidence into `protocol_events.fallbacks.failure_evidence`.
- The selected route and candidate ID are retained, with a SHA-256 identity for the exact selected expression. The identity is an expression fingerprint, not proof of semantic equivalence.
- Offline regression tests cover the disabled branch and an injected PhysicsAware exception. These tests are synthetic contract tests, not benchmark evidence.

## Remaining execution blockers

1. Verify candidate-selection fallback outcomes and route identity against the final selected predictor across all live and failure branches.
2. Complete the protocol's cache, provider retry, prompt/configuration freeze, and dry-run gates.
3. Run targeted tests and the pinned Python 3.12 suite; obtain review and explicit authorization before any live LLM/Core-15 dispatch.

## Execution boundary

No benchmark, provider call, or live Core-15 experiment was run or authorized by this change. Historical results remain unchanged. Passing serializer tests is not evidence that all engine-level failure paths have been exercised.
