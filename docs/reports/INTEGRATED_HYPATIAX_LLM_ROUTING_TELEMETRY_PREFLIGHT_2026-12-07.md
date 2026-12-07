# Integrated LLM-routing telemetry preflight audit

**Protocol:** `integrated_hypatiax_core15_v0.1`  
**Audit date:** 2026-12-07  
**Audited base:** `master` after PR #570 and PR #571  
**Status:** implementation preflight incomplete; benchmark dispatch remains blocked

## Scope

This is a source-level audit of the merged integrated HypatiaX path. It does not execute tests, call the provider, dispatch benchmark jobs, or modify historical results.

## Verified in source

- `HybridDiscoverySystem.discover()` returns the training-only `discovery_report` on both normal and top-level error paths.
- The report includes candidate records, candidate source counts, candidate-envelope ingestion audit, Pareto candidate IDs, selected candidate ID, and selection status/provenance.
- Candidate records retain source, candidate ID, eligibility, rejection reasons, and validation evidence.
- The engine returns `llm_attempted`, `llm_called`, `llm_proposal_generated`, `llm_response_replayed`, requested/sent temperature, and per-attempt telemetry.
- PR #571 adds provider request count and token usage fields, and the benchmark adapter aggregates these into per-case records.
- The benchmark adapter currently persists `routing_reason`, LLM attempt fields, token aggregates, candidate validation for the compatibility result, and the final expression.

## Gaps against protocol §3 and §6

1. **Discovery report is not persisted in the per-case ablation row.** The engine returns it, but the `hypatia` row builder does not include the complete report. This drops selected candidate ID, Pareto/source coverage, candidate-level validation outcomes, and rejection reasons from the case artifact.
2. **Proposal lifecycle is only partially observable in the case row.** Attempted/called/generated/replayed are present, but separate requested, returned, parsed, accepted-for-consideration, and rejected event counts/reasons are not normalized into a stable case-level event object.
3. **Routing is incomplete in the case row.** `routing_reason` is retained, but selected route, selected candidate ID, and route-specific evidence are not surfaced as explicit fields.
4. **Fallback semantics are not normalized.** The engine has candidate-selection fallback and an optional PhysicsAware fallback path; the Core-15 adapter disables PhysicsAware fallback. The case row does not persist a typed fallback event/outcome contract that distinguishes these paths.
5. **Failure-path completeness needs dedicated tests.** Existing provenance tests cover missing credentials, provider failure, empty/invalid candidates, cache replay, non-finite inputs, and adapter provenance. The protocol's broader routing/fallback cases (candidate rejection, timeout, invalid predictor output, fallback failure) still need explicit case-level assertions.
6. **Unknown must remain unknown.** The implementation should not infer proposal parse/acceptance or fallback success from a generated flag, a successful overall fit, or the selected expression. Unobservable events must be serialized as null with a reason, not false/zero.

## Required implementation before preregistration

- Add a pure serializer that converts the engine result and discovery report into a versioned `protocol_events` object.
- Persist the complete discovery report (or a stable, lossless audit projection) in each `hypatia` and `hypatia_nollm` case row.
- Derive selected candidate ID/source from the report's selected candidate record; preserve explicit unknowns.
- Record candidate-selection fallback separately from PhysicsAware fallback, including trigger, type, success/failure, and source.
- Add unit tests for serializer behavior and the protocol's failure-injection matrix.
- Extend the artifact contract to reject missing required event fields while allowing explicitly unknown values where instrumentation cannot establish an event.
- Run targeted tests and the full pinned Python 3.12 suite before merging.

## Execution boundary

No live LLM benchmark or Core-15 run is authorized by this audit. Do not change the historical five-seed result set, and do not relabel the earlier Hybrid v50_2 no-proposal results as integrated HypatiaX evidence.
