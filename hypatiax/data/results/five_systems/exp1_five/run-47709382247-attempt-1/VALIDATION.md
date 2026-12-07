# Validation report — exp1_five run 47709382247

**Disposition: VALID benchmark outputs for analysis.** The historical GitHub Actions run remains marked failed because its provenance gate classified generated worker checkpoint files as source-worktree dirt. This report records the independent validation and does not rewrite the original artifacts or historical Actions conclusion.

## Run identity

- Workflow run: [47709382247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47709382247)
- Source revision: `87d62ee8baa5381fc0feb840edd17f5e4f3f823d`
- Seeds: `42, 99, 123, 777, 2024`
- Protocol: Core-15, 15 equations, five methods, 200 samples per equation, 0.05 noise, 80/20 train/test split.

## Integrity checks performed

- All five seed bundles were downloaded from the run's uploaded artifacts.
- Each result file contains exactly 15 equation records and all five expected method records per equation (75 method records per seed).
- Each result file's embedded protocol seed matches its assigned seed and identifies the Core-15 suite.
- For every seed, SHA-256 hashes for results, checkpoint, performance, and extrapolation outputs match the four hashes recorded in that seed's provenance JSON (20/20 hash checks passed).
- All five provenance records identify the same source revision and benchmark-script SHA-256.
- Each provenance record reports exactly one dirty path: the CI-generated root-level `checkpoint_worker_shard<N>.json` for that worker. No tracked modifications or other untracked paths are listed. These are workflow resume-state files, not experiment source changes.

## Recorded method outcomes

Successful method evaluations out of 75 equation/seed cases:

| Method | Successful | Failed |
|---|---:|---:|
| Pure LLM | 68 | 7 |
| Neural Network | 75 | 0 |
| System 3 LLM+Fallback | 68 | 7 |
| System 2 Symbolic | 65 | 10 |
| Hybrid v50_2 | 61 | 14 |

The failed method evaluations are retained as experiment outcomes; they are not pipeline/provenance failures and must not be silently dropped when interpreting results.

## Conclusion

The five-seed benchmark outputs pass the structural, seed-isolation, and output-integrity checks. The only cause of the failed Actions conclusion was the provenance check treating the five generated worker checkpoint files as dirty source. The outputs are therefore accepted as valid experimental records for analysis, with the historical workflow-gate failure transparently documented.

No experiment rerun is required to resolve this false-positive provenance issue.
