# Exp2 Photon energy far-target holdout

**Status:** protocol and workflow implementation; no run is implied by CI.

## Registered question

Do the six Exp2 methods trained on Photon energy data predict correctly beyond the observed training feature range?

## Frozen configuration

- Equation: Photon energy, Feynman ID `I.34.27`.
- Domain: `feynman_quantum`.
- Engine: HybridDiscoverySystem v50.2 for method 6.
- Methods: the same six registered methods as the bounded six-method pilot.
- Seed: 42.
- Generated samples: 80, noiseless.
- Split direction: feature index 0 only.
- Training fraction: 0.8 (64 rows).
- Far-target evaluation: remaining 16 rows, strictly beyond the maximum training feature value.
- Far-region multiplier: 2.0, with the canonical Exp2 split/clipping implementation.
- PySR timeout: 180 seconds; enclosing method timeout: 1,020 seconds.
- Shared estimated LLM spend ceiling: USD 3 per workflow run by default.

## Leakage controls and evidence

The benchmark's canonical `build_extrap_split` sorts by the registered feature, sends only the training partition to method fitting, and retains the far partition for post-fit prediction/scoring. The runner refuses a non-empty output directory. The workflow disables hardcoded answers, prompt hints, LLM cache, and checkpoints.

The artifact must include:
1. the exact protocol JSON and 64-row training feature/target vectors;
2. an independent training R²/RMSE metric audit;
3. row-aligned far-region target/prediction vectors and their independent far-score audit where a method exposes predictions;
4. per-method fit status, far R²/RMSE, prediction-audit status, and method-6 implementation provenance;
5. the shared LLM spend ledger and estimated-spend summary.

A method whose fit fails or whose far predictor is unavailable is recorded as such. Missing far predictions are never imputed or treated as a pass. The experiment is considered complete only when all six registered fits succeed; far prediction availability remains a separately reported scientific outcome.

**Context limitation:** the canonical equation name/description is supplied to the methods, as in the original Exp2 protocol. This is therefore a conditional far-range prediction test given equation identity, not a blind equation-identification or fully prompt-blind discovery test.

## Scope

This is a one-equation diagnostic experiment, not the official 98-equation benchmark. It does not change the existing six-method pilot artifacts, seed/checkpoint branches, or benchmark definitions. One seed is exploratory evidence only; multi-seed robustness, formula interpretability, and broader-domain generalization remain open.
