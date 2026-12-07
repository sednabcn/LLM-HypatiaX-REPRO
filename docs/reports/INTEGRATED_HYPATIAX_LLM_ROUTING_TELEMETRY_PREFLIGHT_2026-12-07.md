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

## Selected predictor identity in protocol events

The routing projection now carries the selected expression's SHA-256 fingerprint alongside the selected route, candidate ID, and candidate source. When the selected candidate record exposes its own predictor_identity, that value is preserved separately and the validator checks that both fingerprints are valid lowercase SHA-256 values and agree. Missing identity remains explicitly unknown for older or incomplete engine records; the validator does not manufacture a fingerprint from a candidate label. Offline tests cover matching identities, malformed fingerprints, and candidate/selected-predictor mismatch.

The fingerprint is an expression identity, not a proof that two expressions are semantically equivalent or that a model build is immutable. The benchmark adapter continues to preserve the raw discovery report and result-row identity independently of this event projection.

## Selected-route failure semantics

The protocol serializer no longer promotes the engine's broad `strategy` or `generation_path` labels into `routing.selected_route`. Those fields describe an attempted execution path and can remain populated on an unsuccessful discovery even when no candidate was selected. The selected route now comes only from explicit `selected_route` telemetry or, when a report identifies the selected candidate, that candidate's route/source. Offline regression coverage checks both the failure-without-selection case and explicit selected-route preservation.

## Candidate-selection engine/adapter failure evidence added in this follow-up

The engine now emits a versioned `candidate_selection_engine_v1` telemetry record on successful and unsuccessful discovery paths. It records attempt/candidate/rejection counts, provider-unavailable evidence, whether the explicit LLM-unavailable fallback status was reported, timeout state, selected candidate identity/source, and the terminal error. A failed search cannot populate selected-candidate fields.

The Core-15 discovery wrapper carries this telemetry through success and failure results. The benchmark adapter persists it on each result row and projects it into `protocol_events.fallbacks.candidate_selection.engine_telemetry`. The protocol projection can use this explicit engine status when a discovery report is absent, while route selection still requires explicit selected-route evidence or a selected-candidate record/telemetry status.

Offline failure-injection tests cover:
- successful symbolic candidate selection and adapter projection;
- a provider error followed by an explicitly reported LLM-unavailable fallback and selected symbolic candidate;
- a scientifically rejected candidate with no selected identity;
- a symbolic-search timeout with no selected route;
- an unexpected symbolic-search exception with no selected route.

These tests use mocked discovery results and synthetic provider-error evidence. They do not contact an LLM provider, invoke PySR/Julia search, run a benchmark, or constitute a live dry-run. Provider-unavailable fallback is marked used only when the discovery report explicitly carries `llm_unavailable_fallback_used`; a provider error alone is not treated as proof that a fallback candidate was selected.

## Prompt and configuration freeze

The Core-15 manifest now includes a core15_prompt_execution_v1 contract. It hashes the source for prompt construction, proposal generation, response parsing, LLM configuration defaults, and the prompt-hint flag implementation. It records effective prompt-hint/legacy flag state and non-secret model, temperature, token, and candidate defaults. Prompt text, data patterns, API keys, and other secrets are not copied into the manifest; exact rendered prompts remain represented by per-request SHA-256 values in the provider ledger.

Offline tests prove that prompt-source, effective-flag, and configuration changes alter the contract fingerprint and that legacy hint re-enablement fails closed unless explicitly authorized. This is a source/configuration identity gate, not proof that a provider alias maps to immutable model weights.

## Remaining execution blockers

1. Complete the full dry-run gate; PR #585/#586 provide source-level cache/retry and prompt/configuration identity gates.
2. Run targeted tests and the pinned Python 3.12 suite; obtain review and explicit authorization before any live LLM/Core-15 dispatch.

## Execution boundary

No benchmark, provider call, or live Core-15 experiment was run or authorized by this change. Historical results remain unchanged. Passing serializer tests is not evidence that all engine-level failure paths have been exercised.


## Provider-call ledger and retry/cache evidence

The Core-15 LLM path now records a per-proposal provider ledger:
- SHA-256 of the exact rendered prompt (prompt text and secrets are not copied into the ledger);
- configured model, fixed temperature, and requested max-token ceiling;
- source classification: live response, live provider error, replay-cache hit, or no call;
- provider request count, request-attempt flag, SDK retry ceiling, and retry-disabled flag;
- parsed candidate count before discovery-budget truncation and returned candidate count after truncation;
- token/cache usage when supplied by the provider.

The Anthropic client is constructed with max_retries=0. The shared call wrapper preserves the attempted-request record when the provider raises. A replay-cache hit is recorded with zero provider requests and cannot satisfy the live-call signal. Protocol-event validation fails closed when a row claims a live response but lacks a single provider request, prompt hash, retry-disabled evidence, or proof that the fixed temperature was sent.

Offline serializer tests cover replay/live separation, missing request evidence, and retry/temperature contract violations. They do not invoke a provider. Prompt hashes identify the exact prompt but do not freeze or certify the complete prompt template/configuration; model/dependency/configuration freeze and full dry-run gates remain outstanding.

## Core-15 reproducibility manifest and resume gate

The Core-15 checkpoint now carries a canonical `core15_reproducibility_v1` manifest and its SHA-256 digest. The manifest fingerprints:
- the requested provider model identifier and an optional explicit immutable provider build identifier;
- the source of `IntegratedLLMEngine._build_prompt` (distinct from the per-request hash of the exact rendered prompt);
- the pinned `requirements.txt` digest and installed versions of principal runtime, symbolic-search, scientific-computing, and provider SDK packages;
- Python implementation/version, platform family, and installed Julia bridge/runtime package versions;
- benchmark, hybrid engine, symbolic engine, contracts, and provider-call wrapper source hashes;
- seed, search budgets, timeout values, active arms, search profile/overrides, data-generation protocol, provider temperature, and relevant execution flags.

Resume and aggregate-only paths now fail closed when an existing checkpoint has no manifest or when its manifest differs from the current environment. The manifest is preserved in shard-local checkpoint filtering, compared during checkpoint merge, and retained by partial-overlay workflows. Legacy checkpoints are not retroactively certified; use a fresh checkpoint path for a new protocol.

**Provider identity limitation:** unless `LLM_PROVIDER_MODEL_BUILD_ID` is explicitly supplied, the manifest pins the requested model identifier only. A provider alias may resolve to a mutable backend build, so this is not a claim of immutable provider-side model weights. Per-request rendered-prompt hashes remain separately recorded by the provider ledger.

Offline tests cover deterministic manifest hashing, missing-manifest rejection, environment/configuration drift, and incomplete fingerprint inputs. This is source and synthetic-test work only: no benchmark, provider call, or live dry-run was launched.