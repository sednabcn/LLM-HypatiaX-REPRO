#!/usr/bin/env python3
"""No-LLM check that the frozen formula evaluator can replay saved formulas.

Replays every saved ``formula`` in a benchmark_results_extrap.json through
``_runner_eval_formula`` on synthetic positive inputs and reports, per method and
domain: evaluator errors (unknown names), non-finite output, and dataset variable
names that collide with injected physical constants (shadowing risk). It does not
call any LLM, PySR or network and takes seconds; run it before an expensive run.

Usage: replay_saved_formulas_check.py RESULTS.json [--max-failures N]
Exit status is 1 when any formula fails to replay.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from hypatiax.core.constants import PHYSICAL_CONSTANTS  # noqa: E402
from hypatiax.experiments.benchmarks.exp2_extrapolation_core import _runner_eval_formula  # noqa: E402


def _params(formula: str):
    try:
        tree = ast.parse(formula.strip())
    except SyntaxError:
        return None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            return [a.arg for a in node.args.args]
    return None


def check(rows, seed: int = 0):
    rng = np.random.default_rng(seed)
    failures, shadow, skipped, ok, nonfinite = [], Counter(), 0, 0, []
    per = defaultdict(lambda: [0, 0])
    for row in rows:
        formula = row.get("formula")
        if not isinstance(formula, str) or not formula.strip():
            skipped += 1
            continue
        names = _params(formula)
        if not names:
            skipped += 1  # expression-style formulas carry no variable schema
            continue
        for n in names:
            if n in PHYSICAL_CONSTANTS:
                shadow[(row.get("domain"), n)] += 1
        X = rng.uniform(0.5, 2.0, size=(32, len(names)))
        diag: list[str] = []
        try:
            pred = _runner_eval_formula(formula, X, names, diagnostics=diag)
        except Exception as exc:  # noqa: BLE001
            pred, diag = None, [f"{type(exc).__name__}: {exc}"]
        key = (row.get("domain"), row.get("method"))
        per[key][1] += 1
        if pred is not None and not np.all(np.isfinite(pred)):
            # e.g. arcsin outside [-1, 1] on random inputs: a property of the
            # synthetic domain, not of the evaluator, so only reported.
            nonfinite.append(f"{row.get('domain')} | {row.get('test')}")
            ok += 1
            per[key][0] += 1
        elif pred is None and not diag:
            # evaluator rejected non-finite output on random inputs (e.g. arcsin
            # domain) without naming a missing symbol: informational only.
            nonfinite.append(f"{row.get('domain')} | {row.get('test')}")
        elif pred is None:
            failures.append({"test": row.get("test"), "domain": row.get("domain"),
                             "method": row.get("method"), "why": "; ".join(diag)[:200] or "evaluator returned no prediction"})
        else:
            ok += 1
            per[key][0] += 1
    return {"replayed_ok": ok, "failed": len(failures), "skipped_no_schema": skipped, "nonfinite_on_synthetic_inputs": len(set(nonfinite)),
            "constant_name_collisions": {f"{d}:{n}": c for (d, n), c in sorted(shadow.items(), key=str)},
            "failures": failures}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--max-failures", type=int, default=0)
    args = ap.parse_args()
    rows = json.loads(Path(args.results).read_text())
    rows = rows if isinstance(rows, list) else rows.get("results", [])
    report = check(rows)
    print(json.dumps({k: v for k, v in report.items() if k != "failures"}, indent=1))
    for f in report["failures"][:25]:
        print("FAIL", f["domain"], f["method"], "|", f["test"], "|", f["why"])
    return 1 if report["failed"] > args.max_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
