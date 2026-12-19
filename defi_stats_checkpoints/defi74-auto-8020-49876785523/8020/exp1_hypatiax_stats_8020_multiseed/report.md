# DeFi matched HypatiaX statistical ablation — 8020

## Arm coverage

| Arm | Attempts | Completed | Failed | Negative R² |
|---|---:|---:|---:|---:|
| pysr_only | 370 | 370 | 0 | 32 |
| hypatia | 370 | 290 | 80 | 58 |
| hypatia_nollm | 370 | 330 | 40 | 90 |

## Paired contrasts

| Contrast | Families | Seed pairs | Mean ΔR² | 95% cluster CI | Sign-flip p |
|---|---:|---:|---:|---:|---:|
| hypatia_minus_hypatia_nollm | 60 | 290 | 1.15448433954152 | [-0.029395186787799645, 3.3554653238201766] | 0.35313234338283084 |
| hypatia_minus_pysr_only | 60 | 290 | -14.809873977771721 | [-37.47742500080538, -1.6780260399389155] | 0.009099545022748862 |
| hypatia_nollm_minus_pysr_only | 70 | 330 | -15.592053363892251 | [-36.546381221336596, -3.428013464255576] | 0.0008499575021248938 |

Primary contrast: Hypatia minus Hypatia-no-LLM. Secondary contrasts use Holm-adjusted p-values in summary.json.
Bootstrap resampling is clustered by equation family and retains all available seed pairs within each sampled family. Failed attempts remain in coverage and are not assigned synthetic R² values.
