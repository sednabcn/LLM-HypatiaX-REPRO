# Core-15 matrix recovery audit — run 49038178334

**Status: raw worker outputs recovered; strict paired-matrix validation blocked.**

This report records recovery of the 60 seed-worker artifacts emitted by the 12 Core-15 arm × split child runs. It does not certify the matrix as scientifically complete and does not contain cross-arm performance statistics.

## Scope

- Master orchestration run: [49038178334](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49038178334)
- Workflow: `.github/workflows/ci_runner_repro.yml`
- Arms: `pysr_only`, `hypatia_nollm`, `hypatia`
- Splits: `random_8020`, `random_4060`, `pca_8020`, `pca_4060`
- Seeds: `42, 99, 123, 777, 2024`
- Expected worker count: 12 children × 5 seeds = 60
- Expected terminal records: 60 workers × 15 equations = 900

The six random-split children were reused from the preceding Core-15 campaign as recorded in the master resume map. The six PCA-split children were dispatched by run 49038178334. The parent timed out before its artifact collection and matrix-validation steps.

## Recovery checks

- Downloaded and unpacked all **60/60** child artifacts.
- Found exactly one worker artifact for each expected (split, arm, seed) tuple; no duplicate or missing tuple.
- All 60 `core15_arm_worker_complete.json` markers say `status=complete`, `equations_expected=15`, and `equations_terminal=15`.
- All 60 checkpoints contain the reproducibility manifest and 15 equation records.
- All 60 worker markers match their checkpoint manifest fingerprint.
- All 60 checkpoints declare the same shared three-arm protocol and no worker-specific arm in shared provenance.
- The 20 split × seed groups have matching reproducibility manifests across their three arm workers.
- All 900 arm/equation records are terminal. A terminal record may still be a scientific fit/evaluation failure; those failures are preserved.

## Blocking scientific-integrity issue

The repository's checked-in strict validator, `scripts/ci/validate_core15_arm_split_matrix.py`, requires each equation's dataset fingerprint to match across all three arms for the same split and seed. That condition is not met:

| Split | Equation/seed groups with cross-arm fingerprint mismatch |
|---|---:|
| random_8020 | 15 / 75 |
| random_4060 | 6 / 75 |
| pca_8020 | 12 / 75 |
| pca_4060 | 12 / 75 |
| **Total** | **45 / 300** |

The mismatch is not a missing worker or missing terminal result. The stored fingerprint metadata declares the same equation seed, split method, and holdout fraction for corresponding runs, while the stored dataset hashes differ. Worker-log spot checks corroborate the split and seed declarations. This requires source/runtime investigation. Do **not** select one arm's hash, rewrite fingerprints, or weaken the validator to force a merge.

Consequently:
- The strict validator does **not** pass.
- No merged 20-checkpoint matrix is certified.
- The 900-cell matrix is **not certified as a matched/paired experiment**.
- Paired cross-arm aggregation, inferential comparisons, and manuscript superiority claims remain blocked. A separate arm-specific descriptive performance report has since been prepared; it preserves the 45/300 fingerprint-mismatch limitation and makes no paired or superiority claims. See `docs/reports/CORE15_MATRIX_PERFORMANCE_49038178334.md`.

## Terminal scientific outcomes (not a comparison summary)

Counts below are successful equation-arm-seed records out of 75 terminal records per arm/split. They describe fit/evaluation outcomes only; they do not remedy the dataset mismatch.

| Split | PySR only | Hypatia no-LLM | Hypatia |
|---|---:|---:|---:|
| random_8020 | 75/75 | 61/75 | 59/75 |
| random_4060 | 75/75 | 61/75 | 58/75 |
| pca_8020 | 74/75 | 59/75 | 56/75 |
| pca_4060 | 74/75 | 50/75 | 47/75 |

Scientific failures remain part of the observed results and must not be treated as workflow failures or silently dropped. No inferential statistics were run.

## Child runs and artifact IDs

Each run below emitted five artifacts, one for each seed worker. These are the original GitHub Actions artifact IDs; the run pages link to the retained downloads.

| Split | Arm | Child run | Artifact IDs (shards 0–4) |
|---|---|---:|---|
| random_8020 | pysr_only | [48979815688](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/48979815688) | 16628747334, 16628359570, 16629160582, 16629150989, 16629225362 |
| random_8020 | hypatia_nollm | [48979817765](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/48979817765) | 16625826282, 16625780518, 16623007499, 16625135431, 16625538578 |
| random_8020 | hypatia | [48979820233](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/48979820233) | 16623590927, 16623672460, 16623412316, 16623172385, 16624391515 |
| random_4060 | pysr_only | [49003020694](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49003020694) | 16638354897, 16639555013, 16638534549, 16639640007, 16638622033 |
| random_4060 | hypatia_nollm | [49003022718](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49003022718) | 16634082061, 16631758876, 16633665864, 16635095012, 16633093621 |
| random_4060 | hypatia | [49003025000](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49003025000) | 16632847161, 16631654305, 16631768314, 16632280813, 16632229100 |
| pca_8020 | pysr_only | [49038204645](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49038204645) | 16653285658, 16652866422, 16652398141, 16652827444, 16652519202 |
| pca_8020 | hypatia_nollm | [49038206726](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49038206726) | 16649926378, 16648706488, 16648492273, 16649448324, 16649816628 |
| pca_8020 | hypatia | [49038208942](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49038208942) | 16648105615, 16647597292, 16647394991, 16648148357, 16648561048 |
| pca_4060 | pysr_only | [49049030402](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49049030402) | 16657495200, 16657386499, 16657127339, 16656498205, 16656508148 |
| pca_4060 | hypatia_nollm | [49052343522](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49052343522) | 16655252326, 16657502383, 16654737869, 16655407586, 16656498889 |
| pca_4060 | hypatia | [49059098144](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49059098144) | 16658077486, 16658628300, 16658319235, 16656943931, 16658137599 |

**Retention warning:** these original Actions artifacts currently have GitHub's configured artifact expiry dates in January 2027. This audit preserves their IDs and provenance, but it does not copy the raw JSON/log payloads into Git history.

## Required next steps

1. Trace why identical declared seed/protocol inputs yield different per-equation dataset hashes across arm workers.
2. Fix the data-generation/worker isolation defect in code and add a regression test that compares dataset fingerprints across all three arms for all 15 equations.
3. Do not silently regenerate or overwrite these archived results. After the fix is reviewed, decide whether a fresh matched matrix is required; if so, rerun only under the corrected protocol and retain this recovered campaign as an immutable failed-validation record.
4. Run the repository's unmodified strict validator against the corrected/authoritative outputs before any statistical aggregation or manuscript update.
