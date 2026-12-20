# Literature failure dataset (LLM / NN / PySR formulas with far-region R² below 0.95)

Two things live here, and they are separate:

1. **The sourced table** – `literature_failure_dataset.csv/.json`, 62 rows. Each row is a published result with a
   table/section reference, `ref_key` (see `references.bib`) and a `verification` column saying how it was read.
2. **A benchmark protocol built from it** – `hypatiax/protocols/experiment_protocol_literature_failures.py`, in the
   same layout as `experiment_protocol_defi.py` (class with `domains`, `get_all_domains()` honouring `SHARD_IDS`,
   `load_test_data(domain, num_samples)`, tuples `(name, X, y, var_names, meta)`).

Rebuild the table: `python scripts/analysis/build_literature_failure_dataset.py OLD_ROWS.csv OUTDIR`.

## Tiers

| Tier | Rows | Meaning |
|---|---|---|
| A | 32 | Numeric far-region / OOD R² below 0.95, as printed. PySR (Fall & Gaba), plus SysBio-SR trajectory R² for PySR, LLM-SR, ODEFormer |
| A-secondary | 1 | 2022 GECCO result, second-hand via Fall & Gaba |
| B | 25 | Failures reported as NMSE or WMAPE. For LLM-SR Table 1 (E01–E11) `r2_far_numeric` = 1 − NMSE, **derived and valid only if NMSE is variance-normalised** (true in LLM-SRBench, not printed on the page read). A-SR (B01) is not converted |
| C | 4 | Qualitative failures, no numeric R² |

## Caveats

- Most sources are 2026 arXiv preprints; peer-review status is unknown.
- PySR synthetic rows use noisy training data; the SysBio-SR R² is a trajectory score from a perturbed initial condition, clipped at 0, so it is supporting evidence rather than a scalar-function far-region R².
- DSR/uDSR (E06–E11) are listed as "NN-guided SR" (recurrent policy), not MLP regressors. Pure NN extrapolation failures with numeric R² are scarce: they are mostly reported as MSE/WMAPE or in plots (tiers B/C).
- No source for LLM+NN hybrids was found.
- B02/B03/C02–C04 come from search snippets; check before citing.
- Rows where a method did *not* fail (R² ≥ 0.95, OOD NMSE ≤ 0.05) are not included.
- The protocol's `literature_failures` stratum uses 20 equations with exact coefficients from Fall & Gaba (Table 7 / Table 1 / Section 5.7 as tagged in `meta["source"]`) and 3 whose form follows the paper but whose ranges and noise were chosen here (`spec_status`). P2/P3 are omitted because the source table was garbled. Those coefficients were transcribed in an earlier step and have not been re-checked against the supplement.

## Protocol strata (never pooled)

`literature_failures` 23 · `controls` 4 · `feynman_extrap` 114 (SRSD-Feynman, 6 excluded by a fixed rule; needs `srsd_feynman_spec.json`) · `generated_families` 200 (8 families × 25). The 198 systems-biology ODEs mentioned in earlier planning are **not** included (trajectory data; separate protocol).
