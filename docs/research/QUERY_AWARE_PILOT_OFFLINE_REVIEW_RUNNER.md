# Query-aware pilot offline review runner

This workflow runs only on a dedicated research branch. It performs no provider
calls, PySR searches, dataset generation, benchmark, or experiment dispatch.

It:
1. scans all Git-tracked files in the checked-out repository snapshot using
   `scan_pilot_novelty_artifacts.py`;
2. applies exact SymPy simplification to the four proposed synthetic formulae;
3. runs focused unit tests; and
4. uploads both JSON reports as a workflow artifact.

The symbolic screen tests identity under shared generic symbols only. It does
not search parameter re-mappings, domain restrictions, unit changes, or
scientific equivalence. In particular, six non-identity pair results must not
be interpreted as proof of four independent mathematical families.

Run artifact scan manually from a full checkout:

```bash
python scripts/ci/scan_pilot_novelty_artifacts.py --root . --output artifacts/query_aware_pilot_artifact_scan.json
```

Run the formula screen:

```bash
python scripts/ci/canonicalize_pilot_synthetic_families.py --output artifacts/query_aware_synthetic_symbolic_screen.json
```
