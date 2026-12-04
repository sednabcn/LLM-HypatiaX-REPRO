# DeFi matched HypatiaX statistical ablation — 8020

## Arm coverage

| Arm | Attempts | Completed | Failed | Negative R² |
|---|---:|---:|---:|---:|
| pysr_only | 370 | 370 | 0 | 24 |
| hypatia | 370 | 217 | 153 | 17 |
| hypatia_nollm | 370 | 203 | 167 | 21 |

## Paired contrasts

| Contrast | Families | Seed pairs | Mean ΔR² | 95% cluster CI | Sign-flip p |
|---|---:|---:|---:|---:|---:|
| hypatia_minus_hypatia_nollm | 43 | 193 | 1.875885004096783 | [-0.0647349707556614, 5.69238998370309] | 0.4970751462426879 |
| hypatia_minus_pysr_only | 47 | 217 | -26.99526986723902 | [-80.1835736469834, 1.05262916333959] | 0.2585870706464677 |
| hypatia_nollm_minus_pysr_only | 45 | 203 | -29.987389497055606 | [-86.29474737546656, 0.18359033841645092] | 0.135893205339733 |

Primary contrast: Hypatia minus Hypatia-no-LLM. Secondary contrasts use Holm-adjusted p-values in summary.json.
Bootstrap resampling is clustered by equation family and retains all available seed pairs within each sampled family. Failed attempts remain in coverage and are not assigned synthetic R² values.
