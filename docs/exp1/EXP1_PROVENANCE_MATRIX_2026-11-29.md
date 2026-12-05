# Exp1 provenance matrix (2026-11-29)

This is a working evidence-to-provenance matrix. Unknown means not established from the linked artifact; it does not mean absent. No historical result is modified.

| Collection | Seeds / units | Split | Workflow/run | Source revision | Script / SHA-256 | Config/data identity | Status |
|---|---|---|---|---|---|---|---|
| `exp1` | seed 42; 74 DeFi cases | Feature-directed 40/60 (audit designation) | Exact run unresolved | Unresolved | Unresolved | Unresolved | Historical single-seed reference |
| `exp1_4060_seeds` | 42, 99, 123, 777, 2024; 370 records | Random 40/60 | Original benchmark run #354 / `46021448210`; 5/5 workers and aggregate succeeded; retrospective audit #33 / `47418635008` | `0aff07d03c7332b2451cdc3eb51718bc91d8d27f` | `hypatiax_defi_benchmark_v3c_4060.py`; Git blob `6299705f855686d295f27c09a3186936d67a478a`; runner SHA-256 unknown | Seeded random 40/60; Python 3.12.16 / Julia 1.11.9; workflow/helper/validator and requirements Git blobs pinned; dataset/config hashes unresolved; exact per-seed run-output blobs pinned in closure report | Original run/source/output commits linked. Current canonical JSON blobs differ from run-output blobs; reconcile lineage before byte-identity claims |
| `exp1_8020_seeds` | 42, 99, 123, 777, 2024; 370 records | Random 80/20 (v3c native) | Exact workflow/run unresolved; `run_all.sh` step and dedicated CI matrix documented | Unresolved | `hypatiax_defi_benchmark_v3c.py`; Git blob `93f1062…`; SHA-256 unresolved | Per-seed isolated scratch, force-fresh; `NUMERICAL_ONLY=true` passed; data/config hashes unresolved | Descriptive; summary has 369 finite hybrid R² and 0/369 ≥ .999999; raw recompute required |
| `exp1_pca` | 42; 74 cases | PCA-directed 40/60 | Exact run unresolved | Unresolved | Unresolved | Unresolved | Stale 2026-09-19 summary only (51/74); do not conflate with five-seed collection |
| `exp1b_pca` | 5 seeds; 370 records, 365 finite hybrid scores | PCA-directed 40/60 | Exact workflow unresolved | Unresolved | `hypatiax_defi_benchmark_pca.py`; SHA unresolved | Outer-loop PCA-directed split, fresh run; data/config hashes unresolved | Descriptive five-seed set |
| `exp1_pca_8020_seeds` (reported label `exp_pca_8929_seeds`, alias unconfirmed) | Five seeds; 370 records expected/committed | PCA-directed 80/20 (`pca_80_20_pc1`) | Run #387 / `46292067701`, attempt 1 | `19cc7e24d4f0eef17927a8a9ee17dba20b8f321e` | `hypatiax_defi_benchmark_pca_8020.py`; Git blob `1e8dbb5…`; SHA-256 unresolved | Transductive raw-X PC1; target-free; lowest 80% train/highest 20% test; Julia-enabled workflow; data/config hashes unresolved | Five per-seed files and worker artifacts verified; aggregate manifest/summary/disclosure pending; stale nested 40/60 metadata label must be flagged |
| `exp1b` | 5 seeds; one equation family | Not established by sweep JSON | Exact run unresolved | Unresolved | Unresolved | Equation/data/config linkage incomplete | Exploratory |
| `exp1_seeds` | — | — | — | — | — | — | Retired/removed per user report; retained here only as a historical label |
| `exp1_ablation_seeds` | 5 seeds x 15 families x 3 arms = 225 arm-case-seed attempts | Core-15 protocol; split details not captured in this inventory | Parent 46172874606; workers listed below | `a0a437d7708bbcb61cfbafb8bc772bebc72b74c9` (all seeds) | SHA-256 `2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e` (all seeds) | baseline; engine 5.4; populations 30; 1000 iterations; Claude Sonnet 4.6; clean worktrees; data hash unresolved | Manifest complete; cross-seed problems empty |

## Verified Core-15 seed provenance

| Seed | Worker workflow | Source revision | Benchmark SHA-256 | Profile |
|---:|---:|---|---|---|
| 42 | 46172892200 | `a0a437d7708bbcb61cfbafb8bc772bebc72b74c9` | `2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e` | baseline |
| 99 | 46172894417 | same | same | baseline |
| 123 | 46172896519 | same | same | baseline |
| 777 | 46172898559 | same | same | baseline |
| 2024 | 46172900582 | same | same | baseline |

Parent gather workflow: [46172874606](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46172874606). Authoritative manifest: [exp1_ablation_seeds_manifest.json](../../hypatiax/data/results/ablation/exp1_ablation_seeds/exp1_ablation_seeds_manifest.json).

## Separate provenance run — do not cross-assign

