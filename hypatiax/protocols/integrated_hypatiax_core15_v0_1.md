# Integrated HypatiaX LLM-proposal and routing experiment protocol

**Protocol ID:** `integrated_hypatiax_core15_v0.1`  
**Status:** prospective design; implementation preflight, preregistration, and execution are not yet authorized  
**Created:** 2026-12-07  
**Target repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Scope:** paired evaluation of the live `HybridDiscoverySystem` LLM-proposal path and its routing/fallback behavior on Core-15.

## 1. Motivation and claim boundary

The five-seed Core-15 comparison (Actions run [47709382247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47709382247)) evaluates the `Hybrid v50_2` adapter that invokes the v50_2 engine **without an LLM proposal step**. It is not evidence for the complete LLM-proposal-plus-routing HypatiaX architecture.

This prospective experiment closes that specific evidence gap. It evaluates the actual `HybridDiscoverySystem` path in `hypatiax/tools/symbolic/hybrid_system_v50_2.py`, using the explicit LLM-enabled configuration and recording what happened at proposal, candidate-validation, routing, and fallback stages. It does not retroactively alter or relabel any historical result.

The current repository already contains the closest matched call path in `hypatiax/experiments/benchmarks/exp1_ablation.py`: `run_condition()` routes both `hypatia` and `hypatia_nollm` through `HybridDiscoverySystem`, and toggles `use_llm` / `llm_mode` while retaining the same per-equation configuration. However, `hypatia_nollm` is opt-in via `HYPATIAX_NOLLM_ARM=1`, and the default condition list omits it. The current adapter sets `enable_physics_fallback=False`; therefore its fallback evidence concerns the engine's candidate/search selection and PySR continuation paths, **not** the optional PhysicsAware fallback. The protocol below makes that boundary explicit.

The study separates three claims:

1. **LLM proposal contribution:** whether enabling LLM guidance changes outcomes relative to the same HybridDiscoverySystem implementation with LLM guidance disabled.
2. **System-level routing value:** whether the integrated system selects a valid candidate or fallback and improves predictive/recovery outcomes without concealing failures.
3. **Operational reliability:** whether the proposal and routing path completes within declared time/cost budgets and reports truthful provenance.

A successful API call, a generated proposal, a high training score, or a successful fallback is not by itself evidence of an accurate final model. Predictive performance is not symbolic equivalence.

## 2. Scope and unit of analysis

- Benchmark: the existing 15-equation Core-15 suite, frozen by source revision and equation-registry hash.
- Repetitions: seeds `42, 99, 123, 777, 2024`.
- Primary unit for inference: equation (15 clusters); seed repeats are nested within equation.
- Paired case: equation × seed, with identical generated arrays and split indices across all eligible arms.
- Target: 75 paired equation-seed cases per arm. Every registered case remains in the denominator, including timeouts, missing proposals, abstentions, and invalid predictions.
- This is a focused architecture validation, not a claim of generalization to all scientific domains. Core-15 is not an independently sampled population of scientific laws.

Use the Core-15 task definitions and deterministic data-generation contract already used by `exp1_five_system.py`: 200 samples per equation, 5% noise, and the established 80/20 train/test partition. Freeze the exact generator and split implementation by commit and content hash before execution. The method-specific random seed must not alter the generated data. Reuse identical train, validation, in-domain test, and extrapolation arrays across arms; store their hashes and row IDs.

If the existing Core-15 generator does not expose a validation partition, add a deterministic training-only validation split before any LLM call or model selection. Do not tune on the outer test or far-extrapolation labels.

## 3. Mandatory implementation preflight

### 3.1 Current code-path findings

A source audit of the current `master` revision found:

- `exp1_ablation.py::run_condition()` handles `hypatia` and `hypatia_nollm` through the same `HybridDiscoverySystem` constructor and `discover()` call.
- `hypatia` sets `use_llm=True` only when the configured Anthropic key passes a prefix check; otherwise it fails closed. `hypatia_nollm` explicitly sets `use_llm=False` and `llm_mode='none'`.
- The no-LLM condition is opt-in: `CONDITIONS` adds it only when `HYPATIAX_NOLLM_ARM=1`.
- Both conditions use the same `llm_n_candidates` setting, temperature, discovery config, retry override, training-only search-validation metadata, and `enable_physics_fallback=False` setting.
- The observed defaults are model label `claude-sonnet-4-6`, temperature `0.25`, `HYPATIA_MAX_RETRIES=3`, and three LLM candidates. Provider-side retry behavior still requires verification.
- The engine records per-attempt provenance fields including `llm_attempted`, `llm_called`, `llm_proposal_generated`, `llm_response_replayed`, temperature requested/sent, errors, and candidate source. It also maintains `llm_guided` / `llm_skipped` counters and candidate-gate metadata. These fields must be surfaced into immutable per-case artifacts rather than inferred from aggregate logs.
- PhysicsAware fallback is disabled in this adapter. The primary study therefore evaluates LLM-guided search, candidate validation/selection, PySR continuation, and the engine's candidate-selection fallback; it does not evaluate the optional PhysicsAware fallback.

