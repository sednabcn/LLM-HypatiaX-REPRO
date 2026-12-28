# Paper 1 reproducibility supplement

Scope: retrospective HDS v50.2 random-80/20 Core-15 comparison only. This is a numerical replay and paired analysis, not a rerun of stochastic model fitting or provider calls.

## Immutable references and archive

- Historical campaign: https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759
- Original aggregate: https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759/artifacts/16802993989 (8,331,444 bytes, expiry 14 March 2027, available at review)
- Companion child-run manifest: artifact 16805035958 (also expires 14 March 2027), preserved unchanged in the supplement as `core15-child-runs-49381716759.zip`, SHA-256 `f0fdfb87dce4cf697789b57236ff1a18b22ab59d324a0e2bf3701338f5462a56`.
- Original aggregate ZIP SHA-256: `25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b`
- Historical source: `3f94940af77c7040b73208a65a711f02a92a863e`.
- Analysis snapshot: `00f6bdc1c4e75f723320f892350acb7c04794edb`.
- Published correction ledger SHA-256: `b65a42e5de379d85be657806ee0d672562439c62daa48ce508e6380da31b3fdb`.

An exact copy of the original aggregate was verified against the hash and ZIP integrity and retained privately for the author on 28 December 2026. This is disaster-recovery preservation, not a public DOI or public repository deposit. The raw archive contains worker logs, so public redistribution and reviewer access must be approved after a privacy/credential/licence audit. The original ZIP is deliberately not included in the small submission files; a public durable deposit or suitable reviewer access remains a gate.

## Supplement contents

The offline bundle includes the same four analysis scripts, published correction ledger, Task 3 machine-readable outputs and five historical source files used for replay. SHA256SUMS lists all files. The original source paths and historical commit are documented in the manuscript appendix and the Task 3 report. The analysis code uses the raw archive only in read-only mode. It validates the archive and ledger hashes and checks source fingerprints. Saved historical trial metrics are not overwritten.

## Offline reproduction from the bundle

1. Extract the supplementary ZIP. Obtain the unchanged original archive from the Actions link or authorised private retention. Confirm its SHA-256 before proceeding (on Linux/macOS, `sha256sum original.zip` or `shasum -a 256 original.zip`).
2. Use a clean CPython 3.12 environment with the versions in `requirements-replay.txt`; installation may require network access. No model provider credentials, PySR or neural network libraries are required. From the extracted supplement root:

```bash
sha256sum -c SHA256SUMS
python scripts/ci/paper1_replay_core15_archive.py \
  --artifact-zip /path/to/original.zip --source-dir pinned_sources \
  --output reproduced/core15_formula_replay.json
python scripts/ci/paper1_analyze_core15.py \
  --artifact-zip /path/to/original.zip --output-dir reproduced
python scripts/ci/paper1_core15_task3_summary.py \
  --artifact-zip /path/to/original.zip --source-dir pinned_sources \
  --output-dir reproduced
```

The expected results are 75 exact data fingerprints, all 128 saved hybrid held-out R²/RMSE/MAE reproductions, 58 primary pairs across 12 equations, primary difference -0.008335615670789573 with 95% interval [-0.025045509093076325, 0.00005061269690989633], and 57 strict-replay pairs; training exceptions are retained. Refer to the committed Task 3 statistics and report. Byte-for-byte equality of all metadata across differing runtimes is not guaranteed.

The paper does not establish a reproducible new stochastic LLM search because the provider model alias was not an immutable backend build. The paper does not establish family-level generalisation, symbolic recovery, or extrapolation. The supplement is a transparent means of checking the stated retrospective claim.

## Expanded campaign scoring audit (28 December 2026)

The updated supplement includes the sixth historical source file, `pca_split_utils.py`, and `scripts/ci/paper1_core15_expanded_audit.py` plus its 900-row CSV and JSON. To reproduce the additional check:

```bash
python scripts/ci/paper1_core15_expanded_audit.py \
  --artifact-zip /path/to/original.zip --source-dir pinned_sources \
  --correction-ledger docs/exp1/CORE15_DOUBLE_LOG_INVERSE_CORRECTION_2026-12-27.json \
  --output-dir reproduced-expanded
```

Expect 300 regenerated matched groups (228 exact fingerprints, 72 array hashes matching archival PCA metadata in the verified runtime), 494 matched hybrid test/far scores or unavailable status, 300 matched PySR test scores (75 in Paper 1), and eight ledger corrections. PySR far scores and scientific gates were not replayed; no stochastic search was rerun. The primary Paper 1 analysis remains unchanged. Guarded and raw archived far metrics are separately documented for the distinct Paper 2 programme.
