# Stefan–Boltzmann target fingerprint provenance audit

Date: 22 December 2026

## Finding

The historical Exp2 artifact (run [50634657642](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50634657642), source `698fb7c143262af5dc482c1740f10b3912f9ee40`) and the v50.2 gap-verification artifact (run [50928977239](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/50928977239), source `2dd5fd39c95fb5613facbf545f020bd025973e93`) have identical Stefan–Boltzmann far-target arrays except for one element.

- Ordered target rows: 40 in both artifacts.
- Exact historical SHA-256: `5725f1df70c4f594ed22057e645ed7b783239b079dc7afe6290b8273d3a9ffca`.
- Exact gap-run SHA-256: `c08ababaaf202ae097fea70e10ad3928764f0cc6c5c5889c28abdcf14ab63aec`.
- Differing element: index 10 (zero-based), historical `196316892.17596823`, gap run `196316892.1759683`.
- Maximum absolute difference: (5.960464477539063\times10^{-8}).
- Maximum relative difference: approximately (3.04\times10^{-16}), about two float64 representable steps at that magnitude.
- The recomputed far (R^2) remains `0.9814062380084028) when evaluated against either target vector at the recorded precision.

The split contracts also match: 160 training rows, 40 far rows, training maximum `4810.280052411516`, and far ceiling `13722.953087952876`. NumPy, SciPy, pandas, scikit-learn, SymPy, PyTorch, PySR, and Anthropic package versions recorded in both protocol artifacts are identical. The recorded runner platform differs (`Linux-7.0.0-1021-aws` versus `Linux-7.0.0-1024-azure`). The Feynman equation registry file is byte-identical at both source commits, as is the split implementation; its only intervening change is the `asin` parser alias, which does not participate in generating the target vector.

## Interpretation

This is a machine-precision target-value discrepancy, not a changed split, changed sample count, changed equation registry, or material target-data shift. The platform change is a plausible source of floating-point evaluation variation, but the artifacts do not prove the exact low-level cause. We therefore retain both exact hashes and classify the arrays as numerically equivalent under a locked strict tolerance (`rtol=1e-14`, `atol=0`). The tolerance is far below any meaningful scientific or metric resolution in this experiment.

With this explicit numerical-equivalence rule, the Stefan–Boltzmann comparison is protocol-comparable. Its far (R^2) delta is approximately (+0.0770154743) versus the historical value `0.9043907637436875`, yielding `0.9814062380084028` in the gap run. This remains a descriptive before/after difference across different source revisions; it cannot be attributed to expanding-window validation alone.

## Audit implementation

`scripts/ci/audit_exp2_v502_gap_artifact.py` now preserves exact SHA-256 evidence while also checking ordered target values against the archived historical reference vector. Reports distinguish `exact_sha256`, `numerically_equivalent`, `mismatch`, and `unavailable`. A material change still withholds comparability and deltas. A regression test covers the observed two-ULP-scale discrepancy.