No benchmark dispatch is permitted until all items below are completed and reviewed.

1. **Call-path audit.** Trace the exact constructor and `discover()` call used by the benchmark adapter. Prove that the LLM-enabled arm sets `use_llm=True` (or the equivalent explicit mode) and that the disabled arm changes only that intervention. Record the exact engine class, version, config, and source hashes.
2. **Proposal telemetry.** Add or verify structured fields for proposal requested, attempted, returned, parsed, accepted for consideration, rejected, and reason. A configured API key or requested mode must never be reported as a completed LLM call.
3. **Routing telemetry.** Add or verify the selected route for every case, the candidate IDs considered, validation scores, thresholds, trust-gate decision, route reason, and selected predictor identity. Distinguish proposal-guided PySR search, PySR-only search, physics/analytic route, local fallback, abstention, and hard failure wherever those are actual code paths.
4. **Fallback semantics.** Trace each fallback branch to its implementation and label its prediction source. Verify that fallback predictions are generated without access to outer-test labels. A fallback must not turn a failed proposal into an overall success without retaining the proposal failure event.
5. **Metric integrity.** Score saved row-aligned predictions with the canonical scorer; validate shape and finiteness before computing metrics. Keep training, validation, in-domain test, and each extrapolation region separate.
6. **Cache audit.** Disable proposal/result caches for the primary live-LLM condition, or prove that every cache hit has a verifiable original provider/model/prompt provenance and report it as a cache hit rather than a live call. The primary analysis must not mix unknown-origin replay with live calls.
7. **Failure injection.** Unit-test no key, provider error, empty response, malformed formula, candidate rejection, timeout, invalid predictor output, and fallback failure. Each must produce a typed status and preserve the original failure reason.
8. **No bypass.** Confirm clean-run settings disable hardcoded outputs and prompt hints. Fail closed if provenance is unknown, the provider was bypassed, or a local deterministic response masquerades as an LLM result.

The preflight output must be a committed audit report and tests. If any telemetry cannot be observed from the current engine without invasive or scientifically confounding changes, instrument it before preregistration; do not infer it from log prose.

## 4. Experimental arms

All arms use the same HybridDiscoverySystem version, PySR search budget, feature preprocessing, candidate validator, thresholds, timeout policy, and scoring code wherever possible. The only intended intervention between Arms B and C is LLM guidance.

| Arm | Definition | Purpose |
|---|---|---|
| A — PySR reference | Standalone PySR using the frozen operator/search configuration and same data. | External non-LLM symbolic baseline. |
| B — `hypatia_nollm` | Existing `run_condition()` path with explicit `use_llm=False`, `llm_mode='none'`; requires enabling `HYPATIAX_NOLLM_ARM=1`. | Matched no-LLM control through the same HybridDiscoverySystem wrapper. |
| C — `hypatia` | Existing `run_condition()` path with explicit `use_llm=True`, `llm_mode='hybrid'`, live Anthropic provider; same search/validation settings as B. | Target LLM-proposal-plus-candidate-selection system. |

Arm B versus C is the primary causal contrast. Arm A is contextual and must not replace the matched control if its code path differs. If implementation inspection shows that B and C do not share the same routing and fallback code, revise the arm map before preregistration rather than claiming a one-factor intervention.

Do not add an LLM-only arm to the primary design unless it can be implemented without changing the task information or evaluation contract. A proposal-only diagnostic may be reported separately and must not be compared as though it were the deployed hybrid system.

## 5. LLM and search configuration freeze

Before any model call, record and freeze:

- provider, exact model identifier and API/version where available;
- prompt template and system/user message hashes, including variable substitution policy;
- temperature, top-p, maximum output tokens, stop conditions, and response schema;
- maximum proposal attempts per case and retry/backoff schedule;
- whether one proposal or multiple proposals are permitted;
- PySR version, Julia version, operator set, complexity constraints, iteration/population settings, and per-case search budget;
- candidate acceptance thresholds and tie-breaking order;
- timeout limits at provider, method, and whole-job levels;
- cache policy, retry policy, concurrency, and rate-limit behavior;
- dependency lockfile hash, Python version, OS/runner image, and relevant hardware;
- API usage accounting fields needed to estimate tokens and cost.

