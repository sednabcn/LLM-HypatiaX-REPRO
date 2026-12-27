#!/usr/bin/env python3
"""Conservative symbolic identity screen for the four proposed synthetic forms.

A non-identity result is NOT proof of non-equivalence under parameter
reparameterization, restricted domains, or algebraic transformations.
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import sympy as sp

x, a, b, c, d = sp.symbols("x a b c d")
CANDIDATES = {
    "SYN-01": a * sp.exp(-b * x) + c * x**2 + d,
    "SYN-02": a * sp.log(1 + b * x) + c / (1 + d * x),
    "SYN-03": a * sp.exp(-b * x) * sp.sin(c * x) + d * x,
    "SYN-04": a * x / (b + x) + c * x**2 + d,
}


def canonical_form(expr: sp.Expr) -> sp.Expr:
    """Apply deterministic exact simplification without numeric substitution."""
    return sp.factor(sp.cancel(sp.together(sp.trigsimp(sp.simplify(expr)))))


def compare_candidates(candidates: dict[str, sp.Expr] = CANDIDATES) -> dict:
    forms = {name: canonical_form(expr) for name, expr in candidates.items()}
    comparisons = []
    for left, right in itertools.combinations(sorted(forms), 2):
        difference = canonical_form(forms[left] - forms[right])
        comparisons.append({
            "left": left,
            "right": right,
            "shared_symbol_difference": str(difference),
            "status": "identical_under_shared_symbols" if difference == 0
                      else "not_identical_under_shared_symbols",
            "interpretation": "exact identity under shared symbols" if difference == 0
                else "non-identity only; parameter re-mapping/domain equivalence not ruled out",
        })
    return {
        "schema": "query_aware_synthetic_symbolic_screen_v1",
        "engine": f"sympy-{sp.__version__}",
        "symbol_assumptions": "generic symbols; no positivity or domain assumptions",
        "candidate_forms": {name: str(form) for name, form in forms.items()},
        "comparisons": comparisons,
        "limitations": [
            "Only exact identity under the same symbols is tested.",
            "Does not search parameter re-mappings, units, affine changes of x/y, or restricted domains.",
            "Does not establish statistical or scientific family independence.",
            "A non-identity result is not proof of mathematical inequivalence.",
            "Manual domain, dimensional, provenance, and pairwise motif review remains necessary.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = compare_candidates()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    for row in report["comparisons"]:
        print(f'{row["left"]} vs {row["right"]}: {row["status"]}')
    print(f"REPORT {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
