# DeFi matched HypatiaX statistical ablation — 8020

## Arm coverage

| Arm | Attempts | Completed | Failed | Negative R² |
|---|---:|---:|---:|---:|
| pysr_only | 370 | 370 | 0 | 31 |
| hypatia | 370 | 227 | 143 | 21 |
| hypatia_nollm | 370 | 0 | 370 | 0 |

## Paired contrasts

| Contrast | Families | Seed pairs | Mean ΔR² | 95% cluster CI | Sign-flip p |
|---|---:|---:|---:|---:|---:|
| hypatia_minus_hypatia_nollm | 0 | 0 | None | [None, None] | None |
| hypatia_minus_pysr_only | 51 | 227 | -18.27291488324282 | [-46.941689161559964, -2.095595914444969] | 0.0008499575021248938 |
| hypatia_nollm_minus_pysr_only | 0 | 0 | None | [None, None] | None |

Primary contrast: Hypatia minus Hypatia-no-LLM. Secondary contrasts use Holm-adjusted p-values in summary.json.
Bootstrap resampling is clustered by equation family and retains all available seed pairs within each sampled family. Failed attempts remain in coverage and are not assigned synthetic R² values.
