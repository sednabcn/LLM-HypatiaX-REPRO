# Exp1 provenance matrix (2026-11-29)

This is a working evidence-to-provenance matrix. Unknown means not established from the linked artifact; it does not mean absent. No historical result is modified.

| Collection | Seeds / units | Split | Workflow/run | Source revision | Script / SHA-256 | Config/data identity | Status |
|---|---|---|---|---|---|---|---|
| `exp1` | seed 42; 74 DeFi cases | Feature-directed 40/60 (audit designation) | Exact run unresolved | Unresolved | Unresolved | Unresolved | Historical single-seed reference |
| `exp1_4060_seeds` | 42, 99, 123, 777, 2024; 370 records | Random 40/60 | Exact workflow unresolved; per-seed logs committed | Unresolved | `hypatiax_defi_benchmark_v3c_4060.py`; SHA unresolved | Split disclosure records outer-loop seeded permutation, reused across cases with matching row counts; data/config hashes unresolved | Descriptive; raw recompute required |
| `exp1_pca` | 42; 74 cases | PCA-directed 40/60 | Exact run unresolved | Unresolved | Unresolved | Unresolved | Stale 2026-09-19 summary only (51/74); do not conflate with five-seed collection |
| `exp1b_pca` | 5 seeds; 370 records, 365 finite hybrid scores | PCA-directed 40/60 | Exact workflow unresolved | Unresolved | `hypatiax_defi_benchmark_pca.py`; SHA unresolved | Outer-loop PCA-directed split, fresh run; data/config hashes unresolved | Descriptive five-seed set |
| `exp1b` | 5 seeds; one equation family | Not established by sweep JSON | Exact run unresolved | Unresolved | Unresolved | Equation/data/config linkage incomplete | Exploratory |
| `exp1_seeds` | Unresolved | Unresolved | Unresolved | Unresolved | Unresolved | Unresolved | No canonical exact-name collection found |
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
4. Resolve whether `exp1_seeds` is a collection alias, superseded label, or genuinely unavailable.
5. Record the exact Core-15 benchmark script path and any data identity/hash not included in the gathered manifest.

## Evidence-handling rules

- Preserve historical outputs and stale summaries. Any corrected metric summary must be a new, versioned artifact.
- Never infer source revision or run identity from a filename, folder name, or neighboring workflow.
- Keep feature-directed, random, and PCA-directed split conditions separate.
- A provenance manifest establishes run/configuration identity, not scientific validity.
- A completed workflow establishes artifact completion, not symbolic equivalence or superiority.
