# Paper 1 — Task 1: scope freeze and evidence inventory

**Date:** 2026-12-28 (UK)  
**Stage:** 00:00–00:10 of [two-hour plan](TWO_HOUR_CLOSEOUT_PLAN.md)  
**Source snapshot:** `c3d659e91b73d357353920c47cbf470b99011391` on `docs/two-paper-research-programme`  
**Decision:** inventory complete; conditional GO for offline Task 2; NO-GO for submission or new experimental runs.

## 1. Frozen research question

On the existing Core-15 benchmark, how does enabling LLM proposals in HDS v50.2 change held-out in-domain prediction performance compared with the archived LLM-disabled HDS configuration?

This is a **retrospective paired comparison of historical configurations**, not a preregistered confirmatory experiment, and not yet an isolated causal estimate of LLM contribution. The campaign report documents differences in execution paths, timeouts, retries and budgets. Data matching alone does not remove those differences.

| Arm | Historical method | Role |
|---|---|---|
| B | hypatia_nollm (HDS, LLM disabled) | Control |
| C | hypatia (HDS, LLM enabled) | Treatment configuration |
| A | pysr_only | Descriptive context only |

- Primary split: random 80/20, untouched outer test (verify record metadata). Do not pool other splits.
- Primary endpoint: test R², C minus B, positive favours LLM-enabled configuration.
- 15 equation IDs 0–14; five seeds 42, 99, 123, 777, 2024, repeated within equation.
- Follow existing analyzer: retain a seed pair only if both corrected evaluation-success flags are true and both test R² values finite; validate provenance and score replay before admitting records. Average paired seed differences within each equation, then weight represented equations equally. Report valid pairs, excluded pairs and equations without a pair. Use 10,000 equation-level bootstrap replicates (seed 20261227), percentile 95% interval. Equation-level resampling is not evidence of independence across equation families.
- This is a complete-case descriptive estimand, conditional on success; report all 75 attempts per arm, evaluation success, finite test scores, and scientific-gate counts separately. Finite-score-only inclusion and reclassification of missing training RMSE are distinct, clearly post-hoc sensitivities, not replacements for the primary rule.
- No new experiments, paid LLM requests, CI dispatch, training, or submission are authorized. No strong claims about symbolic recovery, unseen-family transfer, extrapolation, speedups, equal compute, or broad causal superiority. The wider synthetic benchmark, leakage-resistant family holdouts, recovery evaluator and power study remain future research; do not portray them as completed here.

## 2. Authoritative archived evidence

| Item | Identity / location | Status |
|---|---|---|
| Completed aggregate workflow | [49381716759](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759), master, workflow head `cab4c6f13ac703ab797c5f7d9eda6b400faa10ab` | GitHub metadata verified: completed, success |
| Aggregate ZIP | [16802993989](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759/artifacts/16802993989), core15-arm-split-matrix-run-49381716759, 8,331,444 bytes | GitHub metadata verified; available, expiry 2027-03-14 20:11:31 UTC |
| ZIP SHA-256 | `25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b` | API digest matches report; actual ZIP bytes not downloaded or rehashed in Task 1 |
| Companion child-run manifest | [16805035958](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/49381716759/artifacts/16805035958), 304 bytes | GitHub metadata verified; same expiry; digest `f0fdfb87dce4cf697789b57236ff1a18b22ab59d324a0e2bf3701338f5462a56` |
| Random 80/20 child runs | A 49177796295; B 49177799172; C 49177801372 | IDs from aggregate workflow title; record-level parentage pending |
| Historical code | `3f94940a` (correction report); distinct from aggregate workflow head above | Reported; verify actual worker provenance per record |
| Previous campaign | 49038178334; [recovery audit](../docs/reports/CORE15_MATRIX_RECOVERY_AUDIT_49038178334.md) | Excluded: report documents 45/300 unmatched data-fingerprint groups; live run lookup returned 404 |

Campaign report: 900 terminal records, 60 workers, four splits, 300/300 cross-arm dataset-fingerprint groups matching. Primary slice: 225 terminal records (75 per arm, 15 equations × five seeds). These counts and identities are reported in repository evidence, not independently recomputed in Task 1.

## 3. Corrections and current descriptive inventory

Source: [corrected split summary](../docs/reports/CORE15_CAMPAIGN_49381716759_CORRECTED_SPLIT_SUMMARY.csv), random_8020 rows.

