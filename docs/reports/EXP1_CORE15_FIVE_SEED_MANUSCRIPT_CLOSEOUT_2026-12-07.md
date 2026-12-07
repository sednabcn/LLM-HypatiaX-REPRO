# Core-15 five-seed evidence close-out and manuscript reconciliation

**Date:** 2026-12-07  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Scope:** Core-15 five-system experiment (`exp1_five`), workflow run 47709382247, and the existing five-system manuscript tables.

## Decision

The Core-15 five-seed evidence gap is closed for **descriptive analysis** by workflow run [47709382247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47709382247). It is not appropriate to rewrite the existing manuscript table in place without preserving its older protocol identity. A separate, run-pinned replacement section is supplied in [04_core15_five_seed_results.tex](../../paper/exp1/04_core15_five_seed_results.tex). It is intentionally not yet included from the live paper: the author must choose whether to replace or retain the legacy single-seed table.

## Run identity and acceptance

- Run: [47709382247](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47709382247)
- Trigger: workflow dispatch
- Source revision: `87d62ee8baa5381fc0feb840edd17f5e4f3f823d`
- Seeds: 42, 99, 123, 777, 2024
- Suite: Core-15, 15 equations per seed
- Protocol: 200 generated samples per equation, 5% noise, 80/20 train/test
- Expected method records: 5 seeds × 15 equations × 5 methods = 375
- Integrity reported in the run-pinned analysis: five complete seed bundles, 15 equations and five method records per equation, and 20/20 output SHA-256 checks passed.

The original Actions run remains historically **failed** because its provenance check classified one generated root-level worker checkpoint per shard as dirty source. PR #566 corrected the verifier to ignore only that exact generated checkpoint filename pattern while continuing to reject tracked changes and other unexpected untracked files. PR #566 did not retroactively change the historical conclusion or rewrite the original run. The result artifacts were preserved and analyzed; no rerun was required to correct this verifier false positive.

## Reconciliation with earlier evidence

Three records must not be conflated:

1. **Dispatch 47692189512** was the earlier seed-42 diagnostic. Its plan created one shard over five domain task IDs, not five independent seed workers. It is not multi-seed evidence. Its historical defects and findings remain documented in the 2026-12-06 audit, including incomplete method/equation completion and shared canonical output-path overwrites.
2. **Run 47709382247** is the later five-seed matrix described above. It is the source of the five-seed descriptive results in this close-out.
3. The repository's canonical files under `hypatiax/data/results/five_systems/exp1_five/` still carry seed-42 provenance (`seed: 42`, source revision `4753afdf3dcb3542b6a5fd71cd1f6cbe01aee84a`). In particular, the checked-in `exp1_five_performance.json`, `exp1_five_extrapolation.json`, and `provenance_map_exp1_five.json` are **not** the five-seed aggregate from run 47709382247. Do not regenerate or overwrite these historical files with pooled five-seed numbers. The authoritative summary for the later run is the run-pinned analysis report [EXP1_FIVE_RUN_47709382247_PERFORMANCE.md](../EXP1_FIVE_RUN_47709382247_PERFORMANCE.md), together with its Actions artifacts.

## Existing manuscript table: source and disposition

The legacy five-system tables are in `paper/tex/supp_benchmark_report.tex` under “Five-system comparison, Experiment 1” and in the corresponding skeleton in `paper/supp_benchmark_report_skeleton.tex`. The legacy repository-side performance/extrapolation JSON and provenance map are the seed-42 files identified above; their provenance points to source revision `4753afdf3dcb3542b6a5fd71cd1f6cbe01aee84a`. They are not a valid source for a five-seed claim.

The new run changes the descriptive far-error median ordering: Hybrid v50_2 has a 19.9% median normalized far error, versus 190.4% for System 2 Symbolic. The older table's ordering therefore must not be silently carried forward as though it represented the five-seed run. Conversely, do not silently overwrite it: retain its historical provenance and explicitly label the new table with run 47709382247 and its protocol.

The replacement TeX section is provided separately at `paper/exp1/04_core15_five_seed_results.tex`. It reports held-out test R² and normalized far error, includes completion/finite denominators and runtime, and states the inferential limitations. It does not modify the old table or include itself in the paper build.

## Five-seed results to report

### Held-out interpolation and runtime

