# Query-aware pilot runtime gates

This change adds two reusable runtime controls; it does not create the pilot
cohort, run a model, or authorize provider calls.

## Cross-run aggregate budget

Set the following variables for every pilot worker:

- `LLM_BUDGET_BACKEND=github_git_ref`
- `LLM_BUDGET_GITHUB_REPOSITORY=owner/repository`
- `LLM_BUDGET_GITHUB_BRANCH=pilot-budget-ledger`
- `LLM_BUDGET_GITHUB_TOKEN` to a short-lived GitHub token with Contents: write
- `LLM_BUDGET_SCOPE_KEY` to the frozen pilot ID
- `LLM_BUDGET_USD` to the per-job cap
- `LLM_BUDGET_AGGREGATE_USD` to the pilot-wide aggregate cap

Provision the ledger branch once before execution (an empty orphan branch is
sufficient). Keep it separate from `master`. Every provider request first
commits a reservation based on the configured preflight estimate to `.pilot-budget-<scope>.jsonl` on that branch.
Git's non-fast-forward ref update is the compare-and-swap: concurrent writers
that race on the same parent must refetch and retry. The provider request is
not dispatched unless the reservation commit succeeds. Ledger/API errors fail
closed. Reservations are append-only and never refunded, including successful
calls that use fewer tokens than reserved; this deliberately trades budget
utilization for protection against uncertain transport failures and races.

This mechanism is cross-run only when all jobs use the same repository, branch,
scope key, and aggregate cap, and the token can update that branch. Do not use a
per-run scope key. The branch is an accounting ledger, not an experiment-data
branch. Configure repository Actions permissions so the token is available
only to the trusted workflow; do not expose it to untrusted pull-request code.

The GitHub ref is the serialization point. This is not an external billing
meter. The input estimate is `ceil(message_characters / 2)`; the output
estimate assumes the full configured `max_tokens`. Character-based token
estimation is a heuristic, not a guaranteed upper bound. The cap bounds the sum
of recorded reservations, not invoice-exact provider spend. Review model-specific
tokenization/pricing and retain a safety margin before any paid pilot.

## Runtime query-target sealing

`hypatiax.experiments.pilot_runtime.run_matched_arms` passes each arm fresh,
read-only copies of training arrays and unlabeled query coordinates. No arm
callback receives query targets. All three predictions must be finite and
complete, then the caller's `freeze_predictions` callback must durably persist
the prediction bundle and acknowledge it. Only after that acknowledgement is
the sealed query-target array passed to the scoring callback.

Tests cover arm-input shape/read-only flags, ordering of P/N/H prediction,
freeze-before-score, and fail-closed behavior when persistence fails. This is
an API boundary and deterministic harness, not a sandbox against malicious
Python code that deliberately reads process globals or external files. A real
pilot runner must keep target loading in the coordinator and must not close
over query labels in arm callbacks or prompt builders.

## Tests

```bash
python -m pytest -q hypatiax/experiments/tests/test_github_ref_budget_ledger.py hypatiax/experiments/tests/test_pilot_runtime_sealing.py hypatiax/experiments/tests/test_llm_call_budget.py hypatiax/experiments/tests/test_llm_budget_limit.py
```

No experiment dispatch, PySR search, provider request, or paid computation is
performed by these modules or tests.
