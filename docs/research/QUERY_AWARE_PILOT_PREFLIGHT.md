# Query-aware extrapolation pilot: no-provider preflight

**Status:** implementation preflight only. This change does not freeze the equation cohort, run PySR, dispatch a workflow, call an LLM provider, or authorize paid computation.

## What this adds

- A standard-library manifest validator for the pilot's fixed design: eight families, four per stratum, two instances per family, and three fixed seeds.
- An explicit H/N configuration parity check: the two HypatiaX arms must be identical except for \`llm_proposals_enabled\`.
- A P/H/N resource-contract check requiring the same declared PySR search budget, timeout policy, and retry policy.
- Required array hashes, row counts, sealed query-target declarations, training-only selection, fresh structure search in each inner fold, and withheld equation identity.
- A strict budget declaration requiring a shared atomic aggregate ledger, an aggregate cap no smaller than any per-job cap, and provider calls explicitly unauthorized during preflight.
- An optional offline prompt-size/cost estimator. It reads local \`.txt\` prompt fixtures only, uses a documented characters/2 token heuristic and user-supplied prices, and never contacts a provider. Its output is an estimate, not an invoice or tokenization guarantee.

## Validate a draft manifest

Create a JSON manifest following the fields and constraints enforced in \`validate_query_aware_pilot_manifest.py\`. Then run:

\`\`\`bash
python scripts/ci/validate_query_aware_pilot_manifest.py path/to/pilot_manifest.json
\`\`\`

A draft manifest may pass structural validation while reporting that novelty audits and source freezing remain incomplete. A frozen manifest additionally requires every family novelty audit to pass, a full source commit SHA, and a UTC freeze timestamp.

## Offline prompt estimate

Store representative rendered prompts as UTF-8 \`.txt\` files in a local directory. Supply current model prices explicitly:

\`\`\`bash
python scripts/ci/validate_query_aware_pilot_manifest.py path/to/pilot_manifest.json \\
  --estimate-prompts-dir path/to/prompt-fixtures \\
  --max-output-tokens 1024 \\
  --input-usd-per-million INPUT_PRICE \\
  --output-usd-per-million OUTPUT_PRICE
\`\`\`

The estimate assumes each prompt costs \`ceil(character_count / 2)\` input tokens and reserves the specified maximum output tokens per prompt. It does not model retries, cache pricing, provider-specific tokenization, or actual usage. Do not set the aggregate cap from this estimate alone without reviewing the prompt count, retry policy, model, and shared-ledger implementation.

## Deliberate non-goals / remaining gates

This PR does **not** implement a pilot runner or shared aggregate spend ledger. The existing per-run budget guard must not be mistaken for cross-workflow aggregate enforcement. Before any pilot dispatch, a separate reviewed change must connect every job to one atomic ledger keyed to the frozen pilot ID, prove refusal before provider dispatch at the cap, and test concurrent workers and uncertain provider failures.

The equation manifest remains unpopulated by design. Family selection and novelty adjudication must happen before outcomes are observed; synthetic formulas and query targets must remain sealed from model-selection code. The current validator checks declarations and hashes, not the runtime's actual data flow. Runtime leakage tests, common-array checks across arms, prediction-freeze markers, and independent metric reconstruction remain required.

## Tests

\`\`\`bash
python -m unittest discover -s tests -p 'test_query_aware_pilot_manifest.py' -v
\`\`\`

These are deterministic local contract tests. They do not establish experiment readiness or scientific validity.
