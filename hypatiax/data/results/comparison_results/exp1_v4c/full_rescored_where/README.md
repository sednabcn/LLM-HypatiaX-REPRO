# v4c full set, seed 42: rescored after allowing np.where

Post-hoc rescoring, made after the results in `../full` had been seen.
`hypatiax/safe_formula.py` now accepts three-argument `np.where` and single comparisons.
All 340 saved replies were replayed (`--replay`); no LLM calls.

- The two replies that used `np.where` now get an `llm` far-region score. Both are below 0.95.
- No equation crossed the 0.95 threshold for any method, so the summary counts are unchanged.
- This was run outside CI (PyPI torch 2.12.1, one thread per process). Some `nn`, `blend_nn`,
  `sparse`, `baseline_selected` and `blend_base` R^2 values differ from `../full` on equations
  that do not use `np.where`, so compare individual values with care.

`../full` is unchanged.
