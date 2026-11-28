# Exp1 Core-15 five-seed descriptive summary

- Equation families: 15
- Repeated seeds: 42, 99, 123, 777, 2024
- Preserved arm records: 225
- Source revision: a0a437d7708bbcb61cfbafb8bc772bebc72b74c9
- Benchmark script SHA-256: 2718378ec71adf04e01d113121b0434a55fbdd5625133471f1daba4820999d4e

## Per-seed results

| Seed | Arm | Successful test rows | Mean test R² | Mean far-OOD R² | Mean wall time (s) |
|---:|---|---:|---:|---:|---:|
| 42 | pysr_only | 15 | 0.9825 | -3.9383 | 1092.2387 |
| 42 | hypatia | 11 | 0.9912 | 0.9251 | 206.8027 |
| 42 | hypatia_nollm | 12 | 0.9950 | 0.9288 | 363.5468 |
| 99 | pysr_only | 15 | 0.9653 | -4.9936 | 1106.0441 |
| 99 | hypatia | 12 | 0.9721 | 0.9992 | 257.4287 |
| 99 | hypatia_nollm | 12 | 0.9967 | 0.9982 | 482.2277 |
| 123 | pysr_only | 15 | 0.9884 | -3.9526 | 1101.8611 |
| 123 | hypatia | 12 | 0.9932 | 0.9713 | 316.0400 |
| 123 | hypatia_nollm | 13 | 0.9973 | 0.9713 | 443.1106 |
| 777 | pysr_only | 15 | 0.9891 | -5.0597 | 1078.4399 |
| 777 | hypatia | 11 | 0.6096 | -4.9636 | 291.7072 |
| 777 | hypatia_nollm | 12 | 0.9974 | 0.8750 | 417.4977 |
| 2024 | pysr_only | 15 | 0.9882 | -5.9798 | 1074.9028 |
| 2024 | hypatia | 11 | 0.9962 | 0.9820 | 244.8479 |
| 2024 | hypatia_nollm | 12 | 0.9962 | 0.9822 | 416.2029 |

## Across-seed descriptive contrasts

| Contrast | Seeds with paired data | Mean of seed-level mean Δ far-R² | Sample SD |
|---|---:|---:|---:|
| hypatia_vs_pysr | 5 | -0.6327 | 2.6207 |
| hypatia_vs_nollm | 5 | -1.2804 | 2.8677 |
| nollm_vs_pysr | 5 | 0.3290 | 0.5228 |

## Interpretation and limits

The 15 equation families are measured repeatedly across five seeds. The 75 equation-seed units are not 75 independent equation families. This report therefore gives descriptive seed-level means and sample standard deviations only; it performs no pooled significance test.
Failed primary evaluations remain visible in the case/seed CSV and are excluded from successful metric summaries. H−N estimates the incremental effect of enabling the LLM within the Hybrid pipeline, not a standalone Pure-LLM effect.