The current Core-15 adapter defaults to `HYPATIA_MAX_RETRIES=3`, requests `llm_n_candidates=3`, fixes `LLM_TEMPERATURE=0.25`, and defaults `LLM_MODEL=claude-sonnet-4-6`. These are observed defaults, not yet a complete provider freeze. The preregistered cap must be **at most three engine search attempts per equation-seed case**, with every provider request/retry counted and no hidden SDK retries. Record the actual number of provider requests and candidates returned per attempt; do not assume three candidates means three API calls or one call per case. If implementation cannot expose actual attempts, change it before execution. Any change to this cap requires a protocol revision before execution.

The current Core-15 adapter derives the LLM arm from an `ANTHROPIC_API_KEY` value beginning with `sk-`; this prefix check is not proof that a request reached the provider. Record actual provider-call provenance from the engine's `llm_attempted`, `llm_called`, `llm_proposal_generated`, `llm_response_replayed`, error, and requested/sent-temperature fields. The provider may be nondeterministic. Record request/response metadata and exact returned content under access controls appropriate for secrets; never store API keys. Seeds control local sampling and search only; they do not imply deterministic LLM output.

## 6. Outcomes and event accounting

### 6.1 Primary outcome

Primary system outcome: **successful outer-test prediction coverage**, defined as the proportion of all 75 registered equation-seed cases for which the arm produces a finite, row-aligned prediction vector for the full in-domain test set within the declared budget.

The paired primary contrast is C minus B in coverage, aggregated first within each equation and then across the 15 equation clusters. Report absolute percentage-point difference and a 95% equation-cluster bootstrap interval. A failure, timeout, abstention, missing predictor, wrong-length output, or non-finite prediction is not a success.

### 6.2 Key predictive and symbolic outcomes

Report, without combining into an undocumented score:

- canonical held-out test R² and RMSE/MAE, conditional on valid predictions, with success denominator beside every summary;
- far-extrapolation RMSE normalized by training RMSE, plus the raw numerator/denominator and finite-case count;
- formula validity and source-backed symbolic equivalence adjudication, with statuses `equivalent`, `domain_equivalent`, `not_equivalent`, `ambiguous`, and `unassessable`;
- candidate acceptance/rejection rate and reasons;
- proposal generation and parse success rates;
- final selected-route frequencies and route-conditional outcomes;
- fallback activation, fallback success, fallback predictive score, and fallback failure rate;
- abstention, hard-failure, timeout, and invalid-prediction rates;
- end-to-end latency, provider latency, PySR/search latency, tokens, and estimated provider cost.

Formula adjudication must be performed against the frozen target and assumptions by a scorer or reviewer blinded to arm identity where feasible. Training fit alone cannot establish equivalence.

### 6.3 Required proposal and routing event counters

For every equation-seed-arm case, persist integer counters and event records for:

- `proposal_requested`, `proposal_attempted`, `proposal_returned`, `proposal_parse_success`;
- `proposal_rejected` and structured rejection reason;
- `candidate_count_generated`, `candidate_count_validated`, `candidate_count_accepted`;
- `route_selected`, `route_reason`, `selected_candidate_id`;
- `fallback_triggered`, `fallback_type`, `fallback_success`; distinguish candidate-selection fallback from the optional PhysicsAware fallback;
- `abstained`, `timed_out`, `hard_failed`.

A count is zero only when the instrumentation establishes that the event did not occur. Unknown telemetry is `null` with an explicit reason, never silently converted to zero. Distinguish proposal generation from proposal use, and fallback activation from fallback success.

## 7. Failure taxonomy and denominator policy

Each case receives exactly one terminal status, plus any number of stage events:

- `success_primary_route`
- `success_fallback_route`
- `success_but_proposal_failed`
- `proposal_unavailable_no_fallback`
- `proposal_invalid`
- `candidate_rejected_all`
- `route_abstained`
- `search_failed`
- `predictor_invalid`
- `timeout`
- `provider_error`
- `protocol_or_provenance_invalid`

Terminal labels must be assigned by deterministic precedence rules in the implementation and tested. For example, a valid fallback prediction after a provider error is a fallback success **and** retains the provider-error event; it is not relabelled as a clean proposal success. A protocol/provenance-invalid case is excluded from performance claims only with explicit accounting and a sensitivity analysis that treats it as failure.

No failed case may disappear from a table because a metric is `None`, non-finite, or absent. Publish both intention-to-run denominators (all 75) and conditional metric denominators.

## 8. Statistical analysis

