# Historical Exp1 seed-42 provenance disambiguation

**Audit date:** 2026-12-05  
**Scope:** read-only provenance investigation. No experiment was executed and no historical result was changed.

## Question

Can the five-seed `exp1-provenance` workflow be used to close the missing run/source linkage for the historical feature-directed `exp1` seed-42 reference?

## Finding: no — the candidate run is positively identified as a different protocol

The repository's provenance inventory defines historical `exp1` as a single-seed (42), feature-directed 40/60 reference and explicitly leaves its workflow ID, source revision, runner, and hashes unresolved.

The candidate provenance workflow is fully identifiable, but it does not match that protocol:

| Field | Historical `exp1` target | Candidate `exp1-provenance` run |
|---|---|---|
| Seed scope | Seed 42 only | Seeds 42, 99, 123, 777, 2024 |
| Split | Feature-directed 40/60 | Random permutation 80/20 |
| Workflow | Unknown | Run `45696410523`, attempt 1 |
| Source commit | Unknown | `270bc69cccabf01f173ff314bde15ae7aa0ad198` |
| Runner | Unknown | `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py` |
| Runner SHA-256 | Unknown | `245f0f5647f9e725d8a5372b49a4dd0ca50d826dabe6dd49b02f4717c73fbdc3` |
| Protocol config SHA-256 | Unknown | `f69d2a8f3b31a64ec3ffa702a35c91599fe5a4eb52d1e4355398a0aaa56edb0d` |
| Repro config SHA-256 | Unknown | `79a855260e7b7a4452cb0f6c3022de5cc45d01b92d2048b738ede3ba79153a2e` |

The candidate run's own per-seed manifests identify experiment ID `exp1-provenance`, all five seeds, 74 cases per seed, and result-file SHA-256 values. The workflow's seed-42 manifest reports result SHA-256 `0ebacc4218505bd1dc4e45837ad9e57931628f2d8722d52896f2f2810c422765`.

The source file at the candidate commit was inspected directly. Its outer splitter is `_random_split_80_20`: it uses a seeded NumPy permutation and holds out `ceil(0.2*n)` rows. It is not the feature-directed 40/60 implementation required by the historical target.

The workflow configuration also describes `exp1-provenance` as an independent five-seed experiment. The fact that seed 42 is included, that all 74 case names recur, or that the run is described in comments as related to Exp1 does not establish raw-result identity. This candidate must not be assigned to historical `exp1`.

## Workflow evidence

Run [45696410523](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/45696410523) has:
- five successful worker jobs (one per seed);
- a successful five-seed aggregation job;
- five retained worker artifacts and one aggregate artifact;
- head commit `270bc69cccabf01f173ff314bde15ae7aa0ad198`.

The artifact ZIP digests are archive-level SHA-256 values and are not interchangeable with the per-result-file SHA-256 recorded inside each seed manifest.

## What remains necessary to close historical `exp1`

The exact historical artifact must be located independently. Closure requires all of the following:

1. Locate the original seed-42 raw result file (not a reconstructed CSV row or a later five-seed aggregate).
2. Recover its producing workflow run ID and attempt from workflow metadata or the original artifact record.
3. Match the raw file's byte-level SHA-256 to a manifest or downloadable workflow artifact entry.
4. Identify the exact source commit and runner file for that run.
5. Verify that the source at that commit implements the feature-directed 40/60 split used by the historical collection.
6. Match the 74 case IDs and relevant result fields against the pinned historical reference; case-name overlap alone is insufficient.
7. Record protocol/config and dataset hashes, or explicitly preserve them as unknown if the original run did not capture them.

Potential search targets include historical workflow-dispatch records for experiment ID `exp1`, older raw-result filenames in repository history, and workflow artifacts whose inner result SHA-256 matches the pinned seed-42 artifact. Do not substitute the unrelated `exp1-provenance` run.

## Disposition

**Historical Exp1 provenance remains unresolved.** This audit narrows the search by positively ruling out workflow `45696410523` as the source of the feature-directed 40/60 historical result. It does not fabricate a replacement run ID or source revision.

No code, benchmark outputs, metrics, or archived files were modified. No training, LLM calls, workflow dispatches, or reruns were performed.
