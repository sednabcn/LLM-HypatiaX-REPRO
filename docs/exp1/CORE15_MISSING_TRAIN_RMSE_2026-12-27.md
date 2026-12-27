# Core-15 campaign 49381716759: missing training RMSE

## Cause
The engine labels formulas fitted on rescaled inputs with `[X-normalised: ...]`.
The training RMSE step parsed that labelled string, failed, and left `rmse` empty.
The evaluation code then marked the whole record as failed, even though the fit
succeeded and the test scores were finite.

## Effect on completion counts (success out of 300)

| Arm | As recorded | Counting the 11 affected records |
|---|---|---|
| Hypatia with LLM | 248 | 248 |
| Hypatia without LLM | 229 | 240 |
| Difference | 6.3 points | 2.7 points |

The second column changes the success definition after the results were seen.
Report both, and label the second as a post-hoc sensitivity analysis.
Far-field R2 comparisons use finite scores regardless of the success flag.

## Provenance
Counts come from the analysis of the aggregate artifact (ID 16802993989,
SHA-256 `25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b`).
The archived records are unchanged. The code fix applies to future runs only.
