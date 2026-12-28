# Paper 1 — Task 2: offline archive preparation

**Date:** 2026-12-28 (UK). **Stage:** 00:10–00:30 of the two-hour closeout plan.

**Status:** completed offline adapter development and real-archive input preparation; Task 3 is conditional GO for validation and retrospective analysis. Submission remains NO-GO.

## Deliverables and observed checks

- Downloaded aggregate campaign 49381716759, artifact 16802993989 (8,331,444 bytes). Actual ZIP SHA-256 matched the Task 1 pin: `25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b`. The source archive was not modified.
- Pinned the existing correction ledger by SHA-256: `b65a42e5de379d85be657806ee0d672562439c62daa48ce508e6380da31b3fdb`.
- Added `scripts/ci/paper1_prepare_core15_archive.py` and tests. The adapter reads the ZIP without extracting or modifying it; verifies the exact primary worker grid, completion markers, recorded manifest identity (accounting only for seed/hash-seed), split metadata, ordered data fingerprints as recorded, record keys and explicit LLM telemetry. It preserves authentic per-arm manifests and protocol signatures instead of constructing fictitious merged provenance.
- Applied the two source-backed corrections in random 80/20: Arrhenius and Price Impact, both C seed 777. The original values and corrected values are recorded in [audit JSON](TASK2_ARCHIVE_AUDIT.json). Prior scientific gate values are retained; no training-RMSE success reclassification.
- Extended the existing offline analyzer with explicit `--artifact-zip` mode, using the same frozen paired inclusion/aggregation and bootstrap. Legacy input mode is unchanged. Archive mode adds retrospective interpretation limitations and writes its input audit.
- Prepared a full derived JSON input locally; the committed [primary input CSV](analysis/core15_archive_primary_input.csv) preserves the 225 selected rows and their key metrics, formula labels, fingerprints and treatment fields. Full derived JSON can be regenerated deterministically from the pinned ZIP and correction ledger. The ZIP itself is not committed; download and preserve before artifact expiry on 2027-03-14.
- Nine offline unit tests passed (six adapter tests, three existing analysis tests). The real archive adapter also passed, including all 15 worker manifests, 75 cross-arm fingerprint groups and both applicable ledger entries. No primary estimate or interval computed in Task 2.

| Arm | Terminal | Evaluation success | Finite test R² | Scientific gate pass | LLM attempts | LLM calls |
|---|---:|---:|---:|---:|---:|---:|
| A PySR-only | 75 | 75 | 75 | 71 | Not recorded | 0 |
| B HDS no LLM | 75 | 61 | 65 | 65 | 0 | 0 |
| C HDS LLM | 75 | 63 | 63 | 63 | 75 | 75 |

The input audit records the source's `engine_version="5.4"` in all B/C rows. Do not silently relabel this as software version v50.2 without establishing its relationship to HDS v50.2 in the actual worker code. B and C both record wall-clock budget 3600 s and three PySR attempts allowed; A records 1400 s and one PySR attempt. Shared declared limits do not establish identical realized search budgets, execution paths or all treatment parity. The campaign report explicitly warns of execution differences. Same fingerprint is archive evidence, not an independent regeneration of arrays.

## Reproduce offline

Download the original aggregate ZIP using the authorized GitHub Actions artifact link in Task 1 (not an experiment run). From repository root:

```bash
python -m unittest discover -s scripts/ci -p 'test_paper1_*core15*.py'
python scripts/ci/paper1_prepare_core15_archive.py \
  --artifact-zip /path/to/core15-original.zip \
  --output /path/to/core15-prepared.json
```

For **Task 3 only**, after reviewing remaining replay and parity limitations:

```bash
python scripts/ci/paper1_analyze_core15.py \
  --artifact-zip /path/to/core15-original.zip \
  --output-dir paper1/analysis
```

This mode re-verifies archive and ledger, rather than trusting the CSV as an analysis input. The CSV is a durable audit projection and not a replacement for raw evidence. No experiments, model fitting, live provider calls, workflow dispatch, or paper submission in Task 2.

## Task 3 handoff

1. Confirm source-code/engine naming and actual operator grammar / treatment parity; distinguish declared and realized budgets.
2. Validate score replay and transform state as far as available, using existing replay report and source-backed correction ledger. Training-score replay and independent array regeneration were not performed in this stage; missing training RMSE remains a failure under the frozen inclusion rule. Do not claim they passed.
3. Compute the retrospective paired estimate, confidence interval, number of complete pairs and equations, missingness and failure sensitivity. If replay requirements remain unproven, mark result descriptive/provisional or report blocker, not confirmatory.
4. Record the actual outcome before changing manuscript; no claims of isolated causal LLM improvement, generalizability, or new experimental results.
