# HybridDiscoverySystem v50.2 — Historical Baseline Comparison Audit

**Date:** 2026-12-25  
**Repository:** `sednabcn/LLM-HypatiaX-REPRO`  
**Audit type:** Artifact-only; no experiment dispatched and no source code changed.

## Executive finding

A complete historical 98-equation Feynman Exp2 run was located and compared with the later 98-equation run. The two runs share the same named equation cohort, six methods, 200 samples per equation, noiseless protocol, seed 42, and 80/20 split (160 training / 40 far-region rows). The saved far-target vectors match exactly for 92 of 98 equation records. Six records have different far-target vectors and are excluded from the strict paired analysis.

For `HybridDiscoverySystem v50_2 (tools)`, successful equation records increased from **44/98 (44.9%)** in the historical run to **76/98 (77.6%)** in the later run. On the 92 target-aligned cases, successful scores were available in both runs for only **31** cases. Within those 31 paired cases, far NRMSE improved in 10, worsened in 15, and was effectively tied in 6 (absolute difference <= 1e-12). This is evidence of increased coverage, not uniform score improvement.

The source revisions differ, so these deltas cannot be attributed to one specific code change. This audit does not establish causal improvement or scientific superiority.

## Runs and provenance

| Role | GitHub Actions run | Commit |
|---|---|---|
| Historical comparator | [50367383115](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50367383115) | `94c0537c2a0a4f6603261c30e537d151e87b3580` |
| Later comparison run | [51568118145](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/51568118145) | `59c6d7031213f123a83df427d215e5a1be0f2a7e` |

Both aggregate artifacts report 98 equations, 6 methods, and 588 method-equation rows. Both protocol manifests report `mode=extrap`, `n_samples=200`, `noise_level=0.0`, `noise_seed=42`, and `threshold=0.999999`. The later run manifest records Python 3.12.16. The historical run's aggregate manifest records its source commit but does not contain the same per-run environment metadata block.

The benchmark rows show 160 training and 40 far-region samples for every case, with train fraction 0.8. Those split-count and range-bound fields match across all 98 named equation records. The saved far-target arrays match exactly for 92/98 cases.

## Success coverage by method

| Method | Historical successes | Later successes |
|---|---:|---:|
| EnhancedHybridSystemDeFi (core) | 98/98 | 98/98 |
| HybridDiscoverySystem v50_2 (tools) | 44/98 | 76/98 |
| HybridSystemLLMNN all-domains (core) | 98/98 | 98/98 |
| ImprovedNN (core) | 98/98 | 98/98 |
| PureLLM Baseline (core) | 98/98 | 98/98 |
| SymbolicEngineWithLLM (tools) | 57/98 | 98/98 |

A successful row means the method produced a usable scored result in the saved benchmark record. It is not a statement of scientific correctness or physical equation recovery.

## Strict paired v50.2 score comparison

The paired subset requires (1) an exact match of the saved far-target vector for that equation, and (2) a successful v50.2 result with an available far NRMSE in both runs. This leaves **31/98** equation records.

- Lower far NRMSE: later run better on **10** cases.
- Higher far NRMSE: later run worse on **15** cases.
- Effectively tied (absolute difference <= 1e-12): **6** cases.
- Median far NRMSE: historical `4.8557e-08`; later `1.9282e-06`.
- Mean far NRMSE: historical `1.9904e-03`; later `1.8468e-03`.

The mean is sensitive to the tail; the median shifts upward. Neither summary should be read in isolation given the small, success-conditioned paired subset and the large number of method failures outside it.

## Six non-aligned target records

The saved far-target arrays differ for:

1. Allometric scaling law (metabolic rate vs mass) [extrap:M]
2. Allometric scaling law (metabolic rate vs mass) [extrap:joint]
3. Arrhenius rate constant (Feynman variant) — cross-benchmark consistency check [extrap:T]
4. Arrhenius rate constant (Feynman variant) — cross-benchmark consistency check [extrap:joint]
5. Henderson-Hasselbalch equation for buffer pH [extrap:HA]
6. Henderson-Hasselbalch equation for buffer pH [extrap:joint]

These records are not used for the strict paired score counts. Matching sample counts and range bounds do not make different target vectors comparable as paired outcomes.

## Interpretation and limitations

1. **Coverage improved in the later artifact:** v50.2 has 32 more successful rows overall (76 vs 44). This is a descriptive artifact comparison.
2. **Score improvements are not uniform:** among 31 strict paired successes, 15 worsened and 10 improved, with 6 ties. The median paired NRMSE is higher in the later run, while the mean is slightly lower because of tail behavior.
3. **Source confounding remains:** the runs use different commits (`94c0537...` vs `59c6d70...`). The comparison cannot isolate a single implementation change.
4. **Incomplete target alignment:** six of 98 records have different far-target arrays and are excluded from paired scoring.
5. **Success-conditioned subset bias:** only 31 cases support a paired v50.2 score comparison. The subset is not a random sample of all 98 cases.
6. **One seed:** this is a seed-42 comparison, not a multi-seed robustness study.
7. **No physical-recovery claim:** numerical far-region scores do not prove recovery of the intended physical law or symbolic structure.
8. **Baseline methods are not independent evidence in every case:** the later manifest itself flags fully identical output pairs among several core methods. Their agreement should not be counted as independent corroboration.

## Decision

- Do not claim uniform v50.2 improvement or causal attribution from these two runs.
- Do not spend experiment budget on another full 98-equation run solely to repeat this comparison.
- Preserve both artifacts and treat this audit as a historical, partially paired diagnostic.
- Before the next algorithm change, make the comparison protocol stricter: freeze source and data-generation provenance; require exact equation, seed, split, and target-array identity; report coverage and score changes separately; and retain per-equation regressions rather than only aggregate means.

## Artifact references

- Historical aggregate artifact: run `50367383115`, artifact `17277684020` (`results-exp2_feynman_extrap-aggregate`).
- Later aggregate artifact: run `51568118145`, artifact `17779888795` (`results-exp2_feynman_extrap-aggregate`).
- Both artifacts contain `benchmark_results_extrap.json`, `exp2_extrap_summary.json`, and per-domain protocol files.

---

*Prepared from saved GitHub Actions artifacts on 2026-12-25. No experiment was run as part of this audit.*
