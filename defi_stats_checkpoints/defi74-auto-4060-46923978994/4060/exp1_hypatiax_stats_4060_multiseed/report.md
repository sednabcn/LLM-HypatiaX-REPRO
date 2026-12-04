# DeFi matched HypatiaX statistical ablation — 4060

## Arm coverage

| Arm | Attempts | Completed | Failed | Negative R² |
|---|---:|---:|---:|---:|
| pysr_only | 370 | 370 | 0 | 34 |
| hypatia | 370 | 240 | 130 | 17 |
| hypatia_nollm | 370 | 218 | 152 | 15 |

## Paired contrasts

| Contrast | Families | Seed pairs | Mean ΔR² | 95% cluster CI | Sign-flip p |
|---|---:|---:|---:|---:|---:|
| hypatia_minus_hypatia_nollm | 48 | 211 | 0.12822434359954982 | [-0.012535208529516418, 0.40129664405939236] | 0.9262036898155093 |
| hypatia_minus_pysr_only | 52 | 240 | 0.17490112068149216 | [-0.8305314389690536, 1.2940470683672527] | 0.8922553872306385 |
| hypatia_nollm_minus_pysr_only | 50 | 218 | 0.06138779331865777 | [-1.1196945742636468, 1.2147001317458048] | 0.9540522973851308 |

Primary contrast: Hypatia minus Hypatia-no-LLM. Secondary contrasts use Holm-adjusted p-values in summary.json.
Bootstrap resampling is clustered by equation family and retains all available seed pairs within each sampled family. Failed attempts remain in coverage and are not assigned synthetic R² values.
