# Integrated LLM-routing telemetry preflight audit

**Protocol:** `integrated_hypatiax_core15_v0.1`  
**Audit date:** 2026-12-07  
**Status:** follow-up audit after PRs #573–#574; benchmark dispatch remains blocked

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

## Remaining execution blockers

1. Instrument the engine's PhysicsAware branch to emit explicit attempted/succeeded/failed telemetry for actual execution, including exception paths. The current adapter disables this branch, so the primary experiment does not exercise it.
2. Wire typed timeout and predictor-validity evidence from the actual runner/engine failure paths into the per-case result before claiming end-to-end failure-injection coverage.
3. Verify candidate-selection fallback outcomes and route identity against the final selected predictor, not merely candidate provenance.
4. Complete the protocol's cache, provider retry, prompt/configuration freeze, and dry-run gates.
5. Run targeted tests and the pinned Python 3.12 suite; obtain review and explicit authorization before any live LLM/Core-15 dispatch.

## Execution boundary

No benchmark, provider call, or live Core-15 experiment was run or authorized by this change. Historical results remain unchanged. Passing serializer tests is not evidence that all engine-level failure paths have been exercised.