- The primary analysis is paired Arm C versus Arm B, with equation as the resampling/inference cluster and seed nested within equation.
- Aggregate seed repeats within equation before the primary family-level comparison; do not treat 75 rows as 75 independent equations.
- Use a predeclared 95% equation-cluster bootstrap with a fixed, published resampling seed and at least 10,000 replicates for the coverage difference. If a suitable paired exact test is preferred after feasibility review, specify it in a dated preregistration amendment before opening test results.
- Report per-equation paired differences, all 15 cluster values, and missingness. Include a failure-as-zero coverage analysis and conditional-score sensitivity analysis.
- For continuous metrics, report paired equation-level differences and cluster-bootstrap intervals; retain raw finite denominators. Heavy-tailed error summaries should emphasize medians and quantiles.
- Treat symbolic equivalence as a separate categorical endpoint; report counts and per-equation outcomes. Apply a predeclared multiplicity procedure to secondary outcomes or label them exploratory.
- No post-hoc threshold, subgroup, seed, or metric selection may be promoted to primary.

With only 15 equation clusters, uncertainty may be wide. A non-significant result is inconclusive, not proof of no effect.

## 9. Artifact and provenance contract

Persist one immutable case bundle per equation × seed × arm, including:

- protocol ID/version, run ID, source commit SHA, dirty-tree/provenance status;
- equation registry/version and equation/family IDs;
- generator, data, split, prompt, model, engine, search, and dependency hashes;
- exact train/validation/test/far row IDs and array hashes;
- all proposal attempts and responses (redacted for secrets), parse outcomes, candidate IDs and expressions;
- candidate scores, thresholds, validation outcomes, route events, selected predictor, and fallback trace;
- exact predictions aligned to row IDs for each evaluation partition;
- canonical metric outputs and scorer version;
- terminal status, stage failures, timeout, wall-clock timings, token usage, and cost;
- SHA-256 manifest for every case artifact and an aggregate manifest.

Use seed-specific and arm-specific output paths. The existing `exp1_ablation.py` seed-namespacing and checkpoint/resume behavior must be audited for all three arms before reuse; do not assume its default condition list includes the matched no-LLM arm. Never let shards or arms overwrite a shared result filename. A resume must validate protocol, commit, config, model, prompt, and data hashes before reusing a checkpoint. Preserve raw artifacts and derive summaries from them; do not edit historical result JSON in place.

## 10. Execution gates

Execution is blocked until all gates pass:

- [ ] Call-path and configuration audit completed.
- [ ] Proposal, routing, and fallback telemetry implemented and unit-tested.
- [ ] Failure-injection suite passes for all required failure modes.
- [ ] Paired-data identity and seed-specific output-path tests pass.
- [ ] Provider/model, prompt, budget, retries, and cache policy frozen.
- [ ] Equation suite and scorer hashes frozen.
- [ ] Preregistration addendum names the exact primary test and multiplicity rule.
- [ ] Cost estimate and API-secret handling reviewed.
- [ ] Dry-run validates the complete 3-arm matrix without making provider calls.
- [ ] Author approval recorded before live LLM dispatch.

A smoke test may use a synthetic fixture and mocked provider, but must not be described as benchmark evidence. The full experiment must not be dispatched by this protocol document alone.

## 11. Interpretation rules

The strongest permitted positive conclusion is that the tested, version-pinned integrated HypatiaX implementation improved the predeclared outcome on this Core-15 cohort under the recorded provider and budget conditions. It does not establish universal superiority, scientific validity for every formula, or generalization to unrelated equation families.

If C improves conditional accuracy but lowers coverage, report the tradeoff. If fallback preserves coverage while proposal failures rise, describe that as fallback resilience, not LLM proposal success. If proposals are generated but rarely selected, report proposal utility and route selection separately. If route telemetry is incomplete, no architecture-level claim is permitted.

The five-seed no-proposal Hybrid v50_2 results remain a distinct historical condition and must not be pooled with this study.

## 12. References within this repository

- [Core-15 five-seed close-out and scope caveat](../../docs/reports/EXP1_CORE15_FIVE_SEED_MANUSCRIPT_CLOSEOUT_2026-12-07.md)
- [Five-seed performance report](../../docs/EXP1_FIVE_RUN_47709382247_PERFORMANCE.md)
- [DeFi Exp2 scientific protocol](defi_exp2_scientific_protocol_v0_1.md), for the broader source, registry, data, and family-independence contract
- [Hybrid v5.4 implementation](../tools/symbolic/hybrid_system_v50_2.py)
- [Core-15 five-system adapter](../experiments/benchmarks/exp1_five_system.py), whose Hybrid v50_2 arm explicitly omits the LLM proposal step
