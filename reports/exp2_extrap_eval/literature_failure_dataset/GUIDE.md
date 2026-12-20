# Guide: literature failure dataset and protocol

How the literature failure benchmark is laid out, how it differs from `experiment_protocol_defi.py`,
and how to use it. See `README.md` for the sourced table and its caveats.

## 1. What there is

| File | Content |
|---|---|
| `hypatiax/protocols/experiment_protocol_literature_failures.py` | The benchmark protocol (341 equations, 4 strata) |
| `hypatiax/protocols/srsd_feynman_spec.json` | SRSD-Feynman equations and sampling ranges (needed by the `feynman_extrap` stratum) |
| `literature_failure_dataset.csv/.json` | 62 sourced rows: published LLM / NN / PySR far-region or OOD failures |
| `references.md/.bib` | References; `ref_key` in the table points to the BibTeX key |

The table and the protocol are separate. The table records what papers reported. The protocol is a set of
equations on which to measure methods. Only the 23 `literature_failures` equations come from a reported failure,
and the failure there was PySR's.

## 2. Same format as `experiment_protocol_defi.py`

```python
from hypatiax.protocols.experiment_protocol_literature_failures import LiteratureFailureProtocol
p = LiteratureFailureProtocol()
p.get_all_domains()                       # honours SHARD_IDS, as in the DeFi protocol
cases = p.load_test_data("literature_failures", num_samples=50)
name, X, y, var_names, meta = cases[0]
```

Each case is a tuple `(name, X, y, var_names, meta)`. `meta` keys: `domain`, `stratum`, `ground_truth`,
`train_range`, `test_range`, `extrapolation_test` (always True), `split_index`, `noise_spec`,
`description_named` (always False), `seed`, `source`, `failure_basis`, `cluster`, `family`.

## 3. Where it differs from the DeFi file

| | DeFi protocol | Literature protocol |
|---|---|---|
| Equation in code | One inline block per test, numpy formula | 23 literature + 4 control equations are one-line lambdas; 114 Feynman equations are built from the JSON spec via sympy; 200 generated equations come from seeded loops |
| Names | Descriptive ("Impermanent loss in constant product AMM") | Neutral ("Synthetic polynomial target P1") so the name cannot leak the formula into an LLM prompt |
| Where the formula is | In the name and `meta["ground_truth"]` | Only in `meta["ground_truth"]`, for the evaluator; never pass it to a prompt |
| Train/test split | Range strings in `meta` | Train rows first, then test rows; `meta["split_index"]` is the boundary (same convention as `experiment_protocol_defi_llm_sensitive.py`). Range strings are also provided |
| Noise | None | 5% of the training-output SD on train rows (witness W1: absolute 0.05; G1: none). Test rows are clean |
| Size | `num_samples` points per test | `num_samples` = TRAIN points (default 50); test grid fixed at 100 points. G1 uses at least 300 train points |

## 4. Strata (never pooled)

| Stratum | Cases | Failure basis |
|---|---|---|
| `literature_failures` | 23 | `reported`: PySR far R² below 0.95 in Fall & Gaba. 20 have exact published coefficients; 3 take the form from the paper but ranges and noise are ours (`source.spec_status`) |
| `controls` | 4 | Easy targets. Any method below 0.95 here means a pipeline fault |
| `feynman_extrap` | 114 | `to_be_measured`. SRSD-Feynman equations; first continuous variable is extended beyond its stated range for testing. 6 of 120 excluded by a fixed rule |
| `generated_families` | 200 | `to_be_measured`. 8 families x 25 instances; the family is the statistical unit |

`to_be_measured` means no method has been run on that equation yet. LLM and NN failures on it are not established.

## 5. Failure criterion and rules

- Failure = far-region R² below 0.95 (`FAILURE_R2`); report raw and clipped at 0. R² comes from `hypatiax.core.r2_canonical`.
- Use `cluster_means()` and `effective_units()`, not `len(cases)`, for inference: instances in a family are correlated.
- Do not add, drop or edit equations after seeing results from any arm. No selector, prompt or threshold may be tuned here.
- Preregistered comparisons are in `PREREGISTRATION` inside the protocol file.

## 6. Reading the sourced table

- `r2_basis` is `reported` (as printed) or `derived: 1 - NMSE` (only valid if NMSE is variance-normalised). Derived values are tier B only.
- `verification` says how each row was read (full text, page, or search snippet only). Check snippet-only rows before citing.
- Numeric R² exists for 31 of 33 PySR rows but only 8 of 12 NN and 3 of 17 LLM rows; the rest report NMSE, WMAPE or qualitative failure.

## 7. Limits

Most sources are 2026 preprints with unknown peer-review status. SysBio-SR R² is a trajectory score from a perturbed initial condition, clipped at 0. The coefficients of the 20 exact-spec equations were transcribed earlier and not re-checked against the supplement. The 198 systems-biology ODEs are not included.