| Method | Successful / 75 | Success rate | Median test R² | Median test RMSE | Median runtime |
|---|---:|---:|---:|---:|---:|
| Neural Network | 75 | 100.0% | 0.9961 | 0.0934 | 0.50 s |
| System 2 Symbolic | 65 | 86.7% | 0.9973 | 0.0995 | 188.27 s |
| Hybrid v50_2 | 61 | 81.3% | 0.9972 | 0.0925 | 409.10 s |
| System 3 LLM+Fallback | 68 | 90.7% | 0.9945 | 2.8358 | 11.11 s |
| Pure LLM | 68 | 90.7% | 0.8424 | 2.8358 | 9.86 s |

Test metrics are conditional on successful held-out evaluations; the success count remains visible to avoid hiding failures. R² is dimensionless. Absolute RMSE is included for completeness but is not scale-fair across equations with different units and target magnitudes.

### Far extrapolation

The normalized far-error measure is (100\times \mathrm{RMSE}_{far}/\mathrm{RMSE}_{train}\).

| Method | Finite far-error cases | Median normalized far error | Tukey-clipped mean | Descriptive 95% t interval |
|---|---:|---:|---:|---:|
| Hybrid v50_2 | 59 | 19.9% | 171.2% | [75.9%, 266.4%] |
| Pure LLM | 75 | 100.0% | 210.5% | [93.1%, 327.8%] |
| System 2 Symbolic | 70 | 190.4% | 781.0% | [284.3%, 1,277.8%] |
| System 3 LLM+Fallback | 75 | 513.1% | 986.0% | [592.2%, 1,379.8%] |
| Neural Network | 75 | 16,139.7% | 36,162.1% | [21,113.3%, 51,211.0%] |

The clipped mean excludes observations above Q3 + 1.5×IQR. The t intervals are descriptive and are not cluster-adjusted inferential intervals. Distributions are heavy-tailed; medians and finite-case counts should lead interpretation.

Hybrid's seed-wise median normalized far error is lower than System 2's in all five seeds. However, among 55 paired seed-equation cases with finite far error and successful test evaluation for both methods, Hybrid is lower in 31, System 2 is lower in 18, and 6 are ties. After aggregating repeated seeds within equation, Hybrid is lower on 8 of 13 comparable equations, higher on 3, and tied on 2. The equation-cluster bootstrap interval for the paired median difference includes zero. The evidence is therefore directionally favourable to Hybrid but not statistically conclusive.

## Failure and scope disclosures

- Neural Network: 0 failed evaluations.
- Pure LLM: 7 failures, involving unavailable/catastrophic canonical R² values that exposed a None-unsafe wrapper check.
- System 3 LLM+Fallback: the same seven failed equation-seed cases as Pure LLM; this run does not demonstrate a fallback reliability gain.
- System 2 Symbolic: 10 failures, comprising five unavailable/catastrophic R² cases and five invalid/missing prediction-output cases.
- Hybrid v50_2: 14 failures: ten training-R² acceptance failures (threshold 0.97), two cases with no credible candidate, one duplicate candidate-ID case, and one invalid test-prediction case.

The None-safe metric guard merged in PR #567 improves diagnostics; it does not alter these historical results or convert failures into successes.

**Architecture caveat:** the `Hybrid v50_2` adapter calls the v50_2 engine without an LLM proposal step. This experiment does not validate the full integrated LLM-proposal-plus-routing HypatiaX architecture. Do not equate this row with the LLM-enabled `hypatia` arm in the separate DeFi matched ablation.

## Manuscript-ready conclusion

The five-seed Core-15 comparison provides descriptive evidence that Hybrid v50_2 can achieve low median normalized far-extrapolation error while retaining strong held-out interpolation performance. Its median far error was 19.9%, compared with 190.4% for System 2 Symbolic, and its seed-level median was lower in each of the five replications. This result is qualified by lower completion (61/75 versus 65/75), substantially longer median runtime (409.10 s versus 188.27 s), and an equation-clustered paired comparison that does not establish a statistically conclusive advantage. The neural network was the most reliable and fastest interpolation baseline, but had substantially larger far-extrapolation error. These results concern the no-LLM-proposal Hybrid v50_2 adapter and should not be interpreted as validation of the complete LLM-proposal-plus-routing architecture.

## Next manuscript gate

Before replacing the live legacy table, attach or retain the downloadable artifacts for run 47709382247 in the repository's long-term evidence store and decide whether the paper should present the five-seed table as the primary result or retain the seed-42 table as a clearly labelled historical comparison. Do not alter the separate DeFi matched-ablation table: it has a different task population and estimand.
