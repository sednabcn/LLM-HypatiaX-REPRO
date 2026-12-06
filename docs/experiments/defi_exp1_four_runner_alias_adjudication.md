# DeFi Exp1 four-runner source-backed alias sensitivity audit

This is a separate, read-only sensitivity analysis layered on the strict four-runner saved-results audit. It applies the equation-specific mappings already documented in `adjudicate_4060_source_backed_aliases.py` to all four committed collections:

- Random 40/60
- Random 80/20
- PCA 40/60
- PCA 80/20

## Run locally

From the repository root:

```bash
python scripts/analysis/adjudicate_exp1_four_runner_source_backed_aliases.py \
  --output-json research/reports/defi-exp1-four-runner-alias-sensitivity.json \
  --output-md research/reports/DEFI_EXP1_FOUR_RUNNER_ALIAS_SENSITIVITY.md
```

The script expects five seed files of 74 cases per collection and fails closed if a file is missing or has a different case count.

## How to interpret it

- `strict_status` uses only the aliases and constants persisted in the historical record.
- `source_backed_status` applies the proposed equation-specific aliases and source-defined constants as a post-hoc sensitivity analysis.
- Alias targets are accepted only when present in the individual record's declared variables or constants. Rejected targets are included in the report.
- The Random 80/20 records without a saved ground-truth expression remain `ground_truth_missing`. The script does not reconstruct or infer an answer key.
- A target-name match is a schema guard, not proof of semantic equivalence. Each applied mapping still requires review against the canonical generator definition.
- The report retains both strict and source-backed statuses; it does not alter the primary audit, benchmark scores, saved formulas, or historical result JSON.

No benchmark, model, training, or LLM execution is performed.
