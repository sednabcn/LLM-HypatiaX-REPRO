# DeFi matched HypatiaX statistical ablation — 4060

## Arm coverage

| Arm | Attempts | Completed | Failed | Negative R² |
|---|---:|---:|---:|---:|
| pysr_only | 370 | 369 | 1 | 36 |
| hypatia | 370 | 248 | 122 | 18 |
| hypatia_nollm | 370 | 0 | 370 | 0 |

## Paired contrasts

| Contrast | Families | Seed pairs | Mean ΔR² | 95% cluster CI | Sign-flip p |
|---|---:|---:|---:|---:|---:|
| hypatia_minus_hypatia_nollm | 0 | 0 | None | [None, None] | None |
| hypatia_minus_pysr_only | 57 | 247 | -2.766775187984916 | [-8.650143925803844, 0.6439268387143147] | 0.4297285135743213 |
| hypatia_nollm_minus_pysr_only | 0 | 0 | None | [None, None] | None |

Primary contrast: Hypatia minus Hypatia-no-LLM. Secondary contrasts use Holm-adjusted p-values in summary.json.
Bootstrap resampling is clustered by equation family and retains all available seed pairs within each sampled family. Failed attempts remain in coverage and are not assigned synthetic R² values.
