# HybridDiscovery Exp2 training-to-extrapolation audit (2026-12-21)

## Scope and evidence

This audit uses the existing aggregate artifact from workflow run [50634657642](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50634657642), experiment `exp2_feynman_extrap`, seed 42, 80/20 train/far split, multiplier 2.0, 98 equation/direction cases across 11 domains. Artifact SHA is recorded in the run summary; source revision was `698fb7c143262af5dc482c1740f10b3912f9ee40`.

The audit recomputed far-region R² from each saved aligned `y_true`/`y_pred` pair. The saved values reproduced the recorded far R². Training R² is the method's saved training evaluation. This is an artifact audit, not a new experiment.

## HybridDiscovery score coverage

- 98 cases total.
- 70 accepted predictors with far-region scores.
- 28 cases without a scored far-region result:
  - 11 subprocess/adapter execution failures (recorded as `no_credible_candidate` by the older adapter).
  - 5 insufficient validation-evidence cases.
  - 11 final training-acceptance failures (threshold remained 0.97).
  - 1 selected-candidate predictor replay failure.

For the 70 scored cases:
- Mean training R²: 0.999715.
- Median training R²: approximately 1.0.
- Mean far-region R²: 0.987965.
- Median far-region R²: approximately 1.0.
- Two far-region scores below 0.95.
- One training-to-far R² drop greater than 0.10.

The mean is not a sufficient quality summary: the 28 unscored cases must remain visible as failures/unavailable outcomes and must not be silently excluded from a valid-predictor-rate report.

## Largest observed generalization gaps

| Case | Training R² | Far R² | Gap |
|---|---:|---:|---:|
| Capacitor energy — joint | 0.997860 | 0.324447 | 0.673413 |
| Stefan–Boltzmann — T | 0.997384 | 0.904391 | 0.092993 |
| Planck — x | 0.999999 | 0.987850 | 0.012149 |
| Planck — joint | 0.999999 | 0.987850 | 0.012149 |
| Coulomb — q1 | 0.993820 | 0.983737 | 0.010083 |

The capacitor joint case is the primary regression target. Its selected expression is a high-complexity nested trigonometric/exponential/inverse-trigonometric expression rather than the expected simple physical relationship. The selected candidate has three distinct fold-fitted expressions (dominant exact-expression fraction 1/3). Its saved candidate fold normalized RMSE values were approximately 0.0460, 0.0321, and 0.0172, while the separate search-configuration selection had mean normalized RMSE 0.3199 and worst-fold normalized RMSE 0.4838. The final training R² gate alone therefore did not provide adequate evidence of range generalization.

The Stefan–Boltzmann T candidate also has a complex expression and only 1/3 exact-expression recurrence across its three folds. Its candidate fold mean normalized RMSE was approximately 0.0230, yet its far-region R² was 0.9044.

## Root cause identified in the validation design

The Exp2 HybridDiscovery configuration used three `repeated_random` folds over the training arrays. The Exp2 splitter sorts the training rows by the selected extrapolation coordinate (or joint mean empirical percentile). Random folds therefore place higher-coordinate training observations in the fitting partition while validating lower/interior observations. That tests interpolation within the training range, not the forward-range generalization required by this experiment.

The existing validation module already had a contiguous `blocked` mode, but it trains on the complement of each held-out block, so it can still use observations above the validation block. That is also not a strict forward extrapolation proxy.

## Targeted repair in this PR

Add an explicit `expanding_window` fold strategy:
- It assumes the caller has already sorted training rows by the scientific extrapolation coordinate.
- Each fold fits only on the lower-coordinate prefix.
- Each validation set is the immediately following contiguous higher-coordinate block.
- No future rows enter that fold's fit.
- The strategy is used consistently both for PySR search-configuration selection and for candidate-level training validation in the Exp2 HybridDiscovery arm.
- Other experiments retain their existing default `repeated_random` behavior.
- The real far-region test remains completely unavailable to candidate selection and validation.

For the Exp2 160-row training set, three 20% validation windows are [64:96], [96:128], and [128:160], with fitting prefixes of 64, 96, and 128 rows respectively.

## Failure groups and subsequent code fixes

The old 28-case failure inventory is not a single scientific failure:
- PR #758 subsequently improved restricted parsing of physical constants and Max/Min expressions, preserved subprocess failure stages and diagnostics, and classified execution failures explicitly.
- PR #761 fixed the nonblocking subprocess stdout JSON writer that affected the later Bose–Einstein single-case diagnostic.
- PR #748 added distinct selected-predictor replay failure diagnostics and closed the unsafe acceptance accounting.
- PR #758 added the restricted `asin` alias implicated in the Snell replay failure.

These later code changes have CI evidence and focused diagnostic evidence, but they do not retroactively change the 2026-12-20 artifact. The 11 genuine final training-acceptance failures remain scientific fit/coverage failures until individually addressed; the threshold must not be relaxed to inflate acceptance.

## Limitations and next verification

This repair improves the validation design; it does not establish that any far-region R² has improved. CI can prove fold semantics, configuration propagation, and no leakage. A new bounded experiment would be required to measure scientific score changes, and must be separately authorized.

No worker, benchmark, or experiment was dispatched while preparing this audit and repair.
