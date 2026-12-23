# Deferred CI relocation work — handoff

Status: intentionally deferred; this branch preserves the plan without changing the active runner or experiment code.

## Decision

Do not perform the broad Python/workflow relocation in the active repository at this stage. The relocation script and report supplied in the review ZIP are planning material only. Any eventual relocation is intended for a separate, newly created repository, not as a migration of the current production repository.

## Review findings to retain

1. The current `run_all.sh` is the execution contract and must be inspected before any future pipeline modification.
2. A results-root guard can be bypassed if legacy-mode logic later overwrites `RESULTS_DIR`. Any future policy must validate the final effective path after all overrides.
3. The workflow references `github.event.inputs.results_dir` although the uploaded workflow copy does not declare a matching top-level dispatch input. Do not assume these expressions alone enforce the policy.
4. The relocation proposal does not establish that all Python result writers, checkpoint/aggregation/collection/restore paths, and dynamically constructed paths are covered.
5. Every proposed destination must be verified to exist; import/package assumptions and pytest fixtures must be checked before moving modules or tests.
6. Embedded Python in `run_all.sh` remains to be classified; reusable implementation belongs in approved Python directories, while shell orchestration remains in the shell runner.
7. Preserve historical result/checkpoint data and source provenance. Do not blindly move or rewrite historical artifact paths.

## Intended future boundaries

- Current repository remains the reference implementation.
- A separate new repository is the eventual relocation target.
- Intended Python implementation locations: `.github/scripts/` and `hypatiax/experiments/benchmarks/`.
- Intended results root: `hypatiax/data/results/`.
- No experiment workers are to be dispatched as part of this deferred infrastructure work.

## Resume conditions

Resume only as a separately scoped project after the current HybridDiscoverySystem v50.2 work has progressed. Before any migration, inventory every writer and reader of result/checkpoint paths, validate all target files and imports, and prepare a reversible migration plan. This document does not authorize running the relocation script or changing the active pipeline.