The `exp1-provenance` collection has five seed manifests tied to workflow `45696410523`, commit `270bc69cccabf01f173ff314bde15ae7aa0ad198`, script `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py`, script SHA-256 `245f0f5647f9e725d8a5372b49a4dd0ca50d826dabe6dd49b02f4717c73fbdc3`, protocol config SHA-256 `f69d2a8f3b31a64ec3ffa702a35c91599fe5a4eb52d1e4355398a0aaa56edb0d`, and reproducibility config SHA-256 `79a855260e7b7a4452cb0f6c3022de5cc45d01b92d2048b738ede3ba79153a2e`. These manifests record 74 cases per seed and a passed provenance workflow. The current inventory does not establish that this collection is the same artifact as `exp1_4060_seeds`, `exp1b_pca`, or the seed-42 feature-directed `exp1` artifact. Keep it separate until artifact hashes and run outputs are matched.

## Provenance gaps blocking a complete WP1 pass

1. Recover exact workflow/run IDs and source revisions for `exp1_4060_seeds`, `exp1_pca`, `exp1b_pca`, and `exp1b`.
2. Recover benchmark script hashes and data/config hashes for those same collections.
3. Establish the exact seed-42 `exp1` raw result path and link it to a provenance record.
4. `exp1_seeds` is reported removed by the user; retain the retired label for historical traceability, but do not treat it as active.
5. Record the exact Core-15 benchmark script path and any data identity/hash not included in the gathered manifest.
6. For PCA 80/20, confirm the reported label `exp_pca_8929_seeds` against the workflow's canonical ID `exp1_pca_8020_seeds`, then recover the actual run and outputs.
7. Compare the separate PCA 80/20 script and Julia-enabled runtime against the random v3c runner before claiming a controlled split-only contrast.

## Evidence-handling rules

- Preserve historical outputs and stale summaries. Any corrected metric summary must be a new, versioned artifact.
- Never infer source revision or run identity from a filename, folder name, or neighboring workflow.
- Keep feature-directed, random, and PCA-directed split conditions separate.
- A provenance manifest establishes run/configuration identity, not scientific validity.
- A completed workflow establishes artifact completion, not symbolic equivalence or superiority.

## Runner-level characterization of the two 80/20 DeFi conditions

### Random 80/20 — `exp1_8020_seeds`

- `run_all.sh` includes an explicit `exp1_8020_seeds` step, delegated to `scripts/ci/run_exp1_8020_seeds.sh`.
- The helper invokes `hypatiax_defi_benchmark_v3c.py` once per seed (42, 99, 123, 777, 2024), sets the seed in `PYSR_SEED`, `EXPERIMENT_SEED`, `NN_SEED`, and `DEFI_SEEDS`, and runs each seed in a separate scratch directory with fresh output. It validates the single result JSON before copying it into `defi_random_8020/`.
- The CI workflow also defines this as a dedicated five-seed matrix protocol and marks it `NEEDS_JULIA=false`.
- The committed summary/disclosure identify the native v3c outer random 80/20 split, 370 validated records, 369 finite hybrid test R² values and zero threshold passes at 0.999999. This is not symbolic recovery.

### PCA-directed 80/20 — canonical workflow ID `exp1_pca_8020_seeds`

- The workflow dispatch maps this ID to `hypatiax_defi_benchmark_pca_8020.py`, output directory `comparison_results/noise-noiseless/noiseless/defi_pca_8020/`, and the `exp1_pca_seeds` generic worker path (one worker per seed). Default seeds are 42, 99, 123, 777, 2024.
- The runner defines `pca_80_20_pc1`: fit one-component PCA on raw, unstandardized feature rows, use a stable oriented-PC1 ordering, train on the lowest 80%, test on the highest 20%. PCA sees all X rows only to define the boundary (transductive); y is not used to construct the split; model inputs remain original features.
- Unlike random 80/20, the workflow marks this runner `NEEDS_JULIA=true`. The workflow worker also passes `NUMERICAL_ONLY=true` and forces fresh scratch output. `run_all.sh` does not include this PCA 80/20 step; it is configured as a manual workflow dispatch.
- The code calls this experiment `exp1_pca_8020_seeds`; the label `exp_pca_8929_seeds` appears in the paper-section map but not in repository code search. Treat their identity as unresolved until the output manifest/path or dispatch record ties them together.
- No committed PCA 80/20 summary, split disclosure or per-seed result files were located in the default-branch search. The script defines expected filenames, but source code alone does not establish that the run completed.

### Comparability implications

The two 80/20 conditions share the nominal 80/20 fraction and five-seed set, but they are not yet certified as a split-only contrast. They use separate benchmark files; the PCA workflow requests a Julia/PySR-capable environment while random 80/20 does not; the PCA split is transductive and feature-ordered whereas random is seeded permutation. Verify source-level implementation parity, data/task identity, package versions, clean flags, and per-record split/seed stamps before inferential comparison. `NUMERICAL_ONLY=true` is passed by both relevant runner paths, but repository code search did not identify a Python-side reader; do not assign it an effect without further verification.