| Arm | Terminal / attempted | Evaluation success | Finite test R² | Scientific gate pass | Median finite test R² | Recorded LLM calls |
|---|---:|---:|---:|---:|---:|---:|
| A | 75/75 | 75 | 75 | 71 | 0.99703663 | 0 |
| B | 75/75 | 61 | 65 | 65 | 0.99717020 | 0 |
| C | 75/75 | 63 | 63 | 63 | 0.99710165 | 75 |

These are marginal counts and medians, not paired estimates; the actual number of successful finite B/C pairs and their mean difference/interval remain unknown in Task 1. The scientific gate was not re-evaluated by the correction. Do not present these medians as evidence that the LLM helps or harms.

- [Double-log inversion correction](../docs/exp1/CORE15_DOUBLE_LOG_INVERSE_2026-12-27.md): eight affected C records across all splits (Price Impact 4, Arrhenius 2, Rate Law 2). Apply documented correction to a separate derived copy, preserving input archive and recording row-level changes. Report states 220 exact fingerprint matches and 80 PCA datasets reconstructed with recorded PCA statistics; recorded test/far R² of all 494 scored hybrid formulas reproduced. PySR-only scores not rechecked; gate not re-evaluated. These are prior reported checks, not a new replay in Task 1.
- [Missing training RMSE](../docs/exp1/CORE15_MISSING_TRAIN_RMSE_2026-12-27.md): 11 B records across all splits affected by formula label parsing. Do not silently redefine archived success; a reclassified result is a post-hoc sensitivity. Do not infer random-80/20 affected IDs from aggregate counts.
- [Scientific report](../docs/reports/CORE15_CAMPAIGN_49381716759_SCIENTIFIC_RESULTS.md) includes uncorrected tables, correction note and far-R² analysis; its far-R² estimates are not the Paper 1 endpoint.
- LLM alias `claude-sonnet-4-6`, requested temperature 0.25, prompt SHA-256 `5e80eb8e91c93244f10e5c4989e87f7dac1cfd051daf719ad54b9931627ff3fe`, benchmark source SHA-256 `bd8a3136648a05c7f85cd7c8464b05fac88b6df48d35dd0157701f4306e2f8f3`. Provider immutable backend version unavailable. These are reported worker-manifest values. Zero recorded B calls is not proof of zero attempted requests.

## 4. Claim ledger and acceptance gates

| Claim / prerequisite | Task 1 status | Required next |
|---|---|---|
| Archive exists and declared digest matches report | Verified metadata | Download securely; hash bytes before unpacking; preserve archive |
| Same equation/seed datasets | Supported by prior fingerprint audit | Check ordered data/split identity and fingerprints for every selected B/C record |
| Complete expected grid | Reported 75 each in primary slice | Assert unique 15 × 5 × arm records and correct source parentage |
| B did not call or attempt LLM | Zero calls reported; attempts unverified | Validate actual telemetry; never default missing flags to false |
| Matching operator grammar, split protocol, preprocessing and outer-test use | Unverified | Audit actual source and per-worker configuration |
| Equal compute/search budgets and only LLM differs | Not established; report documents execution differences | Document exact differences; restrict interpretation to configurations; do not assert strict treatment parity |
| Formula and transform replay | Prior hybrid score replay reported | Verify relevant corrected records, training score where available; list exclusions; no gate recomputation claim |
| Primary paired estimate and interval | Not computed | Offline analyzer with frozen inclusion and explicit missingness |
| Confirmatory generalizable advantage | Unsupported | No confirmatory or causal wording |

## 5. Task 2 handoff (00:10–00:30)

1. Use [machine-readable manifest](TASK1_EVIDENCE_MANIFEST.json) to pin archive and selection. Verify byte digest and correction ledger; archive preservation before expiry is a priority.
2. Inspect [existing analyzer](../scripts/ci/paper1_analyze_core15.py), [tests](../scripts/ci/test_paper1_analyze_core15.py) and [Paper 1 workflow](../.github/workflows/ci_runner_paper1.yml). Analyzer currently expects legacy seed directories and combined arm JSON plus provenance; archive adapter must preserve authentic per-arm metadata, not synthesize parity or fabricate missing telemetry. Workflow includes experiment stages: do not dispatch them.
3. Keep Task 1 fixed scope/inclusion unchanged. Produce read-only adapter and manifest or an explicit blocker at minute 30. Do not bypass strict analyzer checks solely to obtain a result; if a separately labelled descriptive analysis is feasible, disclose why strict controls failed, with no isolated LLM claim.
4. Task 3 is offline validation and analysis. Manuscript and submission stages remain gated.

**Task 1 completed:** scope frozen for retrospective closeout, sources inventoried, limitations documented. Archive byte verification and analytical validation are deliberately deferred. No experiments launched and no paired effect calculated.
